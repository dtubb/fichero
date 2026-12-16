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
> independent review fixed; the owner approves). This is the **umbrella** spec for entities: it gives the one picture and
> the one build order, and it owns only the lines no other spec owns. Every line a child spec owns stays in that
> child, with its id, its tag and its tests; this file points at it and never restates it. Nothing here is built
> unless tagged [OK], and nothing built is specified here as new.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
> **[PROPOSED]** a design that waits on an owner question at the end of this file. Every line that is not [OK] cites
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
| R12 | **Authority links:** `skos:exactMatch` when confirmed; a proposed link is never exported; `owl:sameAs` beside it for one release. The review found two errors in what this ruling was asked on; question 1. | the row "Authority link"; question 1 |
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
Entities table, the Inspector, the Reader's life page, the map views). No model writes a kind, a category, a
transaction, a link of a chain or a rights label: a model may propose, labelled, and a person decides.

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
| The page (sections of sourced lines; no model prose) | `kg/people-and-lives.md` section C and I; as text, `kg/kg-paragraph-realisation.md` |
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
  life and turns its pages from the same page. *RDF:* `crm:P138_represents` (an image or a model of the thing) or
  `crm:P70_documents`; for a digitised copy, the source is `crm:P130_shows_features_of` the copy. *Test:*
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
  (`kg.entity.authority-link-create`). *RDF:* a confirmed link is exported by the row "Authority link" of the
  mapping (R12; question 1); a proposed one is never exported. *Test:* test_authority_links_are_confirmed.py.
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
and drawn from a USDZ made from it on import; what makes that conversion is a dependency the owner approves
(question 3), and until it is approved a glTF file imports, is listed, cited and exported, and its Preview says in
words that it cannot be drawn yet. A point cloud and a reflectance image are drawn by Fichero's own renderers on
the platform's graphics framework (Metal), with no dependency; reading LAZ and E57 needs one (question 4).

- `etp.model3d.is-a-source-kind` — **[GAP]** (#7819, #5366) a USDZ, glTF or GLB file imports as a source of kind
  3D model: stored by content hash like any original, with a rendered thumbnail, its size, its units where the
  file states them, and its attributes through the one resolver; it appears in the Library, in search and in
  exports like any source. A glTF or GLB file is stored and exported as it came, and is drawn only once the
  conversion of question 3 exists; before that its Preview says so. No 3D file is a source today (the 3D canvas
  is a view of cards, not a source). *Use:* the object itself, not only its photograph, sits beside the pages
  that mention it. *RDF:* `schema:3DModel` and `crm:E73_Information_Object`, `schema:encodingFormat`
  `model/gltf-binary` or `model/vnd.usdz+zip`, `crm:P138_represents` the thing. *Test:*
  test_3d_model_is_a_source.py.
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
- `etp.model3d.point-cloud-is-a-source-kind` — **[GAP]** (#7819, #5366; ruled R15) a PLY or LAS file imports as a
  source of kind point cloud: stored by content hash, with its number of points, its bounds, its units, its
  coordinate reference system where the file states one (`source.geo.crs-explicit`), whether it has colour and
  intensity, and a rendered thumbnail. A cloud too large to hold is tiled once into a derived store that says its
  age, so opening it reads only what is looked at and memory stays bounded on an 8 GB Mac. LAZ and E57 wait on
  question 4. *Use:* the scan of a church interior or of a trench is evidence beside the plan and the register.
  *RDF:* `crm:E73_Information_Object` with `dcterms:format` and `dcterms:extent` (the number of points),
  `crm:P138_represents` the thing or the place; a georeferenced cloud has `geo:hasBoundingBox`. *Test:*
  test_point_cloud_is_a_source.py.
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
  surface is a `crm:E36_Visual_Item` shown by a `crm:E73_Information_Object` with `dcterms:format`; in IIIF it is
  a canvas with its default rendering, the original file carried in the bundle. *Test:* test_rti_is_a_source.py.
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
  what leaves. Reading a matrix made in another program is question 5. *Test:* test_arch_matrix_export.py.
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
is the main model and the schema.org classes that ship stay beside it (R4). Prefixes: `crm:` CIDOC-CRM, `la:`
Linked Art, `crmarchaeo:`, `crmsci:`, `crmba:` (buildings), `bf:` BIBFRAME, `prov:` PROV-O, `oa:` Web Annotation,
`skos:`, `foaf:`, `dcterms:`, `void:`, `schema:`, `geo:` GeoSPARQL, `xsd:`, `rs:` RightsStatements.org, `cc:`
Creative Commons, `fichero:` (`https://fichero.app/ns#`, which exists) for what no vocabulary has. The data file
pins **one published version of each vocabulary** (the CIDOC-CRM RDFS, and one version each of CRMarchaeo and
CRMsci, whose property names changed between versions), and a test checks every class and property in the table
against that version's own schema file.

**This table is a draft until it has been checked** by a person who works with CIDOC-CRM and Linked Art. That is
the standing ruling: the Linked Art and CIDOC-CRM profiles "wait on the maintainer's domain review; deliberately
not advertised" (`kg/kg-enrichment.md`, #4826). Until then every export says "mapping: draft" with its version,
and the Linked Art profile is not offered (question 2). The same holds for the rows on community labels, which a
person who knows Local Contexts checks (R7).

**What does not change.** The classes and predicates that ship today stay beside the new ones, so a query that
works now keeps working. The stored type values keep their spelling (`location`, `organization`); what changes
is the label a person reads (place, organisation) and the added CIDOC-CRM class, and Step 4.2's test asks for an
entity by today's class and by the new one.

| Record | RDF | Notes |
|---|---|---|
| Entity | an address under the project's base address (`etp.ld.base-address-is-the-projects`; one id in every part, `profile.ids.one-id-everywhere`, `profile.links.one-link-two-forms`); `rdfs:label` the preferred form; every form `crm:P1_is_identified_by` a `crm:E41_Appellation` with its language | today: `https://fichero.app/entity/<id>`, `rdfs:label` and a schema.org class |
| Kind: person | `crm:E21_Person` (and `foaf:Person`, `schema:Person`, as today) | |
| Kind: place | `crm:E53_Place` (and `schema:Place`) | |
| Kind: organisation | `crm:E74_Group` (and `schema:Organization`) | a lineage or a household is a group with a category |
| Kind: event | `crm:E5_Event`, or the narrower class its kind of event maps to (below) | |
| Kind: document | `crm:E31_Document` | a writing the sources speak of, not a page of the project |
| Kind: object | `crm:E22_Human-Made_Object` | |
| Kind: building | `crm:E22_Human-Made_Object` with `crm:P2_has_type` the Getty AAT concept for the building type | the core has no class for a building; the extension CRMba has `crmba:B1_Built_Work`, the alternative the domain review decides (question 2) |
| Kind: land | `crm:E27_Site`, with a `crm:E53_Place` for where it is | |
| Kind: image | `crm:E22_Human-Made_Object` that `crm:P65_shows_visual_item` a `crm:E36_Visual_Item` | |
| Kind: nature | `crm:E20_Biological_Object` (an animal, a plant), `crm:E26_Physical_Feature` (a river, a hill), `crm:E5_Event` (a storm, a flood); chosen by category | |
| Kind: spiritual being | `fichero:SpiritualBeing`, a subclass of `crm:E77_Persistent_Item` | CIDOC-CRM has no class for a saint or a spirit; "Problems", 9 |
| A saint who was a person; a person and their relic | two records and a link (ruled 2026-12-09): `fichero:veneratedAs` from the person to the spiritual being; `fichero:remainsOf` from the relic (an object) to the person | never one record with both lives |
| No kind | `crm:E1_CRM_Entity`, typed by the sources' word | |
| Hybrid | one address with one `rdf:type` per kind | |
| Whose a kind is | the act of typing (a `crm:E17_Type_Assignment`) carries `prov:wasAssociatedWith` the person or the named method | a proposed kind is not exported |
| Category tree | a `skos:ConceptScheme` per tree; a category a `skos:Concept`; nesting `skos:broader`; a match to the Getty AAT `skos:exactMatch` or `skos:closeMatch` | SKOS matching is right here: both ends are concepts |
| Membership in a category | `crm:P2_has_type` the category; for a category about a person, the statement says whose it is (`prov:wasAttributedTo` the source or the researcher) | only accepted memberships |
| The sources' own word | a `skos:Concept` in the scheme "the sources' words", `skos:prefLabel` as written with its language; tied to the entity inside the statement that uses it (`fichero:sourcesWord` on the statement) | never merged with the historian's category |
| Card field (attribute) | a property under the project's base address (`<base>/field/<name>`), declared with `rdfs:label` and, where one fits, `rdfs:subPropertyOf` a standard one: a measure `crm:P43_has_dimension` (`crm:E54_Dimension`, value and unit), a material `crm:P45_consists_of`, a title `dcterms:title` | a value's source is its statement |
| Mention | an `oa:Annotation`, motivation `oa:identifying`: target the segment (the IIIF canvas and its region, a stretch of a recording, a point on a model), body the entity | |
| Statement (what is said) | as today an `rdf:Statement` (`rdf:subject`, `rdf:predicate`, `rdf:object`) with `fichero:sourceDocument`, `fichero:sourcePageLabel`, `fichero:sourceExcerpt`; added: `prov:wasDerivedFrom` the segment and `prov:wasGeneratedBy` the act below. It is a `prov:Entity` and nothing else | |
| The act of stating it (who says so) | a separate node, a `crm:E13_Attribute_Assignment` that is also a `prov:Activity`: `crm:P140_assigned_attribute_to` the subject, `crm:P141_assigned` the object, `crm:P177_assigned_property_of_type` the predicate; `prov:wasAssociatedWith` the person or the software (provider, model, prompt version); `prov:endedAtTime` when it was made | the date and place of *this* node are when and where the assertion was made, never when the thing happened |
| When and where the thing stated happened | on the **event** the statement states: `crm:P4_has_time-span` a `crm:E52_Time-Span` and `crm:P7_took_place_at`. For a statement that states no event (an attribute, a relation): `fichero:statedDate` a `crm:E52_Time-Span` and `fichero:statedPlace`, on the `rdf:Statement` | qualifiers, never nodes of the graph view (`kg.qualifier.qualifiers-are-not-edges`) |
| A time-span | `crm:P82a_begin_of_the_begin` and `crm:P82b_end_of_the_end`, both `xsd:dateTime` (as Linked Art writes them); the date as written, in EDTF, as `fichero:edtf` | a bound the source does not give is absent, never guessed |
| How sure, and its state | `fichero:confidence`, `fichero:curationState`, `fichero:epistemicStatus` (as today) | no standard vocabulary carries these |
| Role in an event | the predicate for that role in the event's class (below). The role's own name where the class has no predicate for it: the property-class pattern of the CIDOC-CRM RDF (`crm:PC14_carried_out_by` with `crm:P01_has_domain`, `crm:P02_has_range`, `crm:P14.1_in_the_role_of` a `skos:Concept`). The source's own word for the role: `fichero:roleAsWritten` on the statement | |
| Agent that is not a person | exported as the source's proposition (the statement), never as `crm:P14_carried_out_by` | R11; "Problems", 9 |
| Relation between entities | a statement whose predicate is the project's relation type, a property under the project's base address (`<base>/relation/<name>`) with `owl:inverseOf` its inverse; kinship also as the matching `schema:` property | |
| An event and the statement that states it | the event `fichero:statedBy` each statement it rests on, so every event opens its page | |
| The kind of any event | **every event** carries `crm:P2_has_type` its kind, a `skos:Concept` in the project's scheme of event kinds (gift, bequest, sale, pawn), matched to the Getty AAT where it has one | without it a sale and a bequest are the same class and cannot be told apart |
| Event: birth, death | `crm:E67_Birth`, `crm:E69_Death` | |
| Event: sale, gift, bequest (owner changes) | `crm:E8_Acquisition`: `crm:P24_transferred_title_of` the thing, `crm:P23_transferred_title_from`, `crm:P22_transferred_title_to`; a price as `la:Payment` with a `crm:E97_Monetary_Amount` | Linked Art's shape |
| Event: pawn, loan, deposit, return (keeper changes) | `crm:E10_Transfer_of_Custody`: `crm:P30_transferred_custody_of`, `crm:P28_custody_surrendered_by`, `crm:P29_custody_received_by` | |
| Event: move (place changes) | `crm:E9_Move`: `crm:P25_moved`, `crm:P27_moved_from`, `crm:P26_moved_to` | |
| Event: theft, confiscation, loss, finding | `crm:E8_Acquisition` or `crm:E10_Transfer_of_Custody`, told apart by the kind; a loss with no receiver as `crm:E6_Destruction` only when the source says destroyed | |
| Attestation: valuation, inventory line | a `crm:E13_Attribute_Assignment` assigning a `crm:E97_Monetary_Amount`; it names the holder and changes nothing | never a transaction (R24) |
| Event: made, altered, destroyed; founded, dissolved | `crm:E12_Production`, `crm:E11_Modification`, `crm:E6_Destruction`; `crm:E66_Formation`, `crm:E68_Dissolution` | |
| The provenance chain | a Linked Art provenance activity (`crm:E7_Activity` typed with the AAT concept for provenance) per passage, its parts the events above (`crm:P9_consists_of`), each with `fichero:order` (a whole number) and, between one and the next, `crm:P183_ends_before_the_start_of`; a **gap** is `fichero:ProvenanceGap` (`fichero:gapInChainOf` the thing, `fichero:afterHolder`, `fichero:beforeHolder`, either of which may be absent at an end of the chain) with the time-span between; a **fork** is both events, each with its source | no vocabulary names a gap, and CIDOC-CRM gives parts no order |
| A strand of a life (a line of enquiry) | a `skos:Concept` in the project's scheme of strands; the chain's activity carries `crm:P2_has_type` its strand. Seeded: ownership (its events `crm:E8_Acquisition`), custody (`crm:E10_Transfer_of_Custody`), location (`crm:E9_Move`), use (`crm:E7_Activity` with `crm:P16_used_specific_object` the thing). A strand a project adds: its events are `crm:E7_Activity`, or the class its kinds of event already map to, with `crm:P2_has_type` the kind and `crm:P16_used_specific_object` or `crm:P12_occurred_in_the_presence_of` the thing | R31; an added strand needs no new vocabulary, only its concept |
| The holder now | `crm:P52_has_current_owner` and `crm:P50_has_current_keeper`, written **only** from the last link of the chain, and only when that link is a recorded passage | every earlier holder is in the chain, not here |
| Place: geometry over time | `geo:hasGeometry` a geometry with `geo:asWKT`, each with its time-span and its source; `crm:P89_falls_within` a parent | also Linked Places Format, as built |
| Place: names over time | each name a `crm:E41_Appellation`; its period `fichero:usedDuring` a `crm:E52_Time-Span` (CIDOC-CRM gives an appellation no time-span; Linked Places calls it `when`) | |
| Authority link | **as ruled (R12):** confirmed, `skos:exactMatch` the authority's canonical address (the table in `knowledge/authorities.py`); proposed, never exported. Question 1 asks to write `la:equivalent` on entities instead, because `skos:exactMatch` on a person or a chalice says it is a concept; in the reference lists the place's or person's `skos:Concept` carries `skos:exactMatch` either way | no RDF export writes an authority link today, so there is no `owl:sameAs` to keep beside it |
| A value from an authority | a statement with `prov:wasDerivedFrom` the authority's address, `prov:generatedAtTime` the fetch, in the imported layer | |
| Track, journey | a `crm:E7_Activity` typed journey whose parts (`crm:P9_consists_of`) are the moves and stops, each with `fichero:order` | |
| Georeferenced map | the IIIF georeference annotation (`source.geo.iiif-georef-out`); a place drawn on it, an `oa:Annotation` on the canvas region | |
| Source (a page, a recording, a map, a model) | as `../export/open-standards-profile.md` writes it: a IIIF canvas, `dcterms:` catalogue fields | |
| 3D model | `schema:3DModel`, `crm:E73_Information_Object`, `crm:P138_represents` the thing | |
| Point cloud; reflectance image | `crm:E73_Information_Object` with `dcterms:format` and `crm:P138_represents`; a mark on a reflectance image adds `fichero:lightDirection` | |
| Find | `crm:E22_Human-Made_Object` or `crm:E20_Biological_Object`; its find number `crm:P1_is_identified_by` a `crm:E42_Identifier`; its context `fichero:foundInContext` | |
| Context; trench; site | `crmarchaeo:A8_Stratigraphic_Unit`, its number a `crm:E42_Identifier`, its type `crm:P2_has_type`; part of its trench and site by `crm:P46i_forms_part_of`; the excavation `crmarchaeo:A9_Archaeological_Excavation` | |
| The finding of a find | `crmsci:S19_Encounter_Event` with `crmsci:O19_encountered_object` and `crmsci:O21_encountered_at` (the names of CRMsci 2.0; the pinned version decides) | |
| Stratigraphic relation | five properties of Fichero's own, `fichero:above`, `fichero:below`, `fichero:cuts`, `fichero:fills`, `fichero:equalTo`, each `rdfs:subPropertyOf crmarchaeo:AP11_has_physical_relation` | CRMarchaeo's own typing of a relation is a property of a property, which plain RDF cannot say; its `AP13` joins modifications, not units |
| Work, edition, copy | `bf:Work`, `bf:Instance`, `bf:Item` (`bf:instanceOf`, `bf:itemOf`); the copy also `crm:E22_Human-Made_Object`, with `bf:shelfMark` and `bf:heldBy` | |
| Copyright status (a source or a digital object) | **one** of: `dcterms:rights` one of the twelve RightsStatements.org addresses, or `dcterms:license` a Creative Commons licence or public-domain mark | never both; never on a person, a saint or a chalice |
| The licence of the exported data itself | `dcterms:license` on the export (below), chosen by the person at export | repositories ask for it; usually CC0 |
| Rights holder, custodian, community | `dcterms:rightsHolder`; `fichero:custodian`; `fichero:community` | the holder *now* is the row above |
| Community label or notice | `fichero:communityLabel` a node with: the label's address at the Local Contexts Hub, the Hub project it belongs to (`dcterms:isPartOf`), its name and the community's own text unchanged, every translation as a language-tagged literal, the community (`prov:wasAttributedTo`), who placed it, and when it was last read from the Hub (`prov:generatedAtTime`) | Local Contexts publishes no RDF vocabulary this spec could verify; checked before it is built (R7) |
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
  is off. Today nothing refuses it and the library dials the address named (read 2026-12-15: a `SERVICE` to a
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
  (`things.chain.exported-with-citations`). Not offered in the app, and not built, until the mapping has had its
  domain review (question 2). *Test:* test_linked_art_profile.py (against Linked Art's published schema).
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
  and the address, and that sending is audited. A viewer sends nothing. *Test:*
  test_outside_lookup_passes_the_gate.py, OutsideLookupSheetTests.swift.
- `etp.authority.factgrid` — **[GAP]** (#7819) FactGrid: search, fetch and reconcile through its Wikibase
  interface, and its SPARQL address for a federated query. *Use:* a historian of early modern Europe finds people
  and offices that Wikidata lacks. *Test:* test_authority_factgrid.py (recorded answers; no network in a test).
- `etp.authority.getty` — **[GAP]** (#7819) the Getty vocabularies: ULAN for makers, TGN for places (its
  identifier exists), and AAT for **categories**, so a category in the project's tree can be matched to an AAT
  concept by a link the person accepts (`skos:exactMatch` or `skos:closeMatch`), and a starter tree can be taken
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
adopt all of these as published, and invent no label. This section was written from general knowledge of Local
Contexts; a person who knows it checks the section before Steps 2.9 and 2.10 are built (R7).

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
| **Sensitive** | a person; or a default (human remains, anything a community label covers, the kinds and categories a project adds) | before the item leaves the project, Fichero **asks a person**: include it, leave it out, or show something in its place. Inside the project nothing is hidden |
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
  Knowledge › Local Contexts connects the project to a project on the Local Contexts Hub with the community's or
  the institution's own key. The key is kept in the Keychain of this Mac, never in the project's files, an
  export or a log. Connected, Fichero reads that Hub project's labels and notices (for each: its address, its
  kind, its name, the community's own text, every translation, the address of its icon and of its recording
  where it has one, the community it is from, who placed it) and offers exactly those for attaching; a label is
  never typed, composed or pasted in by hand. Reading is a call to the Hub: only the owner or an editor makes it,
  the sheet shows the address first, and nothing of the project is sent. Without a connection the Rights section
  says "Connect to the Local Contexts Hub to use a community's labels". Offline, the labels last read are used
  and the date they were read is shown. Empty: "This Hub project has no labels yet." Error: the Hub's reason,
  with Try Again. The step that builds this reads the Hub's own documentation for its present interface first
  and names the version it built against. a11y: `settings.localcontexts.connect`,
  `settings.localcontexts.project`, `settings.localcontexts.refresh`. *Use:* a community that has made its
  labels sees them, unaltered, on its material in the historian's project. *Test:* test_hub_connection.py
  (recorded answers; no network in a test), LocalContextsSettingsTests.swift.
- `etp.rights.community-labels-are-carried-never-invented` — **[GAP]** (#7819, #4953; ruled R26) a label or a
  notice read from the Hub is attached to a source, a segment, an entity or a statement by a person, and from
  then on is shown with the community's own name, text and icon, unchanged and untranslated by Fichero, wherever
  the item is shown, exported or published; its translations travel whole. **A label informs.** It refuses
  nothing and hides nothing by itself; what the historian does about it is the historian's decision, recorded.
  An item a label covers is sensitive by default (`etp.rights.sensitive-by-default-asks-first`). A notice says
  who placed it (an institution or a researcher) and is never shown as a community's label. A project's own
  labels are kept apart and named as the project's (`source.rights.record`'s open labels). *Use:* a community's
  terms travel with its material. *Test:* test_community_labels_are_carried.py.
- `etp.rights.labels-refresh-and-say-who-decided` — **[GAP]** (#7819; CARE's "authority to control") the labels
  read from the Hub are read again on request and before every publish; a label whose text changed, or that the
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
  which purpose) and stands until the item, its label or the purpose changes. Where no person is there to ask
  (a scheduled export, a call through MCP, the command line or the SPARQL endpoint), an item with no recorded
  decision is left out and counted as "waiting for a decision"; that is a question not yet answered, never a
  refusal made by a label, and one decision by a person lifts it (question 9). Inside the project nothing is
  hidden from its own people. *Test:* test_sensitive_by_default_asks_first.py, SensitiveAsksFirstSheetTests.swift.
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
  decision, and open the sheet of `etp.rights.sensitive-by-default-asks-first`. a11y: `inspector.rights`,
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
| Suggested links and facts | 14 routes built | `HeuristicReviewSheet` written, not mounted | Inspector "Suggested" | `kg.predict.inspector-suggested-section` (#7369) |
| The life page and its paragraph | biography and paragraph routes built | none | Reader | `people.bio.is-a-reader-rendition` (#7008), `kg/kg-paragraph-realisation.md` |
| Transactions and the chain | not built | none | life page | `things.chain.shown-on-the-life-page` (#7384) |
| How many sources back a fact | 3 routes built | none (audit: no spec line) | Inspector, on a statement; a column | `etp.screen.fact-cross-check` |
| Links between statements (supports, contradicts) | 6 routes built | a link can be made, not listed or removed | Inspector, on a statement | `etp.screen.statement-links` |
| Standing curation rules | 8 routes built, 6 unreached | made in bulk, never seen | Settings › Knowledge | `etp.screen.curation-rules-list` |
| Undo a statement merge; find duplicates in bulk | 3 routes built (audit: 2 unreached, 1 with no client) | none | Inspector, on a merged statement; Entities table and statements table | `etp.screen.statement-unmerge-and-bulk-duplicates` |
| Include or leave out an item from a project's graph | 2 routes built, unreached | none | question 6 | `etp.screen.orphans-get-a-door-or-go` |
| Comments on names and statements | 1 route built, no client, no spec | none | question 6 | `etp.screen.orphans-get-a-door-or-go` |
| Names across scripts and languages (detect, transliterate, normalise, search) | 6 routes built, unreached | none | Search; the Inspector's other names | `../source/languages-scripts-signs.md` (#4939) owns the scripts; `kg.search.one-field` (#6770) owns folded names in search. Named here so the guard's baseline has an owner for the row; no line of this spec |
| Interpretive frameworks, patterns and the reading circle | 16 routes built, no client | interpretations written, frameworks listed | the hermeneutic child's | `hermeneutic.pattern-and-circle-state-have-no-app-surface` (#4692, #7024) |
| The second SPARQL door (`POST /api/kg/sparql`, a deprecated twin of the query route) | built, unreached | none needed | question 6 | `etp.screen.orphans-get-a-door-or-go` |
| Speaker comparison and speaker groups | views written (`SpeakerComparisonView`, `SpeakerGroupView`), not mounted | none | question 6 | `etp.screen.orphans-get-a-door-or-go` (#4828 names speaker comparison) |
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
  mounted reads through the generated client. `SpeakerComparisonView` and `SpeakerGroupView` are on the same
  list and wait on question 6. *Test:* EntitiesScreensReachabilityTests.swift.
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
- `etp.screen.orphans-get-a-door-or-go` — **[PROPOSED]** (#7819, #4828; question 6) four built things have no
  home and no ruling: including or leaving out an item from a project's graph, comments on names and statements,
  the second SPARQL door, and the two speaker views. Each gets a screen, or is marked internal, or is removed
  with its tests moved to what replaces it, as question 6 is answered; until then each stays in the guard's
  baseline with this line as its owner.

## Problems in the current plan

Each is a contradiction or a gap found while putting the specs together, or by the independent review of
2026-12-15, with why it matters and the fix. Each says whether it is ruled or is still a question at the end.

1. **Three statements of when the knowledge graph is built.** `roadmap.yaml`'s phase list put every knowledge
   milestone after 1.0; its own summary of 1.0 said the knowledge graph ships as a Beta in 1.0; #7819 rules it is
   worked on now, for Alpha. *Fixed and ruled (R1, R22):* `roadmap.yaml` has a phase `knowledge` beside the Alpha
   phases with two lanes, and `build-order.md` says tier 6 is worked beside tiers 1 to 5. **Still
   contradicting:** `../roadmap/master-plan-2026-11-28.md` says the knowledge graph is "after 1.0, from June" and
   "explicitly not in 1.0", and that Alpha 1 "stays on 20 December". This pass adds a dated pointer at its head;
   the plan's own text is the manager's to revise. `roadmap.yaml`'s `rotate:` still lists two knowledge lanes
   from when they had one rotating slot; with two lanes of their own they should leave it (question 7).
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
    Art makes the distinction itself, `skos:exactMatch` for types and `la:equivalent` for everything else. *The
    intent of R12 stands* (a confirmed link is a match and not an identity; a proposed one is never exported).
    Which property writes it on an entity is question 1.
11. **A source can be a thing, and nothing says so.** *Ruled (R9):* `etp.life.a-source-can-be-the-thing`; this
    also answers the first open question of `kg/things-and-their-lives.md`.
12. **Wording in three child lines that the closed list contradicts.** `things.record.mentions-add-up-to-a-thing`
    speaks of kinds "beneath `thing`" (ruled R2: read "any kind but person"). `kg.card.book-copy-and-work` says "a
    thing of kind `book`", and `kg.card.kinds-reach-things-and-works` lists "animal, plant or crop" as kinds; the
    closed list has none of these (a book, an animal and a crop are categories). Changing a line's acceptance
    text is the owner's (question 7); until then this spec reads each as a category.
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
    versions of an extension). *Fixed in the table; still needed:* the review itself (question 2).
19. **A label that restricts against a label that informs.** R8 makes anything a label covers sensitive by
    default; R26 says a label only informs. *Reconciled, as the owner asked:* sensitive means "asks first"; the
    table of three words under "Rights". One case the rulings do not reach is who is asked when nobody is there
    (question 9).
20. **"Suggested" at Alpha 1.** R22 names Suggested among Alpha 1's first screens. The Suggested section is
    `kg.predict.inspector-suggested-section` (#7369), which waits for four unbuilt steps of `kg/kg-predictions.md`
    that themselves wait for `../compute/correct-measure-distil.md`. Suggestions of an older kind are built
    (fourteen routes, with `HeuristicReviewSheet` written and not mounted), and that spec's Step 2.2 removes the
    old sheet. Which of the two Alpha 1 means is question 8.
21. **A child's build order names a step that moved.** `kg/people-and-lives.md` Step 1.1 waits for
    `kg.one.mention-is-the-link` "(`kg/kg-entities-and-statements.md` Step 1.3)"; that line is in Step 1.5 there.
    *Fixed here:* the Alpha order names Step 1.5; the child's sentence is corrected in this pass.
22. **The platform does not draw three of the five new kinds of evidence.** RealityKit and Quick Look load
    USD-family files, not glTF, point clouds or RTI files. *Fixed in the design; two dependencies to approve*
    (questions 3 and 4).
23. **Three strands, and a fourth the owner named.** `things.chain.three-strands` fixes owner, keeper and place;
    the owner's own list is ownership, custody and location, and use, and the owner asked that the list be open.
    *Ruled (R31):* four seeded, any number added; the child's line is unchanged and is the first three.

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
kinds (row 12), cards (row 22), the paragraph (row 23) and Suggested (row 26; question 8). The rest of Alpha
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
| 23 | **The paragraph** drawn in the Reader | `kg/kg-paragraph-realisation.md` Step 4.1 (#4838); its Steps 1.1 to 1.3 are built (#6846, #6835, #6836 closed) | nothing | an entity read as prose, every clause opening its statement |
| 24 | A link is a proposal with reasons; the person decides | `kg/people-and-lives.md` Step 1.3 (#7003) | 9 | "are these two the same" is a decision |
| 25 | One predictor per project; training; reasons; decide with undo | `kg/kg-predictions.md` Steps 1.1 to 1.4 (#7365 to #7368); they wait, outside this table, for `kg/kg-store-and-query.md` Stage 2 and `../compute/correct-measure-distil.md` Steps 1.1 to 2.2 | 24 | |
| 26 | **Suggested** in the Inspector | the same, Step 2.1 (#7369) | 25 | a likely link, never drawn as fact (question 8) |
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
| 53 | Transaction kinds seeded, with roles | the same, Step 1.2 (#7382) | 19, 52 | sale, gift, bequest, pawn, move |
| 54 | The chain as data: links, gaps, forks, three strands | the same, Step 2.1 (#7383) | 53 | |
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
| 84 | The click-around walk of Alpha's acceptance | Step 4.10 here | 32, 37, 46, 58, 61, 66, 73 | |

**After Alpha**, in this order: a source can be the thing (Step 3.2); the published site's static RDF (Step
4.11); the outside sources in the owner's order (Stage 6, each adapter a step); searching by steps, by distance
and by what may leave (Steps 10.11 to 10.13); library entries (Stage 7); archaeological data with the matrix
editor (Stage 8); 3D models, point clouds and reflectance images (Stage 9); the Linked Art profile (Step 4.12,
after question 2); the time-period stamp retired (Step 1.9, after `kg/kg-predictions.md` Step 3.3); the orphans
(Step 1.10, after question 6); and last, the guard's baseline empty (Step 1.11). The stages below are numbered by
subject, not by order; the table is the order. The other steps of the children (the rest of the stitch bench,
the rest of the paragraph, predictions' journey, the concept sheet) follow their own orders beside these.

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

#### Step 1.10 — Inclusion, comments, the second SPARQL door and the speaker views get a door or go
- Behaviours: `etp.screen.orphans-get-a-door-or-go`
- Tests: EntitiesScreensReachabilityTests.swift
- Size: S

Waits on question 6.

#### Step 1.11 — Every capability has a screen: the guard's baseline for these families is empty
- Behaviours: `etp.screen.every-capability-has-a-screen`
- Tests: EntitiesScreensReachabilityTests.swift
- Depends on: 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.10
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

#### Step 2.3 — Sensitivity marks; sensitive by default asks first
- Behaviours: `etp.rights.sensitivity-is-set-by-a-person`, `etp.rights.sensitive-by-default-asks-first`
- Tests: test_sensitivity_marks.py, test_sensitive_by_default_asks_first.py
- Depends on: 2.1
- Size: M

Fichero Server: the marks, the defaults and the store of decisions. The sheet is Step 2.7's.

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

#### Step 2.7 — The Rights section in the Inspector; the withheld report; the asks-first sheet
- Behaviours: `etp.rights.seen-and-set-in-the-app`
- Tests: RightsInspectorTests.swift, test_rights_api_refuses.py, SensitiveAsksFirstSheetTests.swift
- Depends on: 2.4, 2.6
- Size: M

App. Never before Step 2.4: a Rights section must be true when set. With `source.rights.restricted-is-said`.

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

R7. Not started before a person who knows Local Contexts has checked the section. Engine and app may be two batches.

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

Fichero Server: the data file, the check against each vocabulary's own schema file, the generated reference page. No export changes in this step. Marked "draft" until the domain review (question 2).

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

Waits on question 2 (#4826).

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

### Stage 9 — 3D models, point clouds and reflectance images

#### Step 9.1 — A 3D model is a source kind
- Behaviours: `etp.model3d.is-a-source-kind`
- Tests: test_3d_model_is_a_source.py
- Size: M

With #5366. glTF is stored and exported; drawing it waits on question 3.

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

R15. PLY and LAS; LAZ and E57 wait on question 4.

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

## Acceptance

**Alpha 1** (R22) is met when a historian opens an entity and reads its kinds in whose words, changes a kind with
undo, reads and edits its card in the Inspector, reads its paragraph in the Reader with every clause opening its
statement, and decides a suggestion in the Inspector's Suggested section.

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
light (Stage 9); and a community's label, read from the Hub, is shown on the image and travels in its export
(Step 2.9).

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | the mapping table against the pinned vocabularies, the graph, the gate and every door, rights on an entity, asks-first, the audit row, strands, the track, the matrix's layout and edits, the adapters and the Hub (recorded answers, no network), the imports | the files named on each line |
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
`search.token.menu`, `search.show-query`, `search.export-results`. The children's identifiers are theirs.

## UX completeness

Every control of the screens above has a label, a help text, an accessibility label and identifier, and comes
through the String Catalog. A notice that asks for a decision (what an export will withhold; what is sensitive
and waits for a decision; what a look-up will send; which address a federated query or the Hub will be asked) is
a sheet on the window, never a strip. A community label's text is the community's and is never translated or
shortened by the app. In the matrix and the viewers nothing is told by colour alone.

## Questions for the owner

The twenty-one questions of the first draft and nine more were answered on 2026-12-15 and are "Owner rulings
2026-12-15" above; none of them is repeated here. These nine are new: each comes from the review, or from a ruling
meeting something neither of us had seen. Each has its options and a recommendation. None blocks rows 1 to 24 of
the Alpha order; question 8 decides row 26, question 1 one row of the mapping (row 33), question 9 one case of
row 29.

1. **Which property writes a confirmed authority link on an entity (R12, corrected).** You ruled `skos:exactMatch`
   with `owl:sameAs` beside it for one release, on my recommendation. Two things I told you were wrong
   ("Problems", 10): nothing writes `owl:sameAs` today, and `skos:exactMatch` on a person or a chalice says it is
   a concept. (a) As ruled: `skos:exactMatch` on everything. (b) `la:equivalent` on entities, as Linked Art does;
   `skos:exactMatch` on categories and in the reference lists, where both ends are concepts; no `owl:sameAs`,
   since there is none to keep. (c) `owl:sameAs` on entities, which claims identity. *Recommend (b):* it keeps
   what you ruled (a match, not an identity; proposed links never exported) and exports nothing false.
2. **The domain review of the RDF table, and of the Local Contexts section.** #4826 was closed with "needs the
   maintainer's domain review before anyone implements", and R7 asks that someone who knows Local Contexts check
   that section. (a) Nothing of the mapping is built until a practitioner has checked it. (b) Steps 4.1 to 4.9
   are built with the mapping marked "draft" in every export; the Linked Art profile (Step 4.12) and the label
   rows wait for the check. (c) Ship it unchecked. *Recommend (b)*, and please say who the two checkers are;
   (a) stops Alpha's export, (c) breaks the standing ruling. The same review settles whether a building is an
   object with a type or CRMba's built work.
3. **Drawing glTF.** The platform's 3D framework does not load glTF. (a) USD-family files are drawn now; a glTF
   file imports, is kept and exported unchanged, and is drawn once a converter is approved as a dependency (the
   step names the candidates and their licences). (b) Approve a converter now. (c) USDZ only; glTF refused.
   *Recommend (a):* nothing is lost or refused, and the dependency is your decision when you see the candidates.
4. **Point clouds and reflectance images: which files first** (R15). Fichero can read PLY, uncompressed LAS,
   `.ptm` and `.rti` with code of its own; LAZ and E57 need a library each. (a) PLY, LAS, `.ptm` and `.rti` now;
   LAZ and E57 when you approve the two libraries. (b) All six now, approving the libraries with this spec.
   (c) Only the formats with no dependency, for good. *Recommend (a).* Most survey scans arrive as LAZ or E57, so
   the second half matters and should not wait long.
5. **Reading a matrix made elsewhere** (R14). The editor exports a drawing, GraphML and a table of relations.
   (a) Also read the files of the two matrix programs archaeologists use (Harris Matrix Composer, Stratify), each
   a small reader, as a dry run with one undo. (b) Read only a table of relations (CSV), which both can produce.
   *Recommend (b) now, (a) when an excavation project asks:* the table covers both and needs no format research.
6. **Four built things with no home and no ruling.** For each, a door, "internal", or removal. *Recommend:*
   **including or leaving out an item from a project's graph**: a door, as Include in Graph and Leave Out in the
   context menu of the tables, since two specs already speak of inclusion; **comments on names and statements**:
   marked internal until collaboration has a spec that owns comments, because one route with no spec is not a
   feature; **the second SPARQL door** (`POST /api/kg/sparql`, a deprecated twin): marked internal now and
   removed at 1.0, its tests moved to the query route's; **the two speaker views**: decided on #4828 by whoever
   owns recordings, since they are about speakers in a recording and not about entities.
7. **Three small corrections that are yours to allow.** (a) `kg.card.book-copy-and-work` says "a thing of kind
   `book`" and `kg.card.kinds-reach-things-and-works` lists "animal, plant or crop" as kinds; by the closed list
   these are categories. Allow the two lines to be reworded (a `Spec-change:`)? (b) `roadmap.yaml`'s `rotate:`
   still gives `kg-store-and-query` and `kg-readable-representation` a rotating slot; with two lanes of their own
   (R1) they should leave it. (c) GitHub has fourteen open knowledge milestones, not the twelve I told you:
   `kg-interactions` has no open issue and `kg-lenses-and-the-inspector` has three that the plan moves; close
   both when empty? *Recommend yes to all three.*
8. **What "Suggested" means for Alpha 1** (R22). The new Suggested section (#7369) waits for four unbuilt steps
   of `kg/kg-predictions.md`, which wait for the measuring work of another spec. Suggestions of the older kind
   are built, with a sheet that is written and not mounted. (a) Alpha 1 waits for the new predictor. (b) Alpha 1
   ships the Suggested section in the Inspector showing the suggestions that are built, each labelled as a
   suggestion and decided there; the new predictor replaces what feeds it, with no change of screen. (c) Alpha 1
   ships without Suggested. *Recommend (b):* the screen you named lands first, on what is built, and the
   predictor's honest bands arrive behind it. It needs one sentence added to `kg/kg-predictions.md` Step 2.1.
9. **Sensitive, and nobody there to ask** (R8 with R26). You ruled that sensitive means "asks first" and that a
   label never blocks. A scheduled export, a tool call or the endpoint answering a collaborator has no person to
   ask. (a) An item with no recorded decision is left out and counted as "waiting for a decision", and one
   decision by a person lifts it. (b) It is included, with its label. (c) The whole export stops until someone
   decides. *Recommend (a):* it is a question not yet answered, not a refusal by a label, and it is the only one
   of the three that cannot publish a burial's find spot by accident.
