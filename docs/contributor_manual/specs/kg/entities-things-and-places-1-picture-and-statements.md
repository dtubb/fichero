# Entities, things and places, part 1: the rulings, the one picture, lives, and from the page to a statement — Design Spec (#7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places-1-picture-and-statements.md
> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 1 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

## Owner rulings 2026-12-15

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

## Intent (the design)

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

## What the person sees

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

## The one picture

### What an entity is sorted by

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

### What exists today (read at `6bb7e3a4c`, 2026-12-15)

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

## Lives of everything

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

### Worked examples, end to end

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

### Behaviours: lives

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

## From the page to a statement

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

### Prior art, and what is taken from each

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

### The shape of a statement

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

### Behaviours: the shape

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
  right-to-left word, a selection in the app and the same slice in the engine give the same two integers. *Built:* (audit 2026-12-20, #8183) the app's UTF-16 to code-point conversion, in two places (`ReaderMark.swift`, private, and `InspectorStatements.swift`); tested by `fichero/Tests/Unit/general/Models/ReaderMarkTests.swift`. (#7939) Promoting a highlight to a claim converts the highlight's UTF-16 offsets to code points for the claim's offsets and its `source_anchor`, and `core/utf16_offsets.py` says annotations are UTF-16 and claims code points; tested by `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_a_promoted_highlight_gives_the_claim_code_point_offsets`. (#7939) The one shared function, `CodePointOffset.of(utf16:in:)` (`fichero/fichero-core/Sources/FicheroCore/Claims/CodePointOffset.swift`), called by `ReaderMark.swift`, `InspectorStatements.swift` and `ReaderTextEdit.swift`, whose own copies are deleted; `ClaimSourceRequest.swift`, audited against it, forwards the engine's code points and measures none, so it does not call it. The acceptance line is tested on both sides: `fichero/Tests/Unit/general/Models/SpanOffsetConversionTests.swift` and `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_the_apps_selection_and_the_engines_slice_give_the_same_two_integers`. (#8184) At the Reader boundary the engine converts once, in `core/utf16_offsets.py`: the Reader slices JavaScript strings and DOM text, so `_claim_payload` (`api/routes/system/views.py`) sends each claim's span as UTF-16 units of the transcript it indexes (a claim with no span or no transcript keeps its offsets), and the review quotation in `annotation_groups` converts the annotation's UTF-16 selection to code points before slicing, so it shows the selected text after a supplementary-plane character; tested by `fichero-server/tests/unit/api/test_offset_unit_at_the_boundary_8184.py`. (#7939) A statement's anchor may not be empty: a claim whose offsets, `source_anchor`, `evidence_anchors` or `component_anchors` name `start == end` is refused by the model (`models/statement_anchors.py`, the model's after-validator) and by `PATCH /api/claims/{id}` with 422; a segment's anchor is not a statement's and keeps its empty span for a line read as blank (ruling 2026-12-26); tested by `fichero-server/tests/unit/api/test_anchor_offsets_are_code_points.py::test_a_statements_anchor_may_not_be_empty` and `::test_the_claim_route_refuses_an_empty_anchor`. *Test:*
  test_anchor_offsets_are_code_points.py; test_offset_unit_at_the_boundary_8184.py; SpanOffsetConversionTests.swift.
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

### The checks that hold for every source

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

### Extraction by a model, reviewed by a model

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
- `etp.extract.a-review-model-judges-each-statement-by-page` — **[PARTIAL]** (#7824; R43) after extraction a second
  model reads all the statements proposed for one page beside that page, in one call, and for each says **keep**,
  **fix** or **reject**, with its reason. A fix is a new set of quoted spans and readings and passes the same
  checks as a proposal: a fix that is not on the page is refused and the original stands as unreviewed. The
  verdict and the reason are stored and never asked again for the same page text, statement and versions. The
  review links short and repeated mentions, attributes reported speech and agency that is not a person's, and
  adds a relation the words imply, each as a reading with its span. The review also checks that every statement
  about a thing or a place is joined to it: where a passage concerns an entity and no role holds it, the review
  adds the role as a fix or flags "object not linked". *Use:* what the extractor got wrong is caught before a
  person spends time on it, and the person sees why. *Built:* `workflows/tools/statement_review.py`, run by `extract_svo_only` when the step's `review` input is on: one call per page, keep / fix / reject with a reason code and text stored on the statement (`review_verdict`, `review_reason_code`, `review_reason`, `review_key`) and, with a fix's text and a reject (which writes no row), per page in the library setting `statement-review.<page>`, so a re-run applies them again without asking; a reject is recorded with its reason in the run's summary; a fix passes the relation and grounding checks, else the original stands `unreviewed`; the same page text, statement and version is never asked again. *Not built:* linking short mentions, reported speech and implied relations as readings with spans, and a reviewer shown in the app. *Test:* `fichero-server/tests/unit/workflows/test_review_stage_by_page.py`.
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

### The pipeline is a recipe a person sees and changes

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

### Measured, never tuned to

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

### What the paragraph does with it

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

### A statement keeps its versions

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

### Extraction speaks the taxonomy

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

### Behaviours: colonial records, extraction and claims (cited from section M of `kg-entities-and-statements.md`)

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
