# Entities, things and places — one picture of what a project holds, the life of each, where it is, how it speaks linked data, and whose it is — Design Spec (#7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places.md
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

This spec is one spec in five files: this index and four parts. It was split on 2026-12-15 because a single file
had grown past what one step of the builder may change. A reference anywhere to `kg/entities-things-and-places.md`
and a section, a ruling ("R7"), a line id (`etp.*`) or a step ("Step 4.1") is found through this table; no id, tag,
step number or Alpha row changed in the split.

| Part | File | Sections | Line ids it holds |
|---:|---|---|---|
| 1 | `kg/entities-things-and-places-1-picture-and-statements.md` | "Owner rulings 2026-12-15"; "Intent (the design)"; "What the person sees"; "The one picture"; "Lives of everything"; "From the page to a statement" | `etp.extract.*`, `etp.life.*`, `etp.para.*`, `etp.recipe.*`, `etp.screen.*`, `etp.statement.*`, `etp.taxonomy.*` |
| 2 | `kg/entities-things-and-places-2-views-and-automatic.md` | "What the person sees (part 2)"; "Making sense of it: views"; "Automatically, and where you look" | `etp.auto.*`, `etp.out.*`, `etp.predict.*`, `etp.review.*`, `etp.screen.*`, `etp.view.*` |
| 3 | `kg/entities-things-and-places-3-places-evidence-linked-data-rights.md` | "What the person sees (part 3)"; "Places"; "New kinds of evidence"; "Linked data"; "Searching the graph"; "Rights and permissions of cultural property"; "Screens for everything"; "Problems in the current plan"; "Consolidation" | `etp.arch.*`, `etp.authority.*`, `etp.ld.*`, `etp.lib.*`, `etp.model3d.*`, `etp.place.*`, `etp.rights.*`, `etp.screen.*`, `etp.search.*` |
| 4 | `kg/entities-things-and-places-4-stages-and-steps.md` | "Build order" | none (steps only) |

The rulings (R1 to R52) are in part 1, "Owner rulings 2026-12-15". The Alpha order (the table of rows) and every
Stage and Step are in part 4, "Build order". The acceptance, the matrices and the questions are below.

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

- 2026-12-15 owner (#7819): The knowledge graph, people and things are no longer after 1.0 or explicitly not in 1.0: they are worked on from Alpha, in two lanes of their own (the roadmap data (folded into the specs, #8514) phase knowledge). (moved from the master plan of 2026-11-28, §header, #8514)
- 2026-12-15 owner (#7819): The knowledge graph and the entity taxonomy come early: tier 6's knowledge milestones are worked beside tiers 1 to 5 from 2026-12-15, in their own lanes (the roadmap data (folded into the specs, #8514) phase knowledge); their order by step is the Alpha order table of this spec; this file still orders the milestones. (moved from the old build order, §Header, #8514)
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
