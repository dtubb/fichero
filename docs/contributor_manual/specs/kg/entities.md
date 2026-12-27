# Entities, things and places — one picture of what a project holds, the life of each, where it is, how it speaks linked data, and whose it is — Design Spec (#7819)

> Milestone: entities-things-and-places
> Manual: TBD — one part, "People, things and places in your archive", written for a historian: the kinds of thing
> Fichero keeps and how you sort them into your own categories; reading the life of a person, an object, a house, a
> book, a place or a saint from what the sources say; seeing where things were on a modern map and on a historical
> one; bringing in a 3D model, an excavation's finds or a library's records as evidence; asking the project a
> question in SPARQL and exporting it as open data; and recording whose a thing is, what its community asks, and
> what may be shown or published.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15** (from the owner's direction of 2026-12-15 on #7819,
> paraphrased below; second pass the same day, with the owner's thirty-one rulings written in and the findings of an
> independent review fixed; a fourth pass the same day wrote in "From the page to a statement" after the critical
> review of the extraction and paragraph plan, with rulings R41 to R52, "Making sense of it: views" and "Automatically, and where you look"; the owner approves). This is the **umbrella** spec for entities: it gives the one picture and
> the one build order, and it owns only the lines no other spec owns. Every line a child spec owns stays in that
> child, with its id, its tag and its tests; this file points at it and never restates it. Nothing here is built
> unless tagged [OK], and nothing built is specified here as new.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
> **This file is the index: the spec is in this file and four parts, listed under "The parts" below.**
> **[PROPOSED]** a design that waits on an owner question (none does now). Every line that is not [OK] cites
> an issue. A test named without a folder is to be written by the step that builds the line. "R7" is ruling 7 of
> "Owner rulings 2026-12-15".

## For a historian

Your sources name people, but also chalices, houses, fields, books, rivers, saints and the dead, and they tell you
what happened to each: who made it, who gave it to whom, where it was carried, when it was lost. Fichero keeps each
of these as one record made of every passage that mentions it. You sort them into categories of your own, nested
as deep as you need (textiles, and under them clothes; altar furniture, and under it candlesticks), and each
category has the fields you want on its card. The words the sources themselves use are kept as written, beside
yours and never replaced by them.

Each record has a life you can read: every line is something a source says, with its page, and a chain shows who
held a thing and where the record falls silent. Each can be put on a map, a modern one or a historical one you have
laid over it. A photograph is not the only evidence: a 3D model of an object, the finds and layers of an
excavation, and a library's record of a book can all be brought in and cited.

All of it can be asked as a question in SPARQL, compared with Wikidata and the other reference sources, and
exported in the formats museums, libraries and archaeologists use. And all of it carries its rights: who holds the
thing, what its community asks, what is sacred or restricted, and so what an export or a published site may show.

## Owner direction 2026-12-15 (paraphrased)

1. **One spec.** Put the entity work together: one spec that builds on what is built, consolidates the specs,
   milestones and issues, has a good build order, and retires what is old.
2. **More kinds of evidence.** 3D models, archaeological data and library entries are wanted.
3. **Linked data.** All of it speaks SPARQL and exports.
4. **Rights and permissions of cultural property**, on all of it.
5. **Early.** The knowledge graph and the entity taxonomy are worked on for Alpha (#7819). Entities are not only
   people: religious artefacts, natural things, spirits and hybrids. Categories nest. Things have a social
   biography. Nodes have attributes. Things map to places and to georeferenced maps.
6. **Every engine feature has a screen** (#7758; the guard is #7820).
7. **Outside sources, in this order:** Wikidata, FactGrid, the Getty vocabularies (ULAN, TGN, AAT), the World
   Historical Gazetteer, then the national libraries (BNE, BnF, GND), PeriodO, Europeana and Nomisma, behind one
   "authority source" interface.
8. **Nothing useful is dropped.** A line that looks old or contradictory is kept and becomes a question. Only a
   true duplicate is removed, and the removal is listed ("Where each old line went").
9. **Easy to search.** The graph is searched from the app's own search field, not only from a SPARQL console: a
   question in plain language, keywords, or a structured query built in the field; each can be opened as SPARQL,
   saved, rerun and exported; and it answers questions search cannot answer today ("Searching the graph").
10. **Two tests for every line kept:** it is useful to a historian doing real work, and it is exportable as RDF and
   can be asked from Fichero Server's SPARQL endpoint ("Data model as RDF").

## The parts

This is one spec in one file. It was built from the umbrella index, its parts 1 to 3, `kg-entities-and-statements`, `kg-entity-inspector`,
`review-names-and-statements` and `project-gazetteer-and-names` (#8514); every line id, tag and test is unchanged, and
`specs/_moved.yaml` maps each old path to this file. The old build order, the stage and step tables and the Alpha order
are not in the spec: the order of work is the milestone's issue order in the GitHub Project. The rulings (R1 to R52) are in
"Owner rulings 2026-12-15" below. A reference to "Step N.M", to a stage or to "the Alpha order" is to the issues of the milestone.

| Section | Was |
|---|---|
| "Owner rulings 2026-12-15" to "Searching the graph" and the rest of the first three parts | `entities-things-and-places-1`, `-2`, `-3` (`etp.*`) |
| "Knowledge Graph — names, statements, review and the graph" | `kg-entities-and-statements` |
| "KG Entity Inspector" | `kg-entity-inspector` |
| "Reviewing names and statements" | `review-names-and-statements` |
| "The project gazetteer and the canonical name list" | `project-gazetteer-and-names` |

## Acceptance

**Alpha 1** (R22) is met when a historian opens an entity and reads its kinds in whose words, changes a kind with
undo, reads and edits its card in the Inspector, reads its paragraph in the Reader with every clause opening its
statement and with what an image or a river is said to have done attributed to the source that says it (#7822),
and decides one of the suggestions that are built in the Inspector's Suggested section (R39). And, on a
project with a deed, a deposition, an inventory, an excavation's context sheet and an interview: the sale is read
as one sentence with its seller, buyer, thing, price and notary; what the witnesses said is read as what the
witnesses said, before and after the historian confirms it; "could not sign" is read and found; a date written
in words is a date; an account whose words and figures differ is flagged with both; the statue in the inventory
is a thing; the interview was never sent to a cloud model; the five stages are in the Recipe Designer, and a
sample page tried there shows what was extracted beside what the review kept, fixed and rejected, with nothing
written; the valuations are a table with a column for each role and totals by unit, a chart by category and
decade whose bars open their statements, and the places where the sources disagree are side by side; a folder added to the project is read, extracted,
reviewed and checked without the Recipe Designer being opened, its Overview page shows its calendar of
documents, its index and what needs a person's eye, and one review queue holds what waits for them (rows 22.43
to 22.48); Graph Health says what state the graph is in, and Read the Graph shows the network with, for the
entity chosen, every statement, its folio and its quote (rows 22.70 to 22.73); an entity's page opens with its biography, in sentences
that each open their source, with no gender guessed (rows 22.75 and 22.76); and a sentence a review flagged carries a mark, with the
source's words and a fix to accept or reject there (rows 22.78 and 22.80); and each of these is found by a SPARQL query (rows
22.1 to 22.22).

**Alpha** is met when a historian, on four of the six worked examples (the image, the candlestick, the house, the
person): opens the devotional image and reads "Object · Spiritual being" with the sources' three words beneath
(the same fixture and the same words as `kg/ontological-layer.md`'s acceptance); sorts the candlestick under
"altar furniture › candlesticks" and reads its card; reads the house's chain with one recorded passage and one
gap; sees where the image was on the map; runs "every object given to a confraternity between 1700 and 1750" in
the console and opens the page of each row; marks the image sacred in the Inspector, exports the graph, is asked
first about what is sensitive, sees "1 thing and 4 statements withheld: sacred or ceremonial" before anything is
written, and finds the export's row under Earlier Exports; types "blandón" in the search field and gets the
candlesticks as rows; builds "altar furniture and beneath · given · 1700 to 1750" with tokens, opens it as
SPARQL, saves it and exports its rows; and adds a strand "conservation" and sees it on the candlestick's life.

**The later stages** are met when the book's record imports and its copy has a life (the fifth example, with
Stage 7); the sherd opens with its context and its find spot, and its trench's matrix is drawn, a relation is
added by dragging and undone (the sixth, with Stage 8); the chalice's model turns in the viewer with its maker's
mark cited, a scan of the church opens as a point cloud, and a seal's reflectance image is read under a moved
light (Stage 9); a matrix made elsewhere is read from a table of relations (Step 8.9); and a community's label, read from the Hub, is shown on the image and travels in its export
(Step 2.9).

## Decisions

- 2026-12-15 owner (#7819): The knowledge graph, people and things are no longer after 1.0 or explicitly not in 1.0: they are worked on from Alpha, in two lanes of their own (the retired roadmap data phase knowledge). (moved from the master plan of 2026-11-28, §header, #8514)
- 2026-12-15 owner (#7819): The knowledge graph and the entity taxonomy come early: tier 6's knowledge milestones are worked beside tiers 1 to 5 from 2026-12-15, in their own lanes (the retired roadmap data phase knowledge); their order by step is the Alpha order table of this spec; this file still orders the milestones. (moved from the old build order, §Header, #8514)
- 2026-12-15 owner (#7819): Alpha 1 has no fixed date: it ships when the first taxonomy and knowledge screens land. (moved from the old build order, §Header, #8514)
- 2026-12-15 owner (#7819): Tier 1 plans the milestone entities-things-and-places (the umbrella spec's own steps, beside tiers 1 to 5); it replaces entity-taxonomy, planned 2026-12-10 and never created. (moved from the old build order, §Tiers, #8514)
- 2026-12-11 owner (#7493): The entity work is wanted in use, so it moves earlier where that is safe (owner's instruction of 2026-12-10, late): entity-taxonomy planned in tier 1 directly after source-model. Safe means no change to the segment store or to the runner's contracts, tests first, nothing turned off. The safety rule of 2026-12-11 stands. (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-15 owner (#7819): Entity work goes on one umbrella spec that builds on what is built, consolidates specs, milestones and issues and has a good build order; it covers 3D models, archaeological data, library entries, SPARQL and export, rights and permissions of cultural property, and the graph searched from the search field. It keeps kg/ontological-layer.md and every child spec's lines where they are and folds in project-gazetteer-and-names.md with its ids unchanged. (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-15 owner (#7819): The knowledge graph and the entity taxonomy come early, worked on for Alpha. The twelve knowledge milestones left `after-1.0` for the phase `knowledge`, beside the Alpha phases; the phase `things` is folded into it; the planned milestone `entity-taxonomy` is replaced by `entities-things-and-places`, whose Alpha order sequences the steps across the child specs. The 1.0 summary says the same: knowledge is worked from Alpha. (moved from the old roadmap data, §header, #8514)
- 2026-12-19 owner: Knowledge graph direction (master plan 0.3, row 6): three layers (ontological, source, hermeneutic by a person or an AI agent), every language from the source model's language registry, RDF and RDF-star with SPARQL, a generic Wikibase export (FactGrid first), cited statements from outside the library, AI interpretations shown and marked. No milestone is planned for these yet: the step `kg-review-land` consolidates the knowledge-graph, language, date and translation specs, and its spec's milestones are added when it lands. (moved from the old roadmap data, §phase knowledge, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | the mapping table against the pinned vocabularies, the graph, the gate and every door, rights on an entity, asks-first, the audit row, strands, the track, the matrix's layout and edits, the adapters and the Hub (recorded answers, no network), the imports | the files named on each line |
| Extraction (pytest, recorded model answers, no network) | y | the statement shape; grounding by offsets and by spelling tolerance; dates from words and calendars; amounts and their cross-checks; the living-person check at the one place text leaves; the review by page; no code branching on a genre; the gold set's coverage, its held-out third and the statement scorer; gold pages end to end | the files named on each line of "From the page to a statement" |
| Conformance (pytest) | y | one of every record type is found by a SPARQL query; every example query runs; a `SERVICE` clause is refused | test_everything_is_queryable.py, test_sparql_examples_run.py, test_sparql_service_is_refused.py |
| MCP | y | every read here is a tool; no tool sets a kind, a category, a strand, a relation of a matrix, a rights label or a sensitivity mark for a model's account; a tool call passes the gate | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | export by profile; import of records and registers with a dry run; an unattended export leaves out what waits for a decision and counts it | `fichero-cli/tests/` |
| Pure rule (Swift) | y | whose word a kind or a label is, in words; a withheld count per reason; the three words restricted, sensitive, labelled | the Swift files named on each line |
| Availability (Swift) | y | every home of "Screens for everything" opens from the app's entry points | EntitiesScreensReachabilityTests.swift |
| Click-around (XCUITest, Mac) | y | the acceptance walk above | EntitiesWorkedExamplesUITests.swift |
| iPhone and iPad | y | the entity page, the Rights section, the matrix and the three viewers are read on both; editing on iPad and the Mac | to write |
| Load | y | the mapped graph at 500,000 statements on the 8 GB M1: time to first answer and memory, as a ratchet; an export of 100,000 entities bounded in memory; a point cloud of 100 million points opened within the point budget | `fichero-server/tests/perf/` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y (the maintainer's) | the part named in `Manual:` above |
| Contributor | this spec and its children | y | `docs/contributor_manual/specs/kg/` |
| AI / agent | MCP tool descriptions | y | `fichero-mcp/**` |
| Scripter | CLI help | y | `fichero-cli/**` |
| Reference | the data model as RDF, generated from the mapping table, saying "draft" until checked | y | generated |

## Accessibility identifiers

`kg.entity.track`, `kg.entity.track.stop.<n>`, `kg.strands.add`, `kg.strands.row.<id>`, `kg.life.strand-menu`,
`kg.graph.scope.project`, `preview.model3d`, `preview.model3d.reset`, `preview.model3d.mark.<id>`,
`preview.pointcloud`, `preview.pointcloud.reset`, `preview.pointcloud.colour`, `preview.pointcloud.section`,
`preview.pointcloud.measure`, `preview.rti`, `preview.rti.light`, `preview.rti.rendering`,
`preview.rti.save-rendering`, `kg.arch.context`, `kg.arch.relations`, `kg.arch.finds`, `kg.arch.matrix`,
`kg.arch.matrix.box.<number>`, `kg.arch.matrix.add-context`, `kg.arch.matrix.relation.<id>`,
`kg.arch.matrix.relation-type`, `kg.lib.import`, `kg.lib.copy.work`, `kg.lib.copy.edition`, `inspector.rights`,
`inspector.rights.status`, `inspector.rights.label.<id>`, `inspector.rights.sensitivity`,
`export.withheld-report`, `export.asks-first`, `export.earlier-exports`, `settings.localcontexts.connect`,
`settings.localcontexts.project`, `settings.localcontexts.refresh`, `search.kind.graph`, `search.token.<key>`,
`search.token.menu`, `search.show-query`, `search.export-results`, `kg.waiting-for-you`,
`kg.waiting-for-you.row.<id>`, `inspector.suggested`, `inspector.suggested.row.<id>`, `inspector.comments`,
`inspector.comments.add`, `inspector.statement.said-by`, `inspector.statement.how`, `inspector.statement.denied`,
`inspector.statement.event-roles`, `inspector.statement.date-as-written`, `inspector.statement.status-as-written`,
`inspector.statement.reviewed-by`, `kg.genres.list`, `kg.genres.add`, `kg.genres.row.<id>`, `inspector.document.genre`,
`inspector.statement.history`, `inspector.statement.history.revert`, `kg.categories.proposed`,
`kg.categories.model-made.<id>`, `kg.categories.models-may-add`, `kg.categories.starter`, `kg.out.index`,
`kg.out.calendar`, `kg.out.glossary`, `kg.out.needs-your-eye`, `kg.out.compare`, `kg.out.prices`, `kg.out.flows`,
`export.tei`, `export.citations`, `export.catalogue-records`, `export.data-package`, `kg.run.progress.<folder>`,
`settings.project.knowledge-runs`, `kg.run.finished.<folder>`, `kg.overview`, `kg.overview.section.<name>`,
`inspector.knowledge`, `inspector.knowledge.badge`, `kg.queue`, `kg.queue.row.<id>`, `kg.queue.accept`,
`kg.queue.refuse`, `kg.queue.fix`, `kg.graph.explore`, `kg.graph.paths`, `kg.graph.cooccurrence`, `kg.tree`,
`kg.sequence`, `kg.graph.measures`, `kg.chart.multiples`, `kg.coverage`, `kg.provenance`, `kg.gaps`,
`kg.vocabulary`, `kg.health`, `kg.health.flag.<code>`, `kg.health.run-again`, `kg.read`, `kg.read.network`, `kg.read.entity-panel`, `kg.read.matrix`, `kg.read.page`, `kg.biography`, `kg.biography.language`, `kg.biography.copy`, `kg.biography.export`, `kg.finding.popover`, `kg.finding.accept`, `kg.finding.reject`, `kg.biography.check`,
`designer.stage.review-outputs`, `designer.statements`, `kg.run.line.<folder>`, `settings.project.graph-fixes`,
`kg.eventtable`, `kg.eventtable.kind`, `kg.eventtable.cell.<row>.<column>`, `kg.eventtable.totals`, `kg.eventtable.export`,
`kg.chart`, `kg.chart.measure`, `kg.chart.by`, `kg.pivot`, `kg.pivot.cell.<r>.<c>`, `kg.disagreements`,
`kg.disagreements.row.<id>`, `kg.view.save`, `kg.view.add-to-canvas`, `kg.view.export`,
`designer.stage.extract`, `designer.stage.review`, `designer.stage.check`, `designer.stage.write`,
`designer.stage.paragraph`, `designer.try.sample`, `designer.try.statement.<id>`, `designer.try.verdict.<id>`,
`reader.paragraph.translation-toggle`, `reader.paragraph.translation-label`. The children's identifiers are theirs.

## UX completeness

Every control of the screens above has a label, a help text, an accessibility label and identifier, and comes
through the String Catalog. A notice that asks for a decision (what an export will withhold; what is sensitive
and waits for a decision; what a look-up will send; which address a federated query or the Hub will be asked) is
a sheet on the window, never a strip. A community label's text is the community's and is never translated or
shortened by the app. In the matrix and the viewers nothing is told by colour alone.

## Questions for the owner

The thirty questions of the first two drafts and the nine of the second pass were answered on 2026-12-15 and
are "Owner rulings 2026-12-15" in part 1 (R1 to R40); R41 to R52 followed the same day. None is open after the
fifth pass (4 and 5 below were ruled by R45 and R46).

**Still open after the third pass** (facts to settle, each with what this spec does meanwhile; none blocks a row
of the Alpha order):

1. **Which matrix program's file is read.** *Ruled (R42):* a table of relations and Graphviz DOT; another
   format when a user brings a file.
2. **The two human experts before 1.0.** *Ruled (R41):* none is available; two independent AI reviews and
   machine validation stand in, and Step 4.13 is the gate.
3. **GLTFKit2's limits** (R34). Its own notes say it does not yet conform to all of glTF 2.0. *What the spec
   does:* Step 9.1 tests the conversion on the published sample models, and a file that does not convert stays
   stored, cited and exported, and says in words that it cannot be drawn. If too many fail, the alternative is
   Adobe's file-format plug-ins for OpenUSD (which read glTF), a much heavier dependency that would need its own
   approval.
4. **Grammatical Framework for the paragraph's frame** (#7822, point 17). *Ruled (R45, 2026-12-15):* CLDR is
   the base; Grammatical Framework is a measured spike, adopted only where the bake-off shows it helps.
5. **Pages of a real archive in the gold set, in a public repository.** *Ruled (R46, 2026-12-15):* they go in,
   labelled "uncorrected machine transcription", credited "Transcription: Fichero project (machine-read)" and
   cited by archive, series, signature and folio.

## Entities, things and places, part 1: the rulings, the one picture, lives, and from the page to a statement — Design Spec (#7819)

> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 1 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

### Owner rulings 2026-12-15

The owner answered the twenty-one questions of this spec's first draft and ten more, the same day. Each is
written into the line it governs; this list is the record. "As recommended" means the draft's recommendation was
taken; three were changed (R7, R14, R15).

| # | Ruling | Where it is written |
|---:|---|---|
| R1 | The knowledge work gets **two lanes**, one on Fichero Server and one on the app. | the retired roadmap data, phase `knowledge` |
| R2 | **Eleven kinds, once**, as a set; a project's own entity types of today become categories. "Any kind beneath thing" reads "any kind but person". | Alpha order rows 10 and 11; notes in `kg/people-and-lives.md` Steps 1.2 and 6.1, `kg/ontological-layer.md` Step 1.1, `kg/things-and-their-lives.md` Stage 1 |
| R3 | **One audit row per export and per publish.** This reverses, for exports, the ruling of 2026-09-19 that no list is kept. | `etp.rights.every-release-is-audited` |
| R4 | RDF speaks **CIDOC-CRM with Linked Art** as the main model, schema.org beside it. | "Data model as RDF" |
| R5 | The SPARQL graph stays on **the query library that ships**, measured; Oxigraph only if a project of 500,000 statements is slow. | `etp.ld.sparql-graph-is-kept-not-rebuilt`, Step 4.4 |
| R6 | **Federated queries are gated**: sources on in Settings, the owner and editors, what leaves shown first, never a living person's name or restricted material; off until built. | `etp.ld.service-is-refused-until-asked-for`, `etp.ld.federated-query-is-asked-for` |
| R7 | **Changed.** Community labels come in through a **connection to the Local Contexts Hub, now**: the community's or institution's own key, reading that Hub project's labels. Never typed by hand. Someone who knows Local Contexts still checks the section. | `etp.rights.hub-connection-reads-the-projects-labels`, Step 2.9 |
| R8 | **Sensitive by default:** human remains, and anything a community label covers; a project adds more. Read with R25: sensitive means "asks first". | `etp.rights.sensitive-by-default-asks-first` |
| R9 | **A source that is a thing** is linked to it; the source's custody is the last links of the thing's chain, marked as the institution's record; converted to statements later. | `etp.life.a-source-can-be-the-thing` |
| R10 | **Life events** for every kind are a seeded starter list the project edits. | `etp.life.events-for-every-kind` |
| R11 | **Agency** is exported as the source says it, never asserted. | "Data model as RDF", the row "Agent that is not a person" |
| R12 | **Authority links:** `skos:exactMatch` when confirmed; a proposed link is never exported; `owl:sameAs` beside it for one release. The review found two errors in what this ruling was asked on; **corrected by R32.** | the row "Authority link" |
| R13 | VIAF, the Library of Congress, Pleiades and GeoNames are **kept, after the owner's eight**. | `etp.authority.viaf-and-loc`, `etp.authority.pleiades-and-geonames` |
| R14 | **Changed.** The stratigraphic matrix is a **full editor**, not a table first. | `etp.arch.matrix-*`, Steps 8.5 to 8.8 |
| R15 | **Changed.** 3D also means **point clouds and reflectance (RTI) images**, in this spec. | `etp.model3d.point-cloud-*`, `etp.model3d.rti-*`, Steps 9.6 to 9.10 |
| R16 | **MARC is read; BIBFRAME and Dublin Core are written.** MARC out is not built. | `etp.lib.exports` |
| R17 | **Built with no home:** the whole-project graph is a scope of the graph view; Rebuild is a command with progress; the time-period stamp is retired once dated predictions land. | `etp.screen.whole-project-graph`, `etp.screen.rebuild-graph-is-a-command`, `etp.screen.time-period-stamp-is-retired` |
| R18 | The gazetteer's defaults stand: links proposed as a throttled recipe step; the living withheld from a published site. | "Places" |
| R19 | **Keep the knowledge milestones and add `entities-things-and-places`.** | the GitHub plan |
| R20 | **One search, three ways** of writing it (Ask, Keyword, Graph); tokens carry over. | "Searching the graph" |
| R21 | Show Query **says which parts are Fichero's own functions**; Export offers the search "as a portable query". | `etp.search.compiles-to-sparql-by-one-function`, `etp.search.every-search-opens-saves-reruns-and-exports` |
| R22 | **Alpha 1 has no fixed date.** It ships when the first taxonomy and knowledge screens land: kinds, cards, Suggested, the paragraph. (It was 20 December.) | the retired roadmap data phase-1; the Alpha order's first cut |
| R23 | **The issue sweep is applied directly** by the manager: an issue already fixed, a duplicate or a stale one is closed with its evidence and a comment giving the reason. | the GitHub plan |
| R24 | **A valuation is an attestation, not a transaction.** The **confidence target** may be lowered by a project, never below 80 in 100, and an export states the target. | `etp.life.events-for-every-kind`; the row "The export itself" |
| R25 | **Rights are enforced inside Alpha:** sensitivity, the gate at export, publish and the API, and the audit row land with Alpha's export. | Alpha order rows 27 to 32, above the first export (row 37) |
| R26 | **Community labels inform only:** they are shown and travel with the data; the historian decides. A label never blocks by itself. | `etp.rights.community-labels-are-carried-never-invented`, `etp.rights.sensitive-by-default-asks-first` |
| R27 | **The SPARQL endpoint** answers this Mac and paired devices and collaborators only; a public site gets a static RDF export. | `etp.ld.endpoint-is-not-public`, `etp.ld.public-site-gets-a-static-export` |
| R28 | **The base address** of exported data is set by the project; the default is a stable address scoped to the project, and the export says which. | `etp.ld.base-address-is-the-projects` |
| R29 | `../source/structured-data.md` **Steps 2.5 and 2.6 stay early**, beside the taxonomy. | Alpha order rows 15 and 16 |
| R30 | **Outside look-ups** never send a living person or a restricted or sensitive item automatically; by hand only, showing first what is sent. | `etp.authority.nothing-restricted-is-sent-unasked` |
| R31 | **Strands are an open list.** Ownership, custody and location, and use are a seeded starting set ("someone else might have different questions"); a project adds its own lines of enquiry about a thing, each with its events and its RDF pattern; ownership is shown first by default; the life view and search treat an added strand like a seeded one. | `etp.life.strands-are-a-seeded-open-list`, `etp.life.an-added-strand-is-a-chain-like-any-other`, `etp.screen.strands-are-added-and-renamed`, Steps 3.3 and 3.4 |

**The last nine (about 21:00), on the questions of the second pass, and one addition.**

| # | Ruling | Where it is written |
|---:|---|---|
| R32 | **A confirmed authority link on an entity is `la:equivalent`.** This corrects R12, which was asked on a wrong premise. | the row "Authority link"; `gazetteer.links-proposed-confirmed` |
| R33 | **The CIDOC-CRM and Linked Art mapping and the Local Contexts handling are reviewed now, by the spec's author, against the published standards; a human expert reviews before 1.0.** | "Reviewed 2026-12-15" under "Data model as RDF" and under "Rights"; `etp.ld.mapping-is-expert-reviewed-before-1-0`, Step 4.13 |
| R34 | **A glTF converter is approved as a dependency.** | `etp.model3d.is-a-source-kind`: GLTFKit2 |
| R35 | **Readers for LAZ and E57 are approved as dependencies.** | `etp.model3d.point-cloud-is-a-source-kind`: laspy with lazrs; pye57 |
| R36 | **A matrix made elsewhere is read** from a table of relations (CSV) and from the single most-used program's file; others on request. | `etp.arch.matrix-imports`, Step 8.9 |
| R37 | **Each of the four built things with no home gets one; nothing built is dropped:** inclusion in a project's graph, comments on names and statements, the second SPARQL door, the speaker views. | `etp.screen.inclusion-in-a-projects-graph`, `etp.screen.comments-on-names-and-statements`, `etp.screen.second-sparql-door-is-a-documented-alias`, `etp.screen.statements-by-speaker`, Steps 1.10 to 1.13 |
| R38 | **The tidy-ups are done:** the two card lines reworded, the two knowledge lanes leave `rotate:`, the two empty milestones are listed to close. | `kg/kg-entities-and-statements.md`; the retired roadmap data; the GitHub plan |
| R39 | **Alpha 1's Suggested shows the suggestions already built;** the new predictor replaces them later. | `etp.screen.suggested-shows-what-is-built`, Step 1.14; Alpha order rows 25, 89 and 90 |
| R40 | **Sensitive, and nobody there to ask: hold.** The outside look-up (or the export, or the answer) is skipped for that item, and the item goes on a "Waiting for You" list. | `etp.rights.sensitive-by-default-asks-first`, `etp.authority.nothing-restricted-is-sent-unasked`, `etp.rights.seen-and-set-in-the-app` |
| #7822 | **The paragraph says who says so** (owner's review of real output, 2026-12-15: "En 1736, sanó a un niño enfermo" stated as fact). Attribution, disagreement, agency that is not a person's as the source states it, the tables for French, Portuguese, Italian, German, Latin and Arabic, and lives in more than one language: first queued as four steps in the lane `kg-paragraph`; **restructured the same day** after the critical review: the extraction that feeds the paragraph is designed in "From the page to a statement" and its steps are Alpha rows 22.1 to 22.81, above the paragraph. | "Lives of everything", the parts table; "From the page to a statement"; Alpha order rows 22.8, 22.22, 22.25 and 26; Alpha 1's acceptance |
| R41 | **No human experts are available; this corrects R33.** Before 1.0 the CIDOC-CRM and Linked Art mapping and the Local Contexts handling each get **two independent AI reviews** (two separate sessions, neither shown the other's findings), and **machine validation in the tests**: the Linked Art JSON-LD shapes and the CIDOC-CRM RDFS. (The owner, 21:05: none available; the manager's ruling on how.) | `etp.ld.mapping-is-expert-reviewed-before-1-0`, Step 4.13 |
| R42 | **A matrix made elsewhere is read from a table of relations (CSV edge list) and from Graphviz DOT**, which matrix programs widely export; another format when a user brings a file. This settles R36's "most-used program". (The owner had no view; the manager's ruling.) | `etp.arch.matrix-imports`, Step 8.9 |
| R52 | **The Statements recipe, in plain words.** "We can't call it that. But need good UX." The recipe is named Statements; "SVO" appears in no screen, help or menu (code may keep its names). Its stages: Find statements; Check statements (second opinion); Check the write-ups; Ask me. Its options and defaults: what to look for (all); second opinion (local); check the write-ups (biographies); corrections (always ask); new categories (freely); language of write-ups (both); when to run (every import). A progress line for each folder. | part 2, "The Statements recipe, in plain words"; `etp.recipe.the-statements-recipe-in-plain-words`; Step 11.92 |
| R51 | **Render, review, repair.** "Can't we do this to improve the graph?" "We can do UX for this. Or as part of the recipe step for statements." Both. The deterministic outputs (the biography first) are read by a review model beside their pages; every finding caused by the graph becomes a typed, evidenced proposal of a fix in the one review queue; accepted fixes are revisions, the output is made again, and the loop repeats until nothing new is found. A finding caused by a template goes to the renderer, not the graph. It is the recipe stage Review against outputs, after Extract and Review, in the default automatic run; asking is the default, accepting above a threshold a setting. In the app a flagged sentence carries a mark and is fixed where it is read. Alpha 1 has the stage and the marks on biographies. | part 2, "Render, review, repair"; `etp.recipe.outputs-are-reviewed-and-findings-become-graph-fixes`; Steps 11.88 to 11.91 |
| R50 | **Biographies, in sentences.** "Also interesting is as sentences and paragraphs. Graphics are cool. But biographies are useful for historians." "Biography is the word": a biography is a first-class deterministic output for an entity of every kind (people, groups, places, things, buildings, land, images, spiritual beings; for an object it is what museums call provenance): a head, the sources' forms of the name, a sentence for each statement by document in order of date with a source number, attribution, whom they appear with, doubtful readings, a numbered list of sources. Templates are keyed by kind of event and role for each language; where none fits the source is quoted. Gender is never guessed. A biography is built only from a resolved entity, never from a search by name; a class of things has a category summary instead. It is at the top of every entity's page, with a language switch, Copy and export; Alpha 1 has it. | part 2, "Biographies, in sentences"; `etp.out.a-biography-is-made-from-the-graph`; part 1, five lines of the shape; Steps 11.85 to 11.87 |
| R49 | **Two built-in sets of views, for any graph.** "These are views for any graph." Read the Graph (the network with the entity's panel, who did what, a page beside its statements, the timeline of documents, flows, sequence strips, values by category, the vocabulary in use) and Graph Health (counts, statements failing the generic checks, entities with kind problems, entities in no statement, undecided proposals, the old layer against the new run). Generic, deterministic, every mark opening its statement and source; each a screen reached from Knowledge and from every folder's Overview; the engine serves one endpoint of data for each view, the app draws natively, and the same data is exported as CSV, DOT and an HTML report. Graph Health and the network with its panel are in Alpha 1. | part 2, "Two built-in sets of views, for any graph"; `etp.view.built-in-views-work-on-any-graph`; Steps 11.80 to 11.84 |
| R48 | **Automatic, and where you look.** "Should we be able to do lots of this automatically in the UX?" Yes. Adding sources runs the project's default knowledge recipe in the background (transcribe, extract, review, check, write), on a local model unless a cloud model was chosen and under the cap, with progress and an estimate; a re-run does only what changed and keeps every decision; a project setting says run everything automatically (the default), extraction only, or ask first. The results are where a person looks: the document's Inspector, an Overview page for every folder that updates as runs finish, the entity's page, and search. One review queue holds everything that needs a person, decided in bulk and undoable. A finished folder is announced with its counts. The Recipe Designer is optional: the defaults work unopened. | "Automatically, and where you look"; `etp.auto.*`, `etp.review.one-queue-for-what-needs-a-person`; Steps 11.60 to 11.67 |
| R47 | **A model may add a category when nothing fits; this supersedes the ruling of 2026-11-30 that a model proposes no category.** "It can invent if need be, or it's allowed to." Reuse comes first (the project's tree, then the starter trees it accepted); a new category is made only when neither fits, under the best parent, named in the project's language, marked "made by <model>, <date>, because <reason>" with the items that prompted it. It is usable at once and shown with a "model-made" mark, its members counted apart and absent from the historian's counts until accepted (**amended 2026-12-22, #8479, by `graph.types.counts-are-kept-apart` in `kg/generic-graph.md`, which also extends R47 to event kinds, relation types and roles; kinds of thing stay the closed list**); the person can accept, rename, merge, move or delete it (its members go back to the sources' word), all undoable and kept in the category's history. A project setting: models may add categories freely (the default), only with my approval, or never. Kinds stay the closed list. A person is never in a tree of things. | "Extraction speaks the taxonomy"; `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`; `kg/ontological-layer.md` (dated note; `ontology.things.categories-are-the-historians`); Steps 11.42, 11.68, 11.44 |
| R46 | **The six pages of the Temporalidades in the gold set go in the public repository** (decided by the manager, to whom the owner left it), labelled "uncorrected machine transcription", credited "Transcription: Fichero project (machine-read)", cited AGN Bogotá, Temporalidades SC.57 with signature and folio, with no personal name. | `etp.extract.gold-set-spans-domains-and-languages`; Step 11.7 |
| R45 | **The paragraph's frame: CLDR is the base; Grammatical Framework is a measured spike** (decided by the manager, to whom the owner left it; it settles #7822 point 17). CLDR gives dates, lists, numbers and plural rules for about a hundred languages, is maintained and already shipped, is freely licensed, and fits "the frame only, the source's words untouched". Grammatical Framework is adopted for a language only where the bake-off shows it helps. | `etp.para.the-frame-comes-from-published-locale-data`; Step 11.24 |
| R44 | **Deterministic views.** "We also want deterministic graphs, tables, etc. Ways to visualize this information. Make sense of data." Every view is derived from the statement graph by a query, with no model, and every cell, point, node and edge opens its statements and their words on the page: tables for each kind of event, charts, a pivot, the network, the timeline, the map, the matrix, the life of an entity and a view of disagreements; saved, placed on the canvas, and exported as an image, as CSV and as the SPARQL that made them. Built on what exists; nothing dropped. | "Making sense of it: views"; Steps 11.32 to 11.39; Alpha order rows 22.35 to 22.41 and 73.1 |
| R43 | **Extraction is by a model, into a richer statement shape, and a review model second-guesses it; Fichero is a general tool.** "Don't hand do stuff for any one source. Use models. Extract. Review. But we need richer kg." "We're making a generic tool." No hand-written rules or formulae for a source or a genre are the base of extraction. A model extracts events with roles, who says so, modality, denials, dates with precision and calendar, status and occupation as worded, things with quantity, material and condition, valuations as attestations, kinship, the hierarchy of places, the name as written, and the document's kind, folio and signatures; a review model, one call a page, keeps, fixes or rejects each statement with a reason. Genres are **guidance** in the prompt, on an open list a project extends (as strands are, R31), and coverage in the gold set; never code. Deterministic code is kept only for checks that hold for every source: grounding by offsets, reading dates, amounts and their arithmetic, the living-person check, and who proposed and reviewed. The parser tier that ships stays as an optional, cheap proposer. The gold set measures and is never turned into rules; it spans several domains and languages, the owner's own pages one part of it. A model on this Mac by default, a cloud model when the person chooses; what fits on a Mac with 8 GB is said. Nothing in the shape, the prompts or the paragraph assumes the owner's own corpora. **Language agnostic** ("Language agnostic."): extraction, review, the shape, the checks and the paragraph work for any language and script (Latin, Arabic and other right-to-left scripts, Chinese, Japanese and Korean, Cyrillic, Greek, Devanagari); the structure stored is language-neutral and the source's words stay as written in their own script; no code is English-only. And it is **in Fichero, the knowledge graph and the Recipe Designer** ("get it into fichero and the kg and recipe designer stuff"): the path is a recipe a person sees and changes, stage by stage, tries on a sample page, and compares. | "From the page to a statement"; Steps 11.1 to 11.31; Alpha order rows 22.1 to 22.81 |

**R8 and R26 read together.** A label informs and never restricts. An item a label covers is, by default,
*sensitive*, and sensitive means one thing only: **before it leaves the project, Fichero asks a person.** The
person may include it, leave it out, or show something in its place; the answer is theirs and is recorded. So a
label can make Fichero ask; it can never make Fichero refuse.

### Intent (the design)

A historian can open any entity the sources name, of any kind, and (a) see what kind of thing it is, in whose
words; (b) sort it into their own nested categories and read the card those categories give it; (c) read its life,
every line sourced, with its chain of holders and its gaps; (d) see it on a map, modern or historical; (e) open the
evidence, which may be a page, a region of a map, a point on a 3D model, a find from a layer or a library record;
(f) ask any of this in SPARQL and export it in open standards; and (g) see and set whose it is and what may leave.
The engine owns the records (`fichero-server/src/fichero_server/models/knowledge.py`, `models/node_prototypes.py`,
`models/rights.py`, `knowledge/places.py`, `knowledge/triples.py`); the app shows them in the homes that exist (the
Entities table, the Inspector, the Reader's life page, the map views). No model writes a kind, a
transaction, a link of a chain or a rights label: a model may propose, labelled, and a person decides. A
category is the one thing a model may add, when nothing in the project's trees fits and the project allows it
(R47), marked as the model's until a person decides.

### What the person sees

**Where it lives.** No new window (owner, 2026-12-09). (1) The project's **Entities row in the sidebar** opens the
Entities table: every entity of every kind, with columns from its card, grouped by kind or by category, filtered
to places (the gazetteer), to people and bodies (the name list), to books, to finds. (2) Selecting an entity shows
it in the **Inspector**: kinds in whose words, categories, the card, other names, authority links, Suggested, and
Rights. (3) Opening an entity (Return, or a double click) shows its **life page in the Reader**: the card at the
head, the sections of sourced lines, the chain, the relations, the track on a map. (4) The **search field** in the
toolbar finds any of it, by keyword, by a question or by a query built with tokens; Show Query opens the SPARQL
console. (5) **File › Import** brings in library records, an excavation's registers, 3D models, point clouds and
reflectance images; **File › Export** writes the graph, a selection or a search result, and says first what rights
will withhold and what waits for a decision. (6) **Settings › Knowledge** lists the outside sources, on or off, the
connection to the Local Contexts Hub, and the standing curation rules. (7) A trench or a site opens its **matrix**
in the Reader, drawn and edited there.

**Step by step.** A historian finds names with the recipe's own step. They open the Entities table, group it by
kind, and see things the recipe could not sort under "Known by the sources' word". They select several, choose
Knowledge › Change Kind…, tick Object. They add a category "Altar furniture" under Your types, then "Candlesticks"
beneath it, and drag the candlesticks in; the category's fields appear on each card. They open one: its page shows
three mentions, a proposed fourth with its reasons (Accept, Reject, Cannot Tell), a pawn of 1690 with who and to
whom, and a chain with a gap of eighteen years. They click the gap and choose Search for This Gap, which fills the
search field with tokens. They mark a devotional image sacred in the Inspector's Rights section; the next export's
sheet says "1 thing and 4 statements withheld: sacred or ceremonial".

**States.** Empty: a project with no names says "No entities yet. They appear as names are found on your pages."
and the table still lists Fichero's kinds and the seeded types; an entity with no events says "No events recorded
for this yet." and a chain with no transaction says so in place of a line; a search that finds nothing says which
token held nothing. Loading: a progress line; rows and lines already shown stay. Error: the reason inline with Try
Again; a refused change (a model's account, a fixed kind, a restricted item) is an alert that says why. Restricted:
"Restricted: 1 thing is not shown" with the reason where the rights record allows the reason to be said; where the
mark's choice of what to show is "nothing", neither the item nor the count is shown to a caller who may not know
it exists.

**iPhone and iPad.** The table, an entity's Inspector, its life page, its track and the 3D viewer are read on
both; kinds, categories, rights and decisions on proposals are edited on iPad and the Mac; import and export are
on the Mac and iPad.

**Acceptance.** The walk under "Acceptance" below: four of the six worked examples at Alpha, the book and the find
with their stages.

### The one picture

#### What an entity is sorted by

The whole taxonomy is defined in **one place, `kg/ontological-layer.md`** ("The entity taxonomy, in one place"; the
owner's ruling of 2026-12-13). This spec keeps it there and copies none of it. In short, for orientation only:

| Level | Whose | Shape | Canonical lines |
|---|---|---|---|
| **Kind** | the app's, a closed list | person, place, organisation, event, document, object, building, land, image, nature, spiritual being, or no kind; an entity carries a **set** | `ontology.kinds.small-closed-set`, `ontology.kinds.beyond-people`, `ontology.kinds.an-entity-has-a-set-of-kinds` |
| **Category** | the project's | **nested trees**, of things and of people; an entity may be in several | `ontology.things.categories-are-the-historians`, `proto.taxonomy.*` (`../source/attributes-and-prototypes.md`, section 8) |
| **Fields** | the category's | the card: each category adds fields, a child category inherits its parent's (the cascade) | `proto.entity.*`, `proto.taxonomy.several-categories-fields-merged`, `kg.card.*` |
| **Kind of event, type of relation** | the project's | lists a person extends | `ontology.events.kinds-are-the-sections`, `ontology.relations.one-list-the-person-extends` |
| **The sources' own category** | the sources' | the word as written, in its language, never edited | `ontology.sources.categories-in-their-own-words`, `ontology.kinds.source-category-stands-without-a-kind` |
| **Role** | one statement's | a position in one act, not a sort of entity | `ontology.role.is-a-position-in-a-statement` |

Three rules hold across every level, each owned by `kg/ontological-layer.md`: **a hybrid is one entity** with
several kinds (`ontology.kinds.hybrid-is-first-class`); **an agent may be of any kind**, recorded as the source
states it and never asserted by Fichero (`ontology.agency.any-kind-fills-the-agent-role`,
`ontology.agency.recorded-as-stated-never-asserted`); and **a person is never sorted under a thing**
(`kg.card.person-is-never-under-thing`).

Worked through the owner's two examples: "textiles › clothes › shirts" and "altar furniture › candlesticks" are two
paths in the project's tree of things. A candlestick's card has the fields of altar furniture (the altar it stood
on, the church) and of candlesticks (material, weight, pair or single). A source that calls it "un blandón de
plata" keeps that word beside the historian's category; neither replaces the other.

#### What exists today (read at `6bb7e3a4c`, 2026-12-15)

| Capability | Fichero Server | Tests | In the app |
|---|---|---|---|
| One fixed type per entity (person, location, organization, event, concept, citation, other); an entity's address in RDF is `https://fichero.app/entity/<id>` (`knowledge/triples.py`) | `EntityType`, `models/knowledge.py` | fichero-server/tests/unit/db/test_knowledge_models.py | the Type column and filter of the Entities table; `EntityKindBlock` (not mounted) |
| A project's own entity types | `GET/POST/DELETE /api/libraries/{lib}/entity-types` | fichero-server/tests/unit/db/test_library_entity_types.py | only in the Find Names step's settings |
| Classification values (the store the category trees use), audited and undoable | `api/routes/document/classifications.py` | fichero-server/tests/unit/api/test_routes_classification_ontology_actions.py | prototypes and attributes of nodes |
| Merge, split, undo and audit of an entity | `api/routes/kg/entity_curation.py` | fichero-server/tests/unit/kg/test_kg_dedupe.py, fichero-server/tests/unit/kg/test_mutations.py | the Entities table (merge, split, bulk curation) |
| A place's names and geometries over time; a place as of a date; Linked Places export | `knowledge/places.py`, `knowledge/linked_places.py`, `GET /api/entities/{id}/place`, `/linked-places` | fichero-server/tests/unit/api/test_places_over_time.py, fichero-server/tests/unit/api/test_places_export_as_linked_places.py | none for as-of or the export; `KGMapView`, `KGScopeMapView` and `DatasetMapView` draw places |
| One table of outside authorities with canonical addresses (Wikidata, VIAF, Library of Congress, Pleiades, Getty TGN, GeoNames, World Historical Gazetteer), offered by entity type | `knowledge/authorities.py` | fichero-server/tests/unit/knowledge/test_authorities_per_type.py | the Wikidata enrich sheet only; `EntityAuthorityLinkSheet` is written and not mounted |
| Wikidata look-up: preview and import | `knowledge/wikidata_enrich.py` | fichero-server/tests/unit/kg/test_wikidata_enrich.py, fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py | the enrich sheet, from the Entities table |
| A SPARQL query, read-only, over names and statements, on a graph cached per project by the key the network graph uses (#992: about 50 ms warm at 200,000 triples; any write rebuilds it whole); example queries; RDF export as N-Triples, Turtle, JSON-LD and RDF/XML. The request check refuses updates and **does not refuse `SERVICE`** | `api/routes/kg/sparql.py`, `knowledge/triples.py` | fichero-server/tests/unit/api/test_routes_kg_sparql.py, fichero-server/tests/unit/kg/test_jsonld_export.py | the SPARQL console (`KGQueryStore`); no menu item for the export |
| A rights and consent record on a project, a source or a segment, with open labels, a restriction naming who may see, and model use; passed down and only tightened; enforced, in part, by the one permission check (reads; the export filter, model use and "restricted is said" are not built) | `models/rights.py`, `api/routes/document/rights.py`, `security/authz.py` | fichero-server/tests/unit/api/test_rights_records.py, fichero-server/tests/unit/security/test_rights_enforcement.py | none |
| Bibliography import (BibTeX, RIS, CSL JSON) | `bibliography/importers.py` | the bibliography tests | partly (`export/citations-and-bibliography.md`) |
| How many independent sources back a fact | `api/routes/kg/triangulation.py` | fichero-server/tests/unit/kg/test_triangulation.py | none |

Not built at all, in the engine or the app: a set of kinds; kinds beyond the first seven; category trees on
entities and the card; transactions and the chain; a life page for any kind; a 3D model, a point cloud or a
reflectance image as a source; archaeological records; library records beyond a citation; an RDF mapping beyond
schema.org classes and Fichero's own predicates; an authority link in any RDF export (Linked Places writes
`exactMatch`, `knowledge/linked_places.py`; nothing writes `owl:sameAs`); a gate on federated queries; rights on an
entity or a statement; rights statements from the shared vocabularies.

### Lives of everything

The model of a life is **one, for every kind**, owned by `kg/ontological-layer.md` ("One model of a life, for
every kind": record, page, band, relations, chain; `ontology.life.one-model-for-every-kind`,
`ontology.life.band-and-chain-for-any-kind`). The parts are owned once each:

| Part | Owner |
|---|---|
| The record (mentions add up; same-entity links are proposals a person decides) | `kg/people-and-lives.md` section A; a thing's own reasons, `things.record.*` |
| The page (sections of sourced lines; no model prose) | `kg/people-and-lives.md` section C and I; as text, `kg/kg-paragraph-realisation.md`. **The paragraph says who says so** (#7822): what a source states is attributed to it ("según el libro de milagros, sanó a un niño"), never stated as fact; agency that is not a person's is always attributed (R11); where sources disagree the paragraph says so in one sentence; names are said once and then shortened without guessing a gender; and it is written from tables for Spanish and English, and for French, Portuguese, Italian, German, Latin and Arabic, including a life whose sources are in more than one language. These are that spec's lines (its Stages 2 and 3; doubt as attribution is its Step 2.4, #6839), first queued as #7822's four steps; this spec restates none of them and puts them in the Alpha order (row 26). What the paragraph needs from extraction before it can do this (a statement that holds who says so, a label for each source, attribution that survives a person's confirmation) is "From the page to a statement", Alpha rows 22.1 to 22.81 |
| Transactions (sale, gift, bequest, pawn, loan, theft, loss, move, valuation) as events with roles | `kg.card.transaction-is-an-event-with-roles` (`kg/kg-entities-and-statements.md`, section L); the seeded kinds, `things.transaction.*` |
| The chain (who held it, in order, recorded passages and gaps, forks where sources disagree, three strands: owner, keeper, place) | `things.chain.*` (`kg/things-and-their-lives.md`) |
| Suggestions (a likely link, a lost record, an inferred date), never drawn as fact | `kg/kg-predictions.md` |
| What the historian thinks of it | `kg/hermeneutic-layer.md` |

What this spec adds to lives is small: events for the kinds the seeded lists do not reach, the link between a
source and the thing it is, strands a project adds, and the six worked examples as acceptance fixtures.

**Strands are lines of enquiry, and the list is open** (owner, R31, in the owner's words: "perhaps someone has
other things to add. I'm just interested in these questions, but someone else might have different questions").
`things.chain.three-strands` gives a thing's chain three strands: owner, keeper and place. The owner's own
questions are ownership, custody and location, and use. So the seeded set is **ownership, custody, location and
use**, ownership shown first, and it is a starting set: a project adds a strand of its own (the history of a
thing's valuations, its conservation, its ritual use, its display), says which kinds of event belong to it, and
the life page, the band, the search and the export treat it exactly as they treat the seeded ones.

#### Worked examples, end to end

Each is a fixture and an acceptance walk (`etp.life.worked-examples-are-fixtures`). Each names the lines that carry
it, so a reader can see that no example needs a model of its own.

1. **A devotional image.** Three pages call one thing an image, a saint and an owner of land. One entity, kinds
   object and spiritual being (a hybrid; the same fixture and the same words as `kg/ontological-layer.md`'s
   acceptance, "Object · Spiritual being"), the sources' three words kept. The saint as a historical person, where
   the project has one, is a second record joined by a link (ruled 2026-12-09). A source says it healed (a
   statement with the image as agent, attributed to that source); a will leaves it to a confraternity (a bequest:
   owner changes); a record has it carried to another church (a move: place changes); a lawsuit is brought over it
   (a party). Its chain shows the confraternity as holder with a gap before. It is drawn at both churches on the
   map. Its community's label is shown with it and travels with it; because a label covers it, an export asks
   first; the historian marks it sacred, so a published site shows its record without its image.
2. **A candlestick (altar furniture).** A line in a church inventory of 1650, a valuation in a visit of 1672, a
   pawn in a notary's act of 1690. Category "altar furniture › candlesticks", with that category's card. Three
   mentions joined by proposals the historian accepted, with the thing's own reasons (description, material,
   weight, holder, place). The valuation confirms a holder and makes no link of the chain; the pawn changes the
   keeper and not the owner.
3. **A house.** Bought, rented, mortgaged, left to a daughter, sold again. Kinds building and, where the sources
   treat the house as a lineage, organisation (a hybrid; `ontology.kinds.hybrid-is-first-class`). Rooms are parts
   (`kg.card.parts-are-links`). Its plot is drawn on a georeferenced town plan; the chain is ownership, the rents
   are custody.
4. **A book (a library entry).** A library's record is imported: the work, the edition and this copy. The work is a
   reference; the copy is a thing with a life (`kg.card.book-copy-and-work`, `etp.lib.*`): an ownership
   inscription on its title page is a mention, a sale catalogue of 1820 a transaction, the library's accession its
   last link. The scanned pages of the copy are a source in the project, and the source is linked to the thing it
   is (`etp.life.a-source-can-be-the-thing`).
5. **A person.** As `kg/people-and-lives.md` gives it: the record from mentions, the biography page, relations,
   the life band. Here the person is the confraternity's steward who received the image and pawned the
   candlestick, so each life opens the other.
6. **An archaeological find.** A glazed sherd from context 1042 of a trench, with coordinates. The find is an
   object; the context is a place within the site; the excavation is an event with the excavator as agent
   (`etp.arch.*`). The context lies below context 1040 and above 1051. The find's life starts with its finding,
   goes on to the store that holds it, and may reach back: the historian links it, as a proposal, to "loza" in an
   inventory of the house that stood there. A photograph and a 3D model of the sherd are its evidence.

#### Behaviours: lives

- `etp.life.worked-examples-are-fixtures` — **[GAP]** (#7819) the six worked examples above are six fixture
  projects, in the language of their sources (the categories of the first four are in Spanish), each with an
  acceptance test that walks it on Fichero Server (the record, the kinds and categories, the events with their
  roles and pages, the chain with its gaps, the place) and a click-around test in the app. Four are Alpha's (the
  image, the candlestick, the house, the person); the book's is made with Stage 7 and the find's with Stage 8. A
  step that builds a line of this picture runs the examples it touches. *Use:* the examples are the owner's own
  cases, so "done" means a historian's case works, not that a route answers. *RDF:* each fixture's export is
  checked against the mapping table. *Test:* test_etp_worked_examples.py.
- `etp.life.a-source-can-be-the-thing` — **[GAP]** (#7819; ruled R9) a source in the project (a scanned book, a
  photographed object, a 3D model, a map) can be linked to the entity it is a picture or a copy of, by a link a
  person makes or accepts; the entity's page then shows the source as "this thing itself", apart from the sources
  that merely mention it, and the source's own custody (`Document.provenance_chain`: filed, copied, scanned) is
  shown as the last links of the thing's chain, marked as the holding institution's record and never counted as
  a transaction a source states. Turning that custody list into statements sourced to the catalogue record is
  later work, done when catalogue records import as sources (Stage 7). *Use:* a book historian reads a copy's
  life and turns its pages from the same page. *RDF:* the row "A picture, a model or a scan of a thing" (the
  file's visual item `crm:P138_represents` the thing); a written source about it `crm:P70_documents` it; for a
  digitised copy, the source `crm:P130_shows_features_of` the copy. *Test:*
  test_source_is_the_thing.py.
- `etp.life.events-for-every-kind` — **[GAP]** (#7819; ruled R10, R24) the seeded kinds of event reach lives that
  are not a person's or a movable thing's: made, repaired, altered, consecrated, destroyed (a thing or a
  building); founded, renamed, merged, dissolved (an organisation or a place); found, excavated, accessioned,
  deaccessioned, restituted (a find or a museum object); appeared, venerated, processed (an image or a spiritual
  being, as the source states it). It is a starter list: the project renames, adds and retires. Each says what it
  changes (existence, name, owner, keeper, place or nothing) and its roles, as
  `things.transaction.kinds-are-seeded` does for transactions. A valuation and an inventory line change nothing:
  each is an attestation that names a holder, never a transaction and never a link of a chain. *Use:* the life
  band of a church or a confraternity has a beginning and an end. *RDF:* the table in "Data model as RDF"; every
  event carries its kind. *Test:* test_event_kinds_for_every_kind.py.
- `etp.life.strands-are-a-seeded-open-list` — **[GAP]** (#7819; ruled R31) a project has a list of strands: the
  seeded four (ownership, custody, location, use) and any it adds. A strand has a name, a sentence saying what
  question it answers, the kinds of event that belong to it, which role of those events is the one the strand
  follows (the owner, the keeper, the place, the user, the conservator), and whether a passage with no record is
  a gap in it (true for ownership, custody and location; a project chooses for its own). Adding, renaming,
  reordering and retiring a strand are audited, undoable actions; a seeded strand can be renamed and hidden,
  never deleted; retiring a strand keeps its events. No model adds a strand or assigns an event to one. The three
  strands of `things.chain.three-strands` are the first three of this list, unchanged; "use" is new. *Use:* a
  conservator follows what was done to an altarpiece, and a historian of devotion follows when it was carried in
  procession, each as a chain with its pages and its gaps. *RDF:* the row "A strand of a life". *Test:*
  test_strands_are_an_open_list.py.
- `etp.life.an-added-strand-is-a-chain-like-any-other` — **[GAP]** (#7819; ruled R31) for any strand, seeded or
  added, the chain read returns its links in order, recorded passages and gaps, and forks where sources disagree,
  by the one computation of `things.chain.computed-from-accepted-transactions`; the life page draws it as a
  strand with the seeded ones (ownership first unless the project reorders), the life band can be coloured by
  it, the Graph search has a token for it ("strand: conservation · has a gap"), and the exports carry it. An
  entity of any kind may have strands, not only a movable thing. *Test:* test_chain_for_an_added_strand.py,
  StrandsOnLifePageTests.swift.

### From the page to a statement

**Why this section exists.** On 2026-12-15 the owner read real output (#7822, #7823) and a critical review read the
plan (#7822 to #7825). The verdict was "build with changes": the paragraph's design is sound, and the extraction
behind it could not hold what the sources say. A triple has nowhere to put "before the notary", "the witnesses
said", "never", "on the tenth of March, in words", "eight pesos each". The gate that was to check a statement
against its page accepted words found anywhere on the page, in any order. The date check dropped every date
written in words. And a person's confirmation removed the attribution with the hedge. This section is the one
design for all of it. It adds to the children and replaces nothing built: the statement record, `speaker_*`,
`attribution_chain`, `claim_recorded_at`, the clause tier, the cleanup, the paragraph and its tables all stay.

**The owner's rule for it (R43).** Fichero is a general tool. Extraction is done by a **model**, into a **richer
statement shape**; a **review model** then second-guesses every statement against the page; and **deterministic
code is kept for the checks that hold for every source** (is this span really on the page, what date do these
words give, do these figures add up, may this name be sent to a model, who proposed and who reviewed). Nothing in
the shape, the prompts, the checks or the paragraph assumes one corpus, one language or one kind of archive: the
same path serves a notary's register, a parish book, a lawsuit, an excavation's context sheets, a museum's
catalogue cards, an interview with a living person, a novel, a newspaper and a field scientist's notebook. No
code reads a genre's or a source's formulae; what a will, an inventory or a context sheet usually holds is
**guidance** given to the model, in a list of genres a project extends.

#### Prior art, and what is taken from each

The shape is not invented. Each part comes from a published model, taken as far as it serves a historian and
no further; the class and property names below are checked against the pinned version of each vocabulary by
the mapping test (Step 4.1), and RiC-O and the Wikibase model were not re-read word for word in this pass.

**CIDOC-CRM and Linked Art: events with roles.** *Taken:* what happened is an event (`crm:E5_Event`; an act of
people a `crm:E7_Activity`; a change of owner a `crm:E8_Acquisition`), and each participant is tied to it by a
property that says its part (`crm:P14_carried_out_by`, with the role itself by `crm:P14.1_in_the_role_of`
through the property class `crm:PC14_carried_out_by`; `crm:P22_transferred_title_to`, `crm:P7_took_place_at`,
`crm:P4_has_time-span`). *Not taken:* CIDOC-CRM's own voice. It records that the event happened; Fichero
records that a source says so, so the event is always reached from its statements and never stands alone
(`fichero:statedBy`); and `P14` is never written for an agent that is not a person or a group (R11). *Export:*
the rows "Role in an event", "The kind of any event" and the event rows of "Data model as RDF"; a SPARQL query
walks from the event to its roles and from each role to its page.

**The factoid model of prosopography: attributed by default.** The Prosopography of Anglo-Saxon England and
the other databases built at King's College London record not "X was Y" but "source S says X about Y": a
factoid is an assertion by a source, and two sources that disagree are two factoids, both kept. *Taken:* that
is exactly a Fichero statement, and it is why the paragraph attributes by default and why a confirmation never
turns a factoid into a fact. *Not taken:* the factoid model's fixed types of factoid (office, kinship,
possession) as a closed schema; Fichero's relations and event kinds are the project's lists. *Export:* the
`rdf:Statement` with its source and the act of stating it (`crm:E13_Attribute_Assignment`); "who says X about
Y" is one SPARQL pattern over `rdf:subject`, `fichero:saidBy` and `fichero:sourceDocument`.

**The Wikibase data model: a statement with qualifiers, references and a rank.** Wikidata's statement is a
main value with qualifiers (when, where, in what role), references (where it is stated) and a rank (preferred,
normal, deprecated). *Taken:* qualifiers, as the date, place, amount and role of a statement that states no
event (`kg.qualifier.qualifiers-are-not-edges`); references, as the spans; and the rule that a doubted or
refuted statement is kept and marked, not deleted. *Not taken:* rank as a field. Fichero has a curation state
and `contradicts` links, and it never calls one source's statement "preferred" over another's on its own; that
judgement is the historian's, in the hermeneutic layer. *Export:* for a consumer that wants ranks, a rejected
statement is written deprecated and every other normal, and nothing is written preferred; qualifiers are
`fichero:statedDate`, `fichero:statedPlace` and the amount on the statement.

**W3C Web Annotation: anchoring to the exact span.** *Taken:* a span is a selector on one named version of a
transcription: an `oa:TextPositionSelector` (`oa:start`, `oa:end`, in characters) and, beside it, an
`oa:TextQuoteSelector` (`oa:exact`, with `oa:prefix` and `oa:suffix`), so the words can be found again if the
offsets move; the target names the reading and its level (`oa:hasSource`), since a position means nothing
without the version it counts in. *Not taken:* annotation bodies as free comments for this purpose (a
historian's comment is the hermeneutic layer's annotation). *Export:* the row "The words a statement rests
on"; a SPARQL query returns the exact words and their offsets for any statement.

**W3C PROV-O: who proposed, who reviewed, who confirmed.** *Taken:* each of the three is a `prov:Activity`
(extraction, review, a person's decision) `prov:wasAssociatedWith` a `prov:SoftwareAgent` (provider, model,
prompt version) or a `prov:Person`, with `prov:used` the reading it read and `prov:wasGeneratedBy` on what it
made; a fixed statement `prov:wasRevisionOf` the proposal. *Not taken:* PROV's `prov:wasAttributedTo` for the
voice inside the document; that voice is a historical actor's speech, not the making of a record, and it is
written with CIDOC-CRM (below), so the two are never confused in a query. *Export:* the rows "The act of
stating it" and "Who or what made anything".

**Records in Contexts (RiC-O): the document, its folio, its office, its certified copy.** *Taken:* the
document a statement comes from is a `rico:Record` or a `rico:RecordPart` (a folio, an entry) with its
documentary form (`rico:hasDocumentaryFormType`, the genre), its date and its creator (`rico:hasCreator`: a
notary, an office, an excavation, an interviewer); a certified or later copy is a second instantiation
`rico:isDerivedFromInstantiation` the first, with who certified it. *Not taken:* RiC-O as the model of the
archive's whole arrangement (fonds, series); the catalogue is `../source/catalogue-export.md`'s, in the
standards it already writes. *Export:* the row "What a document says of itself", beside the `dcterms:` fields
that ship.

#### The shape of a statement

A statement has two layers, and they are never mixed.

- **The evidence** is what the page says: one or more spans, each a real slice of the stored text with its
  character offsets, never altered.
- **The reading** is what Fichero makes of it: which entity a span names, which relation from the project's list
  the words state, the date as a normalised span of time, an amount as a number and a unit. Every part of the
  reading says which rule, model or person made it.

**An event with roles is the general case.** A sale has a seller, a buyer, a thing, a price, a notary, witnesses,
a place and a date; a baptism has the baptised, parents, godparents and a priest; an excavation has a context, a
find, an excavator and a day. Each is **one event** and **one statement per role**, every statement with its own
span, joined by the event's id. A plain "X did Y" is the two-role case, so nothing stored today changes shape.
This is `kg.card.transaction-is-an-event-with-roles` and `things.transaction.roles-rest-on-words`, reached by
extraction instead of waiting for it.

| What a statement carries | Where it is held | Note |
|---|---|---|
| The event it belongs to, and its role in it | an event id and a role on the statement; the role as the source words it, beside the project's role (an open list: who did it, to whom, from whom, for whom, before whom) | new fields; the two-role case needs neither |
| **Who says so** | `speaker_name`, `speaker_entity_id` and `attribution_chain` (steps with the roles asserter, reporter, recorder, editor, translator), which exist and fit; `claim_speaker` and `scribe_name` stay | no new field: the extractor fills what is there |
| How it is said (**modality**) | a new closed value: stated, reported, hearsay, conditional, intended, obliged | apart from `epistemic_status`; "tentative" no longer means "reported" |
| Whether it is denied (**polarity**) | a new value: affirmed, denied; the denying words kept in the span | apart from rejected and withdrawn, which are a person's acts |
| When | the date **as written**, its normalised span, its **precision** (day, month, year, decade, century, range, unknown) and its **calendar** | `time_start`, `time_end` and `time_precision` exist; the words, the calendar and the two coarser precisions are added |
| The document's own date | `claim_recorded_at`, which exists | never printed as the date of the thing stated |
| Status, occupation, condition, office | the source's words, quoted, on the statement that uses them | never a field of the person, never Fichero's category |
| The name | the form as written, as a mention, in the source's language and script | `kg.one.mention-is-the-link` |
| An amount or a measure | the words; its parts, each a number and a unit of one system; the total in the smallest unit; each or in all | `structured.schema.amount-with-compound-units` |
| Who proposed it, who reviewed it, and why | provider, model, prompt version; the reviewer and its reason | never shown as a person's review |

The schema a model is given uses plain names for these (an event's `type` and `roles`, `attributed_to`,
`modality`, `negated`, every `*_as_written` value and the `span` it quotes); the engine maps them onto the
fields above, so the prompt's names can change with a schema version and the record does not. The list of event
types in a prompt is the project's list of kinds of event, never a fixed one.

Three voices are kept apart, and each has its field already: the **document** says it (the source and its
genre); a **voice inside the document** says it (a witness, "they say that", "according to", "he heard his father
say": the speaker and the attribution chain, with the role reporter); and the **extractor or reviewer** says the
document says it (provider, model, the reviewer).

#### Behaviours: the shape

- `etp.statement.evidence-and-reading-are-two-layers` — **[PARTIAL]** (#7819) every part of a statement that comes
  from a source (subject, verb, object, each role, the date's words, the speaker, the status words, the amount)
  is a span: the stored text's id and level, a start and an end in characters, and the slice itself, which is
  never edited after it is read. Everything Fichero derives from a span (an entity id, a relation from the
  project's list, a normalised date, a number and a unit) is the reading, held beside the span with the rule,
  model or person that made it. A statement with a reading and no span is not grounded and is not written. *Use:*
  a historian reads "widow of" as a relation and opens the three words on the page that say it. *RDF:* the rows
  "The words a statement rests on" and "Statement (what is said)". *Built:* (audit 2026-12-20, #8183) one span per claim (`source_excerpt`, its offsets and `source_anchor`) with the reading beside it, and the model's own words kept apart from the page's (`workflows/tools/extractors.py`); tested by `fichero-server/tests/unit/workflows/test_verbatim_source_text_contract.py`. *Not built:* a span for each component, the maker of each reading, and the refusal of a claim with no span. *Test:* test_statement_evidence_and_reading.py.
- `etp.statement.evidence-anchors-are-ordered` — **[PARTIAL]** (#8183) a statement's evidence is an **ordered list of
  anchors**, and so is each of its components (subject, verb, object, each role, the date's words, the speaker, the
  amount): a component that runs over two lines or two segments has two anchors, in reading order, never one pair of
  offsets across a line break. Each anchor is the existing `SourceAnchor`
  (`fichero-server/src/fichero_server/models/anchors.py`): `segment_id`, `representation_id`, `char_start`,
  `char_end`, with the quoted slice beside it. The statement's own list is the union of its components' anchors plus
  any span that holds the whole clause, ordered by segment order and then by start. No second anchor type is made.
  Acceptance: a seller's name broken over two lines is stored as two anchors whose slices, joined in order, are the
  name; the statement lists both, before the buyer's anchor that follows them. *Built:* (audit 2026-12-20, #8183) an ordered list of anchors, one per line, for a quotation only (`metadata["quote_lines"]` in `workflows/tools/extractors.py`); tested by `fichero-server/tests/unit/workflows/test_quotes_on_their_words.py::test_a_quotation_is_anchored_on_its_words_on_its_line_and_its_speaker_is_a_mention`. *Built:* (#7939) the list on the claim and on its subject, verb and object: `KnowledgeClaim.evidence_anchors` and `component_anchors` (`models/knowledge.py`), one anchor per tied line a span covers (`line_anchors`) and the clause's span joined with the components' anchors, each place once, by line order then start (`_ordered_evidence` in `workflows/tools/extractors.py`), read back through `GET /api/claims/{id}`; tested by `fichero-server/tests/unit/workflows/test_evidence_anchors_are_ordered.py::test_a_name_broken_over_two_lines_is_two_anchors_listed_before_the_buyer` and `::test_a_statement_on_a_page_with_no_lines_has_no_evidence_anchors`. *Not built:* the roles, the date's words, the speaker and the amount as components; a quotation's list on the claim (it is still `metadata["quote_lines"]`); the lists of claims stored before this (they stay empty until a migration). *Test:*
  test_evidence_anchors_are_ordered.py.
- `etp.statement.anchor-offsets-are-half-open-code-points` — **[PARTIAL]** (#8183) `char_start` and `char_end` count
  Unicode code points of the named reading's stored text, unnormalised, as a half-open interval: the slice is
  `text[char_start:char_end]` in Python, a statement's anchor may not be empty (`start == end` is refused), and
  `end` may equal the text's length. This is the unit `source/segment-editor-crud.md` already states; the app converts from UTF-16 in the one
  place that does it today (`fichero/fichero/Models/ReaderMark.swift`, used by
  `fichero/fichero/Models/InspectorStatements.swift`), extracted into one function every request that sends an
  offset calls, including `fichero/fichero/Models/ClaimSourceRequest.swift`, which forwards offsets and is audited
  against it. Acceptance: on a line with a combining accent, a character outside the Basic Multilingual Plane and a
  right-to-left word, a selection in the app and the same slice in the engine give the same two integers. *Built:* (audit 2026-12-20, #8183) the app's UTF-16 to code-point conversion, in two places (`ReaderMark.swift`, private, and `InspectorStatements.swift`); tested by `fichero/Tests/Unit/general/Models/ReaderMarkTests.swift`. (#7939) Promoting a highlight to a claim converts the highlight's UTF-16 offsets to code points for the claim's offsets and its `source_anchor`, and `core/utf16_offsets.py` says annotations are UTF-16 and claims code points; tested by `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_a_promoted_highlight_gives_the_claim_code_point_offsets`. (#7939) The one shared function, `CodePointOffset.of(utf16:in:)` (`fichero/fichero-core/Sources/FicheroCore/Claims/CodePointOffset.swift`), called by `ReaderMark.swift`, `InspectorStatements.swift` and `ReaderTextEdit.swift`, whose own copies are deleted; `ClaimSourceRequest.swift`, audited against it, forwards the engine's code points and measures none, so it does not call it. The acceptance line is tested on both sides: `fichero/Tests/Unit/general/Models/SpanOffsetConversionTests.swift` and `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_the_apps_selection_and_the_engines_slice_give_the_same_two_integers`. (#7939) A statement's anchor may not be empty: a claim whose offsets, `source_anchor`, `evidence_anchors` or `component_anchors` name `start == end` is refused by the model (`models/statement_anchors.py`, the model's after-validator) and by `PATCH /api/claims/{id}` with 422; a segment's anchor is not a statement's and keeps its empty span for a line read as blank (ruling 2026-12-26); tested by `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_a_statements_anchor_may_not_be_empty` and `::test_the_claim_route_refuses_an_empty_anchor`. *Test:*
  test_anchor_offsets_are_code_points.py; SpanOffsetConversionTests.swift.
- `etp.statement.quotation-is-checked-exactly` — **[PARTIAL]** (#8183) when an anchor is written, the engine slices the
  named reading at its offsets and compares the slice with the quotation code point for code point, with no folding,
  trimming or case change. A model's quotation that does not match at its offsets is searched for in the named
  reading: found once, the anchor takes those offsets; found more than once, the anchor is **ambiguous** and keeps
  every candidate; not found, it is **unplaced**. A folded match (old spelling, missing accent) is a proposal shown
  with both strings, never written as exact. Acceptance: a quotation that differs from the page by one accent is not
  written as an exact anchor, and a name that occurs twice on the line gives an ambiguous anchor with two candidates.
  *Built:* (audit 2026-12-20, #8183) an exact find on the page, then an accent- and case-folded fallback stored with `source_text_anchor="fuzzy"` (`_fuzzy_anchor`, `workflows/tools/extractors.py`); tested by `fichero-server/tests/unit/workflows/test_fuzzy_source_anchor.py`. (#7939) A statement's quotation found once on the page takes those offsets with `metadata["anchor_state"] = "exact"`; found more than once it writes no offsets, keeps every candidate in `metadata["anchor_candidates"]` and is `ambiguous`; not found and with no folded match it is `unplaced` (`_exact_places` and `_write_kg_rows`, `workflows/tools/extractors.py`); tested by `fichero-server/tests/unit/workflows/test_quotation_is_checked_exactly.py`. *Not built:* a folded match kept as a proposal instead of written with offsets (asked: `test_fuzzy_source_anchor.py` pins the offsets today), and the same outcomes on a quotation's own words (`_anchor_quotation`). *Test:* test_quotation_is_checked_exactly.py.
- `etp.statement.anchor-names-its-revision` — **[PARTIAL]** (#8183) an anchor names the exact reading it was measured on
  (`representation_id`), and offsets are never read against another reading. When that reading is superseded, the
  anchor is carried over by matching characters (`readings.replace_stretch`, as
  `source.reading.stretch-names-its-reading` says) or marked unplaced; it is never re-measured by position alone. A
  span found on a derived reading (a normalisation, a translation) is mapped to its parent through the derived
  reading's stored alignment, or the statement is refused for grounding; a statement is never anchored on a derived
  level only. Acceptance: correcting a word before the name on the line moves the anchor's offsets with the name;
  deleting the name leaves the anchor unplaced and the statement shown as unplaced, not silently re-anchored.
  *Built:* (audit 2026-12-20, #8183) `SourceAnchor.representation_id`; `readings.replace_stretch` carries a stretch by characters and reports it unplaced, tested by `fichero-server/tests/unit/api/test_document_derived_text.py` (`TestAStretchSurvivesTheReadingChanging`); highlights follow a correction (`actions/highlight_reanchor.py`, `fichero-server/tests/unit/api/test_highlights_follow_corrections.py`). statements follow a correction (`actions/highlight_reanchor.py::reanchor_claims`, called by the page-text cache writer): carried over by `replace_stretch`, else `anchor_state` ambiguous or unplaced with offsets cleared, tested by `fichero-server/tests/unit/api/test_anchor_names_its_revision.py`. *Not built:* the app does not show a statement's `anchor_state` (unplaced or ambiguous); component anchors are kept on the reading they were measured on, not re-found in the new one. *Test:* test_anchor_names_its_revision.py.
- `etp.statement.ambiguous-and-unplaced-are-outcomes` — **[PARTIAL]** (#8183) an anchor's state is one of `exact`,
  `ambiguous` (candidates kept) or `unplaced` (the quotation kept, no offsets). A statement with any unplaced or
  ambiguous component is not grounded: it is kept as a proposal, shown with the state of each component, counted by
  the benchmark, and never asserted to the graph or printed in the paragraph as attested. A person resolves an
  ambiguous anchor by choosing a candidate. Acceptance: a page with one exact, one ambiguous and one unplaced
  statement writes three statements, of which only the first is grounded. *Built:* (audit 2026-12-20, #8183) the outcomes for highlights (`actions/highlight_reanchor.py`: lost, ambiguous) and for stretches (`PlacedStretch` in `models/readings.py`). (#7939) A claim checked against its page records its anchor's state (`metadata["anchor_state"]`: exact, ambiguous with `anchor_candidates`, or unplaced), tested by `fichero-server/tests/unit/workflows/test_quotation_is_checked_exactly.py`. *Not built:* the state of each component, a person choosing a candidate, and the rule that such a claim is never asserted or printed as attested. *Test:*
  test_anchor_outcomes.py.
- `etp.statement.page-only-claims-migrate` — **[PARTIAL]** (#8183) a stored claim that names only a page (no segment,
  no reading, no offsets: today's `kg_mentions` rows and claims without an anchor) is migrated by searching its
  quotation, or its entities' surface forms where it has none, in the page's current readings under the rules of
  `etp.statement.quotation-is-checked-exactly`. A unique exact match becomes an anchor; anything else is kept with
  the state ambiguous or unplaced and the page reference unchanged. Migration writes no new claim, deletes none, and
  is idempotent. Evidential dates (`EvidentialDate.source_char_start` and `source_char_end` in
  `fichero-server/src/fichero_server/models/knowledge.py`, which name a document and no reading) migrate by the same
  rule. This contract lands before grounding (row 22.3) and date extraction (row 22.4). Acceptance: on a fixture
  library of three page-only claims, one unique, one repeated and one absent, migration gives one exact anchor, one
  ambiguous and one unplaced, and a second run changes nothing. *Built:* (#7939) the `anchor_page_only_claims` migration (`db/migrations/page_only_claims.py`, run through `migration.run` and `POST /api/migrations/run`, each change logged for `migration.rollback`): a claim with a page and no segment, reading, offsets or `anchor_state` has its quotation (`metadata["source_text"]`), else its subject's surface form (`subject_canonical`), looked for exactly in the page's current text (`page_content`); found once it takes the offsets, the anchor on its line's reading and that line in `evidence_anchors` (`exact`), found more than once it is `ambiguous` with `anchor_candidates`, not found `unplaced`; the page reference stays, and a claim with an `anchor_state` is left, so a second run changes nothing; tested by `fichero-server/tests/unit/db/test_page_only_claims_migrate.py::test_three_page_only_claims_give_one_exact_one_ambiguous_one_unplaced_and_a_second_run_changes_nothing` and `::test_a_dry_run_counts_the_claims_and_changes_none`. *Not built:* evidential dates (`EvidentialDateRange.source_char_start`/`source_char_end`) migrated by the same rule; the object's surface form and an entity's other name forms searched; the migration run on its own when a project opens (it runs when asked). *Test:* test_page_only_claims_migrate.py.
- `etp.statement.mention-index-is-not-the-evidence` — **[OK]** (#8183) the `kg_mentions` table
  (`fichero-server/src/fichero_server/db/__init__.py`) is the graph's index from an entity to the pages that name it,
  rebuilt from the record; the evidence is the record's anchors (claims, entity name forms, evidential dates), which
  the page export already writes with their reading and span (`fichero-server/src/fichero_server/page_export.py`).
  No second mention store is made: the anchors of `etp.statement.evidence-anchors-are-ordered` extend the record's
  existing spans, and the index is derived from them. The date words a date claim keeps today (`date_text`,
  `date_normalized`) are migrated into the date value (`kg.qualifier.date-value-precedence-and-migration`), not
  dropped. Acceptance: dropping and rebuilding `kg_mentions` from the record gives the same rows, and the page export
  of a page is unchanged by the rebuild. *Built:* (audit 2026-12-20, #8183) `kg_mentions` is rebuilt from the claims table (`db/__init__.py`, called from `knowledge/rebuild.py`); tested by `fichero-server/tests/unit/db/test_rebuild_remakes_the_link_table.py::test_rebuild_remakes_a_dropped_and_a_damaged_table_to_the_written_rows`. (#8183, ruled 2026-12-24, kg-build-11 option A) the index also holds one row per page an entity's name forms and evidential dates name (`claim_id` NULL, role `name` or `date`; a name's page is its `when` date's `source_page_label`; a name or date with no page gets no row), written and deleted with the entity (`db/kg_mentions.py`) and remade by the rebuild; the statement counts read from the index leave those rows out. *Test:* `fichero-server/tests/unit/db/test_mention_index_rebuilds_from_record.py::test_dropping_and_rebuilding_gives_the_same_rows_and_the_page_export_is_unchanged`, `::test_an_entitys_name_forms_and_dates_index_the_pages_they_name`, `::test_resaving_an_entity_replaces_its_rows_and_deleting_it_removes_them` and `::test_the_statement_counts_read_from_the_index_stay_as_they_were`. **Not built 2026-12-24 (#8185):** `page_export.py`'s `page_from_library` reads its rows and their readings from `page_segments` (`source.store.one-resolver`); this behaviour is unchanged.
- `etp.statement.five-independent-fields` — **[PARTIAL]** (#8183) a statement carries five fields that never stand in for
  one another: **evidence** (the state of its anchors: grounded when every component is exact, otherwise ambiguous or
  unplaced, per `etp.statement.ambiguous-and-unplaced-are-outcomes`; or "from no page", explicit, for a hand-made
  claim with no source, `kg.tables.claim.unsourced-is-never-an-attestation`),
  **origin** (who wrote it: the existing `ProvenanceKind`, an extractor with its model, an import with its source, a
  person), **curation** (the existing curation state: proposed, confirmed, rejected, withdrawn, set only by a
  person's or a rule's act), **polarity** (affirmed, denied) with **modality** (stated, reported, hearsay,
  conditional, intended, obliged), and **interpretation** (none, or the historian's interpretation it is). An
  imported claim may later be confirmed: its origin stays import and its curation becomes confirmed. A historian may
  write a transcription-grounded claim (origin person, interpretation none) or an interpretation; the two are told
  apart by the interpretation field, never by who wrote it. Acceptance: an imported claim confirmed by a person reads
  origin import and curation confirmed; a person's claim from the page reads origin person and interpretation none.
  *Built:* (audit 2026-12-20, #8183) origin (`ProvenanceKind`), curation (`ClaimCurationState`) and interpretation as its own record (`models/hermeneutics.py`). *Not built:* the evidence state, polarity and modality, and a test of the five together. *Test:* test_statement_five_fields.py.
- `etp.statement.graph-projection-is-deterministic` — **[GAP]** (#8183) what the graph holds for a statement is a
  function of the five fields and nothing else: a bare triple in `asserted` exactly when evidence is grounded,
  curation is confirmed, polarity is affirmed, modality is stated and interpretation is none, and the roles are
  typed (`kg.sparql.assertions-come-from-typed-roles`); every statement is reified in `claims` with all five fields;
  an interpretation is written to `interpretations` only. The same fields always give the same triples, whatever
  order statements are read in. Acceptance: a table test over every combination of the five fields gives a bare
  triple for exactly one combination. *Test:* test_graph_projection.py.
- `etp.statement.the-shape-is-language-neutral` — **[PARTIAL]** (#7819; R43) what a statement stores as structure
  has no language: the kind of event, each role, a relation, a genre, a unit, the modality, the polarity and
  the calendar are ids, each with a label per language (the project's lists hold the labels; a missing label
  falls back to the id's first label, never to English by rule); a date is a span of time and an amount a
  number with a unit id. What it stores as words is the source's own, in the source's language and script,
  in every `as written` value and every span, with the language and the direction of the text recorded; no
  step transliterates, lower-cases or re-spells them. **An entity's name is in the source's language**: the
  extractor never names a Spanish page's people, places or things in English; a readable or modern form is a
  reading in that same language, and a label in another language is a separate, language-tagged label that
  a person or the translation step adds. Offsets count characters as Unicode code points of the
  stored text, so a span is the same span in Arabic, Chinese or Greek; a language written without spaces is
  grounded by its characters, not by words. No extraction, review, check or paragraph code tests for a
  language to choose a path: what differs by language is data (number words, month names, variant
  spellings, the paragraph's table). *Use:* one project holds Spanish deeds, Arabic chronicles and Chinese
  gazetteers, and one query finds the sales in all three. *RDF:* ids are addresses under the project's base
  with `skos:prefLabel` per language; every literal as written carries its language tag. *Built:* (audit 2026-12-20, #8183) the paragraph's own words come from a table file per language; tested by `fichero-server/tests/unit/knowledge/test_paragraph_tables.py::test_a_language_is_added_by_a_file_alone`. *Not built:* verbs are stored as English slugs, not ids with labels; the `*_en` fields; code that chooses a path by language (`knowledge/svo_quality.py`). *Test:*
  test_shape_is_language_neutral.py (one invented page each in Spanish, English, French, Portuguese, Arabic,
  Latin, and Greek or Chinese, through the same path).
- `etp.statement.an-event-with-roles-is-the-shape` — **[GAP]** (#7819) an act with more than two participants is
  one event and one statement per role, joined by the event's id; each role has its own span, the role as the
  source words it and, where the project has one, the project's role. ~~A statement with one subject and one object
  needs no event.~~ **Superseded 2026-12-22 (#8479) by `graph.event.every-happening-has-an-event`: even a one-party or two-party happening has a durable event id.** No stored statement is reshaped: an old triple reads as the two-role case. An adverbial
  ("before the notary", "in the city of", "on the tenth of March") is a role, a place or a date of the event and
  is never an object. Roles are the project's open list, seeded with the general ones (who did it, to whom or
  what, who received, from whom, **for whom or to whose account** (a beneficiary: rents "belonging to the
  college"), before whom, who witnessed, who appraised, with what, where); a role the list lacks is kept in the
  source's words and offered to the project, never dropped. Each kind of event has its roles as a list of
  **language-neutral ids** with labels in each language, seeded generally and extended by the project, so one
  role has one id wherever it occurs (a run that wrote "signatories" on one page and "agent" on the next, and
  "other" for the rest, is what this prevents). Kinds of event are likewise the project's open list of ids with
  labels, seeded with common ones, among them petition, request, order, deposit, withdrawal, payment, receipt,
  delivery, appointment and certification beside the life events and the transactions; an act that fits none is
  "other" with the source's verb, and is offered to the project as a new kind (found 2026-12-15: a petition came
  out as "other" four times). The seeded kinds of event also have lease or rent, deposit, guarantee, pledge and
  mortgage (found 2026-12-15: a petition to lease an estate carried no statement that joined the estate to a
  lease). A kind is given to an event only when the act is of that kind, and the source's verb is kept on every
  event whatever its kind (a review of 2026-12-15 found a seizure and a cession filed as handovers, and a
  signature as a certification). *Use:* "sales with their seller, buyer, thing, price and notary" is one
  question, not five joins on guesswork. *RDF:* the rows "Role in an event" and "An event and the statement that
  states it". *Test:* test_event_roles_shape.py.
- `etp.statement.who-says-so-is-a-named-field` — **[PARTIAL]** (#7819) a statement that a voice inside the document
  makes (a witness, a party, "it is said", "according to", a thing heard from another) carries that voice in
  `speaker_name`, `speaker_entity_id` and an `attribution_chain` step with the role reporter, each with its
  span; hearsay adds a step per voice, in order. A statement the document makes in its own voice has the
  document as its only asserter. These are the fields that exist; none is added. `epistemic_status` is never
  used to mean "someone else said this". *Use:* what the witnesses said the confraternity owned is searched and
  read as what the witnesses said. *RDF:* the row "A voice inside the document". *Built:* (audit 2026-12-20, #8183) the fields; the paragraph reads a reporter step (`fichero-server/tests/unit/knowledge/test_paragraph_attributes_by_default.py::test_a_statement_the_source_reports_is_attributed_whoever_the_agent_is`); `_detect_speaker` fills the speaker from an English pattern (`fichero-server/tests/unit/models/test_save_claim_attribution.py`, `TestDetectSpeaker`). *Not built:* the step it writes has the role asserter, not reporter, and no span; no step per voice for hearsay; detection for any language. *Test:*
  test_reported_speech_fills_attribution.py.
- `etp.statement.modality-is-its-own-value` — **[GAP]** (#7819; **changed 2026-12-22 (#8479) by `graph.statement.modality-nests`: reported, hearsay and conditional nest, one value is not the only value**) a statement carries one of: **stated** (the
  source says it happened or is so), **reported** (a named or unnamed voice says it), **hearsay** (a voice says
  another said it), **conditional** ("if", "on condition that"), **intended** (a wish, an order, a bequest not
  yet carried out), **obliged** (a debt, a promise, a duty). A chain of holders, a count of events and a
  life's dates read only stated statements unless a person asks for more; a bequest is intended until a source
  states the thing passed. *Use:* a will that leaves a candlestick adds no link to its chain. *RDF:*
  `fichero:modality`. *Test:* test_modality_values.py.
- `etp.statement.a-denial-is-kept-and-is-not-a-rejection` — **[GAP]** (#7819) what a source says did not happen
  or was not so ("could not sign", "died without children", "never paid", "left no will") is a statement with
  polarity denied, its negating words inside its span, and it is said, searched and exported like any other.
  `rejected` and withdrawn remain acts of a person or of the review about a statement and are never set
  because the source's sentence is negative. A proposer that drops the negating word fails the grounding gate.
  *Use:* everyone a register says could not sign. *RDF:* `fichero:polarity`. *Test:*
  test_denial_is_not_rejection.py.
- `etp.statement.a-date-keeps-its-words-precision-and-calendar` — **[PARTIAL]** (#7819; #4936 and #3314 own dates in
  any calendar on a segment) a dated statement keeps the date as the source writes it (its span), the
  normalised span of time, the precision (day, month, year, decade, century, range, unknown) and the calendar
  the source counts in; a converted date keeps the original beside it; the document's own date
  (`claim_recorded_at`) is a second, separate value and is never printed as the date of the thing stated ("as of
  1900", not "in 1900"). A statement that dates a thing ("dated to the ninth century by its script") is a
  dated statement about the thing, with the method as the source words it. *Use:* a life is put in order by
  dates written in words, in a regnal year or in another calendar. *RDF:* the row "A time-span", with
  `fichero:calendar` and `fichero:datePrecision`. *Built:* (audit 2026-12-20, #8183) `time_start`, `time_end`, `time_precision`, `date_values` with the words and the precision, and `claim_recorded_at` printed "as of" (`fichero-server/tests/unit/knowledge/test_paragraph_repairs.py::test_a_documents_date_is_said_as_of_never_as_the_date_of_the_event`). *Not built:* the calendar on a claim, and a statement that dates a thing with its method. *Test:* test_statement_dates_shape.py.
- `etp.statement.status-and-occupation-as-worded` — **[GAP]** (#7819) the words a source uses for a person's
  status, occupation, office, legal condition, origin or tie to a place, and for a thing's condition, are kept as
  a quotation on the statement that uses them, dated by that source; Fichero puts no category on a person from
  them, and a historian's category stays the historian's (`ontology.things.categories-are-the-historians`,
  `kg.card.person-first-wording-in-every-view-and-export`). The source's term for a status is kept as written,
  with a normalised term beside it as a separate, labelled field; neither is a legal status that Fichero asserts.
  *Use:* every person a source calls by one word, between two dates, found by that word. *RDF:*
  `fichero:sourcesWord` on the statement, as today's row "The sources' own word". *Test:*
  test_status_as_worded.py.
- `etp.statement.a-person-listed-as-property-is-never-a-link-of-a-chain` — **[GAP]** (#7819; owner 2026-12-15, on
  `kg.card.enslavement-is-an-event-the-source-asserts`) a source may list people among goods, with a price. Each
  is a person, with the role "the person held" in an event the source asserts, the status as the source words it,
  and a record that the source listed them as property. Such a person is never the thing of a transaction, never
  the object in a chain of ownership, custody or location, never given a category of thing, and their price is in
  no sum of goods. This holds when a source sells them at auction: the sale is the source's event, the person is
  the person held with the status in the source's quoted words, and the paragraph says it of a person without
  a verb of goods, quoting the source's verb as the source's (in Spanish, "<name>, «<status as written>», figura
  en la venta por <amount>; el documento dice «<source's verb>»"), in the person-first wording of
  `kg.card.person-first-wording-in-every-view-and-export`. The role has its own id, `person_held`, in every kind
  of event; a model's answer that puts a person in a thing's role is corrected to it by the write path, and every
  list by role shows such a person under "person held", never under the thing sold (found 2026-12-15: a list by
  role showed people under "auction: object"). Fichero's own sentences never use of a person the verbs they use
  of goods; where the source does, its verb is quoted as the source's. *Use:* the people of an estate are found
  as people, with what the source did to them said as the source's act. *RDF:* the event's role is the person
  held (a property-class role); no `crm:P24_transferred_title_of` is written with a person as its object. *Test:*
  test_person_listed_as_property.py.
- `etp.statement.an-image-is-a-thing-apart-from-whom-it-shows` — **[GAP]** (#7819; ruled 2026-12-09, a saint and
  an image are two records) a statue, a painting or a relic that a source lists, values, moves or bequeaths is a
  thing (kind object or image) with the source's words for it; whom it shows is a second record joined by a
  proposed link; a holy name used for a chapel, an altar, a feast day or a confraternity is the place, the
  date or the body, by its role in the sentence. No extractor makes a person of a line in an inventory. *Use:*
  "a Saint Joseph, carved, valued at eight pesos" is found among the chapel's things. *RDF:* the rows "Kind:
  image" and "A saint who was a person". *Test:* test_image_is_a_thing.py.
- `etp.statement.gender-is-recorded-only-from-the-sources-words` — **[PARTIAL]** (#8018; R50) a person's gender is
  never guessed, from a name or from anything else. It is recorded only where the source's own words give it (an
  honorific, a noun or an adjective used of the person), as those words, with their span as evidence; otherwise
  there is none, and every sentence Fichero composes is framed so as not to need one. *Use:* no biography calls
  someone "he" on the strength of a given name. *RDF:* the words as written, attributed to the source, as
  `fichero:genderAsWritten`, with the span it rests on. *Built:* (audit 2026-12-20, #8183) the reading half, owned by `kg/kg-paragraph-realisation.md` (`kg.para.gender-is-evidence`): a gender is held only when set or read with a source (`fichero-server/tests/unit/knowledge/test_paragraph_frames.py::test_gender_is_never_guessed_from_a_name`). *Not built:* the source's words recorded with their span. *Test:* test_shape_for_prose.py.
- `etp.statement.names-have-parts-and-a-short-form` — **[PARTIAL]** (#8018; R50) a name is kept in its parts as
  written (honorific, given names, surnames, particle, epithet) and has a short form for later mentions: the
  source's usual short form where it has one, otherwise by the project's rule (the given name, the surname, the
  honorific with the given name, or the whole name), stored with which rule made it. A thing or a place has one
  too: its head noun with its article, in the source's language ("la hacienda", "el bulto"), set by the project
  and stored on the entity. A short form comes only from these stored parts, never from the last or the first
  word of a name (a run that took the last word gave an office, a common noun and an adjective). Kinship and
  office are relations, stated by statements, and never parts of a name. *Use:* "doña Inés" or "Salcedo" on
  second mention is the project's choice, made once. *Built:* (audit 2026-12-20, #8183) the short form is a recorded name, never a word of the name, owned by `kg/kg-paragraph-realisation.md` (`kg.para.short-name-is-attested`; `fichero-server/tests/unit/knowledge/test_paragraph_names.py::test_a_short_name_is_always_a_recorded_name`). *Not built:* the parts, the project's rule stored with the form, and short forms for things and places. *Test:* test_shape_for_prose.py.
- `etp.statement.a-garbled-span-has-a-reading-beside-it` — **[GAP]** (#8018; R50) where the words of a span are
  garbled, the review may store a normalised reading beside them; the words as written are never changed, the
  reading is marked as a model's until a person accepts or edits it, and prose shows the reading with the
  quotation one click away. A reading is wanted for every span the review marks garbled, and a note of doubt is a
  code with its text, so it is shown in the reader's language and never cut in the middle of a word. *Use:* a
  biography never has reading noise in the middle of a sentence, and never hides that the page is hard to read.
  *RDF:* `fichero:reading` on the span's annotation, with its `prov:wasAttributedTo`. *Test:*
  test_shape_for_prose.py.
- `etp.statement.an-undated-document-inherits-a-range-marked-inherited` — **[GAP]** (#8018; R50) a document with
  no date of its own takes a range of dates from its file or series, stored as inherited with where it came from;
  it orders the document in a calendar or a biography, is said to be inherited wherever it is shown, and is never
  written as the document's own date. *Test:* test_shape_for_prose.py.
- `etp.statement.a-generic-group-is-kept-and-marked` — **[GAP]** (#8018; R50) a group that is only a common noun
  for people the source does not name ("the buyers", "the witnesses") is kept, marked as a generic group; it
  fills its role, is never shown as a named party, and is never merged with another by its name. *Test:*
  test_shape_for_prose.py.
- `etp.screen.the-statement-shape-is-seen` — **[PARTIAL]** (#7819, #7820) the Inspector's rows for a statement show,
  each only when the statement has it: who says so (the speaker and the chain of voices, in order), how it is
  said (reported, hearsay, conditional, intended, obliged), that it is denied with the source's own negating
  words, the other roles of its event, the date as written with its calendar and precision, status words in
  quotation marks, and what proposed and what reviewed it with the review's reason; every row opens its words
  on the page, and a model's review is drawn as a machine's, never with a person's mark. *Built:* (audit 2026-12-20, #8183) the speaker row (`ClaimAttributionView.swift`), the origin and quotation badges, and editing the time precision; tested by `fichero/Tests/Unit/general/Views/Inspector/ClaimAttributionTests.swift`. *Not built:* the chain of voices, modality, denial, the event's roles, the calendar and the review's reason. *Test:*
  StatementShapeInspectorTests.swift.

#### The checks that hold for every source

These are the only deterministic code in the path, and each is the same for every language, genre and project.

- `etp.extract.grounding-is-a-verbatim-slice-with-offsets` — **[PARTIAL]** (#7819; **the refusal of a name inside a longer word is lifted for languages whose profile allows it, 2026-12-22 (#8479), `graph.ground.span-inside-a-word`**) a span is grounded only when its
  offsets cut exactly its text out of the stored reading it names, and all the spans of one statement lie inside
  one passage (a sentence, an entry or a line group, by the segment). A span with no offsets, a span whose words
  are found only scattered over the page, a name found only inside a longer word, and a verb span that leaves out
  the negating word of its clause are refused, each with a reason that is logged and counted. This replaces the
  share-of-words test. A span, and every value kept as written, is stored raw, with the reading's line breaks and
  end-of-line hyphens as they are; a line is joined only when it is shown, with a mark for the break if the
  reader asks for one. *Use:* a name on the page can no longer be joined to a verb from another sentence. *RDF:*
  the row "The words a statement rests on". *Built:* (audit 2026-12-20, #8183) names matched as whole words at their offsets (`workflows/tools/extractors.py`), and offsets kept raw across joined lines (`knowledge/svo_quality.join_page`); tested by `fichero-server/tests/unit/knowledge/test_svo_quality.py` (`TestGrounding`). *Not built:* the share-of-words test is still the gate; the one-passage rule; the negating word. *Test:* test_grounding_by_offsets.py (the review's cases: a pairing
  nowhere said, a wrong object, a short name inside a long one, an inverted denial).
- `etp.extract.old-spelling-matches-and-is-never-rewritten` — **[PARTIAL]** (#7819) when a model returns a span whose
  letters differ from the page only by case, accents, spacing, a line-end hyphen, an abbreviation mark or a
  listed historical variant of the passage's language (for Spanish, u and v, b and v, i and y and j, c and z
  and ç, x and j, doubled letters, a silent h; other languages have their own short lists, as data), the gate
  finds the page's own slice and stores **that**, with its offsets, and notes that it matched by tolerance.
  The stored text is never changed to the model's spelling, and a difference beyond the list is a refusal.
  The gate names which reading level it read; a span found on a modernised reading is mapped to the offsets of
  the reading as written, or refused. *Use:* "escrivano" on the page is kept as "escrivano". *Built:* (audit 2026-12-20, #8183) a case- and accent-folded match stores the page's own slice, marked fuzzy (`fichero-server/tests/unit/workflows/test_fuzzy_source_anchor.py::test_the_stored_quote_is_the_pages_own_words`). *Not built:* the lists of variants per language, and the refusal beyond them (a three-quarters word cover passes today). *Test:*
  test_grounding_spelling_tolerance.py.
- `etp.extract.dates-are-read-from-words-and-calendars` — **[PARTIAL]** (#7819; #3314, #4936, #5542) one reader turns
  a date as written into a span of time: numerals of any script, and number words and month names from
  per-language data (seeded from Unicode CLDR for every language it covers, extended by a project), Roman
  numerals, mixed
  forms ("mill setezientos y setenta"), two-part years ("1659/60"), feast days from the table, a decade or a
  century, years before 1000 and before year 1, and the Julian, Gregorian, Hijri and French Republican
  calendars, the original kept beside the conversion. A date a model returns is kept when the reader gets the
  same span from the model's own date span on the page; the test that a four-digit year appears on the page as
  digits is removed. A regnal year or an ambiguous start of year is a proposal with its reason. *Use:* a deed
  dated in words is dated. *RDF:* the row "A time-span". *Built:* (audit 2026-12-20, #8183) one reader, `histdate.parse_historical_date` (Julian with double years, French Republican, regnal and Chinese era tables, English and Spanish month names) and feast days; tested by `fichero-server/tests/unit/workflows/test_histdate.py::test_old_style_double_year`, `::test_thermidor_an_ii_is_30_july_1794` and `fichero-server/tests/unit/workflows/test_feast_days_5542.py`. *Not built:* number words and mixed forms, CLDR data, Hijri dates in words; the four-digit check is still in `workflows/tools/extract_all.py`. *Test:* test_dates_from_words_and_calendars.py.
- `etp.extract.amounts-and-totals-are-cross-checked` — **[PARTIAL]** (#7819; the fact cross-check that is built;
  `structured.schema.amount-with-compound-units`) one reader turns an amount or a measure as written into its
  **parts**, each a number and a unit of one unit system (3,051 pesos, 1 real and 25½ maravedís; pounds,
  shillings and pence; any system a project declares, with its ratios as data), keeps the words as written, and
  gives the total in the system's smallest unit where the ratios are known; it never converts into another
  system, and it tells a price for each from a price for all. An amount is never one number and one unit when the
  source gives more. Where a source gives an amount both in words and in figures, and where a page gives a total,
  a deterministic check compares them and says, on the statements concerned, "words and figure differ" or "the
  lines do not add up to the total", with the two readings; it corrects nothing. An account checks itself: every
  stated total is recomputed from its lines in the project's table of units, for any system of money, with no
  model; and where the words and the figure of a line differ and a total is stated, the check says which reading
  the total agrees with ("with the figure the total agrees; with the words it would be 6,916"), keeps both
  readings, and leaves the decision to a person. A line's share of a stated total is computed for views and never
  stored as a statement. Where a line gives a price for each and a number of things, the line's total is that
  product, and is compared with the line's own total where the source states one. The lines of a page or a
  section are added and compared with **the document's own stated total**, wherever it stands; where the document
  states none, nothing is compared and no total is written: the sum is offered as "computed, not stated". *Use:*
  an account whose words say one sum and whose figures say another is flagged for the historian, who sees that
  either the clerk or the transcription erred. *RDF:* `fichero:crossCheck` on the statement, with the check's
  name and its two values. *Built:* (audit 2026-12-20, #8183) `consistency_check.find_inconsistencies` flags "a × b = c" in figures and corrects nothing (`fichero-server/tests/unit/workflows/test_consistency_check.py::test_consistency_check_flags_mismatched_sum_and_name_spelling`). *Not built:* compound units, totals over lines, words against figures on a statement; `knowledge/units.py` holds distances only. *Test:* test_amount_cross_checks.py.
- `etp.extract.a-living-person-is-not-sent-unasked` — **[GAP]** (#7819; R30) before any text leaves this Mac for
  a model that is not on it, the extraction, review and translation steps ask one check, per page: a person is
  treated as living when a source naming them is dated within 100 years of today and no death is recorded,
  and when a source or a project is marked as holding living people (an interview, a consent form, field
  notes). Such a page is processed on a local model, or held and listed under Waiting for You (R40), and is
  sent only when a person asks, seeing what will be sent. The same check passes restricted and sensitive
  items. A project may set a different span of years; it may not turn the check off for a cloud model. *Use:*
  an oral historian's interviews are not posted to a service by a recipe. *RDF:* none (it is a gate, not
  data); its holds are counted in the run's record. *Test:* test_living_person_check_in_extraction.py.
- `etp.extract.provenance-says-proposer-reviewer-and-reason` — **[PARTIAL]** (#7819) every statement says who or what
  proposed it (rule tier, model, prompt version), who or what reviewed it, the review's verdict and its reason in
  a sentence. A model's review never sets the state a person's confirmation sets, is never drawn with the mark of
  a person's review, and never counts as a second source. Every reason, of a review and of a check, is stored as
  a **code from a list** that no language owns, with the text beside it as it was written; a screen or a report
  shows the code's label in the reader's language. *RDF:* the row "The act of stating it", with
  `prov:wasAssociatedWith` for each and `fichero:reviewVerdict`, `fichero:reviewReason`. *Built:* (audit 2026-12-20, #8183) the proposer (provider, model, `provenance_kind`, an extractor step); a machine's decision is never counted as a label (`knowledge/decision_labels.py`). *Not built:* the reviewer, the verdict and the reason codes. *Test:*
  test_statement_provenance_of_review.py.
- `etp.extract.once-only-events-that-disagree-are-proposed` — **[GAP]** (#7819) a project has a seeded, editable
  list of kinds of event that happen once to one entity (birth, death, baptism, burial, foundation, making,
  destruction). Two stated statements of such a kind about one entity that differ in date or place get a
  proposed `contradicts` link, with the rule as its reason, for a person to accept; for any other kind
  nothing is proposed, and the paragraph says "in 1724 and in 1726", never "twice". *Use:* two birthplaces read
  as a disagreement between two sources. *RDF:* the row "Two statements that disagree". *Test:*
  test_once_only_contradictions.py.

#### Extraction by a model, reviewed by a model

- `etp.extract.a-model-extracts-into-the-shape` — **[PARTIAL]** (#7819; R43) the extraction step asks a model for
  statements in the shape above, by one schema: events with roles, who says so, modality, polarity, the date as
  written, status and occupation as worded, kinship and other ties, things with quantity, material,
  measurements and condition, valuations with amount and unit, the tie to a place and the place's parents, the
  name as written, and the document's own facts. Every value is a span the model quotes; the checks above find
  the offsets, read the date and the amount, and refuse what is not on the page. The prompt says the subject is
  whoever the source makes the subject: an agent, a person acted on, a thing, a place. The schema and the
  prompt are versioned (`kg/kg-entities-and-statements.md` Step 1.1), and nothing in them names a corpus.
  *Use:* the baptised child, the house sold and the context dug each get their own statements. *Built:* (audit 2026-12-20, #8183) subject, verb and object per entity with a quoted span, the date as written and a place, words not on the page refused (`workflows/tools/extract_all.py`); tested by `fichero-server/tests/unit/workflows/test_statements_parser_tier_5637.py`. *Not built:* events and roles, modality, polarity, things, valuations, the document's facts, a versioned schema. *Test:*
  test_extraction_schema_shape.py.
- `etp.extract.people-and-places-as-worded` — **[PARTIAL]** (#7819) the schema carries, for a person: kinship and
  other ties stated beside a name ("widow of", "legitimate son of", godparents, a guardian), status, occupation,
  office and origin as worded, each form of the name as written, and whether they signed, could not, or another
  signed for them; people the source counts or does not name are kept as unnamed entities
  (`people.record.unnamed-people-are-kept`). For a place: its name as written with its variants, the kind of
  place the source calls it, the places it is said to lie in, and the tie a person has to it (born in, resident
  of, passing through) as the source words it. A form of address ("Your Worship") is not a person and is not made
  an entity. *Use:* "resident of" and "native of" are two answers. *RDF:* the rows "Relation between entities",
  "Place: names over time" and `crm:P89_falls_within`. *Built:* (audit 2026-12-20, #8183) names, aliases and a place's other spellings kept; a form of address alone is never a person (`workflows/tools/_entity_writer.py`). *Not built:* kinship, status, occupation, signing, unnamed people, the tie to a place. *Test:* test_extraction_people_and_places.py.
- `etp.extract.things-as-worded-and-valuations` — **[GAP]** (#7819) the schema carries, for a thing: how many,
  what it is called, its material, its measurements with their units, its condition and its marks as worded, how
  and by whom it was dated, who holds it and under what number; and a valuation as an attestation (R24): the
  amount as written, the number and unit, each or in all, by whom and when. A line of an inventory, an auction, a
  catalogue or a finds register is read this way by the model, with no rule for its layout, and feeds the same
  entries and cards as `../source/structured-data.md` gives rows. Each thing also has a **headword**: the noun
  the source uses for it, in the source's language and in the singular, without number words, articles or
  "another" ("casulla", "machete", "bulto"; for "diecisiete hachas viejas", "hacha"). The model gives it; a check
  refuses one that is a number word, an article or a word not in the span. Indexes, the glossary and every
  grouping by term use the headword and the variants as written, never the first word of the line (found
  2026-12-15: grouping by first word gave "diecisiete", "veinte" and "otro" as terms). *Use:* "two saws, one in
  good order, the other broken and mended" are two things with two conditions and two prices. *RDF:* the rows
  "Card field (attribute)" and "Attestation: valuation, inventory line", with `fichero:quantity` and
  `fichero:conditionAsWritten`, `fichero:headword`. *Test:* test_extraction_things_and_valuations.py.
- `etp.extract.the-documents-own-facts-give-the-source-a-label` — **[GAP]** (#7819) for each document the
  extraction gives what the document says of itself: what kind of writing it is, in the source's word and as a
  genre of the project's list; its date and place; who drew it up, certified it or copied it; its folio or page;
  who signed. From these the engine composes a short label for the source in each table language ("the will of
  1748", "the context sheet for trench 3"), which the paragraph uses to attribute. A document with none of these
  is "a source" or "another", as today. The kind of writing is stored as the id of a genre on the project's list,
  with labels in each language, beside the source's own word; it is never a phrase in one language (found
  2026-12-15: a Spanish inventory was labelled in English in a calendar). *Use:* "according to her will" in place
  of "one source". *RDF:* the row "What a document says of itself". *Test:*
  test_document_facts_and_source_label.py.
- `etp.extract.genres-are-guidance-on-an-open-list` — **[GAP]** (#7819; R43) a project has a list of genres:
  seeded with common ones (deed, will, register of baptisms, marriages and burials, testimony in a lawsuit,
  letter, inventory or auction, account, a reply or report by an official, a certification, an excavation
  record, a museum or library catalogue entry, an interview, a newspaper article, a notebook of observations,
  a literary text), and extended by the project with its own, each with a name, a few sentences of guidance
  on what such a writing usually holds, and optional examples. The guidance for a document's genre is added to
  the prompt; it is data, never code. One test fails the build if the extraction, review or check code
  branches on the name of a genre, a source, an archive or a project. Adding, renaming and retiring a genre
  are audited, undoable acts of a person; no model adds one. `SourceGenre`'s thirteen values are the first
  entries, unchanged. *Use:* a project on ships' logs writes five sentences and extraction improves, with no
  release of Fichero. *RDF:* a `skos:ConceptScheme` of genres; a source's genre `dcterms:type` its concept.
  *Test:* test_genres_are_open_guidance.py, test_no_code_branches_on_a_genre.py.
- `etp.screen.genres-are-listed-and-edited` — **[GAP]** (#7819, #7820) the project's genres are listed, added,
  renamed and retired, and their guidance and examples edited, in the app's home for a project's lists (where
  statement kinds and certainty levels are, `etp.screen.statement-kinds-and-certainty`), and a document's genre
  is read and changed in its Inspector. *Test:* GenresListTests.swift.
- `etp.extract.a-review-model-judges-each-statement-by-page` — **[GAP]** (#7824; R43) after extraction a second
  model reads all the statements proposed for one page beside that page, in one call, and for each says **keep**,
  **fix** or **reject**, with its reason. A fix is a new set of quoted spans and readings and passes the same
  checks as a proposal: a fix that is not on the page is refused and the original stands as unreviewed. The
  verdict and the reason are stored and never asked again for the same page text, statement and versions. The
  review links short and repeated mentions, attributes reported speech and agency that is not a person's, and
  adds a relation the words imply, each as a reading with its span. The review also checks that every statement
  about a thing or a place is joined to it: where a passage concerns an entity and no role holds it, the review
  adds the role as a fix or flags "object not linked". *Use:* what the extractor got wrong is caught before a
  person spends time on it, and the person sees why. *Test:* test_review_stage_by_page.py.
- `etp.extract.the-parser-tier-is-an-optional-proposer` — **[PARTIAL]** (#7823; R43) the parser tier that ships
  (`knowledge/spacy_svo.py`) stays, as a proposer that costs nothing and needs no model: it is off by default
  where a model is chosen, it is the fallback where none is, and what it proposes is in the same shape,
  passes the same checks and the same review. Its faults are mended in general terms: one statement per verb
  with adverbials as date, place and roles; the denying word kept; subjects trimmed of commas and appositives;
  the object's head kept; an act with no stated agent kept with its patient as subject; a first-person act
  kept with the speaker as its asserter. It says which languages it has a parser for and proposes nothing in
  the others, in words. *Built:* (audit 2026-12-20, #8183) the parser runs where no text model is installed, in the same shape and under the same checks, and names its languages; tested by `fichero-server/tests/unit/recipes/test_find_statements_candidates_5637.py::test_with_no_text_model_the_free_parser_runs_and_a_model_is_offered` and `fichero-server/tests/unit/workflows/test_statements_parser_tier_5637.py::test_the_parsers_triples_are_proposals_on_their_words_with_no_model`. *Not built:* the mended faults (adverbials as roles, the denying word, an act with no agent, the speaker as asserter). *Test:* test_parser_tier_shape.py (the four sources of #7823, as invented pages).
- `etp.extract.mentions-in-one-document-are-linked-as-proposals` — **[PARTIAL]** (#7819) within a document, a short
  or repeated mention ("the said Pedro", "her will", "the pin") is linked to the entity it means as a proposal
  with its reason and span; only a form that matches exactly one entity named on that page is linked without
  asking. Two names that differ by spelling, a dropped particle or one surname are never merged by the extractor:
  they are a proposed pair for `people.record.*` (Alpha row 24). The proposals run across the whole document and
  then the folder (and the project when asked), never page by page: two wordings of one estate on two folios, or
  a person named in full once and by a short form later, are a proposed pair, with the evidence shown (the two
  forms as written, their folios, what they share and where they differ) and a reason code. A phrase that points
  back to a group ("the said fathers") is resolved to that group across pages, as a proposal. *Use:* a life gains
  the statements that named its subject by a short form, and two people of one name stay two until a person says
  otherwise. *Built:* (audit 2026-12-20, #8183) "el dicho X" is read as X (`knowledge/spacy_ner.py`); the duplicate planner groups exact names only and never merges (`knowledge/dedupe.py`; `fichero-server/tests/unit/kg/test_kg_dedupe.py::test_exact_normalized_name_groups`). *Not built:* proposals across a document and a folder with their span and reason. *Test:* test_mentions_linked_as_proposals.py.
- `etp.extract.a-changed-extractor-keeps-what-was-decided` — **[PARTIAL]** (#7819) when the schema, the prompt, a
  model or a check changes, statements already stored are kept; a new run writes new proposals beside them,
  matched to old ones by their spans; a statement a person confirmed, corrected or rejected is never replaced,
  re-asked or re-reviewed, and an old statement the new run no longer proposes is marked "not found by the
  current extractor", never deleted. *Use:* a better model does not undo a year of a historian's decisions.
  *Built:* (audit 2026-12-20, #8183) a corrected statement is not added again by a re-run (`workflows/curation_guard.py`; `fichero-server/tests/unit/workflows/test_claim_edit_survives_reextraction.py::test_reextraction_of_the_pre_edit_reading_is_not_re_added`). *Not built:* matching by spans, and "not found by the current extractor". *Test:* test_reextraction_keeps_decisions.py. Built note (#7162): `test_claim_edit_survives_reextraction.py` imports the claim request models from their new module; its assertions are unchanged.
- `etp.extract.the-run-says-its-model-its-cost-and-its-fit` — **[PARTIAL]** (#7819; R43) extraction and review run
  on a model on this Mac by default, and on a cloud model only when the person chooses one, under the recipe's
  cloud cap and after the living-person check. Before a run starts it says how many pages, which model for each
  stage, the calls (one for extraction and one for review, per page), and for a cloud model the estimated
  cost. It says what fits: on a Mac with 8 GB a small text model for both stages runs beside the app; a larger
  one is offered as a run while the app is idle or on another machine, and the sizes shown are the measured
  ones from the bake-off, not guesses. *Use:* nobody learns the price of an archive after it is spent.
  *Built:* (audit 2026-12-20, #8183) Start's estimate says the pages, the model, the calls and the cloud cost under the caps (`recipes/start.py`, `recipes/cloud_cap.py`; `fichero-server/tests/unit/recipes/test_assemble_by_rule.py::test_the_egress_question_says_what_is_sent_to_whom_how_many_pages_and_the_estimate`). *Not built:* the review stage, the living-person check, the measured sizes that fit. *Test:* test_extraction_run_estimate.py.

#### The pipeline is a recipe a person sees and changes

The path from a page to a paragraph is not a hidden job. It is a recipe of the kind Fichero already has
(`../source/recipe-designer.md`, `../source/processing-model.md`), and the Recipe Designer is where it is chosen,
tried and compared: **Extract** (a model) → **Review** (a model) → **Check** (code, the same for every source) →
**Write** (to the graph, with who proposed, who reviewed and why) → **Paragraph** (code).

- `etp.recipe.knowledge-pipeline-is-five-stages` — **[PARTIAL]** (#7819; R43) the shipped knowledge recipe has five
  stages, each a step of the recipe engine that exists and each with its own settings: **Extract** (the model,
  chosen by the person, a model on this Mac by default, or "no model: the parser"; the project's genres and
  their guidance; the schema's version; a cost cap), **Review** (the model, chosen, local by default; one call
  a page; a cap), **Check** (no model: grounding by offsets, dates, amounts and totals, the living-person
  check; each named with a sentence, and none can be switched off for a cloud model), **Write** (statements
  with their provenance; nothing a person decided is replaced) and **Paragraph** (deterministic). Nothing in
  the path runs outside the recipe (#4822). *Use:* a historian sees what will be done to their pages and
  changes one part without touching the others. *RDF:* the run that made a statement is its `prov:Activity`,
  naming the recipe, the stage and its settings' versions. *Built:* (audit 2026-12-20, #8183) one Statements stage, job `find-statements` (`recipes/stages.py`), run by a model or the parser (`fichero-server/tests/unit/recipes/test_find_statements_candidates_5637.py`). *Not built:* Review, Check, Write and Paragraph as stages. *Test:* test_knowledge_recipe_stages.py.
- `etp.screen.knowledge-stages-in-the-recipe-designer` — **[GAP]** (#7819, #7820) the five stages are in the
  Recipe Designer's Choose the Stages, and each has a stage page made of the parts every stage page has: the
  model row with its candidates and the one rule that ranks them (Extract, Review), the cap, the schema's
  version in words, a way to the project's genres and guidance, the list of checks, and what is written.
  *Test:* KnowledgeStagesDesignerTests.swift.
- `etp.recipe.try-on-a-sample-page-writes-nothing` — **[PARTIAL]** (#7819) the Extract, Review and Check stages can
  be tried on one sample page with the recipe's settings as they stand: the answer is the extracted
  statements, the reviewed statements, every verdict with its reason, every span a check refused and every
  flag it raised, the cost and time, and the paragraph the result would give. Nothing is written to the
  project's graph, and the living-person check holds as in a run. *Built:* (audit 2026-12-20, #8183) the Statements stage is tried on copies of the sample pages in a scratch project, writing nothing to the project (`recipes/samples.py`; `fichero-server/tests/unit/recipes/test_open_ended_stage_questions_5805.py::test_suggestions_hold_only_what_a_sample_try_found`). *Not built:* the verdicts, the refused spans, the flags and the paragraph in the answer. *Test:* test_knowledge_recipe_dry_run.py.
- `etp.screen.extracted-and-reviewed-side-by-side` — **[GAP]** (#7819, #7820) in the Recipe Designer, "Try on a
  Sample Page" shows the page beside two columns, what was extracted and what the review made of it: each
  statement a row with its event, its roles, who says so and its date as written; its verdict (kept, fixed,
  rejected, refused by a check) with the reason in a sentence; a fix as before and after; selecting a row
  shows its words on the page; and beneath, the paragraph the result would give. It says what the try cost
  and that nothing was written. *Test:* KnowledgeTrySideBySideTests.swift.
- `etp.recipe.bake-off-is-a-recipe-comparison` — **[GAP]** (#7824; `source.try.bakeoff-is-the-same-tool`) comparing
  models for the knowledge stages is the recipe's own comparison (one record, one code path, the caps and the
  cost shown first), with the statement scorer as its measure: on the project's sample pages against the
  statements a person confirmed or corrected, and, where those are too few, on the gold set's public pages,
  labelled "measured on the benchmark, not on your pages". Its rows are in the designer's Compare. *Test:*
  test_knowledge_recipe_compare.py.

#### Measured, never tuned to

- `etp.extract.gold-set-spans-domains-and-languages` — **[PARTIAL]** (#7824, #7943; R43) the gold set is for measurement
  only and is never the source of a rule. It is pages with hand-checked statements in the shape above (a model
  may draft, a person checks every one): documentary genres for at least half (a will, a sale, a baptism, a
  deposition, an inventory or auction, an account, a certification), and beside them an excavation record, a
  museum catalogue entry, an interview, a newspaper article, a notebook of observations, a letter and a
  literary passage, in at least Spanish, English, French, Portuguese, Arabic and Latin and at least one script
  that is neither Latin nor Arabic (Greek, Cyrillic, Chinese or Devanagari); transcriptions as written, not
  modernised. Each page records its source, its licence and who transcribed it. A third of the pages are
  **held out**: no worker, prompt or test reads them, and only the scorer's totals for them are reported. Pages
  with living people are invented. Six pages of a real archive are one part among these (R46): they are in the
  repository labelled "uncorrected machine transcription", credited "Transcription: Fichero project
  (machine-read)", and cited by archive, series, signature and folio; no person's name stands in the credit. Only public-domain,
  invented and expressly permitted pages are sent to a cloud model. *Built:* (#7943) the coverage reader,
  `knowledge/statements_scorer.gold_set_coverage`, which reads each page's record (genre, language, script, source,
  licence, transcriber, held out, living people, invented, label and citation; never its statements) and names each
  gap from this line in words, and `may_send_to_cloud`; tested by
  fichero-server/tests/unit/knowledge/test_gold_set_coverage.py. *Not built:* the pages themselves and their
  checked statements, which need a person to check them, the six archive pages, and a held-out third kept where no
  worker reads it. *Test:* test_gold_set_coverage.py.
- `etp.extract.statements-are-scored-part-by-part` — **[PARTIAL]** (#7824) one scorer compares a system's statements
  for a page with the gold ones and reports, by language and by genre: statements found and missed, and for
  those found, each part right or wrong (roles, speaker, modality, polarity, date, place, amount, entity
  link), spans refused by the gate, cost and time per page; and it says in words when a cell rests on fewer
  than ten pages. The bake-off runs it over the parser tier, a local model with and without review, and the
  cloud models chosen, within a cap of five dollars; its numbers feed the model-precision screen (#7758).
  *Built:* (audit 2026-12-20, #8183) the scorer of `kg/kg-confidence-and-provenance.md` (`kg.teach.statements-set-and-scorer`, which owns it: `knowledge/statements_scorer.score_statements`, `fichero-server/tests/unit/knowledge/test_statements_set_and_scorer.py`); this line adds only the parts below. *Built:* (#7943) `knowledge/statements_scorer.score_by_part`: found and missed, each part right or wrong, spans refused, cost and time per page, by language, by genre and in total, and the fewer-than-ten-pages note; tested by fichero-server/tests/unit/knowledge/test_statement_scorer.py. *Not built:* the bake-off (Step 11.21, day 31) and its numbers on the model-precision screen (#7758). *Test:* test_statement_scorer.py.
- `etp.para.gold-pages-are-read-end-to-end` — **[GAP]** (#7819) the gold pages are put through extraction, review
  and the paragraph, and the paragraph's own scorer reads the result: every clause traces to a statement,
  nothing a voice reports is said as fact, every denial is said. The paragraph's hand-made evaluation set
  stays beside it. *Test:* test_gold_pages_end_to_end.py.

#### What the paragraph does with it

- `etp.para.attributed-by-default-and-on-confirmation` — **[PARTIAL]** (#7822; `ontology.agency.recorded-as-stated-never-asserted`)
  every clause of the paragraph is attributed to its source by that source's label, and to its speaker where
  it has one ("according to the witnesses of the 1751 suit, the confraternity held the candlestick"), unless
  its kind of statement is one the project lists as plain record for its genre (a baptism entry stating a
  baptism). **A person's confirmation removes the mark "proposed" and the hedge, and never the attribution;**
  two sources that say the same are two attributions, not a fact; a reviewing model's verdict changes no word.
  `kg.para.person-decision-is-plain` stands as written (no hedge); "said plainly" in that spec's table is read
  as "said without a hedge, with its attribution". Reported, hearsay, intended, obliged and conditional
  statements are worded as such from the table; a denial is said. Agency that is not a person's is attributed
  whatever its kind, so the line needs no list of kinds. *Use:* "according to the book of miracles, it healed
  a child", before and after the historian confirms the reading. *RDF:* nothing new: the paragraph is a view.
  *Built:* (audit 2026-12-20, #8183) owned with `kg.para.attributed-to-its-source`: what an image or a river is said to do is attributed; a reported statement is attributed whoever acts; a confirmation drops the hedge and keeps the attribution (`fichero-server/tests/unit/knowledge/test_paragraph_attributes_by_default.py`, all of it). *Not built:* a person's statement with no named source is still said plainly; the plain-record kinds of a genre; reported, hearsay, intended, obliged and conditional wording; a denial said; two agreeing sources as two attributions. *Test:* test_paragraph_attributes_by_default.py.
- `etp.para.an-event-is-one-sentence-and-a-teller-is-named-once` — **[PARTIAL]** (#7822) the paragraph reads the
  shape: an event with its roles is one sentence, composed from a phrase for its kind of event held as data in
  the language's table (a project's own kinds of event get the table's general phrase until the project
  writes one), with each role's entity named in full at its first mention and by its attested short form
  after. Dates are said at the precision held ("in the 1990s", "around 2008", "in Ramadan 726 AH (1326 CE)"),
  and a second event of the same year opens "the same year". A run of statements from one teller names the
  teller once ("According to …"), not in every sentence. Each source is cited by a number, a source cited
  twice keeps its number, and **a source that disputes a statement has its own number**. Two readings of one
  value (the words and the figures of a sum) are said once with the other in parentheses, neither preferred
  by Fichero. **When the teller is also the subject** (an interview, a memoir, a deposition in the first
  person), the sentence does not repeat the name as if it were another's ("According to N., N. worked"): it
  uses the table's self-reference form ("N. recalls working …"), and a pronoun only where the source or the
  person states one; no gender is guessed, in the frame or in a phrase for a kind of event. **When no phrase fits what the
  statement holds** (a kind of event with no phrase, a role the phrase has no place for, a language with no
  table), the paragraph quotes the source's own words for it in quotation marks, attributed, and composes
  nothing. *Use:* a life told
  by its own subject reads as testimony, and a disagreement shows both sources. *RDF:* nothing new: the
  paragraph is a view of statements that are all exported. *Built:* (audit 2026-12-20, #8183) a name in full once, then its short form, and the source numbers (`fichero-server/tests/unit/knowledge/test_paragraph_names.py::test_the_full_name_is_given_once`). *Not built:* an event as one sentence, "the same year", the teller named once, the self-reference form, quoting where no phrase fits. *Test:* test_paragraph_events_and_tellers.py.
- `etp.para.the-renderers-own-repairs` — **[OK]** (#7822, points 7, 8, 11, 12, 14, 15, 16) on statements that
  are already right, the paragraph: prints and sorts years before 1000 and before year 1; opens a sentence
  about a common-noun name with its article and a capital; says a long disambiguating label once; shortens a
  repeated name in English as it does in Spanish, guessing no gender; joins the same object said twice as
  "in 1724 and in 1726"; prints a document's date as "as of"; and puts a statement that dates the thing with
  the dates. *Built:* years of one to four digits, the article (a held gender only) and capital, a label once, the
  same object twice, "as of", a dating verb listed in the table, years before year 1 (parsed, printed with the
  table's era words, sorted first). *Built:* (audit 2026-12-20, #8183) every repair this line lists is built and pinned (`fichero-server/tests/unit/knowledge/test_paragraph_repairs.py`, all of it, and the English short name by `fichero-server/tests/unit/knowledge/test_paragraph_names.py::test_a_language_that_keeps_its_subject_uses_the_short_name`). Re-centring with shipped frames is not a repair of this line: it is `kg.para.recentre-by-frame` in `kg/kg-paragraph-realisation.md`, which owns it (the drafted frames wait for the owner's review). *Test:* test_paragraph_repairs.py, including
  `test_a_year_before_year_one_is_printed_with_its_era_and_sorts_first`.
- `etp.para.the-frame-comes-from-published-locale-data` — **[GAP]** (#7822, point 17; R45) the words Fichero adds
  around a statement (list joining, date phrases, numbers, "according to", plural forms) come, for every
  language, from **published locale data, Unicode CLDR, which is the base** (R45): each language's table is
  generated from it and then holds only the few phrases CLDR lacks. The reasons: it covers about a hundred
  languages and right-to-left text where a resource grammar covers a few dozen, thinly for Latin and Arabic; it
  is maintained by the Unicode Consortium and already ships in the operating system and in Python's libraries, so
  there is no runtime to carry; its licence allows shipping; and it fits the rule that only the frame is
  generated, because the statement's own words are placed and never inflected. The reader chooses the language of
  the frame; a language with no table of its own still joins, dates and shortens from CLDR; no sentence is
  composed by English-only code. **Grammatical Framework is a measured spike** (Step 11.24): it is adopted for a
  language only where the bake-off shows it does something the locale data cannot (agreement or case in the
  frame's own words) and its runtime ships in the app; nothing waits for it. *Test:*
  test_paragraph_frame_from_locale_data.py.
- `etp.lang.one-design-for-translation` — **[GAP]** (#7162, #7825) there is one design: a translation is a
  record on the statement (`kg.lang.translation-is-a-field-on-the-statement`), written by the
  `translate-statements` step, and the translated paragraph is composed from those records
  (`kg.para.two-paragraphs`); nothing is cached by paragraph. #7825 adds only what that design lacked: the
  second paragraph is labelled "Translation · machine · from <language>" with a way back; a name stays as
  written; an institution is glossed once; a term of the period may keep the original in brackets; each
  translated sentence opens the same passage, highlighted in the original; a translation is never matched by
  search and is exported only as a labelled, language-tagged note with its provenance when the project asks;
  and the step passes the living-person check. The English fields written at extraction (`verb_en`,
  `object_en`) become such records, marked machine (`kg/kg-entities-and-statements.md` Step 9.2). A paragraph
  whose frame is in the reader's language around quoted source words is only the fallback for a statement
  with no translation. *RDF:* a translation is `fichero:translation`, a language-tagged literal on the
  statement with `prov:wasGeneratedBy`. *Test:* test_translation_one_design.py.
- `etp.screen.the-translated-paragraph-is-labelled` — **[GAP]** (#7825, #7820) in the Reader the paragraph can be
  read in the original or in translation; the translation always carries its label ("Translation · machine ·
  from Spanish", or "corrected by" a person), never replaces the original, and each of its sentences opens the
  same passage, highlighted in the original. *Test:* TranslatedParagraphReaderTests.swift.

**A question a historian can now ask** (to ship as an example in the console with Step 11.9; written against the
rows above, to be run by the step that adds them): everyone a source says could not sign, with the page.

```sparql
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?person ?words ?page WHERE {
  ?statement rdf:subject ?person ;
             fichero:polarity fichero:denied ;
             fichero:modality fichero:stated ;
             fichero:sourceExcerpt ?words ;
             fichero:sourcePageLabel ?page ;
             rdf:predicate ?relation .
  ?relation rdfs:label "signed"@en .
}
```

#### A statement keeps its versions

A review model's fix, a person's edit and a re-run all change a statement. None overwrites it (#7972): the
earlier wording stays, with who or what changed it and why, so a fix can be seen, doubted and undone, and a
methods section can say what the models did.

- `etp.statement.every-change-is-a-revision` — **[PARTIAL]** (#7972) every change to a statement, by a review model,
  a person, a re-extraction or a re-anchoring, writes a revision: the whole earlier shape, who or what made the
  change (the model and prompt version, or the person), the verdict and the reason (code and text), and the time.
  One path writes statements and it always writes a revision. Going back to an earlier version is itself a
  revision, audited and undoable. A rejected or deprecated statement keeps its whole history. Only the current
  version is exported unless earlier ones are asked for. *Use:* "the model read 3,501; the review made it 3,051
  because the figures and the total agree; a person confirmed" can be read, and reversed. *RDF:*
  `prov:wasRevisionOf` from each version to the one before, each a `prov:Entity` with its `prov:wasGeneratedBy`;
  the current version alone is the `rdf:Statement`. *Built:* (audit 2026-12-20, #8183) a person's edit keeps the earlier reading and who corrected it, and curation changes are appended to `metadata.review_history` (`fichero-server/tests/unit/workflows/test_claim_edit_survives_reextraction.py::test_edit_records_the_superseded_reading_and_who_corrected_it`). *Not built:* a revision record, a model's revisions, revert as a revision. *Test:* test_statement_revisions.py.
- `etp.statement.evidence-is-re-anchored-when-the-transcription-changes` — **[GAP]** (#7972) a span names the
  reading it was cut from. When a newer reading of the page replaces it, each span is looked for again in the new
  text, exactly and then by the spelling tolerance; found, the statement gets a revision with the new place; not
  found, or found with different words, the statement is marked "its evidence changed" and waits for a person,
  with both readings. A span is never moved silently and a statement is never dropped because its page was
  corrected. *Use:* correcting a transcription does not orphan what was already confirmed on it. *RDF:* the new
  `oa:TextPositionSelector` on the new reading; `fichero:evidenceChanged` on a statement that waits. *Test:*
  test_statement_reanchoring.py.
- `etp.screen.a-statements-history-is-seen-and-reverted` — **[GAP]** (#7981, #7972, #7820) a statement's row in
  the Inspector has History: its versions in order, each with what changed (the old value and the new), who or
  what made it (a model drawn as a machine, a person by name), the verdict, the reason in the reader's language,
  and the time; Revert to This Version, which is undoable; and a mark on a statement whose evidence changed,
  which opens both readings side by side. Identifiers `inspector.statement.history`,
  `inspector.statement.history.version.<n>`, `inspector.statement.history.revert`. *Use:* trust in a fix comes
  from seeing it. *Test:* StatementHistoryTests.swift.

#### Extraction speaks the taxonomy

The entity taxonomy is three lists (`kg/ontological-layer.md`, "The entity taxonomy, in one place"): the
**kinds**, closed; the **categories**, which are the project's trees; and the **sources' own words**, always
kept. An extraction that writes "Thing > Tool" speaks none of them (#7973). The owner's ruling of 2026-12-15
(R47) changes one thing in that picture: a model may add a category when nothing fits.

- `etp.extract.speaks-the-taxonomy` — **[GAP]** (#7973; R47) a model gives an entity's kinds only from the closed
  list (person, place, organisation, event, document, object, building, land, image, nature, spiritual being), or
  none; an animal is nature, a saint is a spiritual being, and a statue of a saint is an image that shows one;
  any other word is refused by the path that writes, with a reason code. A model's kind is a proposal until a
  person accepts it, and no model adds a kind. For a category the model is given the project's trees and must
  choose by id: first a category the project has, then one of a starter vocabulary the project accepted; only
  when neither fits may it name a new one (the next line). A membership is written with its span, its reason and
  what proposed it, and is marked proposed until a person decides. The review model may reject a membership or
  choose another category. Every thing keeps the sources' word and its headword whatever category it gets, and a
  thing that fits nothing has its word and no category. A person is never placed in a tree of things. Views and
  the paragraph group by category at any level of the tree ("3 chasubles, 4 albs: liturgical vestments"), saying
  how many of a group's members are still proposed. *Use:* a project's own tree fills as its pages are read, in
  its own terms. *RDF:* `crm:P2_has_type` to the category for an accepted membership; a proposed one as the row
  "Proposed, reviewed, confirmed"; `fichero:sourcesWord`. *Test:* test_extraction_speaks_the_taxonomy.py.
- `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits` — **[GAP]** (#7982, #7973; R47) when no category of
  the project's trees or of its accepted starter trees fits, a model may make one: placed under the best-fitting
  parent, named in the project's language, and marked "made by <model>, <date>, because <reason>" with the items
  that prompted it. A category of the same name under the same parent is reused, never made twice. It is usable
  at once, in grouping, views and the paragraph, and is always shown with a "model-made" mark (the model,
  the date and the reason), and its members count as members at once, each marked model-made the same way until
  a person decides (per the owner, 2026-12-15: usable at once). The person may accept it (it is then theirs), rename it, merge it into another, move it,
  or delete it, whereupon its members go back to the sources' word; each act is undoable and is kept in the
  category's history, and a category a person deleted is not made again by the next run. A project setting says
  whether models may add categories **freely** (the default), **only with my approval** (the category waits in
  the review queue and groups nothing until accepted) or **never** (the sources' word stands). No model renames,
  moves, merges or deletes a category a person made or accepted; no model adds a kind; a person is never in a
  tree of things. *Use:* a project that never built a tree for tools still sees its tools together, and decides
  whether the grouping is right. *RDF:* a model-made category is a `skos:Concept` with `prov:wasAttributedTo` the
  model and `fichero:proposedCategory` until accepted; it is left out of an export of accepted values unless
  asked for. *Test:* test_model_made_categories.py.
- `etp.taxonomy.starter-trees-from-a-vocabulary-are-offered` — **[GAP]** (#7983, #7973) a project may start its
  trees from a published vocabulary: chosen branches of the Getty Art & Architecture Thesaurus's Objects facet
  (costume, furnishings, tools and equipment, containers, visual works) ship as a dated snapshot with its
  attribution and its labels in the languages it has; they are offered at setup ("Describe what you want") and
  under Knowledge › Categories, and nothing is brought in unasked. A branch a person picks becomes categories of
  the project's tree, each linked to its address in the vocabulary, and the person may rename, prune and extend
  them; the import is one audited batch with one undo. The same import reads a project's own list and any
  vocabulary given as SKOS. *Use:* "lighting devices › candlesticks" on the first day, and an export other
  collections can read. *RDF:* `la:equivalent` (and `skos:exactMatch`) from the category to the vocabulary's
  address. *Test:* test_starter_trees_from_a_vocabulary.py, StarterTreesOfferTests.swift.
- `etp.screen.proposed-memberships-and-categories-are-reviewed-in-bulk` — **[GAP]** (#7984, #7973, #7820; R47)
  under a category in Knowledge › Categories, its proposed members are rows (the sources' word, the entity, the
  words on the page, the reason, what proposed it); a person selects many and accepts, refuses or moves them, as
  one audited batch with one undo. A category a model made shows its mark and its "made by" line, with Accept,
  Rename, Merge Into, Move and Delete, and its History. The setting "Models may add categories" is here and in
  the project's settings. Accepted and refused memberships are training rows
  (`proto.taxonomy.accepted-memberships-are-training-rows`). Identifiers `kg.categories.proposed`,
  `kg.categories.proposed.row.<id>`, `kg.categories.proposed.accept`, `kg.categories.model-made.<id>`,
  `kg.categories.models-may-add`, `kg.categories.starter`. *Use:* forty proposed candlesticks accepted in one
  sitting. *Test:* MembershipsBulkReviewTests.swift.

#### Behaviours: colonial records, extraction and claims (cited from section M of `kg-entities-and-statements.md`)

The full behaviour, its found counts and its test are in section M of `kg/kg-entities-and-statements.md`; each line
here names the same identifier and does not restate it.

- `etp.colonial.every-folder-with-a-reading-is-extracted` — **[GAP]** (#8357) the entity step and the claim step run
  on every folder that has a chosen reading, with a per-folder coverage table of pages read, extracted and failed,
  and a failed run's partial rows are marked or taken back. Full: `kg.review.every-folder-with-a-reading-is-extracted-and-reported`.
  *Test (to write):* test_extraction_coverage_report.py.
- `etp.colonial.claim-is-a-typed-fact` — **[GAP]** (#8358) a claim writes subject, verb and object with a verbatim
  span checked against the reading; a span not found is rejected and a non-fact is dropped before it is stored.
  Full: `kg.review.claim-is-a-typed-fact-with-a-quoted-span`. *Test (to write):* test_claim_typed_fact_shape.py.
- `etp.colonial.dates-in-date-fields` — **[GAP]** (#8359) a date lives in a date field with its role, precision and
  quoted words, never as a subject or an entity; a reviewed model pass proposes it and a person accepts each row.
  Full: `kg.review.dates-live-in-date-fields-with-role-and-source`. *Test (to write):* test_date_cleanup_pass.py.
- `etp.colonial.names-anchored-in-the-chosen-reading` — **[PARTIAL]** (#8360) the entity extractor reads the chosen
  reading only and anchors each name by page and offset; an unanchorable name is a defect row. Full:
  `kg.review.extractor-reads-and-anchors-the-chosen-reading`. *Test:* test_entity_anchor_in_chosen_reading.py.
- `etp.colonial.taxonomy-seeded-for-the-period` — **[GAP]** (#8361; builder #7929) a taxonomy tree for colonial
  property and religious records is seeded, and a proposal never defaults to `other`. Full:
  `kg.review.taxonomy-for-colonial-property-and-religious-records`. *Test (to write):* test_seeded_period_taxonomy.py.
- `etp.colonial.relation-kinds-and-typed-amounts` — **[GAP]** (#8366) a registry of relation kinds with typed ends,
  an evidence span and a role-bearing date, and amounts as typed fields with value, currency and unit. Full:
  `kg.review.relation-kinds-and-typed-amounts`. *Test (to write):* test_relation_kinds_and_amounts.py.

## Entities, things and places, part 2: making sense of it: views, outputs, more of the graph, the automatic run, the review queue, predictions — Design Spec (#7819)

> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 2 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

### What the person sees (part 2)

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

### Making sense of it: views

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

#### Behaviours: views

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

#### Two built-in sets of views, for any graph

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

#### Biographies, in sentences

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

#### Deterministic outputs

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

#### More of the graph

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

### Automatically, and where you look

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
  `kg.queue.refuse`, `kg.queue.fix`. *Built:* (audit 2026-12-20, #8183) separate sheets for statements and same-person pairs (`fichero/Tests/Unit/general/Models/StatementReviewQueueModelTests.swift`, `fichero/Tests/Unit/general/Models/SamePersonPairsModelTests.swift`). *Not built:* Knowledge › Needs Your Eye. *Test:* KGReviewQueueTests.swift.

#### The Statements recipe, in plain words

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

#### Render, review, repair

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

#### The baseline: the graph that exists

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

#### Predictions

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

#### Behaviours: colonial records, review queue (cited from section M of `kg-entities-and-statements.md`)

The full behaviour, its found counts and its test are in section M of `kg/kg-entities-and-statements.md`; each line
here names the same identifier and does not restate it.

- `etp.colonial.non-entities-reviewed-out` — **[GAP]** (#8363) a model pass reviews each entity with its excerpt and
  proposes keep, retype, merge or reject, and a person accepts; the extractor skips page furniture. Full:
  `kg.review.non-entities-are-reviewed-out`. *Test (to write):* test_non_entity_review_pass.py.
- `etp.colonial.review-trail-and-precision` — **[GAP]** (#8365) every extraction run ends in the review queue, each
  entity and claim records its reviewer, what and when, and each model's precision comes from the reviewed sample.
  Full: `kg.review.review-trail-and-precision`. *Test (to write):* test_review_trail_and_precision.py.

## Entities, things and places, part 3: places, new kinds of evidence, linked data, search, rights, screens, problems, consolidation — Design Spec (#7819)

> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 3 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

### What the person sees (part 3)

**Where it lives.** As part 1's "What the person sees" says for the whole spec: the Entities row in the sidebar
opens the table (filtered to places, it is the gazetteer); the Inspector shows an entity's authority links and
its Rights; the Reader opens a life with its track on a map, a 3D model, and a trench's matrix; the search field
in the toolbar opens any of it and Show Query opens the SPARQL console; File › Import and File › Export bring
evidence in and take the graph out; Settings › Knowledge lists the outside sources.

**States.** Empty, loading, error and restricted are as part 1 states them, and each screen's own are on its
line under "Screens for everything" below.

**Acceptance.** The index's "Acceptance" (`kg/entities-things-and-places.md`).

### Places

Places are entities of kind place, and everything about them is owned by three child specs:
`../source/maps-and-georeference.md` (control points, the transformation, a segment's place in the world,
gazetteer links, names and geometries over time, formats), `../explore/place.md` (the maps a historian reads: a
place has a shape, as-of, journeys, flows, a historical map as ground) and `kg/kg-rendering.md` (when and where on
a card). The project's gazetteer and name list, which had a short spec of their own, are **folded in here** with
their ids unchanged ("Consolidation").

**An entry** (from the folded spec). For a place: its forms as written (each with language, period and the
passages it occurs in), a preferred form, types (town, river, hacienda, parish), geometries over time with their
sources, and links. For a person or a body: forms as written, a preferred form, roles and dates as attested,
relations, and links. Every fact names its source. **The preferred form** is chosen by a person, or by a stated
rule where none has: the form the project's confirmed authority link gives, else the most frequent form in the
sources; the rule is shown beside the form. **Links are proposed, then confirmed**: candidates from Wikidata, the
World Historical Gazetteer, Pleiades, the Getty TGN and GeoNames (and, for people and bodies, the authority
files) are ranked by name, type, place and period, each with its evidence; a confirmed link can be undone; links
are proposed as a recipe step, throttled, so the worklist fills by itself (ruled by the manager 2026-11-30, kept
by R18; other sources are added per project). **What an authority adds** (coordinates, types, other names, dates of existence, a parent region) is kept
as statements whose source is the authority and the date fetched, in their own layer; they never overwrite what
the pages say, and where they disagree both stand, marked. **Merges and splits are proposals.** **How good it is,
shown:** how many mentions are linked to an entry, how many are unresolved (a worklist), entries with conflicting
coordinates or dates, likely duplicates, entries with no authority link. **Export:** Linked Places Format for the
gazetteer, CSV and Excel for both lists, RDF with authority addresses, and the published site's place and name
pages (`../export/public-site.md`), with the living and the recently dead withheld there by default
(`site.living-withheld`; R18).

**Practice carried from the folded spec.** The Linked Places Format (a place as a GeoJSON feature with dated
names, dated geometries, types and links) is what the World Historical Gazetteer reads and writes. Prosopography's
rule is never to merge two people without evidence, and record-linkage practice scores candidate pairs and keeps a
merge reversible with both originals; both are `names.merge-is-a-proposal`. The merge itself is
`kg/kg-tables.md`'s, the resolution that avoids bad merges is `kg/kg-readable-representation.md`'s, a place a
source only implies is `EvidentialPlace` (`../source/maps-and-georeference.md`), and the plan's reason for one
gazetteer per project is the master plan's section 16, item 4. **Fixtures** (from the folded spec's test matrix):
places and people from the archive and the 1740 sale records, with known variant spellings and their Wikidata and
World Historical Gazetteer matches; Steps 5.1 to 5.3 use them.

**Things and events on both maps.** A thing is where its statements put it: the place of a mention, the place of a
move, the find spot of a find. The line that links items and entities to locations on the contemporary map and on
a georeferenced historical map is `source.geo.items-and-entities-link-to-locations-on-either-map`; a place put on
a historical map by hand is `explore.place.placed-by-hand-on-a-historical-map`; a map that is not georeferenced
is a ground of its own (`explore.place.unreferenced-map-is-a-ground-of-its-own`). What this spec adds is the
thing's own track: its places in date order, from its move events and attestations, drawn as a journey.

#### Behaviours: places (the gazetteer and the name list, folded in; ids unchanged)

- `gazetteer.one-per-project` — **[GAP]** (#5380) a project has one gazetteer of its places, each entry with every
  form as written (language, period, passages), types, geometries over time and links. It is a view of the
  entities of kind place in the Entities table that exists (grouped and filtered), never a second list. Built in
  part: names and geometries over time are stored and read (`source.geo.names-over-time`,
  `source.geo.geometry-over-time`). *RDF:* each place is a `crm:E53_Place`; in the bundle's reference lists
  (`profile.reference.skos-lists`) it has a `skos:Concept` of its own in the gazetteer's `skos:ConceptScheme`,
  whose `foaf:focus` is the place. *Test:* test_project_gazetteer.py.
- `names.one-per-project` — **[GAP]** (#5380) a project has one canonical name list of its people and bodies, each
  with every attested form and its passages, roles and dates as attested; the same table, filtered to people and
  organisations. *Use:* families searching a published archive find their people through this list. *RDF:* each
  form a `crm:E41_Appellation` (`crm:P1_is_identified_by`) with its language and its source. *Test:*
  test_project_name_list.py.
- `names.preferred-form-rule` — **[GAP]** (#5380) each entry's preferred form is chosen by a person or by the
  stated rule (the confirmed authority's label, else the most frequent form), shown beside it. *RDF:*
  `skos:prefLabel` for the preferred form, `skos:altLabel` for the others. *Test:* test_preferred_form_rule.py.
- `gazetteer.links-proposed-confirmed` — **[GAP]** (#5380) authority links are proposed with their evidence and
  confirmed by a person; a confirmed link can be undone. Candidates and the typed link are built on the engine
  side for places (`source.geo.gazetteer-candidates`, `source.geo.gazetteer-typed-record`, both [PARTIAL]); this
  line is met when the same holds for people and bodies and a person can do it in the app
  (`kg.entity.authority-link-create`). *RDF:* a confirmed link is `la:equivalent` the authority's address (R32;
  the row "Authority link" of the mapping); a proposed one is never exported. *Test:*
  test_authority_links_are_confirmed.py.
- `gazetteer.enrichment-kept-apart` — **[GAP]** (#5380) facts fetched from Wikidata or a gazetteer are statements
  sourced to it and the fetch date, in their own layer, never overwriting what the pages say; disagreements stand
  side by side, marked. The layer is `kg.enrich.imported-vs-extracted-layers` (#1674); this line adds that the
  gazetteer and the name list show which layer a value is from. *RDF:* `prov:wasDerivedFrom` the authority's
  address, `prov:generatedAtTime` the fetch. *Test:* test_enrichment_is_kept_apart.py.
- `names.merge-is-a-proposal` — **[GAP]** (#5107, #5380) likely duplicates are offered with evidence for and
  against; nothing merges by itself; a merge keeps every form and passage and can be split again. The machinery is
  `people.record.link-is-a-proposal-with-reasons` and `people.record.split-and-merge-are-undoable`; this line is
  met when the two lists offer it. *Test:* test_name_list_merge_proposals.py.
- `gazetteer.quality-shown` — **[GAP]** (#5380) the lists show linked and unresolved mentions, conflicts, likely
  duplicates and unlinked entries, with the unresolved ones as a worklist. *Use:* "as good as possible" is these
  numbers going down, and the worklist says what to do next. *Test:* test_gazetteer_quality_counts.py.
- `gazetteer.export` — **[GAP]** (#5380) the gazetteer exports as Linked Places Format, both lists as CSV and
  Excel, both as RDF with authority addresses, and both as the published site's place and name pages
  (`../export/public-site.md`); every one passes the gate for what leaves. Linked Places out is built on the
  engine side (`source.geo.linked-places-out` [PARTIAL];
  fichero-server/tests/unit/api/test_places_export_as_linked_places.py); not built: the name list, CSV and Excel,
  the RDF, the site's pages, and any command in the app. *Test:* test_gazetteer_export.py.

#### Behaviours: places (new)

- `etp.place.track-of-an-entity` — **[GAP]** (#7819) one read returns, for an entity of any kind, its places in
  date order: each stop with its place, its date as the source bounds it, the statement and page it rests on, and
  whether the stop is a move the source records or only an attestation there; stops with no place the project can
  locate are returned and counted, never dropped. *Use:* where was the image between 1702 and 1740, and which
  page says so. *RDF:* each stop is a `crm:E9_Move` (recorded) or an attestation with `crm:P7_took_place_at`.
  *Test:* test_entity_track.py.
- `etp.place.track-drawn-on-either-map` — **[GAP]** (#7819) the entity's page and the map views draw that track on
  the contemporary map and, where the project has one, on a georeferenced historical map, by the journey drawing
  `explore.place.journeys` owns (a stop opens its entry: `explore.place.journey-stops-open-the-entry`); a recorded
  move is a solid line, a passage with no record a broken one. a11y: `kg.entity.track`, `kg.entity.track.stop.<n>`.
  *Test:* EntityTrackMapTests.swift.
- `etp.place.as-of-and-linked-places-have-a-door` — **[GAP]** (#7819) the two built reads with no screen get one:
  the place's card has an "as of" date field that shows its name and boundary at that date
  (`GET /api/entities/{id}/place`), and File › Export has Linked Places for a selection of places
  (`GET /api/entities/{id}/linked-places`). *Test:* PlaceAsOfTests.swift.

### New kinds of evidence

Five kinds of material join pages, maps and recordings as evidence for entities: 3D models, point clouds,
reflectance images, an excavation's records and a library's records. Each is kept small: it reuses
the source model (a source is a node with segments; a mention is a segment that names an entity), and adds only
what the material needs.

#### 3D models, point clouds and reflectance images

**Prior art.** USD and USDZ (what Apple's platforms draw natively, in Quick Look and RealityKit) and glTF 2.0 (the
open interchange format for 3D; binary `.glb`), which museums publish with a Linked Art record of the object.
Apple's Object Capture makes a USDZ model from photographs (`PhotogrammetrySession` on the Mac; a guided capture
on an iPhone or iPad with LiDAR since iOS 17). **Point clouds** come from laser scanning and photogrammetry as PLY,
LAS and its compressed form LAZ (the survey standard), and E57; they are read in viewers such as CloudCompare and
Potree, which tile a large cloud so only what is looked at is loaded. **Reflectance transformation imaging (RTI)**
photographs a surface under many lights and fits, for every pixel, how it answers to light, so a reader can move
the light afterwards: polynomial texture maps (`.ptm`) and the hemispherical-harmonics `.rti` files of the
RTIBuilder and RTIViewer tools; epigraphers, numismatists and papyrologists use it to read worn inscriptions.
IIIF Presentation 4, in draft when this was written, adds 3D scenes and a point selector; it has no agreed form
for RTI. W3C Web Annotation already lets an annotation target a part of a resource through a selector. We adopt:
the files as they come, each a source, an annotated point or area as a segment, and no format of our own.

**The design.** A 3D model, a point cloud and a reflectance image are three **source kinds**, as a recording or a
map is (`../source/source-model.md`): a node with a file, a thumbnail, attributes and segments. A **segment on a
model or a cloud** is a point or an area on it (a point, or a closed line of points, in the file's own
coordinates, with the camera that showed it); a **segment on a reflectance image** is a region in image
coordinates, exactly as on a photograph, with the light it was marked under. So a mention, a note, a reading of
an inscription or a rights record rests on any of them as on a region of a page. Each has a **viewer** in the
Preview, and the Inspector shows the selected segment. **Object Capture** is a recipe tool: a folder of
photographs in, a model out, the photographs kept as the model's own sources, the run recorded like any step.
Each is evidence of a thing, linked to it by `etp.life.a-source-can-be-the-thing`.
`../source/undeciphered-scripts.md` asked for 3D scans and RTI sets first (`decipher.source.3d-and-rti`, #5366);
that line keeps its own renditions for reading signs and stands on the source kinds defined here (R15).

**What the platform draws, and what it does not.** RealityKit and Quick Look load USD-family files. They do not
load glTF, a point cloud or an RTI file. A glTF or GLB file is therefore kept as the original, exported unchanged,
and drawn from a USDZ made from it on import. A point cloud and a reflectance image are drawn by Fichero's own
renderers on the platform's graphics framework (Metal).

**The dependencies, approved by the owner (R34, R35), and why each** (licences and dates read on 2026-12-15):

| Job | Library | Licence | Why this one |
|---|---|---|---|
| glTF and GLB to USDZ, in the app | **GLTFKit2** | MIT | a Swift and Objective-C loader that gives a SceneKit scene, which the platform's own writer saves as USDZ; no second runtime. Its notes say it does not yet conform to all of glTF 2.0, so a file that does not convert is kept and says so. The alternative read, Adobe's file-format plug-ins for OpenUSD, needs a whole OpenUSD build |
| LAS and LAZ, on Fichero Server | **laspy** with its **lazrs** backend | BSD-2-Clause; MIT | laspy 2.7 is pure Python and current (January 2026); lazrs ships ready-built for Apple silicon, so nothing is compiled on the person's Mac. LASzip itself (Apache-2.0) and PDAL (BSD) were read and are heavier native builds |
| E57, on Fichero Server | **pye57** | MIT, over libE57Format (BSL-1.0) | it wraps the library CloudCompare, MeshLab and FreeCAD read E57 with, and installs on Apple silicon; the pure-Rust `e57` package (MIT) is newer and marked alpha |
| PLY; `.ptm` and `.rti` | none: Fichero's own readers | | PLY is simple; the two programs that read RTI files (Relight, OpenLIME) are under the GPL and are not used or copied. The readers are written from the formats' published descriptions, which this review did not fetch: the step confirms them first |

Each is named in `NOTICE` and the licence list by the step that adds it.

- `etp.model3d.is-a-source-kind` — **[GAP]** (#7819, #5366) a USDZ, glTF or GLB file imports as a source of kind
  3D model: stored by content hash like any original, with a rendered thumbnail, its size, its units where the
  file states them, and its attributes through the one resolver; it appears in the Library, in search and in
  exports like any source. A glTF or GLB file is stored and exported as it came, and is drawn from a USDZ that
  GLTFKit2 and the platform's writer make from it on import (R34); a file that does not convert is still a
  source, and its Preview says in words that it cannot be drawn. No 3D file is a source today (the 3D canvas
  is a view of cards, not a source). *Use:* the object itself, not only its photograph, sits beside the pages
  that mention it. *RDF:* the row "3D model" of the mapping. *Test:* test_3d_model_is_a_source.py.
- `etp.model3d.viewer` — **[GAP]** (#7819) the Preview shows a 3D model in a viewer on the Mac, iPad and iPhone
  (RealityKit, the platform's own, for USD-family files): turn, zoom, reset, a light that can be moved for raking
  light, and the model's segments as marks; empty, loading, a file that cannot be read and a file that cannot be
  drawn yet each say so in words. a11y: `preview.model3d`, `preview.model3d.reset`, `preview.model3d.mark.<id>`.
  *Test:* Model3DViewerTests.swift.
- `etp.model3d.point-and-area-are-segments` — **[GAP]** (#7819) a person marks a point or an area on a model and it
  is a segment: it has an id, it can be named, read, noted, linked to an entity and given a rights record, and a
  citation of it opens the viewer turned to it. It is stored in the model's own coordinates with the units, so it
  survives a re-export of the file at another size only if the file's coordinates are unchanged, and says so when
  they are not. *Use:* the maker's mark under the foot of a chalice is cited as exactly as a line of a will.
  *RDF:* an `oa:Annotation` whose target is the model with a point or area selector (IIIF Presentation 4's where
  it is published; until then a selector declared in the bundle). *Test:* test_3d_segment.py.
- `etp.model3d.object-capture-is-a-recipe-tool` — **[GAP]** (#7819) a recipe tool on the Mac makes a model from a
  folder of photographs with Apple's Object Capture, as a job in Activity that can be stopped; the photographs
  stay as sources and the model records which photographs and which settings made it; on a Mac that cannot run
  it, the tool is dimmed and says why. The Mac is a choice, not a limit of the platform: the guided capture on an
  iPhone or iPad is not built here. *RDF:* the run is a `prov:Activity`, the photographs `prov:used`, the model
  `prov:wasGeneratedBy` it. *Test:* test_object_capture_tool.py (the tool's contract, with a stub in place of
  the session), ObjectCaptureToolTests.swift.
- `etp.model3d.exports-with-its-marks` — **[GAP]** (#7819) a model, a point cloud and a reflectance image each
  export as the file they came in as, with their segments as annotations and their record of the thing, in the
  bundle of `../export/open-standards-profile.md`; rights are applied as for an image (a restricted one is left
  out and counted). *Test:* test_3d_model_export.py.
- `etp.model3d.point-cloud-is-a-source-kind` — **[GAP]** (#7819, #5366; ruled R15, R35) a PLY, LAS, LAZ or E57 file imports as a
  source of kind point cloud: stored by content hash, with its number of points, its bounds, its units, its
  coordinate reference system where the file states one (`source.geo.crs-explicit`), whether it has colour and
  intensity, and a rendered thumbnail. A cloud too large to hold is tiled once into a derived store that says its
  age, so opening it reads only what is looked at and memory stays bounded on an 8 GB Mac. LAS and LAZ are read
  with laspy and lazrs, E57 with pye57, PLY by Fichero's own reader; an E57 file with several scans imports as
  one source with the scans as its parts. *Use:* the scan of a church interior or of a trench is evidence beside
  the plan and the register. *RDF:* the row "Point cloud; reflectance image" of the mapping, with
  `dcterms:extent` (the number of points); a georeferenced cloud has `geo:hasBoundingBox`. *Test:*
  test_point_cloud_is_a_source.py (one small file of each of the four formats).
- `etp.model3d.point-cloud-viewer` — **[GAP]** (#7819) the Preview draws a point cloud on the Mac and iPad (and
  reads it on iPhone): turn, zoom, reset; point size; colour by the file's colour, by height or by intensity; a
  section plane that cuts the cloud; and the distance between two picked points in the file's units. It draws
  within a budget of points and says in a line how many of how many are drawn. Empty, loading and a file that
  cannot be read say so in words. a11y: `preview.pointcloud`, `preview.pointcloud.reset`,
  `preview.pointcloud.colour`, `preview.pointcloud.section`, `preview.pointcloud.measure`. *Test:*
  PointCloudViewerTests.swift, test_point_cloud_tiles.py.
- `etp.model3d.rti-is-a-source-kind` — **[GAP]** (#7819, #5366; ruled R15) a `.ptm` or `.rti` file imports as a
  source of kind reflectance image: stored by content hash, with its size, the kind of fit and the number of
  lights where the file states them, and a thumbnail under the default light. It is also a page: regions and
  lines can be found and read on any rendering of it, and a reading records the light it was made under. *Use:* a
  worn inscription or a seal is read under the light that shows it, and the reading says which light. *RDF:* the
  row "Point cloud; reflectance image" of the mapping; in IIIF it is a canvas with its default rendering, the
  original file carried in the bundle. *Test:* test_rti_is_a_source.py.
- `etp.model3d.rti-relight-viewer` — **[GAP]** (#7819) the Preview of a reflectance image has a light a person
  drags over a half-sphere, with the renderings the field uses (default, specular enhancement, the surface
  normals), zoom and reset; Save Rendering keeps the image under the present light as a derived image that cites
  the file and the light. Empty, loading and a file that cannot be read say so in words. a11y: `preview.rti`,
  `preview.rti.light`, `preview.rti.rendering`, `preview.rti.save-rendering`. *Test:* RTIViewerTests.swift,
  test_rti_render.py (one pixel's value under a named light, against a fixture).
- `etp.model3d.marks-on-clouds-and-reflectance-images` — **[GAP]** (#7819) a point or an area on a point cloud is
  a segment as on a model, stored in the cloud's own coordinates and coordinate reference system; a region on a
  reflectance image is a segment in image coordinates that also records the light and the rendering it was marked
  under; a citation of either opens the viewer turned, or lit, as it was. *RDF:* an `oa:Annotation` with the
  selector of `etp.model3d.point-and-area-are-segments`, or an image region selector with `fichero:lightDirection`.
  *Test:* test_cloud_and_rti_segments.py.
- `etp.model3d.vision-pro-later` — **[GAP]** (#7819; ruled R15: later) a model opens at true size in a headset
  (visionOS) with its marks. Not scheduled and built by no step of this spec; kept so the viewer is built on the
  platform's 3D framework and not on a web view that would not carry over.

#### Archaeological data

**Prior art.** CIDOC-CRM with its extensions CRMarchaeo (the excavation: a stratigraphic unit, an excavation
process unit, the physical and stratigraphic relations between units) and CRMsci (an encounter event: a thing was
found, at a place, by someone). The single-context recording system and the Harris matrix (every layer, cut and
fill is a numbered context; the relations above, below, cuts, fills and equal to make the matrix, drawn with the
earliest at the bottom and only the direct relations as lines). Matrix editors exist as separate programs (Harris
Matrix Composer, Stratify) and inside site recording systems; they keep the matrix apart from the written
record. In practice the data arrives as tables: a context register, a finds register, a small-finds list with
coordinates, and photographs and drawings. We adopt: the context as the unit, five relations, the find with its
context and its find spot, the excavation as an event, and the matrix as a drawing of the relations that can be
edited where it is drawn (R14). We do not build a site recording system or a GIS.

**The design.** Three things, each already something Fichero has, and one drawing of them:

| Archaeology | In Fichero | Adds |
|---|---|---|
| a **find** (an artefact, a sample, a bone) | an entity of kind object or nature, in the project's categories (pottery › glazed wares) | its find number, its context, its find spot |
| a **context** (a layer, a cut, a fill, a structure; a trench; a site) | an entity of kind place, part of its trench and site (`kg.card.parts-are-links`) | its number, its type, its relations to other contexts |
| an **excavation**, and the finding of one find | an event with roles (excavator, the thing found, the place) | the date, the method where stated |
| the **matrix** of a trench or a site | a view of the relations between its contexts, in the Reader | boxes, lines, phases, checks |

A **find spot** is a place with coordinates in a stated coordinate reference system, converted and stored as
every coordinate is (`source.geo.crs-explicit`, `source.geo.crs-stored-as-wgs84`); a local site grid is a
coordinate system the project declares, kept as given when it cannot be tied to the earth. A **stratigraphic
relation** is a typed relation between two contexts from a short fixed list (above, below, cuts, fills, equal to),
each resting on the register line that states it or, when drawn by hand, on the person who drew it. The registers
are **sources**: a context sheet or a row of the finds register is the evidence, cited like a line of an
inventory, and the tables import through structured data (`../source/structured-data.md`: rows from lines, rows
that make statements). **Human remains** are sensitive by default (R8): a burial's find and its find spot ask
before they leave.

**The matrix editor** (R14). The matrix is not a second record: every box is a context and every line is one of
the relations above. Editing the drawing edits those relations, as audited, undoable actions; a relation drawn by
hand is the person's statement and says so. The vertical order is the stratigraphy's and is computed, so the same
relations always draw the same matrix; a person moves a box sideways and groups boxes, never up or down against
the relations. A contradiction (a loop) is drawn and listed, never resolved by Fichero, because an excavator may
be recording a real problem in the record.

- `etp.arch.find-context-spot` — **[GAP]** (#7819) a find, a context and a find spot are recorded with the fields
  above, as cards of seeded categories a project may rename or extend (find; context with its type; trench; site),
  on the entity model that exists; a find has at most one context and one find spot per source that states them,
  and where two registers disagree both stand. *Use:* a historical archaeologist sets the sherds of a house
  beside its inventories. *RDF:* the rows "Find", "Context" and "The finding of a find" of the mapping. *Test:*
  test_arch_find_context_spot.py.
- `etp.arch.stratigraphy-is-relations` — **[GAP]** (#7819) the relations above, below, cuts, fills and equal to
  are types of relation between two contexts, seeded once, each with its inverse, each resting on its source; a
  read returns a context's relations and, for a trench, the order they imply, and says where the stated relations
  contradict each other (a loop) without resolving it. *RDF:* the row "Stratigraphic relation" of the mapping.
  *Test:* test_arch_stratigraphic_relations.py.
- `etp.arch.registers-import-as-tables` — **[GAP]** (#7819) a context register and a finds register in CSV or
  Excel import through the structured-data path with a column mapping the person confirms, a dry run that says
  what would be made, and one undo; every find, context and relation made cites its row. *Test:*
  test_arch_registers_import.py.
- `etp.arch.seen-in-the-app` — **[GAP]** (#7819) a find's page shows its context, its find spot on the map (and on
  a georeferenced site plan), its photographs, drawings, models and scans, and its life; a context's page lists
  its finds and its relations as a table (above, below, cuts, fills), each opening the context it names, and
  opens its trench's matrix at its box; the Entities table filters by context and by trench. a11y:
  `kg.arch.context`, `kg.arch.relations`, `kg.arch.finds`. *Test:* ArchContextPageTests.swift.
- `etp.arch.matrix-is-drawn-from-the-relations` — **[GAP]** (#7819; ruled R14) one read returns the matrix of a
  trench or a site: a box per context with its number, type and level, the earliest lowest; a line for each
  direct relation only (a relation that others already imply is kept in the record and drawn faint when asked
  for); contexts stated equal side by side, joined; a cut and a fill told apart by the box's shape and its label,
  never by colour alone; every loop listed. The Reader draws it, with zoom, fit, and a box that opens its
  context. The same relations always give the same drawing. Empty says "No relations between contexts yet."
  a11y: `kg.arch.matrix`, `kg.arch.matrix.box.<number>`. *Use:* the excavator's argument about the order of
  events is read at a glance, and every line of it opens the sheet that states it. *RDF:* the relations
  themselves; the drawing is derived and not exported as data. *Test:* test_arch_matrix_layout.py,
  ArchMatrixViewTests.swift.
- `etp.arch.matrix-is-edited-where-it-is-drawn` — **[GAP]** (#7819; ruled R14) in the matrix a person adds a
  context (a new box, numbered), draws a relation by dragging from one box to another and choosing above, cuts,
  fills or equal to, changes or deletes a relation, moves a box sideways, and does each from the keyboard and the
  menu as well (Knowledge › Matrix). Every edit is one audited, undoable action on the relations of
  `etp.arch.stratigraphy-is-relations`; a relation made by hand is recorded as the person's, may cite a register
  line or a drawing, and one that cites nothing is shown as "no source" and counted. An edit that makes a loop is
  kept and flagged at once. No model draws, proposes or changes a relation. A viewer reads the matrix and cannot
  edit it; iPad edits as the Mac does; iPhone reads. a11y: `kg.arch.matrix.add-context`,
  `kg.arch.matrix.relation.<id>`, `kg.arch.matrix.relation-type`. *Test:* test_arch_matrix_edits.py,
  ArchMatrixEditTests.swift.
- `etp.arch.matrix-phases-and-checks` — **[GAP]** (#7819; ruled R14) contexts are grouped into named phases and
  features (a group is a category of the project; a group collapses to one box and opens again), and the matrix
  has a list of checks beside it: loops, contexts with no relation, the same pair related two ways by two
  sources, relations another already implies. A date on a context (from a dated find or a documented event)
  bounds the contexts above and below it as "no earlier than" and "no later than"; each bound is shown as
  derived, with the contexts and the find it comes from, and is never written as a statement. *Use:* the phasing
  of a site is the archaeologist's interpretation, kept apart from the recorded relations and changed without
  touching them. *RDF:* a phase is a `skos:Concept` and membership `crm:P2_has_type`; a derived bound is not
  exported. *Test:* test_arch_matrix_phases_and_checks.py.
- `etp.arch.matrix-exports` — **[GAP]** (#7819; ruled R14) the matrix exports as a drawing (PDF and SVG), as a
  graph file (GraphML) and as a table of relations (CSV), each relation with its source, through the gate for
  what leaves. *Test:* test_arch_matrix_export.py.
- `etp.arch.matrix-imports` — **[GAP]** (#7819; ruled R36) a matrix made elsewhere is read from a table of
  relations (CSV: one row a relation, with the two context numbers, the relation, and optionally its source),
  and from a Graphviz DOT file (nodes are contexts, edges are relations; R42), which matrix programs widely
  export; another program's file when a user brings one. Each import is a
  dry run first that says what contexts and relations would be made and which already exist, then one audited
  batch with one undo; every relation made says it came from that file, and a relation the file states and the
  project's registers contradict is kept and flagged, as any loop is. The table of relations is built first.
  *Use:* an excavation's matrix, drawn years ago in another program, is not redrawn by hand. *Test:*
  test_arch_matrix_import.py.
- `etp.arch.exports` — **[GAP]** (#7819) finds, contexts, relations and find spots export in RDF by the mapping,
  as tables (one per register, with the row each record came from), and find spots as GeoJSON with their
  coordinate reference system said; a find spot marked sensitive is exported as its mark says (left out, or
  blurred to a region). *Test:* test_arch_export.py.

#### Library entries

**Prior art.** MARC 21 (what library catalogues serve, as binary records and as MARCXML), BIBFRAME 2 (the Library
of Congress's linked-data model: a work, its instances, and items), Dublin Core (fifteen flat fields, the lowest
common denominator), and LRMoo (the CIDOC-CRM form of the library reference model). Book historians and
provenance researchers work at the level of the **copy**: its bindings, inscriptions, bookplates, shelfmarks and
sale records. We adopt: BIBFRAME's three levels as the shape, MARC, MARCXML, BIBFRAME and Dublin Core as what is
read, and the copy as a thing with a life.

**The design.** Three levels, two of which exist in the design already:

| Level | In Fichero | Owner |
|---|---|---|
| the **work** (a text, whoever printed it) | a reference, as a cited work is; never a kind of entity | `kg.card.kinds-reach-things-and-works`, `export/citations-and-bibliography.md` |
| the **edition** (one printing: place, printer, year, format) | a reference of its own, linked to its work | this spec |
| the **copy** (this one book: this library, this shelfmark) | an entity of kind object in the category "books", with a life | `kg.card.book-copy-and-work`, this spec |

A bibliographic record imports as a work and an edition (references) and, when the record describes a holding, a
copy (a thing). The imported record is kept as a source with its origin, so every field can say where it came
from. A copy named in an inventory ("un libro de horas") and a copy on a shelf today are joined, when the
historian decides they are one, by the same proposals as any thing (`things.record.same-thing-reasons`).

- `etp.lib.marc-records-import` — **[GAP]** (#7819) MARC 21 records, binary and MARCXML, import through the one
  bibliography reader (`bibliography/importers.py`, which reads BibTeX, RIS and CSL JSON today), as a dry run
  first with a report, in one audited batch with one undo; a field the reader does not map is kept on the record
  and listed, never dropped. *Use:* a historian brings in a library's catalogue of a collection instead of
  retyping it. *Test:* test_marc_records_import.py.
- `etp.lib.bibframe-and-dublin-core-import` — **[GAP]** (#7819) BIBFRAME (RDF) and Dublin Core (XML or RDF)
  records import by the same reader, the same dry run and the same undo, and an imported BIBFRAME record that is
  exported again keeps its addresses. *Test:* test_bibframe_and_dublin_core_import.py.
- `etp.lib.work-edition-copy` — **[GAP]** (#7819) an imported or typed record is held at three levels: work and
  edition as linked references, the copy as an entity with its holding institution, shelfmark and the record it
  came from; `kg.card.book-copy-and-work` (the copy and the work; `../source/structured-data.md` Step 2.5) is the
  base and this line adds the edition and the holding. *RDF:* `bf:Work`, `bf:Instance`, `bf:Item`
  (`bf:instanceOf`, `bf:itemOf`), the copy also `crm:E22_Human-Made_Object` with `bf:shelfMark` and `bf:heldBy`;
  flat fields as `dcterms:`. *Test:*
  test_work_edition_copy.py.
- `etp.lib.copy-has-a-life` — **[GAP]** (#7819) a copy's page is a thing's page: its marks of ownership
  (inscriptions, bookplates, stamps, bindings) are mentions on the pages or the model that show them, its sales
  and bequests are transactions, its chain runs to the library's accession; a library's own provenance note
  imports as statements whose source is the catalogue record. *Use:* reconstructing a dispersed library from
  inventories on one side and surviving copies on the other. *Test:* test_copy_has_a_life.py.
- `etp.lib.seen-in-the-app` — **[GAP]** (#7819) File › Import has Library Records…, with the dry-run report; the
  Entities table shows copies under the category "books" with columns for author, title, place, year and
  shelfmark; a copy's page shows its work and edition (each opening the reference) above its life. a11y:
  `kg.lib.import`, `kg.lib.copy.work`, `kg.lib.copy.edition`. *Test:* LibraryRecordsImportTests.swift.
- `etp.lib.exports` — **[GAP]** (#7819) works, editions and copies export as BIBFRAME (RDF), as Dublin Core, and
  through the citation formats that exist (CSL JSON, BibTeX); a copy's life exports as any thing's
  (`things.chain.exported-with-citations`). MARC is read and not written (ruled R16). *Test:*
  test_library_export.py.

### Linked data

**Prior art.** RDF and SPARQL 1.1 (with federated query: one query may ask another endpoint); CIDOC-CRM (ISO
21127) and its profile Linked Art; PROV-O for who made what from what; W3C Web Annotation for what is said about a
part of a source; SKOS for lists and trees of terms; the reconciliation service protocol that OpenRefine and
Wikidata use, for matching names in bulk. We adopt all of them as published. The open bundle, its layers and its
round trip are `../export/open-standards-profile.md`'s; this section owns what the graph says and how it is
asked.

**What exists.** Fichero Server answers a read-only SPARQL query over names and statements, serves example
queries, and exports the graph as N-Triples, Turtle, JSON-LD or RDF/XML (`kg.jsonld.export`,
`kg.jsonld.export.validated`; partly, `kg.sparql.read-only-capped-and-timed`, where a query that times out goes
on running, and `kg.sparql.examples-teach-the-shape`, whose two examples are untested). The graph a query runs
on is cached per project by the key the network graph uses and rebuilt whole after any write (#992). The app has
the SPARQL console. **A hole:** the request check refuses updates and does not refuse `SERVICE`, and the query
library follows one, so a query can today send a project's names to any address it names
(`etp.ld.service-is-refused-until-asked-for`, built first). The graph today types a name with a schema.org or FOAF class and writes a statement as an
`rdf:Statement` with Fichero's own predicates for its page, its words, its confidence and who made it. It does not
yet say kinds as a set, categories, card fields, events with roles, places with geometry, mentions, rights or
standard provenance, so most of the picture above cannot be asked.

#### Data model as RDF

One table maps every record to RDF. It is **data in the engine** (`etp.ld.mapping-is-one-table`), read by the
SPARQL graph, by every RDF export and by the documentation, so the three cannot drift. CIDOC-CRM with Linked Art
is the main model and the schema.org classes that ship stay beside it (R4). Prefixes: `crm:` CIDOC-CRM
(`http://www.cidoc-crm.org/cidoc-crm/`), `la:` Linked Art (`https://linked.art/ns/terms/`), `crmarchaeo:`
(`http://www.cidoc-crm.org/extensions/crmarchaeo/`), `crmsci:` (`http://www.cidoc-crm.org/extensions/crmsci/`),
`crmdig:` (`http://www.cidoc-crm.org/extensions/crmdig/`), `bf:` BIBFRAME, `prov:` PROV-O, `oa:` Web Annotation,
`skos:`, `foaf:`, `dcterms:`, `void:`, `schema:`, `geo:` GeoSPARQL, `rico:` Records in Contexts (RiC-O), `xsd:`, `fichero:`
(`https://fichero.app/ns#`, which exists) for what no vocabulary has. The data file pins **one published version
of each vocabulary**: CIDOC-CRM 7.1.3 (the latest official one; 7.2 and later are drafts), CRMarchaeo 2.1.1,
CRMsci 3.2, CRMdig 5.0, and the Linked Art context of version 1; a test checks every class and property in the
table against that version's own schema file, and fails for a name it does not find.

**Reviewed 2026-12-15 (R33).** The spec's author checked this table against the published CIDOC-CRM 7.1.3
declarations and property-class file, the CRMarchaeo 2.1.1, CRMsci 3.2 and CRMdig 5.0 schema files, and the Linked
Art model pages (base, provenance, acquisition, custody, movement, assertion, digital, actors, places, concepts,
rights) and its context. **What the review changed:**

- An authority link is `la:equivalent`, which Linked Art uses for people, places, objects and types alike; its
  context has no `exact_match`. SKOS matching stays only between concepts in the SKOS reference lists.
- A name is Linked Art's `crm:E33_E41_Linguistic_Appellation` (a name that has a language), not a bare `E41`.
- Who asserted a statement is `crm:P14_carried_out_by` on the act of stating, and its source is
  `crm:P16_used_specific_object`; `P14`'s range is an actor, so software is named only in PROV-O. The time-span
  of that act "is the moment when the assignment took place" (Linked Art's words), which is why the date of the
  thing stated is never put there.
- `crm:P138_represents` starts from a visual item, not from a file. A photograph, a model or a scan is a
  `crmdig:D1_Digital_Object`; what it shows is a `crm:E36_Visual_Item` that represents the thing and is
  `la:digitally_shown_by` the file.
- Copyright status is Linked Art's `crm:P104_is_subject_to` a `crm:E30_Right` typed with the rights statement's
  or licence's address, on the work or its visual item and not on the physical thing; `dcterms:rights` and
  `dcterms:license` are written beside it for plain readers.
- A loss is a transfer of custody with no receiver, as Linked Art writes it.
- Membership of a group is `crm:P107i_is_current_or_former_member_of`; where a thing is now is
  `crm:P55_has_current_location`.
- CRMarchaeo's physical relation is spelled `AP11_has_physical_relation_to`, between stratigraphic units; its
  stratigraphic relation `AP13_has_stratigraphic_relation_to` joins genesis events, not units. A deposit is an
  `A2_Stratigraphic_Volume_Unit` and a cut an `A3_Stratigraphic_Interface` (both are `A8`), and a find lies in a
  deposit by `AP21_contains`. CRMarchaeo has no "equal to" between units. The finding's properties are
  `O19_encountered_object` and `O21_encountered_at`, as first written.
- The buildings extension CRMba is not used: its only release is from 2016 and written against a CIDOC-CRM two
  major versions old. A building is an object typed with the Getty AAT concept "building" (aat:300004792), with
  its place, which is what Linked Art does.
- Linked Art has no pattern for a role, an ordered part, a gap in provenance, a name's period, a 3D model or a
  community label. Each of those rows is Fichero's own or CIDOC-CRM's, and says so; the Linked Art profile
  leaves out what it cannot say and the CIDOC-CRM graph keeps it.

**What the review could not check, for the expert to start with:** the exact identifiers of `P82a` and `P82b`
and of the inverse `P46i_forms_part_of` in the 7.1.3 schema file (read only in part; the pinned test will tell);
the domains and ranges marked from a summary and not read word for word (`P9`, `P24`, `P26`, `P27`, `P30`,
`P45`, `P89`, `P130`, `P183`, and CRMarchaeo's `AP11` to `AP21`); that CRMarchaeo 2.1.1 is written against CRMsci
2.0 while this table pins CRMsci 3.2; BIBFRAME, GeoSPARQL and Web Annotation, which were not re-read; and
whether Linked Art readers accept the Fichero-own rows beside theirs.

**Two independent reviews and machine validation before 1.0** (R41, which corrects R33: no human expert is
available; this stands in for the "domain review" of #4826). Two separate AI review sessions, neither shown the
other's findings, each read the mapping against the published standards and record what they found; and the
tests validate every exported fixture against Linked Art's published JSON-LD shapes and the CIDOC-CRM RDFS.
Until both reviews and the validation are recorded in the data file, every export says "mapping reviewed
2026-12-15, awaiting its second review" with its version, and the CIDOC-CRM and Linked Art exports are offered
below the Release tier only (`etp.ld.mapping-is-expert-reviewed-before-1-0`). The same holds for the rows on
community labels. A human expert's reading is still welcome whenever one is found, and is recorded the same way.

**What does not change.** The classes and predicates that ship today stay beside the new ones, so a query that
works now keeps working. The stored type values keep their spelling (`location`, `organization`); what changes
is the label a person reads (place, organisation) and the added CIDOC-CRM class, and Step 4.2's test asks for an
entity by today's class and by the new one.

| Record | RDF | Notes |
|---|---|---|
| Entity | an address under the project's base address (`etp.ld.base-address-is-the-projects`; one id in every part, `profile.ids.one-id-everywhere`, `profile.links.one-link-two-forms`); `rdfs:label` the preferred form; every form `crm:P1_is_identified_by` a `crm:E33_E41_Linguistic_Appellation` (Linked Art's name class, an `E41`) with `crm:P72_has_language` | today: `https://fichero.app/entity/<id>`, `rdfs:label` and a schema.org class |
| Kind: person | `crm:E21_Person` (and `foaf:Person`, `schema:Person`, as today) | |
| Kind: place | `crm:E53_Place` (and `schema:Place`) | |
| Kind: organisation | `crm:E74_Group` (and `schema:Organization`); a member by `crm:P107i_is_current_or_former_member_of` | a lineage or a household is a group with a category |
| Kind: event | `crm:E5_Event`, or the narrower class its kind of event maps to (below) | |
| Kind: document | `crm:E31_Document` | a writing the sources speak of, not a page of the project |
| Kind: object | `crm:E22_Human-Made_Object` | |
| Kind: building | `crm:E22_Human-Made_Object` with `crm:P2_has_type` the Getty AAT concept "building" (aat:300004792) or a narrower one, and `crm:P55_has_current_location` its place | as Linked Art does; the extension CRMba is not used (reviewed 2026-12-15) |
| Kind: land | `crm:E27_Site`, with a `crm:E53_Place` for where it is | |
| Kind: image | `crm:E22_Human-Made_Object` that `crm:P65_shows_visual_item` a `crm:E36_Visual_Item` | |
| Kind: nature | `crm:E20_Biological_Object` (an animal, a plant), `crm:E26_Physical_Feature` (a river, a hill), `crm:E5_Event` (a storm, a flood); chosen by category | |
| Kind: spiritual being | `fichero:SpiritualBeing`, a subclass of `crm:E77_Persistent_Item` | CIDOC-CRM has no class for a saint or a spirit; "Problems", 9 |
| A saint who was a person; a person and their relic | two records and a link (ruled 2026-12-09): `fichero:veneratedAs` from the person to the spiritual being; `fichero:remainsOf` from the relic (an object) to the person | never one record with both lives |
| No kind | `crm:E1_CRM_Entity`, typed by the sources' word | |
| Hybrid | one address with one `rdf:type` per kind | |
| Whose a kind is | the act of typing, a `crm:E17_Type_Assignment` (`crm:P41_classified` the entity, `crm:P42_assigned` the kind), with `crm:P14_carried_out_by` the person, or `prov:wasAssociatedWith` the named method | a proposed kind is not exported |
| Category tree | a `skos:ConceptScheme` per tree; a category a `skos:Concept` (in CIDOC-CRM terms a `crm:E55_Type`); nesting `skos:broader`; a match to the Getty AAT `la:equivalent`, and in the SKOS reference lists also `skos:exactMatch` or `skos:closeMatch` | in the Linked Art profile a scheme is a set and a category its member, as Linked Art writes concept schemes |
| Membership in a category | `crm:P2_has_type` the category; for a category about a person, the statement says whose it is (`prov:wasAttributedTo` the source or the researcher) | only accepted memberships |
| The sources' own word | a `skos:Concept` in the scheme "the sources' words", `skos:prefLabel` as written with its language; tied to the entity inside the statement that uses it (`fichero:sourcesWord` on the statement) | never merged with the historian's category |
| Card field (attribute) | a property under the project's base address (`<base>/field/<name>`), declared with `rdfs:label` and, where one fits, `rdfs:subPropertyOf` a standard one: a measure `crm:P43_has_dimension` (`crm:E54_Dimension`, value and unit), a material `crm:P45_consists_of`, a title `dcterms:title` | a value's source is its statement |
| Mention | an `oa:Annotation`, motivation `oa:identifying`: target the segment (the IIIF canvas and its region, a stretch of a recording, a point on a model), body the entity | |
| Statement (what is said) | as today an `rdf:Statement` (`rdf:subject`, `rdf:predicate`, `rdf:object`) with `fichero:sourceDocument`, `fichero:sourcePageLabel`, `fichero:sourceExcerpt`; added: `prov:wasDerivedFrom` the segment and `prov:wasGeneratedBy` the act below. It is a `prov:Entity` and nothing else | |
| The act of stating it (who says so) | a separate node, a `crm:E13_Attribute_Assignment` that is also a `prov:Activity`: `crm:P140_assigned_attribute_to` the subject, `crm:P141_assigned` the object, `crm:P177_assigned_property_of_type` the predicate; `crm:P16_used_specific_object` the source it was read from; `crm:P14_carried_out_by` the person who made it, and `prov:wasAssociatedWith` the person or the software (provider, model, prompt version; software is not an actor in CIDOC-CRM, so it is named only here); `prov:endedAtTime` when it was made | the date and place of *this* node are when and where the assertion was made, never when the thing happened |
| When and where the thing stated happened | on the **event** the statement states: `crm:P4_has_time-span` a `crm:E52_Time-Span` and `crm:P7_took_place_at`. For a statement that states no event (an attribute, a relation): `fichero:statedDate` a `crm:E52_Time-Span` and `fichero:statedPlace`, on the `rdf:Statement` | qualifiers, never nodes of the graph view (`kg.qualifier.qualifiers-are-not-edges`) |
| A time-span | `crm:P82a_begin_of_the_begin` and `crm:P82b_end_of_the_end`, both `xsd:dateTime` (as Linked Art writes them; a time with no zone is read as UTC); the date as the source writes it, as a name of the time-span (`crm:P1_is_identified_by`, Linked Art's way to give a date for display); the date in EDTF as `fichero:edtf` | a bound the source does not give is absent, never guessed |
| How sure, and its state | `fichero:confidence`, `fichero:curationState`, `fichero:epistemicStatus` (as today) | no standard vocabulary carries these |
| Role in an event | the predicate for that role in the event's class (below). The role's own name where the class has no predicate for it: the property-class pattern of the CIDOC-CRM 7.1.3 PC file (`crm:PC14_carried_out_by` with `crm:P01_has_domain`, `crm:P02_has_range`, `crm:P14.1_in_the_role_of` a type). The source's own word for the role: `fichero:roleAsWritten` on the statement | Linked Art has no role pattern; its profile carries the actor and leaves the role to the statement |
| Agent that is not a person | exported as the source's proposition (the statement), never as `crm:P14_carried_out_by` | R11; "Problems", 9 |
| Relation between entities | a statement whose predicate is the project's relation type, a property under the project's base address (`<base>/relation/<name>`) with `owl:inverseOf` its inverse; kinship also as the matching `schema:` property | |
| An event and the statement that states it | the event `fichero:statedBy` each statement it rests on, so every event opens its page | |
| An earlier version of a statement | each version a `prov:Entity`; `prov:wasRevisionOf` to the one before; `prov:wasGeneratedBy` the act (a model's review, a person's edit, a re-anchoring) with its reason code; the current version alone is the `rdf:Statement`; earlier versions are exported only when asked (#7972) | `etp.statement.every-change-is-a-revision` |
| The words a statement rests on | each span an `oa:Annotation` (motivation `oa:identifying`) whose target has `oa:hasSource` the reading (the transcription and its level, a version that does not change) and two selectors: an `oa:TextPositionSelector` (`oa:start`, `oa:end`, in characters) and an `oa:TextQuoteSelector` (`oa:exact`, `oa:prefix`, `oa:suffix`); the statement `fichero:restsOn` each, with `fichero:spanPart` saying which part it is (subject, role, date, speaker, status, amount) | the text is never altered; `fichero:matchedBy` says exact or by spelling tolerance |
| A voice inside the document (who says so) | the voice's own act of saying: a `crm:E13_Attribute_Assignment` `crm:P14_carried_out_by` the speaker (a person or a group), with `fichero:attributionRole` (asserter, reporter, recorder, editor, translator) and `fichero:order` in the chain; the statement `fichero:saidBy` the speaker as a short path for queries | apart from the row "The act of stating it", which is Fichero's or the historian's act; an unnamed voice ("they say") is an unnamed group |
| How it is said; whether it is denied | `fichero:modality` one of `fichero:stated`, `fichero:reported`, `fichero:hearsay`, `fichero:conditional`, `fichero:intended`, `fichero:obliged`; `fichero:polarity` `fichero:affirmed` or `fichero:denied` | an event is written as a CIDOC-CRM event only for a stated, affirmed statement; any other stays the source's proposition, as R11 does for agency |
| Calendar and precision of a date | on the time-span: `fichero:calendar` a `skos:Concept` (Gregorian, Julian, Hijri, French Republican, regnal, feast), `fichero:datePrecision` (day, month, year, decade, century, range); the original in its own calendar as a second name of the time-span; the document's own date `fichero:recordedDate` on the statement | the bounds stay Gregorian `xsd:dateTime` so one query orders every date |
| An amount or a measure as written | a `crm:E97_Monetary_Amount` (`crm:P90_has_value`, `crm:P180_has_currency` the unit as a concept of the project's unit system) or a `crm:E54_Dimension` (`crm:P90_has_value`, `crm:P91_has_unit`); a compound amount is one such node for the total in the system's smallest unit with `fichero:amountPart` one node per part (value and unit), so 3,051 pesos, 1 real and 25½ maravedís is asked as one sum or by its parts; the words `fichero:amountAsWritten`; `fichero:perUnit` true for a price for each; `fichero:quantity`; a thing's condition in the source's words `fichero:conditionAsWritten`; a failed check `fichero:crossCheck` a node with the check's name and its two values | never converted between systems; a person's price is in no sum |
| What a document says of itself | the source is also a `rico:Record` (a folio or an entry a `rico:RecordPart`): `rico:hasDocumentaryFormType` its genre (a `skos:Concept` of the project's scheme of genres), `rico:hasCreator` who drew it up, its date and `rico:identifier`; a certified or later copy a second `rico:Instantiation` with `rico:isDerivedFromInstantiation` the first and its certifier; beside these, `dcterms:type`, `dcterms:date`, `dcterms:spatial` | RiC-O 1.0, pinned and checked with the other vocabularies (Step 4.1) |
| Proposed, reviewed, confirmed | three `prov:Activity` nodes on the statement's act of stating: extraction, review, a person's decision, each `prov:wasAssociatedWith` its agent; the review's `fichero:reviewVerdict` (keep, fix, reject) and `fichero:reviewReason`; a fixed statement `prov:wasRevisionOf` the proposal | a model's review is never written as a person's |
| A translation of a statement | `fichero:translation` a language-tagged literal on the statement with `prov:wasGeneratedBy` its step | written only when the project asks; never a second statement (`kg.lang.translation-is-a-field-on-the-statement`) |
| The kind of any event | **every event** carries `crm:P2_has_type` its kind, a `skos:Concept` in the project's scheme of event kinds (gift, bequest, sale, pawn), matched to the Getty AAT where it has one | without it a sale and a bequest are the same class and cannot be told apart |
| Event: birth, death | `crm:E67_Birth`, `crm:E69_Death` | |
| Event: sale, gift, bequest (owner changes) | `crm:E8_Acquisition`: `crm:P24_transferred_title_of` the thing, `crm:P23_transferred_title_from`, `crm:P22_transferred_title_to`; a price as `la:Payment` with a `crm:E97_Monetary_Amount` | Linked Art's shape |
| Event: pawn, loan, deposit, return (keeper changes) | `crm:E10_Transfer_of_Custody`: `crm:P30_transferred_custody_of`, `crm:P28_custody_surrendered_by`, `crm:P29_custody_received_by` | |
| Event: move (place changes) | `crm:E9_Move`: `crm:P25_moved`, `crm:P27_moved_from`, `crm:P26_moved_to` | |
| Event: theft, confiscation, loss, finding | `crm:E8_Acquisition` or `crm:E10_Transfer_of_Custody`, told apart by the kind; a loss is a transfer of custody with no receiver (as Linked Art writes it), and `crm:E6_Destruction` only when the source says destroyed | |
| Attestation: valuation, inventory line | a `crm:E13_Attribute_Assignment` assigning a `crm:E97_Monetary_Amount`; it names the holder and changes nothing | never a transaction (R24) |
| Event: made, altered, destroyed; founded, dissolved | `crm:E12_Production`, `crm:E11_Modification`, `crm:E6_Destruction`; `crm:E66_Formation`, `crm:E68_Dissolution` | |
| The provenance chain | a Linked Art provenance activity (`crm:E7_Activity` typed with the AAT concept for provenance) per passage, its parts the events above (`crm:P9_consists_of`), each with `fichero:order` (a whole number) and, between one and the next, `crm:P183_ends_before_the_start_of`; a **gap** is `fichero:ProvenanceGap` (`fichero:gapInChainOf` the thing, `fichero:afterHolder`, `fichero:beforeHolder`, either of which may be absent at an end of the chain) with the time-span between; a **fork** is both events, each with its source | no vocabulary names a gap, and CIDOC-CRM gives parts no order |
| A strand of a life (a line of enquiry) | a `skos:Concept` in the project's scheme of strands; the chain's activity carries `crm:P2_has_type` its strand. Seeded: ownership (its events `crm:E8_Acquisition`), custody (`crm:E10_Transfer_of_Custody`), location (`crm:E9_Move`), use (`crm:E7_Activity` with `crm:P16_used_specific_object` the thing). A strand a project adds: its events are `crm:E7_Activity`, or the class its kinds of event already map to, with `crm:P2_has_type` the kind and `crm:P16_used_specific_object` or `crm:P12_occurred_in_the_presence_of` the thing | R31; an added strand needs no new vocabulary, only its concept |
| The holder and the place now | `crm:P52_has_current_owner`, `crm:P50_has_current_keeper` and `crm:P55_has_current_location`, written **only** from the last link of the strand, and only when that link is a recorded passage | every earlier holder is in the chain, not here |
| Place: geometry over time | `geo:hasGeometry` a geometry with `geo:asWKT`, each with its time-span and its source; `crm:P89_falls_within` a parent | also Linked Places Format, as built |
| Place: names over time | each name a `crm:E33_E41_Linguistic_Appellation`; its period `fichero:usedDuring` a `crm:E52_Time-Span` (neither CIDOC-CRM nor Linked Art gives a name a period; Linked Places calls it `when`) | |
| Authority link | **as ruled (R32):** confirmed, `la:equivalent` the authority's canonical address (the table in `knowledge/authorities.py`), on an entity of any kind and on a category; proposed, never exported. In the SKOS reference lists the place's or person's `skos:Concept` also carries `skos:exactMatch`, where both ends are concepts | no RDF export writes an authority link today, so there is no `owl:sameAs` to keep, and none is written |
| A value from an authority | a statement with `prov:wasDerivedFrom` the authority's address, `prov:generatedAtTime` the fetch, in the imported layer | |
| Track, journey | a `crm:E7_Activity` typed journey whose parts (`crm:P9_consists_of`) are the moves and stops, each with `fichero:order` | |
| Georeferenced map | the IIIF georeference annotation (`source.geo.iiif-georef-out`); a place drawn on it, an `oa:Annotation` on the canvas region | |
| Source (a page, a recording, a map, a model) | as `../export/open-standards-profile.md` writes it: a IIIF canvas, `dcterms:` catalogue fields | |
| A picture, a model or a scan of a thing | the file is a `crmdig:D1_Digital_Object` with `dcterms:format` and `la:access_point`; what it shows is a `crm:E36_Visual_Item` that `crm:P138_represents` the thing and is `la:digitally_shown_by` the file | `P138` starts from a visual item, never from the file |
| 3D model | the row above, and `schema:3DModel` with `schema:encodingFormat` (`model/vnd.usdz+zip`, `model/gltf-binary`) | Linked Art says nothing of 3D |
| Point cloud; reflectance image | the same row, with `dcterms:format`; a mark on a reflectance image adds `fichero:lightDirection` | |
| Find | `crm:E22_Human-Made_Object` or `crm:E20_Biological_Object`; its find number `crm:P1_is_identified_by` a `crm:E42_Identifier`; its context: from a deposit, `crmarchaeo:AP21_contains` (the deposit contains the find); from any context, also `fichero:foundInContext` | `AP21` starts only from a volume unit, so a find recorded against a cut needs Fichero's own property |
| Context; trench; site | a deposit (a layer, a fill) `crmarchaeo:A2_Stratigraphic_Volume_Unit`, a cut or a surface `crmarchaeo:A3_Stratigraphic_Interface`, one of unknown type `crmarchaeo:A8_Stratigraphic_Unit` (the class of both); its number a `crm:E42_Identifier`, its type `crm:P2_has_type`; part of its trench and site by `crm:P46i_forms_part_of`; the excavation a `crmarchaeo:A9_Archaeological_Excavation` that `crmarchaeo:AP3_investigated` the site | |
| The finding of a find | `crmsci:S19_Encounter_Event` with `crmsci:O19_encountered_object` and `crmsci:O21_encountered_at` (CRMsci 3.2) | |
| Stratigraphic relation | properties of Fichero's own: `fichero:above`, `fichero:below`, `fichero:cuts` and `fichero:fills`, each `rdfs:subPropertyOf crmarchaeo:AP11_has_physical_relation_to`; and `fichero:equalTo`, which has no parent | CRMarchaeo types a physical relation only in its logic, which plain RDF cannot say; its `AP13` joins the events that made the units, not the units; it has no "equal to" |
| Work, edition, copy | `bf:Work`, `bf:Instance`, `bf:Item` (`bf:instanceOf`, `bf:itemOf`); the copy also `crm:E22_Human-Made_Object`, with `bf:shelfMark` and `bf:heldBy` | |
| Copyright status (a source or a digital object) | `crm:P104_is_subject_to` a `crm:E30_Right` whose `crm:P2_has_type` is **one** of: one of the twelve RightsStatements.org addresses, or a Creative Commons licence or public-domain mark (Linked Art's pattern); written beside it for plain readers, `dcterms:rights` or `dcterms:license` the same address. A credit line is a text `crm:P67i_is_referred_to_by`, typed aat:300026687 | never both; on the work or its visual item, never on a person, a saint or a chalice |
| The licence of the exported data itself | `dcterms:license` on the export (below), chosen by the person at export | repositories ask for it; usually CC0 |
| Rights holder, custodian, community | `dcterms:rightsHolder`; `fichero:custodian`; `fichero:community` | the holder *now* is the row above |
| Community label or notice | `fichero:communityLabel` (or `fichero:communityNotice`) a node with: the Hub project it belongs to, by that project's identifier at the Hub (`dcterms:isPartOf`); the label's name, its group (provenance, protocol or permission) and the community's own text unchanged; every translation as a language-tagged literal; the addresses of its icon and of its recording; the community (`prov:wasAttributedTo`), or for a notice who placed it; and when it was last read from the Hub (`prov:generatedAtTime`). The same text is also written in `dcterms:rights`, because Local Contexts asks that labels sit in a rights field | Local Contexts publishes no RDF vocabulary and no identifier for one label of one project (read 2026-12-15); these are Fichero's own |
| Sensitivity | `fichero:sensitivity` a `skos:Concept` from the project's scheme of reasons; who decided `prov:wasAttributedTo`; what to show in its place `fichero:showInstead` | carried only in an export that includes the item |
| Restriction, consent | `dcterms:accessRights` (open, or restricted); consent as a `prov:Activity` with who, when and what for; neither says who the named readers are | the names of people who may see are never exported |
| Who or what made anything | `prov:wasAttributedTo` (on a thing made) or `prov:wasAssociatedWith` (on an act) a `prov:Person` or a `prov:SoftwareAgent` (provider, model, prompt version); `prov:wasGeneratedBy` a run | `profile.provenance.prov-o-on-everything` |
| Two statements that disagree | `fichero:contradicts` between the two statements (a link a person or a stated rule made), and the fork of a chain | |
| The export itself | a `void:Dataset`: its base address, the mapping's version and "draft" while unchecked, `dcterms:license`, `dcterms:created`, the project's confidence target (`fichero:confidenceTarget`; a project may lower it, never below 80 in 100: R24), and how many items were withheld under each reason | counts only, no names |
| Matching by letters or by meaning; distance; what may leave | `fichero:textMatch`, `fichero:distanceKm` and `fichero:mayLeave`, answered by Fichero Server's endpoint only, and named as Fichero's own in any query that uses them | not RDF data: query functions |
| What the historian thinks | an interpretation as an `oa:Annotation` with motivation `oa:commenting` on the statement | `kg/hermeneutic-layer.md` |

**Three queries a historian would run** (each ships as an example in the console,
`etp.ld.examples-a-historian-would-run`; each was run with the engine's own query library against a small graph
built from this table). The labels are the fixture's own, in Spanish; a category can also be chosen by its address.

Every object given or left to a confraternity, or to any kind of confraternity beneath it, between 1700 and 1750,
with the page that says so:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?thingLabel ?how ?receiverLabel ?begin ?page ?words WHERE {
  ?event a crm:E8_Acquisition ;
         crm:P2_has_type ?kind ;
         crm:P24_transferred_title_of ?thing ;
         crm:P22_transferred_title_to ?receiver ;
         crm:P4_has_time-span ?span ;
         fichero:statedBy ?statement .
  ?kind skos:prefLabel ?how .
  FILTER (?how IN ("donación"@es, "legado"@es))
  ?span crm:P82a_begin_of_the_begin ?begin .
  ?receiver crm:P2_has_type/skos:broader* ?category .
  ?category skos:prefLabel "cofradía"@es .
  ?thing rdfs:label ?thingLabel .
  ?receiver rdfs:label ?receiverLabel .
  ?statement fichero:sourcePageLabel ?page ; fichero:sourceExcerpt ?words .
  FILTER (?begin >= "1700-01-01T00:00:00"^^xsd:dateTime
       && ?begin <  "1751-01-01T00:00:00"^^xsd:dateTime)
} ORDER BY ?begin
```

Every thing in "altar furniture" or any category beneath it, with the word each source uses for it:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?label ?categoryLabel ?sourceWord ?page WHERE {
  ?top skos:prefLabel "ajuar de altar"@es .
  ?category skos:broader* ?top ; skos:prefLabel ?categoryLabel .
  ?thing crm:P2_has_type ?category ; rdfs:label ?label .
  OPTIONAL {
    ?statement rdf:subject ?thing ; fichero:sourcesWord ?word ; fichero:sourcePageLabel ?page .
    ?word skos:prefLabel ?sourceWord .
  }
} ORDER BY ?categoryLabel ?label
```

Where the record is silent: every gap in a chain of holders longer than twenty years, longest first, including a
gap before the first holder the sources name:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?label ?lastHolderLabel ?nextHolderLabel ?from ?to ((YEAR(?to) - YEAR(?from)) AS ?years) WHERE {
  ?gap a fichero:ProvenanceGap ;
       fichero:gapInChainOf ?thing ;
       crm:P4_has_time-span ?span .
  ?span crm:P82a_begin_of_the_begin ?from ; crm:P82b_end_of_the_end ?to .
  ?thing rdfs:label ?label .
  OPTIONAL { ?gap fichero:afterHolder ?lastHolder . ?lastHolder rdfs:label ?lastHolderLabel }
  OPTIONAL { ?gap fichero:beforeHolder ?nextHolder . ?nextHolder rdfs:label ?nextHolderLabel }
  FILTER ((YEAR(?to) - YEAR(?from)) > 20)
} ORDER BY DESC(?years)
```

A fourth, federated, is asked only when the person turns the outside source on (`etp.ld.federated-query-is-asked-for`):
the places of the project that Wikidata knows, with Wikidata's coordinates beside the project's own.

#### One interface for outside sources

Every outside source is reached through **one authority-source interface** with five operations: *search* (a name,
a kind, a place and a period in; candidates out, ranked by name, type, place and period, each with its evidence), *fetch* (one record by its identifier, as
statements), *reconcile* (many names at once, as a job), *endpoint* (its SPARQL address, if it has one, for a
federated query) and *describe* (its name, licence, the kinds it serves, its rate limit, whether it can be kept
offline). The table of authorities that exists (`knowledge/authorities.py`: seven, with canonical addresses and
the entity types each serves) becomes the registry of that interface; the Wikidata service that exists becomes
its first adapter. Everything a source returns is a proposal or a sourced statement in the imported layer; nothing
from outside overwrites what a page says.

**What goes out is asked for** (R30). A search or a reconcile sends a name, a kind, a place and a period to
someone else's server. A living person, and an item that is restricted or sensitive, is never sent
automatically: a bulk job leaves them out and counts them, and a person may send one by hand from a sheet that
shows exactly what will be sent and to which address.

The order the owner set, with what each is for and what exists:

| Order | Source | Serves | Today |
|---|---|---|---|
| 1 | Wikidata | every kind | identifier and address in the table; look-up, preview and import built; a sheet in the app |
| 2 | FactGrid | people, organisations, places, events of historical projects (a Wikibase, with SPARQL) | nothing |
| 3 | Getty ULAN, TGN, AAT | artists and makers; places; **categories** (the thesaurus of object types, materials and techniques) | TGN's identifier and address only |
| 4 | World Historical Gazetteer | places, with Linked Places in and out | identifier and address; Linked Places written |
| 5 | BNE, BnF, GND | people, organisations, works (the Spanish, French and German national authority files) | nothing |
| 6 | PeriodO | named periods, each with its dates as a source defines them | nothing |
| 7 | Europeana | objects in European collections, with their rights statements | nothing |
| 8 | Nomisma | coins: mints, denominations, rulers | nothing |
| kept | VIAF, Library of Congress, Pleiades, GeoNames | people and works; ancient places; modern places | identifiers and addresses in the table (built); kept, after the owner's eight (R13) |

#### Behaviours: linked data

- `etp.ld.mapping-is-expert-reviewed-before-1-0` — **[GAP]** (#7819, #4640; ruled R33; #4826 was closed asking
  for this review) the mapping's data file records who reviewed it and when: the author's review of 2026-12-15
  against the published standards, and then, for the CIDOC-CRM and Linked Art rows and again for the Local
  Contexts rows, two independent AI reviews (two sessions, neither shown the other's findings; R41, no human
  expert being available), each with its findings and what was changed; and the tests validate the exported
  fixtures by machine against Linked Art's JSON-LD shapes and the CIDOC-CRM RDFS. Until the two reviews of each
  and the validation are recorded, every export says "mapping reviewed 2026-12-15, awaiting its second
  review", and the CIDOC-CRM and Linked Art exports and the Hub connection are offered in the Dev, Alpha and
  Beta tiers and not in Release; a test fails a Release build whose data file lacks them. A human expert's
  review, if one is ever had, is recorded beside them. *Use:* a museum that loads the export is not handed a
  mapping nobody has checked twice against its standard.
  *Test:* test_mapping_review_gate.py.
- `etp.ld.mapping-is-one-table` — **[GAP]** (#7819, #4640) the table "Data model as RDF" is one data file in the
  engine, with a row per record type and per field (class or property, vocabulary, whether it is exported); the
  SPARQL graph, every RDF export and the generated reference page read it, and a record type with no row fails a
  test. The classes and predicates that ship today stay. *Use:* a query written against the documented model
  works, and keeps working. *Test:* test_rdf_mapping_table.py.
- `etp.ld.kinds-categories-and-cards-in-the-graph` — **[GAP]** (#7819) the graph says an entity's kinds (one type
  per kind), its accepted categories and their tree, the sources' words, and its card's values, by the mapping;
  a proposed kind or membership is absent. *Test:* test_rdf_kinds_categories_cards.py.
- `etp.ld.statements-carry-their-provenance` — **[PARTIAL]** (#7819, #4640) every statement in the graph carries
  its page, its words, who or what made it and its state. Built: page label, excerpt, document, provider, model,
  the person, confidence and curation state as Fichero's own predicates
  (fichero-server/tests/unit/kg/test_jsonld_export.py). Not built: the segment as an address, PROV-O beside the
  own predicates, the mention as an annotation, the date and place as a time-span and a place. *Test:*
  test_rdf_statement_provenance.py.
- `etp.ld.lives-in-the-graph` — **[GAP]** (#7819) events with their roles, transactions, the chain with its gaps
  and forks, and an entity's track are in the graph by the mapping, each event tied to the statement that states
  it. Waits for `things.chain.computed-from-accepted-transactions`. *Test:* test_rdf_lives.py.
- `etp.ld.everything-is-queryable` — **[GAP]** (#7819) a conformance test loads the worked-example fixtures and
  asks, in SPARQL, for one of every record type in the mapping table (an entity of each kind, a hybrid, a
  category and its parent, a card value, a mention, a statement with its page, an event of each class, a gap, a
  place with a geometry, an authority link, a rights statement, a community label, who made a statement), and
  each is found. A new record type with no query fails it. *Test:* test_everything_is_queryable.py.
- `etp.ld.sparql-graph-is-kept-not-rebuilt` — **[PARTIAL]** (#7819, #6760; ruled R5) the graph a query runs on is
  kept between queries, says its age (`kg.graph.derived-stores-say-their-age`), is brought up to date when names
  and statements change without being rebuilt whole, and on a project of 500,000 statements, on the 8 GB M1 of
  ruling P4, a query starts within the time the ratchet holds (`kg.scale.ratchet-at-project-size`) and the graph
  fits a stated memory budget. Built: the graph is cached per project by the key the network graph uses
  (`_cached_rdf_graph`, `api/routes/kg/sparql.py`, #992). Not built: the age said; an update in place (any write
  rebuilds the whole graph); the measurement and the ratchet case (the network graph built the same way took 20
  seconds and 8.5 GB at that size, #6760, and the mapped graph holds several times more triples); a memory
  budget. The store stays the query library that ships; an embedded store (Oxigraph) is added only if the
  measurement fails, as a dependency the owner approves then (R5). *Test:* test_sparql_graph_is_cached.py,
  a ratchet case in the performance tests.
- `etp.ld.service-is-refused-until-asked-for` — **[GAP]** (#7819; ruled R6) the request check of the SPARQL
  endpoint refuses a query that contains a `SERVICE` clause, in any letter case, with `SILENT`, and inside a
  subquery, before the query reaches the query library, and the refusal says in words that asking another server
  is off. Both doors refuse: the query route and its older twin (`POST /api/kg/sparql`). Today nothing refuses it and the library dials the address named (read 2026-12-15: a `SERVICE` to a
  closed local port raised a connection error, so it had dialled). This is a hole in what ships, not design: it
  is filed as a bug and built first, ahead of every other step. *Test:* test_sparql_service_is_refused.py.
- `etp.ld.base-address-is-the-projects` — **[GAP]** (#7819; ruled R28) every address in exported and published
  data stands under one base address the project sets (its own site, an institution's domain). Where it sets
  none, the default is a stable address scoped to the project under Fichero's own name, never changed once the
  project has exported. The export says which base it used (`void:uriSpace` on the row "The export itself"), and
  changing the base afterwards is an audited action that warns that data already given out points at the old
  one. The address that ships today (`https://fichero.app/entity/<id>`, which is not scoped to a project) stays
  on each entity as `dcterms:identifier`, so earlier exports can be matched. *Use:* another scholar can cite an
  entity of the project, and the citation still resolves on the project's own site. *Test:*
  test_rdf_base_address.py.
- `etp.ld.endpoint-is-not-public` — **[GAP]** (#7819; ruled R27) the SPARQL endpoint answers this Mac, and the
  paired devices and collaborators of the project, each as their role, through the gate for what leaves; a caller
  that is none of these is refused, and no setting serves the endpoint to a published site. *Test:*
  test_sparql_endpoint_callers.py.
- `etp.ld.public-site-gets-a-static-export` — **[GAP]** (#7819; ruled R27) a published site carries the project's
  RDF as files (Turtle and JSON-LD, with the description of "The export itself"), written at publish time through
  the stricter publishing gate, linked from every entity's page; the site has no endpoint and says how the files
  can be loaded into one. *Use:* a reader of the site can take the data and ask their own questions of it.
  *Test:* test_site_static_rdf.py.
- `etp.ld.the-acceptance-walk-is-a-test` — **[GAP]** (#7819) the walk under "Acceptance" (Alpha's paragraph) is one
  click-around test in the app on the four Alpha fixtures, sentence by sentence, and a sentence whose screen is
  not built yet is skipped by name and counted, never passed. *Test:* EntitiesWorkedExamplesUITests.swift.
- `etp.ld.examples-a-historian-would-run` — **[GAP]** (#7819, #7549) the example queries Fichero Server serves
  include the three above and one per worked example, each with a sentence saying what it answers, each run in a
  test against the fixtures; they join the two examples that exist (`kg.sparql.examples-teach-the-shape`).
  *Test:* test_sparql_examples_run.py.
- `etp.ld.export-profiles` — **[GAP]** (#7819, #4640; ruled R4, R24) Export Knowledge Graph offers, for the
  project or a selection: the graph by the mapping (Turtle, JSON-LD, N-Triples, RDF/XML: the four that exist) and
  **tables** (CSV and a workbook: entities with their card columns, statements, events with their roles, chains
  by strand, places), every row with its citation. Every export passes the gate for what leaves, shows first what
  will be withheld and what waits for a decision, writes its audit row, and carries the description of "The
  export itself": the base address, the mapping's version, the licence of the data, the project's confidence
  target and the counts withheld. The schema.org context that ships stays, beside the CIDOC-CRM one. The command
  in the app is `kg.rdf-export-visible` (#4827). *Test:* test_export_profiles.py.
- `etp.ld.linked-art-profile` — **[GAP]** (#7819, #4640; #4826 was closed with "needs the maintainer's domain
  review before anyone implements") **Linked Art** JSON-LD per thing: its record, its events, its chain
  (`things.chain.exported-with-citations`), with what Linked Art cannot say left out and counted (roles, the
  order of parts, gaps, a name's period, labels). Offered below the Release tier until the expert review of
  `etp.ld.mapping-is-expert-reviewed-before-1-0` (R33). *Test:* test_linked_art_profile.py (against Linked Art's
  published schema).
- `etp.ld.import-says-where-it-came-from` — **[GAP]** (#7819, #4755) every fact that comes in from outside (an
  authority, an RDF or JSON-LD file, a library record, a register) is a statement in the imported layer with its
  source's address, the date fetched and the adapter or file it came through, shown wherever the value is shown
  and exported as PROV-O; it is never merged into what the pages say. The layer is
  `kg.enrich.imported-vs-extracted-layers` and the JSON-LD import `kg.jsonld.import`; this line is the rule over
  all of them. *Test:* test_imported_facts_say_their_source.py.
- `etp.authority.one-interface` — **[GAP]** (#7819, #4757) one interface with the five operations above; the
  table of authorities is its registry; the Wikidata service is rebuilt as its first adapter with no change in
  what the enrich sheet does; a source is offered only for the kinds it serves (`kg.enrich.per-type`); Settings
  lists the sources in the owner's order, each with its licence, on or off (`kg.enrich.sources.settings`). An
  adapter is data plus one small module, so a new source is one step. *Test:* test_authority_source_interface.py.
- `etp.authority.nothing-restricted-is-sent-unasked` — **[GAP]** (#7819; ruled R30) every search, fetch and
  reconcile passes the gate for what leaves with the purpose "send to an outside source": a living person
  (`people.privacy.a-person-record-never-leaves-unasked`) and an item that is restricted or sensitive are left
  out of any automatic or bulk look-up and counted in its report ("12 not sent: 9 living, 3 sensitive"); a person
  with the owner's or an editor's role may send one by hand, from a sheet that shows the words that will be sent
  and the address, and that sending is audited. Where nobody is there to ask (a look-up running as a recipe step
  or a scheduled job), the look-up for that item is **held**: it is skipped, the rest of the job goes on, and the
  item is put on the Waiting for You list with what would be sent and where (R40). A viewer sends nothing. *Test:*
  test_outside_lookup_passes_the_gate.py, OutsideLookupSheetTests.swift.
- `etp.authority.factgrid` — **[GAP]** (#7819) FactGrid: search, fetch and reconcile through its Wikibase
  interface, and its SPARQL address for a federated query. *Use:* a historian of early modern Europe finds people
  and offices that Wikidata lacks. *Test:* test_authority_factgrid.py (recorded answers; no network in a test).
- `etp.authority.getty` — **[GAP]** (#7819) the Getty vocabularies: ULAN for makers, TGN for places (its
  identifier exists), and AAT for **categories**, so a category in the project's tree can be matched to an AAT
  concept by a link the person accepts (`la:equivalent`, R32; a looser one `skos:closeMatch`), and a starter tree can be taken
  from a branch of AAT (`proto.taxonomy.starter-trees-are-offered-never-imposed`). *Use:* "candlesticks" in one
  project and in another, or in a museum's data, are known to be the same category. *Test:*
  test_authority_getty.py.
- `etp.authority.whg` — **[GAP]** (#7819, #5123) the World Historical Gazetteer: search and reconcile for places,
  with a period; its Linked Places records fetched as dated names and geometries in the imported layer. The
  identifier, the address and Linked Places out exist. *Test:* test_authority_whg.py.
- `etp.authority.bne` — **[GAP]** (#7819) the Biblioteca Nacional de España's authority file: search and fetch
  for people, organisations and works; a record that names a work feeds `etp.lib.work-edition-copy`. *Test:*
  test_authority_bne.py.
- `etp.authority.bnf` — **[GAP]** (#7819) the Bibliothèque nationale de France's authority file, by the same
  adapter shape. *Test:* test_authority_bnf.py.
- `etp.authority.gnd` — **[GAP]** (#7819) the German national library's Gemeinsame Normdatei, by the same adapter
  shape. *Test:* test_authority_gnd.py.
- `etp.authority.periodo` — **[GAP]** (#7819) PeriodO: a named period with the dates a source gives it, offered
  wherever a date is a period's name, and as the date token of a Graph search. *Test:* test_authority_periodo.py.
- `etp.authority.europeana` — **[GAP]** (#7819) Europeana: objects in European collections, with their rights
  statements carried into the rights record as the provider's claim. *Test:* test_authority_europeana.py.
- `etp.authority.nomisma` — **[GAP]** (#7819) Nomisma: mints, denominations and rulers, for the category "coins".
  *Test:* test_authority_nomisma.py.
- `etp.authority.viaf-and-loc` — **[GAP]** (#7819; ruled R13) VIAF and the Library of Congress, whose identifiers
  and addresses exist in the registry, get search and fetch through the interface, listed after the owner's
  eight. *Test:* test_authority_viaf_and_loc.py.
- `etp.authority.pleiades-and-geonames` — **[GAP]** (#7819; ruled R13) Pleiades (ancient places) and GeoNames
  (modern places), whose identifiers and addresses exist, get search and fetch through the interface, listed
  after the owner's eight; GeoNames' offline copy is `kg/kg-enrichment.md`'s. *Test:*
  test_authority_pleiades_and_geonames.py.
- `etp.ld.federated-query-is-asked-for` — **[GAP]** (#7819; ruled R6; #5547 lists it among later items) a SPARQL
  query may ask an outside endpoint (`SERVICE`) only when that source is on in Settings, only from the owner's or
  an editor's account, and only after the console has shown which address will be asked and what part of the
  query goes there; a query that would send a living person's name, or anything restricted or sensitive, is
  refused with the reason; with the source off the refusal of `etp.ld.service-is-refused-until-asked-for`
  stands. *Use:* "which of my places does Wikidata place elsewhere than my sources do". *Test:*
  test_sparql_federation_is_gated.py.

### Searching the graph

The graph must be easy to search from the search field the app already has, not only from the SPARQL console
(owner, 2026-12-15). Search is owned by `../ui/search.md` (one field, top right; the kinds of search and how they
combine, its section T; the graph scopes, its section D) and `kg/kg-confidence-and-provenance.md` section J
(`kg.search.one-field`, `kg.search.filters-are-the-lens`, `kg.search.what-connects-two-names`). This section adds
what the entity picture needs and goes past what search can answer today. It makes no second field and no second
grammar.

**What exists.** The field is the native toolbar field (`search.native-toolbar-field` [OK]). Ask and Keyword are
rows of the one search button's own menu, the kind menu (`search.one-toolbar-button-with-the-kind-menu`
[PARTIAL], #5024, which replaced the scope bar of `search.ask-keyword-native-scopes`). A question is turned into a search
on Fichero Server (`search.ask.turns-a-question-into-a-search` [PARTIAL]). `people:`, `places:`,
`organizations:` and `events:` before a name find the pages where it is written
(`search.graph.scopes-read-the-record` [OK]). Fichero Server searches names, statements, notes and annotations
(`GET /api/kg/search`), names and statements by meaning, and the path between two names; the app calls none of
these (`kg.search.one-field` [PARTIAL]). A name or a statement is not yet a row of its own
(`search.name-and-statement-hits-are-their-own-rows` [GAP], #4604). Tokens in the field are designed and not built
(`search.filter.tokens-are-one-grammar` [GAP]). Nothing in search knows a kind beyond the first four, a category,
a card value, a transaction, a chain, a gap or a rights label, and no search shows the query it ran.

**The design: three ways of writing one search** (R20). The field's kind menu gains a third row, Graph. Each is a
way of writing the same search (`../ui/search.md` section T: the kinds are parts of one request), and switching
keeps what was written wherever it can be kept.

**One word, two meanings, kept apart.** In `../ui/search.md` section T, "graph" names one of the four *parts* of a
search: what is searched (words, segments, the graph, metadata). Here **Graph** names a *way of writing* a search
and of *listing* its result: tokens in, and entities, statements and events out as rows instead of pages. A Graph
search still carries all four parts in its one request. Where the two could be confused this spec says "a Graph
query" for the way of writing.

| Way | The person writes | What comes back |
|---|---|---|
| **Keyword** | words, with the prefixes that exist | pages, and names, statements, places, things, events and categories **as their own rows**, grouped by kind with a count each |
| **Graph** | tokens in the field, each chosen from what the project holds: a kind, a category (with everything beneath it), a relation and whom it is to, a role, a kind of event, a date range, a place (by name, inside a region, within so many kilometres), a holder, "has a gap", "sources disagree", "at least N", "within N steps" | entities, statements or events as rows, with the columns the tokens name |
| **Ask** | a question in plain language | the search it was turned into, **shown as Graph tokens before it runs** and editable; then the rows, and the answer above them with its pages (`search.ask.answers-with-cited-pages`) |

**Every search has its query, and the query is not what runs.** A search runs on the database, as every search
does, and holds the budgets of `search.kinds.each-holds-its-budget` (a graph part in 0.3 s, a path in 1 s, at
50,000 pages on the 8 GB M1). One function on Fichero Server also compiles the same typed request into SPARQL
over the graph of "Data model as RDF": that query is the search's *equivalent*, for Show Query, for saving and
for export, and a test holds the two to the same rows. Show Query opens it in the SPARQL console, where it can be
edited, saved, rerun and its results exported; a saved search keeps its tokens and its query. Three things SPARQL
cannot say compile to functions of Fichero's own (matching by letters and by meaning, distance, and what may
leave); Show Query marks each such part as Fichero's, and Export offers the search "as a portable query", with
those parts taken out and a comment saying what was taken out (R21; "Problems", 17).

**Questions search cannot answer today**, which way answers each, and the line that makes it possible:

| A historian asks | Today | Way | Line |
|---|---|---|---|
| Things that passed through more than one owner in a decade | no search knows an owner or a count | Graph: kind object · strand ownership · "at least 2 changes" · within 10 years of each other | `etp.search.counts-and-spans` (pairs of events compared, not a count alone); needs `things.chain.computed-from-accepted-transactions` |
| People linked to two places 50 km apart in the same year | no distance, no "same year" | Graph: kind person · two places · "at least 50 km apart" · same year | `etp.search.near-and-far` |
| Statements where sources disagree | a contradiction route exists, with no screen (`ContradictionTriageSheet`, not mounted) | Graph: "sources disagree", narrowed by kind, date or entity | `etp.search.sources-disagree` |
| Everyone within two steps of a person through membership of a confraternity | the neighbourhood walk is by any link, with no type | Graph: from a name · relation "member of" · within 2 steps | `etp.search.within-steps-by-relation`; `kg.query.walks-are-bounded` |
| Things with gaps in their chain of holders | no chain | Graph: kind object · "has a gap" · longer than N years | `etp.search.gaps-in-chains` |
| Every object given to a confraternity between 1700 and 1750, with the page | none | Graph: event "given" · receiver in category "confraternity" · 1700 to 1750 | `etp.search.graph-is-written-with-tokens` |
| All altar furniture, in the sources' own words | none | Keyword in a category, or Graph: category "altar furniture" and beneath | `etp.search.keyword-rows-for-every-kind`, `etp.search.graph-is-written-with-tokens` |
| What connects these two people | a route, no door | Graph: two names · "what connects" | `kg.search.what-connects-two-names` (#5551) |
| Facts of a life that rest on one witness | a route, no screen | Graph: an entity · "backed by one source" | `etp.screen.fact-cross-check`, `etp.search.counts-and-spans` |
| Which finds came from layers below the floor of 1650 | none | Graph: kind object · context "below" a named context | `etp.search.within-steps-by-relation`, `etp.arch.stratigraphy-is-relations` |
| What may I publish about this family | none | Graph: an entity or a category · "may leave: publish" | `etp.search.what-may-leave` (the gate's answer for the asker, not a stored fact); after Alpha's first searches |
| Which women appear as owners of land before 1700 | prefixes find pages, not owners | Ask, shown as: kind person · your category "women" · holder (strand ownership) · of a thing of kind land · before 1700 | `etp.search.ask-shows-its-search-first`; "owner" is read from the chain, not from a role in one statement, so it needs the chain |
| What was done to this altarpiece, and when is nothing recorded | none | Graph: an entity · strand "conservation" · "has a gap" | `etp.life.an-added-strand-is-a-chain-like-any-other`, `etp.search.gaps-in-chains` |

#### Behaviours: searching the graph

- `etp.search.three-ways-of-writing-one-search` — **[GAP]** (#7819, #7207; ruled R20) the search button's kind
  menu offers Ask, Keyword and Graph; the first two exist (`search.one-toolbar-button-with-the-kind-menu`). All three produce the one typed
  request of `search.kinds.one-request-carries-every-kind`; switching from Ask or Keyword to Graph shows the
  current search as tokens, and switching back keeps the tokens as narrowings beside the words. The choice is
  kept per window. Menu: Find › Search as Question, as Keywords, as Graph Query, each with a key. a11y:
  `search.kind.graph`, beside the two identifiers the kind menu has. *Use:* a historian starts with a word,
  narrows with a token, and never has to learn a query language to do it. *Test:* SearchKindMenuGraphTests.swift.
- `etp.search.keyword-rows-for-every-kind` — **[GAP]** (#7819, #4604) a keyword search returns, beside pages, a row
  for each matching entity of any kind (a person, a place, a thing, an organisation, an event, a spiritual being,
  one known only by the sources' word), each matching statement, each matching category and each matching card
  value, grouped by kind with a count that narrows when clicked (`search.kinds.facets-count-the-whole-result`); a
  name matches by any form, by the sources' own word for it and by an authority's other names
  (`kg.search.one-field`); every row opens what it names and lists its sources
  (`search.kg.a-hit-lists-every-source`). It extends `search.name-and-statement-hits-are-their-own-rows`, which
  covers names and statements, to every kind. One route, three lines, said once: this line's step extends the
  search route that exists (`GET /api/kg/search`) with the rows for every kind and writes its tests;
  `search.name-and-statement-hits-are-their-own-rows` (#4604, `kg/kg-rendering.md` Step 1.5) draws those rows in
  the app; `kg.search.one-field` (#6770, `kg/kg-confidence-and-provenance.md` Step 4.4) later adds folded names
  and authority names to the same route and only extends the tests. *Use:* typing "blandón" finds the
  candlesticks, not only the pages. *Test:* test_search_rows_for_every_kind.py, SearchEntityRowsTests.swift.
- `etp.search.graph-is-written-with-tokens` — **[GAP]** (#7819, #7207) in Graph, the field holds tokens in the one
  grammar (`search.filter.tokens-are-one-grammar`), each picked from a menu of what the project holds so nothing
  has to be spelled: kind; category, with "and beneath" on by default; relation with its other end; role; kind of
  event with its roles (from, to, the thing, the place); date as a range or a period's name; place by name, inside
  a region, or within a distance; strand, and holder in a strand; the sources' word; rights and sensitivity; who
  or what made it; how sure. A token whose data is not built yet is absent from the menu, not dimmed. Tokens of
  different words must all hold and the same word twice means either
  (`search.filter.combined-and-removable`); the field says in a line beneath what it understood
  (`search.syntax.the-field-says-what-it-understood`); an unknown token is refused in words
  (`search.filter.unknown-key-is-refused`). a11y: `search.token.<key>`, `search.token.menu`. *Test:*
  test_graph_search_tokens.py, GraphSearchTokensTests.swift.
- `etp.search.ask-shows-its-search-first` — **[GAP]** (#7819, #7207) in Ask, a question is turned into Graph tokens
  and words by the model the project chose (`search.ask.uses-the-chosen-text-model`), and the result is shown in
  the field **before anything runs**, with Run and Edit; the model invents no token that is not in the project's
  lists (`search.ask.invents-no-filter`), and what it could not express is said in a line ("not searched: 'poor
  families', which is not one of your categories"). What is sent to the model to turn the question into tokens
  is the question and the project's lists of kinds, categories, relation types and event kinds, and never a
  passage, a name or a card value; the test asserts the request holds nothing else. That holds whether or not
  `source.rights.model-use` is built (it is [GAP] in `../source/rights-and-access.md`, and governs the passages
  the answer is written from, which is that spec's). The answer above the rows cites its pages
  (`search.ask.answers-with-cited-pages`). Built: the question is turned into words and scopes and run at once.
  *Use:* the historian sees what was asked on their behalf and can correct it, which a silent rewrite never
  allows. *Test:* test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift.
- `etp.search.compiles-to-sparql-by-one-function` — **[GAP]** (#7819, #7207; ruled R21) one function on Fichero
  Server turns a typed search request into a SPARQL query over the mapped graph, and one read returns it for any
  search. The search itself runs on the database within `search.kinds.each-holds-its-budget`; the compiled query
  is its equivalent, and a test runs every token alone and in pairs both ways on the fixtures (through search,
  and as the compiled query on the endpoint) and the rows are the same. The parts SPARQL cannot say compile to
  Fichero's own functions (`fichero:textMatch`, `fichero:distanceKm`, `fichero:mayLeave`), each named as
  Fichero's own in a comment on its line. *RDF:* this line is what makes every search exportable as a query.
  *Test:* test_search_compiles_to_sparql.py.
- `etp.search.every-search-opens-saves-reruns-and-exports` — **[GAP]** (#7819, #7549, #4114; ruled R21) any search
  has Show Query (the compiled SPARQL, opened in the console, editable there, the parts that are Fichero's own
  marked), Save (a smart folder that keeps the tokens, the question if there was one and the query:
  `search.saved.each-kind-its-own-field`, `kg.sparql.queries-are-kept`), Run Again, and Export Results (CSV, a
  workbook, JSON, the query as a file, and "as a portable query": the same query with Fichero's own functions
  removed and a comment saying what was removed and that the rows may differ), through the one gate for what
  leaves. A query edited in the console that no longer matches tokens is kept as a
  query and says so. a11y: `search.show-query`, `search.export-results`. *Test:* SearchShowQueryTests.swift,
  test_search_export_results.py.
- `etp.search.results-are-rows-that-open` — **[GAP]** (#7819, #7549) the result of a Graph or Ask search is rows in
  the Items list like any other (`search.results-render-as-library-nodes`), with the columns the tokens name
  (the thing, the receiver, the date, the page), each cell opening what it names
  (`kg.sparql.results-open-what-they-name`); the same result can be shown on the map and along time by the views
  that take any set (`explore.place.map-of-any-set`). Empty says which token held nothing. *Test:*
  GraphSearchResultsTests.swift.
- `etp.search.counts-and-spans` — **[GAP]** (#7819) a Graph search can count and bound: "at least N" or "at most
  N" of a role or a relation (owners, sources, places, mentions), optionally "within N years" of each other or
  "in the same year". *Use:* things that changed hands more than once in a decade; facts with one witness.
  *RDF:* a plain count compiles to a grouped query with a `HAVING` clause; "within N years of each other" and
  "in the same year" compile to a join of the events with themselves and a filter on the two dates, which is
  what the database runs too. *Test:* test_search_counts_and_spans.py.
- `etp.search.gaps-in-chains` — **[GAP]** (#7819) "has a gap" finds things whose chain has a gap, in ownership
  unless a strand token says another, optionally longer than N years or inside a date range, and each row gives
  the holders on either side (either may be unknown, at an end of the chain) and the years; "no chain" finds
  things with no transaction at all. A gap drawn on a life page has Search for This
  Gap, which fills the field with the tokens for that thing and those years. Waits for `things.chain.recorded-or-gap`. *Use:* the
  worklist of provenance research, and of restitution research. *RDF:* `fichero:ProvenanceGap`. *Test:*
  test_search_gaps_in_chains.py.
- `etp.search.sources-disagree` — **[GAP]** (#7819, #4828) "sources disagree" finds the statements that contradict
  one another (the links of type contradicts, and the forks of a chain: `things.chain.disagreements-fork`,
  `people.bio.conflicts-side-by-side`), each row both statements with their pages, narrowed by kind, entity, date
  or place; the contradiction analysis that exists on Fichero Server feeds it, and the triage sheet that is
  written and not mounted is replaced by these rows or mounted from them (one decision, on #4828). *RDF:*
  `fichero:contradicts` between two statements. *Test:* test_search_sources_disagree.py.
- `etp.search.within-steps-by-relation` — **[GAP]** (#7819, #5551, #6758) "within N steps" of a named entity
  follows only the relation types and roles the person picks (member of, kin of, witness for, above or below a
  context), up to a stated limit of steps and rows (`kg.query.walks-are-bounded`), and each row says the path
  that reached it, every step a statement with its page. *Use:* everyone tied to a steward through one
  confraternity. *RDF:* compiles to a property path over the chosen predicates. *Test:*
  test_search_within_steps.py.
- `etp.search.near-and-far` — **[GAP]** (#7819) a Graph search can compare places: "within N km of" a place, and
  "at least N km apart" between two places tied to one entity, optionally in the same year; a place with a shape
  is measured from its nearest edge and a place the project cannot locate is left out and counted
  (`explore.place.unplaced-is-counted`). *Use:* people attested in two towns far apart in one year are either
  travellers or two people. *RDF:* compiles to a filter on a distance function Fichero Server's endpoint answers
  (`fichero:distanceKm`, over the `geo:asWKT` geometries), named as Fichero's own. *Test:*
  test_search_near_and_far.py.

- `etp.search.what-may-leave` — **[GAP]** (#7819) a Graph search has a token "may leave" with a purpose (export,
  publish, send to a model, send to an outside source) and a value (yes, no, waits for a decision): it lists the
  entities, statements and sources for which the gate gives that answer to the person asking, each row with the
  reason and where the rule comes from (its own record, the source above it, a label, a living person). It is
  the gate's answer at the moment of asking, not a stored fact, so it compiles to `fichero:mayLeave` and is left
  out of a portable query. Waits for `etp.rights.one-gate-for-everything-that-leaves`. *Use:* "what may I
  publish about this family", and the worklist of what still waits for a decision before an export. *Test:*
  test_search_what_may_leave.py.

The same search through MCP and the command line is `search.doors.same-result-through-every-door`'s; a search is
filtered for the caller as every read is (`search.acl.every-search-route-filters`).

### Rights and permissions of cultural property

**Prior art.** RightsStatements.org (twelve statements about the copyright status of a digital object, each an
address: in copyright, no copyright, and the unclear cases between; they are not for works under an open licence,
which carry the licence instead). Creative Commons licences and the public domain marks. The CARE principles for
Indigenous data governance (collective benefit, authority to control, responsibility, ethics), beside FAIR. Local
Contexts: the Traditional Knowledge and Biocultural labels a community applies to its own material, and the
notices an institution or a researcher places while that conversation has not happened; the labels are the
community's, made and changed by it through the Local Contexts Hub, and a label's text may have translations and
a recording. Many labels ask for something other than restriction (attribution, a named use, a provenance to be
kept). Museum practice for sacred, secret and sensitive material, and for human remains: shown by decision. We
adopt all of these as published, and invent no label.

**Reviewed 2026-12-15 (R33)** against Local Contexts' own pages on the Labels, the Notices and the Hub's API
(version 2, the default since February 2025). What the review found and this section now says:

- **Labels are the community's; Notices are for institutions and researchers.** Labels come in three groups:
  **provenance** (TK Attribution, Clan, Family, Multiple Communities, Community Voice, Creative; BC Provenance,
  Multiple Communities, Clan), **protocol** (TK Verified, Non-Verified, Seasonal, Women General, Men General,
  Women Restricted, Men Restricted, Culturally Sensitive, Secret/Sacred; BC Consent Verified, Consent
  Non-Verified) and **permission** (TK Open to Commercialization, Non-Commercial, Community Use Only, Outreach,
  Open to Collaboration; BC Research Use, Open to Collaboration, Open to Commercialization, Outreach,
  Non-Commercial). Protocol labels "outline traditional protocols associated with access to this material".
  Notices come in three groups too: engagement (Open to Collaborate), disclosure (Attribution Incomplete, TK
  Notice, BC Notice) and collections care (Authorization, Belonging, Caring, Gender Aware, Leave Undisturbed,
  Safety, Viewing, Withholding).
- **A label informs.** Local Contexts calls the Labels "an educative and informational strategy"; nothing it
  publishes makes one a legal instrument. This is R26.
- **Showing one.** "The icons for the Labels cannot be changed"; a label's title and the community's customised
  description "should always be easily accessible"; for a notice "the title, icon, and text must all be
  displayed". Labels "should be incorporated into a rights management or similar field". A community may
  translate a title and embed a recording in it.
- **The Hub's API.** A key from a Hub account is needed for everything, public projects included. Keys are held
  by confirmed communities, subscribed institutions, subscribed researchers and certified integration partners,
  so the historian's own researcher account can hold the key, not only a community's or an institution's. One
  project is read by its identifier, several at once, and a third call says which have changed since a date. A
  project set to private at the Hub is not served at all. There is a sandbox with the same calls.
- **Keeping up.** Changes at the Hub are served at once, and "regular updates should be scheduled or manually
  run periodically"; Local Contexts suggests the small hours, Pacific time.

**What the review could not check, for the expert to start with:** the names of the fields the API returns (the
page that lists them refused the request; Step 2.9 reads them from the API itself); the name of the header the
key travels in; any rate limit; whether a community can withdraw a label and how the API shows it; the
address form of a Hub project's public page; and the "TK and BC Labels usage and style guide", a PDF this
review did not read. **Two independent AI reviews read this section before 1.0** (R41, in place of a person who works with Local Contexts, none being available)
(`etp.ld.mapping-is-expert-reviewed-before-1-0`).

**What exists.** `../source/rights-and-access.md` owns the rights and consent record and its enforcement, and its
engine half is built in part: a record on a project, a source or a segment, with holders, consent, conditions,
open labels, a restriction that names who may see, and model use; passed down and only tightened
(`source.rights.tighten-only`); and, in part, enforced by the one permission check on reads, so an entity or a
statement resting only on a page a caller may not read is hidden from them and counted as withheld
(`source.rights.one-check`, `source.rights.record` and
`source.rights.claims-with-only-denied-evidence-are-hidden` are [PARTIAL]). Not built there:
`source.rights.exports-leave-out`, `source.rights.model-use` and `source.rights.restricted-is-said` ([GAP]). The
export gate is designed once, in the record stream (`profile.private-never-leaves`), and living people are held
back (`people.privacy.*`, `site.living-withheld`). No screen shows or sets any of it.

**What is missing for cultural property**, and what this section adds: a record on a **thing** (an entity), not
only on the page that pictures it; a rule for a **statement**; the shared **vocabularies** as typed values; the
community's **labels**, read from the Hub; **sensitivity** as something a person sets and that makes Fichero ask
before an item leaves; one **gate** that every way out passes through; and an **audit** of what left.

**Three words, kept apart** (R8 with R26):

| Word | Who sets it | What it does |
|---|---|---|
| **Restricted** | a person, in a rights record | names who may see; everyone else is refused, in the app and on every way out |
| **Sensitive** | a person; or a default (human remains, anything a community label covers, the kinds and categories a project adds) | before the item leaves the project, Fichero **asks a person**: include it, leave it out, or show something in its place. With nobody there to ask, the item is **held** and listed under Waiting for You (R40). Inside the project nothing is hidden |
| **Labelled** | the community, through the Hub | **informs**: the label is shown with the item and travels with it. It never refuses anything by itself; being labelled makes an item sensitive by default, and so asked about |

**Rights are enforced inside Alpha** (R25). Sensitivity, the gate at export, publishing and the API, and the audit
row are built before any export step of this spec, and the Rights section of the Inspector is not shipped before
the gate that makes it true (Alpha order).

- `etp.rights.on-an-entity` — **[GAP]** (#7819, #4953) a rights record can be attached to an entity, with the
  fields that are about a thing: its holder, its custodian, its community, its labels, a restriction naming who
  may see, its sensitivity and consent, by the same audited, undoable actions as on a source (`rights.set`,
  `rights.withdraw`). A copyright statement or a licence is not among them: those are about a digital object and
  stay on sources and segments. The record covers the entity's own record, card, life and every picture, model or
  scan linked as the thing itself; it passes down to the entity's parts and only tightens. Built for a library,
  a source and a segment only. *Use:* a sacred object is restricted as a thing, wherever it is mentioned, not
  page by page. *RDF:* the rights rows of the mapping, on the entity's address. *Test:*
  test_rights_on_an_entity.py.
- `etp.rights.a-statement-follows-its-evidence-and-its-entities` — **[GAP]** (#7819, #5182) a statement may leave
  (an export, a site, a query's answer) only if every source it rests on may, and every entity it names may; it
  may also carry a record of its own that tightens further. The first half is built for reads, in part
  (`source.rights.claims-with-only-denied-evidence-are-hidden`); the entity half and a record on a statement are
  not. *Test:* test_statement_rights_are_derived.py.
- `etp.rights.statements-and-licences-from-the-vocabularies` — **[GAP]** (#7819) a rights record on a source or a
  segment has **one** copyright-status field beside its free conditions: either a rights statement, one of the
  twelve of RightsStatements.org, or a licence or public-domain mark of Creative Commons; never both, and a
  change that would leave both is refused in words. It is stored as its address and shown by its own name and
  icon; an imported value (a IIIF manifest's rights, a Europeana record's) fills it as the provider's claim,
  marked as theirs. A value outside the lists is kept as text and is not a rights statement. Separately, an
  export of the project's own data names the licence of that data, chosen by the person at export (CC0 is
  offered first, and nothing is chosen for them). *Use:* a reader of the export knows what they may do, in
  terms their repository already uses. *Test:* test_rights_vocabularies.py.
- `etp.rights.hub-connection-reads-the-projects-labels` — **[GAP]** (#7819, #4953; ruled R7) Settings ›
  Knowledge › Local Contexts connects the project to one or more projects on the Local Contexts Hub, each by its
  identifier there, with a key from a Hub account: the community's, the institution's, or the historian's own
  researcher account. The key is kept in the Keychain of this Mac, never in the project's files, an export or a
  log. Connected, Fichero reads each Hub project through the Hub's API (version 2) and keeps, for each label and
  notice, what the Hub returns: its name, its group, the community's own text, every translation, the addresses
  of its icon and of its recording where it has one, the community it is from or who placed it. It offers
  exactly those for attaching; a label is never typed, composed or pasted in by hand. Reading is a call to the
  Hub: only the owner or an editor makes it, the sheet shows the address first, and nothing of the project is
  sent. Without a connection the Rights section says "Connect to the Local Contexts Hub to use a community's
  labels". Offline, the labels last read are used and the date they were read is shown. Empty: "This Hub project
  has no labels yet." A project the Hub does not serve (it is private there, or the key may not read it) says
  so in the Hub's words, with Try Again. Development and tests use the Hub's sandbox and recorded answers. a11y: `settings.localcontexts.connect`,
  `settings.localcontexts.project`, `settings.localcontexts.refresh`. *Use:* a community that has made its
  labels sees them, unaltered, on its material in the historian's project. *Test:* test_hub_connection.py
  (recorded answers; no network in a test), LocalContextsSettingsTests.swift.
- `etp.rights.community-labels-are-carried-never-invented` — **[GAP]** (#7819, #4953; ruled R26) a label or a
  notice read from the Hub is attached to a source, a segment, an entity or a statement by a person, and from
  then on is shown with the community's own name, text and icon, unchanged and untranslated by Fichero, wherever
  the item is shown, exported or published; its translations travel whole. Where there is room for the icon
  only, its title and text are one click away; a notice always shows its title, icon and text together. In an
  export a label sits in the rights field of its item as well as in its own record, as Local Contexts asks. **A label informs.** It refuses
  nothing and hides nothing by itself; what the historian does about it is the historian's decision, recorded.
  An item a label covers is sensitive by default (`etp.rights.sensitive-by-default-asks-first`). A notice says
  who placed it (an institution or a researcher) and is never shown as a community's label. A project's own
  labels are kept apart and named as the project's (`source.rights.record`'s open labels). *Use:* a community's
  terms travel with its material. *Test:* test_community_labels_are_carried.py.
- `etp.rights.labels-refresh-and-say-who-decided` — **[GAP]** (#7819; CARE's "authority to control") the labels
  read from the Hub are read again on request, before every publish, and once a day while the project is open
  and online, by the Hub's call that says which projects changed since a date; a label whose text changed, or that the
  community has withdrawn, is listed for the historian with what changed, and nothing is removed or altered
  silently: a withdrawn label stays on the item marked "withdrawn by the community" with the date, until a person
  acts. The project records, for a community, who speaks for it in this project (a name, a role and how they
  were consulted, kept private to the project and never exported unless that person asks). A sensitivity mark
  whose reason is "at the community's request" must name who decided and when; the other reasons may. *Test:*
  test_labels_refresh.py, test_who_decided_is_required.py.
- `etp.rights.sensitivity-is-set-by-a-person` — **[GAP]** (#7819; ruled R25) an item (a source, a segment, an
  entity, a statement) can be marked sensitive with a reason from a short list a project may extend (sacred or
  ceremonial; secret; human remains; a living or recently dead person; a location to be protected; at the
  community's request), with who decided and when, and with what to show in its place when it does leave
  (nothing; that something is withheld; a description without its image; a place blurred to a region). Where the
  choice is "nothing", neither the item nor a count of it is shown to anyone who may not know it exists. No
  model sets or proposes a mark. *Use:* a find spot of a burial is published as "this valley", not as a point.
  *Test:* test_sensitivity_marks.py.
- `etp.rights.sensitive-by-default-asks-first` — **[GAP]** (#7819; ruled R8, R25, R26) with no mark from a person,
  these are sensitive by default: human remains (a find or a relic in a category of human remains, and its find
  spot), and any item a community label covers; a project adds kinds and categories of its own (spiritual
  beings, images, a category it names). Sensitive means **asks first**: an export, a publish or a hand-made
  look-up that would carry such an item shows a sheet listing them, by reason, and a person decides for each, or
  for all of one reason: include, leave out, or show in its place. The decision is recorded (who, when, for
  which purpose) and stands until the item, its label or the purpose changes. In the sheet, items under a
  protocol label are listed first, with the label's own text. Where no person is there to ask (a scheduled
  export, a look-up running in a job, a call through MCP, the command line or the SPARQL endpoint), the item is
  **held** (R40): it is skipped, the rest of the work goes on, and the item is put on the project's **Waiting
  for You** list with the purpose, where it would have gone and when it was held. A person opens the list
  (Knowledge › Waiting for You…; a count beside the Entities row while it is not empty), decides each item or
  all of one reason, and may then run the held part again. A held item is a question not yet answered, never a
  refusal made by a label. Inside the project nothing is hidden from its own people. *Test:* test_sensitive_by_default_asks_first.py, SensitiveAsksFirstSheetTests.swift.
- `etp.rights.one-gate-for-everything-that-leaves` — **[GAP]** (#7819, #4953; ruled R25) one function decides what
  may leave, for one caller and one purpose (read, export, publish, answer the API, train, send to a model, send
  to an outside source), and answers yes, no, or "ask" with the reason and where the rule comes from. It is the
  exporter's one filter (`source.format.rights-filtered-once`, `source.rights.exports-leave-out`), and this line
  puts it behind the knowledge ways out that exist: the RDF export route, the SPARQL endpoint, and the table
  exports. Publishing is stricter than exporting: it leaves out everything restricted, and everything sensitive
  that no person has decided to include, whoever asks. A new way out that does not call it fails a guard, as a
  new knowledge route does today
  (`test_a_new_knowledge_route_must_filter_its_rows_or_refuse_a_caller_with_a_deny`). *Test:*
  test_one_gate_for_what_leaves.py.
- `etp.rights.the-gate-is-behind-every-other-door` — **[GAP]** (#7819, #4953) the same function answers the IIIF
  routes, the published site, MCP tools, the command line, the passages and names Ask sends to a model
  (`source.rights.model-use` is the segment's rule; this is the entity's and the statement's), every outside
  look-up (`etp.authority.nothing-restricted-is-sent-unasked`) and a federated query; each is named in the
  guard's list of ways out, and the guard fails for a way out that is not on the list. *Test:*
  test_every_door_calls_the_gate.py.
- `etp.rights.every-release-is-audited` — **[GAP]** (#7819; ruled R3) every export and every publish writes one
  audit row: who, when, the scope asked for, the format, where it went (a folder, a remote), how many items left
  and how many were withheld or waiting under each reason; it holds no content and no names. A deliberate
  inclusion of sensitive or restricted material is its own audited act (`source.rights.exports-leave-out`). The
  rows are read in the app from the export sheet's "Earlier Exports…". This reverses, for exports, the ruling of
  2026-09-19 that Fichero keeps no list of what was exported ("Problems", 5). *Use:* when consent is withdrawn,
  the historian can see where the material went. *Test:* test_release_audit.py.
- `etp.rights.seen-and-set-in-the-app` — **[GAP]** (#7819, #4953) the Inspector has a Rights section for a source,
  a segment, an entity and a statement: the effective record (what applies here and from where above it came),
  the copyright status (on a source or a segment), the labels with their icons and their text, the holder, the
  custodian, the community, consent, sensitivity with its reason and who decided, and who may see; owners and
  editors set and withdraw them there and from Knowledge › Rights…; a restricted item says it is restricted and
  why wherever it would appear (`source.rights.restricted-is-said`); the export sheet and the publish sheet show,
  before anything is written, how many items will be withheld under each reason and how many wait for a
  decision, and open the sheet of `etp.rights.sensitive-by-default-asks-first`. The **Waiting for You** list
  shows what was held while nobody was there (R40): each item, the reason, the purpose and the date, with
  Include, Leave Out, Show in Its Place, and Run Again for the held part; empty, it says "Nothing is waiting
  for you." a11y: `kg.waiting-for-you`, `kg.waiting-for-you.row.<id>`, `inspector.rights`,
  `inspector.rights.status`, `inspector.rights.label.<id>`, `inspector.rights.sensitivity`,
  `export.withheld-report`, `export.asks-first`, `export.earlier-exports`. *Test:* RightsInspectorTests.swift,
  test_rights_api_refuses.py.

Redaction, purge on withdrawal of consent, and whether a segment may be sent to a model stay
`../source/rights-and-access.md`'s lines, unchanged (`source.rights.redact`, `source.rights.purge*`,
`source.rights.model-use`).

### Screens for everything

The rule (owner, 2026-12-14 and 2026-12-15; #7758, #7820): a capability is not done until a person can reach it
in the app. A step that adds a route adds its screen in the same step or names the later step that does, and the
guard of #7820 holds the rest. The homes exist and no new window is made for entities (owner, 2026-12-09): the
**Entities table** and the sidebar's Entities row; the **Inspector**; the **Reader**, for a life page; the **map
views**; the **graph**; the **SPARQL console**; **Settings**; **File › Import and Export**.

Every capability of this picture, the home it takes and the line that owns the screen. "Audit" is the audit of
2026-12-15 (built in the engine with no screen; branch `integration` at `43578faab`).

| Capability | Fichero Server today | Screen today | Home | Line that owns the screen |
|---|---|---|---|---|
| Kinds on an entity, in whose words; Change Kind | one type | the Type column; change one type | card head, Inspector, context menu | `ontology.shown.kinds-on-the-entity`, `ontology.edit.kind-of-an-entity-with-undo` (#7379) |
| The project's types and category trees, edited | routes built | none (audit: not called) | Entities table grouped by kind | `ontology.edit.types-in-the-table` (#7380), `proto.taxonomy.browser-is-a-table-with-counts` |
| Statement kinds and certainty levels, edited | 8 routes built | none (audit: no spec line) | the same table | `etp.screen.statement-kinds-and-certainty` |
| Strands of a life, added and renamed | not built | none | the same table, a group "Strands"; the life page's strand menu | `etp.screen.strands-are-added-and-renamed` |
| The card of an entity | not built | none | Inspector, head of the life page | `kg.card.shown-and-edited-where-the-entity-is` |
| The full entity page (history, notes, sources by group) | built | `EntityDetailView` written, not mounted | Reader | `etp.screen.written-views-are-mounted` |
| Other names of an entity | 3 routes built | none | Inspector | `kg.entity.alias-editing` (#4828) |
| Same-entity review pairs | 6 routes built | none | review surface | `people.bench.decide-by-key` (#7012), `people.record.link-is-a-proposal-with-reasons` (#7003) |
| Statement review queues | built | `ClaimReviewQueueSheet` written, not mounted | review surface | `kg.claim.review-queue` (#372) |
| Suggested links and facts | 14 routes built | `HeuristicReviewSheet` written, not mounted | Inspector "Suggested" | now, on what is built: `etp.screen.suggested-shows-what-is-built` (R39); later, fed by the predictor: `kg.predict.inspector-suggested-section` (#7369) |
| The life page and its paragraph | biography and paragraph routes built | none | Reader | `people.bio.is-a-reader-rendition` (#7008), `kg/kg-paragraph-realisation.md` (the Reader draws it, #4838; it says who says so, #7822) |
| Transactions and the chain | not built | none | life page | `things.chain.shown-on-the-life-page` (#7384) |
| How many sources back a fact | 3 routes built | none (audit: no spec line) | Inspector, on a statement; a column | `etp.screen.fact-cross-check` |
| Links between statements (supports, contradicts) | 6 routes built | a link can be made, not listed or removed | Inspector, on a statement | `etp.screen.statement-links` |
| Standing curation rules | 8 routes built, 6 unreached | made in bulk, never seen | Settings › Knowledge | `etp.screen.curation-rules-list` |
| Undo a statement merge; find duplicates in bulk | 3 routes built (audit: 2 unreached, 1 with no client) | none | Inspector, on a merged statement; Entities table and statements table | `etp.screen.statement-unmerge-and-bulk-duplicates` |
| Include or leave out an item from a project's graph | 2 routes built, unreached | none | the tables' context menu and a column; the Inspector | `etp.screen.inclusion-in-a-projects-graph` |
| Comments on names and statements | 1 route built (the read), no client, no spec | none | the Inspector, on a name and on a statement | `etp.screen.comments-on-names-and-statements` |
| Names across scripts and languages (detect, transliterate, normalise, search) | 6 routes built, unreached | none | Search; the Inspector's other names | `../source/languages-scripts-signs.md` (#4939) owns the scripts; `kg.search.one-field` (#6770) owns folded names in search. Named here so the guard's baseline has an owner for the row; no line of this spec |
| Interpretive frameworks, patterns and the reading circle | 16 routes built, no client | interpretations written, frameworks listed | the hermeneutic child's | `hermeneutic.pattern-and-circle-state-have-no-app-surface` (#4692, #7024) |
| The second SPARQL door (`POST /api/kg/sparql`, an older twin of the query route) | built, unreached by the app | the console uses the query route | Settings › Knowledge, "SPARQL endpoint": both addresses shown; the API reference | `etp.screen.second-sparql-door-is-a-documented-alias` |
| Statements grouped by who says them; two speakers compared | views written (`SpeakerComparisonView`, `SpeakerGroupView`: "groups claims by speaker"), not mounted | none | the statements table (Group by Speaker); an entity's page | `etp.screen.statements-by-speaker` (#4828 names speaker comparison) |
| Things held while nobody was there to ask | not built | none | Knowledge › Waiting for You… | `etp.rights.seen-and-set-in-the-app`, `etp.rights.sensitive-by-default-asks-first` |
| Top names, documents of a name, what it appears with | 5 routes built | `EntityDigestView` written, not mounted | Entities table, Inspector | `etp.screen.entity-browsing-aids` |
| One search across names and statements | 3 routes built | none | Search | `search.name-and-statement-hits-are-their-own-rows` (#4604; `kg/kg-rendering.md` Step 1.5) |
| Network measures; the whole-project graph | 10 routes and a page built | neighbourhood and Find Path only | graph | `explore/networks.md` (#5551); `etp.screen.whole-project-graph` |
| Link to an authority, refresh, on or off | 4 routes built | `EntityAuthorityLinkSheet` written, not mounted | Inspector; Settings | `kg.entity.authority-link-create` (#4828), `etp.authority.one-interface` |
| Look-ups in bulk | not built | none | Entities table, review list | `kg.enrich.bulk-review` (#3528) |
| A place as of a date; Linked Places | built | none | place card; File › Export | `etp.place.as-of-and-linked-places-have-a-door` |
| Places, tracks and journeys on a map | places drawn | `KGMapView`, `KGScopeMapView`, `DatasetMapView` | map views | `explore/place.md`, `etp.place.track-drawn-on-either-map` |
| Georeferencing a map; the overlay | engine partly built | none | map surface | `source.geo.control-points-placed-on-scan-and-ground`, `source.geo.overlay-drawn-over-the-contemporary-map` |
| The gazetteer and the name list | partly | the Entities table | the same table, filtered | `gazetteer.*`, `names.*` |
| A SPARQL query | built | the console | SPARQL console | `kg.sparql.*` (#7549) |
| Searching the graph from the search field: keywords, a question, a query built with tokens | names, statements and paths searched by routes the app does not call | Ask and Keyword find pages | the search field | `etp.search.*`, `../ui/search.md` |
| Statements where sources disagree | built | `ContradictionTriageSheet` written, not mounted | search rows | `etp.search.sources-disagree` |
| Export the graph | built | none | File › Export | `kg.rdf-export-visible` (#4827), `etp.ld.export-profiles` |
| Rights, labels, sensitivity | record built; enforcement built for reads only | none | Inspector; export and publish sheets; Settings › Knowledge › Local Contexts | `etp.rights.seen-and-set-in-the-app`, `etp.rights.hub-connection-reads-the-projects-labels` |
| The stratigraphic matrix, drawn and edited | not built | none | Reader | `etp.arch.matrix-is-drawn-from-the-relations`, `etp.arch.matrix-is-edited-where-it-is-drawn` |
| A point cloud; a reflectance image | not built | none | Preview | `etp.model3d.point-cloud-viewer`, `etp.model3d.rti-relight-viewer` |
| How often each model's names were right | function built, no route | none | Models window | #7758 (`kg/kg-confidence-and-provenance.md`, section K) |
| A 3D model; a find and its context; a library record | not built | none | Preview; entity page; File › Import | `etp.model3d.viewer`, `etp.arch.seen-in-the-app`, `etp.lib.seen-in-the-app` |
| Rebuild the graph; time periods on statements | built | none | Knowledge menu | `etp.screen.rebuild-graph-is-a-command`, `etp.screen.time-period-stamp-is-retired` (R17); `search.doors.routes-nobody-calls-are-wired-or-gone` (#2571) |

Two tags in `kg/kg-tables.md` are out of date by the audit: `EntitySplitSheet` and `WikidataEnrichmentSheet` are
presented from the Entities table today (`Views/Library/ViewModes/Table/EntitiesLibraryContent.swift`). That
spec's lane corrects them; nothing here re-specifies split or the enrich sheet.

#### Behaviours: screens

- `etp.screen.every-capability-has-a-screen` — **[GAP]** (#7820, #7758) every row of the table above has a screen
  a person can reach, and the guard of #7820 (a script #7820 writes, named there)
  holds it: a route under the entity, statement, knowledge-graph, rights and place families is called by Swift
  code a view reaches, or is marked internal, or sits in the shrink-only baseline seeded from the audit. This
  line is met when that baseline has no row from those families; the rows whose owner is another spec (names
  across scripts, the interpretive frameworks) leave the baseline by that spec's steps, and this line waits for
  them. *Test:* the guard's own self-test;
  EntitiesScreensReachabilityTests.swift (each home opens from the app's entry points).
- `etp.screen.written-views-are-mounted` — **[GAP]** (#7819, #4828) the entity views that are written and that
  nothing opens are mounted in their homes or deleted, each by a decision recorded on #4828: `EntityDetailView`
  with `EntityNotesSection` and `EntitySourceGroupsView` (the entity page, in the Reader), `EntityKindChartView`
  (a summary above the Entities table grouped by kind), `EntityDigestView`, `EntityKindBlock`. A view that is
  mounted reads through the generated client. `SpeakerComparisonView` and `SpeakerGroupView` are mounted by
  `etp.screen.statements-by-speaker`, and `HeuristicReviewSheet`'s content by
  `etp.screen.suggested-shows-what-is-built`. *Test:* EntitiesScreensReachabilityTests.swift.
- `etp.screen.statement-kinds-and-certainty` — **[GAP]** (#7819, #7380) the project's list of statement kinds and
  its list of certainty levels are read and edited (add, rename, retire) as two more groups of the Entities
  table grouped by kind, under "Your types", by the commands and rules of `ontology.edit.types-in-the-table`;
  the routes exist (`/api/registries/claim-kinds` and `/api/registries/epistemic-statuses`) and the app calls none. *Use:* a
  project that distinguishes "sworn testimony" from "hearsay" can say so and count by it. *RDF:* each list a
  `skos:ConceptScheme`. *Test:* OntologyTableEditTests.swift.
- `etp.screen.fact-cross-check` — **[GAP]** (#7819) a statement's row and the Inspector show how many independent
  sources back it and which rest on one, opening those sources; the entity's page has the same count per fact and
  a Recount command; the routes exist (`routes/kg/triangulation.py`,
  fichero-server/tests/unit/kg/test_triangulation.py). Independence is the engine's stated rule, shown in the
  help of the column. *Use:* which facts of a life rest on a single witness. *RDF:* the count is derived and not
  exported; the statements and their sources are. *Test:* FactCrossCheckTests.swift.
- `etp.screen.statement-links` — **[GAP]** (#7819, #4828) the Inspector lists a statement's links to other
  statements (supports, contradicts, the same event), each opening the other statement, with Edit and Remove as
  audited, undoable actions; the routes exist (`routes/claim/links.py`). *RDF:* a link is a statement about two
  statements, with its type as the predicate. *Test:* StatementLinksInspectorTests.swift.
- `etp.screen.curation-rules-list` — **[GAP]** (#7819, #4828) Settings › Knowledge lists the standing rules that
  bulk decisions made ("always hide this name"), each with who made it and when, and Delete with undo; the routes
  exist (`routes/kg/curation_rules.py`: eight, of which the app reaches the two batch ones). *Use:* a rule made by mistake six months ago can be found and removed.
  *Test:* CurationRulesListTests.swift.
- `etp.screen.entity-browsing-aids` — **[GAP]** (#7819, #5032) the Entities table has a Mentions column that
  sorts (the most-named first), and the Inspector of an entity lists the documents it is in and what it is named
  beside, each opening; the routes exist (`GET /api/entities/top`, `/{id}/documents`, `/{id}/co-occurrence`).
  *Test:* EntityBrowsingAidsTests.swift.
- `etp.screen.whole-project-graph` — **[GAP]** (#7819, #5551; ruled R17) the graph view has a scope of "the whole
  project", opening the page that exists (`GET /view/kg/global`, whose address `DocumentKGWebPane+Route.swift`
  already builds), with the kinds control and the limits of `kg.query.walks-are-bounded`; a project too large to
  draw whole says so and offers the most-connected part. a11y: `kg.graph.scope.project`. *Test:*
  WholeProjectGraphScopeTests.swift.
- `etp.screen.rebuild-graph-is-a-command` — **[GAP]** (#7819, #2571; ruled R17) Knowledge › Rebuild Graph runs
  the rebuild that exists as a job in Activity with progress and Stop, says when it last ran, and is offered
  where a derived store says it is stale. *Test:* RebuildGraphCommandTests.swift.
- `etp.screen.time-period-stamp-is-retired` — **[GAP]** (#7819; ruled R17) the route that stamps statements with
  a time period, which gives no reason for the period it writes, is removed once
  `kg.predict.date-interval-shown-with-reasons` (`kg/kg-predictions.md` Step 3.3, #7374) has landed; stamps
  already written are kept and marked as made by the old stamp; its tests are replaced by that step's, none
  deleted before then. *Test:* test_time_period_stamp_is_gone.py.
- `etp.screen.strands-are-added-and-renamed` — **[GAP]** (#7819; ruled R31) the Entities table grouped by kind
  has a group "Strands" under Your types, where a strand is added (its name, its question, its kinds of event,
  the role it follows, whether silence is a gap), renamed, reordered and retired by the commands and rules of
  `ontology.edit.types-in-the-table`; the life page has a strand menu that shows and hides strands and a row
  "Add a Strand…" that opens the same sheet. Empty: the four seeded strands are listed. a11y:
  `kg.strands.add`, `kg.strands.row.<id>`, `kg.life.strand-menu`. *Use:* a researcher with a question of their
  own makes it a line on every thing's life in one step. *Test:* StrandsEditTests.swift.
- `etp.screen.statement-unmerge-and-bulk-duplicates` — **[GAP]** (#7819, #4828; #1689 was closed with the unmerge
  screen unbuilt, `ClaimStore.swift` says so) a merged statement has Unmerge in the Inspector and the tables,
  restoring both as they were; Knowledge › Find Duplicates… lists likely duplicate names and likely duplicate
  statements as proposals with their evidence, decided one at a time or together, each merge undoable. The
  routes exist (`POST /api/kg/claims/unmerge`, `/api/kg/claims/dedupe`, `/api/kg/entity-curation/dedupe`); the
  merge itself is `kg/kg-tables.md`'s. *Test:* StatementUnmergeTests.swift, FindDuplicatesTests.swift.
- `etp.screen.suggested-shows-what-is-built` — **[GAP]** (#7819, #4759; ruled R39) the Inspector of a selected
  entity has a Suggested section that lists the suggestions Fichero Server already makes (the routes the
  unmounted `HeuristicReviewSheet` was written for): each row says what is suggested, why, and that it is a
  suggestion and not a statement, with Accept, Reject and Cannot Tell as audited, undoable actions; nothing
  suggested is drawn, counted or exported as a fact. Empty: "Nothing suggested for this yet." It is the section
  `kg.predict.inspector-suggested-section` describes, built first on what exists; when the predictor of
  `kg/kg-predictions.md` lands (#7365 to #7369) it replaces what feeds the section and adds its measured band in
  words, and the screen does not change. a11y: `inspector.suggested`, `inspector.suggested.row.<id>`. *Use:*
  Alpha 1 shows a historian that Fichero proposes and they decide. *Test:* SuggestedSectionTests.swift.
- `etp.screen.inclusion-in-a-projects-graph` — **[GAP]** (#7819, #4828; ruled R37) a document, a name or a
  statement can be marked as in or out of a project's graph from the context menu of the tables and from the
  Inspector (Include in Graph, Leave Out of Graph), as an audited, undoable action on the routes that exist
  (`POST` and `GET /api/kg/inclusion`); a column "In graph" shows and filters it, and the Inspector says which
  projects include the item. Leaving a thing out of the graph does not delete it, hide it from search or change
  its rights. *Use:* a historian keeps a doubtful register out of the network without losing its names. *Test:*
  InclusionInGraphTests.swift.
- `etp.screen.comments-on-names-and-statements` — **[GAP]** (#7819, #4828; ruled R37) the Inspector of a name
  and of a statement has a Comments section: the thread that exists is read (`GET /api/kg/comments`), oldest
  first, a reply under what it answers, and a person with the editor's role adds a comment or a reply as an
  audited action. A comment is talk between the project's people about the record; it is not a note of the
  historian's (`kg/kg-entity-inspector.md`) and not an interpretation (`kg/hermeneutic-layer.md`), and it is
  never exported with the graph unless the export asks for comments. Nothing is listed on an item the reader
  may not see. Empty: "No comments yet." a11y: `inspector.comments`, `inspector.comments.add`. *Use:* two
  people working on one archive settle whether two Juan Pérez are one, where the question arose. *Test:*
  test_kg_comments_write.py, CommentsInspectorTests.swift.
- `etp.screen.statements-by-speaker` — **[GAP]** (#7819, #4828; ruled R37) the statements table has Group by
  Speaker, which gathers statements under who says them in the source (a witness, a notary, a narrator), and an
  entity's page has Compare Speakers, which sets what two speakers say about it side by side, each statement
  with its page; the two written views (`SpeakerGroupView`, `SpeakerComparisonView`) are mounted for these and
  read through the generated client. A statement whose source names no speaker is under "No speaker named" and
  counted. *Use:* in a lawsuit, what each witness says about the image, side by side. *RDF:* the speaker is the
  statement's `fichero:statedBySpeaker`, an entity; who says so in the *project* is the act of stating. *Test:*
  StatementsBySpeakerTests.swift.
- `etp.screen.second-sparql-door-is-a-documented-alias` — **[GAP]** (#7819, #7549; ruled R37) the older SPARQL
  route (`POST /api/kg/sparql`) is kept as an alias of the query route for scripts written against it: it is
  marked as an alias in the API reference and in the guard's list, it passes the same request check (updates
  and `SERVICE` refused), the same gate and the same limits, and a test asks both doors the same queries and
  gets the same answers and the same refusals. Settings › Knowledge shows the endpoint's two addresses and says
  who may call them (R27). The app's console goes on using the query route. *Test:*
  test_sparql_alias_is_the_same_door.py.

### Problems in the current plan

Each is a contradiction or a gap found while putting the specs together, or by the independent review of
2026-12-15, with why it matters and the fix. Each says whether it is ruled or is still a question at the end.

1. **Three statements of when the knowledge graph is built.** the retired roadmap data's phase list put every knowledge
   milestone after 1.0; its own summary of 1.0 said the knowledge graph ships as a Beta in 1.0; #7819 rules it is
   worked on now, for Alpha. *Fixed and ruled (R1, R22):* the retired roadmap data has a phase `knowledge` beside the Alpha
   phases with two lanes, and the retired build order says tier 6 is worked beside tiers 1 to 5. **Still
   contradicting:** the retired master plan of 2026-11-28 says the knowledge graph is "after 1.0, from June" and
   "explicitly not in 1.0", and that Alpha 1 "stays on 20 December". This pass adds a dated pointer at its head;
   the plan's own text is the manager's to revise. the retired roadmap data's `rotate:` listed two knowledge lanes from
   when they had one rotating slot; *done (R38):* they leave it, having two lanes of their own.
2. **One list of kinds is built by four steps in four specs.** `kg/people-and-lives.md` Step 1.2 (#7002) builds
   the closed list with five kinds; its Step 6.1 (not filed) adds the other six and makes kind a set;
   `../source/structured-data.md` Step 2.1 adds things and works as kinds; `kg/ontological-layer.md` Step 1.1
   (#7377) serves the lists. *Ruled (R2):* the list of eleven is built as a set once, by #7002 joined with the
   kinds half of Step 6.1; the child specs carry a dated note saying so.
3. **"No project adds a kind" against what is built.** The engine lets a project add an entity type
   (`LibraryEntityType`), the Find Names step uses it, and `../source/processing-model.md` Step 3.2 says the
   kinds of names are the project's entity types. *Already ruled, and cited here instead of proposed:*
   `ontology.today.type-list-and-project-types` says the per-project entity types of today become the historian's
   types (categories), and R2 confirms it. **What no step said:** who moves the stored values. This spec says the
   stored spellings (`location`, `organization`) do not change, only the label and the added class ("Data model
   as RDF", "What does not change"), and `kg/ontological-layer.md` Step 1.1 moves a project's own types into its
   category tree as one audited, undoable migration.
4. **A thing has no rights of its own.** A rights record attaches to a project, a source or a segment. A sacred
   object named on an unrestricted page cannot be restricted, and its card, life and chain would be exported.
   *Fixed:* `etp.rights.on-an-entity`, `etp.rights.a-statement-follows-its-evidence-and-its-entities`.
5. **"Fichero keeps no list of what was exported" against "audited".** *Ruled (R3):* one audit row per export and
   per publish, with counts and no content; the ruling of 2026-09-19 is reversed for exports.
6. **"Everything speaks SPARQL" against the size of the graph.** The first draft said the query route builds the
   graph on every query. That was wrong: it is cached per project by the key the network graph uses (#992). What
   is true is narrower: any write rebuilds the whole graph, nothing says its age, nothing measures it at 500,000
   statements on the 8 GB M1, and the mapped graph will hold several times the triples of today's (the network
   graph built the same way took 20 seconds and 8.5 GB, #6760). *Ruled (R5):* keep the library, measure, and add
   an embedded store only if the measurement fails. `etp.ld.sparql-graph-is-kept-not-rebuilt` is retagged
   [PARTIAL] and Step 4.4 measures first.
7. **A federated query can be sent today.** The request check refuses updates and not `SERVICE`, and the query
   library dials the address named. That breaks three rulings at once: a person's record never leaves unasked,
   a viewer may not use the network, and outside look-ups are the owner's switch. *Ruled (R6) and treated as a
   bug:* `etp.ld.service-is-refused-until-asked-for` is the first step of the whole order; the gated form is
   later.
8. **The owner's order of outside sources leaves out four that are built.** *Ruled (R13):* VIAF, the Library of
   Congress, Pleiades and GeoNames are kept, after the eight.
9. **CIDOC-CRM cannot say that a statue, a river or a saint acted.** Its "carried out by" needs a human actor or
   a group, and it has no class for a spiritual being. *Ruled (R11):* the export writes the source's proposition
   (the statement), not an activity carried out by the image, and types a spiritual being with a class of
   Fichero's own under the most general CIDOC-CRM class.
10. **The authority link, and a ruling made on a wrong premise.** The first draft said an authority link "is
    written as `owl:sameAs` today" and recommended `skos:exactMatch` with `owl:sameAs` kept beside it for a
    release; the owner ruled so (R12). Both halves of the premise were wrong. No RDF export writes an authority
    link today (only Linked Places, which writes `exactMatch`), so there is nothing to keep for a release. And
    `skos:exactMatch` relates concepts: on a person, a place or a chalice it says that thing is a concept. Linked
    Art writes `la:equivalent` for every kind of record, types included (the second draft of this spec said it
    used `skos:exactMatch` for types; the review of 2026-12-15 found its context has no such term). *The intent
    of R12 stands* (a confirmed link is a match and not an identity; a proposed one is never exported). *Ruled
    (R32):* `la:equivalent`.
11. **A source can be a thing, and nothing says so.** *Ruled (R9):* `etp.life.a-source-can-be-the-thing`; this
    also answers the first open question of `kg/things-and-their-lives.md`.
12. **Wording in three child lines that the closed list contradicts.** `things.record.mentions-add-up-to-a-thing`
    speaks of kinds "beneath `thing`" (ruled R2: read "any kind but person"). `kg.card.book-copy-and-work` says "a
    thing of kind `book`", and `kg.card.kinds-reach-things-and-works` lists "animal, plant or crop" as kinds; the
    closed list has none of these (a book, an animal and a crop are categories). *Done (R38):* the two card
    lines are reworded in `kg/kg-entities-and-statements.md`; the first is read as R2 rules it.
13. **Human remains.** The ruling of 2026-12-09 makes a body kept as a relic two records, the person and the
    thing, joined by a link; so does a saint who was a historical person. Archaeology brings burials. *Ruled
    (R8):* human remains are sensitive by default; the link has a row in the mapping.
14. **Two lists nobody specified.** Statement kinds and certainty levels have eight routes, no spec line and no
    screen. *Fixed:* `etp.screen.statement-kinds-and-certainty`.
15. **The order of milestones against the dependencies of steps.** the build order (the GitHub Project's milestones; snapshot `milestones.txt`) orders whole milestones while
    their steps interleave, and the first draft's Alpha table left out steps its own rows waited on. *Fixed:* the
    Alpha order below is by step, across the child specs, with a column of what each row waits for, checked so
    that no row waits for a later one.
16. **"Graph is a part of every search" against "a mode the person switches to".** *Ruled (R20):* Graph is a
    third way of writing the one search; the two meanings of the word are kept apart in "Searching the graph".
17. **"Every mode compiles to SPARQL" against what SPARQL cannot say.** Matching by letters and by meaning,
    distance, and what may leave are not expressible. *Ruled (R21):* they compile to three functions of
    Fichero's own, marked in Show Query, and Export offers a portable query without them.
18. **The standing ruling on CIDOC-CRM and Linked Art.** #4826 was closed with "needs the maintainer's domain
    review before anyone implements", and `kg/kg-enrichment.md` says the two profiles are "deliberately not
    advertised". The first draft's mapping never cited it and had errors a practitioner would have caught (a
    statement's date put on the act of asserting it; a sale and a bequest indistinguishable; names taken from two
    versions of an extension). *Ruled (R33):* reviewed on 2026-12-15 against the published standards, with what
    changed and what could not be checked written under "Data model as RDF" and "Rights"; a human expert reviews
    before 1.0 (Step 4.13), and until then the two exports stay below the Release tier. *Corrected (R41):* no
    human expert is available, so two independent AI reviews and machine validation stand in.
19. **A label that restricts against a label that informs.** R8 makes anything a label covers sensitive by
    default; R26 says a label only informs. *Reconciled, as the owner asked:* sensitive means "asks first"; the
    table of three words under "Rights". With nobody there to ask: *ruled (R40)*, held and put on the Waiting
    for You list.
20. **"Suggested" at Alpha 1.** R22 names Suggested among Alpha 1's first screens. The Suggested section is
    `kg.predict.inspector-suggested-section` (#7369), which waits for four unbuilt steps of `kg/kg-predictions.md`
    that themselves wait for `../compute/correct-measure-distil.md`. Suggestions of an older kind are built
    (fourteen routes, with `HeuristicReviewSheet` written and not mounted), and that spec's Step 2.2 removes the
    old sheet. *Ruled (R39):* Alpha 1 shows the suggestions that are built (`etp.screen.suggested-shows-what-is-built`,
    Step 1.14, Alpha row 25); the predictor replaces what feeds the section later (rows 89 and 90), and that
    spec's Step 2.2 then removes the old sheet's file, whose content the section already shows.
21. **A child's build order names a step that moved.** `kg/people-and-lives.md` Step 1.1 waits for
    `kg.one.mention-is-the-link` "(`kg/kg-entities-and-statements.md` Step 1.3)"; that line is in Step 1.5 there.
    *Fixed here:* the Alpha order names Step 1.5; the child's sentence is corrected in this pass.
22. **The platform does not draw three of the five new kinds of evidence.** RealityKit and Quick Look load
    USD-family files, not glTF, point clouds or RTI files. *Fixed in the design; the dependencies are approved
    (R34, R35)* and named under "New kinds of evidence".
24. **The paragraph states what a source states.** The owner's review of real output (#7822) found "En 1736,
    sanó a un niño enfermo" said of an image as fact, no source named anywhere, and sources that disagree
    flattened. `kg/kg-paragraph-realisation.md` already has the lines (doubt as attribution, disputes in one
    sentence, the name once) in steps not yet built, and R11 already rules that agency which is not a person's
    is the source's proposition. *Placed:* Alpha row 26, before the acceptance of Alpha 1.
25. **Four built things had no home.** *Ruled (R37) and placed:* Steps 1.10 to 1.13.
23. **Three strands, and a fourth the owner named.** `things.chain.three-strands` fixes owner, keeper and place;
    the owner's own list is ownership, custody and location, and use, and the owner asked that the list be open.
    *Ruled (R31):* four seeded, any number added; the child's line is unchanged and is the first three.
26. **A triple cannot hold what a source says, and the plan was built on triples.** #7823 asked for "one triple
    per clause" with "other adverbials into qualifiers"; the statement has no place for a role or a second
    participant, while `kg.card.transaction-is-an-event-with-roles` (Alpha row 53) says a sale is an event with
    roles. The extractor and its gold set would have been built to a shape the plan replaces. *Fixed (R43):*
    the shape is written first (Step 11.1) and everything else in rows 22.1 to 22.81 is built to it.
27. **Four homes for "who says so", and none used.** The record has `speaker_*`, `attribution_chain`,
    `claim_speaker` and `scribe_name`; the extractor folded reported, hedged and speculated into "tentative",
    and the paragraph read "tentative" as doubt ("apparently"), which hides the speaker. *Fixed:*
    `etp.statement.who-says-so-is-a-named-field`, `etp.statement.modality-is-its-own-value`.
28. **A person's confirmation turned attribution off.** Rule 2 of the paragraph's doubt table said a confirmed
    statement is "said plainly"; a historian confirming that the book of miracles says the image healed a
    child was made to assert the miracle. Two sources agreeing did the same. *Fixed:*
    `etp.para.attributed-by-default-and-on-confirmation`; the child's line stands (no hedge) and its table
    carries a dated note.
29. **A denial in the source was read as a rejection by a person, and vanished;** and the parser tier dropped
    the "no", asserting the opposite of the page. *Fixed:* `etp.statement.a-denial-is-kept-and-is-not-a-rejection`,
    `etp.extract.grounding-is-a-verbatim-slice-with-offsets`.
30. **The grounding gate was not a grounding gate, and the date gate dropped dates written in words.** The
    first accepted a statement when two thirds of its words occurred anywhere on the page; the second kept a
    date only if its four-digit year stood on the page in digits. The code cited "#4666" as the grounding
    contract; that issue is about panes. *Fixed:* Steps 11.3 and 11.4.
31. **Translation was specified twice, differently** (#7825's cache by paragraph against #7162's record on the
    statement). *Fixed:* `etp.lang.one-design-for-translation`; #7825 is the label, the gloss and the Reader's
    toggle, on #7162's design.
32. **Three of the four issues were in no row of the order,** so Alpha 1 would have shipped the paragraph the
    owner had just rejected over the triples the owner had just rejected. *Fixed:* rows 22.1 to 22.81.
33. **The first answer to the review was rules for each genre; the owner ruled against it.** The review
    proposed formulae for each kind of document as the free tier. *Ruled (R43):* no; a model extracts, a
    model reviews, genres are guidance on an open list, and code checks only what is true of every source.
    The parser tier and its three formula patterns that ship are kept as an optional proposer and are not
    grown.
34. **"Deterministic, on Grammatical Framework" against "statements keep their source's words".** A resource
    grammar earns its cost by inflecting words it knows; a statement's words are quoted, so what is left to
    generate is list joining, date phrases and a few prepositions, which published locale data gives for every
    language. *Ruled (R45):* CLDR is the base; Grammatical Framework is a measured spike (Step 11.24), adopted
    for a language only where the bake-off shows it helps.
35. **A rule was given both "happened twice" and "the sources disagree" to tell apart.** The same subject, verb
    and object at two dates is a repeat for a sale and a disagreement for a birth, and nothing wrote a
    `contradicts` link but a person and the predictor. *Fixed:* `etp.extract.once-only-events-that-disagree-are-proposed`;
    the paragraph never says "twice".
36. **Nothing checked for living people before a page went to a model,** though R30 forbids sending them.
    *Fixed:* Step 11.6, which the extraction, the review and the translation all wait for.

### Consolidation

One rule decided each case: **fold** a spec when it is short, has no milestone on GitHub and no filed steps, and
its lines sit wholly inside this picture; **keep** it as a child when it has a milestone, filed step issues or
tests that cite its ids, because moving those ids would break the issues and tests that point at them and would
make this file too long to build from. A kept child gains a line in its header naming this umbrella. No line was
dropped and no id was changed.

| Spec | Decision | Why |
|---|---|---|
| `kg/project-gazetteer-and-names.md` | **folded in**; the file is a pointer | 99 lines, 8 behaviours, no milestone on GitHub, no step; every line overlapped `../source/maps-and-georeference.md` or `kg/kg-enrichment.md` and is now stated once, here, with the same ids |
| `kg/ontological-layer.md` | kept; **the canonical taxonomy** | the owner's ruling of 2026-12-13 makes it the one place; steps #7377 to #7380 are filed |
| `kg/things-and-their-lives.md` | kept as a child | milestone and steps #7381 to #7384 filed; its ids are cited by five specs |
| `kg/people-and-lives.md` | kept as a child | 18 filed steps; the machinery every other life uses |
| `../source/attributes-and-prototypes.md` (section 8), `../source/structured-data.md` (Stage 2) | kept as children | they own the card and the category trees; the planned `entity-taxonomy` milestone was a selection of their steps and is replaced by this spec's Alpha order |
| `kg/kg-entities-and-statements.md`, `kg/kg-entity-inspector.md`, `kg/kg-tables.md`, `kg/kg-rendering.md`, `kg/kg-readable-representation.md`, `kg/kg-paragraph-realisation.md`, `kg/kg-confidence-and-provenance.md`, `kg/kg-predictions.md`, `kg/reconstruct-the-record.md`, `kg/hermeneutic-layer.md`, `kg/review-names-and-statements.md`, `kg/kg-interactions.md` | kept as children | each owns one job (names and statements, the Inspector, the tables, drawing, the paragraph, confidence, suggestions, the check set, the historian's readings) with its own milestone, tests and issues |
| `kg/kg-store-and-query.md` | kept as a child | owns the store and the SPARQL operation (section G); this spec adds what the graph says |
| `kg/kg-enrichment.md` | kept as a child | owns look-ups and RDF and JSON-LD in and out; this spec adds the one interface and the owner's order |
| `../explore/place.md`, `../source/maps-and-georeference.md` | kept as children | own the maps a historian reads and the georeferencing data model |
| `../explore/concepts-and-terms.md` | kept as a child | words and concepts are not entities; it shares only the life of a word |
| `../source/undeciphered-scripts.md` | kept; not a child | it asked first for 3D scans and RTI sets as sources (`decipher.source.3d-and-rti`, #5366); that line stays there and stands on the source kinds this spec defines (R15) |
| `../source/languages-scripts-signs.md` | kept; not a child | owns names across scripts; named in "Screens for everything" so the six built routes have an owner |
| `../ui/search.md` | kept; not a child | owns the search field, its kinds and its tokens; this spec adds the rows, tokens and questions the entity picture needs |
| `../source/source-model.md`, `../source/iiif.md`, `../source/catalogue-export.md` | kept; not children | this spec uses them (a source kind, IIIF, the workbook) and changes nothing in them |
| `../source/rights-and-access.md` | kept as a child | owns the rights record and its enforcement, built in part on the engine side; this spec adds entities, statements, the vocabularies, the Hub connection, sensitivity, the one gate, the audit and the screens |
| `../export/open-standards-profile.md`, `../export/public-site.md`, `../export/exporter.md` | kept; not children | own the bundle, the site and the record stream; this spec's exports are layers of that bundle |

#### Where each old line went

Every line of the folded spec, and every removal. "Same id" means the line is in this file under the id it had.

| Old line (`kg/project-gazetteer-and-names.md`) | Now | Note |
|---|---|---|
| `gazetteer.one-per-project` | same id, "Places" | adds: it is a view of the Entities table, never a second list; adds its RDF |
| `names.one-per-project` | same id, "Places" | unchanged |
| `names.preferred-form-rule` | same id, "Places" | unchanged |
| `gazetteer.links-proposed-confirmed` | same id, "Places" | kept; says which built lines of `../source/maps-and-georeference.md` it rests on; adds "met when the same holds for people and bodies and a person can do it in the app", and that a proposed link is never exported |
| `gazetteer.enrichment-kept-apart` | same id, "Places" | kept; says the layer is `kg.enrich.imported-vs-extracted-layers` |
| `names.merge-is-a-proposal` | same id, "Places" | kept; says the machinery is `people.record.*`; adds "met when the two lists offer it" |
| `gazetteer.quality-shown` | same id, "Places" | unchanged |
| `gazetteer.export` | same id, "Places" | kept, with the published site's place and name pages (restored in the second pass; the first dropped them); says Linked Places out is built on the engine side |
| its Intent, "An entry", the preferred form, links, enrichment, merges, quality | "Places", the paragraph "An entry" | moved whole; the ranking of candidates (by name, type, place and period, each with its evidence) restored in the second pass |
| its "Export" paragraph | "Places", "An entry", the sentence "Export" | moved whole |
| its Prior art (World Historical Gazetteer and Linked Places Format, Pleiades, Getty TGN, GeoNames, Wikidata, authority files for people, prosopography's rule, record-linkage practice) | "Places", "Practice carried from the folded spec"; the table of sources under "Linked data" | moved; the three descriptions restored in the second pass |
| its references to `kg/kg-tables.md` (merge), `kg/kg-readable-representation.md` (resolution), `EvidentialPlace` and the master plan's section 16, item 4 | "Places", "Practice carried from the folded spec" | restored in the second pass |
| its test matrix's fixtures (the archive and the 1740 sale records, variant spellings, Wikidata and World Historical Gazetteer matches) | "Places", "Practice carried from the folded spec"; Steps 5.1 to 5.3 | restored in the second pass |
| its open question 1 (which authorities by default, "others added per project"; ruled by the manager 2026-11-30) | "Places", "An entry"; R13 | carried, with the owner's order of 2026-12-15 |
| its open question 2 (links proposed as a recipe step, throttled; ruled by the manager) | "Places", "An entry"; R18 | carried as ruled |
| its open question 3 (the living withheld on a public site; ruled by the manager) | "Places", "An entry"; R18 | carried as ruled; `site.living-withheld` |
| **Removed as duplicates** | none | no line of any spec was removed |
| **Removed as obsolete** | none | what looked superseded was a question, now ruled or still asked below |

Lines of child specs are not in this table because none moved: each is where it was, under its id.

#### Behaviours: colonial records, place names (cited from section M of `kg-entities-and-statements.md`)

The full behaviour, its found counts and its test are in section M of `kg/kg-entities-and-statements.md`; the line
here names the same identifier and does not restate it.

- `etp.colonial.place-variants-merge-by-review` — **[GAP]** (#8362) a place or a hacienda has one entity, its
  spellings and abbreviations stored on its names with language and source, and a reviewed pass proposes the merge
  groups, each with its evidence line from the page. Full: `kg.review.variant-names-merge-by-a-reviewed-pass`. *Test
  (to write):* test_variant_merge_pass.py.

## Knowledge Graph — names, statements, review and the graph — Design Spec (#6283, #6280, #5380)

> Manual: TBD — a section, "Names and statements", telling a researcher how the people, places
> and institutions of a folder are found, how to confirm, reject or merge them, how the folder's
> catalogue entry and the authority sheets come from them, and how the statements and the
> graph views read.
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-10-29), written from the review in
> `agent-work/status/briefs/kg-review-2026-10-29.md` and the test-box data. This is the OVERVIEW of the
> knowledge graph: what it is for, how names and statements are made, reviewed, joined to the
> catalogue and shown. The detail specs stand and are cited, never restated: `kg-tables.md` (the
> Entities and Claims tables, CRUD, rules that survive re-import), `kg-entity-inspector.md` (one
> entity in the Inspector), `kg-readable-representation.md` (the paragraph), `kg-enrichment.md`
> (authorities, RDF), `kg-store-and-query.md` (how the two tables are kept and asked at scale),
> `project-gazetteer-and-names.md` (the authority lists, whose behaviours this
> spec schedules), `kg-confidence-and-provenance.md` (how sure each name, merge, statement, date,
> place and authority link is, who made it, how figures combine, what a threshold may do, and
> the search), `kg-interactions.md`, `hermeneutic-layer.md`, `../explore/networks.md`,
> `../explore/time.md`, `../explore/place.md`, `../source/cataloguing.md` and the names and
> statements steps in `../source/models-chains-and-projects.md`.
> **Revised 2026-11-20:** section J and Stage 8 added (the training set, the scorers and the trainers for the names,
> statements and linking models, read against the code, with a first measurement on a Mac). On 2026-11-21 both moved to
> `kg-confidence-and-provenance.md` (section K and Stage 8).
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired ·
> **[GAP]** intended, never built · **[BROKEN]** code contradicts the line.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

### Intent (the design)

A box of court files names a few hundred people, a few dozen places and a handful of offices
and institutions. The knowledge graph is where those names live once, with every form the pages
use, what each page says about them, and a person's word on each. It exists to feed four things,
in this order: the **catalogue** (each folder's people, places and institutions, and one
authority sheet per name), **writing** (a paragraph or a note that cites its statements),
**timelines and maps** (dated and placed statements), and the **research view** (what connects
two names, and on what evidence).

So the unit of work is the **folder**, not the library: a names step runs on a folder's pages
with a model whose cost is shown first and never runs twice on the same page and model; the
folder's names come back as a short reviewable list, with proposals to join the ones that are
one person written three ways; a person confirms, rejects or merges, and that decision is
remembered through every later import; the confirmed names become the folder's attributes and
the catalogue reads them; a statement is a claim one of those names makes or is the object of,
resting on its line, with its date and place as values, never as subjects. Graph views stand on
reviewed names and on edges whose rule is stated.

**One source of truth.** A name, a place, an institution, a statement and the link between a name
and a page each live in ONE record, and every view reads it: the Inspector, the Entities and
Claims panes, the knowledge lenses and graph views, the folder's catalogue lists, the authority
sheets, the Excel and RDF exports, the prompts' known-names list. Section G names the record for
each fact, the copies that hold it twice today, and the migration that retires each copy. No new
store is added: the `KnowledgeEntity` and `KnowledgeClaim` tables and the segment-anchored mention
are the records; everything else is derived from them or goes.

Lives in: the engine's `workflows/tools/extract_entities_only.py`, `extract_svo_only.py`,
`_entity_writer.py`, `knowledge/svo_quality.py`, `knowledge/dedupe.py`, `api/routes/kg/*`,
`api/routes/entity/*`, `api/routes/claim/*`, `recipes/catalogue_step.py`; the app's Entities and
Claims panes, the Inspector's Entities tab and entity arm, the Reader's knowledge lenses, and the
native graph, timeline and map views.

### Prior art (what we adopt)

- **The factoid model** (Prosopography of the Byzantine World, PASE): a factoid is one source's
  assertion about a person, kept apart from the person; every statement here is a factoid with
  its page and span. Adopted as is.
- **Record linkage practice** (Fellegi–Sunter, Splink, the Dutch and Norwegian census linking
  projects): candidate pairs from blocking keys, scored, decided by a person, decisions kept as
  labels. Adopted: proposals, never automatic merges; the rejected label trains the matcher.
- **Authority control** (VIAF, Wikidata, GeoNames, World Historical Gazetteer, Linked Places):
  a project's own list first, links proposed and confirmed (`project-gazetteer-and-names.md`).
- **Archival description** (ISAD(G) access points; EAD `controlaccess`): a folder's people,
  places and corporate bodies are its access points. Adopted: the folder's confirmed names ARE
  its access points; there is no second list.
- **Named-entity evaluation** (CoNLL exact-span F1; relation extraction precision and recall):
  the measure the bake-off uses before a model or prompt is adopted.
- **Network analysis for historians** (Six Degrees of Francis Bacon; nodegoat; Gephi): an edge
  made by a named rule, with its evidence, as of a date, confidence as a control. Adopted from
  `../explore/networks.md`.
- Deliberately not adopted: automatic merging on embedding similarity (what produced 1,493
  pending pairs in the test box); an LLM writing prose from the graph (`kg.read.no-llm`); a second
  model-written list of names beside the graph (the catalogue's access points today).

### Words

Which step of a recipe makes a mention, a date, a link or a statement, what each rests on, and how the kinds Set Up
offers meet an entity's kinds is `../source/processing-model.md`, section D. The entity taxonomy (kinds, categories, what is
not an entity, and the folding of concept, citation and other) is defined in one place, `ontological-layer.md`, "The
entity taxonomy, in one place"; mention, statement and proposal are defined here.

- **Name** (entity): a person, place, organisation or event the pages name, with one preferred
  form and every form as written (`names`, `aliases`). Its kinds are `ontological-layer.md`'s; a **date** is a value
  on a statement or a page, never an entity.
- **Mention**: one form on one stretch of one page's reading (anchored to the line, #5488).
- **Statement** (claim): subject, verb, object, each copied from the page, resting on its line,
  with a date and a place as values where the page gives them, and who made it.
- **Proposal**: a name, statement, merge or link a model or rule made; it stays a proposal until
  a person decides. **Decision**: verified, rejected, or merged, by a person, remembered.
- **Original**: a name's form or a statement's subject, verb and object in the language the page
  writes them. It is the record. **Translation**: the same in the project's or collection's
  target, derived from the original, with its producer and date (section K).
- **Lens**: a scoped review list (a folder's people; a folder's places; one name's statements).

### Behaviors

#### A. Extraction: which model, versioned, costed, never twice

- `kg.names.one-canonical-set` — **[PARTIAL]** (#6283, #6285; owner ruling 2026-10-29) a name
  may come from the tagger (spaCy, where it is good enough), from the model a person chose (such
  as Sonnet), or from a person; whatever made it, it is a PROPOSAL until it is resolved into the
  project's one canonical set of names by accept, merge or reject. There is one set: a superseded
  proposal (a draft name the model step or a person has since resolved on the same page) is
  resolved into its canonical entity or removed, never kept as parallel data; a tagger's draft
  never counts as done for a chosen model step; and a person's decision on any row stays
  whatever runs later. Built: the step, the import draft, `entity.take_back_run`, the merge and
  reject paths. Not built: the draft told apart from a canonical name by the done-check and the
  tables; its resolution when the model step writes the same page; the "no drafts left lying
  around" check (a names step ends with every proposal on its pages resolved or listed as to
  review).
- `kg.names.prompt-is-versioned` — **[GAP]** (#6278) the names prompt and the statements prompt
  are entries in the prompt registry (`llm/prompts.py`), with a version; a shipped version is
  never edited in place; every entity and claim a run writes records the prompt id and version
  beside provider, model and run in its attribution.
- `kg.names.never-twice` — **[GAP]** (#6127, #6278) a names or statements step never runs again
  on the same page with the same model and prompt version; the start plan counts such a page as
  done and says so, and a person who wants a rerun chooses a different model or version, or
  takes the earlier run back first.
- `kg.names.cost-shown-first` — **[PARTIAL]** (#6168) the step shows, before Start, the model,
  the pages it will read, and the estimated cost, as the reading step does; the Statements and
  Names paths pages offer the same local-or-cloud chooser as every model stage. Built: the
  plan's cost line; not built: the chooser on the two pages.
- `kg.names.types` — **[PARTIAL]** (#5546) the step asks for people, places, organisations and
  institutions (offices, courts, notaries, companies and parishes are organisations), and
  events; a date is returned as a value with the stretch it came from, never as a name; money
  and offices as typed values are the later work #5546 names. Built: the five sections, the
  date gate; not built: institution as a stated subtype, money.
- `kg.names.tagger-is-a-seed` — **[GAP]** (#5536, #5545; owner ruling 2026-10-29) the bundled
  Spanish tagger is assessed on the project's check set before it is offered as a names source;
  on the test box it is not good enough (the review, section 4.1: offices as people, given names as
  places, cut surnames, a hundred names a page), so by default it runs only as a free seed whose
  names are proposals into the canonical set and never the catalogue's names by themselves; a
  project where it measures well on the check set may choose it as the step's source; a tagger
  fine-tuned on the project's confirmed names (#5536) is measured the same way.
- Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section H: `kg.names.gate` (id kept; Step 2.1, #6768).
- `kg.names.says-who-made-it` — **[PARTIAL]** (#4869, #4868) every entity and claim names its
  maker in its attribution chain: a run (provider, model, prompt version, run id, time), the
  import draft (the tagger and pipeline, marked as draft), or a person (account and time); a
  machine row never defaults to `human` in `created_by`. Built for entities a run writes
  (`kg.entity.says-who-made-it` in `kg-tables.md`); not built: the draft's provider and model
  on the entity's entry, the claim's `created_by`.
- `kg.names.measured` — **[GAP]** (#5545, #5536) a project keeps a check set (about ten
  corrected pages with their names and statements confirmed) and the bake-off reports precision
  and recall for names, by type, and for statements, for each candidate model and prompt
  version, before one is adopted; the figures are shown on the step card and kept with the run.
  A project's confirmed names are the training set #5536 names.
- `kg.names.known-names-given` — **[GAP]** (#5725) the names and statements prompts for a
  folder are given the project's confirmed names and places (the authority list, section D),
  so a spelling already decided is written in that form and a new form is proposed as a form
  of the known name, not a new entity.

#### B. Resolution and merge: proposals, per folder, never automatic

- `kg.resolve.exact-and-alias-only-at-write` — **[OK]** (#5409) a run adds a name to an
  existing entity only when it is the same name once case, accents, punctuation and spacing
  are set aside, or already one of that entity's forms; every merely similar name is a new
  entity (`kg.entity.models-propose-merges` in `kg-tables.md`). *Test:*
  `fichero-server/tests/unit/kg/test_models_propose_merges_to_spec.py`.
- `kg.resolve.no-write-time-embedding-pairs` — **[BROKEN]** (#6280, #4842) the writer no
  longer queues an embedding-cosine or `SequenceMatcher` pair for every new name: the test box holds
  1,493 pending pairs for 2,885 names, most of them two people of one surname or two events
  of one kind, and nobody can review that. The writer keeps the exact and alias matches; the
  similar-name pairs it queued are withdrawn by the system (never marked rejected); proposals
  come from the folder pass below. Not built: still so on 2026-11-20 (ten pages of the tagger
  queued 9 `similar_name` pairs for 123 names, scores 0.80 to 0.89).
- `kg.resolve.folder-pass` — **[GAP]** (#6280, #5107) after a names step on a folder (and on
  demand for any folder or box) a resolution pass over that scope proposes GROUPS of names that
  are likely one person, place or organisation, by evidence in this order: the same name
  written differently (`dedupe.spelling_key`: old spellings, marked abbreviations, titles), a
  shared surname with a given-name form of the same name (a short form, a double name with one
  part), and co-presence in the same folder as a tie-breaker; a group names its evidence and
  what accepting it joins (pages and statements). The rules are the only source of proposals:
  embedding similarity never proposes a merge (owner, 2026-10-29), and every pair the rules find
  is proposed, with no budget, ranked by how much it joins. A given-name gender variant or a
  father-and-son pair with the same surname is never one person: it is shown as "same family"
  for the person to decide (`_terminal_surname_diverges`).
- `kg.resolve.unmistakable-auto-merge` — **[GAP]** (#6280, #4842; owner ruling 2026-10-29) **WITHDRAWN 2026-12-22 (#8479) by `graph.identity.spelling-never-joins` in `kg/generic-graph.md`: spelling alone joins nothing, even in one folder; the text below is kept as history.** a
  merge happens by itself only when it is unmistakable, and the spec says what that is: two
  names of the SAME type whose forms are identical once case, accents, punctuation, spacing and
  the MARKED abbreviations of `dedupe.spelling_key` are set aside (a point or a raised letter, a
  contraction that is no word), AND that are named in the same folder (one of them on a page of
  the folder the other is named in). Nothing else merges by itself: not a title set aside, not a
  shared surname, not an embedding neighbour, not two forms a vector or `SequenceMatcher` puts
  close. An unmistakable merge is written as a merge (audited, undoable) and listed in the
  to-review lens as "merged by rule" so a person can see it and undo it.
- `kg.resolve.unclear-is-flagged` — **[GAP]** (#6280, #5107; owner ruling 2026-10-29) anything
  short of unmistakable is FLAGGED for the owner to decide, through the existing pair queue
  (`EntityMatchCandidate`, `queue_pair`, `accept_pair`, `reject_pair`): a given-name gender
  variant with the same surname (shown as "same family"), a short or double given name, an old
  spelling that is not a marked abbreviation, a name with and without a title, the same name
  across two folders; never a vector neighbour, since embedding similarity proposes nothing
  (owner, 2026-10-29); the flag carries its method and reason, as the queue's rows already do.
- `kg.resolve.decision-remembered` — **[OK]** a person's accept is the audited merge, a
  reject is remembered and the pair is never proposed again, an absorbed name re-imported lands
  on the survivor, a split survives re-import, a delete or retype writes its rule
  (`kg-tables.md`: `kg.tables.entity-resolution-registry`, `kg.entity.variant-spellings-proposed`).
  *Tests:* `fichero-server/tests/unit/kg/test_variant_spellings_to_spec.py`,
  `fichero-server/tests/unit/workflows/test_entity_reject_survives_reimport.py`.
- `kg.resolve.person-wins` — **[GAP]** (#5416, #5072; owner ruling 2026-10-29) where a model's
  proposal and a person's decision disagree, the person's stands: a model never changes
  `curation_state`; a reviewer model for names and statements is allowed at its own trust level,
  measured on the project's check set first and turned on per project, its verdict recorded as
  the model's and never as a person's, a verified name's
  preferred form and type are never rewritten by a run, and a re-import that would contradict a
  decision writes a proposal beside it, never over it.
- `kg.resolve.merge-and-split-have-a-door` — **[GAP]** (#5110, #4828) merge, split and the
  review of proposals are reachable from the lens (section E) and the Inspector, with undo;
  the unmounted sheets are re-mounted there or retired, one path per verb.

#### C. Statements: one of the names says or is said something, on its line

- `kg.statements.subject-is-a-page-name` — **[PARTIAL]** (#8482: refused at `save_claim` and the claim create and edit routes; the statements pass is the only other writer not yet pinned) a statement's subject is one of the page's
  names, the agent of the verb, never a pronoun or a date; a dated statement with no subject
  goes to the one person or organisation named in its words; the page is read as running text
  and each statement rests on its line through the offset map
  (`source.job.find-statements.not-a-date-or-swapped`). *Tests:*
  `fichero-server/tests/unit/workflows/test_statements_dates_not_subjects.py`,
  `fichero-server/tests/unit/knowledge/test_name_quality.py`.
- `kg.statements.grounded` — **[OK]** the verb and object are spans on the page, the object
  at most 25 words, a place or date is kept only when the page states it
  (`svo_quality.claim_rejection`, `ungrounded_span`, `_date_is_on_the_page`). *Test:*
  `fichero-server/tests/unit/workflows/test_svo_write_quality.py`.
- `kg.statements.dates-are-values` — **[GAP]** (#5008, #4659, #5597; owner ruling 2026-10-29) a
  date the dates pass finds is stored as a date value on the page and on the claim it belongs to
  (`date_values`, `time_start`); a dated row with no clear actor is a page date, and there are no
  subject-less claims, never a claim whose subject slot holds the date; the timeline reads dates, the tables and the
  paragraph never show a date where a person should be; existing dated rows are converted by
  an audited, scan-first repair, never a batch rewrite. In the test box's Sonnet folder 36 of 75 claims
  are such rows. Not built: where a statement's date and place come from (its sentence, the page, the
  document or folder, inferred), their form (as written, EDTF, calendar) and why no graph view
  draws a date as a node are specified in `kg-confidence-and-provenance.md`, section H.
- `kg.dates.cleanup-is-a-model-pass` — **[GAP]** (#8359; owner ruling: every model pass proposes and a
  person accepts; no hard-coded rules decide content) a model pass, run once per claim and once per
  entity of a folder, reads the page reading that the claim or entity rests on and returns one proposal
  per date it finds, with these fields: `date` (the value, as the date form in `kg.qualifier.date-form`),
  `role` (one of `event`, `written`, `covers-period`, `lease-term`, `deposition`), `precision`,
  `source_excerpt` (the date words only, as written: never the verb phrase, a sentence, or the words
  around the date), `span` (its offsets in the segment's reading, the segment named by
  `source.extract.statements-on-segments`), and `belongs_to` (the entity or event the date is a value of).
  A proposal is stored as a row with state `proposed`; no field of a claim or entity changes until a person
  accepts that row. A rejected row stays, with the reason. Acceptance: a model fixture returns three rows
  for "en 22 de octubre de 1770" written beside a sale claim; each row carries its own date words and
  span, none is written before acceptance, and accepting one writes only its own value. *Tests:* to write:
  `test_date_cleanup_proposals.py` in fichero-server/tests/unit/kg/ (model fixtures, no pattern rule).
- `kg.dates.move-keeps-origin` — **[GAP]** (#8359) an accepted proposal moves the date into `date_values`
  of the claim or entity it belongs to, or into the claim's time fields, reusing the existing fields
  (`date_original` as written, `date_jdn` and `date_jdn_end`, `date_meta`) and adding the two fields
  `date_role` and `date_source` (the segment id and the run id that proposed it). The value the field held
  before, and where it held it (the subject slot, the claim, the entity's description or metadata), is kept
  as a prior value with its origin; nothing is moved silently and no move is a batch rewrite. Acceptance:
  accepting a date that sat in a claim's subject slot leaves the claim with the same verb and object, the
  date in `date_values` with role and source, and the old subject kept as a prior value naming its segment.
  *Tests:* to write: `test_date_move_keeps_origin.py` in fichero-server/tests/unit/kg/.
- `kg.dates.never-a-subject-or-an-entity` — **[PARTIAL]** (#8359, #8482, extends `kg.statements.dates-are-values`)
  a date is never a claim's subject or object, never an entity of its own, and never inside an entity's
  name, description or metadata; a write that would put one there is refused at the writer, with the
  proposal it came from left in `proposed`. Acceptance: a claim whose subject is a date is refused by the
  writer with the reason, and the same claim written through the proposal path has its date in
  `date_values` and a person's subject in the subject slot. *Built (#8482):* `save_claim` (ValueError), the claim create route and the claim edit route (422)
  refuse a date or a bare number as a subject; the dates section stores the date in `date_values` and
  `time_start` and gives the claim no subject. Not yet built: an entity named a date, and a date inside an
  entity's name or description. *Tests:*
  `fichero-server/tests/unit/workflows/test_date_never_subject_or_entity.py`,
  `fichero-server/tests/unit/workflows/test_extractor_svo_composition.py::test_date_svo_stores_the_date_as_a_value_never_the_subject`.
- `kg.dates.excerpt-is-the-date-words` — **[GAP]** (#8359) `source_excerpt` on a date value holds the
  date words as written and nothing else; a value whose excerpt is not a span containing the date's own
  words (the verb phrase, a sentence) is a proposal in error and is not accepted. Acceptance: for each
  accepted date the excerpt is a substring of the segment reading that parses to the stored value's words,
  and an excerpt that does not contain the value's words is refused. *Tests:* to write:
  `test_date_excerpt_is_the_date_words.py` in fichero-server/tests/unit/kg/.
- `kg.dates.merge-proposed-for-embedded-date` — **[GAP]** (#8359) where two entities differ only by a date
  embedded in their name, the pass proposes one merge with both entities' rows as evidence, and the date
  moves to `date_values` of the surviving entity on acceptance. The project under review has no such case,
  so this branch is specified and not exercised by that project. Acceptance: two fixture entities
  "Tena 1770" and "Tena" give one merge proposal; nothing is merged before acceptance. *Tests:* to write:
  `test_date_embedded_merge_proposal.py` in fichero-server/tests/unit/kg/.
- `kg.dates.step-runs-on-every-folder` — **[GAP]** (#8359) the "Work Out Dates" step runs on every folder
  of a project, not on a chosen subset: the review of 2026-12-21 found it had run on three folders and never
  on the Panama folder, Ibague or Pamplona. Acceptance: the step's run record lists every folder of the
  fixture project, and a folder with no run is reported as not yet run. *Tests:* to write:
  `test_date_step_runs_on_every_folder.py` in fichero-server/tests/unit/workflows/.
- `kg.statements.object-role` — **[GAP]** (#3808, #5541) a statement's object carries a role
  where the extraction knows it (patient, recipient, place, instrument), seeded from the
  language's dependency labels and the prompt's fields, so a renderer and a query can ask who
  received without re-parsing; coreference ("the said", honorifics, pronouns) is the
  `resolve-references` job #5541 names, between names and statements.
- `kg.statements.measured` — **[GAP]** (#5545, #5637) the bake-off compares the parser tier, a
  local model and a cloud model on the check set, precision and recall per statement, cost
  first; a prompt version is adopted only when it does not lose on the check set.
- Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section A: `kg.statements.no-invented-english` (id kept; Step 1.4, #6771).
- `kg.statements.review` — **[PARTIAL]** (#4691, #4768, #5416) a statement is `unreviewed`,
  `shortlisted`, `curated` or `rejected`; a person curates from the Claims table and the lens,
  single or multi-select, the table filters by state, and a machine actor is refused by
  `claim.transition`. Built: the routes and batch routes; not built: the table's verbs and
  filter, the refusal.
- `kg.statement.a-rerun-replaces-its-predecessor` — **[PARTIAL]** (#8575; manager ruling 2026-12-24 (a)) each
  statement records the run, the step and the recipe that wrote it (`metadata.run_id`, `step`, `recipe_id`); when
  another run of the same step writes a page, that page's statements from the step's earlier runs are marked
  `metadata.superseded_by_run`, kept as history and never deleted, and no read shows them: the claims list, the
  review queues, the graph, the entity and document inspectors. A statement a person confirmed, edited or rejected
  is never superseded, and one the re-run reproduces stays live under the new run. The page shows one live set per
  step. *Built:* (#8575; `curation_guard.supersede_earlier_runs`, `trash_visibility.visible_claims`;
  `fichero-server/tests/unit/workflows/test_kg_rerun_f.py`). *Not built:* the recipe version on each statement (nothing
  versions a recipe step yet, #6278); a step that finds nothing on a page on its re-run leaves the earlier
  statements live; statements written before runs were recorded are not superseded.
- `kg.dates.volume-years-from-real-names` — **[OK]** (#8456, #5514) a folder or file name's
  timestamp, such as a download, export or scan stamp (`drive-download-20261222T132325Z-1-001`),
  is never a volume year; only a declared date or a name whose year stands alone or in a
  range (`Libro 1764-1770`) counts. *Test:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_download_stamp_is_no_volume_year`.
- `kg.dates.date-rows-grounded` — **[OK]** (#8456) a date the dates pass keeps is written on the
  page (its year, or its words as written); a date only in the prompt's note is never written.
  *Built (#8482):* the dates section writes only the rows `ground_date_items` keeps. *Tests:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_date_row_not_on_the_page_is_dropped`,
  `fichero-server/tests/unit/workflows/test_extractor_svo_composition.py::test_date_row_not_written_on_the_page_is_dropped`.
- `kg.dates.note-is-context-not-content` — **[OK]** (#8456) the page/volume note helps place a
  yearless date; on a page with no date the pass returns nothing, and no claim's subject is a
  date. *Test:* `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_page_without_a_date_gets_no_row_from_the_note`.
- `kg.lang.no-default-output-language` — **[OK]** (#8456) prose follows the segment's language,
  else the declared project languages; never a hard-coded default such as Spanish. *Test:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_no_section_prompt_defaults_to_spanish`.

#### D. The attribute link: folder names become the catalogue

Builds on `../source/cataloguing.md` (`catalogue.folder-description-fields`,
`catalogue.fields-on-prototypes`) and on the attributes-and-prototypes spec being written in
parallel at `../source/attributes-and-prototypes.md` (on branch `spec/export-catalogue`; not
present at origin/integration when this was written, so its field names are to be aligned at
approval).

- `kg.attr.folder-names-are-attributes` — **[GAP]** (#6283, #5365, #6087; owner ruling
  2026-10-29) a folder carries three list attributes, `catalogue_people`, `catalogue_places` and
  `catalogue_institutions`, each entry the canonical name of an entity in the folder's scope,
  confirmed names and proposed ones alike while a person works, the proposed marked as such, and
  confirmed names only in any export (owner, 2026-10-29; `kg.attr.entry-shows-state`); at
  `folder.promote_catalogue` the description's access points are TYPED BY THE GRAPH into the three,
  with no model call: each access point is matched to a canonical entity in the folder's scope
  (exact or same-name-written-alike, else a proposal into the canonical set, section A), takes
  that entity's type and canonical name, and an access point that matches nothing is kept in its
  list as a proposed name; the attributes are rewritten by the engine when a name's state, type
  or form changes in that scope; a person can add or remove an entry, which is a decision on the
  name. The free-text `catalogue_access_points` attribute is superseded by the three and retired
  by the promote migration.
- `kg.attr.entry-shows-state` — **[GAP]** (#6283) each entry in the folder's lists shows
  whether it is confirmed or proposed, how many pages name it in this folder, and opens the
  name's lens; the Excel and catalogue exports print confirmed entries only (owner, 2026-10-29).
- `kg.attr.authority-sheet` — **[GAP]** (#5380; owner ruling 2026-10-29) the authority sheets
  come from the catalogue rows: one sheet per distinct entry across the folders'
  `catalogue_people`, `catalogue_places` and `catalogue_institutions`, headed by the graph's
  canonical name, read from the entity: the canonical form and the rule that chose it, every form as written with
  its folders and pages, type, roles and dates as attested (from its statements), the folders
  where it is named, links to authorities (proposed, confirmed), and a quality line (forms
  unresolved, likely duplicates, no link). It is `project-gazetteer-and-names.md`'s entry; no
  new table, the entity with its mentions and statements is the record.
- `kg.attr.authority-sheet-export` — **[GAP]** (#5380, #5603) the sheets export as one row per
  name (CSV and Excel, the catalogue's authority sheets), as Linked Places for places, and in
  the RDF export with authority URIs; the export reads the same record the views do.
- `kg.attr.person-fields` — **[GAP]** (#5380, #6283; owner's team workbook, 2026-10-29) a
  canonical person entity carries, as attributes written once and read by every view: the
  catalogue form `catalogue_name` (surnames, comma, given names, the "Nombre compuesto" of the
  team's Personas sheet), `given_names`, `surnames`, a role or kinship note `role_note` (a
  priest, a widow of, a son of, an office), and a free `comment`; the canonical name stays the
  entity's `canonical_name`, the catalogue form is derived from the two name fields unless a
  person sets it. The Personas sheet's columns (Nombre compuesto, Nombres, Apellidos, Información
  adicional, Comentarios) are these attributes, and the sheet is a view of the entities.
- `kg.attr.place-fields` — **[GAP]** (#5380, #5123; owner's team workbook, 2026-10-29) a canonical
  place entity carries the form as found (`canonical_name`, the sheet's "Lugar (control)"), a
  corrected display form `display_name` (the sheet's "Lugar"), a `place_type` from a fixed list
  (country, department, province, municipality, city, town, neighbourhood, river, other; the
  project may extend it), a `parent_place_id` link to the place it sits inside, and a `comment`.
  The Lugares sheet's columns are these attributes; the parent is a link, never a typed-again
  name.
- `kg.attr.sheets-are-views` — **[GAP]** (#5380, #5603) the Personas and Lugares sheets, the
  folders' `catalogue_people`, `catalogue_places` and `catalogue_institutions`, the authority
  sheets and the Excel export's entity rows are VIEWS of the same canonical entities: an edit in
  any of them (in the app or by importing a corrected sheet) is a decision on the entity and
  reaches every other view; a subject term list (the team's Tema sheet) is a folder attribute of
  the catalogue spec, not an entity.
- `kg.attr.links-proposed-per-type` — **[GAP]** (#4758, #3528; owner ruling 2026-10-29) links
  to outside authorities are an OPTION of the entities step, off unless chosen, per type: when
  on, GeoNames (and Wikidata where chosen) candidates are proposed for places and Wikidata for
  people and organisations, from the authority sheet, confirmed by a person, kept apart from what
  the pages say (`kg-enrichment.md`, `gazetteer.links-proposed-confirmed`). For two test boxes:
  GeoNames for places on, no outside links for people.

#### E. Review lenses

The Mac review surfaces themselves (layout, verbs in place, keyboard flow, the flagged group,
progress) are a first-class spec of their own, `review-names-and-statements.md`, with its
own build stage (Stage 6). The lenses below are the data they read.

- `kg.lens.folder-names` — **[GAP]** (#4978, #2020, #4885) selecting a folder (or box, or
  project) and the Entities kind shows that scope's names in three lists, people, places and
  institutions, each row with its preferred form, forms as written, pages in this scope, state,
  maker, and a merge-proposal mark; sorted by pages then name; filtered by state and by
  "one-page, one-word" (the draft's noise); with confirm, reject, merge, retype and rename as
  the row verbs; one definition of "this folder's names" (`entities.document_entity_ids`,
  recursive by default).
- `kg.lens.proposals` — **[GAP]** (#6280, #5107) the scope's merge proposals appear as a
  worklist above the lists: each group with its evidence, what accepting joins, accept, reject,
  "same family"; an empty worklist says so; a proposal a person decided leaves the list and the
  count in the sidebar goes down.
- `kg.lens.to-review` — **[GAP]** (#1677, #4828, #6280; owner ruling 2026-10-29) ONE place to
  decide what the engine was unsure of: a to-review lens, scoped like every lens (folder, box,
  project), listing each flagged item with its evidence and one-press verbs. Kinds of item,
  each read from a record that already exists, never a new mechanism: a merge proposal (the pair
  queue: the two names, their forms, pages and excerpts side by side; verbs accept = merge,
  reject, skip); a merge made by rule (undo); a type in doubt (an entity whose name exists under
  two specific types, the writer's "ambiguous type" case; verbs: keep both, retype one, merge);
  a name the extractor was unsure of (a proposal with `[uncertain]` or `[ilegible]` in its form,
  or below the step's certainty; verbs: verify, reject, rename); a date disagreement (a page or
  statement whose dates pass and whose catalogue date differ; verbs: keep this one, keep that
  one, skip); an access point the graph could not type at promote (verbs: this entity, new
  entity of this type, reject). Each item shows the pages and the excerpts it rests on, opens
  its source with the span lit, and leaves the list on a decision; skip keeps it for later. The
  sidebar count is this list's length. The unmounted claim-review and contradiction sheets are
  retired in its favour or re-mounted as its claim rows.
- `kg.lens.decision-audited-undoable-teaches` — **[PARTIAL]** (#5129, #4864, #5416) every
  decision in the lens is one audited action with undo (the merge audit and the mutation log
  that exist; the two-trail entity delete of #4864 folded into one), is a person's and never a
  model's, and is kept as a label (the pair states `accepted`, `rejected`, `withdrawn`) that the
  resolution pass reads before proposing again and that trains the matcher where that is cheap
  (the rejected label already blocks a repeat; a learned ranking is the future #972 names).
  Built: the audits, the labels, the undo of a merge from the engine; not built: undo from the
  menu (#5129), the one trail, a model actor refused on `claim.transition`.
- `kg.lens.one-name` — **[PARTIAL]** (#4838, #4802) selecting a name shows its authority sheet
  in the Reader and its curation in the Inspector (statements where it is subject or object with
  source click-through, forms, merge history, notes); built: the Inspector's entity arm and
  statements list; not built: the sheet in the Reader, the forms and history there.
- `kg.lens.statements-of-a-scope` — **[PARTIAL]** (#4886, #5010) the Claims pane below an
  Entities pane shows the selected name's statements, and with none selected every statement in
  the scope, with state, date, place, page, and the subject's name; built: master/detail; not
  built: curation verbs and the state filter in the table.
- `kg.lens.counts-in-the-sidebar` — **[GAP]** (#5413, #5508) the Entities row under a project
  shows confirmed / proposed / to review counts, and an empty knowledge row offers the names
  step that fills it.

#### F. The graph views

- `kg.graph.edge-rule-is-named` — **[GAP]** (#5032, #5551) every edge a view or an analysis
  draws is made by a named rule with its evidence ids, from three rules shipped in this order:
  same case file (two names on pages of one folder; weight = distinct pages), same statement
  (subject and object of one claim; label = the verb), same date and place (co-presence in a
  dated or placed claim). The alias-scan `entity_ids` of a claim is never an edge.
- `kg.graph.measures-are-columns` — **[GAP]** (#5551, #5032) degree and betweenness within a
  scope (a folder, a box) are sortable columns of the folder lens, named by their rule
  ("named in the most case files"), computed on reviewed names by default with a control to
  include proposed ones; communities and paths are offered from one name ("how are these two
  connected"), each hop opening its evidence.
- `kg.graph.neighbourhood` — **[PARTIAL]** (#5551, #4605) the native force-directed view shows
  one name's or one folder's neighbourhood with an edge legend naming the rule, node colour by
  type, selection driving the Inspector, and the "as of" control shared with time and place
  views; built: the view on claim co-occurrence, 30 neighbours; not built: the rule, the legend,
  the time control.
- `kg.graph.export-first` — **[GAP]** (#5034) the network of any scope exports as GEXF and
  GraphML with the edge rule, weights, dates and evidence counts, before any further in-app
  drawing; the RDF export carries authorship (`kg-enrichment.md`, #4636).
- `kg.graph.timeline-and-map-read-values` — **[PARTIAL]** (#5008, #4600, #5037) the timeline
  and map read dates and places as values on statements and pages (section C), with a place's
  coordinates from the gazetteer link where one is confirmed; built: the views on the
  document's claims; not built: the value rule, coordinates, the library scope
  (`../explore/time.md`, `../explore/place.md`).
- `kg.graph.paragraph-from-reviewed` — **[PARTIAL]** (#4832, #4750) the readable paragraph
  renders from the engine's one renderer over a name's statements, marking proposed ones, with
  the date never as subject; built: the engine renderer; not built: the app calling it
  (`kg-readable-representation.md`).

#### F2. Before building

- `kg.build.step-zero-checks-the-map` — **[GAP]** (#6283; owner, 2026-10-29) before any other
  step, a builder confirms the review's map (`agent-work/status/briefs/kg-review-2026-10-29.md`,
  sections 2 to 7: what is built and where, what is stale, how extraction runs) against the
  current code and a real library, read-only, and corrects this spec's tags and the review where
  they are wrong, in one commit, before building on them; the test pins that every module and
  route the spec names exists and that the duplicate stores of section G are the ones in the code.

#### G. One source of truth: the record for each fact, and the copy it retires

The rule: a fact is written once, in its record; a copy is either derived from the record by the
engine on read (or on change, rebuildable) or retired. A migration is an audited, scan-first,
idempotent action that reads the copy, writes what the record lacks, and leaves the record's own
values alone; never a batch rewrite of a person's work.

| Fact | The record | Copies today | Migration |
|---|---|---|---|
| A name (person, place, organisation, event): preferred form, forms as written, type, state, maker | `KnowledgeEntity` (`names`, `curation_state`, `attribution_chain`) | the per-document `entities` artifact (`workflows/tools/entities.py`, `importers/manifest_import.py`) read by the app's `ArtifactEntityStore` for list rows and table cells; the folder's `catalogue_access_points` attribute (superseded by `catalogue_people`, `catalogue_places`, `catalogue_institutions`, typed by the graph at promote); the catalogue tool's people and places tables (`_build_data_from_claims`); `aliases` beside `names` | artifact names become page-scoped entities through `upsert_entity`, then the artifact and the app store go; access points become proposals (section D); the catalogue tables read `document_entity_ids`; `aliases` derived from `names` |
| A name's tie to a page: which stretch of which line | the mention: `source_supports` entry with its `source_anchor` on the segment (#5488) | `source_document_ids` on the entity; the alias scan's `entity_ids` on every claim; `pages_with_names` reading `source_document_ids` for the done-check | `source_document_ids` derived from the mentions (kept as a column only as a cache the engine fills); `entity_ids` recomputed as the names whose mention lies in the claim's span; the done-check reads mentions by run |
| A statement: subject, verb, object, line, maker | `KnowledgeClaim` (`subject_entity_id`, the role ids, `source_segment_id`, span) | the dated rows with the date as subject; the `claim_text_en` glosses; the parser's English "is" rows | dates become values (section C); glosses stay display-only; English rows pruned by the standing rule |
| A statement's or a name form's translation | `translations` on the statement and on the name form (section K) | `predicate_verb_en`, `object_phrase_en`, `claim_text_en` (English only, no producer, no date); `translation_chain` (tags, no text) | each English display value becomes one `translation:en` entry whose producer is the statement's own extraction entry in `attribution_chain` and whose date is the statement's; then the three fields and `translation_chain` are derived from `translations` until dropped |
| A date | on the page (`document_date`) or on the statement (`date_values`, `time_start`) | the `dates` artifact (`workflows/tools/date_extract.py`); `catalogue_dates`, `catalogue_date_start`, `catalogue_date_end`, `catalogue_date_normalised` on the folder | the artifact derived or retired (#5597); the folder's date attributes derived from its pages' and statements' dates by `folder.promote_catalogue`, a person's value kept |
| A place's coordinates and gazetteer identity | the location entity's `place_values` (`EvidentialPlace`) and its authority link | `claim_location`, `claim_geo`, `place_values` on claims; the geocode cache in `media/geo.py` | claims point at the place entity; their place fields derived; the cache stays a cache |
| Who made a row | `attribution_chain` on entity and claim | `created_by`, `provider`, `model` columns; the draft marked only by the claim's provider | the columns derived from the chain; the draft's entry carries provider and model (#4869) |
| The project's known names | verified entities | `recipes/known_names.py` (reads them, correct); the catalogue's description prose | nothing to retire; the prose reads the record |
| Derived stores: entity vectors (LanceDB), the triple file for SPARQL, the networkx graph cache, triangulation counts, PyKEEN predictions | the two tables | the stores themselves | rebuildable from the tables (`/api/kg/rebuild`); re-derived when a page's text or a name's state changes (#5361) |
| In the app | `EntityStore`, `ClaimStore` | `ArtifactEntityStore`, `LibraryClaimsModel`, the Inspector's own fetches (#3186) | the two stores are the only holders; the rest retire |

- `kg.one.entity-is-the-record` — **[GAP]** (#5597, #5603) the `KnowledgeEntity` row is the one
  record for a name; every surface named in the intent reads it through the entity routes, and
  no other table, artifact, attribute or app store holds a list of names of its own.
- `kg.one.entities-artifact-retired` — **[GAP]** (#5597, #3861) the per-document `entities`
  artifact and the app's `ArtifactEntityStore` previews are replaced by page-scoped entities
  (`document_entity_ids`): the Entity Extraction tool and the manifest importer write through
  `upsert_entity` with a page scope, the list rows and table cells read the entity routes, and a
  migration turns each existing artifact's names into page-scoped PROPOSALS once, then retires
  the artifact and the app store that reads it (owner ruling 2026-10-29).
- `kg.one.mention-is-the-link` — **[PARTIAL]** (#5488, #4932, #1562) a name's tie to a page is one
  record, the mention on a segment stretch; `source_document_ids` is derived from the mentions;
  a claim's `entity_ids` is the names whose mention lies within the claim's span, computed by
  the engine, never the alias scan; the done-check counts pages by the mentions a run wrote.
  Built: `knowledge/mentions.py` (`sync_source_documents` run by the mention writer, `mention.repoint` and
  `mention.respan`; `entities_mentioned_in` read when a section's statements are written); the alias scan helpers stay for their own tests, no claim write reads them.
  Not built: the done-check still counts pages from `source_document_ids` and attribution (`recipes/done.py`
  `pages_with_names`), not from the mentions a run wrote; and `source_document_ids` is a cache that keeps pages
  already listed (`sync_source_documents` adds, and drops only a repointed page), not purely derived. Tests: fichero-server/tests/unit/knowledge/test_mention_is_the_one_link.py,
  fichero-server/tests/unit/knowledge/test_entity_ids_from_mentions_not_alias_scan.py.
- `kg.one.mention-links-segments-and-translations` — **[GAP]** (#5488; owner 2026-11-11: "link from an entity to the segments, or even the entity to the translation". Code: `KnowledgeClaim` anchors to a document and character offsets; its `source_segment_id` is not a Segment id; no mention row keys a segment or a reading) a mention names the segments it lies on (ordered segment ids with character ranges in each one's reading) and may lie on a TRANSLATION reading, resolved to source segments through `reading_alignments` (`source.editor.translation-aligned-by-clause-to-line-ranges`, #6463); the entity's page lists its mentions with the segment's picture, and a click selects the segment everywhere. *Test:* `test_mention_links_segments_and_translations.py` (not yet written).
- `kg.one.names-not-aliases` — **[GAP]** (#1688) `names` (each form with language and script)
  is the record of a name's forms; `aliases` is derived from it until it is dropped; adding or
  removing a form is one audited action on `names`.
- `kg.one.dates-one-home` — **[GAP]** (#5597, #5008) a date lives on the page or on the
  statement; the `dates` artifact and the folder's `catalogue_date_*` attributes are derived
  from those (promote reads the record, a person's value is kept), never a third copy.
- `kg.one.places-one-home` — **[GAP]** (#5597, #4600) a place's coordinates and gazetteer
  identity live on the location entity; a claim's place fields point at that entity and derive
  from it.
- `kg.one.catalogue-reads-the-record` — **[GAP]** (#5365, #6283) the catalogue tool's people,
  places, organisations and dates tables, the folder's three list attributes and the authority
  sheets are read from the entity and claim records through one scope function, never from a
  model's answer kept beside them.
- `kg.one.derived-stores-follow-the-record` — **[PARTIAL]** (#5361) the vector store, the
  triple file, the graph cache and the triangulation counts are derived and rebuildable from the
  two tables; built: the rebuild route; not built: re-derivation when a page's corrected text,
  a merge or a decision changes what they were built from. The link table of names on
  statements (`kg.store.link-table-is-derived`, `kg-store-and-query.md`) is one more derived
  store under this rule.
- `kg.one.app-has-two-stores` — **[PARTIAL]** (#4984, #3186) `EntityStore` and `ClaimStore`
  are the app's only holders of names and statements; built: the stores; not built: the
  Claims table and the Inspector's knowledge section reading them, the artifact store retired.

#### I. Compared on our own pages: names (#6385), then statements, coreference and links (#6386)

The owner asked (2026-11-07) how Fichero should find names, relations, coreference and authority links in OCR and HTR text, and whether tuning any of it is a recipe step. The answer is measured, not argued: every candidate is scored on the project's hand-labelled check set (`kg.names.measured`, Step 1.4), separately on clean text and on HTR text with its errors, through the ONE bake-off harness (`recipes/bakeoff.py`, one comparison code path, as the reader bake-off is), its figures kept with the run; nothing is bundled before its licence is read (`source.model.licence-class`, `cards.OPEN_LICENCES`; everything the app needs ships inside); output lands only in the claims layer with provenance, reviewable and curated, never silently written (`kg.statements.grounded`, `kg.statements.review`; the readable paragraph's rulings of 2026-09-18: the unit of editing is the claim, every edit audited and training data); corrections persist and feed the fine-tune; the best LLM labels are distilled into a small tuned model (`compute/distillation.md`, recipes distil step models). spaCy stays for tokens, sentences and lemmas whatever wins at names.

- `kg.compare.names-candidates-on-the-check-set` — **[GAP]** (#6385) engine. The names bake-off (`find-names-tag-words`) scores, per entity type (people, places, organisations and institutions, events; regiments and ships as organisations until the type list says otherwise), precision and recall on the project's check set, for each candidate that fits: (1) spaCy's transformer NER, stock and fine-tuned (`SpacyNERProvider`, `workflows/ner/providers.py`); (2) GLiNER zero-shot with the project's labels given at run time, then fine-tuned on a few hundred corrected spans; (3) the LLM-labelled set (local or cloud, `LLMNERProvider`) distilled into a small tagger; (4) a model trained on historical OCR-noisy text (the HIPE and Impresso lineage, a byte-level variant included); (5) NuNER or NuExtract zero-shot; (6) later, not in the comparison: entity linking to authority records (Step 7.3). Each candidate is a card with its licence class and where it runs; one whose licence is not open is measured by the by-hand script on a scratch engine and never bundled or offered. The figures are kept with the run and shown on the step card as `kg.names.measured` says, with the text class named (clean, HTR). Acceptance: on a fixture check set of ten pages with confirmed names, the harness reports precision and recall per type for every fitting candidate, twice (the clean text and the HTR text), through the one comparison path (a counting seam on `bakeoff` sees one scorer); a candidate whose card's licence is not in `OPEN_LICENCES` is in the by-hand table and absent from the step's candidates; the figures are on the run and the card.
- `kg.compare.names-fine-tune-is-a-recipe-step` — **[GAP]** (#6385, #5536) engine and app. When a person corrects names on a page the corrections are the labelled set (`kg.names.one-canonical-set`'s resolved proposals, exported as spans with their types), a recipe step `tune-names` fine-tunes the chosen tagger on them through the one trainer (`compute.tune.one-trainer-three-places`: this Mac for spaCy on an 8 GB Mac and GLiNER's small models, Hugging Face Jobs otherwise), the tuned model is measured on the held-out check pages against the stock one and the LLM (the same scorer), and the project uses it only when it wins past the band and the person takes it (`compute.tune.not-default-until-chosen`, `compute.tune.adopted-by-the-recipe`). Offered after the threshold the path sets (a few hundred corrected spans), as `recipe-designer.md` Step 11.1 offers Teach a model. Acceptance: 300 corrected spans on a fixture project produce a training set the trainer reads; a fake trainer returns a tagger whose figures sit beside the stock and LLM figures on the step card; the project's default changes only on the person's choice; the offer appears at the threshold and not before.
- `kg.compare.relations-candidates-on-the-check-set` — **[GAP]** (#6386) engine. The statements bake-off (`find-statements`, `kg.statements.measured`, Step 4.3) scores precision and recall of (subject, verb, object) statements on the check set, clean and HTR, for: GLiREL; REBEL (seq2seq triples); GLiNER multitask and GLiFormer relations; a schema-constrained LLM pass (NuExtract, or a local or cloud LLM with structured output, the prompt versioned, `kg.names.prompt-is-versioned`); and the deterministic spaCy SVO proposals that exist (`knowledge/spacy_svo.py`, the baseline). Every candidate's output goes through the grounding contract (`kg.statements.grounded`: no invented text, the span on the page) before it is scored, so a fluent model that invents is scored as wrong. KG construction pipelines built for retrieval (GraphRAG, LightRAG, AutoSchemaKG) are read for ideas and not candidates: they do not produce scholarly claims with provenance. Acceptance: on the fixture check set each candidate's statements are scored after the grounding filter, twice (clean, HTR); an invented statement counts against its candidate; the spaCy baseline's figures appear beside the rest.
- `kg.compare.coreference-candidates-on-the-check-set` — **[GAP]** (#6386) engine. Same person across a page or a document: fastcoref, spaCy's coreference, and an LLM pass are scored on the check set's confirmed mention chains (a mention is the link, `kg.one.mention-is-the-link`), by chain precision and recall; a resolved chain becomes a proposal in the folder resolution pass (`kg.resolve.folder-pass`), never a merge on its own (`kg.resolve.unclear-is-flagged`, `kg.resolve.person-wins`). Acceptance: on a fixture with confirmed chains the three candidates are scored; a chain the model resolves lands as a proposal with its evidence in the to-review route and merges nothing.
- `kg.compare.linking-candidates-on-the-check-set` — **[GAP]** (#6386, #6385 item 6) engine. Linking an entity to an authority record (`knowledge/authorities.py`'s canonical URIs: Wikidata, the gazetteers, the authority files): GLiNER-Linker with reranking, ReFinED, BLINK and GENRE, and plain Wikidata and authority-file lookups are scored on the check set's confirmed links (accuracy at 1, and the share left unlinked when nothing fits), clean and HTR; a link is a proposed `same_as` per type (`kg.attr.links-proposed-per-type`, Step 3.3), confirmed by a person, and the existing Wikidata enrichment (`knowledge/wikidata_enrich.py`) then runs on confirmed links only. Acceptance: on a fixture with confirmed links each candidate's accuracy and unlinked share are reported; every link a candidate makes is a proposal row, none written as fact; enrichment runs for a confirmed link and not for a proposed one.
Link prediction as suggestions is `kg/kg-predictions.md`'s (`kg.predict.suggestion-never-writes`, `kg.predict.suggestion-carries-its-reasons`, `kg.predict.measured-on-held-out`; its Steps 1.1 to 1.4); the line `kg.compare.link-prediction-is-a-suggestion` was retired into them on 2026-12-09.

- `kg.compare.winner-is-distilled-and-bundled-by-licence` — **[GAP]** (#6385, #6386) engine. For each of the four tasks the best LLM labels on the project's pages are distilled into a small tuned model where the comparison shows a small model within the band of the LLM (`distill.job.any-model-job`, `distill.adopt.within-bar`); a candidate is bundled with the app only when its licence class allows it (`source.model.licence-class`; a GPL or AGPL checkpoint carries its sheet as the YOLO cards do, `prep.licence.agpl-stated-on-the-card`) and otherwise stays a download the person chooses; the comparison tables (per task, per text class) are kept in `recipes/seed/measured-defaults.yaml` beside the readers' rows (`recipe-designer.md` Step 8.1's table, the same provenance fields). Acceptance: a task whose small student is within the band of the LLM on held-out pages is offered as the distilled card; a candidate with a non-open licence is never in the bundle manifest (`scripts/check_engine_imports_bundled.py`'s list) and is offered as a download with its sheet; the measured-defaults file holds one row per candidate per task per text class with its provenance.

#### J. Teaching the names, statements and linking models (#5536, #5545, #6385, #6386)

Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section K (the `kg.teach.*` behaviours, ids kept) and its Stage 8.

#### K. Language: the original is the record, the translation stands beside it (#7162)

Owner direction, 2026-11-28 (Rulings). Three rules. (1) A name and a statement keep the language
they were read in, per statement and per segment; a document may hold several. (2) A project has
a translation language, chosen in onboarding, changeable later, settable per collection
(`source.project.translation-language`, `source.onboard.translation-language-is-asked` in
`../source/models-chains-and-projects.md`). (3) Wherever a statement or a name is shown, the
original and its translation are shown together; the original is the record, the translation is
derived from it, says who or what made it and when, can be corrected, and never takes the
original's place.

The **target** below is one value of the reading-level list (`source.recipe.into-what-is-a-multi-select`):
a language as `translation:<tag>` (BCP 47), or a level of the same language such as `modernised`
(open question 3). A statement's translation is a field on the statement, not a reading: a
reading belongs to a segment, and a statement is three spans and its links. The segment's own
translation reading, where one exists, is a different record, reached through the mention
(`kg.one.mention-links-segments-and-translations`).

The translation record, one per statement (or name form) and target:

| Field | Holds |
|---|---|
| `target` | `translation:<tag>` or a level name |
| `subject`, `verb`, `object`, `text` | the translated parts and the composed sentence; a part with no translation is null |
| `producer` | `kind` (`tool`, `model`, `person`), the Tool's name, the model and its prompt version, the recipe Step and run |
| `made_at` | when it was produced |
| `of` | a hash of the original's subject, verb and object as they stood |
| `state` | `machine`, `corrected` or `stale` |
| `corrected_by`, `corrected_at`, `was` | the person, the time, and the machine text the correction replaced |

- `kg.lang.statement-keeps-its-language` — **[PARTIAL]** (#7162, #6771) every statement carries the
  language its words were read in, one value per statement, taken from the resolved language of
  the segment it rests on (the cascade, app to line), never one value for the document; a
  statement whose segment has no known language holds none, never a default. Built: the fields
  (`KnowledgeClaim.source_language`, `source_languages`); extraction writes one detector value
  per page excerpt to every statement of that page (`extractors.py`, `detected_language`). Not
  built: the segment's resolved language is not asked; a page the detector cannot name is
  counted as English when the display form is filled (`source_is_english`;
  `kg.statements.no-invented-english`, #6771). Test (to write):
  `test_statement_language_is_its_segments.py` in fichero-server/tests/unit/kg/.
- `kg.lang.name-form-keeps-its-language` — **[PARTIAL]** (#7162, #1688) every form of a name keeps
  the language and script it was written in (`kg.one.names-not-aliases`). Built: `EntityName`
  holds `language` and `script` per form. Not built: extraction fills them from the mention's
  segment; a form with no known language holds none. Test (to write):
  `test_name_form_language_is_its_mentions.py` in fichero-server/tests/unit/kg/.
- `kg.lang.translation-is-a-field-on-the-statement` — **[PARTIAL]** (#7162) a statement holds a list
  `translations` of the record above, at most one current entry per target; a name form holds
  the same list. No other table, artifact or app store holds a statement's translation
  (section G). Acceptance: a statement saved with a translation returns it from the claim
  routes with every field of the record; a second write for the same target replaces the entry
  and keeps the old one in the audit. Built: `StatementTranslation` on `KnowledgeClaim` and
  `EntityName`; the claim create route takes the list, the patch route replaces each sent entry
  by target and keeps the others, and a write naming one target twice is refused (422). The routes also refuse
  (422) a write that sends more than 64 translations or a patch that would leave the claim with
  more than 64, a `target` that is neither `translation:<BCP 47>` nor a lower-case level name,
  a text field over 10,000 characters or a name field over 256, and `translations: null` on a
  patch. `corrected_by` and `corrected_at` are set by the server from the authenticated
  actor (`agent:<actor>` through an agent surface); a client-sent value is ignored. Not
  built: the English display fields are not migrated into it (section G's row), and no Swift
  test shows that no app store holds a translation. *Test:*
  `fichero-server/tests/unit/models/test_statement_translation_record.py`.
- `kg.lang.original-is-never-replaced` — **[PARTIAL]** (#7162) no write path puts translated
  words into `predicate_verb`, `object_phrase`, `text` or a name's preferred form, and grounding,
  anchoring, duplicate detection, merge proposals and the search of record read the original
  only. Built: the English display fields are outside grounding and dedup
  (`fichero-server/tests/unit/workflows/test_svo_english_display.py`). Not built: the same guard
  over `translations`. Test (to write): `test_translation_never_reaches_the_original.py`.
- `kg.lang.translated-by-a-recipe-step` — **[GAP]** (#7162) in a recipe, the Step with job
  `translate-statements` (new in the job registry: takes statements, gives statement
  translations) follows `find-statements` and runs the Tool `text_translate` with the Step's
  model, once per target the project or collection asks; it writes through one writer, which
  stamps producer, time and `of`. The `find-statements` Tool may return the translation in the
  same model call when a target is set (today's `verb_en`, `object_en`, generalised to the
  target), through the same writer. It skips a statement whose language is the target's, and
  one with no known language is translated only when the Step says so. Never twice
  (`kg.names.never-twice`): the same `of`, target, model and prompt version is not run again.
  Acceptance: on a fixture of Spanish statements with target `translation:en` every statement
  gains one record whose producer names the Step, Tool, model and prompt version; a second run
  makes no model call. Test (to write): `test_translate_statements_step.py` in
  fichero-server/tests/unit/recipes/.
- `kg.lang.edited-original-makes-it-stale` — **[GAP]** (#7162) when a statement's subject, verb
  or object changes (an edit, a merge that changes the subject's name), every translation whose
  `of` no longer matches becomes `stale`: still shown, marked stale. The Step's next run
  translates stale and missing entries only. A `corrected` entry that went stale is kept and
  never overwritten by a machine; the new machine translation is offered beside it for the
  person to take or dismiss. A changed target leaves the old target's entries in place.
  Test (to write): `test_translation_goes_stale_on_edit.py`.
- `kg.lang.translation-routes-compete-per-target` — **[GAP]** (#8183) the rule of
  `kg.lang.translation-is-a-field-on-the-statement` stands: at most one **current** translation per target language.
  Two routes into the same target (direct, or through a pivot) **compete**: each result is kept as an entry for that
  target with its route, and exactly one is current, chosen by a person or, with no person's choice, the latest run
  of the project's chosen route; the others stay as kept alternatives, shown on request, never current at once. A
  pivot's middle result is an entry for its own language (current there only if that language is a target of the
  project, otherwise an intermediate kept with the route). Several target languages and routes per project wait for
  the review's Q1; until then a project has its one shared default (`source/models-chains-and-projects.md`) and a
  route is one hop. Acceptance: a direct and a pivot translation into English of one statement give two entries with
  one current, and choosing the other swaps them and writes both choices to the audit. *Test:*
  test_statement_translation_record.py.
- `kg.lang.translation-hop-names-its-parent-revision` — **[GAP]** (#8183) every hop of a route records the exact
  revision of what it was made from: the original statement's revision for the first hop, the previous hop's entry
  and revision for the next, as a reading already names its parent reading (the parent reference in
  `fichero-server/src/fichero_server/models/__init__.py`). A hop is identified by (parent revision, from language,
  into language, step and model); the same five give the same hop, so nothing is translated twice. The evidence of a
  translated statement stays the original's anchors (`etp.statement.evidence-anchors-are-ordered`): a translation is
  never grounded on its own words. Acceptance: a two-hop entry lists both parents with their revisions, and
  re-running the route on unchanged parents writes nothing. *Test:* test_pivot_route_keeps_every_hop.py.
- `kg.lang.translation-stale-passes-down` — **[GAP]** (#8183) when a parent revision changes (the original edited, or
  a middle hop corrected by a person), every hop made from it, and every hop made from those, is marked stale with
  the revision it was made from; a stale entry stays current and shown as stale until it is re-run or a person keeps
  it, and is never replaced silently. A person's correction of a middle hop is a new revision of that hop and is
  ground truth for it (`kg.lang.correction-is-ground-truth`). Acceptance: correcting the Spanish middle of a
  Nahuatl to Spanish to English route marks the English stale and leaves the Nahuatl untouched. *Test:*
  test_pivot_route_keeps_every_hop.py.
- `kg.lang.translation-follows-clause-alignment` — **[GAP]** (#8183) a translation of a page's text is prose
  aligned by clause to line ranges, as the owner's ruling of 2026-11-08 in `source/segment-editor-crud.md`
  (`source.editor.translation-aligned-by-clause-to-line-ranges`) says; it is not one reading per line. The review's
  step D2 ("a translation is a reading on its line") reads as "on its clause's line range". A statement's
  translation is a record on the statement, not a slice of the page's translation. Acceptance: a clause spanning
  three lines has one translation aligned to the three, and the statement drawn from it keeps its anchors on the
  original lines. *Test:* test_translate_is_per_segment_language.py.
- `kg.lang.correction-is-ground-truth` — **[GAP]** (#7162, #5536) a person edits a translation in
  place; the entry becomes `corrected` with who and when, the machine text kept in `was`, one
  audited, undoable action (`kg.lens.decision-audited-undoable-teaches`). Corrected pairs
  (original, language, target, corrected text) are rows of the training set of
  `kg-confidence-and-provenance.md` section K: the translating bake-off scores candidates
  against them, and the Step gives the project's corrected pairs for the same target to the
  model as examples. A machine entry is never a training row. Test (to write):
  `test_corrected_translation_is_a_training_row.py`.
- `kg.lang.shown-together` — **[GAP]** (#7162) every surface that shows a statement or a name
  shows the original and the current translation for the scope's target together, the original
  first and marked as the record, the translation marked with its target, and its producer,
  date and state one hover or one row away: the Inspector's statement rows
  (`kg.entity.statements.row-shows-svo`), the entity views, the Entities and Claims tables (a
  translation column beside the original, never in its place), the paragraph (`kg.para.two-paragraphs`)
  and the exports (`kg.lang.exported-both`). With no target set, or a statement already in the
  target's language, the original stands alone and no empty slot is drawn. Today no file under
  `fichero/` outside the generated client names the English display fields (`git grep`,
  2026-11-28). Tests (to write): `test_claim_routes_return_original_and_translation.py`;
  `StatementRowShowsBothTests` in the app's unit tests.
- `kg.lang.name-is-not-machine-translated` — **[GAP]** (#7162; open question 2) a name's preferred
  form stays as the pages write it. A form in the target language is one more `names` entry
  with its language and its source, taken from a confirmed authority link's label
  (`kg.attr.links-proposed-per-type`) or typed by a person; a transliteration, made only when
  the target's script differs, is its own entry with its script and its scheme. Inside a
  translated statement a name keeps its original form unless such an entry exists. Test (to
  write): `test_name_in_translated_statement_keeps_its_form.py`.
- `kg.lang.exported-both` — **[GAP]** (#7162; `kg.prov.exported-as-prov`) the RDF and JSON-LD
  exports write the original and the translation as language-tagged literals, the translation
  as derived from the original with its agent and time in PROV-O terms; the CSV exports carry
  original, language, translation, target, producer and date as columns. A stale translation
  is exported marked stale or left out, by the export's option, never as current.
  Test (to write): `test_export_carries_original_and_translation.py`.

What exists in code, read on this branch on 2026-11-28 with `git grep` (no code index was
available). These lines describe; each open part is carried by the behaviour it names.

- English display fields at extraction. Exists, English only. `KnowledgeClaim` holds
  `predicate_verb_en`, `object_phrase_en` and `claim_text_en`; the statements prompts ask the
  model for `verb_en` and `object_en` in the same call (`workflows/tools/extract_all.py`), and
  `extractors.py` saves them and composes `claim_text_en`. Pinned by
  `fichero-server/tests/unit/workflows/test_svo_english_display.py`. They hold no producer, no
  date and no state; no request model under `api/routes/claim/` takes them, so a person cannot
  correct one through those routes; no file under `fichero/` outside the generated client names
  them, so no app surface shows them. When the detector names no language the page is treated
  as English and the "English" form is a copy of the original words (`source_is_english`).
  Carried by `kg.lang.translation-is-a-field-on-the-statement` and section G's migration row.
- `translation_chain` on a statement. Exists as a list of `lang:source` tags, taken by the
  claim create and update routes and unioned on merge (`api/routes/claim/curation.py`); no
  extraction path writes it, and it holds no translated text. Retired into `translations`.
- A statement's language (#6771). Exists, per page, by detection. `extractors.py` runs
  `llm/lang_detect.detect_language` once per call on the first 2,000 characters of the page
  excerpt and writes the result to `source_language` on every statement of the call; it does
  not ask the segment's, the document's or the project's recorded language. The paragraph reads
  `source_languages[0]` (`readable._claim_language`). `spacy_ner.detect_language` tells Spanish
  from English only and answers English for anything else. The spec line for #6771
  (`kg.statements.no-invented-english`) is [PARTIAL]. Carried by
  `kg.lang.statement-keeps-its-language`.
- A name form's language. The model exists (`EntityName.language`, `script`); who fills it at
  extraction was not traced in this pass. Carried by `kg.lang.name-form-keeps-its-language`.
- The same person or place across languages. `xcorpus.link.entities-across-languages` in
  `../explore/connections-across-corpora.md` is [GAP] (#3323): no pass proposes such a pair.
  What exists is a search helper, `llm/multilingual.find_cross_language_matches` behind
  `api/routes/ai/multilingual.py`, which scores a typed query against candidates by normalised
  and transliterated spelling, with `fichero-server/tests/unit/llm/test_multilingual.py`; it
  writes no proposal. A translation never merges two names: a pair across languages is a
  proposal of the folder pass (`kg.resolve.folder-pass`), decided by a person.
- The translation language as a setting. Does not exist. The Translate stage's `translate_into`
  answer exists and reaches the run that translates a page's reading
  (`source.recipe.into-what-is-a-multi-select`); no statements step reads it.
- The `translate-statements` job, the `translations` record, stale marking, correction of a
  translation, both shown together: none exists.

Requests to other specs (nothing edited there): `kg-entity-inspector.md` and `kg-tables.md` take
`kg.lang.shown-together` for their rows and columns; `../export/open-standards-profile.md` takes
`kg.lang.exported-both`; `kg-confidence-and-provenance.md` section K takes the corrected pairs
as a training-set row kind.

#### L. Cards, things, works and transactions (owner 2026-11-30)

The owner's ask: a "social life of things" graph from auction inventories (who bought, sold or leased what, when,
where, for how much), each thing, book and person with a card of the fields its kind declares, every claim tied to
its line or words. It is built on this spec's two records and adds none. The path from line segments to rows is
`../source/structured-data.md`, section 11, with a worked example; the card is
`../source/attributes-and-prototypes.md`, sections 7 and 8. What this spec owns is below.

- **A card is the entity's fields, on the entity record (ruled by the owner, 2026-11-30).** The entity is still the one record of a name (`kg.one.entity-is-the-record`);
  it gains a kind (a prototype) and typed fields with sources and proposals, as a node has. Section D's person and
  place fields are the shipped `person` and `place` kinds' declarations. A row of a table points at an entity; it
  never copies it.
- **Things come from rows, not from the names step.** The names step asks for people, places, organisations and
  events (`kg.names.types`); asked to tag every sheet and candle holder on a page as a name it would flood the
  review lens. A thing enters the graph through the `entity_ref` field of an entry row
  (`structured.link.entry-fields-name-cards`), typed by the field's declaration, with the row's words as its first
  mention.
- **A transaction is an event with roles.** A sale, a lease, a valuation and a withholding from sale are kinds of
  event the project owns (`ontology.events.kinds-are-the-sections`). The event is a name of type event with a
  grouping link to its statements (`../kg/reconstruct-the-record.md`, `record.event.groups-statements-and-keeps-contradiction`);
  each statement puts one entity in one role (the one who acquires, the one who disposes, the thing, an official
  present), with the day and the place as qualifiers and the **amount as a value**, never a name: the words as
  written, the amount in its unit system's smallest unit by the project's own conversion table, and a period where
  given. The statements are written by the statements step's second reading of the row, which is given the row's
  fields and the text the row came from (`structured.claims.second-reading-takes-fields-and-text`).
- **A book is a copy; the work is the bibliography's.** The volume in the inventory is a thing with the kind `book`:
  title as written, author as written, the language the entry says or shows, volumes, format. The work it is a copy
  of is one `Reference` record (`models/knowledge.py` `Reference`: authors, title, year, a BibTeX record, already
  first-class and verifiable outside), linked from the copy by a proposal a person confirms; the title as written
  (often a translation of the original title) stays on the copy and is never replaced by the work's. No second
  bibliographic record is made. A work found only in the sources is marked "in the sources" and is kept apart
  from the works the researcher cites (ruled by the owner, 2026-11-30).
- **Parts.** A thing with parts is one entity; each part is an entity with a statement to the whole under the
  canonical verb `part_of` (`knowledge/_common.py` already folds "part of" and "is part of" to it), resting on the
  words that list it.
- **People listed among goods (ruled by the owner, 2026-11-30).** An inventory of this period may list enslaved
  people beside objects, with a valuation. The rules, each a line a test holds:
  1. **A person is a person, always.** The entity is of type person, with a person's card and a person's life page
     (`../kg/people-and-lives.md`). A person listed in an inventory is never a thing, is never given a category of
     thing, and is never drawn, counted or exported as one.
  2. **Enslavement is something done to a person, recorded as the source asserts it.** It is an event of a
     project-owned kind (held in slavery, valued, sold, leased, bequeathed, freed) with the person in the role
     "the person held" and, where the source gives them, who held them, the act, the date, the place and the amount,
     each resting on the source's words. It is never a field of the person, never a kind of person and never a
     status that outlives the event that asserts it: the person's status is stated per event, so a person held in
     one act and freed in a later one has both, in order.
  3. **The source's words are quoted, not adopted.** The row keeps the source's wording as a quotation with its
     line. Fichero's own labels, headings, column names, sentences and exports use person-first wording ("enslaved
     person", "a person held in slavery by ...", "the person who claimed ownership") and never the source's nouns
     for a person as its own.
  4. **"Enslaved person" is the source's claim.** Where a view or an export says a person was enslaved, it says
     which source says so and cites it, like any category about a person (`proto.taxonomy.trees-about-people-say-whose`).
  5. **Names are kept.** Every form of the person's name is kept as written, including a name given by the one who
     held them; a person with no name in the source is kept, described by the source's words for them, never
     dropped and never merged with another unnamed person by rule (`people.record.unnamed-people-are-kept`).
  6. **No value summed with goods.** A valuation or a price the source puts on a person is recorded on the event,
     as the source's statement. It is left out of every sum, mean and total of things, and a view that sums it at
     all does so only when asked, apart, and says on its face what it is.
  7. **The row stays.** The inventory's row is kept as the source's act and is not hidden: hiding it would hide
     what was done.

  *Practice this follows, and what was used.* People-first wording and naming the violence plainly: the
  community-sourced guide "Writing about Slavery? Teaching about Slavery? This Might Help" (initiated by
  P. Gabrielle Foreman with senior scholars of slavery). Describing records so that enslaved people can be found
  by name, keeping the creator's term available as a quotation beside the describer's term: the Duke University
  Rubenstein Library technical services guidelines for the description of slavery and enslaved people, and the
  anti-racist description resources of Archives for Black Lives in Philadelphia. Status as something that holds
  within an event and changes from event to event, never a fixed attribute of a person: the Enslaved.org ontology
  (Shimizu, Hitzler and others, "The Enslaved Ontology: Peoples of the Historic Slave Trade", Journal of Web
  Semantics, 2020) and its person metadata, where "person status" belongs to the person's part in an event. Each was
  read on 2026-11-30 in summary; the wording of Fichero's own labels is to be checked against the first before the
  manual section is written.

- `kg.card.kinds-reach-things-and-works` — **[GAP]** (#5546, #1678 → #NEW-4) the entity types every route and view
  read reach the kinds of `ontology.kinds.beyond-people` (object, building, land, image, nature, spiritual being; an animal,
  a plant or a crop is of kind nature with a category, owner ruling 2026-12-15); a
  thing is created only through a row's `entity_ref` field or by a person, never by the names step; a work is a
  `Reference`, not a new entity type. Code today: `EntityType` (`models/knowledge.py`) is person, location,
  organization, event, concept, citation, other. *Test (to write):* test_entity_kinds_things_and_works.py.
- `kg.card.person-is-never-under-thing` — **[PARTIAL]** (#1678, #4953 → #NEW-5) an entity of type person cannot be given
  a kind beneath `thing`, and a kind beneath `thing` cannot be given a person, by a person, a run or an import; the
  refusal says why; counts and sums of things leave rows whose entity is a person out unless the view asks for them
  and names them on its face. *Built:* the refusal, with its reason, by a person, a run or an import (`propose_membership`,
  `check_parent`, `classifications.py`). *Not built:* leaving person rows out of counts of things.
  *Test:* test_person_never_under_thing.py.
- `kg.card.enslavement-is-an-event-the-source-asserts` — **[GAP]** (#1678, #5340 → #NEW-19) (ruled by the owner,
  2026-11-30) that a person was held in slavery, valued, sold, leased, bequeathed or freed is an event of a
  project-owned kind whose statements give the person the role of the person held and, where the source gives
  them, the holder, the act, the date, the place and the amount, each resting on the source's words; no field,
  kind or category of the person stores it; the person's status is read from their events in date order, with the
  source of each; an amount on such an event is in no sum, mean or total of things, and a view that totals such
  amounts does so only when asked and says what it totals. *Test (to write):* test_enslavement_is_an_event.py (a
  person valued in one row and freed in a later act has two events and no status field; the sum of the inventory's
  goods is unchanged by the row).
- `kg.card.person-first-wording-in-every-view-and-export` — **[GAP]** (#4953, #5340 → #NEW-19) (ruled by the owner,
  2026-11-30) every label, heading, column name, generated sentence and exported header that Fichero writes about
  a person held in slavery is person-first and comes from one table of wordings in the engine, per language; the
  source's own words appear only as a quotation with its citation; a statement that a person was enslaved is
  shown with the source that asserts it; one test reads every string of the table and every export header against
  a list of words Fichero may not use in its own voice. *Test (to write):* test_person_first_wording.py.
- `kg.card.transaction-is-an-event-with-roles` — **[GAP]** (#5032, #3808, #5546 → #NEW-6) a sale, lease, valuation
  or withholding is an event of a project-owned kind grouping statements that each give one entity one role, with
  the date and the place as qualifiers and the amount as a typed value (words, amount in the smallest unit, unit
  system, period); two rows that record the same transaction differently stay side by side in the event. Closes,
  for amounts, the money half of `kg.names.types`. *Test (to write):* test_rows_second_reading.py.
- `kg.card.book-copy-and-work` — **[GAP]** (#5636, #5380 → #NEW-8) a book in a row is a thing of kind object with the category book (owner ruling 2026-12-15) whose
  card holds the title, author and language as written, each cited; the work is a `Reference` linked from the copy
  by a proposal with its reasons (title similarity across languages, author, an authority's record when the
  project's opt-in allows) that a person confirms or refuses; a `Reference` first met in a source carries the mark
  "in the sources" and is listed apart from the references the researcher cites until they cite it; the copy's words are never overwritten by the work's;
  several copies may link to one work and the work lists them. *Test (to write):* test_book_copy_and_work.py.
- `kg.card.parts-are-links` — **[GAP]** (#5636 → #NEW-8) a part is an entity with a `part_of` statement to its whole,
  resting on the words that list it; the whole's card lists its parts and a part's card names its whole; a price on
  the whole is never divided among the parts. *Test (to write):* test_parts_are_links.py.
- `kg.card.shown-and-edited-where-the-entity-is` — **[GAP]** (#1768, #5380 → #NEW-12) the Inspector's entity section,
  the authority sheet and the head of the life page show the card: each field with its value, the cited words, its
  state (proposed, accepted, a person's, not found) and its maker; accept, correct, reject and "not found" are the
  audited attribute actions of `structured.review.one-action-per-answer` on the entity; selecting a field lights
  its words in the Source view. *Test (to write):* EntityCardSectionTests.swift.

#### M. Entities, claims and dates right end to end, for colonial property and religious records (#8357–#8366; DRAFT, review 2026-12-21)

Source: a read-only review (2026-12-21) of a test project of 18th-century Spanish colonial records (an auction,
accounts, inventories, a chapel), run through the CLI. Owner rulings: entities, categories and taxonomy must be right
end to end; every model pass proposes and a person accepts (models, not hard-coded rules; no regular expression decides
a field). Counts below are that project's, as found.

- `kg.review.every-folder-with-a-reading-is-extracted-and-reported` — **[PARTIAL]** (#8357) the entity step and the claim step
  run on every folder that has a chosen reading, queued as a reviewed pass; a per-folder coverage table shows pages
  read, pages extracted and pages failed with the reason. A step that fails never leaves partial results stored under
  the failed run without saying so: they are marked as from a failed run or taken back. Found: 15 of 263 image pages
  with entities, 18 claims in the project, the step failed 90 of 90 on one folder (a record-validation error, key,
  label and created_at None) yet stored 27 entities under it; one folder had no reading and no run. *Test (to write):*
  test_extraction_coverage_report.py (a folder of three pages, one failing: the table says 2 extracted, 1 failed and
  why; the failed run's partial rows are marked), through the real route.
  *Built (names step only):* `extract_entities_only` fails a run that has a failed page (an error is a failed page, named
  with why, not a stalled one), keeps what the other pages made, and marks each entity that run created
  `metadata.partial_run = {run_id, error}`; its summary carries `coverage` (per folder: pages selected, read, extracted, failed
  with why) and `partial` (run id, error, entity ids). Test: tests/unit/workflows/test_names_failed_run_marks_partial_8357.py.
  Not built: the claim step, the folder-wide run queued as a reviewed pass, the one-action discard of a run's partial
  entities, and the review and Activity display (the app step).

  **Decisions (2026-12-23, manager):** a failed run keeps its partial results and MARKS them partial (run id and error);
  review shows them as from a run that did not finish, and a person can discard them in one action; they are never taken
  back silently. The coverage report lives with the run's record in Activity (the run detail). The reviewed-pass queue is the
  project's existing review queue (the one the review/correct step reads); no new store.
- `kg.review.claim-is-a-typed-fact-with-a-quoted-span` — **[GAP]** (#8358) a claim step has a prompt per document kind
  and writes "X bought Y for Z on D": subject and object linked to entities, a verbatim evidence span checked against
  the reading (a span not found in the reading is rejected), a minimum shape (a subject is an entity or a clear noun
  phrase, never a date, a stamp or a bare year); a non-fact is dropped before it is stored; claims go to a review
  queue with accept, edit and reject. Found: 7 of 11 claims on one folder the same non-fact; 12 of 18 with a date as
  subject; 0 of 18 with a subject entity. *Test (to write):* test_claim_typed_fact_shape.py (a stub model returning a
  year subject, a missing span and a good claim: only the good one is stored).
- `kg.review.dates-live-in-date-fields-with-role-and-source` — **[GAP]** (#8359) a date lives in `date_values` or the
  claim's time fields with a role (event date, written date, covers-period, term of a lease, deposition), a precision,
  the original words as `source_excerpt` (the date words, not the verb phrase) and the span; never inside a name, a
  description or metadata, never a subject or an entity of its own. A reviewed model pass reads each claim's and
  entity's page reading and proposes (date, role, precision, quoted words, span, the entity or event it belongs to);
  the person accepts per row; the original text stays as evidence; two entities differing only by an embedded date are
  proposed for merge. The date step runs on every folder with a reading. Found: 0 of 66 entities carry a date; 12 of
  18 claims have a date as subject; 12 of 12 date_values cite a wrong excerpt; the step never ran on three folders.
  *Test (to write):* test_date_cleanup_pass.py (a claim with a year subject and a page giving a day and month: the
  proposal moves it to a date field with role, precision day, the quoted date words and a span; nothing is written
  until accepted).
- `kg.review.extractor-reads-and-anchors-the-chosen-reading` — **[PARTIAL]** (#8360) the entity extractor reads the chosen
  reading only and anchors each name (page and offset) in that same text; a modernised form is stored as a second name;
  a name that cannot be anchored is reported as a defect, not a note. Found: 33 of 91 supports (29 of 66 entities) had
  no anchor, "the name is not written in the page text", and names came from the noisier reading when a cleaner one
  existed. *Built:* the name pass takes each name as the text writes it (`name`) and a modern spelling as `modernised`, stored
  as a second name and never used to anchor; the run summary's `defects` lists each name the page does not write,
  with why, and a page that fails undoes its defects with its names. *Test:* test_entity_anchor_in_chosen_reading.py.
- `kg.review.taxonomy-for-colonial-property-and-religious-records` — **[GAP]** (#8361, builder #7929) a taxonomy tree
  seeded for the period gives types and subtypes: religious house, hacienda or estate, parish, chapel; priest, brother,
  administrator, royal official, bidder or buyer, enslaved person; body (junta, council, treasury); object or lot, book
  or work; money amount with currency; measure; office; devotion or image. A model pass proposes a type from the tree
  for each entity and a person accepts; `other` and `concept` stay available and are never the default. Found: the
  engine offered six types, no project defined any, `parent_id` null on 66, statues typed as persons, paintings as
  places. *Test (to write):* test_seeded_period_taxonomy.py (the tree has the listed nodes; a proposal never defaults to
  `other`; a person is never under a thing, per `kg.card.person-is-never-under-thing`).
- `kg.review.variant-names-merge-by-a-reviewed-pass` — **[GAP]** (#8362) one entity per person, hacienda or body, its
  spellings and abbreviations (D., Dn., Dr., P., Hno., Fran.co, Sn) stored on `names` with language and source, a single
  canonical form chosen by the person, honorifics outside the name. A model pass over all entities proposes merge
  groups with a reason and an evidence line from each page; a person accepts. Found: 6 queued merges none decided, at
  least 8 more groups never queued, `names` empty on 66 of 66. *Test (to write):* test_variant_merge_pass.py (three
  spellings of one name become one group with evidence; accepting writes the aliases to `names` with their source and
  keeps the person's canonical form).
  In the review list: it shows the merge groups the pass proposes over a folder's entities, each with its reason and an evidence line from each page; accepting a group writes the spellings to `names` with their language and source and keeps the person's canonical form; nothing merges until accepted.
- `kg.review.non-entities-are-reviewed-out` — **[GAP]** (#8363) a model pass reviews each entity with its excerpt and
  proposes keep, retype, merge into a named entity, or reject; a person accepts; the extractor skips page furniture
  (stamps, running heads, "Sello Quarto"). Found: about 14 of 66 (21%): "BOGOTA" with 16 supports, "Colegio",
  "Capilla", "esta Ciudad", "Su Magestad" typed a person. *Test (to write):* test_non_entity_review_pass.py (a stamp
  entity is proposed reject, "Colegio" merge into the college the page names; nothing changes until accepted).
  In the review list: it shows each entity the pass proposes to reject, retype or merge into a named entity, with its excerpt; nothing changes until a person accepts.
- `kg.review.review-trail-and-precision` — **[GAP]** (#8365) every extraction run ends in the review queue (a sample
  first, then the rest); each entity and claim records who checked it, what (name, type, anchor, merge) and when, at
  every state change; a per-folder count of reviewed and unreviewed is shown, and `get-review-precision` reports each
  model's precision from the reviewed sample. Found: 0 of 66 entities and 0 of 18 claims reviewed, precision null for
  every maker. *Test (to write):* test_review_trail_and_precision.py (accept one of two proposals: the reviewer, what
  and when are recorded, the folder count reads 1 of 2, the maker's precision is not null).
- `kg.review.relation-kinds-and-typed-amounts` — **[GAP]** (#8366) a registry of relation kinds (sold to, bought by,
  owned by, leased to, member of, holds office of, price of, located in, annex of, signed by), each with typed ends, an
  evidence span and a role-bearing date; an amount is a typed field with value, currency and unit, not prose in an
  object phrase ("3501 pesos 1 real 25 1/2 maravedis"). A model proposes both from the reading and a person accepts.
  Found: claims with a free verb and two optional entity slots, no registry, amounts held as prose. *Test (to write):*
  test_relation_kinds_and_amounts.py (a sale line yields a "sold to" relation with typed ends and an amount of 3501
  pesos, 1 real, 25 1/2 maravedis, each with its span; an unregistered kind is refused).

### Test matrix (legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | yes | lens sorting and filters; proposal worklist order; edge legend mapping | `fichero/Tests/Unit/general/Views/Library/` |
| Availability (Swift) | yes | confirm/reject/merge/split reachable from the lens and the Inspector | same |
| Visual / A11y | yes | the lens and the sheet pass `performAccessibilityAudit()` | `fichero/Tests/UI/` |
| Backend (pytest) | yes | every behaviour above: the gates, the pass, the attributes, the sheet, the edges, the exports | `fichero-server/tests/unit/kg/`, `fichero-server/tests/unit/api/`, `fichero-server/tests/unit/recipes/` |
| MCP | yes | lens, proposals, accept/reject, authority sheet, export reachable by an agent | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | yes | the same, scriptable (a box's names as CSV) | `fichero-cli/tests/` |
| Click-around (Mac) | yes | select a folder, see its names; choose a name, see its sheet and its page | `fichero/Tests/UI/` |
| iPhone / iPad | later | read-only lens and sheet | — |
| Load | yes | a box of 100 folders and 20,000 names: the lens pages, the pass is bounded, no peg (#5261) | `fichero-server/tests/perf/` |

Fixtures: ten corrected test-box pages (names and statements confirmed by the owner) as the check
set; the test-box one-folder Sonnet run as the before picture; a synthetic box for load.

### Decisions

- 2026-12-20 owner: The statements Opus lane is resumed (0.3, row 7). (moved from the master plan of 2026-11-28, §0.4 (8), #8514)
- 2026-12-19 owner: Superseded in section 7: the knowledge graph has been worked from Alpha since 2026-12-15 (#7819) in two lanes of its own, and since 2026-12-19 the source model and statements each have a long-context Opus lane (0.3, row 7). Builder speed comes before every milestone (1.0a). Alpha 1 no longer has a date. (moved from the master plan of 2026-11-28, §7, #8514)

### Open questions for the owner

Every question this spec raised before 2026-11-28 was answered on 2026-10-29; the answers are in
Rulings and applied to the behaviours they name. The five below come from the language
direction of 2026-11-28 (#7162). Section K is written to each recommendation; an answer the
other way changes the lines named.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which section K is written to. **One translation language, or several?** *Recommendation:* one per project or collection is
   shown, and the record allows more: `translations` is a list keyed by target, so a second
   target is a second run of the Step, not a new design. Surfaces draw the original and ONE
   translation, the scope's; a person switches the shown target where more exist. Several shown
   at once is not designed (`kg.lang.shown-together`, `source.project.translation-language`).
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which section K is written to. **Are entity names translated, or only transliterated?** *Recommendation:* neither by a
   model. The preferred form stays as the pages write it; a target-language form comes from a
   confirmed authority link's label or from a person, as one more name form; a transliteration
   is made only when the target's script differs from the original's, by a named scheme, as
   its own form (`kg.lang.name-is-not-machine-translated`).
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a normalisation level of the same language. **Is modernised Spanish a translation, or a normalisation level?** *Recommendation:* a
   normalisation level of the same language (the fourth of the five reading levels; the fifth is
   `translation:<tag>`), and the translation-language setting accepts either kind of value. The
   statement record is the same for both: `target` is `modernised` or `translation:<tag>`, the
   language tag of a `modernised` entry is the original's, and the paragraph uses that
   language's own table (`kg.para.two-paragraphs`).
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: both, through one writer. **Translated in the statements call, or by a Step of its own?** *Recommendation:* both
   through one writer: the `find-statements` call returns the translation when a target is set
   (no second model call, as `verb_en` and `object_en` do today), and the `translate-statements`
   Step fills what that call did not: statements a person wrote, the parser tier's, stale ones,
   and a target added later (`kg.lang.translated-by-a-recipe-step`).
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: kept, marked stale, never overwritten. **A corrected translation whose original is then edited.** *Recommendation:* kept, marked
   stale, never overwritten; the new machine translation is offered beside it
   (`kg.lang.edited-original-makes-it-stale`).

The five questions asked on 2026-11-30 for section L are answered (below, Rulings) and removed.

### Rulings

**Owner, 2026-11-30** (things-1; relayed, in this spec's words):
- A person listed among goods is a person, always; the row is kept as the source's act; counts and sums of things
  leave such rows out unless a view asks and says so; enslavement is an event the source asserts about the person;
  Fichero's wording is person-first; the seven rules of section L hold (`kg.card.person-is-never-under-thing`,
  `kg.card.enslavement-is-an-event-the-source-asserts`, `kg.card.person-first-wording-in-every-view-and-export`).
- The card lives on the entity record (`proto.entity.card-is-the-prototype-on-an-entity`).
- Rows reach the graph by a second reading that takes the fields and the original text; proposed fields make
  proposed statements, never counted with accepted ones (`structured.claims.second-reading-takes-fields-and-text`).
- A book's canonical work is the existing bibliographic `Reference`; a work found only in the sources is marked
  apart from the works the researcher cites (`kg.card.book-copy-and-work`).
- An amount on a statement is a typed value (words, the amount in the smallest unit by the project's table, the
  unit system, a period), never a name.
- Taken as leaned, not asked: a thing enters the graph through a row's field or by a person, not through the names
  step; outside records for books and people stay off unless the project turns them on per type.

### Rulings

**Owner, 2026-11-28** (#7162; relayed, in this spec's words):
- Every name and every statement (subject, verb, object) keeps the language it was read in, per
  statement or segment; a document may be in several languages (`kg.lang.statement-keeps-its-language`,
  `kg.lang.name-form-keeps-its-language`).
- Each project has a translation language, chosen in onboarding, changeable later and settable
  per collection: the original beside a modernised form of the same language, beside English,
  or beside any other language (`source.project.translation-language`).
- The original and the translated statement are always shown together, in the Inspector, the
  entity views, the entity and statement tables, the paragraph and the export profile. The
  original is the record; the translation is derived, carries its producer (a tool or a model)
  and its date, can be corrected, and never replaces the original (`kg.lang.shown-together`,
  `kg.lang.original-is-never-replaced`, `kg.lang.correction-is-ground-truth`).
- This supersedes ruling 4 of 2026-09-18 in `kg-readable-representation.md` ("source language
  only, for now") and that spec's "never translate a claim" line; what replaces them is said
  there and in section K.

**Owner, 2026-10-29** (relayed; decided):
- Names may come from the tagger where it is good enough, from the chosen model, or from a person.
- A person edits them into ONE canonical set. Every draft, from any source, is a proposal resolved
  into the canonical entities by accept, merge or reject; a superseded draft does not persist as
  parallel data (`kg.names.one-canonical-set`).
- The bundled Spanish tagger is assessed for this archive; on the test box it is very noisy and belongs, by
  default, as a free seed or proposal only (`kg.names.tagger-is-a-seed`).
- At promote, the catalogue's access points are typed by the graph into `catalogue_people`,
  `catalogue_places` and `catalogue_institutions`, with no model call
  (`kg.attr.folder-names-are-attributes`).
- The authority sheets come from the catalogue rows, with the graph's canonical name
  (`kg.attr.authority-sheet`); the team's Personas and Lugares sheets give the person and place
  fields the canonical entities carry (`kg.attr.person-fields`, `kg.attr.place-fields`,
  `kg.attr.sheets-are-views`). How a person reviews is a first-class UX question:
  `review-names-and-statements.md`.
- Merges are proposed, never automatic (**the unmistakable exception was withdrawn 2026-12-22, #8479, by `graph.identity.spelling-never-joins` in `kg/generic-graph.md`**). Anything unclear, such as a gender variant of a given
  name with the same surname, is flagged for the owner (`kg.resolve.unclear-is-flagged`).
- One review queue or lens for everything flagged (merge proposals, a type in doubt, an uncertain
  name, a date disagreement), each with its pages and excerpts and one-press accept, merge,
  reject or skip; every decision audited, undoable, and a label for future proposals where
  that is cheap; built on the existing pair queue, curation states and audits
  (`kg.lens.to-review`, `kg.lens.decision-audited-undoable-teaches`).

**Owner, 2026-10-29, the former open questions** (relayed; decided):
1. Catalogue names: while working, confirmed names plus proposals, the proposals marked; exports
   carry confirmed names only (`kg.attr.folder-names-are-attributes`, `kg.attr.entry-shows-state`).
2. Merges are proposed by clear rules only: the same name once accents and abbreviations are
   normalised, a surname plus a given-name variant, or two names seen on the same pages. Embedding
   similarity never proposes a merge. Every pair the rules find is proposed, no budget. The
   existing write-time similarity pairs are withdrawn (`kg.resolve.folder-pass`,
   `kg.resolve.no-write-time-embedding-pairs`).
3. Gender-variant given names and father/son pairs are never one person; shown as "same family"
   for the person to decide (`kg.resolve.unclear-is-flagged`).
4. A dated row with no clear actor is a date value on the page and on its claim; there are no
   subject-less claims (`kg.statements.dates-are-values`).
5. A reviewer model for names and statements is allowed at its own trust level, measured on a
   check set first, then turned on per project (`kg.resolve.person-wins`).
6. Outside authority links are an option of the entities step, not always on; for two test boxes,
   GeoNames for places on, no outside links for people (`kg.attr.links-proposed-per-type`).
7. The per-document entities artifact is migrated once into proposals, then retired with the app
   store that reads it (`kg.one.entities-artifact-retired`). The export spec being written on `spec/export-catalogue` points here
  for the canonical-names design.

### Issues to file (milestone kg-entities-and-statements; parent #7162)

None is filed: this step had no access to the tracker. Each row is one build step.

| New | Step | Title | Behaviours |
|---|---|---|---|
| NEW-1 | 9.1 | A statement and a name form take their language from the segment they rest on, never one detector value per page | `kg.lang.statement-keeps-its-language`, `kg.lang.name-form-keeps-its-language` |
| NEW-2 | 9.2 | A statement holds its translations as records (target, parts, producer, date, state); the English display fields are migrated into them | `kg.lang.translation-is-a-field-on-the-statement`, `kg.lang.original-is-never-replaced` |
| NEW-3 | 9.3 | The `translate-statements` Step writes the record once per target and re-runs only stale and missing entries | `kg.lang.translated-by-a-recipe-step`, `kg.lang.edited-original-makes-it-stale` |
| NEW-4 | 9.4 | A person corrects a translation in place; corrected pairs are training rows and examples for the Step | `kg.lang.correction-is-ground-truth` |
| NEW-5 | 9.5 | A name is not machine-translated: a target-language form comes from an authority label or a person, a transliteration only across scripts | `kg.lang.name-is-not-machine-translated` |
| NEW-6 | 9.6 | The claim routes, the Inspector's statement rows and the Entities and Claims tables show the original and the translation together | `kg.lang.shown-together` |
| NEW-7 | 9.7 | The RDF, JSON-LD and CSV exports carry the original and the translation, the translation as derived with its agent and time | `kg.lang.exported-both` |
| NEW-8 | 4.1 of `../source/models-chains-and-projects.md` | A project and a folder hold a translation language; setup asks it once; the assembled recipe gains the Step | `source.project.translation-language`, `source.onboard.translation-language-is-asked`, `source.recipe.translate-statements-step` |
| NEW-9 | 5.1 of `kg-paragraph-realisation.md` (its NEW-14) | The readable route returns a second paragraph in the translation language, clause for clause with the first | `kg.para.two-paragraphs` |

### Future (ideas, not scheduled)

- Relation extraction trained on corrected statements (#5637's last clause).
- A whole-project network in an HTML view mode once the GEXF route has been used in practice
  (`../explore/networks.md`).
- CIDOC-CRM and Linked Art profiles for the export (#1678, #4826).
- Fine-tuning the Spanish tagger on confirmed names (#5536).

## KG Entity Inspector — Design Spec

> Design-led spec (Testing Constitution, #4623, milestone Knowledge Graph). The
> creative director owns this intent; tests enforce it; code makes the tests pass.
> One line per behavior; each maps to a pinning test cited by name in the test's
> docstring.
> Status: APPROVED (option a). F2+F3+F5 landed (eb5b868c6, 7ee417fbc, 1eb9b9557).
> Spec-audit 2026-09-13 retagged stale [BROKEN] lines to [OK] + added test citations.
> TEST GAPS now pinned (2026-09-16) in
> `Tests/Unit/general/Views/Inspector/EntityInspectorPinningTests.swift`:
> F3 `statements.loads-via-store` (`entityLoadRoutesThroughStoreScope` +
> `digestLoadsViaClaimStore`) + `statements.resyncs-on-change`
> (`digestObservesChangeToken` + `storeExposesChangeToken`);
> `select.routes-to-entities-tab` (`focusRoutesToEntitiesTab`);
> `select.never-another-entity` + `rekey.on-focus-change`
> (`entityArmRekeysAndClearsOnFocusChange` + `digestStatementsRekeyOnEntity`);
> `xsurface.same-line` (`sameLineAcrossSurfaces` + `surfacesRouteThroughOneComposer`).
> Field-based builder migration is a follow-up.
>
> Tags: **[OK]** behaves this way today · **[BROKEN]** regression, code contradicts
> the line · **[GAP]** intended behavior never built. Untagged = design intent whose
> current state is not yet pinned either way.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

### Intent (the design)

An entity is a *name*; its statements are what the library knows about it. Selecting
an entity — in the Entities collection table, the ontology list, the force graph, or
a document's Entities tab — shows THAT entity in the inspector: its statements (the
subject–verb–object claims where it is subject or object), each with where it was
said, and each statement is a door back to its source with the passage lit. The
inspector never shows "No selection" while an entity is focused, and it never shows
a different entity's statements than the one focused. A statement reads and behaves
the same wherever it renders — the inspector, the ontology card, the digest — one
line composer, one anchor builder, one source cursor.

Surfaces: `DocumentInspector` (+`Sections`), `DocumentInspectorEntitiesTab`
(`entityDetailPane` → `EntityDigestContent`), `KnowledgeGraphInspectorSection`,
`KGFocusState`, `ClaimStore`, `ClaimSourceRequest` → `ClaimSourceNavigationState` →
`ContentView.handleOpenClaimSource`.

### Behaviors (each → one pinning test)

#### A. Selection → focus → inspector

- `kg.entity.select.focuses` — [OK] selecting an entity anywhere (entities table,
  ontology list, force graph, Entities tab row) sets `KGFocusState.focusedEntityId`
  to that entity and clears any focused claim. Pinned: `KGFocusStateTests`
  (`Tests/Unit/general/Models/KGFocusStateTests.swift`).
- `kg.entity.select.inspector-shows-entity` — **[OK]** (F2 landed, eb5b868c6) while an
  entity is focused the inspector shows that entity, even when no document is selected
  (the Entities collection and the Knowledge Graph mode select an entity, not a file).
  Was: fell to `emptyState` ("No selection") because its `document` was nil. Pinned:
  `DocumentInspectorArmTests`
  (`Tests/Unit/general/Views/Inspector/DocumentInspectorArmTests.swift` — the extracted
  pure `DocumentInspector.inspectorArm(...)` decision).
- `kg.entity.select.routes-to-entities-tab` — [OK] when a document IS shown, focusing
  an entity switches the inspector to the Entities tab and selects that entity's row
  in the list. (`DocumentInspector.swift:98-102`, `syncSelectionToFocusedEntity`)
  Pinned: `fichero/Tests/Unit/general/Views/Inspector/EntityInspectorPinningTests.swift` (`focusRoutesToEntitiesTab`).
- `kg.entity.select.never-another-entity` — **[PARTIAL]** (#4802) (pinned by `EntityInspectorPinningTests`; test not run on this worker, M4 run pending) the entity pane shows the focused entity,
  or the empty state — never the previous entity's statements under a new header
  (the #965 class). Pinned by re-keying (section D): `EntityInspectorPinningTests`
  (`entityArmRekeysAndClearsOnFocusChange`).

#### B. Statements list

- `kg.entity.statements.loads-via-store` — **[OK]** (F3 code landed,
  7ee417fbc; pinned 2026-09-16) the entity's claims are fetched through
  `ClaimStore.loadClaims(forEntity:)` (the observable data layer), not a direct
  `entityService.listClaims` call from the view. Pinned: `fichero/Tests/Unit/general/Views/Inspector/EntityInspectorPinningTests.swift`
  (`entityLoadRoutesThroughStoreScope` — the store owns the entity scope;
  `digestLoadsViaClaimStore` — the digest prefers the store, keeping the direct fetch
  only as the no-store fallback).
- `kg.entity.statements.subject-or-object` — [PARTIAL] (implemented, unpinned;
  #4802, → #1775) the list contains every claim where the entity is subject OR object
  (`GET /api/claims?entity_id=…`), not only claims where it is the subject. → #1775: a PLACE
  entity should present "mentioned on [date]" for claims where it's the object of another
  subject's action, not a fabricated subject-statement (e.g. "Andagoya left at 7 AM" reads as
  the place doing the leaving) — this is a presentation/framing gap on top of the
  subject-or-object inclusion this behavior already tracks, not solved by inclusion alone.
- `kg.entity.statements.row-shows-svo` — [OK] each row renders the typed triple via
  `ClaimLine.text(...)` with the focused entity as `groupSubject`, so its own name is
  omitted when redundant and kept when the claim is about someone else; a claim with
  no triple falls back to its text. Pinned: `fichero/Tests/Unit/general/Models/ClaimLineTests.swift`. Cross-ref: this is the ONE
  live renderer that already gets the subject right — `kg-readable-representation.md`'s
  `kg.read.render-uses-claim-subject` names it as the proof that the biography renderer's
  literal "they" (a different renderer, same screen) is fixable with the same pattern.
- `kg.entity.statements.row-shows-source-label` — **[GAP]** (#4802) each row names where it was said:
  the source document's display name and page label when known; "Source <id>…" only
  when the document cannot be resolved; never an empty badge.
- `kg.entity.statements.sorted-newest-first` — [PARTIAL] (implemented, unpinned;
  #4802) rows are ordered newest-first (`createdAt` descending), matching the
  ontology detail panel.
- `kg.entity.statements.resyncs-on-change` — **[OK]** (F3 code landed,
  7ee417fbc; pinned 2026-09-16) the list refreshes when any claim mutates anywhere
  (`ClaimStore.changeToken`), so an edit, merge, delete or curation change on another
  surface is visible here without reselecting. Pinned: `fichero/Tests/Unit/general/Views/Inspector/EntityInspectorPinningTests.swift`
  (`digestObservesChangeToken` — the digest re-loads on a token bump;
  `storeExposesChangeToken`); the token movement itself is pinned by
  `fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift`.
- `kg.entity.statements.loading-state` — **[GAP]** (#4802) while claims load, a progress indicator
  shows and no stale list from a previous entity is visible.
- `kg.entity.statements.list-uses-full-height` — **[BROKEN]** (#4888) seen live 2026-09-19: an entity with 51 claims shows a list far too short for that
  count, in a hand-built layout distinct from the Entities/Claims tables (screenshots 9.25.12
  "Source Annotations," 9.26.38). Expected: the statements list takes the full available
  height and is built from the SAME table-list component `kg-tables.md` already specs, not a
  custom, independently-sized view.
- `kg.entity.rows-wrap-a-syllable-per-line` — **[BROKEN]** (#4889) seen live 2026-09-19 (screenshot 9.28.45): grouped rows in the document Inspector's
  Knowledge tab wrap text a single syllable per line — a layout bug, not a font-size question
  (distinct from #4388's serif-headline finding, same general area).

#### C. Statement → source (click-through)

- `kg.entity.source.row-click-navigates` — [OK] selecting a statement row posts a
  `ClaimSourceNavigationRequest` on the window's `ClaimSourceNavigationState`; the
  shell resolves the page child to its parent, selects it, and scrolls the reader to
  the page (`handleOpenClaimSource`). Pinned: `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`.
- `kg.entity.source.highlights-span` — [OK] a claim with a recorded non-empty
  character span (`sourceCharStart < sourceCharEnd`) highlights that passage. Pinned:
  `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`.
- `kg.entity.source.highlights-region` — [OK] a claim with a recorded region
  (`sourceAnchor.rect`, four values) and no span highlights that bbox on the page
  image. Pinned: `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`.
- `kg.entity.source.page-only-no-highlight` — [OK] a claim with a document but no
  span and no region opens the page and draws NO highlight (never approximate a
  location — `ClaimSourceRequest.Precision.pageOnly`). Pinned: `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`.
- `kg.entity.source.no-document-no-navigation` — [OK] a claim with no source
  document produces no request; the row is inert rather than navigating to nothing.
  Pinned: `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`.
- `kg.entity.source.one-anchor-builder` — **[OK]** (F5 landed, 1eb9b9557; field-based
  builder migration is a follow-up) every entity-statement surface builds its request
  through the precision-aware builder, so no two surfaces disagree about whether a
  highlight is drawn for the same claim. Pinned: `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift`
  (`sameAnchorAcrossBuilders` — calls both builders on fixture claims and diffs
  outputs — the cross-surface invariant).
- `kg.entity.source.open-entity-is-search` — [PARTIAL] (implemented, unpinned;
  #4802) OPENING the entity itself (double-click / "Open") is the scoped mention
  search, not a jump to one arbitrary claim's page (ruled 2026-09-05, option A). An
  entity has no page; its statements do. This is why no `EntitySourceRequest` type
  is proposed — see Findings F6.
- `kg.entity.source.crop-shown-for-any-bbox-item` — **[GAP]** (#2105, fold from legacy
  milestone "Inspector View"; #1643, redirected from the legacy "UX - Library & Reading
  Surface" milestone while folding `library-view-modes.md`'s pass 2 — the same ask, "reveal
  entity/claim region on the source image," spanning canvas, WebKit reader, and inspector)
  the same "show me the source" affordance the entity-statement
  rows already have (`kg.entity.source.highlights-span`/`.highlights-region`) should extend to
  ANY bbox-anchored item — a face, an annotation, a transcribed line — not only a claim, and
  should show the actual CROPPED source image inline, not only highlight the region on the
  full page. Verified at HEAD: the component this needs already exists —
  `Views/Inspector/SourceSnippet.swift` renders a cropped `SourceCropRequest`, consumed by
  `Views/Inspector/SourceProvenancePopover.swift` — but that popover has ZERO call sites
  anywhere in `fichero/fichero/`. Built, never mounted: the same defect class as the dead
  `EntitySourceGroupsView` this spec already tracks in section F below. Re-mounting it against
  the entity-statement rows (and, per #2105, faces/annotations once they have their own
  inspector presence) is the gap, not writing the component again.

#### D. Empty state and re-keying

- `kg.entity.empty.no-claims` — **[OK]** an entity with zero claims shows "No statements
  about <name> yet" (not a blank pane, not a spinner, not the previous entity's
  rows). Pinned: `EntityDigestStatementsStateTests`
  (`Tests/Unit/general/Views/Inspector/EntityDigestStatementsStateTests.swift` — pure
  `EntityDigestContent.statementsState(...)`).
- `kg.entity.empty.load-error` — **[GAP]** (#4802) a failed load shows the error inline with a way to
  retry; it does not fall back to a stale list.
- `kg.entity.load-failure-names-its-reason` — **[PARTIAL]** (implemented and tested,
  f47f4b60d; #4850 still open pending close) when the ENTITY itself fails to load (distinct from `kg.entity.empty.load-error` above, which is about the
  statements list failing once an entity is already showing), the inspector names WHY — not
  found, could not decode, engine unreachable — with a Retry, and a cancelled load (the user's
  selection changed mid-fetch) is never shown as a failure. `DocumentInspector
  .EntityInspectorArm`'s `.task(id:)` now checks `Task.isCancelled` first, logs the typed
  error with the entity id and library path, and shows that reason instead of the old generic
  "Entity Unavailable." Pinned: `DocumentInspectorArmTests.testARealFailureNamesTheLibraryAndTheCause` (the reason names the
  library and the cause) and `.testACancelledFetchIsSupersededNotFailed` (a cancelled fetch is never
  a failure), driving `EntityArmLoad.run`; `.testASuccessfulFetchIsLoaded`. Not pinned: the typed
  error log line.
  Still open, not decided here: what Preview and Reader should show for a selected entity —
  today both say "No selection" regardless.
- `kg.entity.focus-uses-the-bare-id` — **[PARTIAL]** (implemented and tested, f47f4b60d;
  #4850 still open pending close) the id that reaches
  `KGFocusState.focusEntity(entityId:)` and the id the inspector requests is the entity's own
  bare id — never the composite outline-row id a table's `Item.id` is minted as. Was BROKEN:
  `EntitiesTableView`'s row identity is `<documentId>:entity:<entityId>`
  (`LibraryOutlineNode.swift:100`), and two handlers fired on one selection change — the
  table's own `.onChange` opened the entity with the real, bare id, while `ContentView
  .handleBrowserSelectionChange` separately called `kgFocusState.focusEntity(entityId:)` with
  the COMPOSITE id, racing to decide which one won. Fixed:
  `LibraryOutlineNode.parse(nodeId:)` splits the composite id from the RIGHT (a document id
  may itself contain colons) and `handleBrowserSelectionChange` classifies the row FIRST — an
  entity row extracts and focuses the bare item id, a claim row returns early and never
  reaches the document-promotion path at all. Pinned:
  `EntityClaimSelectionClassifyTests` (`"an entity row focuses the BARE item id, never the
  composite outline id (#4850)"`, `"a claim row never reaches the document-promotion path
  (#4850)"`).
- `kg.entity.focus-is-per-window` — **[PARTIAL]** (implemented and tested, f47f4b60d;
  #4850 still open pending close) each window owns its own
  entity focus — a click in one window's Entities table never drives a DIFFERENT window's
  Inspector. Was BROKEN: `ContentView.kgFocusState` was `@Environment(KGFocusState.self)`,
  resolving to one process-wide `KGFocusState.shared` every window injected. Fixed:
  `ContentView` now holds `@State var kgFocusState = KGFocusState()`, one instance per window.
  The one deliberate exception: "Open in New Window" (a separate, already-closed feature)
  still needs a ONE-SHOT handoff of the initial focus, since the new window's own
  `KGFocusState` doesn't exist until the window finishes opening — `KGFocusState.shared` is
  repurposed as exactly that, a single-value mailbox written once by the opener and consumed
  once by the new window's first appearance, cleared on consumption so a third window opened
  later never inherits a stale handoff. Pinned: `KGFocusStateTests.testContentViewOwnsItsOwnPerWindowKGFocusState`,
  `KGFocusStateTests.testHandOffToNewWindowIsConsumedByTheReceivingWindowOnly`,
  `KGFocusStateTests.testHandOffIsClearedAfterConsumingSoAThirdWindowGetsNothing`,
  `KGFocusStateTests.testConsumePendingHandoffIsANoOpWhenNothingIsPending`.
- `kg.entity.rekey.on-focus-change` — **[PARTIAL]** (#4802) (pinned by `EntityInspectorPinningTests`; test not run on this worker, M4 run pending) the statements view is keyed on
  `focusedEntityId` (`.task(id:)`), so changing focus re-fetches and the list
  belongs to the new entity; the old list is dropped, not appended. Pinned:
  `EntityInspectorPinningTests.entityArmRekeysAndClearsOnFocusChange` +
  `.digestStatementsRekeyOnEntity`.
- `kg.entity.rekey.clear-focus-clears-pane` — **[GAP]** (#4802) when focus clears (`KGFocusState.clear`,
  selection emptied) the entity pane goes away and the inspector returns to its
  document (or the ordinary empty state).

#### E. Cross-surface invariant

- `kg.entity.xsurface.same-line` — **[GAP]** (#1936) the same claim renders the same statement line in
  the inspector entity pane, the ontology `ClaimSummaryCard`, and the entity digest:
  one composer (`ClaimSummaryCard.svoTriple` + `ClaimLine.text`), tested once as an
  invariant over a fixture claim set, not per surface. Pinned:
  `EntityInspectorPinningTests.sameLineAcrossSurfaces` (composer invariant) +
  `.surfacesRouteThroughOneComposer` (no surface hand-rolls its own). → #1936 is the origin
  report (ontology view vs. interpretation view render the same claims/entities differently,
  citations shown on some surfaces but not others) that this composer invariant answers on the
  claim-LINE side; whether citation VISIBILITY itself is now consistent across every surface
  named in #1936 was not re-audited in this pass — kept open rather than assumed closed.
- `kg.entity.statements.list-container-native` — **[GAP]** (#1906) the KG-claims inspector
  section uses a per-kind `DisclosureGroup` container, not a native `List(selection:)` — a
  faithful swap needs the two paradigms (disclosure grouping vs. flat selectable list)
  reconciled, build-verified, not just visually similar.
- `kg.entity.xsurface.same-anchor` — **[OK]** the same claim yields an identical
  `ClaimSourceNavigationRequest` (document, page, span/bbox, precision) from every
  surface — the one-builder line above, asserted as an invariant. Pinned:
  `fichero/Tests/Unit/general/Models/ClaimSourceRequestTests.swift` (`sameAnchorAcrossBuilders`).

#### F. Unreachable since the KG browser retired (#4828) — awaiting a re-mount-or-retire decision

`EntityDetailView` lost its only entry point when the KG sidebar mode retired; a section-by-
section audit found most of it superseded by this inspector already (history, the claims
block, kind hide/show, mentions/biography), but five capabilities exist NOWHERE else in the
app and are KEPT (not dead code), pending a decision on where each re-mounts. All stay [GAP]
until re-mounted and tested against the new location.

The Inspector's "Suggested" section (what Fichero suggests for the selected entity, with reasons, Accept, Reject…
and Not Now) is `kg.predict.inspector-suggested-section` in `kg/kg-predictions.md`; the head lines for an entity's
kinds are `ontology.shown.kinds-on-the-entity` in `kg/ontological-layer.md`. Neither is restated here.

- `kg.entity.notes` — **[GAP]** (→ #4828, → #1682) notes attached to an entity — add / list /
  delete (`EntityDetailView+Notes.swift`'s `EntityNotesSection`). → #1682: `EntityDetailView+
  Notes` constructs `NoteService` directly instead of taking the current `APIClient`'s
  `libraryPath`, the same class of stale-library-path bug fixed elsewhere for other panels —
  a concrete pre-existing BUG in the code this behavior's re-mount will inherit if not fixed
  first.
- `kg.entity.alias-editing` — **[GAP]** (→ #4828) list/edit an entity's aliases
  (`EntityDetailView+Sections.swift`'s `aliasesSection`).
- `kg.entity.raw-metadata-editing` — **[GAP]** (→ #4828) view AND edit an entity's raw metadata
  as JSON (`EntityDetailView+Sections.swift`'s `metadataSection`,
  `EntityDetailView+Metadata.swift`'s `saveMetadataJSON`).
- `kg.entity.authority-link-create` — **[GAP]** (→ #4828) link an entity to an external
  authority record. This inspector can DISPLAY a past authority-link audit event already, but
  nothing anywhere can CREATE one any more — `EntityDetailView+Metadata.swift`'s
  `authorityLinkButton`/`EntityAuthorityLinkSheet` is the only place that ever could. Coupled
  to Wikidata enrichment (`kg/kg-enrichment.md`, → #4759) — the enrichment sheet's own
  comment says it builds on the authority link, so the two should re-mount together, not
  independently. Where it re-mounts: the entity card, as `kg.render.authority-link-is-confirmed-or-rejected`
  and `kg.render.enrichment-is-reachable-from-the-card`, built in `kg-rendering.md` Step 1.3.
- `kg.entity.claims-grouped-by-source` — **[GAP]** (→ #4828) group an entity's claims by their
  source document (`EntitySourceGroupsView.swift`, the `sourceGroupsMode` toggle in
  `EntityDetailView+Claims.swift`).

#### G. Entity ↔ library cross-navigation and the Map tab
- `kg.entity.click-filters-library` — **[GAP]** (#1789) clicking an entity in the inspector
  should drive the LIBRARY view to the documents that mention it (entity-as-filter) — the
  reverse direction of `kg.entity.select.focuses` above (which goes library-selection →
  entity-focus); this is entity-focus → library-filter, not yet built.
- `kg.entity.map-tab.plots-locations` — **[PARTIAL]** (#1780, #1754, → #5037; retagged 2026-11-20
  from [GAP] after reading the code) a Map tab plotting placed statements geographically, and
  its sibling Timeline. Built: `KGMapView` and `KGTimelineView`
  (`Views/Library/ViewModes/Graph/`) read `claimGeo` and `timeStart` from claims and draw stated
  values solid and inferred ones hollow. Their one host is the Reader's view of ONE document
  (`DocumentKGSurface.swift`); nothing mounts them for an entity or in this inspector, and a
  place entity's own coordinates are not plotted. Depends on `kg-enrichment.md`'s
  `kg.enrich.geocode-place-entities` for coordinates. How the entity card should carry When
  and Where: `kg-rendering.md` section D.
- `kg.entity.map-tab.temporal-geo-filter` — **[GAP]** (#1203) extends the Map tab above with
  sort-by-date and filter-by-time-range controls once the tab itself exists.
- `kg.entity.detail-uses-semantic-fonts` — **[GAP]** (#4388) the entity detail view renders a
  headline in `.system(size: 32, weight: ...)` (a hard-coded serif size), violating the
  semantic-system-fonts rule (`.title`/`.body`, never `.system(size:)`) — a straightforward
  fix once someone is in this file, not a design question.

#### Legacy milestone fold — redirects (#151 Inspector View - Knowledge, #166 Inspector View)

Of the seven open issues in these two legacy milestones, only `kg.entity.source.crop-shown-
for-any-bbox-item` above (#2105) is actually this spec's subject — the entity focus/statements/
source pane. The rest were re-read against this spec's real intent and moved elsewhere rather
than forced in:

- **#3254** (bibliography/citations hand-rolled URLSession transport) → `docs-citations-
  bibliography.md`; this spec has no bibliography surface.
- **#3094** (merge mojibake libraries — union notes/annotations/entities after a document+files
  merge) → `kg-tables.md`; entity/library merge mechanics live there (see
  `kg.merge.repoints-subject`), not in the inspector's display of an already-focused entity.
- **#972** (Core ML on-device personalization for merge/curation decisions) → `kg-enrichment.md`;
  it is a learned-ranking proposal for the curation/review-queue loop, not an inspector
  display behavior, and its own text defers it pending a corpus.
- **#379** (0.1.0-era "advanced graph exploration and interpretation views") → `hermeneutic-
  layer.md`; "argument clusters, interpretation pivots, evidence trails" is that spec's model
  (`Interpretation`/`PatternInstance`), not the entity pane's. This is an old, broad EPIC
  issue — not called superseded, but its acceptance criteria substantially overlap behaviors
  already tracked elsewhere (this spec's own `kg.entity.source.*` already covers "evidence
  drill-down always reaches source").
- **#1474** (Workflow-Run History inspector tab) → `workflows.md`; a per-document run-history
  tab is a workflow-run-history behavior wearing an inspector-tab costume, not an entity/claim
  concern.
- **#4422** (Attributes strip: show none by default, entities as lozenges, prototype-driven
  visibility) — **left in its legacy milestone (#166), flagged for maintainer triage.** This is
  the Document Inspector's general Attributes tab, not the entity-focus pane this spec covers,
  and no existing spec owns "what attributes does a document show and who decides" (the
  Tinderbox-style prototype-inheritance model it asks for is the same territory as the
  `cascading-attribute-resolution` idea noted as FUTURE work, not yet a spec). Needs a home
  decided before it can be tagged from any spec's real subject.

### First wave to pin (proposed — awaiting the creative director)

1. `kg.entity.select.inspector-shows-entity` (F2) — the live complaint: click an
   entity, inspector says "No selection".
2. `kg.entity.statements.loads-via-store` + `resyncs-on-change` (F3).
3. `kg.entity.source.one-anchor-builder` + `kg.entity.xsurface.same-anchor` (F5).
4. `kg.entity.rekey.on-focus-change` + `kg.entity.empty.no-claims` (D).

Everything else is the larger design, pinned in later waves.

### Design decision needed (creative director)

Where does the entity pane live when no document is selected? Two honest options:

- **(a) Entity arm on `DocumentInspector`.** When `document == nil` and
  `kgFocusState.focusedEntityId != nil`, render the existing `EntityDigestContent`
  (header · biography · appears-in · statements) for that entity — the inspector's
  own entity surface, already anchoring to source. Smallest change; one entity view.
- **(b) Filter the KG tab.** Key `KnowledgeGraphInspectorSection` on
  `focusedEntityId` and show only that entity's claims. Rejected as primary: that
  section is the *document's* graph (`documentKnowledgeGraph(documentId:)`), it has
  no document to load when a collection is selected, and it would mean a second
  entity-statements renderer beside `EntityDigestContent`.

Recommendation: **(a)**, with `EntityDigestContent`'s claim load moved onto
`ClaimStore.loadClaims(forEntity:)` so the pane and the ontology panel read the same
scope, and its rows kept on `ClaimSourceRequest.request(for:)`. The issue's proposed
`EntitySourceRequest` is not needed (F6).

### Findings (code evidence)

Paths relative to `fichero/fichero/`.

- **F1 — Entity → statements → source is already wired INSIDE a document.**
  `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Rows.swift:56-59`
  (`entityDetailPane`) renders `EntityDigestContent` for the selected entity;
  `Views/Inspector/Knowledge/EntityDigestView.swift:679` loads
  `listClaims(entityId:)`; provenance rows post `ClaimSourceRequest.request(for:)`
  to `claimSourceNavigationState` at `:513-518`, biography sentences at `:345-351`.
  `Views/Inspector/Document/DocumentInspector.swift:98-102` switches to the Entities
  tab on `focusedEntityId`; `DocumentInspectorEntitiesTab+Actions.swift:22-28`
  selects the focused row.
- **F2 — No entity arm when no document is selected (the defect).**
  `Views/Shell/ContentView/ContentView+StateEvents.swift:140-149`: for the Entities
  collection (`isEntityLibrarySelection`) a selection focuses the entity and sets
  `detailDocument = nil`. `ContentView+StateSelection.swift:25-75` (`inspectorDocument`)
  then has no grid doc, no page focus, no sidebar folder (a KG collection is not a
  folder) → nil. `DocumentInspector.swift:85-89` renders `emptyState` ("No selection",
  `:147-152`). Same path from the force graph
  (`Views/Library/ViewModes/Graph/Ontology/ForceDirectedGraphView+Render.swift:107`) and
  the ontology list (`OntologyBrowser+List.swift:99`). `LibraryView+Selection.swift:319-326`
  tries to root `detailDocument` on a source document but only when that document is
  in the current listing — never true for a KG collection.
- **F3 — Digest bypasses the store and never resyncs.** `EntityDigestView.swift:670-690`
  calls `entityService.listClaims` directly and has no `claimStore.changeToken`
  observer (grep: 0 hits in that file). Contrast `OntologyBrowser+Detail.swift:38-47,
  73-90`, which loads via `claimStore.loadClaims(forEntity:force:)` and resyncs on
  `changeToken`. `ClaimStore.loadClaims(forEntity:)` is at `Models/ClaimStore.swift:104-115`;
  `changeToken` at `:65`.
- **F4 — The KG inspector section is document-keyed, not entity-keyed.**
  `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection.swift:170`
  (`.task(id: documentId)`), `+Actions.swift:52-61` (`documentKnowledgeGraph(documentId:)`).
  It reads `kgFocusState` only to WRITE focus (`+Actions.swift:32-48`), never to filter.
  Keying it on `focusedEntityId` would require a document it does not have in the
  collection case — the reason option (b) is rejected.
- **F5 — Two anchor builders.** `Models/ClaimSourceRequest.swift:54-98` applies the
  precision rule (span > region > page-only; zero-length span = absent; fields carried
  only at the earned precision). `Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift:530-563`
  (`openClaimSourceRequest`) forwards `charStart/charEnd` and `bbox` unconditionally,
  with no `destination` and no precision. Callers of the second: `ClaimSummaryCard+Details.swift:301,371,438,579`,
  `OntologyBrowser+Detail.swift:28`, `KnowledgeGraphInspectorSection+Views.swift:122,142`,
  `EntityKindRow+ClaimBlock.swift:422-424`, `DocumentKGWebPaneCoordinator{MacOS,iOS}.swift:516/501`.
  The consumer (`ContentView+StateEvents.swift:397-448`) forwards whatever it is given
  as `charStart/charEnd/bbox`, so the two builders can differ on whether a highlight is
  drawn for the same claim.
- **F6 — `EntitySourceRequest` is not needed.** An entity has no location; each
  statement does, and the statement rows already anchor via `ClaimSourceRequest`.
  Opening the entity itself was ruled to be the scoped mention search
  (`DocumentInspectorEntitiesTab+Menus.swift:248-262`, `openEntity`). Deriving one
  anchor for an entity from "its claims" would pick an arbitrary page — the
  approximate-location class `ClaimSourceRequest` exists to forbid.
- **F7 — Backend is sufficient.** `Services/EntityService+Entities.swift:109`
  (`listClaims(entityId:limit:)`) → `GET /api/claims?entity_id=…`; no server change.

Existing coverage (kept, all pass today): `fichero/Tests/Unit/general/Models/KGFocusStateTests.swift`
(focus transitions), `Models/ClaimSourceRequestTests.swift` (precision rule),
`Views/Inspector/SourceNavigationContractTests.swift` (request shape),
`Views/Inspector/InspectorNavigationScopingTests.swift` (per-window cursor),
`Views/Inspector/KnowledgeGraphInspectorSectionTests.swift` (routing sweep),
`Views/Library/ClaimSummaryCardTests.swift`. Nothing pins the inspector showing an
entity without a document, the store routing of the digest's claims, the empty
state, or the same-anchor invariant.

### Triaged from the backlog (2026-10-04)
- `kg.entity.claimstore-scope-is-per-window` — **[GAP]** (#4913) two windows on one library each focused on a different entity show their own entity's claims; ClaimStore holds one scope per library today, so the last loader wins.
- `kg.entity.appears-in.single-click-opens-the-page` **[BROKEN]** (#5007): a single click on a page in an entity card's Appears In list goes to that page, and the region highlighted for a diary entry covers exactly that entry, from its heading to its last line.

## Reviewing names and statements — the Mac review surfaces — Design Spec (#1677, #6280)

> Manual: TBD — a section, "Checking names and statements", showing a researcher how to go through a
> folder's people, places and institutions and its statements beside the page, accept, fix, merge or
> reject each in a press or two, work the flagged list, and see how far along the folder is.
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-10-29). The UX half of
> `kg-entities-and-statements.md` (owner, 2026-10-29: how a person reviews is a first-class
> question). Iterates on what the app has: the Document Inspector's Entities tab
> (`fichero/fichero/Views/Inspector/Knowledge/Entities/`), its entity arm and statements list
> (`kg-entity-inspector.md`), the Entities and Claims panes (`kg-tables.md`), the source
> click-through (`ClaimSourceRequest`), the per-window focus (`KGFocusState`), the pair queue and
> curation routes, and the bless, reject, rename, retype, merge and delete verbs the Entities tab's
> menus already offer. Retires in its favour the unmounted review sheets of #4828.
> Tags: **[OK]** · **[PARTIAL]** · **[GAP]** · **[BROKEN]**.

### Intent (the design)

A person checks a folder the way they read it: the page on the left, what was found on it on the
right, and one gesture per decision. Selecting a folder or a page opens the **review layout**:
Source (page image with the found names and statement spans marked, dashed until confirmed), Reader
(the text with the same marks), and the **review list** in the Inspector column: this scope's names
in three groups and its statements, each row with its state, its evidence and its verbs. The
**flagged list** sits at the top of the same column: what the engine was unsure of, with evidence,
one press to decide. A progress line says how far the scope is ("43 of 77 checked") and where to go
next. Everything is a key away; nothing opens a modal to do what a row can do in place.

### Prior art

Transkribus' tag review and Recogito's entity annotation (name on the text, a side panel to
confirm or relink), the Finder's inspector grammar this app follows (selection on the left,
detail on the right, verbs on the row), mail triage (one key per decision, the next item focused),
and nodegoat's reconciliation lists (candidate pairs with evidence, accept or reject).

### The layout

```
┌ Sidebar ─┬ Source (page image) ───────┬ Reader (text) ─────┬ Inspector ───────────────┐
│ Project  │ names and spans marked:    │ the same marks;    │ Review ▸ a test letter   │
│  Sources │ dashed = proposed,         │ click a mark →     │ 43 of 77 checked ▸ Next  │
│   Pg 06 ◀│ solid = confirmed,         │ row selected       │ ── Flagged (4) ─────────  │
│   Pg 07  │ hidden = rejected          │                    │ [merge?] A ≈ B  ✓ ⇄ ✗ ⏎  │
│          │                            │                    │ ── People (31) ──────────│
│          │                            │                    │ ● Name  3 pp  ✓ ✎ ⇄ ✗    │
│          │                            │                    │ ── Places (9) ───────────│
│          │                            │                    │ ── Institutions (6) ─────│
│          │                            │                    │ ── Statements (31) ──────│
│          │                            │                    │ ○ S — V — O  p.4  ✓ ✎ ✗  │
└──────────┴────────────────────────────┴────────────────────┴──────────────────────────┘
```

### Behaviors

#### A. Where review happens

- `review.layout-opens-from-a-folder-or-page` — **[GAP]** (#4978, #4886) selecting a folder or a
  page and choosing Review (sidebar row verb, the Knowledge menu, or ⌘⇧R) arranges Source, Reader
  and Inspector as above for that scope; the Inspector's review list is the folder lens of
  `kg.lens.folder-names` and `kg.lens.statements-of-a-scope`, one list, grouped: Flagged, People,
  Places, Institutions, Statements. Built: the Entities tab for one document, the panes; not
  built: the arrangement, the scope grouping, the flagged group.
- `review.marks-on-the-page` — **[PARTIAL]** (#5417, #2105) every name and statement in the list
  is marked on the page image and in the text at its span: dashed while proposed, solid once
  confirmed, hidden once rejected (`../ui/layers-on-the-source.md`); selecting a row lights its mark and
  scrolls both to it; clicking a mark selects its row. Built: the claim span click-through
  (`ClaimSourceRequest`, span > region > page); not built: marks for every row, the state styles,
  mark → row.
- `review.row-shows-its-evidence` — **[GAP]** (#2020, #4802) a name's row shows its canonical
  form, its forms as written, the pages in this scope that name it, its state, who made it, and a
  flag mark; a statement's row shows subject, verb and object as read, its date and place values,
  its page and line, and its state; hovering or pressing space shows the excerpt and the cropped
  line image (`SourceSnippet`, re-mounted).

#### B. One press per decision

- `review.verbs-in-place` — **[PARTIAL]** (#1888, #4691) the verbs are on the row and in the
  menu: for a name, confirm (✓), edit (✎: canonical form, type, given names, surnames, role note,
  place type, parent place), merge into… (⇄, a picker of same-type names in scope with the
  unmistakable candidates first), reject (✗), skip; for a statement, confirm, edit (subject from
  the scope's names, verb, object, date, place), reject, skip. Edit is inline in the row, never a
  sheet; a destructive verb on many rows confirms once. Built: bless, reject, rename, retype,
  merge and delete on the Entities tab's menu; edit claim via a sheet; not built: inline edit,
  statement confirm from the row, the field set.
- `review.keyboard-flow` — **[GAP]** (#4794) with the list focused: ↑↓ move, ⏎ or Y confirm, N
  reject, M merge into…, E edit (⎋ cancels, ⏎ saves), S skip, ⌘Z undo the last decision, ⌘⌫
  delete, ⌘A select all shown, space shows the evidence, ⌥⏎ opens the source page; a decision
  moves focus to the next unchecked row in the same group; the same keys work in the Flagged
  group.
- `review.decision-is-one-audited-action` — **[PARTIAL]** (#5129, #4864) each verb is one engine
  action (the existing entity curation batch, `claim.transition`, `review.accept`,
  `review.reject`, `entity.merge`, `entity.update`), audited with the real actor, undone by ⌘Z
  from the same list; the row updates in place and the mark on the page follows; the engine's
  undo is built, the menu's is not (#5129).
- `review.merge-failure-is-said` — **[GAP]** (#5129) when a merge from the entities table's
  "Merge N duplicates" fails, the person sees a plain sentence saying it failed and why, and the
  selection stays; the row set is unchanged. *Test:* an `EntityStore` unit test with the merge
  route answering an error: the store exposes the sentence and the entities are unchanged.

#### C. The flagged list

- `review.flagged-at-the-top` — **[GAP]** (#1677, #6280) the Flagged group lists this scope's
  items from `kg.lens.to-review`: a merge proposal (two names side by side: forms, pages,
  excerpts; ✓ merges into the first, ⇄ swaps which survives, ✗ rejects, S skips), a merge made by
  rule (undo), a type in doubt, a name the extractor was unsure of, a date disagreement, an
  untyped access point; each with its evidence and the same keys; an item leaves on a decision;
  an empty group says so. Replaces the unmounted `ClaimReviewQueueSheet`,
  `ContradictionTriageSheet`, `EntityReconciliationSheet` and `HeuristicReviewSheet` doors.
- `review.same-person-pairs` — **[OK]** (#5340, #5545 → #7003) The Entities tab of the Inspector has a button
  (dev tier) that opens "Same Person?": `SamePersonPairsSheet`, driven by `SamePersonPairsModel`.
  *What the person sees:* each name pair the engine proposes (`GET /api/kg/review/pairs`) side by side, which stays and
  which joins it, with the maker, its score and the reason it gave; Same person, Different, Not sure. Same person is the
  audited `review.accept` merge and Different the audited `review.reject`, each one window step, so Edit › Undo takes
  it back and the pair returns. While the pairs are read the sheet says it is asking the server; an empty queue says no
  names are waiting; a failed read shows the reason with Try Again; a refused decision is an alert and the pair stays.
  *Acceptance:* `fichero/Tests/Unit/general/Models/SamePersonPairsModelTests.swift`. **Not built:** Not sure only sets the
  pair aside until the sheet closes, because the engine keeps no "cannot tell" state yet
  (`people.record.person-decides`); the lines each reason rests on are not shown, because the pair route returns the
  reason as one sentence and no stretch ids (`people.record.link-is-a-proposal-with-reasons`); only the first 100 pairs
  are read.
- `review.flag-count-in-the-sidebar` — **[GAP]** (#5413, #5508) a folder's row in the sidebar
  shows its flagged count; the project's row the total; an empty knowledge row offers the names
  step.

#### D. Progress

- `review.progress-line` — **[GAP]** (#6283) the Inspector header reads "N of M checked" for the
  scope (checked = confirmed, rejected or merged, by a person), per group on hover ("People 20 of
  31"), with Next jumping to the first unchecked row; the folder's row in the Entities pane and
  the catalogue's folder table show the same fraction; a scope fully checked says so and offers
  the next folder.
- `review.proposed-is-visible-everywhere` — **[GAP]** (#4636, #5417) a proposed (unchecked) name
  or statement is drawn as proposed wherever it appears: dashed mark, a hollow state dot in the
  list, "proposed" in the catalogue entry and in any export that includes it.

#### E. Statements beside their line

- `review.statement-opens-its-line` — **[PARTIAL]** (#4834, #4932) a statement's row is a door
  to its line: ⌥⏎ or a click on the page mark opens Source and Reader at the line with the span
  lit, at the precision recorded (span, region or page only, never approximated); a statement
  with no line says so and offers "tie to line" (pick the line in the Reader). Built: the
  precision-aware request from every surface; not built: the tie verb.
- `review.edit-subject-from-the-scope` — **[GAP]** (#4833) editing a statement's subject offers
  the scope's names (and "new name…"), writes `subject_entity_id`, and a date or place edit
  writes the value fields, never the subject slot.
- `review.findings-are-this-list` — **[GAP]** (#6957) the Research window's Findings view
  (`research.window.findings-in-the-sidebar`, `ui/research-agent.md`) is this review list scoped
  to one research folder, adding only a column for the finding's rung and one for its cost; skip,
  undo and "not sure" work as here. Accepting a document from Staged stays apart from accepting a
  statement here. *Tests:* ReviewListFindingsScopeTests.swift (the scope is one folder; the two
  added columns; no second list type).
- `review.no-bulk-accept-for-judgements` — **[GAP]** (#6957) ⌘A then confirm applies to verbatim
  statements only: an interpretation, a merge of two names, and a statement that contradicts a
  recorded one each take their own decision, stay selected and unchanged, and the bar says how
  many were left for one-by-one. *Tests:* ReviewNoBulkJudgementTests.swift (a mixed selection
  confirms only the verbatim rows).

#### F. Reviewed passes: variant names and non-entities are proposed, a person decides (#8362, #8363)

Both passes are defined once, in section M above (`kg.review.variant-names-merge-by-a-reviewed-pass`, `kg.review.non-entities-are-reviewed-out`); this section is how the review list shows them. Nothing in them changes a name until a person accepts it.

### Test matrix (legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | yes | grouping and order of the list; progress fraction; key → verb map; mark style by state | `fichero/Tests/Unit/general/Views/Inspector/` |
| Availability (Swift) | yes | every verb reachable from the row, the menu and the keyboard; the review layout from the sidebar and the menu | same |
| Visual / A11y | yes | `performAccessibilityAudit()` on the review list and flagged group; a screenshot of the layout | `fichero/Tests/UI/` |
| Backend (pytest) | yes | the scope route, the decisions, undo, the progress counts | `fichero-server/tests/unit/api/` |
| MCP / CLI | yes | the same decisions scriptable (an agent proposing, a person deciding) | `fichero-mcp/tests/test_mcp_generated.py`, `fichero-cli/tests/` |
| Click-around (Mac) | yes | select a folder → review layout → confirm a name with ⏎ → the mark turns solid and the count moves (navigation and rendering; verbs pinned at the action layer, per `kg-interactions.md`) | `fichero/Tests/UI/` |
| iPad | later | read-only review list | — |
| Load | yes | a folder of 200 pages and 3,000 rows: the list pages, keys stay instant (#5254) | `fichero-server/tests/perf/` |

### Open questions for the owner

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a named arrangement. **Review layout as its own saved workspace, or an arrangement of the current one?**
   Recommendation: a named arrangement (Review) the person can return to, per `../ui/panes-workspaces.md`.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: ⏎ confirms. **Confirm by default on ⏎, or require an explicit key?** Recommendation: ⏎ confirms; it is the
   common case, and ⌘Z is one key away.

## Knowledge Graph — The project gazetteer and the canonical name list — Design Spec (#5380)

> Manual: TBD — a section, "Places and names", explaining the project's gazetteer and name list:
> every way a place or person is written in the sources, the preferred form, the links to Wikidata
> and gazetteers, what was fetched from them, and how to merge, split or correct.
>
> **Folding (owner's direction 2026-12-15, #7819):** these eight behaviours keep their ids and move to
> `kg/entities-things-and-places.md`, section "Behaviours: places", when part 3 of that spec lands; until then they are
> defined here, with the four additions of that move already in.
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-10-03). Item 4 of the spec plan, the retired master plan of 2026-11-28 section 16.
> Builds on `kg-enrichment.md` (authority links, geocoding, the imported-versus-extracted layers),
> `kg-tables.md` (merge), `kg-readable-representation.md` (resolution that avoids bad merges),
> `../source/maps-and-georeference.md`, and the code in `knowledge/places.py` (a place's geometries
> over time) and `knowledge/linked_places.py`.

### Intent

A historian's archive names the same town five ways and the same man in three spellings across
forty years. Two things make the archive usable: **a gazetteer** of its places and **a canonical
name list** of its people and bodies, one of each per project, kept as good as the evidence allows.
Each entry holds every form the sources use, with the passages; a preferred form; links to the
world's authorities; and what those authorities add, kept apart from what the pages say.
Families searching the archive will find their people through this list.

### Prior art

- **World Historical Gazetteer** and the **Linked Places Format** (GeoJSON-LD with names, types,
  geometries and their time spans, and links): the interchange Fichero already reads and writes in
  `linked_places.py`.
- **Pleiades** (ancient places), **Getty TGN**, **GeoNames**, **Wikidata**: the authorities, each
  linked by its stable URI.
- **Authority files for people:** VIAF, Wikidata, and a project's own list (prosopographies keep
  variant spellings with their sources, and never merge without evidence).
- **Record linkage practice:** candidate pairs scored, then confirmed by a person; a merge is
  reversible and keeps both originals.

### The design

**An entry.** For a place: its forms as written (each with language, period and the passages it
occurs in), a preferred form, types (town, river, hacienda, parish), geometries over time with
their sources (`EvidentialPlace`), and links. For a person or body: forms as written, a preferred
form, roles and dates as attested, relations, and links. Every fact names its source.

**The preferred form** is chosen by a person, or by a stated rule where none has: the form the
project's authority link gives, else the most frequent form in the sources. The rule is shown
beside the form.

**Links are proposed, then confirmed** (`kg.entity.authority-link-create`): candidates from
Wikidata, WHG, Pleiades, TGN and GeoNames, ranked by name, type, place and period, each with its
evidence; a person confirms. A confirmed link can be undone.

**Enrichment from Wikidata and the gazetteers** fills in what the sources do not say (coordinates,
types, alternative names, dates of existence, a parent region) as claims whose source is the
authority and the date fetched, kept in their own layer (`kg.enrich.imported-vs-extracted-layers`).
They never overwrite what the pages say; where they disagree, both stand, marked.

**Merges and splits are proposals.** Two entries that look like one person or place are offered
for merging with the evidence for and against; nothing merges by itself. A merge keeps every form
and passage of both, and can be split again.

**How good it is, shown.** The list shows: how many mentions are linked to an entry, how many are
unresolved (a worklist), entries with conflicting coordinates or dates, likely duplicates, and
entries with no authority link. "As good as possible" is these numbers going down.

**Export:** Linked Places Format for the gazetteer; CSV and Excel for both lists; RDF with the
authority URIs; and the static site's place and name pages.

### Test matrix

To be filled at approval. Fixtures: places and people from the archive and the 1740 sale
records with known variant spellings, and their Wikidata and WHG matches.

### Decisions

- 2026-10-03 owner (#5380): Spec to write 4: one project-level gazetteer and one canonical name list, enriched from Wikidata and the gazetteers in kg/kg-enrichment.md, every enrichment a claim with its source, kept apart from what the pages say. (moved from the master plan of 2026-11-28, §16, #8514)

### Open questions

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Which authorities by default?** Recommendation: Wikidata and WHG for places; Wikidata and the
   project's own list for people; others added per project.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: as a recipe step, throttled. **Rate of automatic proposals:** propose links as mentions are found (in the background, as a
   recipe step), or only when a person opens the list? Recommendation: as a recipe step, throttled,
   because the worklist is what makes it improve.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the living and the recently dead are withheld by default. **Living people** in a public site (the archive's later records reach the 1980s): withheld by default
   under the rights record. Recommendation: yes, withhold the living and recently dead by default.

The eight behaviours of this file (`gazetteer.*`, `names.*`) are defined once, under "Behaviours: places (the gazetteer and the name list, folded in; ids unchanged)" above, with the four additions of that move in.
