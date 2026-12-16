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
> review of the extraction and paragraph plan, with rulings R41 to R48, "Making sense of it: views" and "Automatically, and where you look"; the owner approves). This is the **umbrella** spec for entities: it gives the one picture and
> the one build order, and it owns only the lines no other spec owns. Every line a child spec owns stays in that
> child, with its id, its tag and its tests; this file points at it and never restates it. Nothing here is built
> unless tagged [OK], and nothing built is specified here as new.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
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

## Owner rulings 2026-12-15

The owner answered the twenty-one questions of this spec's first draft and ten more, the same day. Each is
written into the line it governs; this list is the record. "As recommended" means the draft's recommendation was
taken; three were changed (R7, R14, R15).

| # | Ruling | Where it is written |
|---:|---|---|
| R1 | The knowledge work gets **two lanes**, one on Fichero Server and one on the app. | `roadmap.yaml`, phase `knowledge` |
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
| R22 | **Alpha 1 has no fixed date.** It ships when the first taxonomy and knowledge screens land: kinds, cards, Suggested, the paragraph. (It was 20 December.) | `roadmap.yaml` phase-1; the Alpha order's first cut |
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
| R38 | **The tidy-ups are done:** the two card lines reworded, the two knowledge lanes leave `rotate:`, the two empty milestones are listed to close. | `kg/kg-entities-and-statements.md`; `roadmap.yaml`; the GitHub plan |
| R39 | **Alpha 1's Suggested shows the suggestions already built;** the new predictor replaces them later. | `etp.screen.suggested-shows-what-is-built`, Step 1.14; Alpha order rows 25, 89 and 90 |
| R40 | **Sensitive, and nobody there to ask: hold.** The outside look-up (or the export, or the answer) is skipped for that item, and the item goes on a "Waiting for You" list. | `etp.rights.sensitive-by-default-asks-first`, `etp.authority.nothing-restricted-is-sent-unasked`, `etp.rights.seen-and-set-in-the-app` |
| #7822 | **The paragraph says who says so** (owner's review of real output, 2026-12-15: "En 1736, sanó a un niño enfermo" stated as fact). Attribution, disagreement, agency that is not a person's as the source states it, the tables for French, Portuguese, Italian, German, Latin and Arabic, and lives in more than one language: first queued as four steps in the lane `kg-paragraph`; **restructured the same day** after the critical review: the extraction that feeds the paragraph is designed in "From the page to a statement" and its steps are Alpha rows 22.1 to 22.69, above the paragraph. | "Lives of everything", the parts table; "From the page to a statement"; Alpha order rows 22.8, 22.22, 22.25 and 26; Alpha 1's acceptance |
| R41 | **No human experts are available; this corrects R33.** Before 1.0 the CIDOC-CRM and Linked Art mapping and the Local Contexts handling each get **two independent AI reviews** (two separate sessions, neither shown the other's findings), and **machine validation in the tests**: the Linked Art JSON-LD shapes and the CIDOC-CRM RDFS. (The owner, 21:05: none available; the manager's ruling on how.) | `etp.ld.mapping-is-expert-reviewed-before-1-0`, Step 4.13 |
| R42 | **A matrix made elsewhere is read from a table of relations (CSV edge list) and from Graphviz DOT**, which matrix programs widely export; another format when a user brings a file. This settles R36's "most-used program". (The owner had no view; the manager's ruling.) | `etp.arch.matrix-imports`, Step 8.9 |
| R48 | **Automatic, and where you look.** "Should we be able to do lots of this automatically in the UX?" Yes. Adding sources runs the project's default knowledge recipe in the background (transcribe, extract, review, check, write), on a local model unless a cloud model was chosen and under the cap, with progress and an estimate; a re-run does only what changed and keeps every decision; a project setting says run everything automatically (the default), extraction only, or ask first. The results are where a person looks: the document's Inspector, an Overview page for every folder that updates as runs finish, the entity's page, and search. One review queue holds everything that needs a person, decided in bulk and undoable. A finished folder is announced with its counts. The Recipe Designer is optional: the defaults work unopened. | "Automatically, and where you look"; `etp.auto.*`, `etp.review.one-queue-for-what-needs-a-person`; Steps 11.60 to 11.67 |
| R47 | **A model may add a category when nothing fits; this supersedes the ruling of 2026-11-30 that a model proposes no category.** "It can invent if need be, or it's allowed to." Reuse comes first (the project's tree, then the starter trees it accepted); a new category is made only when neither fits, under the best parent, named in the project's language, marked "made by <model>, <date>, because <reason>" with the items that prompted it. It is usable at once and shown with a "proposed" mark; the person can accept, rename, merge, move or delete it (its members go back to the sources' word), all undoable and kept in the category's history. A project setting: models may add categories freely (the default), only with my approval, or never. Kinds stay the closed list. A person is never in a tree of things. | "Extraction speaks the taxonomy"; `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`; `kg/ontological-layer.md` (dated note; `ontology.things.categories-are-the-historians`); Steps 11.42, 11.68, 11.44 |
| R46 | **The six pages of the Temporalidades in the gold set go in the public repository** (decided by the manager, to whom the owner left it), labelled "uncorrected machine transcription", credited "Transcription: Fichero project (machine-read)", cited AGN Bogotá, Temporalidades SC.57 with signature and folio, with no personal name. | `etp.extract.gold-set-spans-domains-and-languages`; Step 11.7 |
| R45 | **The paragraph's frame: CLDR is the base; Grammatical Framework is a measured spike** (decided by the manager, to whom the owner left it; it settles #7822 point 17). CLDR gives dates, lists, numbers and plural rules for about a hundred languages, is maintained and already shipped, is freely licensed, and fits "the frame only, the source's words untouched". Grammatical Framework is adopted for a language only where the bake-off shows it helps. | `etp.para.the-frame-comes-from-published-locale-data`; Step 11.24 |
| R44 | **Deterministic views.** "We also want deterministic graphs, tables, etc. Ways to visualize this information. Make sense of data." Every view is derived from the statement graph by a query, with no model, and every cell, point, node and edge opens its statements and their words on the page: tables for each kind of event, charts, a pivot, the network, the timeline, the map, the matrix, the life of an entity and a view of disagreements; saved, placed on the canvas, and exported as an image, as CSV and as the SPARQL that made them. Built on what exists; nothing dropped. | "Making sense of it: views"; Steps 11.32 to 11.39; Alpha order rows 22.35 to 22.41 and 73.1 |
| R43 | **Extraction is by a model, into a richer statement shape, and a review model second-guesses it; Fichero is a general tool.** "Don't hand do stuff for any one source. Use models. Extract. Review. But we need richer kg." "We're making a generic tool." No hand-written rules or formulae for a source or a genre are the base of extraction. A model extracts events with roles, who says so, modality, denials, dates with precision and calendar, status and occupation as worded, things with quantity, material and condition, valuations as attestations, kinship, the hierarchy of places, the name as written, and the document's kind, folio and signatures; a review model, one call a page, keeps, fixes or rejects each statement with a reason. Genres are **guidance** in the prompt, on an open list a project extends (as strands are, R31), and coverage in the gold set; never code. Deterministic code is kept only for checks that hold for every source: grounding by offsets, reading dates, amounts and their arithmetic, the living-person check, and who proposed and reviewed. The parser tier that ships stays as an optional, cheap proposer. The gold set measures and is never turned into rules; it spans several domains and languages, the owner's own pages one part of it. A model on this Mac by default, a cloud model when the person chooses; what fits on a Mac with 8 GB is said. Nothing in the shape, the prompts or the paragraph assumes the owner's own corpora. **Language agnostic** ("Language agnostic."): extraction, review, the shape, the checks and the paragraph work for any language and script (Latin, Arabic and other right-to-left scripts, Chinese, Japanese and Korean, Cyrillic, Greek, Devanagari); the structure stored is language-neutral and the source's words stay as written in their own script; no code is English-only. And it is **in Fichero, the knowledge graph and the Recipe Designer** ("get it into fichero and the kg and recipe designer stuff"): the path is a recipe a person sees and changes, stage by stage, tries on a sample page, and compares. | "From the page to a statement"; Steps 11.1 to 11.31; Alpha order rows 22.1 to 22.69 |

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
| The page (sections of sourced lines; no model prose) | `kg/people-and-lives.md` section C and I; as text, `kg/kg-paragraph-realisation.md`. **The paragraph says who says so** (#7822): what a source states is attributed to it ("según el libro de milagros, sanó a un niño"), never stated as fact; agency that is not a person's is always attributed (R11); where sources disagree the paragraph says so in one sentence; names are said once and then shortened without guessing a gender; and it is written from tables for Spanish and English, and for French, Portuguese, Italian, German, Latin and Arabic, including a life whose sources are in more than one language. These are that spec's lines (its Stages 2 and 3; doubt as attribution is its Step 2.4, #6839), first queued as #7822's four steps; this spec restates none of them and puts them in the Alpha order (row 26). What the paragraph needs from extraction before it can do this (a statement that holds who says so, a label for each source, attribution that survives a person's confirmation) is "From the page to a statement", Alpha rows 22.1 to 22.69 |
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

- `etp.statement.evidence-and-reading-are-two-layers` — **[GAP]** (#7819) every part of a statement that comes
  from a source (subject, verb, object, each role, the date's words, the speaker, the status words, the amount)
  is a span: the stored text's id and level, a start and an end in characters, and the slice itself, which is
  never edited after it is read. Everything Fichero derives from a span (an entity id, a relation from the
  project's list, a normalised date, a number and a unit) is the reading, held beside the span with the rule,
  model or person that made it. A statement with a reading and no span is not grounded and is not written. *Use:*
  a historian reads "widow of" as a relation and opens the three words on the page that say it. *RDF:* the rows
  "The words a statement rests on" and "Statement (what is said)". *Test:* test_statement_evidence_and_reading.py.
- `etp.statement.the-shape-is-language-neutral` — **[GAP]** (#7819; R43) what a statement stores as structure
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
  with `skos:prefLabel` per language; every literal as written carries its language tag. *Test:*
  test_shape_is_language_neutral.py (one invented page each in Spanish, English, French, Portuguese, Arabic,
  Latin, and Greek or Chinese, through the same path).
- `etp.statement.an-event-with-roles-is-the-shape` — **[GAP]** (#7819) an act with more than two participants is
  one event and one statement per role, joined by the event's id; each role has its own span, the role as the
  source words it and, where the project has one, the project's role. A statement with one subject and one object
  needs no event. No stored statement is reshaped: an old triple reads as the two-role case. An adverbial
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
  out as "other" four times). *Use:* "sales with their seller, buyer, thing, price and notary" is one question,
  not five joins on guesswork. *RDF:* the rows "Role in an event" and "An event and the statement that states
  it". *Test:* test_event_roles_shape.py.
- `etp.statement.who-says-so-is-a-named-field` — **[GAP]** (#7819) a statement that a voice inside the document
  makes (a witness, a party, "it is said", "according to", a thing heard from another) carries that voice in
  `speaker_name`, `speaker_entity_id` and an `attribution_chain` step with the role reporter, each with its
  span; hearsay adds a step per voice, in order. A statement the document makes in its own voice has the
  document as its only asserter. These are the fields that exist; none is added. `epistemic_status` is never
  used to mean "someone else said this". *Use:* what the witnesses said the confraternity owned is searched and
  read as what the witnesses said. *RDF:* the row "A voice inside the document". *Test:*
  test_reported_speech_fills_attribution.py.
- `etp.statement.modality-is-its-own-value` — **[GAP]** (#7819) a statement carries one of: **stated** (the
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
- `etp.statement.a-date-keeps-its-words-precision-and-calendar` — **[GAP]** (#7819; #4936 and #3314 own dates in
  any calendar on a segment) a dated statement keeps the date as the source writes it (its span), the
  normalised span of time, the precision (day, month, year, decade, century, range, unknown) and the calendar
  the source counts in; a converted date keeps the original beside it; the document's own date
  (`claim_recorded_at`) is a second, separate value and is never printed as the date of the thing stated ("as of
  1900", not "in 1900"). A statement that dates a thing ("dated to the ninth century by its script") is a
  dated statement about the thing, with the method as the source words it. *Use:* a life is put in order by
  dates written in words, in a regnal year or in another calendar. *RDF:* the row "A time-span", with
  `fichero:calendar` and `fichero:datePrecision`. *Test:* test_statement_dates_shape.py.
- `etp.statement.status-and-occupation-as-worded` — **[GAP]** (#7819) the words a source uses for a person's
  status, occupation, office, legal condition, origin or tie to a place, and for a thing's condition, are
  kept as a quotation on the statement that uses them, dated by that source; Fichero puts no category on a
  person from them, and a historian's category stays the historian's (`ontology.things.categories-are-the-historians`,
  `kg.card.person-first-wording-in-every-view-and-export`). *Use:* every person a source calls by one word,
  between two dates, found by that word. *RDF:* `fichero:sourcesWord` on the statement, as today's row "The
  sources' own word". *Test:* test_status_as_worded.py.
- `etp.statement.a-person-listed-as-property-is-never-a-link-of-a-chain` — **[GAP]** (#7819; owner 2026-12-15, on
  `kg.card.enslavement-is-an-event-the-source-asserts`) a source may list people among goods, with a price. Each
  is a person, with the role "the person held" in an event the source asserts, the status as the source words it,
  and a record that the source listed them as property. Such a person is never the thing of a transaction, never
  the object in a chain of ownership, custody or location, never given a category of thing, and their price is in
  no sum of goods. This holds when a source sells them at auction: the sale is the source's event, the person is
  the person held with the status in the source's quoted words, and the paragraph says it of a person (in
  Spanish, "se remató a <name>, «<status as written>», por <amount>"), in the person-first wording of
  `kg.card.person-first-wording-in-every-view-and-export`. The role has its own id, `person_held`, in every kind
  of event; a model's answer that puts a person in a thing's role is corrected to it by the write path, and every
  list by role shows such a person under "person held", never under the thing sold (found 2026-12-15: a list by
  role showed people under "auction: object"). *Use:* the people of an estate are found as people, with what the
  source did to them said as the source's act. *RDF:* the event's role is the person held (a property-class
  role); no `crm:P24_transferred_title_of` is written with a person as its object. *Test:*
  test_person_listed_as_property.py.
- `etp.statement.an-image-is-a-thing-apart-from-whom-it-shows` — **[GAP]** (#7819; ruled 2026-12-09, a saint and
  an image are two records) a statue, a painting or a relic that a source lists, values, moves or bequeaths is a
  thing (kind object or image) with the source's words for it; whom it shows is a second record joined by a
  proposed link; a holy name used for a chapel, an altar, a feast day or a confraternity is the place, the
  date or the body, by its role in the sentence. No extractor makes a person of a line in an inventory. *Use:*
  "a Saint Joseph, carved, valued at eight pesos" is found among the chapel's things. *RDF:* the rows "Kind:
  image" and "A saint who was a person". *Test:* test_image_is_a_thing.py.
- `etp.screen.the-statement-shape-is-seen` — **[GAP]** (#7819, #7820) the Inspector's rows for a statement show,
  each only when the statement has it: who says so (the speaker and the chain of voices, in order), how it is
  said (reported, hearsay, conditional, intended, obliged), that it is denied with the source's own negating
  words, the other roles of its event, the date as written with its calendar and precision, status words in
  quotation marks, and what proposed and what reviewed it with the review's reason; every row opens its words
  on the page, and a model's review is drawn as a machine's, never with a person's mark. *Test:*
  StatementShapeInspectorTests.swift.

### The checks that hold for every source

These are the only deterministic code in the path, and each is the same for every language, genre and project.

- `etp.extract.grounding-is-a-verbatim-slice-with-offsets` — **[GAP]** (#7819) a span is grounded only when its
  offsets cut exactly its text out of the stored reading it names, and all the spans of one statement lie inside
  one passage (a sentence, an entry or a line group, by the segment). A span with no offsets, a span whose words
  are found only scattered over the page, a name found only inside a longer word, and a verb span that leaves out
  the negating word of its clause are refused, each with a reason that is logged and counted. This replaces the
  share-of-words test. A span, and every value kept as written, is stored raw, with the reading's line breaks and
  end-of-line hyphens as they are; a line is joined only when it is shown, with a mark for the break if the
  reader asks for one. *Use:* a name on the page can no longer be joined to a verb from another sentence. *RDF:*
  the row "The words a statement rests on". *Test:* test_grounding_by_offsets.py (the review's cases: a pairing
  nowhere said, a wrong object, a short name inside a long one, an inverted denial).
- `etp.extract.old-spelling-matches-and-is-never-rewritten` — **[GAP]** (#7819) when a model returns a span whose
  letters differ from the page only by case, accents, spacing, a line-end hyphen, an abbreviation mark or a
  listed historical variant of the passage's language (for Spanish, u and v, b and v, i and y and j, c and z
  and ç, x and j, doubled letters, a silent h; other languages have their own short lists, as data), the gate
  finds the page's own slice and stores **that**, with its offsets, and notes that it matched by tolerance.
  The stored text is never changed to the model's spelling, and a difference beyond the list is a refusal.
  The gate names which reading level it read; a span found on a modernised reading is mapped to the offsets of
  the reading as written, or refused. *Use:* "escrivano" on the page is kept as "escrivano". *Test:*
  test_grounding_spelling_tolerance.py.
- `etp.extract.dates-are-read-from-words-and-calendars` — **[GAP]** (#7819; #3314, #4936, #5542) one reader turns
  a date as written into a span of time: numerals of any script, and number words and month names from
  per-language data (seeded from Unicode CLDR for every language it covers, extended by a project), Roman
  numerals, mixed
  forms ("mill setezientos y setenta"), two-part years ("1659/60"), feast days from the table, a decade or a
  century, years before 1000 and before year 1, and the Julian, Gregorian, Hijri and French Republican
  calendars, the original kept beside the conversion. A date a model returns is kept when the reader gets the
  same span from the model's own date span on the page; the test that a four-digit year appears on the page as
  digits is removed. A regnal year or an ambiguous start of year is a proposal with its reason. *Use:* a deed
  dated in words is dated. *RDF:* the row "A time-span". *Test:* test_dates_from_words_and_calendars.py.
- `etp.extract.amounts-and-totals-are-cross-checked` — **[GAP]** (#7819; the fact cross-check that is built;
  `structured.schema.amount-with-compound-units`) one reader turns an amount or a measure as written into its
  **parts**, each a number and a unit of one unit system (3,051 pesos, 1 real and 25½ maravedís; pounds,
  shillings and pence; any system a project declares, with its ratios as data), keeps the words as written, and
  gives the total in the system's smallest unit where the ratios are known; it never converts into another
  system, and it tells a price for each from a price for all. An amount is never one number and one unit when the
  source gives more. Where a source gives an amount both in words and in figures, and where a page gives a total,
  a deterministic check compares them and says, on the statements concerned, "words and figure differ" or "the
  lines do not add up to the total", with the two readings; it corrects nothing and prefers neither. Where a line
  gives a price for each and a number of things, the line's total is that product, and is compared with the
  line's own total where the source states one. The lines of a page or a section are added and compared with
  **the document's own stated total**, wherever it stands; where the document states none, nothing is compared
  and no total is written: the sum is offered as "computed, not stated". *Use:* an account whose words say one
  sum and whose figures say another is flagged for the historian, who sees that either the clerk or the
  transcription erred. *RDF:* `fichero:crossCheck` on the statement, with the check's name and its two values.
  *Test:* test_amount_cross_checks.py.
- `etp.extract.a-living-person-is-not-sent-unasked` — **[GAP]** (#7819; R30) before any text leaves this Mac for
  a model that is not on it, the extraction, review and translation steps ask one check, per page: a person is
  treated as living when a source naming them is dated within 100 years of today and no death is recorded,
  and when a source or a project is marked as holding living people (an interview, a consent form, field
  notes). Such a page is processed on a local model, or held and listed under Waiting for You (R40), and is
  sent only when a person asks, seeing what will be sent. The same check passes restricted and sensitive
  items. A project may set a different span of years; it may not turn the check off for a cloud model. *Use:*
  an oral historian's interviews are not posted to a service by a recipe. *RDF:* none (it is a gate, not
  data); its holds are counted in the run's record. *Test:* test_living_person_check_in_extraction.py.
- `etp.extract.provenance-says-proposer-reviewer-and-reason` — **[GAP]** (#7819) every statement says who or what
  proposed it (rule tier, model, prompt version), who or what reviewed it, the review's verdict and its reason in
  a sentence. A model's review never sets the state a person's confirmation sets, is never drawn with the mark of
  a person's review, and never counts as a second source. Every reason, of a review and of a check, is stored as
  a **code from a list** that no language owns, with the text beside it as it was written; a screen or a report
  shows the code's label in the reader's language. *RDF:* the row "The act of stating it", with
  `prov:wasAssociatedWith` for each and `fichero:reviewVerdict`, `fichero:reviewReason`. *Test:*
  test_statement_provenance_of_review.py.
- `etp.extract.once-only-events-that-disagree-are-proposed` — **[GAP]** (#7819) a project has a seeded, editable
  list of kinds of event that happen once to one entity (birth, death, baptism, burial, foundation, making,
  destruction). Two stated statements of such a kind about one entity that differ in date or place get a
  proposed `contradicts` link, with the rule as its reason, for a person to accept; for any other kind
  nothing is proposed, and the paragraph says "in 1724 and in 1726", never "twice". *Use:* two birthplaces read
  as a disagreement between two sources. *RDF:* the row "Two statements that disagree". *Test:*
  test_once_only_contradictions.py.

### Extraction by a model, reviewed by a model

- `etp.extract.a-model-extracts-into-the-shape` — **[GAP]** (#7819; R43) the extraction step asks a model for
  statements in the shape above, by one schema: events with roles, who says so, modality, polarity, the date as
  written, status and occupation as worded, kinship and other ties, things with quantity, material,
  measurements and condition, valuations with amount and unit, the tie to a place and the place's parents, the
  name as written, and the document's own facts. Every value is a span the model quotes; the checks above find
  the offsets, read the date and the amount, and refuse what is not on the page. The prompt says the subject is
  whoever the source makes the subject: an agent, a person acted on, a thing, a place. The schema and the
  prompt are versioned (`kg/kg-entities-and-statements.md` Step 1.1), and nothing in them names a corpus.
  *Use:* the baptised child, the house sold and the context dug each get their own statements. *Test:*
  test_extraction_schema_shape.py.
- `etp.extract.people-and-places-as-worded` — **[GAP]** (#7819) the schema carries, for a person: kinship and
  other ties stated beside a name ("widow of", "legitimate son of", godparents, a guardian), status,
  occupation, office and origin as worded, each form of the name as written, and whether they signed, could
  not, or another signed for them; people the source counts or does not name are kept as unnamed entities
  (`people.record.unnamed-people-are-kept`). For a place: its name as written with its variants, the kind of
  place the source calls it, the places it is said to lie in, and the tie a person has to it (born in, resident
  of, passing through) as the source words it. *Use:* "resident of" and "native of" are two answers. *RDF:*
  the rows "Relation between entities", "Place: names over time" and `crm:P89_falls_within`. *Test:*
  test_extraction_people_and_places.py.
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
  model reads all the statements proposed for one page beside that page, in one call, and for each says
  **keep**, **fix** or **reject**, with its reason. A fix is a new set of quoted spans and readings and passes
  the same checks as a proposal: a fix that is not on the page is refused and the original stands as
  unreviewed. The verdict and the reason are stored and never asked again for the same page text, statement
  and versions. The review links short and repeated mentions, attributes reported speech and agency that is
  not a person's, and adds a relation the words imply, each as a reading with its span. *Use:* what the
  extractor got wrong is caught before a person spends time on it, and the person sees why. *Test:*
  test_review_stage_by_page.py.
- `etp.extract.the-parser-tier-is-an-optional-proposer` — **[GAP]** (#7823; R43) the parser tier that ships
  (`knowledge/spacy_svo.py`) stays, as a proposer that costs nothing and needs no model: it is off by default
  where a model is chosen, it is the fallback where none is, and what it proposes is in the same shape,
  passes the same checks and the same review. Its faults are mended in general terms: one statement per verb
  with adverbials as date, place and roles; the denying word kept; subjects trimmed of commas and appositives;
  the object's head kept; an act with no stated agent kept with its patient as subject; a first-person act
  kept with the speaker as its asserter. It says which languages it has a parser for and proposes nothing in
  the others, in words. *Test:* test_parser_tier_shape.py (the four sources of #7823, as invented pages).
- `etp.extract.mentions-in-one-document-are-linked-as-proposals` — **[GAP]** (#7819) within a document, a short
  or repeated mention ("the said Pedro", "her will", "the pin") is linked to the entity it means as a proposal
  with its reason and span; only a form that matches exactly one entity named on that page is linked without
  asking. Two names that differ by spelling, a dropped particle or one surname are never merged by the extractor:
  they are a proposed pair for `people.record.*` (Alpha row 24). The proposals run across the whole document and
  then the folder (and the project when asked), never page by page: two wordings of one estate on two folios, or
  a person named in full once and by a short form later, are a proposed pair, with the evidence shown (the two
  forms as written, their folios, what they share and where they differ) and a reason code. *Use:* a life gains
  the statements that named its subject by a short form, and two people of one name stay two until a person says
  otherwise. *Test:* test_mentions_linked_as_proposals.py.
- `etp.extract.a-changed-extractor-keeps-what-was-decided` — **[GAP]** (#7819) when the schema, the prompt, a
  model or a check changes, statements already stored are kept; a new run writes new proposals beside them,
  matched to old ones by their spans; a statement a person confirmed, corrected or rejected is never replaced,
  re-asked or re-reviewed, and an old statement the new run no longer proposes is marked "not found by the
  current extractor", never deleted. *Use:* a better model does not undo a year of a historian's decisions.
  *Test:* test_reextraction_keeps_decisions.py.
- `etp.extract.the-run-says-its-model-its-cost-and-its-fit` — **[GAP]** (#7819; R43) extraction and review run
  on a model on this Mac by default, and on a cloud model only when the person chooses one, under the recipe's
  cloud cap and after the living-person check. Before a run starts it says how many pages, which model for each
  stage, the calls (one for extraction and one for review, per page), and for a cloud model the estimated
  cost. It says what fits: on a Mac with 8 GB a small text model for both stages runs beside the app; a larger
  one is offered as a run while the app is idle or on another machine, and the sizes shown are the measured
  ones from the bake-off, not guesses. *Use:* nobody learns the price of an archive after it is spent.
  *Test:* test_extraction_run_estimate.py.

### The pipeline is a recipe a person sees and changes

The path from a page to a paragraph is not a hidden job. It is a recipe of the kind Fichero already has
(`../source/recipe-designer.md`, `../source/processing-model.md`), and the Recipe Designer is where it is chosen,
tried and compared: **Extract** (a model) → **Review** (a model) → **Check** (code, the same for every source) →
**Write** (to the graph, with who proposed, who reviewed and why) → **Paragraph** (code).

- `etp.recipe.knowledge-pipeline-is-five-stages` — **[GAP]** (#7819; R43) the shipped knowledge recipe has five
  stages, each a step of the recipe engine that exists and each with its own settings: **Extract** (the model,
  chosen by the person, a model on this Mac by default, or "no model: the parser"; the project's genres and
  their guidance; the schema's version; a cost cap), **Review** (the model, chosen, local by default; one call
  a page; a cap), **Check** (no model: grounding by offsets, dates, amounts and totals, the living-person
  check; each named with a sentence, and none can be switched off for a cloud model), **Write** (statements
  with their provenance; nothing a person decided is replaced) and **Paragraph** (deterministic). Nothing in
  the path runs outside the recipe (#4822). *Use:* a historian sees what will be done to their pages and
  changes one part without touching the others. *RDF:* the run that made a statement is its `prov:Activity`,
  naming the recipe, the stage and its settings' versions. *Test:* test_knowledge_recipe_stages.py.
- `etp.screen.knowledge-stages-in-the-recipe-designer` — **[GAP]** (#7819, #7820) the five stages are in the
  Recipe Designer's Choose the Stages, and each has a stage page made of the parts every stage page has: the
  model row with its candidates and the one rule that ranks them (Extract, Review), the cap, the schema's
  version in words, a way to the project's genres and guidance, the list of checks, and what is written.
  *Test:* KnowledgeStagesDesignerTests.swift.
- `etp.recipe.try-on-a-sample-page-writes-nothing` — **[GAP]** (#7819) the Extract, Review and Check stages can
  be tried on one sample page with the recipe's settings as they stand: the answer is the extracted
  statements, the reviewed statements, every verdict with its reason, every span a check refused and every
  flag it raised, the cost and time, and the paragraph the result would give. Nothing is written to the
  project's graph, and the living-person check holds as in a run. *Test:* test_knowledge_recipe_dry_run.py.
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

- `etp.extract.gold-set-spans-domains-and-languages` — **[GAP]** (#7824; R43) the gold set is for measurement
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
  invented and expressly permitted pages are sent to a cloud model. *Test:* test_gold_set_coverage.py.
- `etp.extract.statements-are-scored-part-by-part` — **[GAP]** (#7824) one scorer compares a system's statements
  for a page with the gold ones and reports, by language and by genre: statements found and missed, and for
  those found, each part right or wrong (roles, speaker, modality, polarity, date, place, amount, entity
  link), spans refused by the gate, cost and time per page; and it says in words when a cell rests on fewer
  than ten pages. The bake-off runs it over the parser tier, a local model with and without review, and the
  cloud models chosen, within a cap of five dollars; its numbers feed the model-precision screen (#7758).
  *Test:* test_statement_scorer.py.
- `etp.para.gold-pages-are-read-end-to-end` — **[GAP]** (#7819) the gold pages are put through extraction, review
  and the paragraph, and the paragraph's own scorer reads the result: every clause traces to a statement,
  nothing a voice reports is said as fact, every denial is said. The paragraph's hand-made evaluation set
  stays beside it. *Test:* test_gold_pages_end_to_end.py.

### What the paragraph does with it

- `etp.para.attributed-by-default-and-on-confirmation` — **[GAP]** (#7822; `ontology.agency.recorded-as-stated-never-asserted`)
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
  *Test:* test_paragraph_attributes_by_default.py.
- `etp.para.an-event-is-one-sentence-and-a-teller-is-named-once` — **[GAP]** (#7822) the paragraph reads the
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
  paragraph is a view of statements that are all exported. *Test:* test_paragraph_events_and_tellers.py.
- `etp.para.the-renderers-own-repairs` — **[GAP]** (#7822, points 7, 8, 11, 12, 14, 15, 16) on statements that
  are already right, the paragraph: prints and sorts years before 1000 and before year 1; opens a sentence
  about a common-noun name with its article and a capital; says a long disambiguating label once; shortens a
  repeated name in English as it does in Spanish, guessing no gender; joins the same object said twice as
  "in 1724 and in 1726"; prints a document's date as "as of"; and puts a statement that dates the thing with
  the dates. *Test:* test_paragraph_repairs.py.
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

- `etp.statement.every-change-is-a-revision` — **[GAP]** (#7972) every change to a statement, by a review model,
  a person, a re-extraction or a re-anchoring, writes a revision: the whole earlier shape, who or what made the
  change (the model and prompt version, or the person), the verdict and the reason (code and text), and the time.
  One path writes statements and it always writes a revision. Going back to an earlier version is itself a
  revision, audited and undoable. A rejected or deprecated statement keeps its whole history. Only the current
  version is exported unless earlier ones are asked for. *Use:* "the model read 3,501; the review made it 3,051
  because the figures and the total agree; a person confirmed" can be read, and reversed. *RDF:*
  `prov:wasRevisionOf` from each version to the one before, each a `prov:Entity` with its `prov:wasGeneratedBy`;
  the current version alone is the `rdf:Statement`. *Test:* test_statement_revisions.py.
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
  "A proposed value"; `fichero:sourcesWord`. *Test:* test_extraction_speaks_the_taxonomy.py.
- `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits` — **[GAP]** (#7982, #7973; R47) when no category of
  the project's trees or of its accepted starter trees fits, a model may make one: placed under the best-fitting
  parent, named in the project's language, and marked "made by <model>, <date>, because <reason>" with the items
  that prompted it. A category of the same name under the same parent is reused, never made twice. It is usable
  at once, in grouping, views and the paragraph, and is always shown with a "proposed" mark and its members
  counted as proposed. The person may accept it (it is then theirs), rename it, merge it into another, move it,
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

- `etp.view.every-view-is-derived-from-statements-by-a-query` — **[GAP]** (#7819; R44) a view is a query over
  statements and a way of drawing its answer; no model is called to make, summarise, label or lay out one, and
  the same data and question give the same view (a stable order; a fixed seed where a layout needs one).
  Every row, cell, bar, point, node, edge and pin carries the ids of the statements it rests on and opens them
  and their highlighted words. By default a view counts stated, affirmed statements that are not rejected and
  says in a line what it left out (proposed, reported, intended, denied, undated, unplaced), each of which a
  person can bring in. Labels (kinds of event, roles, categories, units, months) are in the reader's language
  from the project's lists, and the source's words stay as written. A view passes the same rights gate as any
  read. *Use:* a chart in a thesis can be traced to its pages by a reader who doubts it. *RDF:* a view writes
  no data; its query is SPARQL and can be exported. *Test:* test_view_marks_have_evidence.py.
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
- `etp.view.network-timeline-and-map-read-the-shape` — **[GAP]** (#7819; #5551, #5037) the three views that
  exist read what the shape holds. **Network:** people, groups, places and things are nodes; two are joined
  when they share an event; the edge says the kind of event, weighs the number of statements, and opens them;
  it is filtered by period, by kind of event and by who says so; no edge is inferred. **Timeline:** an event is
  drawn as a span at its date's precision (a day a tick, a decade a bar), its calendar as written in its
  label, rival dates side by side, the undated counted. **Map:** a place is drawn at the level the source
  gives it within the places it lies in, an event only as precisely as it is placed, with its uncertainty as
  an area, the unplaced counted. The lines of `../explore/networks.md`, `../explore/time.md` and
  `../explore/place.md` are theirs and unchanged. *Test:* test_view_network_timeline_map.py.
- `etp.screen.network-timeline-and-map-open-their-statements` — **[GAP]** (#7819, #7820) in the app the graph,
  the timeline and the map draw the above, each also as a table, and every node, edge, bar and pin opens its
  statements. *Test:* KGViewsOpenStatementsTests.swift.
- `etp.view.disagreements-side-by-side` — **[GAP]** (#7819) one view lists where the sources disagree: statements
  joined by a `contradicts` link (accepted, or proposed and marked so), and statements a check flagged (the
  words and the figure of a sum; lines that do not add up to their total), each disagreement a row with its
  rival statements side by side, their sources, their words and their pages. A proposed disagreement is
  accepted or dismissed there. Fichero never picks one. *Use:* a historian works through every place the
  record contradicts itself. *RDF:* the row "Two statements that disagree"; `fichero:crossCheck`. *Test:*
  test_disagreement_view.py, DisagreementViewTests.swift.
- `etp.view.views-are-saved-placed-on-the-canvas-and-exported-with-their-query` — **[GAP]** (#7819; #5063) a view
  is saved as its question, its form and its settings, and runs again when opened, saying if its data has
  changed; it can be placed on the canvas as an item that redraws from its question; and it is exported as an
  image (PNG and PDF) with a caption of what it left out, as CSV with the statements' ids, and as the SPARQL
  that made it, with Fichero's own functions marked (R21). Every export passes the gate for what leaves and
  is one audit row. *Use:* a figure in a publication comes with the query that reproduces it. *Test:*
  test_view_export_carries_its_query.py, KGViewSaveAndCanvasTests.swift.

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

- `etp.out.indexes` — **[GAP]** (#7985) an index of persons, of places, of things and of subjects (categories):
  one entry for each entity under its preferred form, a thing under its headword, the forms as written grouped
  beneath, a "see" entry from each variant, and the references by document and folio, each opening its mention or
  statement. People the sources do not name are entered under the source's words for them. Two entries joined
  only by a proposal are never merged: they refer to each other as "perhaps the same as". Sorting follows the
  reader's locale, for any script. *Use:* the index a historian would have made on cards. *Test:*
  test_out_indexes.py.
- `etp.out.calendar-of-documents` — **[GAP]** (#7986) a calendar of documents: for each document, in order of
  date, its date as written and normalised, its place, its kind of writing by the project's label in the reader's
  language, who drew it up, its signature and folio, and then a sentence for each of its principal events
  composed from the event's roles by the paragraph's own phrases, every clause opening its statements. A document
  not yet read for events has its own facts and says so; an undated one comes last and is counted. No model
  writes a summary. *Use:* the regesta of a volume the day it is read. *Test:* test_out_calendar_of_documents.py.
- `etp.out.concordance-and-glossary` — **[GAP]** (#7987) every term the sources use for a thing, a status, an
  occupation, a condition, a unit or a kind of writing: grouped by headword with its variants as written (a
  grouping by spelling is a proposal a person may split), each occurrence with a line of context, its document,
  folio and date, the first and last date it is seen, its count, and the category a person accepted for things so
  called, or none. A status word is quoted and never becomes a category of people by this route. A definition is
  never generated; a person may write one, kept as theirs. *Use:* what "almirez" meant in these papers, from
  every place it stands. *Test:* test_out_glossary.py.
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
  put on a person is in no series of goods. Nothing is adjusted for inflation and nothing is estimated. *Use:*
  what a candlestick was valued at, decade by decade, with the three that stand far out one click from their
  folios. *Test:* test_out_price_series.py.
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
- `etp.out.tei-tagged-from-statements` — **[GAP]** (#8000) the transcription is exported as TEI in which the
  spans of accepted statements are tagged `persName`, `placeName`, `objectName`, `date` (with its normalised
  value and calendar) and `measure` (with quantity and unit), each pointing to its entity's address and its
  statement; a true overlap of spans is written stand-off. Proposals are tagged only when asked, and marked.
  Outside the tags the transcription's characters are unchanged, in any script and direction; the file is valid
  TEI and passes the gate for what leaves. *Use:* an edition's markup comes from the reading already done.
  *Test:* test_out_tei_from_statements.py.
- `etp.out.lists-of-people-by-role` — **[GAP]** (#7992) for a role and a kind of event: the people who fill it,
  with their first and last dates, places, the count of events, the status words used of them and the documents;
  people the sources do not name are listed apart; two people of one name stay two rows unless a person merged
  them; a person sold is under "person held". *Use:* every witness of a notary's register, counted. *Test:*
  test_out_people_by_role.py.
- `etp.out.a-citation-for-each-statement` — **[GAP]** (#8001) every statement has a citation of its source
  (archive, series, signature, folio or page, date; the time on a recording; the point on a model) in the
  project's style, Chicago unless the project chose another, through the citation renderer that exists, and as
  CSL data; it travels with every export of statements and is on Copy Citation. *Use:* a footnote from any fact.
  *Test:* test_out_statement_citations.py.
- `etp.out.catalogue-records` — **[GAP]** (#8002) a thing has a catalogue record made from the graph, as one
  Linked Art document (its names, its types from accepted categories with their vocabulary addresses, its
  materials and measurements, the provenance events that are stated, and the sources' words about it), checked by
  machine against the published shapes; a person has a record of names as written, the events they have roles in
  and their ties. What the profile cannot say is left out and counted; proposals are not in a record. *Use:* a
  museum or a repository can take the record as it is. *Test:* test_out_catalogue_records.py.
- `etp.out.data-package` — **[GAP]** (#8006) a data package for deposit: the table of each saved view as CSV and
  XLSX with statement ids, the graph as Turtle and JSON-LD, the query that made each table, and a README of
  provenance: the sources cited, the models and prompt versions that proposed and reviewed, what people
  confirmed, what was withheld and why, the licence, the mapping's version. It is a layer of the open bundle,
  described as an RO-Crate by the bundle's own writer, and the same project state gives the same files byte for
  byte. *Use:* the data behind a publication, citable and re-runnable. *Test:* test_out_data_package.py.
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

- `etp.view.a-graph-is-explored-from-one-entity` — **[GAP]** (#7996) starting from one entity, its neighbours
  through events and ties are shown and each can be expanded in turn, filtered by kind of entity, kind of event,
  role and period; every edge names the rule that made it (`explore.network.edge-rule-is-named`) and opens its
  statements; what was placed stays where it is as more is added. *Test:*
  test_graph_explore_paths_cooccurrence.py.
- `etp.view.paths-between-two-entities` — **[GAP]** (#7996) "how are these connected" gives the shortest path
  between two entities and then a stated number more, each step an edge with its statements, over accepted
  statements by default and over proposals too when asked, marked. When there is none it says "no path within
  these sources", with the length and the edges it searched; it never draws a guessed link. *Test:*
  test_graph_explore_paths_cooccurrence.py.
- `etp.view.co-occurrence-in-a-document-or-an-event` — **[GAP]** (#7996) the pairs of entities named in the same
  document, or holding roles in the same event, with their counts and the documents; a co-occurrence is kept
  apart from a stated tie and is never drawn as one. *Test:* test_graph_explore_paths_cooccurrence.py.
- `etp.screen.the-graph-is-explored-in-the-app` — **[GAP]** (#7997, #7820) the graph view has Explore from Here,
  expansion of a node, the filters, How Are These Connected on two selected entities (the paths listed and
  drawn), and Appears With (a table marked as not a stated tie); every node and edge is also in a table.
  Identifiers `kg.graph.explore`, `kg.graph.expand.<id>`, `kg.graph.paths`, `kg.graph.cooccurrence`. *Test:*
  KGGraphExplorerTests.swift.
- `etp.view.clusters-and-centrality-are-named-methods` — **[GAP]** (#8008) clusters and measures of centrality
  are computed by named, deterministic methods on a stated set of edges, with the method, its parameters, the
  edges used and the nodes left out shown beside the result (`explore.network.measures-are-named`); the same
  graph gives the same answer. A measure is a count of the record and is never worded as a finding about a
  person. *Test:* test_graph_measures_named.py.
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
- `etp.view.who-proposed-changed-and-confirmed` — **[GAP]** (#7993) how many statements each model and prompt
  version proposed, how many a review kept, fixed or rejected and for which reasons, and how many a person
  confirmed, changed or rejected, by folder and by period; copied as a table for a methods section. *Test:*
  test_coverage_provenance_gaps.py.
- `etp.view.uncertainty-and-gaps` — **[GAP]** (#7993) lists of statements with no date, place or amount where
  their kind expects one; resting on one source; on a span a check flagged or a passage the transcription marks
  unclear; only reported; or disputed. None of it is a score of a source's truth. *Test:*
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

- `etp.auto.adding-sources-runs-the-knowledge-recipe` — **[GAP]** (#7974; R48) adding sources queues the
  project's default knowledge recipe for them in the background: transcribe where needed, extract, review, the
  generic checks, write. A new project has a default recipe, so nothing must be designed first. It runs on a
  local model unless the project chose a cloud model, and then only under the cap (`ai.where.cloud-spend-cap`);
  the living-person check and the rights gate stand before anything is sent, and a page they hold is done locally
  or put on Waiting for You. The run is an ordinary run: it can be paused, resumed and cancelled, and what it
  finished stays. A project setting says: **run everything automatically** (the default), **extraction only**, or
  **ask first** (nothing is queued; the person is offered the run with its estimate). *Use:* a tester drops in a
  folder and comes back to statements. *Test:* test_auto_run_on_added_sources.py.
- `etp.auto.a-rerun-does-only-what-changed-and-keeps-what-was-decided` — **[GAP]** (#7980; R48) a run works only
  on what changed: a new page, a corrected transcription, or a model the person chose to run again with. An
  unchanged page costs nothing. On a corrected page the evidence is re-anchored first
  (`etp.statement.evidence-is-re-anchored-when-the-transcription-changes`) and only the changed passages are read
  again; what a person decided is kept and compared, never replaced, and every replaced proposal is a revision.
  *Use:* fixing one line does not undo an afternoon's confirming. *Test:* test_auto_rerun_is_incremental.py.
- `etp.screen.the-run-is-seen-set-and-announced` — **[GAP]** (#7975, #7820; R48) a folder being worked shows its
  progress, and the Activity window shows the stage, the pages done, the time left, where it runs and what it has
  cost (`activity.run.where-and-estimate`), with Pause, Resume and Cancel. The setting "Knowledge runs:
  Automatically / Extraction only / Ask first" is in the project's settings. When a folder's run finishes, a
  notification, if the person allows them (`settings.general.notify-recipe-finished`), and a line in the Activity
  window give its counts and how many items need their eye, and open the folder's Overview or the review queue.
  Identifiers `kg.run.progress.<folder>`, `kg.run.pause`, `kg.run.cancel`, `settings.project.knowledge-runs`,
  `kg.run.finished.<folder>`. *Test:* KGAutoRunTests.swift.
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
- `etp.screen.results-are-where-the-document-is` — **[GAP]** (#7990, #7820; R48) a document's Inspector has a
  Knowledge section: its calendar entry as a summary line, its paragraph, its statements, and a badge with the
  number of items that need a person's eye, which opens them; a document not yet read says so, with Run. An
  entity's page shows its life, its paragraph, its history and its links (`kg/people-and-lives.md`; Alpha rows 23
  to 26). Identifiers `inspector.knowledge`, `inspector.knowledge.regest`, `inspector.knowledge.badge`. *Test:*
  KGInspectorResultsTests.swift.
- `etp.review.one-queue-for-what-needs-a-person` — **[GAP]** (#7978; R48) everything that waits for a person is
  in one queue: failed checks, proposed categories and memberships, proposals that two mentions are one entity,
  disagreements, statements whose evidence changed, predictions, and what is held on Waiting for You. Each item
  has a kind and a reason as codes, what proposed it, and the statements it concerns. A person decides many at
  once (accept, refuse, fix), as one audited batch with one undo, through each item's own action, so a fix is a
  revision. An item leaves when it is decided or its cause is gone. The statement review queue that is built
  (`kg.claim.review-queue`, #372) is part of it. *Use:* twenty minutes in one list leave a folder better. *Test:*
  test_review_queue.py.
- `etp.screen.the-review-queue` — **[GAP]** (#7979, #7820; R48) Knowledge › Needs Your Eye, with its count:
  filtered by kind of item and by folder, each row showing what is proposed, why (in the reader's language), by
  what, and the words on the page beside it; Accept, Refuse and Fix on one or many, by keyboard too; Undo undoes
  the batch. Identifiers `kg.queue`, `kg.queue.filter.kind`, `kg.queue.row.<id>`, `kg.queue.accept`,
  `kg.queue.refuse`, `kg.queue.fix`. *Test:* KGReviewQueueTests.swift.

### Predictions

A run over a reviewed set of pages on 2026-12-15 showed which predictions can be trusted to a rule and which
cannot. They feed the Suggested section (`etp.screen.suggested-shows-what-is-built`) and the one review queue.
The learned predictor (`kg/kg-predictions.md`; link prediction with the models that are built; Alpha rows 89
and 90) keeps its lines and feeds the same two places once a graph is large enough to train on.

- `etp.predict.structural-predictions-are-deterministic-and-reasoned` — **[GAP]** (#7999) three predictions are
  made by stated rules, with no model: that two entities on different pages are the same (the same kind and
  similar names, with the words they share and the words that differ); what an unreadable unit is, from the other
  prices for each on the same page when they agree; and who a missing official is, from those who sign the same
  folio or the neighbouring acts. Each shows its evidence, its method and its score, is listed in the review
  queue and in Suggested, and counts for nothing in any view, total or export until a person accepts it; a
  refusal is remembered. *Use:* "perhaps the same estate: five of six words shared, both places" is offered, and
  the historian says yes. *RDF:* a prediction is the row "A proposed value" with its method and score; nothing is
  exported as stated. *Test:* test_structural_predictions.py.
- `etp.predict.meaning-is-never-predicted-from-spelling-alone` — **[GAP]** (#7999) what an unidentified term is,
  or which category it belongs to, is never proposed from the likeness of its spelling to another word (a run
  proposed a hut for a kind of wood, and an axe for "another of the same"). A proposal of meaning comes from the
  review model reading the passage, or from a dictionary or vocabulary the project added, and says which; where
  nothing fits and the project allows it, a category may be made (R47). Words that mean "another" or "the said",
  in any language, point to the thing of the line before, or are left unresolved. *Test:*
  test_meaning_not_from_spelling.py.

## Places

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

### Behaviours: places (the gazetteer and the name list, folded in; ids unchanged)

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

### Behaviours: places (new)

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

## New kinds of evidence

Five kinds of material join pages, maps and recordings as evidence for entities: 3D models, point clouds,
reflectance images, an excavation's records and a library's records. Each is kept small: it reuses
the source model (a source is a node with segments; a mention is a segment that names an entity), and adds only
what the material needs.

### 3D models, point clouds and reflectance images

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

### Archaeological data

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

### Library entries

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

## Linked data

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

### Data model as RDF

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

### One interface for outside sources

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

### Behaviours: linked data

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

## Searching the graph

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

### Behaviours: searching the graph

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

## Rights and permissions of cultural property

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

## Screens for everything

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

### Behaviours: screens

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

## Problems in the current plan

Each is a contradiction or a gap found while putting the specs together, or by the independent review of
2026-12-15, with why it matters and the fix. Each says whether it is ruled or is still a question at the end.

1. **Three statements of when the knowledge graph is built.** `roadmap.yaml`'s phase list put every knowledge
   milestone after 1.0; its own summary of 1.0 said the knowledge graph ships as a Beta in 1.0; #7819 rules it is
   worked on now, for Alpha. *Fixed and ruled (R1, R22):* `roadmap.yaml` has a phase `knowledge` beside the Alpha
   phases with two lanes, and `build-order.md` says tier 6 is worked beside tiers 1 to 5. **Still
   contradicting:** `../roadmap/master-plan-2026-11-28.md` says the knowledge graph is "after 1.0, from June" and
   "explicitly not in 1.0", and that Alpha 1 "stays on 20 December". This pass adds a dated pointer at its head;
   the plan's own text is the manager's to revise. `roadmap.yaml`'s `rotate:` listed two knowledge lanes from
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
15. **The order of milestones against the dependencies of steps.** `build-order.md` orders whole milestones while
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
    the shape is written first (Step 11.1) and everything else in rows 22.1 to 22.69 is built to it.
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
    owner had just rejected over the triples the owner had just rejected. *Fixed:* rows 22.1 to 22.69.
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

## Consolidation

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

### Where each old line went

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

## Build order

Rules for every step, here and in the children: engine before app, and the app half in the same step or the next;
each step ships alone, with its tests red then green; **at most 40 files and 2,500 lines changed**, so a step that
would be larger is split before it starts (the second pass split eleven of the first draft's steps: one adapter,
one reader, one viewer, one screen to a step); no step deletes or weakens a test; a step that adds a route adds
its screen or names the step that does (#7820). "Size" is S for a step expected under 800 lines and M for one
under 2,500; no step is L.

### The Alpha order, by step, across the child specs (#7819)

This is the order the builder takes. It is a **dependency order**: the column "Waits for" names the rows a row
needs, every one of them above it, and a check walks the column (the manager's; this pass ran it by hand). Steps
owned by a child keep their issue and are built from the child's text; steps of this spec are marked "here". With
two lanes (R1), the engine lane and the app lane each take the next row whose waits are met.

**Alpha has no fixed date** (R22). **Alpha 1** ships when the first taxonomy and knowledge screens are in the app:
kinds (row 12), cards (row 22), the paragraph (row 23) and Suggested (row 25: the suggestions already built, R39). **Rows 22.1 to
22.69 were added on 2026-12-15, after the critical review, and sit above the paragraph** (R43): they are what
makes a statement worth reading as prose. They are numbered under 22 so that no other row's number, and no
sentence of this spec that cites one, changes. Row 23 still waits for nothing: the Reader's wiring is built early
and shows whatever the engine gives, which improves as rows 22.1 to 22.69 land; it is not a claim that the
paragraph is right before they do. The builder runs them in nine lanes (the checks, the gold set, the
translation, the recipe's two halves and the views' two halves beside the extraction and the paragraph), each taking the next row whose waits are met. The rest of Alpha
follows in two more cuts, and **rights come before anything leaves** (R25): rows 27 to 32 are above the first
export (row 37).

| # | Step | Owner | Waits for | What a historian gets |
|---:|---|---|---|---|
| | **Cut 1: Alpha 1, the first taxonomy and knowledge screens** | | | |
| 1 | A `SERVICE` clause is refused | Step 1.1 here | nothing | a query can no longer send the project's names to another server |
| 2 | The written entity views mounted or deleted | Step 1.2 here (#4828) | nothing | the entity page that is written is seen |
| 3 | How many sources back a fact | Step 1.3 here | nothing | which facts rest on one witness |
| 4 | A statement's links, listed and removed | Step 1.4 here | nothing | supports and contradicts, seen |
| 5 | Curation rules listed; the Mentions column, documents and neighbours | Step 1.5 here | nothing | a rule made by mistake can be found |
| 6 | Prompts are versioned; nothing is run twice | `kg/kg-entities-and-statements.md` Step 1.1 (#6278) | nothing | |
| 7 | One canonical set of names | the same, Step 1.2 (#4869; #6285 is closed) | 6 | |
| 8 | The mention is the link | the same, Step 1.5 (#5488) | 7 | every name opens the words that name it |
| 9 | An entity is its mentions; unnamed ones are kept | `kg/people-and-lives.md` Step 1.1 (#7001) | 8 | the record every life stands on |
| 10 | The closed list of kinds, all eleven, as a set on an entity; kinds of event (R2) | the same, Step 1.2 (#7002) with the kinds half of Step 6.1 | 9 | a chalice, a river and a saint are no longer "Other" |
| 11 | The lists as one answer; hybrids; an entity known by the sources' word; the project's types become categories | `kg/ontological-layer.md` Step 1.1 (#7377) | 10 | a devotional image is one record with two kinds |
| 12 | **Kinds on the entity**, in whose words; Change Kind with undo | the same, Step 1.3 (#7379) | 11 | the first screen of the taxonomy |
| 13 | An entity carries a card through the one resolver | `../source/structured-data.md` Step 2.1 | 10 | fields on a thing |
| 14 | Category trees; a person is never under a thing | the same, Step 2.2 | 13 | textiles › clothes; altar furniture › candlesticks |
| 15 | Several categories on one entity; trees about people, labelled whose; starter trees (R29) | `../source/structured-data.md` Step 2.6 | 14 | an entity in two categories has both cards |
| 16 | Books: the copy, the work, the title as written (R29) | the same, Step 2.5 | 14 | |
| 17 | Entries cut from a run of pages | the same, Step 1.1 | nothing | an inventory becomes rows |
| 18 | Amounts, how a thing left, the shipped inventory set | the same, Step 1.3 | 17 | |
| 19 | Rows link to cards and make their statements | the same, Step 2.3 | 13, 18 | |
| 20 | A card's questions answered from the entity's own evidence | the same, Step 2.4 | 19 | |
| 21 | Entries and cards as rows; counts by category | the same, Step 3.1 | 14 | |
| 22 | **The card** in the Inspector; the category browser (the card at the head of the life page arrives with row 46) | the same, Step 4.1 | 20, 21 | the card seen and edited |
| 22.1 | The statement shape: evidence and reading, roles in an event, who says so, modality, a denial, the date as written | Step 11.1 here (#7937) | nothing | a sale is one event with its seller, buyer, thing, price and notary, each opening its words |
| 22.2 | The Inspector shows who says so, how it is said, a denial, the roles of an event and the date as written | Step 11.2 here (#7938) | 22.1 | what the engine now holds about a statement is seen where the statement is |
| 22.3 | Grounding is a verbatim slice with offsets; old spellings match and are never rewritten | Step 11.3 here (#7939) | 22.1 | a name on the page can no longer be joined to a verb from another sentence |
| 22.4 | Dates read from words, Roman numerals, feast days and other calendars; the date gate replaced | Step 11.4 here (#7940) | 22.1 | a deed dated in words is dated, and a Hijri date keeps its original |
| 22.5 | Amounts and measures read as written; words against figures and lines against totals are cross-checked | Step 11.5 here (#7941) | 22.1 | an account whose words and figures differ is flagged, with both readings |
| 22.6 | A living person is never sent to a model unasked: the check in the extraction, review and translation path | Step 11.6 here (#7942) | nothing | an interview is not posted to a service by a recipe |
| 22.7 | The gold set rebuilt across domains and languages, with a held-out third, and a statement scorer | Step 11.7 here (#7943) | 22.1 |  |
| 22.8 | The paragraph's own repairs: years before 1000 and their order, article and capital, a label once, the English short name, the same object twice, "as of" | Step 11.8 here (#7944) | nothing | 875 is printed and sorted as 875 |
| 22.9 | A model extracts into the richer shape: events with roles, who says so, modality, denials, dates as written | Step 11.9 here (#7945) | 6, 22.3, 22.4, 22.6 | the witnesses' words are the witnesses', and "never paid" is kept |
| 22.10 | People and places as worded: kinship, status, occupation, the name as written, signing, unnamed people; the place's parents and the tie to it | Step 11.10 here (#7946) | 9, 22.9 | "resident of" and "native of" are two answers; who could not sign is found |
| 22.11 | Things as worded: quantity, material, measurements, condition, dating method, holder and number; a valuation as an attestation; an image is a thing | Step 11.11 here (#7947) | 22.5, 22.9 | "two saws, one mended" are two things with two conditions and two prices |
| 22.12 | The document's own facts, and a label for the source: kind of writing, date, place, who drew it up or certified it, folio, who signed | Step 11.12 here (#7948) | 22.9 | "according to her will of 1748" can be said |
| 22.13 | Genres are an open list a project extends, each with guidance for the model; no code branches on one | Step 11.13 here (#7949) | 22.12 | a project on ships' logs writes five sentences of guidance and extraction improves |
| 22.14 | Genres listed, added and edited in the app; a document's genre in its Inspector | Step 11.14 here (#7950) | 22.13 | the list is the historian's to extend |
| 22.15 | A review model second-guesses every statement of a page in one call: keep, fix or reject, with a reason | Step 11.15 here (#7824) | 22.9 | what the extractor got wrong is caught, and the historian sees why |
| 22.16 | The parser tier stays as an optional proposer, in the same shape and under the same checks | Step 11.16 here (#7823) | 22.3, 22.4 | a project with no model still gets proposals, and they are honest |
| 22.17 | Short and repeated mentions in one document are linked as proposals; two people of one name are never merged | Step 11.17 here (#7951) | 8, 22.9 | a life gains the statements that named its subject by a short form |
| 22.18 | Two once-only events that cannot both hold are proposed as a disagreement | Step 11.18 here (#7952) | 4, 22.4 | two birthplaces read as two sources disagreeing |
| 22.19 | When the extractor changes, what was decided is kept: new proposals beside old statements, nothing confirmed replaced | Step 11.19 here (#7953) | 6, 22.9 | a better model does not undo a year of decisions |
| 22.20 | The run says its model, its cost and its fit before it starts: local by default, cloud when chosen, under the cap | Step 11.20 here (#7954) | 22.15 | nobody learns the price of an archive after it is spent |
| 22.21 | The bake-off on the gold set: the parser tier, a local model with and without review, the cloud models chosen | Step 11.21 here (#7955) | 22.7, 22.15, 22.16 | which model to trust for which language and genre, measured |
| 22.22 | The paragraph attributes by default, and stays attributed when a person confirms | Step 11.22 here (#7822) | 22.8, 22.12 | "according to the book of miracles, it healed a child", before and after confirmation |
| 22.23 | Gold pages through extraction, review and the paragraph, scored end to end | Step 11.23 here (#7956) | 22.7, 22.15, 22.22 |  |
| 22.24 | A language's table is a data file; seams | `kg/kg-paragraph-realisation.md` Step 2.1 (#6842) | nothing |  |
| 22.25 | The frame's lists, dates and plurals from published locale data; Grammatical Framework measured as a spike | Step 11.24 here (#7957) | 22.24 | French, Portuguese, Italian, German, Latin and Arabic lives join their clauses |
| 22.26 | A statement keeps its language; the translation is a record on the statement; the English fields migrated | `kg/kg-entities-and-statements.md` Steps 9.1 and 9.2 (#7162) | 8, 22.1 |  |
| 22.27 | The translate-statements step writes the record; an edited original makes it stale; the living check before it sends | the same, Step 9.3 (#7162) | 22.6, 22.26 |  |
| 22.28 | Two paragraphs from one plan; the second reads stored translations | `kg/kg-paragraph-realisation.md` Step 5.1 (#7162) | 22.24, 22.26 |  |
| 22.29 | The translated paragraph's label, the name kept, an institution glossed once, a period term in brackets, the same passage opened | Step 11.25 here (#7825) | 22.27, 22.28 | a translation that cannot be mistaken for the record |
| 22.30 | The knowledge pipeline is a recipe: Extract, Review, Check, Write, Paragraph, each a stage with its settings | Step 11.27 here (#7959) | 22.3, 22.4, 22.5, 22.6, 22.13, 22.15 | the path from a page to a paragraph is seen, and each part can be changed |
| 22.31 | The five knowledge stages in the Recipe Designer: a stage page each, with its model, guidance, schema version and cap | Step 11.28 here (#7960) | 22.30 | a historian chooses the model that extracts and the one that reviews, where every other stage is chosen |
| 22.32 | Try the knowledge stages on a sample page: the extracted and the reviewed statements, with every verdict, and nothing written | Step 11.29 here (#7961) | 22.30 |  |
| 22.33 | The sample page's extracted and reviewed statements side by side in the Recipe Designer, with the verdicts and the page | Step 11.30 here (#7962) | 22.31, 22.32 | before a run, a historian sees what the models would make of one of their pages, and why each statement was kept, fixed or refused |
| 22.34 | The bake-off is a recipe comparison: knowledge stages compared on the project's sample pages and on the gold set, in the designer's Compare | Step 11.31 here (#7963) | 22.21, 22.30 | "Compare" on the Extract stage says which model to trust on these pages, measured |
| 22.35 | View data from the statement graph, every mark with its statements; a table for each kind of event with columns from its roles, totals with units | Step 11.32 here (#7964) | 22.5, 22.9 |  |
| 22.36 | The event tables in the app: sorted, filtered, grouped, totalled, exported; a cell opens its statements and their words on the page | Step 11.33 here (#7965) | 22.35 | "all valuations: thing, material, condition, amount, appraiser, date, folio" as a table that opens its sources |
| 22.37 | Counts, sums and medians over time and by category at any level, and a pivot across two dimensions, with units and with disagreement shown | Step 11.34 here (#7966) | 14, 22.35 |  |
| 22.38 | Charts and the pivot drawn in the app: bars, lines and stacks over time and by category; a bar or a cell opens its statements | Step 11.35 here (#7967) | 22.36, 22.37 | what was valued, by category and decade, seen at a glance and opened to the page |
| 22.39 | The network, the timeline and the map read the shape: edges are kinds of event, dates are spans at their precision, places keep their hierarchy and uncertainty | Step 11.36 here (#7968) | 22.35 |  |
| 22.40 | The network, timeline and map in the app draw what the shape holds, and every node, edge, bar and pin opens its statements | Step 11.37 here (#7969) | 22.39 | who is joined to whom through sales and baptisms, in a chosen period |
| 22.41 | The disagreement view: rival statements side by side, each with its source and its words, and the checks that failed | Step 11.38 here (#7970) | 22.5, 22.18, 22.36 | where the sources disagree, in one place, never averaged away |
| 22.42 | Every change to a statement is a revision, never an overwrite; evidence is re-anchored when the transcription changes | Step 11.40 here (#7972) | 22.1 | a model's fix and a person's edit can both be seen and undone |
| 22.43 | Adding sources runs the project's default knowledge recipe in the background: local by default, cloud only when chosen and under the cap, with a setting for how much runs unasked | Step 11.60 here (#7974) | 22.20, 22.30 | a folder dropped in is read, extracted, reviewed and checked without opening the Recipe Designer |
| 22.44 | The automatic run in the app: progress and estimate, the setting, and a notification when a folder is done with its counts and what needs your eye | Step 11.62 here (#7975) | 22.43 | "Tena 1770: 8 pages read, 212 statements, 9 need your eye" |
| 22.45 | Every folder has an overview, generated from the graph: its calendar, index, glossary, valuations, quality report, people by role, map and timeline, each section present once its step has landed | Step 11.63 here (#7976) | 22.35 |  |
| 22.46 | The folder's Overview page in the app: opened from the folder, updating as runs finish, every line opening its statements and their words on the page | Step 11.64 here (#7977) | 22.36, 22.45 | a tester adds a folder, waits, and sees what is in it without building anything |
| 22.47 | One queue of what needs a person: failed checks, proposed categories and memberships, same-entity proposals, disagreements and changed evidence, with decisions in bulk | Step 11.65 here (#7978) | 22.15, 22.17 |  |
| 22.48 | The review queue in the app: Knowledge › Needs Your Eye, filtered by kind and folder, each item beside its words on the page, accept or fix many at once | Step 11.66 here (#7979) | 22.2, 22.47 | one place to spend twenty minutes and leave the folder better |
| 22.49 | A re-run does only what changed (a new page, a corrected transcription, a better model) and keeps every decision, re-anchoring evidence | Step 11.61 here (#7980) | 22.19, 22.42, 22.43 | correcting one line of a transcription re-reads that page, and what was confirmed on it stays confirmed |
| 22.50 | A statement's history in the Inspector: its versions side by side, who made each and why, and revert | Step 11.41 here (#7981) | 22.2, 22.42 | "proposed by one model: 3,501 · fixed by another: 3,051, the figures and the total agree · confirmed by a person" |
| 22.51 | Extraction speaks the taxonomy: kinds from the closed list, the project's categories first, the sources' word always kept | Step 11.42 here (#7973) | 11, 12, 14, 22.9, 22.15 | a chasuble lands under liturgical vestments if the project has that branch; its own word, "casulla", stays beside it either way |
| 22.52 | A model may add a category when nothing fits: reused first, placed under the best parent, named in the project's language, marked as a model's, and the person's to accept, rename, merge, move or delete | Step 11.68 here (#7982) | 22.51 | a project with no tree for tools gets "herramientas" with its nine members, marked proposed, and its historian keeps, renames or deletes it |
| 22.53 | Starter trees offered from a published vocabulary: branches of the Getty AAT's Objects facet, picked, renamed, pruned and extended by the person | Step 11.43 here (#7983) | 15 | a project starts with "lighting devices › candlesticks" instead of an empty tree, if it wants to |
| 22.54 | Proposed memberships and model-made categories reviewed in bulk: accept, rename, merge, move or delete, many at once, each opening its words | Step 11.44 here (#7984) | 22.51, 22.52 | forty proposed candlesticks are accepted in one sitting; "herramientas de labranza", made by a model, is renamed and kept |
| 22.55 | Indexes of persons, places, things and subjects, with folio references and the variants of each name grouped | Step 11.45 here (#7985) | 22.10, 22.35 |  |
| 22.56 | A calendar of documents (regesta): one entry per document, generated from its own facts and its events | Step 11.46 here (#7986) | 22.12, 22.35 |  |
| 22.57 | A concordance and glossary of the sources' own terms: each with its contexts, its variants, its dates and the category a person accepted | Step 11.47 here (#7987) | 14, 22.10, 22.35 |  |
| 22.58 | "What needs your eye": a report of failed totals, words against figures, missing prices and dates, unidentified items, refused spans and changed evidence | Step 11.48 here (#7988) | 22.3, 22.5, 22.35 |  |
| 22.59 | The indexes, the calendar of documents, the glossary and "What Needs Your Eye" in the app, every entry opening its source | Step 11.49 here (#7989) | 22.36, 22.55, 22.56, 22.57, 22.58 | an index a historian would have made by hand, a calendar of the volume, the sources' vocabulary, and a worklist |
| 22.60 | A document's results in its Inspector: its calendar entry, its paragraph, its statements and a quality badge | Step 11.67 here (#7990) | 22.2, 22.56, 22.58 | select a document and read what it says, in one line and in full |
| 22.61 | Price series by category and year: medians and ranges in one unit, outliers flagged, conversion only by a stated rate | Step 11.51 here (#7991) | 22.37 |  |
| 22.62 | Lists of people by role: every notary, witness, godparent, appraiser or buyer, with dates, places and the documents that name them | Step 11.55 here (#7992) | 22.10, 22.35 | the witnesses of a notary's register, counted |
| 22.63 | Coverage on the archive's own structure, who proposed, changed and confirmed, and where the record is uncertain or silent | Step 11.74 here (#7993) | 22.15, 22.35 |  |
| 22.64 | The project's vocabulary in use: kinds, categories, kinds of event and roles with their counts and the sources' terms behind each | Step 11.75 here (#7994) | 11, 22.35 |  |
| 22.65 | Coverage, provenance, gaps and the vocabulary in use, in the app, each count opening what it counts | Step 11.78 here (#7995) | 22.36, 22.63, 22.64 | "folios 14 to 58: all read, 31 reviewed by a person"; a paragraph of method with real numbers |
| 22.66 | The graph explored from one entity, paths between two, and co-occurrence in a document or an event, as data with the statements behind every edge | Step 11.69 here (#7996) | 22.39 |  |
| 22.67 | The graph explorer in the app: start from an entity, expand, filter, ask how two are connected, and see who appears together | Step 11.71 here (#7997) | 22.40, 22.66 | "how is the notary connected to the hacienda?" answered with the documents that say so |
| 22.68 | Family trees from stated kinship, and hierarchies: a place in a place, an office in an institution, the category tree | Step 11.72 here (#7998) | 14, 22.39 |  |
| 22.69 | Structural predictions by stated rules, with their reasoning: the same entity across pages, an unreadable unit from the page's other prices, a missing official from the co-signers; meaning is never predicted from spelling alone | Step 11.79 here (#7999) | 22.5, 22.17, 22.47 | "perhaps the same estate (0.82: same kind, names share five of six words)"; "reales, because every other per-unit price on this page is in reales" |
| 23 | **The paragraph** drawn in the Reader | `kg/kg-paragraph-realisation.md` Step 4.1 (#4838); its Steps 1.1 to 1.3 are built (#6846, #6835, #6836 closed). The Reader's wiring: it draws whatever the engine gives | nothing | an entity read as prose, every clause opening its statement |
| 24 | A link is a proposal with reasons; the person decides | `kg/people-and-lives.md` Step 1.3 (#7003) | 9 | "are these two the same" is a decision |
| 25 | **Suggested** in the Inspector, showing the suggestions that are built (R39) | Step 1.14 here | nothing | a likely link or fact, labelled as a suggestion, decided where the entity is |
| 26 | The paragraph says who says so: attribution, disagreement, agency that is not a person's as the source states it; the tables for French, Portuguese, Italian, German, Latin and Arabic; lives in more than one language | #7822 (`kg/kg-paragraph-realisation.md` Stages 2 and 3; its Step 2.4 is #6839); attribution itself is row 22.22, the repairs row 22.8, the tables rows 22.24 and 22.25 | 23, 22.22, 22.25 | "según el libro de milagros, sanó a un niño", never "sanó a un niño" |
| 26.1 | The translated paragraph in the Reader, labelled "Translation · machine · from <language>", with a way back | Step 11.26 here (#7958) | 23, 22.29 | the original and its translation, never confused |
| | **Cut 2: rights before anything leaves, then the graph and its export** | | | |
| 27 | A rights record on an entity | Step 2.1 here | nothing | a sacred object restricted as a thing |
| 28 | A statement follows its evidence and its entities | Step 2.2 here | 27 | |
| 29 | Sensitivity; sensitive by default asks first | Step 2.3 here | 14, 27 | human remains and labelled items are asked about |
| 30 | **The one gate**, behind the RDF export, the SPARQL endpoint and the table exports | Step 2.4 here | 28, 29 | what is restricted does not leave |
| 31 | One audit row per export and per publish | Step 2.6 here | 30 | where the material went |
| 32 | The Rights section in the Inspector; the withheld report; the asks-first sheet | Step 2.7 here | 30, 31 | rights seen and set, and true when set |
| 33 | The mapping as one table, checked against the vocabularies | Step 4.1 here | 11, 14 | |
| 34 | The base address; kinds, categories and cards in the graph | Step 4.2 here | 13, 30, 33 | the taxonomy can be asked |
| 35 | Statements carry their provenance; imported facts say their source | Step 4.3 here | 33 | |
| 36 | The endpoint answers the project's own people only | Step 4.5 here | 30 | |
| 37 | **Export** the graph and the tables, with what was withheld; Export Knowledge Graph in the File menu | Step 4.6 here; `kg/kg-enrichment.md` Step 1.2 (#4827) | 31, 32, 34, 35 | the taxonomy exported, rights applied |
| 37.1 | TEI of the transcription with persName, placeName, objectName, date and measure tagged from the statements | Step 11.54 here (#8000) | 22.10, 22.11, 30 |  |
| 37.2 | A citation for each statement, in the project's style, and as CSL data | Step 11.56 here (#8001) | 22.12, 30 |  |
| 37.3 | Catalogue records from the graph: a Linked Art record for a thing, and a record for a person | Step 11.57 here (#8002) | 22.11, 33, 37 |  |
| 38 | The image and the candlestick as fixtures | Step 3.5 here | 12, 14 | |
| 39 | One of every record type is found by a query | Step 4.7 here | 34, 35, 38 | |
| 40 | The graph measured at 500,000 statements; its age said | Step 4.4 here | 34 | (R5: the number the store is ruled on) |
| | **Cut 3: lives, chains, places and search** | | | |
| 41 | Split and merge, with undo | `kg/people-and-lives.md` Step 1.4 (#7004) | 24 | |
| 42 | The fit between two lives | the same, Step 3.1 (#7011) | 24 | |
| 43 | The review pairs, decided by key | the same, Step 3.2 (#7012) | 41, 42 | "are these two the same" has a screen |
| 44 | Relations as typed links | the same, Step 1.5 (#7005) | 10, 24 | |
| 45 | The life page as data | the same, Step 2.1 (#7007) | 44 | |
| 46 | The life page in the Reader | the same, Step 2.2 (#7008) | 45 | a life read, every line sourced |
| 47 | Life pages for things, nature and the spiritual (the rest of Step 6.1) | the same, Step 6.1 (not filed) | 10, 45 | the life of a house or a saint |
| 48 | The life band and the people around a person | the same, Step 4.1 (#7014) | 45 | |
| 49 | Who names whom; the lists counted | the same, Step 4.2 (#7015) | 48 | the grouping and counts the next row stands on |
| 50 | Types and category trees edited in the Entities table, grouped by kind, with their counts | `kg/ontological-layer.md` Step 1.4 (#7380) | 12, 14, 49 | the historian's own taxonomy, edited where it is used |
| 51 | Statement kinds and certainty levels in the Entities table | Step 1.6 here | 50 | "sworn testimony" and "hearsay", counted |
| 52 | A thing is its mentions; same-thing reasons | `kg/things-and-their-lives.md` Step 1.1 (#7381) | 9, 10, 24 | the candlestick's three mentions joined |
| 52.1 | Two records compared over time: an inventory against a later one or an auction, what is in both, what is gone, what was sold, what changed condition or value | Step 11.50 here (#8003) | 22.11, 22.35, 52 |  |
| 53 | Transaction kinds seeded, with roles | the same, Step 1.2 (#7382) | 19, 52 | sale, gift, bequest, pawn, move |
| 54 | The chain as data: links, gaps, forks, three strands | the same, Step 2.1 (#7383) | 53 | |
| 54.1 | Flows of ownership and custody: from whom to whom, how much, in a period, as data for a flow diagram | Step 11.52 here (#8004) | 22.35, 54 |  |
| 54.2 | The comparison, the price series and the flows drawn in the app, each mark opening its statements | Step 11.53 here (#8005) | 22.38, 22.61, 52.1, 54.1 | what left an estate between two inventories; what candlesticks cost by decade; where a college's things went |
| 55 | Events for every kind | Step 3.1 here | 53 | a church has a beginning and an end |
| 56 | Strands as an open list; a chain for an added strand | Step 3.3 here | 54 | "use", and a project's own questions |
| 57 | One model of a life for every kind | `kg/ontological-layer.md` Step 1.2 (#7378) | 11, 48, 54 | |
| 58 | The chain on the life page, and exported | `kg/things-and-their-lives.md` Step 2.2 (#7384) | 30, 47, 54 | who held it, with the gaps |
| 59 | Strands added and renamed; the strand menu on the life page | Step 3.4 here | 50, 56, 58 | |
| 60 | Lives, chains, strands and tracks in the graph | Step 4.8 here | 33, 56 | |
| 61 | The example queries; the house and the person as fixtures | Step 4.9 here | 38, 60 | "every object given to a confraternity between 1700 and 1750" |
| 62 | The gazetteer and the name list as views; the preferred form | Step 5.1 here | 12 | |
| 63 | Links confirmed; what an authority adds kept apart | Step 5.2 here; `kg/kg-enrichment.md` Step 2.2 (#1674) | 24, 62 | |
| 64 | Merges proposed; quality shown | Step 5.3 here | 24, 62 | the worklist of unresolved names |
| 65 | The track of an entity | Step 5.4 here | 53 | |
| 66 | The track drawn; "as of" and Linked Places get a door (the historical map as ground waits, outside this table, for `../source/maps-and-georeference.md` Step 5.2) | Step 5.5 here | 65 | where the image was, and which page says so |
| 67 | The gazetteer and the name list exported | Step 5.6 here | 30, 62 | |
| 68 | Names, things, places, statements and categories as their own rows in a keyword search | Step 10.1 here; `kg/kg-rendering.md` Step 1.5 (#4604) draws them | 11, 14 | typing "blandón" finds the candlesticks |
| 69 | A search compiles to SPARQL | Step 10.2 here; `../ui/search.md` Step 5.1 (#7207) | 34 | |
| 70 | Graph tokens, on Fichero Server | Step 10.3 here | 69 | |
| 71 | Graph in the search button's menu, written with tokens | Step 10.4 here; `../ui/search.md` Step 3.9 | 70 | "altar furniture and beneath" without a query language |
| 72 | Results as rows that open | Step 10.5 here | 71 | |
| 73 | Show Query, Save, Run Again, Export Results | Step 10.6 here; `kg/kg-store-and-query.md` Steps 5.2 and 5.3 (#7549) | 30, 72 | |
| 73.1 | A view is saved, placed on the canvas and exported as an image, as CSV and as the SPARQL that made it | Step 11.39 here (#7971) | 73, 22.36, 22.38 | a chart in a chapter can be re-run and checked by someone else |
| 73.2 | A data package: the tables of the views as CSV and XLSX, the graph as RDF, and a README of provenance | Step 11.58 here (#8006) | 37, 73.1 |  |
| 73.3 | The exports in the app: TEI, citations, catalogue records and the data package under File › Export, each saying first what is withheld | Step 11.59 here (#8007) | 32, 37.1, 37.2, 37.3, 73.2 | a researcher hands a repository a package it can keep |
| 74 | Ask shows its search before it runs | Step 10.7 here | 71 | |
| 75 | Counts and spans | Step 10.8 here | 60, 70 | |
| 76 | Gaps in chains | Step 10.9 here | 60, 70 | "things with gaps in their chain", asked in the search field |
| 77 | Sources disagree | Step 10.10 here | 70 | |
| 78 | The gate behind every other door | Step 2.5 here | 30 | |
| 79 | Copyright status from the vocabularies | Step 2.8 here | 27, 32 | |
| 80 | The Local Contexts Hub connection; labels carried (R7) | Step 2.9 here | 29, 32 | a community's labels, read from the Hub |
| 81 | Labels refreshed; who decided | Step 2.10 here | 80 | |
| 82 | The whole-project graph as a scope; Rebuild Graph as a command | Step 1.7 here | nothing | |
| 83 | Unmerge a statement; find duplicates in bulk | Step 1.8 here | nothing | |
| 84 | Include an item in a project's graph, or leave it out | Step 1.10 here | nothing | |
| 85 | Comments on names and statements | Step 1.11 here | nothing | |
| 86 | Statements grouped and compared by who says them | Step 1.12 here | nothing | what each witness says, side by side |
| 87 | The second SPARQL door is a documented alias, behind the same refusals | Step 1.13 here | 1, 30 | |
| 88 | The click-around walk of Alpha's acceptance | Step 4.10 here | 32, 37, 46, 58, 61, 66, 73 | |
| 89 | One predictor per project; training; reasons; decide with undo | `kg/kg-predictions.md` Steps 1.1 to 1.4 (#7365 to #7368); they wait, outside this table, for `kg/kg-store-and-query.md` Stage 2 and `../compute/correct-measure-distil.md` Steps 1.1 to 2.2 | 24 | |
| 90 | The predictor's suggestions replace the built ones in the Suggested section, with no change of screen | the same, Step 2.1 (#7369) | 25, 89 | a measured band in words on every suggestion |
| 90.1 | Clusters and centrality by named, deterministic methods, with their parameters shown | Step 11.70 here (#8008) | 22.66, 90 |  |
| 90.2 | Sequences: the usual order of kinds of event in a process, and the cases that break it | Step 11.73 here (#8009) | 22.35, 90 |  |
| 90.3 | Small multiples, and two collections compared: the same view for each folder, period or project, on one scale | Step 11.76 here (#8010) | 22.37, 90 |  |
| 90.4 | Family trees and hierarchies, sequences, clusters and small multiples drawn in the app | Step 11.77 here (#8011) | 22.38, 22.68, 90, 90.2, 90.3 | a family as the sources state it; the usual course of a lawsuit and the three that ran otherwise |

**After Alpha**, in this order: a source can be the thing (Step 3.2); the published site's static RDF (Step
4.11); the Linked Art profile (Step 4.12); the outside sources in the owner's order (Stage 6, each adapter a
step); searching by steps, by distance and by what may leave (Steps 10.11 to 10.13); library entries (Stage 7);
archaeological data with the matrix editor (Stage 8); 3D models, point clouds and reflectance images (Stage 9);
the time-period stamp retired (Step 1.9, after `kg/kg-predictions.md` Step 3.3); the guard's baseline empty (Step
1.15); and, before 1.0, the mapping and the labels reviewed twice, independently, and validated by machine (Step 4.13, R41). The stages below are
numbered by subject, not by order; the table is the order. The other steps of the children (the rest of the
stitch bench, the rest of the paragraph, predictions' journey, the concept sheet) follow their own orders beside
these.

### Stage 1 — A hole closed, and what is built, seen

#### Step 1.1 — A `SERVICE` clause is refused
- Behaviours: `etp.ld.service-is-refused-until-asked-for`
- Tests: test_sparql_service_is_refused.py
- Size: S

Fichero Server. A bug in what ships, filed as one and built first.

#### Step 1.2 — The written entity views are mounted or deleted
- Behaviours: `etp.screen.written-views-are-mounted`
- Tests: EntitiesScreensReachabilityTests.swift
- Size: M

App. One decision per view, recorded on #4828.

#### Step 1.3 — How many sources back a fact, in the Inspector and as a column
- Behaviours: `etp.screen.fact-cross-check`
- Tests: FactCrossCheckTests.swift
- Size: S

App, on routes that exist.

#### Step 1.4 — A statement's links listed, edited and removed in the Inspector
- Behaviours: `etp.screen.statement-links`
- Tests: StatementLinksInspectorTests.swift
- Size: S

App, on routes that exist.

#### Step 1.5 — Curation rules listed; the Mentions column, documents and neighbours
- Behaviours: `etp.screen.curation-rules-list`, `etp.screen.entity-browsing-aids`
- Tests: CurationRulesListTests.swift, EntityBrowsingAidsTests.swift
- Size: M

App, on routes that exist.

#### Step 1.6 — Statement kinds and certainty levels in the Entities table
- Behaviours: `etp.screen.statement-kinds-and-certainty`
- Tests: OntologyTableEditTests.swift
- Size: S

App, on routes that exist. After `kg/ontological-layer.md` Step 1.4, whose table and commands it uses.

#### Step 1.7 — The whole-project graph as a scope; Rebuild Graph as a command
- Behaviours: `etp.screen.whole-project-graph`, `etp.screen.rebuild-graph-is-a-command`
- Tests: WholeProjectGraphScopeTests.swift, RebuildGraphCommandTests.swift
- Size: M

App, on a page and a route that exist (R17).

#### Step 1.8 — Unmerge a statement; find duplicates in bulk
- Behaviours: `etp.screen.statement-unmerge-and-bulk-duplicates`
- Tests: StatementUnmergeTests.swift, FindDuplicatesTests.swift
- Size: M

App, on routes that exist.

#### Step 1.9 — The time-period stamp is retired
- Behaviours: `etp.screen.time-period-stamp-is-retired`
- Tests: test_time_period_stamp_is_gone.py
- Size: S

After `kg/kg-predictions.md` Step 3.3 (#7374). Its tests are replaced by that step's, none deleted before.

#### Step 1.10 — Include an item in a project's graph, or leave it out
- Behaviours: `etp.screen.inclusion-in-a-projects-graph`
- Tests: InclusionInGraphTests.swift
- Size: S

App, on routes that exist (R37).

#### Step 1.11 — Comments on names and statements
- Behaviours: `etp.screen.comments-on-names-and-statements`
- Tests: test_kg_comments_write.py, CommentsInspectorTests.swift
- Size: M

The read route exists; the step adds the audited write if the action layer has none (R37).

#### Step 1.12 — Statements grouped and compared by who says them
- Behaviours: `etp.screen.statements-by-speaker`
- Tests: StatementsBySpeakerTests.swift
- Size: M

App: the two written speaker views, mounted (R37).

#### Step 1.13 — The second SPARQL door is a documented alias
- Behaviours: `etp.screen.second-sparql-door-is-a-documented-alias`
- Tests: test_sparql_alias_is_the_same_door.py
- Depends on: 1.1
- Size: S

Fichero Server (R37). After Step 2.4, whose gate both doors pass.

#### Step 1.14 — Suggested in the Inspector, showing the suggestions that are built
- Behaviours: `etp.screen.suggested-shows-what-is-built`
- Tests: SuggestedSectionTests.swift
- Size: M

App, on routes that exist (R39). `kg/kg-predictions.md` Step 2.1 (#7369) later changes what feeds the section, not the screen.

#### Step 1.15 — Every capability has a screen: the guard's baseline for these families is empty
- Behaviours: `etp.screen.every-capability-has-a-screen`
- Tests: EntitiesScreensReachabilityTests.swift
- Depends on: 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.10, 1.11, 1.12, 1.13, 1.14
- Size: S

Closes last, after the children's screens; the guard itself is #7820's.

### Stage 2 — Rights of cultural property

#### Step 2.1 — A rights record on an entity
- Behaviours: `etp.rights.on-an-entity`
- Tests: test_rights_on_an_entity.py
- Size: M

Fichero Server, on `models/rights.py` and the one permission check.

#### Step 2.2 — A statement follows its evidence and its entities
- Behaviours: `etp.rights.a-statement-follows-its-evidence-and-its-entities`
- Tests: test_statement_rights_are_derived.py
- Depends on: 2.1
- Size: S

Fichero Server.

#### Step 2.3 — Sensitivity marks; sensitive by default asks first; held when nobody is there
- Behaviours: `etp.rights.sensitivity-is-set-by-a-person`, `etp.rights.sensitive-by-default-asks-first`
- Tests: test_sensitivity_marks.py, test_sensitive_by_default_asks_first.py
- Depends on: 2.1
- Size: M

Fichero Server: the marks, the defaults, the store of decisions and the held list (R40). The sheet and the Waiting for You list are Step 2.7's.

#### Step 2.4 — The one gate, behind the RDF export, the SPARQL endpoint and the table exports
- Behaviours: `etp.rights.one-gate-for-everything-that-leaves`
- Tests: test_one_gate_for_what_leaves.py
- Depends on: 2.2, 2.3
- Size: M

Fichero Server. With `source.rights.exports-leave-out` of `../source/rights-and-access.md`.

#### Step 2.5 — The gate behind every other door
- Behaviours: `etp.rights.the-gate-is-behind-every-other-door`
- Tests: test_every_door_calls_the_gate.py
- Depends on: 2.4
- Size: M

IIIF, the site, MCP, the command line, what Ask sends, outside look-ups. Split by door if it passes 2,500 lines.

#### Step 2.6 — One audit row per export and per publish
- Behaviours: `etp.rights.every-release-is-audited`
- Tests: test_release_audit.py
- Depends on: 2.4
- Size: S

Fichero Server (R3).

#### Step 2.7 — The Rights section in the Inspector; the withheld report; the asks-first sheet; Waiting for You
- Behaviours: `etp.rights.seen-and-set-in-the-app`
- Tests: RightsInspectorTests.swift, test_rights_api_refuses.py, SensitiveAsksFirstSheetTests.swift, WaitingForYouListTests.swift
- Depends on: 2.4, 2.6
- Size: M

App. Never before Step 2.4: a Rights section must be true when set. With `source.rights.restricted-is-said`. Two batches (the section; the sheet and the list) if it passes 2,500 lines.

#### Step 2.8 — Copyright status from the vocabularies; the licence of exported data
- Behaviours: `etp.rights.statements-and-licences-from-the-vocabularies`
- Tests: test_rights_vocabularies.py
- Depends on: 2.1
- Size: M

Fichero Server, then the field in the Rights section.

#### Step 2.9 — The Local Contexts Hub connection; labels carried
- Behaviours: `etp.rights.hub-connection-reads-the-projects-labels`, `etp.rights.community-labels-are-carried-never-invented`
- Tests: test_hub_connection.py, LocalContextsSettingsTests.swift, test_community_labels_are_carried.py
- Depends on: 2.3, 2.7
- Size: M

R7. Built against the Hub's API v2 and tested on its sandbox with recorded answers; the step reads the response's field names from the API, which the review of 2026-12-15 could not confirm. Engine and app may be two batches.

#### Step 2.10 — Labels refreshed; who speaks and who decided
- Behaviours: `etp.rights.labels-refresh-and-say-who-decided`
- Tests: test_labels_refresh.py, test_who_decided_is_required.py
- Depends on: 2.9
- Size: S

### Stage 3 — Lives

#### Step 3.1 — Events for every kind
- Behaviours: `etp.life.events-for-every-kind`
- Tests: test_event_kinds_for_every_kind.py
- Size: S

Fichero Server. After `kg/things-and-their-lives.md` Step 1.2, whose seeded list it extends.

#### Step 3.2 — A source can be the thing
- Behaviours: `etp.life.a-source-can-be-the-thing`
- Tests: test_source_is_the_thing.py
- Size: M

Fichero Server, then the "this thing itself" group on the entity's page (R9).

#### Step 3.3 — Strands as an open list; a chain for an added strand
- Behaviours: `etp.life.strands-are-a-seeded-open-list`, `etp.life.an-added-strand-is-a-chain-like-any-other`
- Tests: test_strands_are_an_open_list.py, test_chain_for_an_added_strand.py
- Size: M

Fichero Server (R31). After `kg/things-and-their-lives.md` Step 2.1, whose three strands become the first three of the list.

#### Step 3.4 — Strands added and renamed; the strand menu on the life page
- Behaviours: `etp.screen.strands-are-added-and-renamed`
- Tests: StrandsEditTests.swift, StrandsOnLifePageTests.swift
- Depends on: 3.3
- Size: M

App. After `kg/things-and-their-lives.md` Step 2.2 and `kg/ontological-layer.md` Step 1.4.

#### Step 3.5 — The worked examples as fixtures: the image and the candlestick
- Behaviours: `etp.life.worked-examples-are-fixtures`
- Tests: test_etp_worked_examples.py
- Size: M

The fixture harness and the first two examples. The house and the person are added by Step 4.9, the book by Step 7.4, the find by Step 8.4.

### Stage 4 — Linked data

#### Step 4.1 — The mapping as one table, checked against the pinned vocabularies
- Behaviours: `etp.ld.mapping-is-one-table`
- Tests: test_rdf_mapping_table.py
- Size: M

Fichero Server: the data file, the check against each vocabulary's own schema file (CIDOC-CRM 7.1.3, CRMarchaeo 2.1.1, CRMsci 3.2, CRMdig 5.0, the Linked Art context), the generated reference page. No export changes in this step. The table says "reviewed 2026-12-15, awaiting an expert" until Step 4.13.

#### Step 4.2 — The base address; kinds, categories and cards in the graph
- Behaviours: `etp.ld.base-address-is-the-projects`, `etp.ld.kinds-categories-and-cards-in-the-graph`
- Tests: test_rdf_base_address.py, test_rdf_kinds_categories_cards.py
- Depends on: 4.1, 2.4
- Size: M

Fichero Server.

#### Step 4.3 — Statements carry their provenance; imported facts say their source
- Behaviours: `etp.ld.statements-carry-their-provenance`, `etp.ld.import-says-where-it-came-from`
- Tests: test_rdf_statement_provenance.py, test_imported_facts_say_their_source.py
- Depends on: 4.1
- Size: M

#### Step 4.4 — The graph measured at 500,000 statements; its age said; brought up to date in place
- Behaviours: `etp.ld.sparql-graph-is-kept-not-rebuilt`
- Tests: test_sparql_graph_is_cached.py
- Depends on: 4.2
- Size: M

Measures first, on the 8 GB M1, and adds the ratchet case; the numbers decide R5's "only if slow".

#### Step 4.5 — The endpoint answers the project's own people only
- Behaviours: `etp.ld.endpoint-is-not-public`
- Tests: test_sparql_endpoint_callers.py
- Depends on: 2.4
- Size: S

R27.

#### Step 4.6 — Export the graph and the tables, with what was withheld
- Behaviours: `etp.ld.export-profiles`
- Tests: test_export_profiles.py
- Depends on: 4.2, 4.3, 2.4, 2.6
- Size: M

With `kg/kg-enrichment.md` Step 1.2 (#4827: the command in the File menu). The first step of this spec that lets anything leave.

#### Step 4.7 — One of every record type is found by a query
- Behaviours: `etp.ld.everything-is-queryable`
- Tests: test_everything_is_queryable.py
- Depends on: 4.2, 4.3, 3.5
- Size: S

The conformance test names what is not yet in the fixtures and grows with them.

#### Step 4.8 — Lives, chains, strands and tracks in the graph
- Behaviours: `etp.ld.lives-in-the-graph`
- Tests: test_rdf_lives.py
- Depends on: 4.1, 3.3
- Size: M

After `kg/things-and-their-lives.md` Step 2.1.

#### Step 4.9 — The example queries; the house and the person as fixtures
- Behaviours: `etp.ld.examples-a-historian-would-run`
- Tests: test_sparql_examples_run.py
- Depends on: 4.8, 3.5
- Size: M

#### Step 4.10 — The click-around walk of Alpha's acceptance
- Behaviours: `etp.ld.the-acceptance-walk-is-a-test`
- Tests: EntitiesWorkedExamplesUITests.swift
- Depends on: 4.6, 4.9
- Size: M

App. After the screens its sentences name.

#### Step 4.11 — The published site carries the RDF as files
- Behaviours: `etp.ld.public-site-gets-a-static-export`
- Tests: test_site_static_rdf.py
- Depends on: 4.6, 2.5
- Size: S

R27. With `../export/public-site.md`.

#### Step 4.12 — The Linked Art profile
- Behaviours: `etp.ld.linked-art-profile`
- Tests: test_linked_art_profile.py
- Depends on: 4.8
- Size: M

Offered below the Release tier until Step 4.13 (R33; #4826).

#### Step 4.13 — The mapping and the labels are reviewed twice, independently, and validated by machine before 1.0
- Behaviours: `etp.ld.mapping-is-expert-reviewed-before-1-0`
- Tests: test_mapping_review_gate.py
- Depends on: 4.1
- Size: S

R41 (correcting R33). The test is the gate and runs the machine validation (Linked Art's JSON-LD shapes, the CIDOC-CRM RDFS); the two reviews are two separate sessions' work, recorded in the data file.

### Stage 5 — Places

#### Step 5.1 — The gazetteer and the name list as views of the Entities table; the preferred form
- Behaviours: `gazetteer.one-per-project`, `names.one-per-project`, `names.preferred-form-rule`
- Tests: test_project_gazetteer.py, test_project_name_list.py, test_preferred_form_rule.py
- Size: M

On the folded spec's fixtures.

#### Step 5.2 — Links confirmed; what an authority adds kept apart
- Behaviours: `gazetteer.links-proposed-confirmed`, `gazetteer.enrichment-kept-apart`
- Tests: test_authority_links_are_confirmed.py, test_enrichment_is_kept_apart.py
- Depends on: 5.1
- Size: M

After `kg/kg-enrichment.md` Step 2.2 (#1674) and `kg/people-and-lives.md` Step 1.3.

#### Step 5.3 — Merges proposed; quality shown
- Behaviours: `names.merge-is-a-proposal`, `gazetteer.quality-shown`
- Tests: test_name_list_merge_proposals.py, test_gazetteer_quality_counts.py
- Depends on: 5.1
- Size: M

After `kg/people-and-lives.md` Step 1.3.

#### Step 5.4 — The track of an entity
- Behaviours: `etp.place.track-of-an-entity`
- Tests: test_entity_track.py
- Size: S

Fichero Server.

#### Step 5.5 — The track drawn on either map; "as of" and Linked Places get a door
- Behaviours: `etp.place.track-drawn-on-either-map`, `etp.place.as-of-and-linked-places-have-a-door`
- Tests: EntityTrackMapTests.swift, PlaceAsOfTests.swift
- Depends on: 5.4
- Size: M

The historical map as ground waits for `../source/maps-and-georeference.md` Step 5.2; the contemporary map does not.

#### Step 5.6 — The gazetteer and the name list exported
- Behaviours: `gazetteer.export`
- Tests: test_gazetteer_export.py
- Depends on: 5.1, 2.4
- Size: M

### Stage 6 — Outside sources behind one interface

#### Step 6.1 — The interface, the registry, Wikidata as its first adapter
- Behaviours: `etp.authority.one-interface`
- Tests: test_authority_source_interface.py
- Size: M

With `kg/kg-enrichment.md` Step 2.1 (#4757).

#### Step 6.2 — Nothing restricted is sent unasked
- Behaviours: `etp.authority.nothing-restricted-is-sent-unasked`
- Tests: test_outside_lookup_passes_the_gate.py, OutsideLookupSheetTests.swift
- Depends on: 6.1, 2.5
- Size: M

R30. Before any new adapter.

#### Step 6.3 — FactGrid
- Behaviours: `etp.authority.factgrid`
- Tests: test_authority_factgrid.py
- Depends on: 6.2
- Size: S

#### Step 6.4 — The Getty vocabularies; categories matched to AAT
- Behaviours: `etp.authority.getty`
- Tests: test_authority_getty.py
- Depends on: 6.2
- Size: M

One adapter, three vocabularies.

#### Step 6.5 — The World Historical Gazetteer
- Behaviours: `etp.authority.whg`
- Tests: test_authority_whg.py
- Depends on: 6.2
- Size: S

With #5123.

#### Step 6.6 — The Biblioteca Nacional de España
- Behaviours: `etp.authority.bne`
- Tests: test_authority_bne.py
- Depends on: 6.2
- Size: S

#### Step 6.7 — The Bibliothèque nationale de France
- Behaviours: `etp.authority.bnf`
- Tests: test_authority_bnf.py
- Depends on: 6.2
- Size: S

#### Step 6.8 — The Gemeinsame Normdatei
- Behaviours: `etp.authority.gnd`
- Tests: test_authority_gnd.py
- Depends on: 6.2
- Size: S

#### Step 6.9 — PeriodO
- Behaviours: `etp.authority.periodo`
- Tests: test_authority_periodo.py
- Depends on: 6.2
- Size: S

#### Step 6.10 — Europeana
- Behaviours: `etp.authority.europeana`
- Tests: test_authority_europeana.py
- Depends on: 6.2, 2.8
- Size: S

#### Step 6.11 — Nomisma
- Behaviours: `etp.authority.nomisma`
- Tests: test_authority_nomisma.py
- Depends on: 6.2
- Size: S

#### Step 6.12 — VIAF and the Library of Congress
- Behaviours: `etp.authority.viaf-and-loc`
- Tests: test_authority_viaf_and_loc.py
- Depends on: 6.2
- Size: S

R13.

#### Step 6.13 — Pleiades and GeoNames
- Behaviours: `etp.authority.pleiades-and-geonames`
- Tests: test_authority_pleiades_and_geonames.py
- Depends on: 6.2
- Size: S

R13.

#### Step 6.14 — A federated query, asked for
- Behaviours: `etp.ld.federated-query-is-asked-for`
- Tests: test_sparql_federation_is_gated.py
- Depends on: 6.1, 6.2
- Size: M

R6. Until this lands, Step 1.1's refusal stands.

### Stage 7 — Library entries

#### Step 7.1 — Work, edition and copy
- Behaviours: `etp.lib.work-edition-copy`
- Tests: test_work_edition_copy.py
- Size: M

After `../source/structured-data.md` Step 2.5.

#### Step 7.2 — MARC records import
- Behaviours: `etp.lib.marc-records-import`
- Tests: test_marc_records_import.py
- Depends on: 7.1
- Size: M

#### Step 7.3 — BIBFRAME and Dublin Core records import
- Behaviours: `etp.lib.bibframe-and-dublin-core-import`
- Tests: test_bibframe_and_dublin_core_import.py
- Depends on: 7.1
- Size: M

#### Step 7.4 — A copy has a life; seen in the app; the book as a fixture
- Behaviours: `etp.lib.copy-has-a-life`, `etp.lib.seen-in-the-app`
- Tests: test_copy_has_a_life.py, LibraryRecordsImportTests.swift
- Depends on: 7.2, 3.2
- Size: M

#### Step 7.5 — Library exports
- Behaviours: `etp.lib.exports`
- Tests: test_library_export.py
- Depends on: 7.1, 2.4
- Size: S

R16: BIBFRAME and Dublin Core out; no MARC out.

### Stage 8 — Archaeological data

#### Step 8.1 — Finds, contexts and find spots
- Behaviours: `etp.arch.find-context-spot`
- Tests: test_arch_find_context_spot.py
- Depends on: 2.3
- Size: M

Human remains sensitive by default from the first step.

#### Step 8.2 — Stratigraphic relations
- Behaviours: `etp.arch.stratigraphy-is-relations`
- Tests: test_arch_stratigraphic_relations.py
- Depends on: 8.1
- Size: S

#### Step 8.3 — Registers import as tables
- Behaviours: `etp.arch.registers-import-as-tables`
- Tests: test_arch_registers_import.py
- Depends on: 8.2
- Size: M

#### Step 8.4 — Finds and contexts seen in the app; the find as a fixture
- Behaviours: `etp.arch.seen-in-the-app`
- Tests: ArchContextPageTests.swift
- Depends on: 8.2
- Size: M

#### Step 8.5 — The matrix drawn from the relations
- Behaviours: `etp.arch.matrix-is-drawn-from-the-relations`
- Tests: test_arch_matrix_layout.py, ArchMatrixViewTests.swift
- Depends on: 8.2
- Size: M

R14. The layout on Fichero Server, the drawing in the Reader; two batches if it passes 2,500 lines.

#### Step 8.6 — The matrix edited where it is drawn
- Behaviours: `etp.arch.matrix-is-edited-where-it-is-drawn`
- Tests: test_arch_matrix_edits.py, ArchMatrixEditTests.swift
- Depends on: 8.5
- Size: M

R14.

#### Step 8.7 — Phases, features and the matrix's checks
- Behaviours: `etp.arch.matrix-phases-and-checks`
- Tests: test_arch_matrix_phases_and_checks.py
- Depends on: 8.6
- Size: M

R14.

#### Step 8.8 — The matrix and the excavation's records exported
- Behaviours: `etp.arch.matrix-exports`, `etp.arch.exports`
- Tests: test_arch_matrix_export.py, test_arch_export.py
- Depends on: 8.5, 2.4
- Size: M

#### Step 8.9 — A matrix made elsewhere is read
- Behaviours: `etp.arch.matrix-imports`
- Tests: test_arch_matrix_import.py
- Depends on: 8.6
- Size: M

R36 and R42. The table of relations (CSV edge list) first; Graphviz DOT second.

### Stage 9 — 3D models, point clouds and reflectance images

#### Step 9.1 — A 3D model is a source kind
- Behaviours: `etp.model3d.is-a-source-kind`
- Tests: test_3d_model_is_a_source.py
- Size: M

With #5366. glTF and GLB are converted to USDZ on import with GLTFKit2 (MIT; approved, R34) through the platform's own USDZ writer, the original kept.

#### Step 9.2 — The 3D viewer
- Behaviours: `etp.model3d.viewer`
- Tests: Model3DViewerTests.swift
- Depends on: 9.1
- Size: M

#### Step 9.3 — A point and an area on a model are segments
- Behaviours: `etp.model3d.point-and-area-are-segments`
- Tests: test_3d_segment.py
- Depends on: 9.2
- Size: M

#### Step 9.4 — Object Capture as a recipe tool; the headset later
- Behaviours: `etp.model3d.object-capture-is-a-recipe-tool`, `etp.model3d.vision-pro-later`
- Tests: test_object_capture_tool.py, ObjectCaptureToolTests.swift
- Depends on: 9.1
- Size: M

The headset is not built in this step or any other; the line is carried here so it has a home.

#### Step 9.5 — Models, clouds and reflectance images export with their marks
- Behaviours: `etp.model3d.exports-with-its-marks`
- Tests: test_3d_model_export.py
- Depends on: 9.3, 2.4
- Size: S

#### Step 9.6 — A point cloud is a source kind
- Behaviours: `etp.model3d.point-cloud-is-a-source-kind`
- Tests: test_point_cloud_is_a_source.py
- Size: M

R15, R35. PLY by Fichero's own reader; LAS and LAZ with laspy and its lazrs backend (BSD-2-Clause, MIT); E57 with pye57 (MIT, over libE57Format, BSL-1.0). One reader a batch if it passes 2,500 lines.

#### Step 9.7 — The point cloud viewer
- Behaviours: `etp.model3d.point-cloud-viewer`
- Tests: PointCloudViewerTests.swift, test_point_cloud_tiles.py
- Depends on: 9.6
- Size: M

R15. The tiling on Fichero Server, the renderer in the app; two batches if it passes 2,500 lines.

#### Step 9.8 — A reflectance image is a source kind
- Behaviours: `etp.model3d.rti-is-a-source-kind`
- Tests: test_rti_is_a_source.py
- Size: M

R15.

#### Step 9.9 — The reflectance image's light
- Behaviours: `etp.model3d.rti-relight-viewer`
- Tests: RTIViewerTests.swift, test_rti_render.py
- Depends on: 9.8
- Size: M

R15.

#### Step 9.10 — Marks on clouds and reflectance images
- Behaviours: `etp.model3d.marks-on-clouds-and-reflectance-images`
- Tests: test_cloud_and_rti_segments.py
- Depends on: 9.3, 9.7, 9.9
- Size: M

R15.

### Stage 10 — Searching the graph

#### Step 10.1 — Names, things, places, statements and categories as their own rows
- Behaviours: `etp.search.keyword-rows-for-every-kind`
- Tests: test_search_rows_for_every_kind.py, SearchEntityRowsTests.swift
- Size: M

Fichero Server, on the search route that exists; the rows are drawn with `kg/kg-rendering.md` Step 1.5 (#4604). `kg/kg-confidence-and-provenance.md` Step 4.4 (#6770) later extends the same route.

#### Step 10.2 — A search compiles to SPARQL by one function
- Behaviours: `etp.search.compiles-to-sparql-by-one-function`
- Tests: test_search_compiles_to_sparql.py
- Depends on: 4.2
- Size: M

Fichero Server. With `../ui/search.md` Step 5.1 (#7207: one request carries every kind).

#### Step 10.3 — Graph tokens on Fichero Server
- Behaviours: `etp.search.graph-is-written-with-tokens`
- Tests: test_graph_search_tokens.py, GraphSearchTokensTests.swift
- Depends on: 10.2
- Size: M

The tokens for kind, category, relation, role, event, date and place first; a token whose data is not built yet (strand, holder, rights) is added by the step that builds the data. The Swift test is Step 10.4's batch.

#### Step 10.4 — Graph in the search button's menu
- Behaviours: `etp.search.three-ways-of-writing-one-search`
- Tests: SearchKindMenuGraphTests.swift
- Depends on: 10.3
- Size: M

App. With `../ui/search.md` Step 3.9 (one grammar of tokens in the field).

#### Step 10.5 — Results as rows that open
- Behaviours: `etp.search.results-are-rows-that-open`
- Tests: GraphSearchResultsTests.swift
- Depends on: 10.4
- Size: M

#### Step 10.6 — Show Query, Save, Run Again, Export Results
- Behaviours: `etp.search.every-search-opens-saves-reruns-and-exports`
- Tests: SearchShowQueryTests.swift, test_search_export_results.py
- Depends on: 10.5, 2.4
- Size: M

With `kg/kg-store-and-query.md` Steps 5.2 and 5.3 (#7549).

#### Step 10.7 — Ask shows its search before it runs
- Behaviours: `etp.search.ask-shows-its-search-first`
- Tests: test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift
- Depends on: 10.4
- Size: M

#### Step 10.8 — Counts and spans
- Behaviours: `etp.search.counts-and-spans`
- Tests: test_search_counts_and_spans.py
- Depends on: 10.3, 4.8
- Size: M

#### Step 10.9 — Gaps in chains
- Behaviours: `etp.search.gaps-in-chains`
- Tests: test_search_gaps_in_chains.py
- Depends on: 10.3, 4.8
- Size: S

#### Step 10.10 — Sources disagree
- Behaviours: `etp.search.sources-disagree`
- Tests: test_search_sources_disagree.py
- Depends on: 10.3
- Size: S

#### Step 10.11 — Within steps by relation
- Behaviours: `etp.search.within-steps-by-relation`
- Tests: test_search_within_steps.py
- Depends on: 10.3
- Size: M

After `kg/kg-store-and-query.md` Step 2.4 (#6758: every walk bounded).

#### Step 10.12 — Near and far
- Behaviours: `etp.search.near-and-far`
- Tests: test_search_near_and_far.py
- Depends on: 10.3
- Size: M

#### Step 10.13 — What may leave
- Behaviours: `etp.search.what-may-leave`
- Tests: test_search_what_may_leave.py
- Depends on: 10.3, 2.4
- Size: S

### Stage 11 — From the page to a statement

Added 2026-12-15 (R43). Every step here is language agnostic and corpus agnostic: what differs by language
or by genre is data, and each step's tests include at least one page in a right-to-left script and one in a
script that is neither Latin nor Arabic where the step reads text. Engine before app; every step at most 40 files and 2,500 lines. The checks (11.3 to
11.6, 11.18), the gold set (11.7, 11.21, 11.23) and the translation (11.25, with the children's steps) can be
built beside the extraction (11.1, 11.9 to 11.13, 11.15 to 11.17, 11.19, 11.20) and the paragraph and app steps
(11.2, 11.8, 11.14, 11.22, 11.24, 11.26); the recipe's stages and their pages in the Recipe Designer (11.27 to
11.31) follow the checks and the review; the views (11.32 to 11.39, "Making sense of it: views") follow the first
extraction. Steps 11.40 to 11.79 are the fifth pass: a statement's versions (11.40, 11.41), the taxonomy in
extraction (11.42 to 11.44, 11.68), the deterministic outputs (11.45 to 11.59), the automatic run, the folder's
Overview and the one review queue (11.60 to 11.67), more of the graph (11.69 to 11.78) and the structural
predictions (11.79).

#### Step 11.1 — The statement shape: evidence and reading, roles in an event, who says so, modality, a denial, the date as written (#7937)
- Behaviours: `etp.statement.evidence-and-reading-are-two-layers`, `etp.statement.an-event-with-roles-is-the-shape`, `etp.statement.who-says-so-is-a-named-field`, `etp.statement.modality-is-its-own-value`, `etp.statement.a-denial-is-kept-and-is-not-a-rejection`
- Tests: test_statement_evidence_and_reading.py, test_event_roles_shape.py, test_reported_speech_fills_attribution.py, test_modality_values.py, test_denial_is_not_rejection.py
- Size: M

Fichero Server: the record and its migration only; no extractor changes. `speaker_*` and `attribution_chain` are used as they are. The step adds every field of the shape; the lines on dates, status, a person listed as property, an image and the review's provenance are tested by the steps that first fill them (11.4, 11.10, 11.11, 11.15).

#### Step 11.2 — The Inspector shows who says so, how it is said, a denial, the roles of an event and the date as written (#7938)
- Behaviours: `etp.screen.the-statement-shape-is-seen`
- Tests: StatementShapeInspectorTests.swift
- Depends on: 11.1
- Size: M

App, on the fields of Step 11.1; every row opens its words on the page.

#### Step 11.3 — Grounding is a verbatim slice with offsets; old spellings match and are never rewritten (#7939)
- Behaviours: `etp.extract.grounding-is-a-verbatim-slice-with-offsets`, `etp.extract.old-spelling-matches-and-is-never-rewritten`
- Tests: test_grounding_by_offsets.py, test_grounding_spelling_tolerance.py
- Depends on: 11.1
- Size: M

Fichero Server. Replaces the share-of-words test in `knowledge/svo_quality.py`; the old function stays for the callers this step does not move, marked as not a grounding check.

#### Step 11.4 — Dates read from words, Roman numerals, feast days and other calendars; the date gate replaced (#7940)
- Behaviours: `etp.extract.dates-are-read-from-words-and-calendars`, `etp.statement.a-date-keeps-its-words-precision-and-calendar`
- Tests: test_dates_from_words_and_calendars.py, test_statement_dates_shape.py
- Depends on: 11.1
- Size: M

Fichero Server. Related: #3314, #4936, #5542 (calendars on a segment; feast days).

#### Step 11.5 — Amounts and measures read as written; words against figures and lines against totals are cross-checked (#7941)
- Behaviours: `etp.extract.amounts-and-totals-are-cross-checked`
- Tests: test_amount_cross_checks.py
- Depends on: 11.1
- Size: M

Fichero Server. One reader of amounts, shared with `../source/structured-data.md` Step 1.3 (Alpha row 18): whichever is built first builds it in `knowledge/units.py`, and the other uses it.

#### Step 11.6 — A living person is never sent to a model unasked: the check in the extraction, review and translation path (#7942)
- Behaviours: `etp.extract.a-living-person-is-not-sent-unasked`
- Tests: test_living_person_check_in_extraction.py
- Size: S

Fichero Server (R30, R40). The held pages appear in the Waiting for You list, whose screen is Step 2.7's.

#### Step 11.7 — The gold set rebuilt across domains and languages, with a held-out third, and a statement scorer (#7943)
- Behaviours: `etp.extract.gold-set-spans-domains-and-languages`, `etp.extract.statements-are-scored-part-by-part`
- Tests: test_gold_set_coverage.py, test_statement_scorer.py
- Depends on: 11.1
- Size: M

Fichero Server tests and fixtures. Measurement only: no rule, prompt example or test of another step may be taken from a gold page.

#### Step 11.8 — The paragraph's own repairs: years before 1000 and their order, article and capital, a label once, the English short name, the same object twice, "as of" (#7944)
- Behaviours: `etp.para.the-renderers-own-repairs`
- Tests: test_paragraph_repairs.py
- Size: M

Fichero Server renderer, on statements that are already right (#7822 points 7, 8, 11, 12, 14, 15, 16). Waits for no extraction step.

#### Step 11.9 — A model extracts into the richer shape: events with roles, who says so, modality, denials, dates as written (#7945)
- Behaviours: `etp.extract.a-model-extracts-into-the-shape`, `etp.statement.the-shape-is-language-neutral`
- Tests: test_extraction_schema_shape.py, test_shape_is_language_neutral.py
- Depends on: 11.1, 11.3, 11.4, 11.6
- Size: M

Fichero Server: the schema, the prompt and the write path, with the checks of Steps 11.3 and 11.4 applied to every value. Ships the example query "everyone a source says could not sign".

#### Step 11.10 — People and places as worded: kinship, status, occupation, the name as written, signing, unnamed people; the place's parents and the tie to it (#7946)
- Behaviours: `etp.extract.people-and-places-as-worded`, `etp.statement.status-and-occupation-as-worded`, `etp.statement.a-person-listed-as-property-is-never-a-link-of-a-chain`
- Tests: test_extraction_people_and_places.py, test_status_as_worded.py, test_person_listed_as_property.py
- Depends on: 11.9
- Size: M

Fichero Server: the schema of Step 11.9 extended, with the write path for each new part.

#### Step 11.11 — Things as worded: quantity, material, measurements, condition, dating method, holder and number; a valuation as an attestation; an image is a thing (#7947)
- Behaviours: `etp.extract.things-as-worded-and-valuations`, `etp.statement.an-image-is-a-thing-apart-from-whom-it-shows`
- Tests: test_extraction_things_and_valuations.py, test_image_is_a_thing.py
- Depends on: 11.9, 11.5
- Size: M

Fichero Server. Feeds the entries and cards of `../source/structured-data.md`; makes no second inventory model.

#### Step 11.12 — The document's own facts, and a label for the source: kind of writing, date, place, who drew it up or certified it, folio, who signed (#7948)
- Behaviours: `etp.extract.the-documents-own-facts-give-the-source-a-label`
- Tests: test_document_facts_and_source_label.py
- Depends on: 11.9
- Size: M

Fichero Server. The label is what Step 11.22 attributes to.

#### Step 11.13 — Genres are an open list a project extends, each with guidance for the model; no code branches on one (#7949)
- Behaviours: `etp.extract.genres-are-guidance-on-an-open-list`
- Tests: test_genres_are_open_guidance.py, test_no_code_branches_on_a_genre.py
- Depends on: 11.12
- Size: M

Fichero Server (R43). The app half is Step 11.14.

#### Step 11.14 — Genres listed, added and edited in the app; a document's genre in its Inspector (#7950)
- Behaviours: `etp.screen.genres-are-listed-and-edited`
- Tests: GenresListTests.swift
- Depends on: 11.13
- Size: S

App, on the routes of Step 11.13.

#### Step 11.15 — A review model second-guesses every statement of a page in one call: keep, fix or reject, with a reason (#7824)
- Behaviours: `etp.extract.a-review-model-judges-each-statement-by-page`, `etp.extract.provenance-says-proposer-reviewer-and-reason`
- Tests: test_review_stage_by_page.py, test_statement_provenance_of_review.py
- Depends on: 11.9
- Size: M

Fichero Server (#7824). A fix passes the same checks as a proposal.

#### Step 11.16 — The parser tier stays as an optional proposer, in the same shape and under the same checks (#7823)
- Behaviours: `etp.extract.the-parser-tier-is-an-optional-proposer`
- Tests: test_parser_tier_shape.py
- Depends on: 11.3, 11.4
- Size: M

Fichero Server (#7823). Nothing built is dropped; the tier is no longer the base.

#### Step 11.17 — Short and repeated mentions in one document are linked as proposals; two people of one name are never merged (#7951)
- Behaviours: `etp.extract.mentions-in-one-document-are-linked-as-proposals`
- Tests: test_mentions_linked_as_proposals.py
- Depends on: 11.9
- Size: S

Fichero Server. The proposals are decided where every same-entity proposal is (`kg/people-and-lives.md` Step 1.3, Alpha row 24).

#### Step 11.18 — Two once-only events that cannot both hold are proposed as a disagreement (#7952)
- Behaviours: `etp.extract.once-only-events-that-disagree-are-proposed`
- Tests: test_once_only_contradictions.py
- Depends on: 11.4
- Size: S

Fichero Server. The links are seen and decided in the Inspector's links list (Step 1.4).

#### Step 11.19 — When the extractor changes, what was decided is kept: new proposals beside old statements, nothing confirmed replaced (#7953)
- Behaviours: `etp.extract.a-changed-extractor-keeps-what-was-decided`
- Tests: test_reextraction_keeps_decisions.py
- Depends on: 11.9
- Size: S

Fichero Server; stands on versioned prompts (`kg/kg-entities-and-statements.md` Step 1.1, #6278).

#### Step 11.20 — The run says its model, its cost and its fit before it starts: local by default, cloud when chosen, under the cap (#7954)
- Behaviours: `etp.extract.the-run-says-its-model-its-cost-and-its-fit`
- Tests: test_extraction_run_estimate.py
- Depends on: 11.15
- Size: S

Fichero Server, shown in the recipe's run sheet that exists.

#### Step 11.21 — The bake-off on the gold set: the parser tier, a local model with and without review, the cloud models chosen (#7955)
- Behaviours: `etp.extract.statements-are-scored-part-by-part`
- Tests: test_statement_scorer.py
- Depends on: 11.7, 11.15, 11.16
- Size: S

Fichero Server; numbers feed the model-precision screen (#7758). Cloud spend at most five dollars; only public-domain, invented or expressly permitted pages leave the Mac.

#### Step 11.22 — The paragraph attributes by default, and stays attributed when a person confirms (#7822)
- Behaviours: `etp.para.attributed-by-default-and-on-confirmation`, `etp.para.an-event-is-one-sentence-and-a-teller-is-named-once`
- Tests: test_paragraph_attributes_by_default.py, test_paragraph_events_and_tellers.py
- Depends on: 11.12, 11.8
- Size: M

Fichero Server renderer (#7822 points 1, 2, 6, 10). `kg.para.person-decision-is-plain` stands: no hedge. Until Step 11.12's label exists for a document the clause says "according to a source".

#### Step 11.23 — Gold pages through extraction, review and the paragraph, scored end to end (#7956)
- Behaviours: `etp.para.gold-pages-are-read-end-to-end`
- Tests: test_gold_pages_end_to_end.py
- Depends on: 11.7, 11.22, 11.15
- Size: S

Fichero Server tests, with recorded model answers; the paragraph's hand-made evaluation set stays.

#### Step 11.24 — The frame's lists, dates and plurals from published locale data; Grammatical Framework measured as a spike (#7957)
- Behaviours: `etp.para.the-frame-comes-from-published-locale-data`
- Tests: test_paragraph_frame_from_locale_data.py
- Size: M

Fichero Server (#7822 point 17). OWNER QUESTION OPEN: the owner ruled that point 17 builds on Grammatical Framework; the review found it buys little while statements keep their own words. This step builds the locale-data frame (published work, deterministic) and reports the spike; it removes nothing and decides nothing.

#### Step 11.25 — The translated paragraph's label, the name kept, an institution glossed once, a period term in brackets, the same passage opened (#7825)
- Behaviours: `etp.lang.one-design-for-translation`
- Tests: test_translation_one_design.py
- Size: S

Fichero Server (#7825, merged into #7162's design). The Reader's half is Step 11.26.

#### Step 11.26 — The translated paragraph in the Reader, labelled "Translation · machine · from <language>", with a way back (#7958)
- Behaviours: `etp.screen.the-translated-paragraph-is-labelled`
- Tests: TranslatedParagraphReaderTests.swift
- Depends on: 11.25
- Size: S

App; the screen half of Step 11.25, on the Reader's paragraph (Alpha row 23).

#### Step 11.27 — The knowledge pipeline is a recipe: Extract, Review, Check, Write, Paragraph, each a stage with its settings (#7959)
- Behaviours: `etp.recipe.knowledge-pipeline-is-five-stages`
- Tests: test_knowledge_recipe_stages.py
- Depends on: 11.13, 11.15, 11.3, 11.4, 11.5, 11.6
- Size: M

Fichero Server: the stages and their settings as recipe data, on the recipe engine that exists (`../source/recipe-designer.md`, `../source/processing-model.md`). The Recipe Designer's pages are Step 11.28.

#### Step 11.28 — The five knowledge stages in the Recipe Designer: a stage page each, with its model, guidance, schema version and cap (#7960)
- Behaviours: `etp.screen.knowledge-stages-in-the-recipe-designer`
- Tests: KnowledgeStagesDesignerTests.swift
- Depends on: 11.27
- Size: M

App, on Step 11.27, in the Recipe Designer's stage pages (`../source/recipe-designer.md`, sections 5 to 8).

#### Step 11.29 — Try the knowledge stages on a sample page: the extracted and the reviewed statements, with every verdict, and nothing written (#7961)
- Behaviours: `etp.recipe.try-on-a-sample-page-writes-nothing`
- Tests: test_knowledge_recipe_dry_run.py
- Depends on: 11.27
- Size: M

Fichero Server: the dry run. Its screen is Step 11.30.

#### Step 11.30 — The sample page's extracted and reviewed statements side by side in the Recipe Designer, with the verdicts and the page (#7962)
- Behaviours: `etp.screen.extracted-and-reviewed-side-by-side`
- Tests: KnowledgeTrySideBySideTests.swift
- Depends on: 11.29, 11.28
- Size: M

App, on Step 11.29.

#### Step 11.31 — The bake-off is a recipe comparison: knowledge stages compared on the project's sample pages and on the gold set, in the designer's Compare (#7963)
- Behaviours: `etp.recipe.bake-off-is-a-recipe-comparison`
- Tests: test_knowledge_recipe_compare.py
- Depends on: 11.21, 11.27
- Size: M

Fichero Server, with its rows in the Compare table that exists (`../source/recipe-designer.md`, section 8). One comparison path: the recipe's own (`recipes/bakeoff.py`), given the statement scorer.

#### Step 11.32 — View data from the statement graph, every mark with its statements; a table for each kind of event with columns from its roles, totals with units (#7964)
- Behaviours: `etp.view.every-view-is-derived-from-statements-by-a-query`, `etp.view.a-table-for-each-kind-of-event`
- Tests: test_view_marks_have_evidence.py, test_event_tables.py
- Depends on: 11.9, 11.5
- Size: M

Fichero Server. Builds on the dataset query and record stream that exist (`../explore/tables-and-counts.md`, `kg/kg-tables.md`); no model anywhere in a view.

#### Step 11.33 — The event tables in the app: sorted, filtered, grouped, totalled, exported; a cell opens its statements and their words on the page (#7965)
- Behaviours: `etp.screen.event-tables-open-their-statements`
- Tests: EventTablesTests.swift
- Depends on: 11.32
- Size: M

App, in the table view that exists (`kg/kg-tables.md`, the Dataset view modes).

#### Step 11.34 — Counts, sums and medians over time and by category at any level, and a pivot across two dimensions, with units and with disagreement shown (#7966)
- Behaviours: `etp.view.charts-count-and-sum-with-units-and-show-disagreement`, `etp.view.a-pivot-counts-across-two-dimensions`
- Tests: test_view_counts_and_pivot.py
- Depends on: 11.32
- Size: M

Fichero Server. Extends `explore.count.by-category-rolls-up`, `explore.count.sums-keep-units-apart` and `explore.count.cross-table-of-two-fields` to the statement shape; their lines stay theirs.

#### Step 11.35 — Charts and the pivot drawn in the app: bars, lines and stacks over time and by category; a bar or a cell opens its statements (#7967)
- Behaviours: `etp.screen.charts-and-pivot-open-their-statements`
- Tests: KGChartsAndPivotTests.swift
- Depends on: 11.34, 11.33
- Size: M

App, with Swift Charts as the kind chart that exists does (`EntityKindChartView`, `explore.count.kind-chart-is-the-first-tenant`).

#### Step 11.36 — The network, the timeline and the map read the shape: edges are kinds of event, dates are spans at their precision, places keep their hierarchy and uncertainty (#7968)
- Behaviours: `etp.view.network-timeline-and-map-read-the-shape`
- Tests: test_view_network_timeline_map.py
- Depends on: 11.32
- Size: M

Fichero Server: the data for three views that exist (`../explore/networks.md`, `../explore/time.md`, `../explore/place.md`; #5551, #5037). Their lines stay theirs.

#### Step 11.37 — The network, timeline and map in the app draw what the shape holds, and every node, edge, bar and pin opens its statements (#7969)
- Behaviours: `etp.screen.network-timeline-and-map-open-their-statements`
- Tests: KGViewsOpenStatementsTests.swift
- Depends on: 11.36
- Size: M

App: `KGTimelineView`, `KGMapView`, `KGScopeMapView` and the graph view, as Library view modes where #5037 asks.

#### Step 11.38 — The disagreement view: rival statements side by side, each with its source and its words, and the checks that failed (#7970)
- Behaviours: `etp.view.disagreements-side-by-side`
- Tests: test_disagreement_view.py, DisagreementViewTests.swift
- Depends on: 11.18, 11.5, 11.33
- Size: M

Fichero Server and app (a small route and a table); beside the search question "sources disagree" (Step 10.10).

#### Step 11.39 — A view is saved, placed on the canvas and exported as an image, as CSV and as the SPARQL that made it (#7971)
- Behaviours: `etp.view.views-are-saved-placed-on-the-canvas-and-exported-with-their-query`
- Tests: test_view_export_carries_its_query.py, KGViewSaveAndCanvasTests.swift
- Depends on: 11.33, 11.35
- Size: M

Fichero Server and app; on the saved-view record (ruled 2026-10-04, #5063: it stores the question and re-runs on open) and Show Query (Step 10.6).

#### Step 11.40 — Every change to a statement is a revision, never an overwrite; evidence is re-anchored when the transcription changes (#7972)
- Behaviours: `etp.statement.every-change-is-a-revision`, `etp.statement.evidence-is-re-anchored-when-the-transcription-changes`
- Tests: test_statement_revisions.py, test_statement_reanchoring.py
- Depends on: 11.1
- Size: M

Fichero Server (#7972). The history's screen is Step 11.41.

#### Step 11.41 — A statement's history in the Inspector: its versions side by side, who made each and why, and revert (#7981)
- Behaviours: `etp.screen.a-statements-history-is-seen-and-reverted`
- Tests: StatementHistoryTests.swift
- Depends on: 11.40, 11.2
- Size: S

App, on Step 11.40.

#### Step 11.42 — Extraction speaks the taxonomy: kinds from the closed list, the project's categories first, the sources' word always kept (#7973)
- Behaviours: `etp.extract.speaks-the-taxonomy`
- Tests: test_extraction_speaks_the_taxonomy.py
- Depends on: 11.9, 11.15
- Size: M

Fichero Server (#7973; `kg/ontological-layer.md`, "The entity taxonomy, in one place"). Needs the kinds as one answer (#7377, #7379) and the category trees (`../source/structured-data.md` Step 2.2); the trees are edited where #7380 puts them.

#### Step 11.43 — Starter trees offered from a published vocabulary: branches of the Getty AAT's Objects facet, picked, renamed, pruned and extended by the person (#7983)
- Behaviours: `etp.taxonomy.starter-trees-from-a-vocabulary-are-offered`
- Tests: test_starter_trees_from_a_vocabulary.py, StarterTreesOfferTests.swift
- Depends on: 
- Size: M

Fichero Server and app (#7973, part 2). On the starter trees of `../source/structured-data.md` Step 2.6 (R29). A pinned snapshot ships as data; the live Getty adapter is Step 6.4.

#### Step 11.44 — Proposed memberships and model-made categories reviewed in bulk: accept, rename, merge, move or delete, many at once, each opening its words (#7984)
- Behaviours: `etp.screen.proposed-memberships-and-categories-are-reviewed-in-bulk`
- Tests: MembershipsBulkReviewTests.swift
- Depends on: 11.42
- Size: M

Also waits for Step 11.68, which has the later number (Alpha row 22.54 waits for rows 22.51 and 22.52). App (#7973, part 4, and R47); accepted and refused memberships are training rows (`proto.taxonomy.accepted-memberships-are-training-rows`). The same rows appear in the one review queue (Step 11.66).

#### Step 11.45 — Indexes of persons, places, things and subjects, with folio references and the variants of each name grouped (#7985)
- Behaviours: `etp.out.indexes`
- Tests: test_out_indexes.py
- Depends on: 11.32, 11.10
- Size: M

Fichero Server. The index as a genre of reading is `kg/kg-readable-representation.md`'s (#4653); this is its data from the statement shape.

#### Step 11.46 — A calendar of documents (regesta): one entry per document, generated from its own facts and its events (#7986)
- Behaviours: `etp.out.calendar-of-documents`
- Tests: test_out_calendar_of_documents.py
- Depends on: 11.32, 11.12
- Size: M

Fichero Server. The regest as a genre is `kg/kg-readable-representation.md`'s (#4653); composed by the paragraph's tables, no model.

#### Step 11.47 — A concordance and glossary of the sources' own terms: each with its contexts, its variants, its dates and the category a person accepted (#7987)
- Behaviours: `etp.out.concordance-and-glossary`
- Tests: test_out_glossary.py
- Depends on: 11.32, 11.10
- Size: M

Fichero Server. Beside `explore.corpus.keyword-in-context` and `../explore/concepts-and-terms.md`, whose lines stay theirs.

#### Step 11.48 — "What needs your eye": a report of failed totals, words against figures, missing prices and dates, unidentified items, refused spans and changed evidence (#7988)
- Behaviours: `etp.out.what-needs-your-eye`
- Tests: test_out_quality_report.py
- Depends on: 11.32, 11.5, 11.3
- Size: M

Fichero Server. Gathers what the checks already flag; decides nothing.

#### Step 11.49 — The indexes, the calendar of documents, the glossary and "What Needs Your Eye" in the app, every entry opening its source (#7989)
- Behaviours: `etp.screen.indexes-calendar-glossary-and-report`
- Tests: KGOutputsFirstFourTests.swift
- Depends on: 11.45, 11.46, 11.47, 11.48, 11.33
- Size: M

App, on Steps 11.45 to 11.48, as forms of the table view of Step 11.33.

#### Step 11.50 — Two records compared over time: an inventory against a later one or an auction, what is in both, what is gone, what was sold, what changed condition or value (#8003)
- Behaviours: `etp.out.comparison-of-two-records-over-time`
- Tests: test_out_compare_two_records.py
- Depends on: 11.32, 11.11
- Size: M

Fichero Server. Rests on a thing being its mentions (`kg/things-and-their-lives.md` Step 1.1, #7381): only accepted same-thing links join two lines.

#### Step 11.51 — Price series by category and year: medians and ranges in one unit, outliers flagged, conversion only by a stated rate (#7991)
- Behaviours: `etp.out.price-series`
- Tests: test_out_price_series.py
- Depends on: 11.34
- Size: M

Fichero Server; on the counts of Step 11.34.

#### Step 11.52 — Flows of ownership and custody: from whom to whom, how much, in a period, as data for a flow diagram (#8004)
- Behaviours: `etp.out.flows-of-ownership-and-custody`
- Tests: test_out_flows.py
- Depends on: 11.32
- Size: M

Fichero Server. `explore.count.flows` owns the diagram; this is its data from chains (`kg/things-and-their-lives.md` Step 2.1, #7383).

#### Step 11.53 — The comparison, the price series and the flows drawn in the app, each mark opening its statements (#8005)
- Behaviours: `etp.screen.comparisons-series-and-flows`
- Tests: KGCompareSeriesFlowsTests.swift
- Depends on: 11.50, 11.51, 11.52, 11.35
- Size: M

App, on Steps 11.50 to 11.52.

#### Step 11.54 — TEI of the transcription with persName, placeName, objectName, date and measure tagged from the statements (#8000)
- Behaviours: `etp.out.tei-tagged-from-statements`
- Tests: test_out_tei_from_statements.py
- Depends on: 11.10, 11.11
- Size: M

Fichero Server. TEI out is the source model's (`source.format.tei-out`, #4945, #7791); this adds the tags the statements give. Passes the gate for what leaves (Step 2.4).

#### Step 11.55 — Lists of people by role: every notary, witness, godparent, appraiser or buyer, with dates, places and the documents that name them (#7992)
- Behaviours: `etp.out.lists-of-people-by-role`
- Tests: test_out_people_by_role.py
- Depends on: 11.32, 11.10
- Size: S

Fichero Server, shown in the event tables of Step 11.33 (a 'by role' grouping; no new screen).

#### Step 11.56 — A citation for each statement, in the project's style, and as CSL data (#8001)
- Behaviours: `etp.out.a-citation-for-each-statement`
- Tests: test_out_statement_citations.py
- Depends on: 11.12
- Size: S

Fichero Server. Citation rendering is `../source/citations-and-bibliography.md`'s (`cite.record.archival-form`, `cite.record.style-is-per-project`; #7694); this gives every statement one.

#### Step 11.57 — Catalogue records from the graph: a Linked Art record for a thing, and a record for a person (#8002)
- Behaviours: `etp.out.catalogue-records`
- Tests: test_out_catalogue_records.py
- Depends on: 11.11
- Size: M

Fichero Server. The Linked Art profile is `etp.ld.linked-art-profile` (Step 4.12); this is the single record. Offered below the Release tier until Step 4.13's reviews (R41).

#### Step 11.58 — A data package: the tables of the views as CSV and XLSX, the graph as RDF, and a README of provenance (#8006)
- Behaviours: `etp.out.data-package`
- Tests: test_out_data_package.py
- Depends on: 11.39
- Size: M

Fichero Server. A layer of the open bundle (`profile.bundle.is-an-ro-crate`, `../export/open-standards-profile.md`); passes the gate and is one audit row.

#### Step 11.59 — The exports in the app: TEI, citations, catalogue records and the data package under File › Export, each saying first what is withheld (#8007)
- Behaviours: `etp.screen.the-exports-are-in-the-export-menu`
- Tests: KGOutputsExportMenuTests.swift
- Depends on: 11.54, 11.56, 11.57, 11.58
- Size: S

App, on Steps 11.54 and 11.56 to 11.58; the withheld report and the asks-first sheet are Step 2.7's.

#### Step 11.60 — Adding sources runs the project's default knowledge recipe in the background: local by default, cloud only when chosen and under the cap, with a setting for how much runs unasked (#7974)
- Behaviours: `etp.auto.adding-sources-runs-the-knowledge-recipe`
- Tests: test_auto_run_on_added_sources.py
- Depends on: 11.27, 11.20
- Size: M

Fichero Server (R48). On the recipe stages of Step 11.27 and the run estimate of Step 11.20; the run is an ordinary run in the Activity window, under the spend cap (`ai.where.cloud-spend-cap`, `designer.budget.run-cap`).

#### Step 11.61 — A re-run does only what changed (a new page, a corrected transcription, a better model) and keeps every decision, re-anchoring evidence (#7980)
- Behaviours: `etp.auto.a-rerun-does-only-what-changed-and-keeps-what-was-decided`
- Tests: test_auto_rerun_is_incremental.py
- Depends on: 11.60, 11.40, 11.19
- Size: M

Fichero Server (R48). On Step 11.19 (a changed extractor keeps what was decided) and Step 11.40 (revisions and re-anchoring).

#### Step 11.62 — The automatic run in the app: progress and estimate, the setting, and a notification when a folder is done with its counts and what needs your eye (#7975)
- Behaviours: `etp.screen.the-run-is-seen-set-and-announced`
- Tests: KGAutoRunTests.swift
- Depends on: 11.60
- Size: M

App (R48), on Step 11.60. Uses the Activity window and the notification setting that exist (`settings.general.notify-recipe-finished`, `activity.run.where-and-estimate`).

#### Step 11.63 — Every folder has an overview, generated from the graph: its calendar, index, glossary, valuations, quality report, people by role, map and timeline, each section present once its step has landed (#7976)
- Behaviours: `etp.auto.every-folder-has-an-overview`
- Tests: test_folder_overview.py
- Depends on: 11.32
- Size: M

Fichero Server (R48). Composes the views and outputs that exist; makes nothing of its own.

#### Step 11.64 — The folder's Overview page in the app: opened from the folder, updating as runs finish, every line opening its statements and their words on the page (#7977)
- Behaviours: `etp.screen.the-folder-overview-page`
- Tests: KGFolderOverviewTests.swift
- Depends on: 11.63, 11.33
- Size: M

App (R48), on Step 11.63. Alpha 1 shows it.

#### Step 11.65 — One queue of what needs a person: failed checks, proposed categories and memberships, same-entity proposals, disagreements and changed evidence, with decisions in bulk (#7978)
- Behaviours: `etp.review.one-queue-for-what-needs-a-person`
- Tests: test_review_queue.py
- Depends on: 11.15, 11.17
- Size: M

Fichero Server (R48). Gathers proposals that exist under one list; `kg.claim.review-queue` (#372) and the Waiting for You list keep their lines and feed it.

#### Step 11.66 — The review queue in the app: Knowledge › Needs Your Eye, filtered by kind and folder, each item beside its words on the page, accept or fix many at once (#7979)
- Behaviours: `etp.screen.the-review-queue`
- Tests: KGReviewQueueTests.swift
- Depends on: 11.65, 11.2
- Size: M

App (R48), on Step 11.65. Mounts or replaces the unmounted `ClaimReviewQueueSheet` (`kg.claim.review-queue`, #372): read it first and reuse what fits.

#### Step 11.67 — A document's results in its Inspector: its calendar entry, its paragraph, its statements and a quality badge (#7990)
- Behaviours: `etp.screen.results-are-where-the-document-is`
- Tests: KGInspectorResultsTests.swift
- Depends on: 11.46, 11.48, 11.2
- Size: S

App (R48). The entity's page (life, paragraph, history, links) is `kg/people-and-lives.md`'s and rows 23 to 26; this step adds only the document's side.

#### Step 11.68 — A model may add a category when nothing fits: reused first, placed under the best parent, named in the project's language, marked as a model's, and the person's to accept, rename, merge, move or delete (#7982)
- Behaviours: `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`
- Tests: test_model_made_categories.py
- Depends on: 11.42
- Size: M

Fichero Server (R47, the owner's ruling of 2026-12-15, which supersedes the 2026-11-30 rule that a model proposes no category; #7973). Kinds stay the closed list. People are never in a tree of things.

#### Step 11.69 — The graph explored from one entity, paths between two, and co-occurrence in a document or an event, as data with the statements behind every edge (#7996)
- Behaviours: `etp.view.a-graph-is-explored-from-one-entity`, `etp.view.paths-between-two-entities`, `etp.view.co-occurrence-in-a-document-or-an-event`
- Tests: test_graph_explore_paths_cooccurrence.py
- Depends on: 11.36
- Size: M

Fichero Server. The network is `../explore/networks.md`'s (`explore.network.*`, #5551); the neighbourhood and Find Path routes exist. This reads the event shape and adds filters and co-occurrence.

#### Step 11.70 — Clusters and centrality by named, deterministic methods, with their parameters shown (#8008)
- Behaviours: `etp.view.clusters-and-centrality-are-named-methods`
- Tests: test_graph_measures_named.py
- Depends on: 11.69
- Size: M

Fichero Server. `explore.network.measures-are-named` and `explore.network.layout-is-a-method` own the rule; this computes over the event shape.

#### Step 11.71 — The graph explorer in the app: start from an entity, expand, filter, ask how two are connected, and see who appears together (#7997)
- Behaviours: `etp.screen.the-graph-is-explored-in-the-app`
- Tests: KGGraphExplorerTests.swift
- Depends on: 11.69, 11.37
- Size: M

App, on Step 11.69 and the graph view of Step 11.37.

#### Step 11.72 — Family trees from stated kinship, and hierarchies: a place in a place, an office in an institution, the category tree (#7998)
- Behaviours: `etp.view.family-trees-and-hierarchies`
- Tests: test_trees_and_hierarchies.py
- Depends on: 11.36
- Size: M

Fichero Server. Ties are `kg/people-and-lives.md`'s; the place hierarchy is "Places" here; the category tree is `../source/structured-data.md`'s.

#### Step 11.73 — Sequences: the usual order of kinds of event in a process, and the cases that break it (#8009)
- Behaviours: `etp.view.the-usual-order-of-events-and-what-breaks-it`
- Tests: test_event_sequences.py
- Depends on: 11.32
- Size: M

Fichero Server.

#### Step 11.74 — Coverage on the archive's own structure, who proposed, changed and confirmed, and where the record is uncertain or silent (#7993)
- Behaviours: `etp.view.coverage-on-the-archives-own-structure`, `etp.view.who-proposed-changed-and-confirmed`, `etp.view.uncertainty-and-gaps`
- Tests: test_coverage_provenance_gaps.py
- Depends on: 11.32, 11.15
- Size: M

Fichero Server. `people.view.archive-shape-and-gaps` and `etp.search.gaps-in-chains` keep their lines.

#### Step 11.75 — The project's vocabulary in use: kinds, categories, kinds of event and roles with their counts and the sources' terms behind each (#7994)
- Behaviours: `etp.view.the-projects-vocabulary-in-use`
- Tests: test_vocabulary_in_use.py
- Depends on: 11.32
- Size: S

Fichero Server. The one table of `ontology.browse.is-a-table-of-what-is-used` is its home; this fills it from the statement shape.

#### Step 11.76 — Small multiples, and two collections compared: the same view for each folder, period or project, on one scale (#8010)
- Behaviours: `etp.view.small-multiples-and-two-collections-compared`
- Tests: test_small_multiples_and_compare_collections.py
- Depends on: 11.34
- Size: M

Fichero Server. `explore.corpus.compare-two-sets` and `explore.saved.compare-two` keep their lines.

#### Step 11.77 — Family trees and hierarchies, sequences, clusters and small multiples drawn in the app (#8011)
- Behaviours: `etp.screen.trees-sequences-measures-and-multiples`
- Tests: KGTreesSequencesMultiplesTests.swift
- Depends on: 11.72, 11.73, 11.76, 11.35
- Size: M

App, on Steps 11.70, 11.72, 11.73 and 11.76 (the measures where landed).

#### Step 11.78 — Coverage, provenance, gaps and the vocabulary in use, in the app, each count opening what it counts (#7995)
- Behaviours: `etp.screen.coverage-provenance-gaps-and-vocabulary`
- Tests: KGCoverageVocabularyTests.swift
- Depends on: 11.74, 11.75, 11.33
- Size: M

App, on Steps 11.74 and 11.75.

#### Step 11.79 — Structural predictions by stated rules, with their reasoning: the same entity across pages, an unreadable unit from the page's other prices, a missing official from the co-signers; meaning is never predicted from spelling alone (#7999)
- Behaviours: `etp.predict.structural-predictions-are-deterministic-and-reasoned`, `etp.predict.meaning-is-never-predicted-from-spelling-alone`
- Tests: test_structural_predictions.py, test_meaning_not_from_spelling.py
- Depends on: 11.17, 11.5, 11.65
- Size: M

Fichero Server. Feeds Suggested and the one review queue; the learned predictor (`kg/kg-predictions.md`, PyKEEN link prediction, Alpha rows 89 and 90) keeps its lines and feeds the same places for larger graphs.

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
to 22.48); and each of these is found by a SPARQL query (rows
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
`kg.vocabulary`,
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
are "Owner rulings 2026-12-15" above (R1 to R40); R41 to R48 followed the same day. None is open after the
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