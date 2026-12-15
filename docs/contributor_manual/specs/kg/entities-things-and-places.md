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
> paraphrased below; the owner approves). This is the **umbrella** spec for entities: it gives the one picture and
> the one build order, and it owns only the lines no other spec owns. Every line a child spec owns stays in that
> child, with its id, its tag and its tests; this file points at it and never restates it. Nothing here is built
> unless tagged [OK], and nothing built is specified here as new.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
> **[PROPOSED]** a design that waits on an owner question at the end of this file. Every line that is not [OK] cites
> an issue. A test named without a folder is to be written by the step that builds the line.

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
console. (5) **File › Import** brings in library records, an excavation's registers and 3D models; **File ›
Export** writes the graph, a selection or a search result, and says first what rights will withhold.
(6) **Settings › Knowledge** lists the outside sources, on or off, and the standing curation rules.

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
"Restricted: 1 thing is not shown" with the reason where the rights record allows the reason to be said.

**iPhone and iPad.** The table, an entity's Inspector, its life page, its track and the 3D viewer are read on
both; kinds, categories, rights and decisions on proposals are edited on iPad and the Mac; import and export are
on the Mac and iPad.

**Acceptance.** The walk under "Acceptance" below, on the six worked examples.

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
| One fixed type per entity (person, location, organization, event, concept, citation, other) | `EntityType`, `models/knowledge.py` | fichero-server/tests/unit/db/test_knowledge_models.py | the Type column and filter of the Entities table; `EntityKindBlock` (not mounted) |
| A project's own entity types | `GET/POST/DELETE /api/libraries/{lib}/entity-types` | fichero-server/tests/unit/db/test_library_entity_types.py | only in the Find Names step's settings |
| Classification values (the store the category trees use), audited and undoable | `api/routes/document/classifications.py` | fichero-server/tests/unit/api/test_routes_classification_ontology_actions.py | prototypes and attributes of nodes |
| Merge, split, undo and audit of an entity | `api/routes/kg/entity_curation.py` | fichero-server/tests/unit/kg/test_kg_dedupe.py, fichero-server/tests/unit/kg/test_mutations.py | the Entities table (merge, split, bulk curation) |
| A place's names and geometries over time; a place as of a date; Linked Places export | `knowledge/places.py`, `knowledge/linked_places.py`, `GET /api/entities/{id}/place`, `/linked-places` | fichero-server/tests/unit/api/test_places_over_time.py, fichero-server/tests/unit/api/test_places_export_as_linked_places.py | none for as-of or the export; `KGMapView`, `KGScopeMapView` and `DatasetMapView` draw places |
| One table of outside authorities with canonical addresses (Wikidata, VIAF, Library of Congress, Pleiades, Getty TGN, GeoNames, World Historical Gazetteer), offered by entity type | `knowledge/authorities.py` | fichero-server/tests/unit/knowledge/test_authorities_per_type.py | the Wikidata enrich sheet only; `EntityAuthorityLinkSheet` is written and not mounted |
| Wikidata look-up: preview and import | `knowledge/wikidata_enrich.py` | fichero-server/tests/unit/kg/test_wikidata_enrich.py, fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py | the enrich sheet, from the Entities table |
| A SPARQL query, read-only, over names and statements; example queries; RDF export as N-Triples, Turtle, JSON-LD and RDF/XML | `api/routes/kg/sparql.py`, `knowledge/triples.py` | fichero-server/tests/unit/api/test_routes_kg_sparql.py, fichero-server/tests/unit/kg/test_jsonld_export.py | the SPARQL console (`KGQueryStore`); no menu item for the export |
| A rights and consent record on a project, a source or a segment, with open labels, a restriction naming who may see, and model use; passed down and only tightened; enforced by the one permission check | `models/rights.py`, `api/routes/document/rights.py`, `security/authz.py` | fichero-server/tests/unit/api/test_rights_records.py, fichero-server/tests/unit/security/test_rights_enforcement.py | none |
| Bibliography import (BibTeX, RIS, CSL JSON) | `bibliography/importers.py` | the bibliography tests | partly (`export/citations-and-bibliography.md`) |
| How many independent sources back a fact | `api/routes/kg/triangulation.py` | fichero-server/tests/unit/kg/test_triangulation.py | none |

Not built at all, in the engine or the app: a set of kinds; kinds beyond the first seven; category trees on
entities and the card; transactions and the chain; a life page for any kind; a 3D model as a source; archaeological
records; library records beyond a citation; an RDF mapping beyond schema.org classes and Fichero's own predicates;
federated queries; rights on an entity or a statement; rights statements from the shared vocabularies.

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
source and the thing it is, and the six worked examples as acceptance fixtures.

### Worked examples, end to end

Each is a fixture and an acceptance walk (`etp.life.worked-examples-are-fixtures`). Each names the lines that carry
it, so a reader can see that no example needs a model of its own.

1. **A devotional image.** Three pages call one thing an image, a saint and an owner of land. One entity, kinds
   image and spiritual being (a hybrid), the sources' three words kept. A source says it healed (a statement with
   the image as agent, attributed to that source); a will leaves it to a confraternity (a bequest: owner changes);
   a record has it carried to another church (a move: place changes); a lawsuit is brought over it (a party). Its
   chain shows the confraternity as holder with a gap before. It is drawn at both churches on the map. Its
   community's label marks it sacred, so a published site shows its record without its image.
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
  projects, each with an acceptance test that walks it on Fichero Server (the record, the kinds and categories, the
  events with their roles and pages, the chain with its gaps, the place) and a click-around test in the app. A
  step that builds a line of this picture runs the examples it touches. *Use:* the examples are the owner's own
  cases, so "done" means a historian's case works, not that a route answers. *RDF:* each fixture's export is
  checked against the mapping table. *Test:* test_etp_worked_examples.py, EntitiesWorkedExamplesUITests.swift.
- `etp.life.a-source-can-be-the-thing` — **[PROPOSED]** (#7819; question 9) a source in the project (a scanned
  book, a photographed object, a 3D model, a map) can be linked to the entity it is a picture or a copy of, by a
  link a person makes or accepts; the entity's page then shows the source as "this thing itself", apart from the
  sources that merely mention it, and the source's own custody (`Document.provenance_chain`: filed, copied,
  scanned) is shown as the last links of the thing's chain, marked as the holding institution's record. *Use:* a
  book historian reads a copy's life and turns its pages from the same page. *RDF:* `crm:P138_represents` (an
  image or a model of the thing) or `crm:P70_documents`; for a digitised copy, the source is
  `crm:P130_shows_features_of` the copy. *Test:* test_source_is_the_thing.py.
- `etp.life.events-for-every-kind` — **[PROPOSED]** (#7819; question 10) the seeded kinds of event reach lives
  that are not a person's or a movable thing's: made, repaired, altered, consecrated, destroyed (a thing or a
  building); founded, renamed, merged, dissolved (an organisation or a place); found, excavated, accessioned,
  deaccessioned, restituted (a find or a museum object); appeared, venerated, processed (an image or a spiritual
  being, as the source states it). Each says what it changes (existence, name, owner, keeper, place or nothing)
  and its roles, as `things.transaction.kinds-are-seeded` does for transactions; the project may rename or add.
  *Use:* the life band of a church or a confraternity has a beginning and an end. *RDF:* the table in "Data model
  as RDF". *Test:* test_event_kinds_for_every_kind.py.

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
sources; the rule is shown beside the form. **Links are proposed, then confirmed**; a confirmed link can be
undone. **What an authority adds** (coordinates, types, other names, dates of existence, a parent region) is kept
as statements whose source is the authority and the date fetched, in their own layer; they never overwrite what
the pages say, and where they disagree both stand, marked. **Merges and splits are proposals.** **How good it is,
shown:** how many mentions are linked to an entry, how many are unresolved (a worklist), entries with conflicting
coordinates or dates, likely duplicates, entries with no authority link.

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
  `source.geo.geometry-over-time`). *RDF:* a `skos:ConceptScheme` of `crm:E53_Place` entries, as
  `profile.reference.skos-lists` writes it. *Test:* test_project_gazetteer.py.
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
  (`kg.entity.authority-link-create`). *RDF:* a confirmed link is `skos:exactMatch`; a proposed one is not
  exported (question 12). *Test:* test_authority_links_are_confirmed.py.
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
  Excel, and both as RDF with authority addresses. Linked Places out is built on the engine side
  (`source.geo.linked-places-out` [PARTIAL]; fichero-server/tests/unit/api/test_places_export_as_linked_places.py);
  not built: the name list, CSV and Excel, the RDF, and any command in the app. *Test:* test_gazetteer_export.py.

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

Three kinds of material join pages, maps and recordings as evidence for entities. Each is kept small: it reuses
the source model (a source is a node with segments; a mention is a segment that names an entity), and adds only
what the material needs.

### 3D models

**Prior art.** glTF 2.0 (the open interchange format for 3D; binary `.glb`) and USDZ (what Apple's platforms show
natively, in Quick Look and RealityKit). Apple's Object Capture (`PhotogrammetrySession`, on the Mac) makes a USDZ
model from a set of photographs. IIIF Presentation 4, in draft when this was written, adds 3D scenes and a point
selector; W3C Web Annotation already lets an annotation target a part of a resource through a selector. Museums
publish models as glTF with a Linked Art record of the object. We adopt: USDZ and glTF as the two formats, the
model as a source, an annotated point or area as a segment, and no format of our own.

**The design.** A 3D model is a **source kind**, as a recording or a map is (`../source/source-model.md`): a node
with a file, a thumbnail, attributes and segments. A **segment on a model** is a point or an area on its surface
(a point, or a closed line of points, in the model's own coordinates, with the camera that showed it), so a
mention, a note, a reading of an inscription or a rights record can rest on it exactly as on a region of a page.
The **viewer** turns, zooms and lights the model and shows its segments; the Inspector shows the selected
segment. **Object Capture** is a recipe tool: a folder of photographs in, a model out, the photographs kept as the
model's own sources, the run recorded like any step. A model is evidence of a thing, linked to it by
`etp.life.a-source-can-be-the-thing`.

- `etp.model3d.is-a-source-kind` — **[GAP]** (#7819, #5366) a USDZ, glTF or GLB file imports as a source of kind
  3D model: stored by content hash like any original, with a rendered thumbnail, its size, its units where the
  file states them, and its attributes through the one resolver; it appears in the Library, in search and in
  exports like any source. No 3D file is a source today (the 3D canvas is a view of cards, not a source). *Use:*
  the object itself, not only its photograph, sits beside the pages that mention it. *RDF:* `schema:3DModel`
  and `crm:E73_Information_Object`, `schema:encodingFormat` `model/gltf-binary` or `model/vnd.usdz+zip`,
  `crm:P138_represents` the thing. *Test:* test_3d_model_is_a_source.py.
- `etp.model3d.viewer` — **[GAP]** (#7819) the Preview shows a 3D model in a viewer on the Mac, iPad and iPhone
  (RealityKit, the platform's own): turn, zoom, reset, a light that can be moved for raking light, and the
  model's segments as marks; empty, loading and a file that cannot be read each say so in words. a11y:
  `preview.model3d`, `preview.model3d.reset`, `preview.model3d.mark.<id>`. *Test:* Model3DViewerTests.swift.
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
  it, the tool is dimmed and says why. *RDF:* the run is a `prov:Activity`, the photographs `prov:used`, the model
  `prov:wasGeneratedBy` it. *Test:* test_object_capture_tool.py (the tool's contract, with a stub in place of
  the session), ObjectCaptureToolTests.swift.
- `etp.model3d.exports-with-its-marks` — **[GAP]** (#7819) a model exports as the file it came in as, with its
  segments as annotations and its record of the thing, in the bundle of `../export/open-standards-profile.md`;
  rights are applied as for an image (a restricted model is left out and counted). *Test:* test_3d_model_export.py.
- `etp.model3d.vision-pro-later` — **[PROPOSED]** (#7819; question 15) a model opens at true size in a headset
  (visionOS) with its marks. Not scheduled; kept so the viewer is built on the platform's 3D framework and not on
  a web view that would not carry over.

### Archaeological data

**Prior art.** CIDOC-CRM with its extensions CRMarchaeo (the excavation: a stratigraphic unit, an excavation
process unit, the physical and stratigraphic relations between units) and CRMsci (an encounter event: a thing was
found, at a place, by someone). The single-context recording system and the Harris matrix (every layer, cut and
fill is a numbered context; the relations above, below, cuts, fills and equal to make the matrix). In practice the
data arrives as tables: a context register, a finds register, a small-finds list with coordinates, and photographs
and drawings. We adopt: the context as the unit, five relations, the find with its context and its find spot, and
the excavation as an event. We do not build a site recording system, a matrix editor or a GIS.

**The design (kept small).** Three things, each already something Fichero has:

| Archaeology | In Fichero | Adds |
|---|---|---|
| a **find** (an artefact, a sample, a bone) | an entity of kind object or nature, in the project's categories (pottery › glazed wares) | its find number, its context, its find spot |
| a **context** (a layer, a cut, a fill, a structure; a trench; a site) | an entity of kind place, part of its trench and site (`kg.card.parts-are-links`) | its number, its type, its relations to other contexts |
| an **excavation**, and the finding of one find | an event with roles (excavator, the thing found, the place) | the date, the method where stated |

A **find spot** is a place with coordinates in a stated coordinate reference system, converted and stored as
every coordinate is (`source.geo.crs-explicit`, `source.geo.crs-stored-as-wgs84`); a local site grid is a
coordinate system the project declares, kept as given when it cannot be tied to the earth. A **stratigraphic
relation** is a typed relation between two contexts from a short fixed list (above, below, cuts, fills, equal to),
each resting on the register line that states it. The registers are **sources**: a context sheet or a row of the
finds register is the evidence, cited like a line of an inventory, and the tables import through structured data
(`../source/structured-data.md`: rows from lines, rows that make statements).

- `etp.arch.find-context-spot` — **[GAP]** (#7819) a find, a context and a find spot are recorded with the fields
  above, as cards of seeded categories a project may rename or extend (find; context with its type; trench; site),
  on the entity model that exists; a find has at most one context and one find spot per source that states them,
  and where two registers disagree both stand. *Use:* a historical archaeologist sets the sherds of a house
  beside its inventories. *RDF:* a find is `crm:E22_Human-Made_Object` or `crm:E20_Biological_Object`; a context
  `crmarchaeo:A8_Stratigraphic_Unit`; the finding `crmsci:S19_Encounter_Event` (`crmsci:O19_encountered_object`,
  `crmsci:O21_has_found_at`). *Test:* test_arch_find_context_spot.py.
- `etp.arch.stratigraphy-is-relations` — **[GAP]** (#7819) the relations above, below, cuts, fills and equal to
  are types of relation between two contexts, seeded once, each with its inverse, each resting on its source; a
  read returns a context's relations and, for a trench, the order they imply, and says where the stated relations
  contradict each other (a loop) without resolving it. *RDF:* `crmarchaeo:AP11_has_physical_relation` and
  `crmarchaeo:AP13_has_stratigraphic_relation`, typed. *Test:* test_arch_stratigraphic_relations.py.
- `etp.arch.registers-import-as-tables` — **[GAP]** (#7819) a context register and a finds register in CSV or
  Excel import through the structured-data path with a column mapping the person confirms, a dry run that says
  what would be made, and one undo; every find, context and relation made cites its row. *Test:*
  test_arch_registers_import.py.
- `etp.arch.seen-in-the-app` — **[GAP]** (#7819) a find's page shows its context, its find spot on the map (and on
  a georeferenced site plan), its photographs, drawings and models, and its life; a context's page lists its
  finds and its relations as a table (above, below, cuts, fills), each opening the context it names; the Entities
  table filters by context and by trench. A drawn matrix is not built (question 14). a11y: `kg.arch.context`,
  `kg.arch.relations`, `kg.arch.finds`. *Test:* ArchContextPageTests.swift.
- `etp.arch.exports` — **[GAP]** (#7819) finds, contexts, relations and find spots export in RDF by the mapping
  above, as tables (one per register, with the row each record came from), and find spots as GeoJSON with their
  coordinate reference system said. *Test:* test_arch_export.py.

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

- `etp.lib.records-import` — **[GAP]** (#7819) MARC 21 (binary and MARCXML), BIBFRAME (RDF) and Dublin Core (XML
  or RDF) records import through the one bibliography reader (`bibliography/importers.py`, which reads BibTeX,
  RIS and CSL JSON today), as a dry run first with a report, in one audited batch with one undo; a field the
  reader does not map is kept on the record and listed, never dropped. *Use:* a historian brings in a library's
  catalogue of a collection instead of retyping it. *Test:* test_library_records_import.py.
- `etp.lib.work-edition-copy` — **[GAP]** (#7819) an imported or typed record is held at three levels: work and
  edition as linked references, the copy as an entity with its holding institution, shelfmark and the record it
  came from; `kg.card.book-copy-and-work` (the copy and the work; `../source/structured-data.md` Step 2.5) is the
  base and this line adds the edition and the holding. *RDF:* `bf:Work`, `bf:Instance`, `bf:Item`
  (`bf:instanceOf`, `bf:itemOf`), the copy also `crm:E22_Human-Made_Object`; flat fields as `dcterms:`. *Test:*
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
  (`things.chain.exported-with-citations`). MARC out is not built (question 16). *Test:* test_library_export.py.

## Linked data

**Prior art.** RDF and SPARQL 1.1 (with federated query: one query may ask another endpoint); CIDOC-CRM (ISO
21127) and its profile Linked Art; PROV-O for who made what from what; W3C Web Annotation for what is said about a
part of a source; SKOS for lists and trees of terms; the reconciliation service protocol that OpenRefine and
Wikidata use, for matching names in bulk. We adopt all of them as published. The open bundle, its layers and its
round trip are `../export/open-standards-profile.md`'s; this section owns what the graph says and how it is
asked.

**What exists.** Fichero Server answers a read-only SPARQL query over names and statements, serves example
queries, and exports the graph as N-Triples, Turtle, JSON-LD or RDF/XML (`kg.sparql.read-only-capped-and-timed`,
`kg.sparql.examples-teach-the-shape`, `kg.jsonld.export`, `kg.jsonld.export.validated`). The app has the SPARQL
console. The graph today types a name with a schema.org or FOAF class and writes a statement as an
`rdf:Statement` with Fichero's own predicates for its page, its words, its confidence and who made it. It does not
yet say kinds as a set, categories, card fields, events with roles, places with geometry, mentions, rights or
standard provenance, so most of the picture above cannot be asked.

### Data model as RDF

One table maps every record to RDF. It is **data in the engine** (`etp.ld.mapping-is-one-table`), read by the
SPARQL graph, by every RDF export and by the documentation, so the three cannot drift. Prefixes: `crm:` CIDOC-CRM,
`la:` Linked Art, `crmarchaeo:`, `crmsci:`, `bf:` BIBFRAME, `prov:` PROV-O, `oa:` Web Annotation, `skos:`,
`dcterms:`, `schema:`, `geo:` GeoSPARQL, `rs:` RightsStatements.org, `cc:` Creative Commons, `fichero:`
(`https://fichero.app/ns#`, which exists) for what no vocabulary has. The classes and predicates that ship today
stay beside the new ones, so a query that works now keeps working.

| Record | RDF | Notes |
|---|---|---|
| Entity | an address of its own; `rdfs:label` the preferred form; every form `crm:P1_is_identified_by` a `crm:E41_Appellation` with its language | today: `rdfs:label` and a schema.org class |
| Kind: person | `crm:E21_Person` (and `foaf:Person`, `schema:Person`, as today) | |
| Kind: place | `crm:E53_Place` (and `schema:Place`) | |
| Kind: organisation | `crm:E74_Group` (and `schema:Organization`) | a lineage or a household is a group with a category |
| Kind: event | `crm:E5_Event`, or the narrower class its kind of event maps to (below) | |
| Kind: document | `crm:E31_Document` | a writing the sources speak of, not a page of the project |
| Kind: object | `crm:E22_Human-Made_Object` | |
| Kind: building | `crm:E22_Human-Made_Object` with `crm:P2_has_type` the Getty AAT concept for the building type | CIDOC-CRM has no class for a building |
| Kind: land | `crm:E27_Site`, with a `crm:E53_Place` for where it is | |
| Kind: image | `crm:E22_Human-Made_Object` that `crm:P65_shows_visual_item` a `crm:E36_Visual_Item` | |
| Kind: nature | `crm:E20_Biological_Object` (an animal, a plant), `crm:E26_Physical_Feature` (a river, a hill), `crm:E5_Event` (a storm, a flood); chosen by category | |
| Kind: spiritual being | `fichero:SpiritualBeing`, a subclass of `crm:E77_Persistent_Item` | CIDOC-CRM has no class for a saint or a spirit; see "Problems", 9 |
| No kind | `crm:E1_CRM_Entity`, typed by the sources' word | |
| Hybrid | one address with one `rdf:type` per kind | |
| Whose a kind is | the typing statement carries `prov:wasAttributedTo` (the person, or the named method) | a proposed kind is not exported |
| Category tree | a `skos:ConceptScheme` per tree; a category a `skos:Concept`; nesting `skos:broader`; a match to the Getty AAT `skos:exactMatch` or `skos:closeMatch` | |
| Membership in a category | `crm:P2_has_type` the category; for a category about a person, the statement says whose it is (`prov:wasAttributedTo` the source or the researcher) | only accepted memberships |
| The sources' own word | a `skos:Concept` in the scheme "the sources' words", `skos:prefLabel` as written with its language; tied to the entity inside the statement that uses it (`fichero:sourcesWord` on the statement) | never merged with the historian's category |
| Card field (attribute) | a property in the project's own namespace, declared with `rdfs:label` and, where one fits, `rdfs:subPropertyOf` a standard one: a measure `crm:P43_has_dimension` (`crm:E54_Dimension`, value and unit), a material `crm:P45_consists_of`, a title `dcterms:title` | a value's source is its statement |
| Mention | an `oa:Annotation`, motivation `oa:identifying`: target the segment (the IIIF canvas and its region, a stretch of a recording, a point on a model), body the entity | |
| Statement | as today an `rdf:Statement` (subject, predicate, object) with `fichero:sourceDocument`, `fichero:sourcePageLabel`, `fichero:sourceExcerpt`; added: `rdf:type crm:E13_Attribute_Assignment`, `prov:wasDerivedFrom` the segment, `prov:wasAttributedTo` who or what made it, `prov:wasGeneratedBy` the run | |
| A statement's date and place | on the statement: `crm:P4_has_time-span` a `crm:E52_Time-Span` (`crm:P82a_begin_of_the_begin`, `crm:P82b_end_of_the_end`, and the date as written in EDTF); `crm:P7_took_place_at` | qualifiers, never nodes (`kg.qualifier.qualifiers-are-not-edges`) |
| How sure, and its state | `fichero:confidence`, `fichero:curationState`, `fichero:epistemicStatus` (as today) | no standard vocabulary carries these |
| Role in a statement | the predicate for that role in the event's class (below); the source's own word for the role as a typed `crm:P2_has_type` on the participation | |
| Agent that is not a person | exported as the source's proposition (the statement), never as `crm:P14_carried_out_by` | "Problems", 9 |
| Relation between entities | a statement whose predicate is the project's relation type, a property in the project's namespace with `owl:inverseOf` its inverse; kinship also as the matching `schema:` property | |
| An event and the statement that states it | the event `fichero:statedBy` each statement it rests on, so every event opens its page | |
| Event: birth, death | `crm:E67_Birth`, `crm:E69_Death` | |
| Event: sale, gift, bequest (owner changes) | `crm:E8_Acquisition`: `crm:P24_transferred_title_of` the thing, `crm:P23_transferred_title_from`, `crm:P22_transferred_title_to`; a price as `la:Payment` with a `crm:E97_Monetary_Amount` | Linked Art's shape |
| Event: pawn, loan, deposit, return (keeper changes) | `crm:E10_Transfer_of_Custody`: `crm:P30_transferred_custody_of`, `crm:P28_custody_surrendered_by`, `crm:P29_custody_received_by` | |
| Event: move (place changes) | `crm:E9_Move`: `crm:P25_moved`, `crm:P27_moved_from`, `crm:P26_moved_to` | |
| Event: theft, confiscation, loss, finding | `crm:E8_Acquisition` or `crm:E10_Transfer_of_Custody` typed with `crm:P2_has_type`; a loss with no receiver as `crm:E6_Destruction` only when the source says destroyed | |
| Event: valuation, inventory | `crm:E13_Attribute_Assignment` assigning a `crm:E97_Monetary_Amount`; it names the holder and changes nothing | an attestation |
| Event: made, altered, destroyed; founded, dissolved | `crm:E12_Production`, `crm:E11_Modification`, `crm:E6_Destruction`; `crm:E66_Formation`, `crm:E68_Dissolution` | |
| The provenance chain | a Linked Art provenance activity (`crm:E7_Activity` typed with the AAT concept for provenance) per passage, its parts the events above, in order; a **gap** is `fichero:ProvenanceGap` (`fichero:gapInChainOf` the thing, `fichero:afterHolder`, `fichero:beforeHolder`) with the time-span between the two holders; a **fork** is both events, each with its source | no vocabulary names a gap |
| Place: geometry over time | `geo:hasGeometry` a geometry with `geo:asWKT`, each with its time-span and its source; `crm:P89_falls_within` a parent | also Linked Places Format, as built |
| Place: names over time | appellations with a time-span | |
| Authority link | confirmed: `skos:exactMatch` the authority's canonical address (the table in `knowledge/authorities.py`); `owl:sameAs` as written today is kept until question 12 is ruled | proposed links are not exported |
| A value from an authority | a statement with `prov:wasDerivedFrom` the authority's address, `prov:generatedAtTime` the fetch, in the imported layer | |
| Track, journey | a `crm:E7_Activity` typed journey whose parts are the moves and stops in order | |
| Georeferenced map | the IIIF georeference annotation (`source.geo.iiif-georef-out`); a place drawn on it, an `oa:Annotation` on the canvas region | |
| Source (a page, a recording, a map, a model) | as `../export/open-standards-profile.md` writes it: a IIIF canvas, `dcterms:` catalogue fields | |
| 3D model | `schema:3DModel`, `crm:E73_Information_Object`, `crm:P138_represents` the thing | |
| Find, context, finding, stratigraphic relation | `crm:E22_Human-Made_Object` or `crm:E20_Biological_Object`; `crmarchaeo:A8_Stratigraphic_Unit`; `crmsci:S19_Encounter_Event`; `crmarchaeo:AP11_has_physical_relation`, `crmarchaeo:AP13_has_stratigraphic_relation` | |
| Work, edition, copy | `bf:Work`, `bf:Instance`, `bf:Item`; the copy also `crm:E22_Human-Made_Object` | |
| Rights statement | `dcterms:rights` one of the twelve RightsStatements.org addresses; a licence `dcterms:license` a Creative Commons address | |
| Rights holder, custodian | `dcterms:rightsHolder`; the keeper `crm:P50_has_current_keeper`; the owner `crm:P52_has_current_owner` | |
| Community label | `fichero:communityLabel` a node with the label's address at the Local Contexts Hub, its name, the community's own text unchanged, and the community (`dcterms:publisher`) | Local Contexts publishes no RDF vocabulary this spec could verify; to be checked before approval (question 7) |
| Restriction, consent | `dcterms:accessRights` (open, restricted, or the label's terms); consent as a `prov:Activity` with who, when and what for; neither says who the named readers are | the names of people who may see are never exported |
| Who or what made anything | `prov:wasAttributedTo` a `prov:Person` or a `prov:SoftwareAgent` (provider, model, prompt version); `prov:wasGeneratedBy` a run | `profile.provenance.prov-o-on-everything` |
| Two statements that disagree | `fichero:contradicts` between the two statements (a link a person or a stated rule made), and the fork of a chain | |
| Matching by letters or by meaning; distance | `fichero:textMatch` and `fichero:distanceKm`, answered by Fichero Server's endpoint only, and named as Fichero's own in any query that uses them | not RDF data: query functions |
| What the historian thinks | an interpretation as an `oa:Annotation` with motivation `oa:commenting` on the statement | `kg/hermeneutic-layer.md` |

**Three queries a historian would run** (each ships as an example in the console, `etp.ld.examples-a-historian-would-run`).

Every object given or left to a confraternity between 1700 and 1750, with the page that says so:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?thingLabel ?receiverLabel ?begin ?page ?words WHERE {
  ?event a crm:E8_Acquisition ;
         crm:P24_transferred_title_of ?thing ;
         crm:P22_transferred_title_to ?receiver ;
         crm:P4_has_time-span ?span ;
         fichero:statedBy ?statement .
  ?span crm:P82a_begin_of_the_begin ?begin .
  ?receiver crm:P2_has_type ?category .
  ?category skos:prefLabel "confraternity"@en .
  ?thing rdfs:label ?thingLabel .
  ?receiver rdfs:label ?receiverLabel .
  ?statement fichero:sourcePageLabel ?page ; fichero:sourceExcerpt ?words .
  FILTER (?begin >= "1700-01-01"^^<http://www.w3.org/2001/XMLSchema#date>
       && ?begin <= "1750-12-31"^^<http://www.w3.org/2001/XMLSchema#date>)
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
  ?top skos:prefLabel "altar furniture"@en .
  ?category skos:broader* ?top ; skos:prefLabel ?categoryLabel .
  ?thing crm:P2_has_type ?category ; rdfs:label ?label .
  OPTIONAL {
    ?statement rdf:subject ?thing ; fichero:sourcesWord ?word ; fichero:sourcePageLabel ?page .
    ?word skos:prefLabel ?sourceWord .
  }
} ORDER BY ?categoryLabel ?label
```

Where the record is silent: every gap in a chain of holders longer than twenty years, longest first:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?label ?lastHolderLabel ?from ?to ((YEAR(?to) - YEAR(?from)) AS ?years) WHERE {
  ?gap a fichero:ProvenanceGap ;
       fichero:gapInChainOf ?thing ;
       fichero:afterHolder ?lastHolder ;
       crm:P4_has_time-span ?span .
  ?span crm:P82a_begin_of_the_begin ?from ; crm:P82b_end_of_the_end ?to .
  ?thing rdfs:label ?label .
  ?lastHolder rdfs:label ?lastHolderLabel .
  FILTER ((YEAR(?to) - YEAR(?from)) > 20)
} ORDER BY DESC(?years)
```

A fourth, federated, is asked only when the person turns the outside source on (`etp.ld.federated-query-is-asked-for`):
the places of the project that Wikidata knows, with Wikidata's coordinates beside the project's own.

### One interface for outside sources

Every outside source is reached through **one authority-source interface** with five operations: *search* (a name,
a kind, a place and a period in; ranked candidates out, each with why), *fetch* (one record by its identifier, as
statements), *reconcile* (many names at once, as a job), *endpoint* (its SPARQL address, if it has one, for a
federated query) and *describe* (its name, licence, the kinds it serves, its rate limit, whether it can be kept
offline). The table of authorities that exists (`knowledge/authorities.py`: seven, with canonical addresses and
the entity types each serves) becomes the registry of that interface; the Wikidata service that exists becomes
its first adapter. Everything a source returns is a proposal or a sourced statement in the imported layer; nothing
from outside overwrites what a page says.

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
| kept | VIAF, Library of Congress, Pleiades, GeoNames | people and works; ancient places; modern places | identifiers and addresses in the table (built); kept, after the owner's eight (question 13) |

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
- `etp.ld.sparql-graph-is-kept-not-rebuilt` — **[GAP]** (#7819, #6760) the graph a query runs on is kept and
  brought up to date as names and statements change, by the key the cached network graph uses
  (`kg.graph.cache-is-keyed-by-what-changed`), not built from every row on every query as today; it says its age
  (`kg.graph.derived-stores-say-their-age`), and a query on a project of 500,000 statements starts within the
  time the ratchet holds (`kg.scale.ratchet-at-project-size`). Which store holds it is question 5. *Test:*
  test_sparql_graph_is_cached.py.
- `etp.ld.examples-a-historian-would-run` — **[GAP]** (#7819, #3298) the example queries Fichero Server serves
  include the three above and one per worked example, each with a sentence saying what it answers, each run in a
  test against the fixtures; they join the two examples that exist (`kg.sparql.examples-teach-the-shape`).
  *Test:* test_sparql_examples_run.py.
- `etp.ld.export-profiles` — **[GAP]** (#7819, #4640) Export Knowledge Graph offers, for the project or a
  selection: the graph by the mapping (Turtle, JSON-LD, N-Triples, RDF/XML: the four that exist), **Linked Art**
  JSON-LD per thing (its record, its events, its chain: `things.chain.exported-with-citations`), and **tables**
  (CSV and a workbook: entities with their card columns, statements, events with their roles, chains, places),
  every row with its citation. The schema.org context that ships stays the default for JSON-LD until question 4
  is ruled. The command in the app is `kg.rdf-export-visible` (#4827). *Test:* test_export_profiles.py.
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
- `etp.authority.national-libraries` — **[GAP]** (#7819) BNE, BnF and GND: search and fetch for people,
  organisations and works; a record that names a work feeds `etp.lib.work-edition-copy`. VIAF and the Library of
  Congress, whose identifiers exist, are served by the same adapter shape. *Test:*
  test_authority_national_libraries.py.
- `etp.authority.periods-objects-coins` — **[GAP]** (#7819) PeriodO (a named period with the dates a source gives
  it, offered wherever a date is a period's name), Europeana (objects, with their rights statements carried into
  the rights record as the provider's claim) and Nomisma (mints, denominations, rulers, for the category
  "coins"). *Test:* test_authority_periodo_europeana_nomisma.py.
- `etp.ld.federated-query-is-asked-for` — **[PROPOSED]** (#7819, #5547; question 6) a SPARQL query may ask an
  outside endpoint (`SERVICE`) only when that source is on in Settings, only from the owner's or an editor's
  account, and only after the console has shown which address will be asked and what part of the query goes
  there; a query that would send a living person's name, or anything a rights record restricts, is refused with
  the reason; with every source off, a `SERVICE` clause is refused in words. No line or test covers `SERVICE`
  today. *Use:* "which of my places does Wikidata place elsewhere than my sources do". *Test:*
  test_sparql_federation_is_gated.py.

## Searching the graph

The graph must be easy to search from the search field the app already has, not only from the SPARQL console
(owner, 2026-12-15). Search is owned by `../ui/search.md` (one field, top right; the kinds of search and how they
combine, its section T; the graph scopes, its section D) and `kg/kg-confidence-and-provenance.md` section J
(`kg.search.one-field`, `kg.search.filters-are-the-lens`, `kg.search.what-connects-two-names`). This section adds
what the entity picture needs and goes past what search can answer today. It makes no second field and no second
grammar.

**What exists.** The field is the native toolbar field with two scopes, Ask and Keyword
(`search.native-toolbar-field`, `search.ask-keyword-native-scopes`, both [OK]). A question is turned into a search
on Fichero Server (`search.ask.turns-a-question-into-a-search` [PARTIAL]). `people:`, `places:`,
`organizations:` and `events:` before a name find the pages where it is written
(`search.graph.scopes-read-the-record` [OK]). Fichero Server searches names, statements, notes and annotations
(`GET /api/kg/search`), names and statements by meaning, and the path between two names; the app calls none of
these (`kg.search.one-field` [PARTIAL]). A name or a statement is not yet a row of its own
(`search.name-and-statement-hits-are-their-own-rows` [GAP], #4604). Tokens in the field are designed and not built
(`search.filter.tokens-are-one-grammar` [GAP]). Nothing in search knows a kind beyond the first four, a category,
a card value, a transaction, a chain, a gap or a rights label, and no search shows the query it ran.

**The design: three ways of writing one search.** The scope control of the field gains a third choice. Each is a
way of writing the same search (`../ui/search.md` section T: the kinds are parts of one request), and switching
keeps what was written wherever it can be kept.

| Way | The person writes | What comes back |
|---|---|---|
| **Keyword** | words, with the prefixes that exist | pages, and names, statements, places, things, events and categories **as their own rows**, grouped by kind with a count each |
| **Graph** | tokens in the field, each chosen from what the project holds: a kind, a category (with everything beneath it), a relation and whom it is to, a role, a kind of event, a date range, a place (by name, inside a region, within so many kilometres), a holder, "has a gap", "sources disagree", "at least N", "within N steps" | entities, statements or events as rows, with the columns the tokens name |
| **Ask** | a question in plain language | the search it was turned into, **shown as Graph tokens before it runs** and editable; then the rows, and the answer above them with its pages (`search.ask.answers-with-cited-pages`) |

**Every search has its query.** One function on Fichero Server compiles the typed search request into SPARQL over
the graph of "Data model as RDF". Show Query opens it in the SPARQL console, where it can be edited, saved, rerun
and its results exported; a saved search keeps its tokens and its query. Matching by letters and by meaning is not
something SPARQL can say, so that part of a search compiles to one clause that names Fichero's own text match and
says, in the query's first comment, that another endpoint will not answer it ("Problems", 17).

**Questions search cannot answer today**, which way answers each, and the line that makes it possible:

| A historian asks | Today | Way | Line |
|---|---|---|---|
| Things that passed through more than one owner in a decade | no search knows an owner or a count | Graph: kind object · "at least 2 owners" · within 10 years | `etp.search.counts-and-spans`; needs `things.chain.computed-from-accepted-transactions` |
| People linked to two places 50 km apart in the same year | no distance, no "same year" | Graph: kind person · two places · "at least 50 km apart" · same year | `etp.search.near-and-far` |
| Statements where sources disagree | a contradiction route exists, with no screen (`ContradictionTriageSheet`, not mounted) | Graph: "sources disagree", narrowed by kind, date or entity | `etp.search.sources-disagree` |
| Everyone within two steps of a person through membership of a confraternity | the neighbourhood walk is by any link, with no type | Graph: from a name · relation "member of" · within 2 steps | `etp.search.within-steps-by-relation`; `kg.query.walks-are-bounded` |
| Things with gaps in their chain of holders | no chain | Graph: kind object · "has a gap" · longer than N years | `etp.search.gaps-in-chains` |
| Every object given to a confraternity between 1700 and 1750, with the page | none | Graph: event "given" · receiver in category "confraternity" · 1700 to 1750 | `etp.search.graph-is-written-with-tokens` |
| All altar furniture, in the sources' own words | none | Keyword in a category, or Graph: category "altar furniture" and beneath | `etp.search.keyword-rows-for-every-kind`, `etp.search.graph-is-written-with-tokens` |
| What connects these two people | a route, no door | Graph: two names · "what connects" | `kg.search.what-connects-two-names` (#5551) |
| Facts of a life that rest on one witness | a route, no screen | Graph: an entity · "backed by one source" | `etp.screen.fact-cross-check`, `etp.search.counts-and-spans` |
| Which finds came from layers below the floor of 1650 | none | Graph: kind object · context "below" a named context | `etp.search.within-steps-by-relation`, `etp.arch.stratigraphy-is-relations` |
| What may I publish about this family | none | Graph: an entity or a category · rights "may be published" | `etp.search.graph-is-written-with-tokens`, `etp.rights.one-gate-for-everything-that-leaves` |
| Which women appear as owners of land before 1700 | prefixes find pages, not owners | Ask, shown as: kind person · your category "women" · role owner · thing of kind land · before 1700 | `etp.search.ask-shows-its-search-first` |

### Behaviours: searching the graph

- `etp.search.three-ways-of-writing-one-search` — **[GAP]** (#7819, #7207) the field's scope control offers Ask,
  Keyword and Graph; the first two exist (`search.ask-keyword-native-scopes`). All three produce the one typed
  request of `search.kinds.one-request-carries-every-kind`; switching from Ask or Keyword to Graph shows the
  current search as tokens, and switching back keeps the tokens as narrowings beside the words. The choice is
  kept per window. Menu: Find › Search as Question, as Keywords, as Graph Query, each with a key. a11y:
  `search.scope.ask`, `search.scope.keyword`, `search.scope.graph`. *Use:* a historian starts with a word, narrows
  with a token, and never has to learn a query language to do it. *Test:* SearchScopesTests.swift.
- `etp.search.keyword-rows-for-every-kind` — **[GAP]** (#7819, #4604) a keyword search returns, beside pages, a row
  for each matching entity of any kind (a person, a place, a thing, an organisation, an event, a spiritual being,
  one known only by the sources' word), each matching statement, each matching category and each matching card
  value, grouped by kind with a count that narrows when clicked (`search.kinds.facets-count-the-whole-result`); a
  name matches by any form, by the sources' own word for it and by an authority's other names
  (`kg.search.one-field`); every row opens what it names and lists its sources
  (`search.kg.a-hit-lists-every-source`). It extends `search.name-and-statement-hits-are-their-own-rows`, which
  covers names and statements, to every kind, and is met through the one mixed route that line asks for. *Use:*
  typing "blandón" finds the candlesticks, not only the pages. *Test:* test_search_rows_for_every_kind.py,
  SearchEntityRowsTests.swift.
- `etp.search.graph-is-written-with-tokens` — **[GAP]** (#7819, #7207) in Graph, the field holds tokens in the one
  grammar (`search.filter.tokens-are-one-grammar`), each picked from a menu of what the project holds so nothing
  has to be spelled: kind; category, with "and beneath" on by default; relation with its other end; role; kind of
  event with its roles (from, to, the thing, the place); date as a range or a period's name; place by name, inside
  a region, or within a distance; holder; the sources' word; rights and sensitivity; who or what made it; how
  sure. Tokens of different words must all hold and the same word twice means either
  (`search.filter.combined-and-removable`); the field says in a line beneath what it understood
  (`search.syntax.the-field-says-what-it-understood`); an unknown token is refused in words
  (`search.filter.unknown-key-is-refused`). a11y: `search.token.<key>`, `search.token.menu`. *Test:*
  test_graph_search_tokens.py, GraphSearchTokensTests.swift.
- `etp.search.ask-shows-its-search-first` — **[GAP]** (#7819, #7207) in Ask, a question is turned into Graph tokens
  and words by the model the project chose (`search.ask.uses-the-chosen-text-model`), and the result is shown in
  the field **before anything runs**, with Run and Edit; the model invents no token that is not in the project's
  lists (`search.ask.invents-no-filter`), and what it could not express is said in a line ("not searched: 'poor
  families', which is not one of your categories"). A question is sent to a model only as the project's rights
  allow (`source.rights.model-use`); the answer above the rows cites its pages
  (`search.ask.answers-with-cited-pages`). Built: the question is turned into words and scopes and run at once.
  *Use:* the historian sees what was asked on their behalf and can correct it, which a silent rewrite never
  allows. *Test:* test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift.
- `etp.search.compiles-to-sparql-by-one-function` — **[GAP]** (#7819, #3298) one function on Fichero Server turns a
  typed search request into a SPARQL query over the mapped graph, and one read returns it for any search; a test
  runs every token alone and in pairs both ways (through search, and as the compiled query on the endpoint) and
  the rows are the same. The text-matching part compiles to a clause Fichero Server's endpoint answers
  (`fichero:textMatch`), named as Fichero's own in the query's first comment. *RDF:* this line is what makes
  every search exportable as a query. *Test:* test_search_compiles_to_sparql.py.
- `etp.search.every-search-opens-saves-reruns-and-exports` — **[GAP]** (#7819, #3298, #4114) any search has Show
  Query (the compiled SPARQL, opened in the console, editable there), Save (a smart folder that keeps the tokens,
  the question if there was one and the query: `search.saved.each-kind-its-own-field`,
  `kg.sparql.queries-are-kept`), Run Again, and Export Results (CSV, a workbook, JSON, and the query as a file),
  through the one gate for what leaves. A query edited in the console that no longer matches tokens is kept as a
  query and says so. a11y: `search.show-query`, `search.export-results`. *Test:* SearchShowQueryTests.swift,
  test_search_export_results.py.
- `etp.search.results-are-rows-that-open` — **[GAP]** (#7819, #3298) the result of a Graph or Ask search is rows in
  the Items list like any other (`search.results-render-as-library-nodes`), with the columns the tokens name
  (the thing, the receiver, the date, the page), each cell opening what it names
  (`kg.sparql.results-open-what-they-name`); the same result can be shown on the map and along time by the views
  that take any set (`explore.place.map-of-any-set`). Empty says which token held nothing. *Test:*
  GraphSearchResultsTests.swift.
- `etp.search.counts-and-spans` — **[GAP]** (#7819) a Graph search can count and bound: "at least N" or "at most
  N" of a role or a relation (owners, sources, places, mentions), optionally "within N years" of each other or
  "in the same year". *Use:* things that changed hands more than once in a decade; facts with one witness.
  *RDF:* compiles to a grouped query with a `HAVING` clause. *Test:* test_search_counts_and_spans.py.
- `etp.search.gaps-in-chains` — **[GAP]** (#7819) "has a gap" finds things whose chain of holders has a gap,
  optionally longer than N years or inside a date range, and each row gives the holders on either side and the
  years; "no chain" finds things with no transaction at all. A gap drawn on a life page has Search for This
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

The same search through MCP and the command line is `search.doors.same-result-through-every-door`'s; a search is
filtered for the caller as every read is (`search.acl.every-search-route-filters`).

## Rights and permissions of cultural property

**Prior art.** RightsStatements.org (twelve statements about the copyright status of a digital object, each an
address: in copyright, no copyright, and the unclear cases between). Creative Commons licences and the public
domain marks. The CARE principles for Indigenous data governance (collective benefit, authority to control,
responsibility, ethics), beside FAIR. Local Contexts: the Traditional Knowledge and Biocultural labels a community
applies to its own material, and the notices an institution places while that conversation has not happened; the
labels are the community's, administered through the Local Contexts Hub. Museum practice for sacred, secret and
sensitive material, and for human remains: restricted by default, shown by decision. We adopt all of these as
published, and invent no label.

**What exists.** `../source/rights-and-access.md` owns the rights and consent record and its enforcement, and its
engine half is built: a record on a project, a source or a segment, with holders, consent, conditions, open
labels, a restriction that names who may see, and model use; passed down and only tightened; enforced by the one
permission check, so an entity or a statement resting only on a page a caller may not read is hidden from them and
counted as withheld (`source.rights.one-check`, `source.rights.record`, `source.rights.tighten-only`,
`source.rights.claims-with-only-denied-evidence-are-hidden`). The export gate is designed once, in the record
stream (`source.rights.exports-leave-out`, `profile.private-never-leaves`), and living people are held back
(`people.privacy.*`, `site.living-withheld`). No screen shows or sets any of it.

**What is missing for cultural property**, and what this section adds: a record on a **thing** (an entity), not
only on the page that pictures it; a rule for a **statement**; the shared **vocabularies** (a rights statement, a
licence, a community label) as typed values rather than free labels; **sensitivity** as something a person sets
and a published page respects; one **gate** that the export, the published site, the SPARQL endpoint and the API
all pass through; and an **audit** of what left.

- `etp.rights.on-an-entity` — **[GAP]** (#7819, #4953) a rights record can be attached to an entity, with the same
  fields and the same audited, undoable actions as on a source (`rights.set`, `rights.withdraw`); it covers the
  entity's record, card, life and every picture or model linked as the thing itself; it passes down to the
  entity's parts and only tightens. Built for a library, a source and a segment only. *Use:* a sacred object is
  restricted as a thing, wherever it is mentioned, not page by page. *RDF:* the rights rows of the mapping, on
  the entity's address. *Test:* test_rights_on_an_entity.py.
- `etp.rights.a-statement-follows-its-evidence-and-its-entities` — **[GAP]** (#7819, #5182) a statement may leave
  (an export, a site, a query's answer) only if every source it rests on may, and every entity it names may; it
  may also carry a record of its own that tightens further. The first half is built for reads
  (`source.rights.claims-with-only-denied-evidence-are-hidden`); the entity half and a record on a statement are
  not. *Test:* test_statement_rights_are_derived.py.
- `etp.rights.statements-and-licences-from-the-vocabularies` — **[GAP]** (#7819) a rights record has two typed
  fields beside its free conditions: a **rights statement** chosen from the twelve of RightsStatements.org, and a
  **licence** chosen from the Creative Commons licences and public-domain marks, each stored as its address and
  shown by its own name and icon; an imported value (a IIIF manifest's rights, a Europeana record's) fills them
  as the provider's claim, marked as theirs. A value outside the lists is kept as text and is not a rights
  statement. *Use:* a reader of the export knows what they may do, in terms their repository already uses.
  *Test:* test_rights_vocabularies.py.
- `etp.rights.community-labels-are-carried-never-invented` — **[GAP]** (#7819, #4953) a Traditional Knowledge or
  Biocultural label, or a notice, is attached by its address at the Local Contexts Hub and shown with the
  community's own name, text and icon, unchanged, wherever the item is shown, exported or published; Fichero
  offers no way to compose one, and a project's own labels are kept apart and named as the project's
  (`source.rights.record`'s open labels). A label with no address says it has not been confirmed with the Hub.
  *Use:* a community's terms travel with its material. *Test:* test_community_labels_are_carried.py.
- `etp.rights.sensitivity-is-set-by-a-person` — **[GAP]** (#7819) an item (a source, a segment, an entity, a
  statement) can be marked sensitive with a reason from a short list a project may extend (sacred or ceremonial;
  secret; human remains; a living or recently dead person; a location to be protected; at the community's
  request) and, optionally, who decided and when; a mark restricts as a rights record does and adds what to show
  in its place (nothing; that something is withheld; a description without its image; a place blurred to a
  region). No model sets or proposes one. *Use:* a find spot of a burial is published as "this valley", not as a
  point. *Test:* test_sensitivity_marks.py.
- `etp.rights.sensitive-kinds-ask-first` — **[PROPOSED]** (#7819; question 8) a project can turn on "ask before
  showing" for whole kinds and categories (spiritual beings, images, human remains, a category the historian
  names): entities in them are left out of every export and published page until a person has reviewed each, and
  the export's report lists how many wait. Off by default.
- `etp.rights.one-gate-for-everything-that-leaves` — **[GAP]** (#7819, #4953) one function decides what may leave,
  for one caller and one purpose (read, export, publish, train, send to a model): it is the exporter's one filter
  (`source.format.rights-filtered-once`, `source.rights.exports-leave-out`), and the same function answers the
  SPARQL endpoint, the RDF and Linked Art exports, the table exports, the IIIF routes, the published site and a
  federated query. Publishing is stricter than exporting: it leaves out everything restricted, sensitive or
  unreviewed whoever asks. A new way out that does not call it fails a guard, as a new knowledge route does today
  (`test_a_new_knowledge_route_must_filter_its_rows_or_refuse_a_caller_with_a_deny`). *Test:*
  test_one_gate_for_what_leaves.py.
- `etp.rights.every-release-is-audited` — **[PROPOSED]** (#7819; question 3) every export and every publish writes
  one audit row: who, when, the scope asked for, the format, where it went (a folder, a remote), how many items
  left and how many were withheld under each reason; it holds no content. A deliberate inclusion of restricted
  material is its own audited act (`source.rights.exports-leave-out`). This reverses, for exports, the ruling of
  2026-09-19 that Fichero keeps no list of what was exported ("Problems", 5). *Use:* when consent is withdrawn,
  the historian can see where the material went. *Test:* test_release_audit.py.
- `etp.rights.seen-and-set-in-the-app` — **[GAP]** (#7819, #4953) the Inspector has a Rights section for a source,
  a segment, an entity and a statement: the effective record (what applies here and from where above it came),
  the rights statement, the licence, the labels with their icons, the holder, consent, sensitivity, and who may
  see; owners and editors set and withdraw them there and from Knowledge › Rights…; a restricted item says it is
  restricted and why wherever it would appear (`source.rights.restricted-is-said`); the export sheet and the
  publish sheet show, before anything is written, how many items will be withheld under each reason. a11y:
  `inspector.rights`, `inspector.rights.statement`, `inspector.rights.label.<id>`, `export.withheld-report`.
  *Test:* RightsInspectorTests.swift, test_rights_api_refuses.py.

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
| Standing curation rules | 6 routes built | made in bulk, never seen | Settings › Knowledge | `etp.screen.curation-rules-list` |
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
| Rights, labels, sensitivity | record and enforcement built | none | Inspector; export and publish sheets | `etp.rights.seen-and-set-in-the-app` |
| How often each model's names were right | function built, no route | none | Models window | #7758 (`kg/kg-confidence-and-provenance.md`, section K) |
| A 3D model; a find and its context; a library record | not built | none | Preview; entity page; File › Import | `etp.model3d.viewer`, `etp.arch.seen-in-the-app`, `etp.lib.seen-in-the-app` |
| Rebuild the graph; time periods on statements | built | none | Knowledge menu | `search.doors.routes-nobody-calls-are-wired-or-gone` (#2571); question 17 |

Two tags in `kg/kg-tables.md` are out of date by the audit: `EntitySplitSheet` and `WikidataEnrichmentSheet` are
presented from the Entities table today (`Views/Library/ViewModes/Table/EntitiesLibraryContent.swift`). That
spec's lane corrects them; nothing here re-specifies split or the enrich sheet.

### Behaviours: screens

- `etp.screen.every-capability-has-a-screen` — **[GAP]** (#7820, #7758) every row of the table above has a screen
  a person can reach, and the guard of #7820 (a script #7820 writes, named there)
  holds it: a route under the entity, statement, knowledge-graph, rights and place families is called by Swift
  code a view reaches, or is marked internal, or sits in the shrink-only baseline seeded from the audit. This
  line is met when that baseline has no row from those families. *Test:* the guard's own self-test;
  EntitiesScreensReachabilityTests.swift (each home opens from the app's entry points).
- `etp.screen.written-views-are-mounted` — **[GAP]** (#7819, #4828) the entity views that are written and that
  nothing opens are mounted in their homes or deleted, each by a decision recorded on #4828: `EntityDetailView`
  with `EntityNotesSection` and `EntitySourceGroupsView` (the entity page, in the Reader), `EntityKindChartView`
  (a summary above the Entities table grouped by kind), `EntityDigestView`, `EntityKindBlock`. A view that is
  mounted reads through the generated client. *Test:* EntitiesScreensReachabilityTests.swift.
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
  exist (`routes/kg/curation_rules.py`). *Use:* a rule made by mistake six months ago can be found and removed.
  *Test:* CurationRulesListTests.swift.
- `etp.screen.entity-browsing-aids` — **[GAP]** (#7819, #5032) the Entities table has a Mentions column that
  sorts (the most-named first), and the Inspector of an entity lists the documents it is in and what it is named
  beside, each opening; the routes exist (`GET /api/entities/top`, `/{id}/documents`, `/{id}/co-occurrence`).
  *Test:* EntityBrowsingAidsTests.swift.
- `etp.screen.whole-project-graph` — **[PROPOSED]** (#7819, #5551; question 17) the graph view has a scope of "the
  whole project", opening the page that exists (`GET /view/kg/global`, whose address
  `DocumentKGWebPane+Route.swift` already builds), with the kinds control and the limits of
  `kg.query.walks-are-bounded`; or the page is removed.

## Problems in the current plan

Each is a contradiction or a gap found while putting the specs together, with why it matters and the fix this spec
takes or asks about. Each is a question at the end.

1. **Three statements of when the knowledge graph is built.** `roadmap.yaml`'s phase list put every knowledge
   milestone after 1.0; its own summary of 1.0 said the knowledge graph ships as a Beta in 1.0; #7819 rules it is
   worked on now, for Alpha. *Fix taken:* `roadmap.yaml` has a phase `knowledge` beside the Alpha phases, and
   `build-order.md` says tier 6 is worked beside tiers 1 to 5 (question 1 asks how many lanes).
2. **One list of kinds is built by four steps in four specs.** `kg/people-and-lives.md` Step 1.2 (#7002) builds
   the closed list with five kinds; its Step 6.1 (not filed) adds the other six and makes kind a set;
   `../source/structured-data.md` Step 2.1 adds things and works as kinds; `kg/ontological-layer.md` Step 1.1
   (#7377) serves the lists. Whichever lands first decides the shape, and a five-kind list would be built and
   rebuilt. *Fix proposed:* the build order below does the list of eleven as a set once, first (question 2).
3. **"No project adds a kind" against what is built and what a newer spec says.** The engine lets a project add
   an entity type (`LibraryEntityType`), the Find Names step uses it, and `../source/processing-model.md` Step 3.2
   says the kinds of names are the project's entity types. `kg/ontological-layer.md` says the closed list is the
   app's and the project's types are categories. *Fix proposed:* the project's types become top-level categories
   in its trees; the Find Names step offers kinds and categories (question 2).
4. **A thing has no rights of its own.** A rights record attaches to a project, a source or a segment. A sacred
   object named on an unrestricted page cannot be restricted, and its card, life and chain would be exported.
   *Fix taken:* `etp.rights.on-an-entity`, `etp.rights.a-statement-follows-its-evidence-and-its-entities`.
5. **"Fichero keeps no list of what was exported" against "audited".** The ruling of 2026-09-19 says no list is
   kept; the owner now asks that export and publishing be audited, and withdrawal of consent is not workable
   without knowing where material went. *Fix proposed:* an audit row per release, with counts and no content
   (`etp.rights.every-release-is-audited`; question 3).
6. **"Everything speaks SPARQL" against a graph rebuilt on every query.** The query route builds the whole RDF
   graph from every name and statement each time it is asked. Building the cached network graph the same way was measured at 20 seconds and
   8.5 GB for 500,000 statements (#6760). A richer graph makes this worse. *Fix taken:*
   `etp.ld.sparql-graph-is-kept-not-rebuilt`; which store is question 5.
7. **A federated query sends the project's words to someone else's server.** That meets three rulings: a person's
   record never leaves unasked, a viewer may not use the network, and outside look-ups are the owner's switch.
   Nothing covers `SERVICE` today, and the query library the engine uses may follow one. *Fix proposed:*
   `etp.ld.federated-query-is-asked-for` (question 6), and a test that a `SERVICE` clause is refused until then.
8. **The owner's order of outside sources leaves out four that are built.** VIAF, the Library of Congress,
   Pleiades and GeoNames have identifiers and addresses in the engine and are not in the order of 2026-12-15.
   *Fix taken:* kept, after the eight (question 13).
9. **CIDOC-CRM cannot say that a statue, a river or a saint acted.** Its "carried out by" needs a human actor or
   a group, and it has no class for a spiritual being. Fichero's rule is that such agency is recorded as the
   source states it and never asserted. *Fix taken:* the export writes the source's proposition (the statement),
   not an activity carried out by the image, and types a spiritual being with a class of Fichero's own under the
   most general CIDOC-CRM class. A reader of the export sees what the source said and who said it, which is the
   honest form (question 11 confirms).
10. **An authority link is written as `owl:sameAs`.** That is the strongest claim RDF has (everything true of one
    is true of the other), while two specs say a gazetteer link is a claim and a geocoder's hit is not an
    identity. *Fix proposed:* `skos:exactMatch` for a confirmed link, nothing for a proposed one (question 12).
11. **A source can be a thing, and nothing says so.** A scanned book is a source (pages) and a thing (a copy with
    a life); a 3D model is a source and pictures a thing; a document has a custody list of its own
    (`Document.provenance_chain`) that is not a chain. `kg/things-and-their-lives.md` asks this as its first open
    question. *Fix proposed:* `etp.life.a-source-can-be-the-thing` (question 9).
12. **"Any kind beneath `thing`".** `things.record.mentions-add-up-to-a-thing` speaks of kinds beneath `thing`;
    the closed list has no kind called thing. *Fix proposed:* read it as "any kind but person"; the child spec's
    wording is corrected when the owner agrees (question 2).
13. **Human remains.** The ruling of 2026-12-09 makes a body kept as a relic two records, the person and the
    thing, joined by a link. Archaeological data brings burials, where the find is a person's remains. The
    ruling holds, and it needs a default: such finds are sensitive until a person says otherwise (question 8).
14. **Two lists nobody specified.** Statement kinds and certainty levels have eight routes, no spec line and no
    screen. *Fix taken:* `etp.screen.statement-kinds-and-certainty`.
15. **The order of milestones against the dependencies of steps.** `build-order.md` puts `ontological-layer` and
    `things-and-their-lives` after `people-and-lives` as whole milestones, while their steps interleave (a thing
    needs people Steps 1.1, 1.3 and 6.1, not the stitch bench). Worked milestone by milestone, things would wait
    for all of people. *Fix taken:* the Alpha order below is by step, across the child specs.

16. **"Graph is a part of every search" against "a mode the person switches to".** `../ui/search.md` section T
    (2026-12-03) rules that keyword, segment, graph and metadata are parts of one search, and that Ask is a way of
    writing it, not a fifth filter. The direction of 2026-12-15 asks for modes: Ask, Keyword, Graph. Read as three
    separate searches these would give three result lists and three saved forms. *Fix taken:* Graph is a third
    way of writing the same one search, as Ask is; all three make one typed request (question 20).
17. **"Every mode compiles to SPARQL" against matching by meaning.** A keyword search ranks pages by letters and
    by vectors, which SPARQL cannot express, and a distance between two places needs a function the query library
    does not have. *Fix taken:* those parts compile to two functions of Fichero's own, named as such in the query;
    the query runs on Fichero Server's endpoint and says it will not run elsewhere (question 21).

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
| `../ui/search.md` | kept; not a child | owns the search field, its kinds and its tokens; this spec adds the rows, tokens and questions the entity picture needs |
| `../source/source-model.md`, `../source/iiif.md`, `../source/catalogue-export.md` | kept; not children | this spec uses them (a source kind, IIIF, the workbook) and changes nothing in them |
| `../source/rights-and-access.md` | kept as a child | owns the rights record and its enforcement, built on the engine side; this spec adds entities, statements, the vocabularies, sensitivity, the one gate and the screens |
| `../export/open-standards-profile.md`, `../export/public-site.md`, `../export/exporter.md` | kept; not children | own the bundle, the site and the record stream; this spec's exports are layers of that bundle |

### Where each old line went

Every line of the folded spec, and every removal. "Same id" means the line is in this file under the id it had.

| Old line (`kg/project-gazetteer-and-names.md`) | Now | Note |
|---|---|---|
| `gazetteer.one-per-project` | same id, "Places" | adds: it is a view of the Entities table, never a second list |
| `names.one-per-project` | same id, "Places" | unchanged |
| `names.preferred-form-rule` | same id, "Places" | unchanged |
| `gazetteer.links-proposed-confirmed` | same id, "Places" | kept; says which built lines of `../source/maps-and-georeference.md` it rests on |
| `gazetteer.enrichment-kept-apart` | same id, "Places" | kept; says the layer is `kg.enrich.imported-vs-extracted-layers` |
| `names.merge-is-a-proposal` | same id, "Places" | kept; says the machinery is `people.record.*` |
| `gazetteer.quality-shown` | same id, "Places" | unchanged |
| `gazetteer.export` | same id, "Places" | kept; says Linked Places out is built on the engine side |
| its Intent, "An entry", the preferred form, links, enrichment, merges, quality | "Places", the paragraph "An entry" | moved whole |
| its Prior art (World Historical Gazetteer and Linked Places, Pleiades, Getty TGN, GeoNames, Wikidata, authority files for people, record linkage practice) | "Linked data", prior art and the table of sources | moved; nothing lost |
| its open question 1 (which authorities by default; ruled by the manager 2026-11-30) | question 13 | carried, with the owner's order of 2026-12-15 |
| its open question 2 (links proposed as a recipe step, throttled; ruled by the manager) | question 18 | carried as ruled |
| its open question 3 (the living withheld on a public site; ruled by the manager) | question 18 | carried as ruled; `site.living-withheld` |
| **Removed as duplicates** | none | no line of any spec was removed |
| **Removed as obsolete** | none | what looked superseded is a question below |

Lines of child specs are not in this table because none moved: each is where it was, under its id.

## Build order

Rules for every step, here and in the children: engine before app, and the app half in the same step or the next;
each step ships alone, with its tests red then green; **at most 40 files and 2,500 lines changed**, so a step that
would be larger is split before it starts; no step deletes or weakens a test; a step that adds a route adds its
screen or names the step that does (#7820).

### The Alpha order, by step, across the child specs (#7819)

This is the order the builder takes for Alpha. Steps owned by a child keep their issue and are built from the
child's text; steps of this spec are marked "here". It starts from what is built (one type per entity, the
Entities table, merge and split, the SPARQL console, the rights record).

| # | Step | Owner | What a historian gets |
|---:|---|---|---|
| 1 | An entity is its mentions; unnamed ones are kept | `kg/people-and-lives.md` Step 1.1 (#7001) | the record every life stands on |
| 2 | The closed list of kinds, all eleven, as a set on an entity; kinds of event | `kg/people-and-lives.md` Step 1.2 (#7002) with the kinds half of Step 6.1 (question 2) | a chalice, a river and a saint are no longer "Other" |
| 3 | The lists as one answer; hybrids; an entity known by the sources' word; concept, citation and other folded | `kg/ontological-layer.md` Step 1.1 (#7377) | a devotional image is one record with two kinds |
| 4 | Kinds on the entity, in whose words; Change Kind with undo | `kg/ontological-layer.md` Step 1.3 (#7379) | the first screen of the taxonomy |
| 5 | An entity carries a card through the one resolver | `../source/structured-data.md` Step 2.1 | fields on a thing |
| 6 | Category trees; a person is never under a thing | `../source/structured-data.md` Step 2.2 | textiles › clothes; altar furniture › candlesticks |
| 7 | Types and category trees edited in the Entities table; statement kinds and certainty levels | `kg/ontological-layer.md` Step 1.4 (#7380); Step 1.1 here | the historian's own taxonomy, edited where it is used |
| 8 | The card in the Inspector and at the head of the life page; the category browser | `../source/structured-data.md` Step 4.1 | the card seen and edited |
| 9 | The kinds, categories and cards in the SPARQL graph; the mapping table | Steps 2.1 and 2.2 here | the taxonomy can be asked and exported |
| 10 | Names, things, places and statements as their own rows in a keyword search | Step 9.1 here; `kg/kg-rendering.md` Step 1.5 (#4604) | typing "blandón" finds the candlesticks |
| 11 | The search compiles to SPARQL; Graph in the field, written with tokens; Show Query | Steps 9.2 to 9.4 here | "altar furniture and beneath" without learning a query language |
| 12 | A link is a proposal with reasons; the review pairs seen | `kg/people-and-lives.md` Step 1.3 (#7003), Step 3.2 (#7012) | "are these two the same" has a screen |
| 13 | A thing is its mentions; same-thing reasons | `kg/things-and-their-lives.md` Step 1.1 (#7381) | the candlestick's three mentions joined |
| 14 | Transactions as events with roles; the kinds seeded | `../source/structured-data.md` Step 2.3; `kg/things-and-their-lives.md` Step 1.2 (#7382) | sale, gift, bequest, pawn, move |
| 15 | The chain as data, then on the life page | `kg/things-and-their-lives.md` Steps 2.1, 2.2 (#7383, #7384) | who held it, with the gaps |
| 16 | One life for every kind: page, band, relations, chain | `kg/ontological-layer.md` Step 1.2 (#7378); `kg/people-and-lives.md` Steps 2.1, 2.2 (#7007, #7008) | the life of a house or a saint |
| 17 | The written entity views mounted; suggestions, review queues, aliases, the authority sheet | Step 1.2 here; `kg/kg-predictions.md` Step 2.1 (#7369); #4828 | what is built is seen |
| 18 | Rights on an entity and a statement; the Rights section | Steps 3.1 and 3.4 here | a sacred object restricted as a thing |
| 19 | Lives and chains in the graph; the example queries; the conformance test | Steps 2.3 to 2.5 here | "every object given to a confraternity between 1700 and 1750" |
| 20 | The track of an entity on either map; the gazetteer and name list as views | Steps 4.1 to 4.3 here; `../source/maps-and-georeference.md` Step 5.2 | where the image was, and which page says so |
| 21 | Ask shows its search before it runs; gaps, counts and disagreements as searches | Steps 9.5 to 9.7 here | "things with gaps in their chain", asked in the search field |

After Alpha, in this order: the one gate and the release audit (Stage 3), the authority sources in the owner's
order (Stage 5), searching by steps and by distance (Step 9.8), library entries (Stage 6), archaeological data
(Stage 7), 3D models (Stage 8). The stages below are numbered by subject, not by order; this table is the order. The other steps of
the children (the stitch bench, the paragraph, predictions' journey, the concept sheet) follow their own orders
beside these.

### Stage 1 — What is built, seen

#### Step 1.1 — Statement kinds and certainty levels in the Entities table
- Behaviours: `etp.screen.statement-kinds-and-certainty`
- Tests: OntologyTableEditTests.swift
- Size: S

App, on routes that exist. With `kg/ontological-layer.md` Step 1.4.

#### Step 1.2 — The written entity views are mounted or deleted
- Behaviours: `etp.screen.written-views-are-mounted`
- Tests: EntitiesScreensReachabilityTests.swift
- Size: M

App. One decision per view, recorded on #4828.

#### Step 1.3 — The fact cross-check and a statement's links in the Inspector
- Behaviours: `etp.screen.fact-cross-check`, `etp.screen.statement-links`
- Tests: FactCrossCheckTests.swift, StatementLinksInspectorTests.swift
- Size: M

App, on routes that exist.

#### Step 1.4 — Curation rules listed; browsing aids; the whole-project graph decided
- Behaviours: `etp.screen.curation-rules-list`, `etp.screen.entity-browsing-aids`, `etp.screen.whole-project-graph`
- Tests: CurationRulesListTests.swift, EntityBrowsingAidsTests.swift
- Size: M

App. The whole-project graph waits on question 17.

#### Step 1.5 — Every capability has a screen: the guard's baseline for these families is empty
- Behaviours: `etp.screen.every-capability-has-a-screen`
- Tests: EntitiesScreensReachabilityTests.swift
- Depends on: 1.1, 1.2, 1.3, 1.4
- Size: S

Closes last, after the children's screens; the guard itself is #7820's.

### Stage 2 — Linked data, version one

#### Step 2.1 — The mapping as one table; kinds, categories and cards in the graph
- Behaviours: `etp.ld.mapping-is-one-table`, `etp.ld.kinds-categories-and-cards-in-the-graph`
- Tests: test_rdf_mapping_table.py, test_rdf_kinds_categories_cards.py
- Size: M

Fichero Server. After Alpha steps 2, 3 and 6.

#### Step 2.2 — Statements carry their provenance; imported facts say their source
- Behaviours: `etp.ld.statements-carry-their-provenance`, `etp.ld.import-says-where-it-came-from`
- Tests: test_rdf_statement_provenance.py, test_imported_facts_say_their_source.py
- Depends on: 2.1
- Size: M

#### Step 2.3 — Lives, chains and tracks in the graph
- Behaviours: `etp.ld.lives-in-the-graph`
- Tests: test_rdf_lives.py
- Depends on: 2.1
- Size: M

After `kg/things-and-their-lives.md` Step 2.1.

#### Step 2.4 — The graph is kept, not rebuilt
- Behaviours: `etp.ld.sparql-graph-is-kept-not-rebuilt`
- Tests: test_sparql_graph_is_cached.py
- Depends on: 2.1
- Size: M

Waits on question 5 only for the choice of store; the cache by key needs no ruling.

#### Step 2.5 — The worked examples as fixtures; the example queries; everything is queryable
- Behaviours: `etp.life.worked-examples-are-fixtures`, `etp.ld.examples-a-historian-would-run`, `etp.ld.everything-is-queryable`
- Tests: test_etp_worked_examples.py, test_sparql_examples_run.py, test_everything_is_queryable.py, EntitiesWorkedExamplesUITests.swift
- Depends on: 2.2, 2.3
- Size: M

The fixtures grow as stages land; the conformance test names what is not yet in them.

#### Step 2.6 — Export profiles: the graph, Linked Art, tables
- Behaviours: `etp.ld.export-profiles`
- Tests: test_export_profiles.py
- Depends on: 2.3
- Size: M

With `kg/kg-enrichment.md` Step 1.2 (the command in the File menu).

### Stage 3 — Rights of cultural property

#### Step 3.1 — A rights record on an entity; a statement follows its evidence and its entities
- Behaviours: `etp.rights.on-an-entity`, `etp.rights.a-statement-follows-its-evidence-and-its-entities`
- Tests: test_rights_on_an_entity.py, test_statement_rights_are_derived.py
- Size: M

Fichero Server, on `models/rights.py` and the one permission check.

#### Step 3.2 — Rights statements, licences and community labels
- Behaviours: `etp.rights.statements-and-licences-from-the-vocabularies`, `etp.rights.community-labels-are-carried-never-invented`
- Tests: test_rights_vocabularies.py, test_community_labels_are_carried.py
- Depends on: 3.1
- Size: M

#### Step 3.3 — Sensitivity; kinds that ask first
- Behaviours: `etp.rights.sensitivity-is-set-by-a-person`, `etp.rights.sensitive-kinds-ask-first`
- Tests: test_sensitivity_marks.py
- Depends on: 3.1
- Size: M

#### Step 3.4 — The Rights section in the Inspector; restricted is said
- Behaviours: `etp.rights.seen-and-set-in-the-app`
- Tests: RightsInspectorTests.swift, test_rights_api_refuses.py
- Depends on: 3.2
- Size: M

App. With `source.rights.restricted-is-said` of `../source/rights-and-access.md`.

#### Step 3.5 — One gate for everything that leaves; every release audited
- Behaviours: `etp.rights.one-gate-for-everything-that-leaves`, `etp.rights.every-release-is-audited`
- Tests: test_one_gate_for_what_leaves.py, test_release_audit.py
- Depends on: 3.1, 3.3
- Size: M

Fichero Server. With `source.rights.exports-leave-out`. The audit waits on question 3.

### Stage 4 — Places

#### Step 4.1 — The gazetteer and the name list as views of the Entities table; the preferred form
- Behaviours: `gazetteer.one-per-project`, `names.one-per-project`, `names.preferred-form-rule`
- Tests: test_project_gazetteer.py, test_project_name_list.py, test_preferred_form_rule.py
- Size: M

#### Step 4.2 — Links confirmed, enrichment kept apart, merges proposed, quality shown
- Behaviours: `gazetteer.links-proposed-confirmed`, `gazetteer.enrichment-kept-apart`, `names.merge-is-a-proposal`, `gazetteer.quality-shown`
- Tests: test_authority_links_are_confirmed.py, test_enrichment_is_kept_apart.py, test_name_list_merge_proposals.py, test_gazetteer_quality_counts.py
- Depends on: 4.1
- Size: M

After `kg/kg-enrichment.md` Step 2.2 and `kg/people-and-lives.md` Step 1.3.

#### Step 4.3 — The track of an entity, drawn on either map; as-of and Linked Places get a door
- Behaviours: `etp.place.track-of-an-entity`, `etp.place.track-drawn-on-either-map`, `etp.place.as-of-and-linked-places-have-a-door`
- Tests: test_entity_track.py, EntityTrackMapTests.swift, PlaceAsOfTests.swift
- Size: M

The historical map as ground waits for `../source/maps-and-georeference.md` Step 5.2; the contemporary map does not.

#### Step 4.4 — The gazetteer and the name list exported
- Behaviours: `gazetteer.export`
- Tests: test_gazetteer_export.py
- Depends on: 4.1
- Size: S

### Stage 5 — Outside sources behind one interface

#### Step 5.1 — The interface, the registry, Wikidata as its first adapter
- Behaviours: `etp.authority.one-interface`
- Tests: test_authority_source_interface.py
- Size: M

With `kg/kg-enrichment.md` Step 2.1.

#### Step 5.2 — FactGrid
- Behaviours: `etp.authority.factgrid`
- Tests: test_authority_factgrid.py
- Depends on: 5.1
- Size: S

#### Step 5.3 — The Getty vocabularies; categories matched to AAT
- Behaviours: `etp.authority.getty`
- Tests: test_authority_getty.py
- Depends on: 5.1
- Size: M

#### Step 5.4 — The World Historical Gazetteer
- Behaviours: `etp.authority.whg`
- Tests: test_authority_whg.py
- Depends on: 5.1
- Size: S

#### Step 5.5 — BNE, BnF, GND
- Behaviours: `etp.authority.national-libraries`
- Tests: test_authority_national_libraries.py
- Depends on: 5.1
- Size: M

#### Step 5.6 — PeriodO, Europeana, Nomisma
- Behaviours: `etp.authority.periods-objects-coins`
- Tests: test_authority_periodo_europeana_nomisma.py
- Depends on: 5.1
- Size: M

#### Step 5.7 — A federated query, asked for
- Behaviours: `etp.ld.federated-query-is-asked-for`
- Tests: test_sparql_federation_is_gated.py
- Depends on: 5.1, 3.5
- Size: S

Waits on question 6. The refusal of `SERVICE` while every source is off is built first, with Step 2.4.

### Stage 6 — Library entries

#### Step 6.1 — Work, edition and copy; a source can be the thing
- Behaviours: `etp.lib.work-edition-copy`, `etp.life.a-source-can-be-the-thing`
- Tests: test_work_edition_copy.py, test_source_is_the_thing.py
- Size: M

After `../source/structured-data.md` Step 2.5. The link from a source waits on question 9.

#### Step 6.2 — Library records import
- Behaviours: `etp.lib.records-import`
- Tests: test_library_records_import.py
- Depends on: 6.1
- Size: M

#### Step 6.3 — A copy has a life; seen in the app
- Behaviours: `etp.lib.copy-has-a-life`, `etp.lib.seen-in-the-app`
- Tests: test_copy_has_a_life.py, LibraryRecordsImportTests.swift
- Depends on: 6.2
- Size: M

#### Step 6.4 — Library exports; events for every kind
- Behaviours: `etp.lib.exports`, `etp.life.events-for-every-kind`
- Tests: test_library_export.py, test_event_kinds_for_every_kind.py
- Depends on: 6.1
- Size: S

### Stage 7 — Archaeological data

#### Step 7.1 — Finds, contexts and find spots; stratigraphic relations
- Behaviours: `etp.arch.find-context-spot`, `etp.arch.stratigraphy-is-relations`
- Tests: test_arch_find_context_spot.py, test_arch_stratigraphic_relations.py
- Size: M

#### Step 7.2 — Registers import as tables
- Behaviours: `etp.arch.registers-import-as-tables`
- Tests: test_arch_registers_import.py
- Depends on: 7.1
- Size: M

#### Step 7.3 — Seen in the app; exported
- Behaviours: `etp.arch.seen-in-the-app`, `etp.arch.exports`
- Tests: ArchContextPageTests.swift, test_arch_export.py
- Depends on: 7.1
- Size: M

### Stage 8 — 3D models

#### Step 8.1 — A 3D model is a source kind
- Behaviours: `etp.model3d.is-a-source-kind`
- Tests: test_3d_model_is_a_source.py
- Size: M

#### Step 8.2 — The viewer
- Behaviours: `etp.model3d.viewer`
- Tests: Model3DViewerTests.swift
- Depends on: 8.1
- Size: M

#### Step 8.3 — A point and an area are segments
- Behaviours: `etp.model3d.point-and-area-are-segments`
- Tests: test_3d_segment.py
- Depends on: 8.2
- Size: M

#### Step 8.4 — Object Capture as a recipe tool; export with its marks; the headset later
- Behaviours: `etp.model3d.object-capture-is-a-recipe-tool`, `etp.model3d.exports-with-its-marks`, `etp.model3d.vision-pro-later`
- Tests: test_object_capture_tool.py, ObjectCaptureToolTests.swift, test_3d_model_export.py
- Depends on: 8.1
- Size: M

The headset is not built in this step; the line is carried so the decision of question 15 has a home.

### Stage 9 — Searching the graph

#### Step 9.1 — Names, things, places, statements and categories as their own rows
- Behaviours: `etp.search.keyword-rows-for-every-kind`
- Tests: test_search_rows_for_every_kind.py, SearchEntityRowsTests.swift
- Size: M

Fichero Server, then app. With `kg/kg-rendering.md` Step 1.5 (#4604) and the mixed route of `kg.search.one-field`
(#6770). After Alpha steps 2 and 6.

#### Step 9.2 — A search compiles to SPARQL by one function
- Behaviours: `etp.search.compiles-to-sparql-by-one-function`
- Tests: test_search_compiles_to_sparql.py
- Depends on: 2.1
- Size: M

Fichero Server. With `../ui/search.md` Step 5.1 (one request carries every kind).

#### Step 9.3 — Graph in the field, written with tokens
- Behaviours: `etp.search.three-ways-of-writing-one-search`, `etp.search.graph-is-written-with-tokens`
- Tests: SearchScopesTests.swift, test_graph_search_tokens.py, GraphSearchTokensTests.swift
- Depends on: 9.2
- Size: M

The tokens for kind, category, relation, role, event, date and place first; a token whose data is not built yet
(holder, rights) is added by the step that builds the data. Split in two (engine, app) if it passes 2,500 lines.

#### Step 9.4 — Results as rows that open; Show Query, Save, Run Again, Export Results
- Behaviours: `etp.search.results-are-rows-that-open`, `etp.search.every-search-opens-saves-reruns-and-exports`
- Tests: GraphSearchResultsTests.swift, SearchShowQueryTests.swift, test_search_export_results.py
- Depends on: 9.3
- Size: M

With `kg/kg-store-and-query.md` Steps 5.2 and 5.3 (#7549).

#### Step 9.5 — Ask shows its search before it runs
- Behaviours: `etp.search.ask-shows-its-search-first`
- Tests: test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift
- Depends on: 9.3
- Size: M

#### Step 9.6 — Counts and spans; gaps in chains
- Behaviours: `etp.search.counts-and-spans`, `etp.search.gaps-in-chains`
- Tests: test_search_counts_and_spans.py, test_search_gaps_in_chains.py
- Depends on: 9.3, 2.3
- Size: M

#### Step 9.7 — Sources disagree
- Behaviours: `etp.search.sources-disagree`
- Tests: test_search_sources_disagree.py
- Depends on: 9.3
- Size: S

#### Step 9.8 — Within steps by relation; near and far
- Behaviours: `etp.search.within-steps-by-relation`, `etp.search.near-and-far`
- Tests: test_search_within_steps.py, test_search_near_and_far.py
- Depends on: 9.3
- Size: M

After `kg/kg-store-and-query.md` Step 2.4 (#6758: every walk bounded).

## Acceptance

Alpha is met when a historian, on the six worked examples: opens the devotional image and reads "Image · Spiritual
being" with the sources' three words beneath; sorts the candlestick under "altar furniture › candlesticks" and
reads its card; reads the house's chain with one recorded passage and one gap; sees where the image was on the
map; runs "every object given to a confraternity between 1700 and 1750" in the console and opens the page of each
row; marks the image sacred and sees it left out of an export with the count said; types "blandón" in the search
field and gets the candlesticks as rows; builds "altar furniture and beneath · given · 1700 to 1750" with tokens,
opens it as SPARQL, saves it and exports its rows. The later stages are met when
the book's record imports and its copy has a life, the sherd opens with its context and its find spot, and the
chalice's model turns in the viewer with its maker's mark cited.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | the mapping table, the graph, the gate, rights on an entity, the track, the adapters (recorded answers, no network), the imports | the files named on each line |
| Conformance (pytest) | y | one of every record type is found by a SPARQL query; every example query runs | test_everything_is_queryable.py, test_sparql_examples_run.py |
| MCP | y | every read here is a tool; no tool sets a kind, a category, a rights label or a sensitivity mark for a model's account | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | export by profile; import of records and registers with a dry run | `fichero-cli/tests/` |
| Pure rule (Swift) | y | whose word a kind or a label is, in words; a withheld count per reason | the Swift files named on each line |
| Availability (Swift) | y | every home of "Screens for everything" opens from the app's entry points | EntitiesScreensReachabilityTests.swift |
| Click-around (XCUITest, Mac) | y | the acceptance walk above | EntitiesWorkedExamplesUITests.swift |
| iPhone and iPad | y | the entity page, the Rights section and the 3D viewer are read on both; editing on iPad and the Mac | to write |
| Load | y | a query on 500,000 statements starts within the ratchet; an export of 100,000 entities is bounded in memory | `fichero-server/tests/perf/` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y (the maintainer's) | the part named in `Manual:` above |
| Contributor | this spec and its children | y | `docs/contributor_manual/specs/kg/` |
| AI / agent | MCP tool descriptions | y | `fichero-mcp/**` |
| Scripter | CLI help | y | `fichero-cli/**` |
| Reference | the data model as RDF, generated from the mapping table | y | generated |

## Accessibility identifiers

`kg.entity.track`, `kg.entity.track.stop.<n>`, `preview.model3d`, `preview.model3d.reset`,
`preview.model3d.mark.<id>`, `kg.arch.context`, `kg.arch.relations`, `kg.arch.finds`, `kg.lib.import`,
`kg.lib.copy.work`, `kg.lib.copy.edition`, `inspector.rights`, `inspector.rights.statement`,
`inspector.rights.label.<id>`, `export.withheld-report`, `search.scope.ask`, `search.scope.keyword`,
`search.scope.graph`, `search.token.<key>`, `search.token.menu`, `search.show-query`, `search.export-results`. The
children's identifiers are theirs.

## UX completeness

Every control of the screens above has a label, a help text, an accessibility label and identifier, and comes
through the String Catalog. A notice that asks for a decision (what an export will withhold; which address a
federated query will ask) is a sheet on the window, never a strip. A community label's text is the community's and
is never translated or shortened by the app.

## Questions for the owner

Each has its options and a recommendation. None blocks Alpha steps 1 to 8 except question 2.

1. **How many lanes does the knowledge work get beside the Alpha phases?** `roadmap.yaml` now has a phase
   `knowledge` beside the others. (a) Two lanes, taken from the six. (b) One lane, the rotating one of today.
   (c) Three or more. *Recommend (a):* one lane on Fichero Server and one on the app, so every engine step gets
   its screen the same week; one lane cannot do both halves.
2. **The kinds, once.** (a) Build the closed list of eleven as a set in one step, first, joining
   `kg/people-and-lives.md` Step 1.2 (#7002) with the kinds half of its Step 6.1, and turn the project's own
   entity types of today into top-level categories. (b) Build five kinds first as #7002 says, then extend.
   (c) Let a project add kinds, as the engine does today. *Recommend (a).* It also settles two wordings: "any
   kind beneath thing" in `things.record.mentions-add-up-to-a-thing` reads "any kind but person", and the Find
   Names step offers Fichero's kinds and the project's categories, not a third list.
3. **An audit of what was exported.** The ruling of 2026-09-19 says Fichero keeps no list of what was exported.
   (a) Keep that ruling; "audited" means only that setting a rights record is audited. (b) One row per export and
   per publish: who, when, the scope, the format, where it went, and counts, with no content. (c) A full list of
   every item that left. *Recommend (b):* enough to act when consent is withdrawn, and it holds nothing private.
4. **Which model the RDF speaks first.** (a) CIDOC-CRM with Linked Art as the main model, the schema.org classes
   that ship kept beside it. (b) schema.org as the main model, CIDOC-CRM as a second export profile. (c) Both in
   full, always. *Recommend (a):* museums, archives and archaeologists read CIDOC-CRM, it has the events a
   provenance chain needs, and keeping today's classes breaks no query.
5. **Where the SPARQL graph lives.** (a) Keep the query library that ships and cache its graph by the key the
   network graph uses. (b) Add an embedded store built for SPARQL (for example Oxigraph, under a permissive
   licence), kept in step with the two tables. (c) Translate SPARQL into the database's own queries. *Recommend
   (a) now and measure; (b) if a project of 500,000 statements does not start a query within the ratchet.* (c) is
   a research project.
6. **Federated queries.** (a) Off; a `SERVICE` clause is refused. (b) Allowed to sources that are on in Settings,
   for the owner and editors, with the address and what leaves shown first, and never with a living person's name
   or restricted material. (c) Allowed to any address. *Recommend (b)*, and (a) until it is built.
7. **Community labels: how they come in.** (a) A person pastes the label's address from the Local Contexts Hub
   and Fichero fetches its name, text and icon. (b) Fichero connects to a project on the Hub with the community's
   or institution's own key and reads its labels. (c) Labels are typed by hand. *Recommend (a) first, (b) later;
   never (c) for a label that claims to be a community's.* Before approval, someone who works with Local Contexts
   checks this section; it was written from general knowledge.
8. **Sensitive by default.** (a) Nothing is sensitive until a person marks it. (b) Human remains and anything a
   community label covers are sensitive until a person says otherwise; a project may add kinds and categories
   that ask first. (c) Every image and spiritual being asks first. *Recommend (b).*
9. **A source that is a thing.** (a) Keep a document's custody list apart from a thing's chain (nothing
   changes). (b) Link a source to the entity it is; show the source's custody as the last links of the thing's
   chain, marked as the institution's record. (c) Convert the custody list into statements sourced to the
   catalogue record. *Recommend (b) now, (c) when catalogue records import as sources.* This also answers the
   first open question of `kg/things-and-their-lives.md`.
10. **Events for lives that are not transactions.** Seed made, repaired, consecrated, destroyed, founded,
    renamed, dissolved, found, accessioned, restituted, venerated? (a) Yes, as a starting list a project edits.
    (b) Only on request, per project. *Recommend (a).* The other open questions of
    `kg/things-and-their-lives.md` stand there: whether valuation is a transaction or an attestation (this spec
    assumes an attestation), three strands or one (assumes three, ownership shown first), and the form
    restitution research reads (assumes a later view, with the gap already exported as its own record).
11. **Agency in the export.** A statue that "stopped the flood" is exported as what the source says, with the
    source, and not as an act carried out by the statue; a spiritual being is typed by a class of Fichero's own.
    (a) As written. (b) Also export it as an act with the being as actor, for readers who want that.
    *Recommend (a):* it is the rule already ruled (recorded as stated, never asserted), and (b) asserts.
12. **The strength of an authority link.** (a) `skos:exactMatch` for a link a person confirmed; proposed links
    never exported. (b) Keep `owl:sameAs`, as written today. (c) `skos:closeMatch` for every link. *Recommend
    (a)*, with `owl:sameAs` kept beside it for one release so nothing that reads it breaks.
13. **The four built sources outside your order** (VIAF, Library of Congress, Pleiades, GeoNames). (a) Keep them,
    after your eight. (b) Keep them, off by default. (c) Remove them. *Recommend (a).* The defaults ruled by the
    manager on 2026-11-30 stand unless you say otherwise: Wikidata and the World Historical Gazetteer for places,
    Wikidata and the project's own list for people.
14. **A drawn stratigraphic matrix.** (a) Not built; relations as a table. (b) A read-only drawing from the
    relations. (c) An editor. *Recommend (a) now, (b) when an excavation project asks.* An editor is a different
    product.
15. **3D: how far.** (a) USDZ and glTF, a viewer, points and areas, Object Capture on the Mac; a headset later.
    (b) Also point clouds and reflectance images of surfaces (asked for under undeciphered scripts, #5366).
    (c) Viewer only, no marks. *Recommend (a)*, with (b) left to `../source/undeciphered-scripts.md`, which
    asked first.
16. **MARC out.** (a) Read MARC, write BIBFRAME and Dublin Core. (b) Also write MARC. *Recommend (a):* a library
    that wants the data back can read BIBFRAME, and writing MARC well is a cataloguer's job.
17. **Built with no home.** The whole-project graph page, Rebuild Graph, and stamping statements with a time
    period are built and reachable from nowhere. For each: (a) give it a door, (b) remove it. *Recommend:* the
    whole-project graph as a scope of the graph view; Rebuild as a command with progress
    (`search.doors.routes-nobody-calls-are-wired-or-gone`); the time-period stamp removed once
    `kg.predict.date-interval-shown-with-reasons` lands, because a stamp with no reason is what that line
    replaces.
18. **Carried from the gazetteer spec, as the manager ruled them on 2026-11-30; say if you want them changed.**
    Links are proposed as a recipe step, throttled, so the worklist fills by itself; the living and the recently
    dead are withheld from a published site by default.
19. **One milestone or many.** GitHub has twelve open knowledge milestones and this spec plans a thirteenth.
    (a) Keep the twelve; add `entities-things-and-places` for this spec's own steps; retire the planned name
    `entity-taxonomy`, which was never created. (b) Merge the twelve into one. *Recommend (a):* the steps are
    filed against the twelve, and the order across them is this file's table.
20. **Graph in the search field: a third way of writing, or a separate search.** (a) Ask, Keyword and Graph are
    three ways of writing one search; tokens carry over when you switch; one result list, one saved form. (b)
    Three separate modes, each with its own results. *Recommend (a):* it is what `../ui/search.md` section T
    already rules for Ask, and a historian who starts with a word and adds a token should not lose the word.
21. **A search opened as SPARQL that only Fichero can run.** Matching by letters or meaning, and distance, compile
    to functions of Fichero's own. (a) Accept that, with the query saying so in its first line. (b) Show Query
    only for searches made wholly of graph tokens. (c) Replace the text match in the exported query with the list
    of results it found, so the query runs anywhere but is frozen. *Recommend (a) for Show Query and (c) as a
    choice in Export, "as a portable query".*
