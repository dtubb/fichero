# Ontological layer — what kinds of things and relations exist, and whose categories they are — Design Spec (#1678)

> Milestone: ontological-layer
> Spec: kg/ontological-layer.md
> Manual: TBD — a short "Kinds and categories" section: the few kinds of thing Fichero keeps (person, place,
> organisation, event, document), the kinds of tie between people, that the words the sources themselves use for
> people and ties are kept as written and never replaced by the historian's or the app's, and how a historian adds
> a type of their own.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-21** (from the owner's rulings of 2026-11-21; the owner
> approves). This file replaces the one line that used to stand for this layer, `kg.enrich.ontology-layer` in
> `kg/kg-enrichment.md` (retired there on 2026-12-09, with a pointer here). Its lines of 2026-11-21 and 2026-11-30 are
> built in the steps of `kg/people-and-lives.md` and `../source/structured-data.md`, which cite them (table under
> "Build order"); the lines of 2026-12-09 (hybrids, the sources' category standing alone, one model of a life, and
> the screens) have their own steps here, on the milestone `ontological-layer`. Its neighbour is `kg/hermeneutic-layer.md`: this layer says
> what KINDS of thing a project holds; that layer holds what the historian THINKS about them.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built. Every non-[OK] line
> cites an issue; "→ #NEW-Pn" is the step issue of `kg/people-and-lives.md` that builds it.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## For a historian

When you explore your archive (`explore/explore.md`) you meet people, places, events and the ties between them. This
layer is the short list of what kinds of thing those are. It matters for one reason: the sources have their own
categories, and they are not yours. A register calls someone by a status word; a notary uses a formula for a kind of
tie. Fichero keeps those words exactly as written, shows who used them and about whom, and keeps your own analytic
types in a separate place. It never quietly translates one into the other, and it never invents a category.

## Ruled 2026-11-21 (owner; paraphrased)

The ontological layer says what kinds of things and relations exist: person, place, event, role, the types of
relation, and the sources' own categories, which are kept distinct from the historian's. A model does not propose
classes, types or higher-order structures. The earlier line asked for a layer of proposed classes and structures
that a person would accept or reject; that is withdrawn.

## The entity taxonomy, in one place (owner, 2026-12-13; paraphrased)

The owner ruled that the whole entity taxonomy is written in one canonical place, with pointers everywhere else.
This is that place. Every other spec that speaks of an entity's type, kind or category points here and defines
none of it: `kg/kg-entities-and-statements.md` ("Words"), `kg/things-and-their-lives.md`,
`kg/people-and-lives.md`, `../source/attributes-and-prototypes.md` (section 8), `../source/structured-data.md`,
`../source/processing-model.md` (section D), `../explore/concepts-and-terms.md` and `../ui/panes-workspaces.md`.

**What an entity is sorted by.** Four things, kept apart, and one thing that is not a sort at all:

| Level | Whose it is | What it holds | Defined |
|---|---|---|---|
| **Kind** | the app's, closed | what sort of thing an entity is; an entity carries a set of kinds, or none | the table below; `ontology.kinds.*` |
| **Category** | the project's, as trees | the historian's finer sorting under a kind (textiles, furniture, books; occupation, rank), each with card fields of its own | "Categories, of things and of people" below; stored by `../source/attributes-and-prototypes.md`, section 8 |
| **Kind of event, type of relation** | the project's, as lists | baptism, sale, lawsuit; parent of, witness for, owner of | `ontology.events.kinds-are-the-sections`, `ontology.relations.one-list-the-person-extends` |
| **The sources' category** | the sources' | the status, kinship, office and legal words on the pages, as written | `ontology.sources.categories-in-their-own-words` |
| **Role** (not a sort of entity) | one statement's | the position held in one statement or act | `ontology.role.is-a-position-in-a-statement` |

**The kinds** (the closed list; changed by a spec change only):

| Kind | Holds | Stored today as (`EntityType`, `models/knowledge.py`) |
|---|---|---|
| person | a human being, and only that | `person` |
| place | a named place of any size | `location` |
| organisation | an institution, an office, a company, a household; a lineage is an organisation with a category | `organization` |
| event | something that happened, with roles | `event` |
| document | a writing spoken of in the sources (a deed, a will), as distinct from a page of the project | not stored |
| object | a made thing | not stored |
| building | a house, a church, a mill | not stored |
| land | a field, an estate, a plot | not stored |
| image | a picture or a devotional image | not stored |
| nature | a river, an animal, a crop, a weather event | not stored |
| spiritual being | a saint, a spirit, a demon, the dead | not stored |
| no kind | an entity the sources name and nobody has sorted: known by the sources' word | `concept`, `citation` and `other`, folded together (below) |

**Concept, citation and other are folded together** (ruled 2026-12-13, closing this spec's first open question).
The three old types stop being three. Each of their entities becomes an entity with no kind, known by the word the
sources use for it, exactly as `ontology.kinds.source-category-stands-without-a-kind` describes, and no picker,
chip or filter offers concept, citation or other. Nothing is lost by the folding: no statement, mention or link
changes, and the old value is kept on the entity as where it came from. What a concept or a citation really is
belongs elsewhere and is reached from the entity by a link a person accepts: an idea the historian tracks is a
term (`../explore/concepts-and-terms.md`), and a work cited is a reference (`kg.card.kinds-reach-things-and-works`:
a work is a `Reference`, not a kind). A person may give a folded entity a kind at any time.

**What is not an entity, so has no kind**: a date (a value on a statement or a page), a mention (one form on one
stretch of one reading), a statement, a term, a reference to a work, a tag. Their definitions are
`kg/kg-entities-and-statements.md`'s ("Words") and `../source/attributes-and-prototypes.md`'s.

**Where the rest is written**, so this section stays the only definition: how an entity carries several kinds and
hybrids, below ("Beyond people", "Hybrids"); the card and the category trees,
`../source/attributes-and-prototypes.md` section 8 and `../source/structured-data.md`; things, their transactions
and provenance, `kg/things-and-their-lives.md`; people, `kg/people-and-lives.md`; mentions, statements and
proposals, `kg/kg-entities-and-statements.md`; which recipe step makes which, and the kinds Set Up offers,
`../source/processing-model.md` section D.

## Intent (the design)

Three lists, kept apart, each small and each visible:

| List | Whose it is | Examples | Who can change it |
|---|---|---|---|
| **kinds of thing** | the app's, fixed | person, place, organisation, event, document | nobody in a project; a change is a spec change |
| **the historian's types** | the project's | kinds of event (baptism, sale, lawsuit); types of relation (parent of, spouse of, witness for, owner of) | the person: add, rename, retire |
| **the sources' categories** | the sources' | the status, kinship, office and legal words written on the pages, in their language | nobody: they are read, never edited; variants are grouped by proposals a person accepts |

A **role** is not a kind of thing. It is the position someone holds in one statement or one act (party, witness, the
one spoken about, the writer), and where the source names it, the source's word for it.

A tie between a source's category and a historian's type ("this status word, in these registers, I treat as that
type") is something the historian makes, with the passages it rests on. It belongs to them and is stored in the
hermeneutic layer. Fichero follows it in counts only where the view says so.

## Beyond people: kinds as a set, agents of any kind

The sources speak of more than persons as having a history and as doing things: an object, a piece of land, a
building, a document, an image; a river, an animal, a crop, a weather event; a saint, a spirit, a demon, a devotional
image, the dead. The kinds of thing therefore reach them (below), and three rules hold.

- **Kind is a set.** An entity may be several kinds at once, as the sources give it: a devotional image that is an
  object and a spiritual being; a mill that is a building, a business and a river use; a title deed that is a
  document and an actor in a lawsuit. The life page shows every kind the sources give it, each with the lines that
  give it.
- **Agents of any kind, treated alike.** The agent, actor or doer role of a statement may be filled by an entity of any
  kind: person, thing, nature, spiritual, institution, document. There is no built-in order in which only persons act.
  "The image of the Virgin stopped the flood", "the river took the mill" and "the devil appeared to her" are each
  recorded as that source states it, attributed to that source. Fichero records the agency and never asserts it.
- **Reading agency is the historian's.** Whether such a statement is to be taken literally, as a figure of speech, as
  belief, or as a claim about who was responsible is interpretation, kept in the hermeneutic layer
  (`kg/hermeneutic-layer.md`). Translation, mediation and an obligatory point of passage are the historian's terms;
  Fichero labels nothing by them.

Worked example, a devotional image: the source says the image heals (a statement with the image as agent), a will
leaves it to a confraternity (owner), a record has it carried to another church (moved), and a lawsuit is brought
over it (a party or the thing at issue). One entity, kinds object and spiritual being, four statements, each with
its source, none of them asserted by Fichero.

## Hybrids, and the sources' own categories first (owner 2026-12-09; paraphrased)

Entities are not only people. Objects, places, spirits, saints and other beings, and hybrids of them, are
first-class: each has its own record, its life, its relations and its suggestions (`kg/kg-predictions.md`). The
rulings of 2026-11-21 and 2026-11-30 above already make kind a set and let any kind act; this section says what
follows for a hybrid and for a thing the sources name in a way that fits no kind. It re-decides nothing.

- **A hybrid is one entity.** A statue of a saint that owns land, a sacred hill, a relic that heals, a house that
  is also a lineage: each is ONE record with several kinds, never two records joined by a link, and never split by
  a method because its statements look like two things. Its page shows what each kind brings (the object's
  transactions and chain; the being's acts and devotions; the place's names and extent) on one page.
- **The source's category comes first, and may stand alone.** What a source calls a thing is kept as written
  (`ontology.sources.categories-in-their-own-words`). Where that word fits none of the app's kinds, or the person
  has not decided, the entity has no kind and is known by the source's word; nothing forces it under person, place
  or object, and "other" is not a kind a person sees.
- **Acting like a person is not being one.** A statue that owns, sues and is given to is an owner, a party and a
  recipient in those statements (`ontology.role.is-a-position-in-a-statement`,
  `ontology.agency.any-kind-fills-the-agent-role`). It does not need the kind person for that, and the rule that a
  person is never under a kind of thing (`kg.card.person-is-never-under-thing`) is untouched. Whether a hybrid may
  include the kind person at all is a question for the owner (below).

## One model of a life, for every kind (owner 2026-12-09)

A person's life and a thing's life are one model, in four parts, each owned once:

| Part | What it is | Owned by | For any kind by |
|---|---|---|---|
| **record** | the entity as the set of its mentions; same-entity links as proposals a person decides | `people.record.*`; a thing's reasons in `things.record.same-thing-reasons` | `things.record.mentions-add-up-to-a-thing` |
| **page** | sections of sourced lines, by rule, no model prose; as text, the paragraph of `kg.para.*` | `people.bio.*`, `kg.read.biography`, `kg.read.genre.gazetteer` | `people.life.any-entity-with-a-history`, `people.life.sections-vary-by-entity-kind` |
| **band** | attestations along time, a row per archive, gaps shown | `people.view.life-band` | `ontology.life.one-model-for-every-kind` (here) |
| **relations** | who and what acted with or on it, each edge a statement | `people.view.relations-around-a-person`, `people.life.network-panel-of-recorded-ties` | the same lines |
| **chain** | who held it, in order, with gaps and forks | `things.chain.*` | `ontology.life.band-and-chain-for-any-kind` (here) |

Every part points at its evidence through the source model's anchor (source, page, segment; a region of a map for
a place: `source.point.anchor-names-its-segment`, `source.geo.place-segment-names-entity`). This layer adds no
second record of where something came from.

## Categories, of things and of people: the historian's, as trees (ruled by the owner, 2026-11-30)

A project sorts what it studies. Things: textiles and linens, furniture, books, land, religious and sacred objects,
and under those sheets, shirts, candle holders, chalices. People: gender, sex, race, class, rank, occupation, injury
and the like. These are **the historian's types**, the second of the three lists, and they follow its rules: the
project owns them and a person adds, renames, moves and retires them. They differ from kinds of event and types of
relation in one way: they are trees, and each category has card fields of its own, so they are stored as trees of
kinds (`../source/attributes-and-prototypes.md`, section 8), not as a fourth list. An entity may be in several.

> **Ruled by the owner, 2026-12-15 (R47 of `kg/entities-things-and-places.md`): a model may add a category when
> nothing fits.** "It can invent if need be, or it's allowed to." This supersedes the ruling of 2026-11-30 below
> that a model proposes no category outside the setup plan; that ruling is kept here as it was written, marked
> superseded. Reuse comes first (the project's tree, then the starter trees it accepted); a new category is
> made only when neither fits, under the best parent, in the project's language, marked "made by <model>,
> <date>, because <reason>" with the items that prompted it; it is usable at once and shown as proposed; the
> person accepts, renames, merges, moves or deletes it (its members go back to the sources' word), undoably,
> with the category's history kept; a project setting says freely (the default), only with approval, or never.
> **Unchanged:** the kinds are a closed list and no model adds one; a person is never in a tree of things; a
> model renames, moves, merges or deletes no category a person made or accepted. The line is
> `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`.

Four rulings of 2026-11-30 change what this layer said on 2026-11-21 (the first two are superseded in part by
R47, above):

- **(Superseded in part, 2026-12-15, R47.) One stated exception to "a model proposes no classes".** The Recipe Designer's "Describe what you want" step
  may propose a category tree, in the project's own language and material, as part of a setup plan the person
  accepts or edits before anything runs. Nowhere else does a run propose a class, a type or a structure.
- **(Superseded in part, 2026-12-15, R47: a category may now be added by a model when nothing fits.) A membership may be proposed; a category may not.** A labelled method may propose that one entity belongs to a
  category the person made, only where the model can tell; the proposal is in no count until accepted.
- **Categories about people are the source's or the researcher's, labelled which.** The wall between the lists
  holds and is now written on every membership: the source's word for a person is the source's claim, cited; the
  researcher's category is theirs. Fichero decides neither.
- **A person is never in a tree of things**, whatever list a source puts them in. A person held in slavery is a
  person, and the enslavement is an event the source asserts (`kg/kg-entities-and-statements.md`, section L).

Accepted memberships are training rows for a classifier later (`proto.taxonomy.accepted-memberships-are-training-rows`).

## Prior art (what we adopt)

- **Event-centred models of cultural heritage data**: an event has participants in roles, a time-span and a place,
  and is distinct from the documents that witness it. Adopted for events and roles; the full class hierarchy of such
  standards is not shown to the person and is used only as an export mapping (`kg.jsonld.export`).
- **The factoid model**: what a source says is kept as the source's, apart from what the editor concludes.
- **Emic and etic** in anthropology: the actors' categories and the analyst's are both needed and must not be
  confused. Adopted as the wall between the second and third lists.
- **Not adopted:** ontology learning, where a model induces classes from data.

## What existed at the ruling (read 2026-11-21)

Entity types exist as an enum (`kg.names.types` [PARTIAL]); statements have a free predicate with a canonical form;
a date and a place are qualifiers (`kg.qualifier.qualifiers-are-not-edges` [PARTIAL]); there is no event record
(`record.event.groups-statements-and-keeps-contradiction` [GAP]), no role on the object of a statement
(`kg.statements.object-role` [GAP]), no list of relation types, and nowhere that a source's own word for a person or
a tie is kept as a thing that can be counted. The ontology browser the earlier line mentioned was removed with the
knowledge-graph browser and is not coming back in that form.

## What exists today (read at `4e3fcbf32f`, 2026-12-09)

| Capability | Code | Tests | In the app | Against the three lists |
|---|---|---|---|---|
| A fixed type on every entity: person, location, organization, event, concept, citation, other | `EntityType`, `models/knowledge.py` | `tests/unit/db/test_knowledge_models.py` | type chips and filters; `EntityKindBlock`, `EntityKindRow` (grouping in the document Inspector) | one value, not a set; no document, object, building, land, image, nature or spiritual being; `other` shown |
| A project's own entity types, added and removed | `LibraryEntityType`, `GET/POST/DELETE /api/libraries/{lib}/entity-types` | `tests/unit/db/test_library_entity_types.py` | only the Find Names step's settings (`ExtractEntitiesNodeConfig`) | a project adds a type to the kinds list, which the ruling forbids; it is the seed of the historian's types |
| Classification values, created, patched, deleted, restored, each audited and undoable | `api/routes/document/classifications.py` | `tests/unit/api/test_routes_classification_ontology_actions.py` | prototypes and attributes | the store the category trees use (`proto.taxonomy.is-the-prototype-tree`) |
| Merge, split, undo, audit of an entity | `api/routes/kg/entity_curation.py` | `tests/unit/kg/test_kg_dedupe.py`, `tests/unit/kg/test_mutations.py` | entities table | changing a kind is not one of them |
| A method taxonomy route (`get_taxonomy`) | `api/routes/interpretation/hermeneutics.py` | `tests/unit/api/test_routes_hermeneutics.py` | none | it lists interpretive methods, not kinds; it is `kg/hermeneutic-layer.md`'s |

What is missing is the set of kinds, the lists as one answer, the source's word as a category that counts, and
every screen: nothing in the app shows whose word a kind is, lets a person change a kind with undo, or edits the
historian's types outside one recipe step's settings.

## What the person sees

**Where it lives.** (1) **The head of the entity card and of the Inspector**, for any selected entity: a line
"Kinds" of words ("Object · Spiritual being"), under it "As the sources name it" with each word as written and
its count of pages, and "Your categories" with the path in your tree ("Sacred objects › Images"). Each word opens
the lines that give it. (2) **Knowledge › Change Kind…** (also in the entity's context menu): a sheet with a
checkbox per kind, more than one allowed, and "None: known by the sources' word". (3) **The project's Entities row in the
sidebar and the Library table it opens**, which exist (owner, 2026-12-09: kinds and types already have their home
there; no new view): the table's Type column and the type menu of its filter are the kinds in use, and the same
table grouped by kind (View › Group By › Kind) shows three groups, Fichero's kinds (fixed, each with a lock and
why), Your types (kinds of event, types of relation, your category trees) and The sources' words, each row with
how many records use it, opening to them (`ontology.browse.is-a-table-of-what-is-used`). (4) **The tables, the graph and the network**: a kind is a filter
and a colour; a hybrid matches each of its kinds and is drawn once with each kind's mark.

**Step by step (your types).** In the Entities table grouped by kind, under Your types: New Type (File › New, the + at the foot of
the group, or Return on the last row) adds a row in edit; Return renames; Retire hides a type from menus and keeps
every statement; Merge Into… moves what used one type to another and says how many. Each is one undo.
A source's word has Treat As… , which makes your mapping (`ontology.sources.mapping-is-a-persons-link`); nothing
proposes one.

**States.** Empty: a project with no names says "No kinds in use yet. They appear as names are found on your
pages." and still lists Fichero's kinds and the seeded types. Loading: a progress line; rows already shown stay.
Error: the reason inline with Try Again; a refused change (a model's account, a fixed kind) is an alert that says
why. An entity with no kind shows "Known by the sources' word" and never "Other".

**The journey.** A person never sets kinds up. Names of every kind are found by the recipe's own step; where a
method proposes a kind it is one of the things Fichero asks a person to check, learns from and reports on in plain
words, by the journey of `kg/kg-predictions.md` section I (`kg.predict.journey.one-answer-per-project`,
`kg.predict.journey.asks-for-the-checks-that-teach-most`); a proposed kind is dashed and in no count until
accepted (`ontology.shown.whose-word-is-labelled`).

**iPhone and iPad.** The head lines are read on both; Change Kind… is in the entity's action menu; the Entities
table grouped by kind is read on iPad and iPhone and edited on iPad and the Mac.

**Acceptance.** On a fixture where three pages call one thing an image, a saint and an owner of land, a historian
opens it, reads "Object · Spiritual being" with the sources' three words beneath, each opening its line; changes
its kinds in the sheet and undoes it; filters the table by Object and by Spiritual being and finds it under both,
counted once in the total; opens the Entities table grouped by kind, adds a type of relation, renames it, retires it, and every
statement that used it is still there.

## Behaviours

- `ontology.kinds.small-closed-set` — **[GAP]** (#1678 → #7002) the kinds of thing are a closed list in one place in
  the engine (person, place, organisation, event, document), read by every route and view; a name's kind is set by a
  person or proposed by a labelled method and can be corrected like any reading. No project and no model adds a
  kind. *Test (to write):* test_ontology_kinds.py. **Not built:** the list reaches things, nature and the spiritual, and an entity carries a set of kinds (see the beyond-people bullets below).
- `ontology.events.kinds-are-the-sections` — **[GAP]** (#1678 → #7002) kinds of event are a list the project owns,
  seeded with a short default (birth or baptism, marriage, death or burial, sale, loan, lawsuit, appointment,
  movement), which the person can add to, rename and retire; the sections of a biography page are this list
  (`people.bio.sections-by-life-event-and-relation`). Retiring a kind hides it and changes no statement.
  *Test (to write):* test_ontology_kinds.py.
- `ontology.model-proposes-no-kind` — **[GAP]** (#1678 → #7002) no route lets a model's account create, rename or
  retire a kind of thing, a kind of event or a type of relation, and no view shows a class, type or grouping that a
  model named. *Test (to write):* test_no_model_writes_a_kind.py. Ruled by the owner on 2026-11-30: one stated
  exception, the setup plan of the Recipe Designer's "Describe what you want" step, which may propose a category
  tree for a person to accept or edit before anything runs (`structured.setup.described-makes-a-full-plan`); a
  proposed MEMBERSHIP in a category a person made is not a proposed class and is allowed, labelled
  (`proto.taxonomy.category-is-proposed-and-a-person-accepts`). Ruled by the owner on 2026-12-15 (R47): a
  category of things added by a model when nothing fits is a second exception, marked as the model's and proposed
  until a person decides (`etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`); it is a category, not a
  kind, and this line still holds for kinds of thing, kinds of event and types of relation.
- `ontology.relations.one-list-the-person-extends` — **[GAP]** (#1678 → #7005) types of relation between people are
  one list the project owns, each with a name, a direction and its inverse, seeded with parent of, spouse of, child
  of, sibling of, witness for, godparent of, owner of, employer of; the person adds, renames and retires types. A
  relation of a type (`people.relation.typed-link-rests-on-statements`) is the historian's classification and is
  marked as such wherever it is shown. *Test (to write):* test_relation_types_list.py.
- `ontology.sources.categories-in-their-own-words` — **[GAP]** (#1678 → #7005) the word or formula a source uses for
  a person (a status, an office, a kinship term) or for a tie is kept as written, in the source language, on the
  mention or the statement it belongs to, with its stretch. It is shown beside and never in place of the historian's
  type, and it is a term like any other, with its own sheet (`terms.sheet.one-view-for-a-term-or-a-name`). No view
  groups people under a label the app supplied where the sources supply one (`explore.care.the-record-is-not-the-person`).
  *Test (to write):* test_relation_carries_source_words.py.
- `ontology.sources.mapping-is-a-persons-link` — **[GAP]** (#1678 → #7015) treating a source's category as one of
  the historian's types is a link the person makes, with its scope (which writers, which years) and the passages it
  rests on; it is stored as theirs, shown wherever it changes a count, and can be turned off in any view. Fichero
  never proposes one. *Test (to write):* test_category_mapping_is_owned.py.
- `ontology.role.is-a-position-in-a-statement` — **[GAP]** (#1678, #4842 → #7015) a role is recorded on a person's
  place in one statement or act (party, witness, spoken about, writer, and the source's own word where given), read
  from the formula's slot by a stated rule or set by a person; it is never a property of the person as a whole.
  Closes the gap named by `kg.statements.object-role`. *Test (to write):* test_role_is_a_position.py. **Not built:** the agent or doer position may be filled by an entity of any kind (see the agency bullets below).
- `ontology.browse.is-a-table-of-what-is-used` — **[PARTIAL]** (#1678 → #7015) the three lists are read as one
  table in the Library, in the home that exists (owner, 2026-12-09): the project's Entities row in the sidebar
  opens the entities table, and that table grouped by kind shows each kind, type and source category with how many
  records use it, opening to those records. It is a table of what the project holds, not a class diagram, and
  replaces the retired ontology browser; there is no separate view. Built: the sidebar row, shown while the
  project has entities (`sidebar.knowledge.rows-only-when-non-empty`,
  fichero/Tests/Unit/general/Views/Sidebar/SidebarKnowledgeRowsTests.swift); the table with its Type column
  (fichero/Tests/Unit/general/Views/Library/EntityTableRowTests.swift); the filter by one type from the types in
  use (`kg.tables.filter.entity-type`, fichero/Tests/Unit/general/Views/Library/EntitiesFilterTests.swift). Not
  built: the grouping by kind; a row per kind, type and source word with its count; the project's types and the
  sources' words (the app reads none of the type routes); a chart of entities by kind is in the code and no view
  shows it. *Test wanted:* test_ontology_browse_table.py.

- `ontology.kinds.beyond-people` — **[GAP]** (#1678 → #NEW-P8) the closed list of kinds of thing of `ontology.kinds.small-closed-set` also holds, beside person, place, organisation, event and document: object, building, land, image, nature (river, animal, crop, weather event) and spiritual being (saint, spirit, demon, devotional image, the dead). The list is changed by a spec change only; a recipe may add its own kinds of event, as for people. *Test (to write):* test_ontology_kinds_beyond_people.py.
- `ontology.kinds.an-entity-has-a-set-of-kinds` — **[GAP]** (#1678 → #NEW-P9) an entity carries a set of kinds, not one value; each kind in the set rests on the statements or mentions that give it, and a kind a person sets is marked as theirs. A model's proposed kind is labelled and counts for nothing until a person accepts it. *Test (to write):* test_entity_kind_is_a_set.py.
- `ontology.agency.any-kind-fills-the-agent-role` — **[GAP]** (#1678 → #NEW-P9) the agent, actor or doer position of a statement, and either end of a relation, can be filled by an entity of any kind; no route, view or rule refuses an agent because it is not a person, and no ranking, count or view puts persons first. *Test (to write):* test_agent_of_any_kind.py (a statement whose agent is an image, a river and a spirit is stored and read back).
- `ontology.agency.recorded-as-stated-never-asserted` — **[GAP]** (#1678 → #NEW-P9) a statement with a non-person agent carries the source that states it and is shown as that source's statement; Fichero writes no agency of its own and no sentence in its own voice that an image, a river or a spirit did something. A historian's reading of it is stored in the hermeneutic layer (`hermeneutic.agency.reading-is-the-historians`). *Test (to write):* test_agency_is_attributed_to_its_source.py.
- `ontology.things.categories-are-the-historians` — **[GAP]** (#1678 → #NEW-5) the categories of thing and of people are the project's own trees, changed by a person through audited actions; a model's account is refused on renaming, moving, merging or retiring one, and on creating one except as R47 allows (ruled 2026-12-15: when nothing in the project's trees or its accepted starter trees fits, and the project's setting allows it, a model may add a category of things, marked as the model's and proposed until a person accepts, renames, merges, moves or deletes it, `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`; a tree proposed by the setup plan exists only once a person accepts it, `structured.setup.plan-is-accepted-or-edited-before-anything-runs`, and is then theirs); a category is shown as the historian's beside the source's word, each with who set it, and a category about a person says whether it is the source's or the researcher's; a proposal of which category one entity is in is labelled with its method and is absent from every count until accepted; the tree and its counts are read in the one table of `ontology.browse.is-a-table-of-what-is-used`. Built in `../source/structured-data.md`, Step 2.2. *Test (to write):* test_category_proposals.py, test_person_never_under_thing.py.

### Hybrids, the sources' category alone, one life (2026-12-09)

- `ontology.today.type-list-and-project-types` — **[PARTIAL]** (#7377, #1678) server. The lists are one answer:
  one route returns Fichero's kinds, the project's types (kinds of event, types of relation, category trees) and
  the sources' words in use, each with whose it is, how many records use it and whether it can be changed; the
  per-project entity types of today become the historian's types, and no route lets a project add to Fichero's
  kinds. Built: the fixed type list (`EntityType`); a project's own types listed, added and removed
  (fichero-server/tests/unit/db/test_library_entity_types.py); classification values with audited create, patch,
  delete and undo (fichero-server/tests/unit/api/test_routes_classification_ontology_actions.py). Not built: the
  one answer; whose each is; the counts; the project's types kept apart from Fichero's kinds; the add and remove
  as audited actions. *Test wanted:* test_ontology_lists_route.py.
- `ontology.kinds.hybrid-is-first-class` — **[GAP]** (#7377, #1678) server. An entity with several kinds
  (`ontology.kinds.an-entity-has-a-set-of-kinds`) is one record in every route: a filter by kind matches it for
  each of its kinds; a count by kind counts it under each and the total counts it once, and the answer says so; a
  merge keeps the union of kinds, each with what it rests on; no method splits it or proposes a split because its
  statements differ in kind. *Test wanted:* test_hybrid_entity.py.
- `ontology.kinds.source-category-stands-without-a-kind` — **[GAP]** (#7377, #1678) server. An entity may have an
  empty set of kinds and be known by the sources' own word for it; it is read, searched, counted (under "known by
  the sources' word"), linked, given a life page and offered suggestions like any other; no route requires a kind
  or writes `other` for a person to see, and no method fills the kind in unasked beyond a labelled proposal
  (`ontology.kinds.an-entity-has-a-set-of-kinds`). *Test wanted:* test_hybrid_entity.py.
- `ontology.kinds.concept-citation-other-are-folded` — **[GAP]** (#7377, #1678) server. Ruled 2026-12-13. The types
  concept, citation and other are folded together: a migration makes each such entity an entity with no kind, known
  by the sources' word, keeping the old value as where it came from and changing no statement, mention or link. The
  type list every route and view reads no longer holds the three, a write that names one is read as no kind, and a
  concept's term or a citation's reference is offered as a link for a person to accept. Acceptance: after the
  migration a project that had entities of the three types has the same count of entities, statements and
  mentions, none of the three in the type list, and each folded entity opens with its old word shown.
  *Test wanted:* test_concept_citation_other_are_folded.py.
- `ontology.life.one-model-for-every-kind` — **[GAP]** (#7378, #5340) server. The life of an entity of any kind,
  hybrid or with no kind, is one answer in one shape: its record, its page as sections and as the paragraph of
  `kg.para.*` (in the sources' language with its translation, `kg.para.two-paragraphs`), its band and its
  relations, each part present or stated as not applying; the band of `people.view.life-band` is served for any
  kind by the same route. No part has a second route for things. *Test wanted:* test_life_model_any_kind.py.
- `ontology.life.band-and-chain-for-any-kind` — **[GAP]** (#7378, #5340) server. The chain of `things.chain.*` is
  served for any entity that has transactions, custody or moves (a relic, a statue that is also a being, a house
  that is a lineage, an office), and a hybrid's page takes its sections from every kind in its set, each section
  saying which kind brings it. *Test wanted:* test_life_model_any_kind.py.
- `ontology.shown.kinds-on-the-entity` — **[PARTIAL]** (#7379, #1678) app. The head of the entity card and of the
  Inspector shows the three lines of "What the person sees" (Kinds; As the sources name it; Your categories), each
  word opening the lines that give it through the one anchor builder (`kg.entity.source.one-anchor-builder`); in
  the tables, the graph and the network a hybrid appears under each of its kinds and is drawn once. a11y:
  `kg.kinds.head`, `kg.kinds.word.<kind>`. Built: one type per entity, shown in the table's Type column and on the
  entity's detail (fichero/Tests/Unit/general/Views/Library/EntityTableRowTests.swift), with "Other" for the rest.
  Not built: the three lines; a set of kinds; the sources' word in place of "Other"; a hybrid under each kind.
  *Test wanted:* EntityKindsHeadTests.swift.
- `ontology.shown.whose-word-is-labelled` — **[GAP]** (#7379, #1678) app. Wherever a kind, a type or a category is
  shown it says whose it is, in words and not by colour alone: the source's (with the source), yours, or proposed
  by a named method (dashed, as a suggestion is, and in no count); a category about a person says the source's or
  the researcher's (`proto.taxonomy.trees-about-people-say-whose`). *Test wanted:* EntityKindsHeadTests.swift.
- `ontology.edit.kind-of-an-entity-with-undo` — **[PARTIAL]** (#7379, #1678) app, with one server action. Change Kind…
  sets the kinds of the selected entity or entities as one audited, undoable action, marked as the person's; a
  model's account is refused; the choice "None: known by the sources' word" is always there. Built: one entity's
  one type is changed, with a confirmation (`kg.tables.entity.retype` in `kg/kg-tables.md` owns that command;
  fichero/Tests/UI/general/Inspector/KGInspectorCRUDUITests.swift). Not built: several kinds at once; several
  entities; the None choice; the mark that it is the person's; the refusal of a model's account.
  *Test wanted:* test_entity_kind_change_is_audited.py, EntityKindsHeadTests.swift.
- `ontology.edit.types-in-the-table` — **[GAP]** (#7380, #1678) app. In the Entities table grouped by kind
  (`ontology.browse.is-a-table-of-what-is-used`) the rows of Your types are made, renamed, retired and merged in
  place by the commands of "What the person sees", each in the menu bar and the context menu
  (`affordances.commands.every-command-in-the-menu-bar`); Fichero's kinds and the sources' words cannot be edited
  and say why (`affordances.look.disabled-says-why`); empty, loading and error read as written. The Fichero Server
  already lists, adds and removes a project's types (`ontology.today.type-list-and-project-types`); the app calls
  none of it yet. a11y: `kg.types.table`, `kg.types.row.<id>`, `kg.types.menu.new`, `kg.types.menu.retire`,
  `kg.types.menu.merge`. *Test wanted:* OntologyTableEditTests.swift.
- `ontology.edit.retire-and-merge-keep-statements` — **[GAP]** (#7380, #1678) server. Retiring a type hides it from
  menus and changes no statement; merging one type into another re-points what used it and returns the count;
  both are audited, undoable and refused to a model's account (`proto.taxonomy.edits-keep-what-rests-on-them` is
  the same rule for category trees). *Test wanted:* test_type_retire_and_merge.py.

### Statement kinds, other names, outside authorities and their screens (PROPOSED 2026-12-15; #7493, #7819)

Added on the owner's instruction of 2026-12-15 that the taxonomy has this one home. These lines cover what the sections
above do not: the lists a person sees and edits for the kind and the certainty of a statement, an entity's other names,
the tie from a kind or category to an outside class, and a screen for each of them. They link and do not repeat
`kg/kg-confidence-and-provenance.md` (how sure a name, merge or link is, and who made it), `kg/kg-entity-inspector.md` and
`kg/kg-tables.md` (the alias lines) and `kg/kg-enrichment.md` (the authorities). The Fable audit of 2026-12-15
(`manager/audit-built-no-ux-2026-12-15.md`) was not readable from the worker's account: its items 6 (statement kinds and
certainty) and 7 (aliases) are taken from the manager's wording, and its KG section and top 10 were not read. The reviewer
checks these lines against it.

- `ontology.statement.kinds-are-a-list-the-person-sees` — **[GAP]** (#7819) the kinds of statement (`ClaimType`: fact,
  analysis, interpretation, argument, historiography, theory; `EpistemicStatus`: tentative, confirmed, rejected) are one
  list in the engine, each with whose voice it is (the source's or the historian's), read by the card, the Claims table, the
  MCP tool and the CLI. *Test wanted:* test_statement_kinds.py.
- `ontology.statement.certainty-in-words` — **[GAP]** (#7819) a statement carries one of five named levels (certain,
  probable, possible, doubtful, unknown), stored beside and never inside the engine's confidence; a person sets it, a model
  may propose it (dashed, counted when accepted) and never changes the statement's text; each level has one number for
  `certainty` (`source.sure.three-kinds`) and for the export. *Test wanted:* test_statement_kinds.py.
- `ontology.statement.edit-kind-and-certainty` — **[GAP]** (#7819) app. In the Claims table and on the entity card a person
  sets a statement's kind and its level from a menu, as one audited, undoable action, and reads both as words, never a bare
  number; a model's account is refused. a11y: `kg.statement.kind`, `kg.statement.certainty`. *Test wanted:*
  StatementKindAndCertaintyTests.swift, EntityTaxonomyUITests.swift.
- `ontology.names.other-names-edited-in-the-card` — **[GAP]** (#1688, #7819) an entity's other names, each with its language
  and script (`kg.one.names-not-aliases`), are added, edited, removed and made preferred in the entity card, as audited,
  undoable actions that are the same on the route, the MCP tool and the CLI (`kg.entity.alias-editing`,
  `kg.tables.entity.alias-editing` own the command). A rename that changes the name keeps the old one as an other name; merge
  and split move them. app. a11y: `kg.names.list`, `kg.names.add`. *Test wanted:* test_entity_other_names.py,
  test_entity_names.py, EntityOtherNamesTests.swift.
- `ontology.authority.map-a-kind-to-an-outside-class` — **[GAP]** (#1678, #4826, #7819) server. A kind, and a category in the
  project's tree, can each be tied to an outside class: a Wikidata class, a Getty AAT term, a CIDOC-CRM or Linked Art class;
  one per authority, made and confirmed by a person; a model only proposes, dashed. Uses `knowledge/authorities.py`.
  *Test wanted:* test_kind_authority_mapping.py.
- `ontology.authority.export-and-import-use-the-class` — **[GAP]** (#1678, #4826, #7819) server. The CIDOC-CRM, Linked Art
  and RDF exports write the mapped class of each entity (the default class of its kind when its category is unmapped, and
  the report says which were); an import looks the record's class up in the mappings and gives the kind and category, or,
  when none matches, leaves the entity with no kind and keeps the outside class as written. *Test wanted:*
  test_kind_authority_mapping.py.
- `ontology.screen.every-capability-has-a-control` — **[GAP]** (#7758, #7819) app. The Entities table grouped by kind lists,
  beside Fichero's kinds, Your types and the sources' words, the kinds of statement with their levels; Map to… (an outside
  class) is in its menu and the context menu of a kind or category row; Merge Into… on a category names how many entities move
  and confirms in a sheet; Change Kind… also moves an entity, or a selection, between categories in one undo. A test lists the
  engine routes of these lines and fails for any with no app control (Mac; iPad and iPhone read). a11y: `kg.types.menu.map`.
  *Test wanted:* EntityTaxonomyAvailabilityTests.swift, EntityTaxonomyUITests.swift.

Acceptance (for these lines). On a fixture, a historian sets a statement's kind to "interpretation" and its level to
"probable" and reads both as words; adds the other name "Gilde" (Dutch, Latin script) to an entity, renames it and finds the
old name kept; ties the category "Craft guild" to a Wikidata class and exports, and the export names that class; merges
"Craft guild" into another category, reads "3 entities moved", and undoes it.
Empty, loading and error read as in "What the person sees" above.

## Build order

The lines of 2026-11-21 and 2026-11-30 are built elsewhere and stay there:

| Lines | Built in |
|---|---|
| `ontology.kinds.small-closed-set`, `ontology.events.kinds-are-the-sections`, `ontology.model-proposes-no-kind` | `kg/people-and-lives.md` Step 1.2 (#7002) |
| `ontology.relations.one-list-the-person-extends`, `ontology.sources.categories-in-their-own-words` | `kg/people-and-lives.md` Step 1.5 (#7005) |
| `ontology.sources.mapping-is-a-persons-link`, `ontology.role.is-a-position-in-a-statement`, `ontology.browse.is-a-table-of-what-is-used` | `kg/people-and-lives.md` Step 4.2 (#7015) |
| `ontology.kinds.beyond-people`, `ontology.kinds.an-entity-has-a-set-of-kinds` | `kg/people-and-lives.md` Step 6.1 |
| `ontology.agency.any-kind-fills-the-agent-role`, `ontology.agency.recorded-as-stated-never-asserted` | `kg/people-and-lives.md` Step 6.2 |
| `ontology.things.categories-are-the-historians` | `../source/structured-data.md` Step 2.2 |

This spec's own steps follow. Server before app; each ships alone.

### Stage 1 — Hybrids, one life, and the screens

#### Step 1.1 — The lists as one answer; hybrids and the sources' word alone (#7377)
- Behaviours: `ontology.today.type-list-and-project-types`, `ontology.kinds.hybrid-is-first-class`, `ontology.kinds.source-category-stands-without-a-kind`, `ontology.kinds.concept-citation-other-are-folded`
- Tests: test_ontology_lists_route.py, test_hybrid_entity.py, test_concept_citation_other_are_folded.py
- Size: M

Server. Waits for `kg/people-and-lives.md` Step 1.2, which builds all eleven kinds as a set (owner ruling 2026-12-15,
#7819; it said "Steps 1.2 and 6.1" while the kinds beyond people were Step 6.1's). This step also moves a project's own
entity types of today into its category tree, as one audited, undoable migration; the stored spellings of the seven
types do not change.

#### Step 1.2 — One model of a life for every kind: record, page, band, relations, chain (#7378)
- Behaviours: `ontology.life.one-model-for-every-kind`, `ontology.life.band-and-chain-for-any-kind`
- Tests: test_life_model_any_kind.py
- Depends on: 1.1
- Size: M

Server. Waits for `kg/people-and-lives.md` Step 4.1 and `kg/things-and-their-lives.md` Step 2.1.

#### Step 1.3 — Kinds on an entity, what is missing: the three lines, whose word it is, several kinds changed with undo (#7379)
- Behaviours: `ontology.shown.kinds-on-the-entity`, `ontology.shown.whose-word-is-labelled`, `ontology.edit.kind-of-an-entity-with-undo`
- Tests: EntityKindsHeadTests.swift, test_entity_kind_change_is_audited.py
- Depends on: 1.1
- Size: M

App, with one server action. The Type column, the one-type filter and Change Type of one entity exist and stay
where they are (`kg/kg-tables.md`); this step adds only the "Not built" of its three lines.

#### Step 1.4 — The historian's types edited in the Entities table that exists, grouped by kind (#7380)
- Behaviours: `ontology.edit.types-in-the-table`, `ontology.edit.retire-and-merge-keep-statements`
- Tests: OntologyTableEditTests.swift, test_type_retire_and_merge.py
- Depends on: 1.3
- Size: S

Server actions, then app. No new view and no new sidebar row: the home is the Entities row and its table. Waits
for `kg/people-and-lives.md` Step 4.2 (the grouping and the counts).

### Stage 2 — Statement kinds, other names, outside classes and their screens (#7493, #7819)

#### Step 2.1 — Statement kinds and certainty in words
- Behaviours: `ontology.statement.kinds-are-a-list-the-person-sees`, `ontology.statement.certainty-in-words`
- Tests: test_statement_kinds.py
- Depends on: 1.1
- Size: S

Server.

#### Step 2.2 — Other names in the card
- Behaviours: `ontology.names.other-names-edited-in-the-card`
- Tests: test_entity_other_names.py, EntityOtherNamesTests.swift
- Depends on: 1.1
- Size: S

Server, CLI and MCP, then app.

#### Step 2.3 — Kinds and categories tied to outside classes, for import and export
- Behaviours: `ontology.authority.map-a-kind-to-an-outside-class`, `ontology.authority.export-and-import-use-the-class`
- Tests: test_kind_authority_mapping.py
- Depends on: 1.4
- Size: M

Server.

#### Step 2.4 — The screens for each of them
- Behaviours: `ontology.statement.edit-kind-and-certainty`, `ontology.screen.every-capability-has-a-control`
- Tests: StatementKindAndCertaintyTests.swift, EntityTaxonomyAvailabilityTests.swift, EntityTaxonomyUITests.swift
- Depends on: 2.1, 2.2, 2.3
- Size: M

App.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | the three lists, who may change each, roles as positions, source words kept | the files named above |
| MCP | y | the lists are read tools; a model's account cannot write one | `fichero-mcp/tests/test_mcp_generated.py` |
| Pure rule (Swift) | y | a historian's type is always marked as theirs beside the source's word; a hybrid's kinds in words | to write |
| Click-around (XCUITest, Mac) | y | the acceptance walk of "What the person sees" | to write |
| iPhone and iPad | y | the head lines read; Change Kind… from the action menu | to write |

## Rules set by the owner's answers

- The seeded list of relation types is the default; a person adds to it, and a historian's own type is always marked
  as theirs beside the source's word.
- The default kinds of event are the same for every project; a recipe may add its own event kinds.
- Things, nature and the spiritual are kinds of thing; an entity may have several kinds at once; any kind can be the
  agent of a statement, recorded as its source states it and never asserted by Fichero.
- Lives of things, of nature and of the spiritual, and of words and concepts, are built in `kg/people-and-lives.md`
  and `explore/concepts-and-terms.md`.
- (2026-11-30; superseded in part 2026-12-15, R47) The setup plan is the one stated exception to the rule that a model proposes no classes; a labelled
  proposal of membership in a category the person made is allowed and is not counted until accepted.
- (2026-12-15, R47) A model may add a category of things when nothing in the project's trees or its accepted
  starter trees fits, marked as the model's and proposed until a person decides; a project setting allows it
  freely (the default), only with approval, or never. Kinds stay closed; a person is never in a tree of things.
- (2026-11-30) Categories are trees of kinds; they apply to people too, as trees the person creates; a category
  about a person is the source's or the researcher's, labelled which.
- (2026-12-09) A hybrid may not include the kind person. The kind person is for human beings only; where the
  sources treat a human being also as a thing (a body kept as a relic), there are two records, the person and the
  thing, joined by a link a person makes (`kg.card.person-is-never-under-thing` stays whole).
- (2026-12-09) Kinds and types already have their home: the Library view of a project's entities and the rows in
  the sidebar. Nothing new is made for them; what is missing is added there
  (`ontology.browse.is-a-table-of-what-is-used`).
- (2026-12-09) A lineage or a kin group is an organisation whose category in the project's tree is "lineage" or
  "house"; it is not a new kind, and the closed list stays as ruled on 2026-11-30.
- (2026-11-30, taken as leaned) The engine's closed list of kinds of thing stays as it is; book, animal, crop and
  the like are categories in a project's own tree.

## Open questions for the owner

1. **What becomes of today's `concept`, `citation` and `other` types.** Ruled by the owner on 2026-12-13: the three
   are folded together ("The entity taxonomy, in one place", above; `ontology.kinds.concept-citation-other-are-folded`).
