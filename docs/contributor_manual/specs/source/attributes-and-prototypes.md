# Source Model — Attributes and prototypes: the kind of a node, its fields, and the cascade — Design Spec (#5365, #6282, #5636)

> Milestone: attributes-and-prototypes
> Manual: TBD — a section, "Kinds of record and their fields", telling a researcher that a project,
> a box, a folder or a page can be given a kind (a prototype), that the kind decides which fields the
> record has and which columns a table or an export shows, that a folder's kind passes down to what is
> inside it until something below says otherwise, and that every value says who set it.
>
> Design-led (Testing Constitution). **Status: PROPOSED** (2026-10-29). Written for the owner from his
> rulings of 2026-10-29, paraphrased: a template is a prototype's set of columns; a project, a folder,
> a subfolder and a page can each carry a prototype, a folder can change its prototype, and a chain is
> allowed (one prototype for the parent folder, another for its subfolders, another for its pages);
> the table view and the export use the effective prototype of the rows they show; values pass down
> app, library, folder, page, region, line, word, character, with an override at any level; the EAP
> listing preset is a prototype for digital folders. This is the FOUNDATION the catalogue workbook
> (`catalogue-export.md`), the catalogue table (`../ui/catalogue-table.md`), the structured-data sheet
> (`structured-data.md`) and the knowledge graph's folder attributes
> (`../kg/kg-entities-and-statements.md`, section D) build on. It iterates on what exists:
> `models/node_prototypes.py`, `models/prototype_schema.py`, `workflows/attribute_sources.py`, the
> `document.assign_prototype` action and the `classifications` routes.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built. Each line
names its test.

## Why its own spec

Three specs each say part of this and none owns it. `structured-data.md` owns the question set (a
prototype's typed fields and the extraction that fills them). `cataloguing.md` lists
`catalogue.fields-on-prototypes` and `catalogue.fields-cascade` in two lines. `finding-documents.md`
owns how a run PROPOSES a kind. `languages-scripts-signs.md` owns one cascade (language, script,
direction) and says its merging rule "is the prototype system's". What nobody says is the whole:
what a prototype is to a node, how a node gets one when nobody assigned it, how a value is found
when the node does not hold it, and how a set of columns follows from all that. That is one
foundation, so it gets one spec, and the three surfaces read it instead of repeating it.

## Words

- **Node**: anything in the tree: the always-there project, a box, a folder, a page, a region, a
  line, a word. All are `Document` rows with a `parent_id`.
- **Prototype**: a kind of node (court case, letter, EAP digital folder, muster entry). It is a
  `ClassificationValue` in the `document_prototype` dimension with a `parent_key` and `attributes`:
  typed declarations (`prototype_schema.py` `AttributeDecl`: type, role, default, options, required,
  the question wording, the label, examples). A prototype's own declarations override its parent
  chain's, root to leaf (`node_prototypes.resolve_prototype_attributes`).
- **Field**: one declared attribute of a prototype, by its stable key. A node of that kind has it,
  filled or empty.
- **Value**: what a node holds for a key, in `Document.attributes`. Its **source** is in
  `metadata.attribute_sources` (a person; or a machine with its tool, step, run, model, what it said
  and what it cited), and a machine's value may be a **proposal** a person accepts or rejects
  (`metadata.proposed_attributes`).
- **Effective prototype** of a node: its own, else the one it inherits (below).
- **Effective value** of a key on a node: its own, else the one it inherits, else the declaration's
  default (below). Every effective value says where it came from.
- **Template**: a prototype's columns: its fields in declared order, with their labels and
  instruction lines, plus the computed columns the prototype declares. The export writes a template;
  the table shows one. One collection (a project, or a box that is a collection) carries one, so
  "one template per collection" is the collection node carrying the prototype.

## Intent (the design)

A person gives a box the kind "EAP digital folder" once. Every folder in the box is now a row with
the thirteen EAP columns, in Spanish with the funder's English above, and the export writes exactly
those. One folder in the box is not a court file but a bundle of letters: they change that folder's
kind to "Letter bundle" and its row shows the letter columns, the rest of the box unchanged. The
pages inside a court file carry the kind "Court page" because the court-file prototype says so,
without anyone assigning it page by page; a page that is a map inside the file is set to "Map" by
hand and keeps it. The archive's reference, set once on the box, appears on every row beneath it,
greyed, marked "from Caja 12", until a folder states its own. In the Inspector every value says
"set here", "from <ancestor>", "default of <prototype>", "Fichero (<model>)" or a person's name, and
a person's value is never written over by a run. Nothing here calls a model.

It lives in the engine: `models/node_prototypes.py` (the inheritance walk, gaining the node-level
walk), `models/prototype_schema.py` (the declarations, gaining order, the per-language labels, the
computed sources and the two "for the nodes beneath" declarations), `workflows/attribute_sources.py`
(sources and proposals, unchanged in shape), `api/routes/document/documents.py`
(`effective-attributes`, gaining the walk and the origin per value; `document.assign_prototype`),
`api/routes/document/classifications.py` (the prototype routes and the audited
`classification.create` / `.patch` / `.delete`), and shipped prototypes under
`fichero-server/src/fichero_server/resources/`. The app's prototype editor
(`fichero/fichero/Views/Prototypes/PrototypeEditorSheet.swift`) and Inspector show what the engine
resolves. No rule lives in Swift.

## Prior art / best practices (don't invent from scratch)

- **Tinderbox prototypes.** A note's attributes come from its prototype; a prototype can have a
  prototype; a container's `OnAdd` and its prototype decide what a new child looks like; an
  inherited value shows greyed until the note sets its own. Fichero's prototypes already follow the
  first two (`node_prototypes.py`); this spec adds the third and the fourth.
- **CSS and the languages cascade.** The nearest ancestor's value wins, a node overrides for itself
  and what is beneath it, and the resolver says which rule fired. `languages-scripts-signs.md`
  ratified this walk (app, project, folder, document, page, region, line, word, character) and named
  its merging rule as the prototype system's; one resolver answers for both.
- **ISAD(G) multi-level description.** Information is given at the highest level it applies to and
  not repeated below (the rule of non-repetition); a lower level inherits what the level above
  states. The value cascade is exactly that rule made mechanical.
- **Fichero's own rulings honoured, not restated.** Logic in the engine; a run proposes a kind, a
  person assigns it (ruled 2026-10-08, `finddocs.*`); a person's value outranks a machine's
  (`attribute_sources`); one audited action per capability; iterate on `node_prototypes.py`, never a
  second prototype system.

## What exists today (verified 2026-10-29)

- A prototype is a `ClassificationValue` (`models/knowledge.py`), dimension `document_prototype`,
  with `parent_key` and typed `attributes`, created, patched and deleted through the audited
  classification actions and validated at save (`_validate_prototype_schema`). Built-ins are
  read-only. **[OK]**
- `resolve_prototype_attributes` merges a prototype's parent chain root to leaf and raises on an
  unknown key or a cycle. `GET /api/classifications/resolved/{key}` returns the declarations and
  defaults. **[OK]**
- A node has one `prototype_key`, set by `document.assign_prototype` (PUT
  `/api/documents/{id}/prototype`; null clears it), which also stamps the source of the key
  `prototype` in `attribute_sources`. A run proposes a kind through `attribute_sources.propose_prototype`;
  accept and reject are audited actions. **[OK]** (#1377, #5600)
- `GET /api/documents/{id}/effective-attributes` returns the prototype's declarations and the
  defaults overlaid with the node's OWN attributes. It does not walk the ancestors and does not say
  where a value came from. **[OBSOLETE]** superseded by `proto.value.set-inherited-default-empty` (#5365), which walks ancestors and returns each value's origin.
- Declarations have no order (a dict), one label, no language, no computed source and nothing about
  the nodes beneath. The dataset sheet shows a folder's children by the children's prototype
  (`defaults_by_prototype`), columns per window. **[OBSOLETE]** superseded by `proto.template.labels-per-language-and-order` and `proto.kind.declared-defaults-for-beneath` (Step 1.1), which give declarations order, labels per language and the nodes beneath.
- `attribute_sources` records who set each value and holds proposals; a run never writes over a
  person's value or an unclaimed one (`machine_may_set`). **[OK]**

## The design

### 1. Where a node's prototype comes from

A node's effective prototype is found in this order, and the answer says which rule gave it:

1. **Its own** `prototype_key` ("set here", with its source: a person, or an accepted proposal
   naming the run).
2. **Inherited by level.** A prototype may declare what the nodes beneath a node of its kind are
   by default: `subfolders: <prototype key>` and `pages: <prototype key>` (and, for a page's kind,
   `regions`, `lines` as the same mechanism; `structured-data.md`'s `entries` is the page-level case
   of this and keeps its name). Walking up from the node, the first ancestor whose effective
   prototype declares a default for the node's level gives it ("from <ancestor>'s kind"). A folder
   inside a folder is a subfolder; a page anywhere beneath is a page; so a box with kind "EAP box"
   whose prototype says `subfolders: eap_digital_folder` makes every folder beneath it an EAP digital
   folder, at any depth, until a folder of its own kind says otherwise for what is beneath it.
3. **None.** Today's behaviour: no declarations, the node's own attributes only.

A node that sets its own prototype breaks the chain for itself AND restarts it for what is beneath
it: the folder set to "Letter bundle" gives its pages what the letter-bundle prototype says, not what
the box says. Clearing a node's own prototype (null) makes it inherit again. The project (the
always-there root) is a node like any other and may carry a prototype; the app level is the shipped
defaults and nothing else.

### 2. Where a value comes from

The effective value of a key on a node is found in this order, and the Inspector, the table and the
export each say which rule gave it:

1. **Set here**: the node's own `attributes[key]`, with its source (a person's name; "Fichero
   (<model>)" for a machine's; "proposed" when it is a proposal nobody answered).
2. **Inherited**: when the declaration is marked `inherits: true`, the nearest ancestor's effective
   value for that key ("from Caja 12"). Only declared-inheriting keys walk up: a title, a date, a
   page count and the people named never inherit; an archive reference, a language, a cataloguer,
   a rights statement and a `Tema` do. The declaration decides, not the reader.
3. **Default of the prototype**: the declaration's `default` ("default of EAP digital folder").
4. **Empty**.

Setting a value on a node is the existing `document.update` (audited, undoable, person-stamped). An
inherited or default value is never copied down into the node's attributes: it is resolved on read,
so a change above shows below at once and a person's override is the only thing stored. A list
value (people, places) does not merge with the ancestor's; it overrides or inherits whole.

The language, script and direction cascade of `languages-scripts-signs.md` is this walk with those
three keys; `llm/language_policy.py` is the resolver both call (`source.resolve.one-cascade`).

### 3. A template is a prototype's columns

- A **column** is one of the prototype's fields (an `attribute:<key>` column: its label per language,
  its type, its join string for a list, its date format) or a **computed column** the prototype
  declares with a `source` from a fixed vocabulary and no stored value: `folder.name`,
  `folder.first_file`, `folder.last_file`, `folder.page_count`, `folder.path`, `description`,
  `problems`, `cataloguer`. The vocabulary and what each produces are defined once, in
  `catalogue-export.md` ("Where each column comes from"); a computed column is read-only everywhere.
- **Order** is the declaration's `order` (an integer; declarations without one follow in key order
  after those with one). A template's columns are the effective declarations in that order.
- **Labels, instructions and vocabularies per language.** A declaration's `label` becomes
  `labels: {<language>: <text>}` with the old single label kept as the project's metadata language
  (`catalogue.folder-description-fields`); it gains `help: {<language>: <text>}`, the instruction a
  cataloguer reads under the heading, and a `select` or `multi_select` declaration's `options` gain a
  label per language too (a controlled list such as the team's Tema terms, English beside Spanish,
  is one vocabulary with two labels, stored once on the prototype). A header row of a table or an
  export is one language's labels; an instruction row is the `help` texts; the EAP preset carries two
  label languages and the instruction row, and the export writes all three rows. A label is never
  the key. A list declaration also carries `join` (the string between values, "; " or "|") and, for
  people, `name_order` (as written, or surname first "Apellido, Nombre"), so a sheet's conventions
  are template data.
- **A scope's template.** The table and the export show rows (folders, or a prototype's units) from
  a scope. The template is the effective prototype of the rows: when every row has the same
  effective prototype, its columns; when they differ, by default the UNION: the columns of each
  prototype in order of the first row that has it, each row filling the columns its own prototype
  has and leaving the rest empty, with the prototype's name as a group heading in the table. A person
  may narrow that for a scope (a per-scope column choice: which columns, or which kind's columns, are
  shown and exported; saved with the scope like a saved view, never a change to any prototype). The
  design aim is that mixed scopes are rare: kinds that share columns do so through a common parent
  prototype (a letter and a court file are both children of `eap_digital_folder`, adding fields, not
  replacing them), so the union is the parent's columns plus a few, and the shipped prototypes are
  built that way. "Todos los atributos" (every `catalogue_*` key seen, alphabetically) is what rows
  with NO effective prototype get, and stays today's export.
- **Changing columns changes the prototype.** Hiding, renaming, reordering or adding a column in the
  table's column menu is the audited `classification.patch` on the rows' effective prototype. A
  built-in prototype is read-only: the first change makes a project-owned prototype whose
  `parent_key` is the built-in, assigns it where the built-in was (the node that carried it, which
  may be the project), and the change lands on the child. The built-in is never edited in place; the
  child inherits every later fix to the built-in it did not override. ⌘Z undoes the patch.

### 4. The shipped prototypes

Shipped as JSON under a new folder, fichero-server/src/fichero_server/resources/prototypes (to write), loaded as built-in
`ClassificationValue`s on open, read-only, migrated forward by key when a shipped file changes:

- **`eap_box`**: a box or project of EAP digital folders: no fields of its own but
  `subfolders: eap_digital_folder`; the archive reference and the cataloguer name declared
  inheriting, so set once on the box they appear on every row.
- **`eap_digital_folder`** ("EAP / Catalogación básica"): the thirteen columns of
  `catalogue-export.md`, in that order, both labels and the instruction line per column, the date
  format `d/Mes/aaaa` at the date's precision with Spanish month names in the declaration, places and
  people joined "|", people surname first, subjects a `multi_select` over the shipped Tema vocabulary
  (the team's subject list as the default, 99 terms, English with Spanish where the team gave one, the other 75 terms' Spanish labels still to be given; a project edits its own copy), the original reference and the cataloguer declared
  inheriting. A folder's pages: `pages: eap_page` (no fields; the page's own attributes). This is the
  preset the owner named, and it reproduces the revised sheet of the team's workbook from attributes
  alone (`catalogue-export.md`, "What the team's workbook taught").
- **`eap_digital_folder_en`** ("EAP (English only)"): parent `eap_digital_folder`, one label
  language, the funder's nine columns only.
- The existing built-ins (`finding-documents.md`'s kinds: Sentencia, Carta, Telegrama …) stay and
  gain nothing but `order` on their fields.
- **Record kinds of the colonial property records (DRAFT; #8364).** Four kinds ship as prototypes with their fields:
  an auction record (lot, item, appraised value, buyer, price paid, date, notary, witnesses), an accounts entry (date,
  payer or payee, concept, amount, currency, folio), an inventory line (item, quantity, weight or measure, condition,
  place) and an archival description. The letter kind already ships. The kind of a folder is proposed and a person
  accepts it; a run never assigns one. *Not built:* the four. The spec line is `source.records.shipped-record-kinds`
  ([GAP]). *Open:* `structured-data.md` Step 2.8 lists the letter among its four and gives no archival description, so
  the field lists here are the ones that step gives for the three kinds named above and need the owner's check.
- **A person held in slavery is not a record kind or a status field.** A person's enslavement is an event the source
  asserts (`kg.card.enslavement-is-an-event-the-source-asserts`), with the person in their own card. It is never a
  value of a kind, a casta or a status field on that card, and never a category membership of a person. The status
  and casta wording of the colonial records is NOT drafted here: no owner wording for it is in this repository yet,
  so it waits for the owner's text.

A recipe may carry prototypes (`catalogue.recipes-ship-prototypes`, `structured.schema.recipes-ship-sets`)
and the onboarding of a project may assign one to the project node; neither is in this build order.

### 5. What a run may do

Unchanged from `attribute_sources`: a run writes a value only into an empty key nobody set or a key
a machine set; it proposes a kind and never assigns one; a person's value or kind is never written
over, and an accepted proposal is the person's. A run reads the effective prototype of the node it
works on (so the Catalogue stage's optional fields are the folder's effective declarations, and a
table extraction asks the questions of the unit's effective prototype), never only the node's own key.

### 6. Tags and colour labels: attributes everyone sees (owner 2026-11-30)

A person marks items the way the Finder does: a coloured label and any number of named tags, seen
wherever the item shows (the sidebar, an item list, the canvas, the Inspector) and usable to find and
filter. They are attributes, so they live in this spec and its one value walk, not in a second system.

- **A tag is a project word with an optional colour.** The project keeps its tag list (name, colour,
  order) beside its prototypes' vocabularies. The colours are the Finder's seven (red, orange,
  yellow, green, blue, purple, grey) drawn with the system colours, so they read the same in light
  and dark mode. A new project starts with the seven colour tags, named for their colours in the
  project's language, as the Finder does; a person renames them, adds more, or removes one.
- **An item's tags are one attribute, `tags`**, a list of tag names, on any node: a folder, a
  document, a page, a region. It is set through the audited action layer (one `node.set_tags`
  action: add, remove, replace), so it is undoable, shows in the record of who set what, and reaches
  the app, the CLI and the MCP tools through the one generated route. A run never sets tags unless a
  recipe step is told to propose them, and a proposal is the person's only when accepted (section 5).
- **The colour label is the item's first coloured tag**, as in the Finder: no separate colour field.
- **Tags do not pass down by default.** A tag on a folder marks the folder, not what is inside it (the
  Finder's rule). Filtering by a folder's tag can include what is inside it on request.
- **The star stays as it is** (`is_starred` on a document; a star at a place on the page is a region
  mark). It is not a tag.
- **Where they show.** Sidebar and item-list rows: the coloured dots trailing the name, overlapping
  when there are several, as in the Finder. Canvas cards: the same dots in the card's corner, plus a
  thin tinted edge in the label colour. Inspector: a token field of tags with completion from the
  project's list. Context menu and Edit menu: "Tags..." with the seven colour circles on one line, as
  the Finder's menu has, and the item's current tags checked. The sidebar gains a Tags section listing
  the project's tags; choosing one shows every item with it. Search takes `tag:<name>`.
- **Shared libraries** carry tags with the item; a person's tag is theirs in the record.

### 7. A card: the prototype on an entity (owner 2026-11-30)

The owner's question: a diary page becomes its entries, each a record with a kind's fields; can an entity (an
auctioned object, a buyer, a book) have a record of the same sort, a **card**, with the fields its kind declares,
filled from the sources with confidence and citations? Yes, and with no second record system: a card is this spec's
machinery with an entity as the holder in place of a node.

- **One tree of kinds.** A prototype says what it describes: `describes: node` (today's meaning, the default) or
  `describes: entity`, and for an entity which of the engine's kinds of thing it is a kind of (person, place,
  organisation, thing, work; `../kg/ontological-layer.md`). It is the same `ClassificationValue` in the same
  `document_prototype` dimension, with the same `parent_key` chain, the same declarations and the same editor. A
  node cannot take an entity's kind nor an entity a node's; the assignment is refused with words.
- **The entity is the holder (ruled by the owner, 2026-11-30: the card lives on the entity record, one place,
  versioned, one query for cards and tables).** `KnowledgeEntity` gains what a node has: `prototype_key`, `attributes`, and in its
  metadata `attribute_sources` and `proposed_attributes`, in the same shapes. `resolve_prototype_attributes`
  resolves the declarations, the value walk gives own, default or empty (an entity has no folder above it, so
  nothing is inherited; a part does not inherit from its whole), `attribute_sources` records who set each value
  and holds proposals, and `machine_may_set` keeps a run off a person's value. The card is not a table, an artifact
  or a node beside the entity: `kg.one.entity-is-the-record` stays true, the record gains fields.
- **Three sorts of field on a card**, all declared the same way:
  1. **stated**: a person fills it (a comment, a corrected display form);
  2. **asked**: the declaration has `ask`, and a run answers it from the entity's own evidence (below);
  3. **computed**: the declaration has a `source` from a fixed vocabulary that reads the entity's record and stores
     nothing: `names.as_written`, `rows.count`, `rows.first_date`, `rows.last_date`, `rows.sum:<field>` (per unit
     system, never across), `statements.count:<event kind>`. Read-only everywhere, like a folder's computed columns.
- **Asked from the entity's own evidence.** For an asked field the run is given the lines the entity's mentions,
  linked rows and statements rest on, with their segment ids, and nothing else: no other page, no outside source.
  The answer is `{value, words, status, confidence}` as for a row (`structured.extract.schema-constrained`), the
  words are found on those lines and cited to a segment and a span, and "the sources do not say" is the status
  `not_found`, which is the expected answer to most questions about where a thing was made or who owned it before.
  An answer is a proposal until a person accepts it. Nothing from a model's general knowledge is ever a value: a
  fact from an outside authority arrives only as that authority's claim, labelled, through a confirmed link
  (`kg.authority.data-comes-in-as-claims-with-their-source`).
- **A row and a card are two holders, not two systems.** The entry node holds what one line of one source says
  (this sheet, 9 pesos, to this buyer). The card holds what the project knows of the thing or the person across
  every line that names it. A row points at its cards through `entity_ref` fields
  (`structured.link.entry-fields-name-cards`); a card lists its rows.
- **What it retires.** The person and place fields the graph spec declared one by one (`kg.attr.person-fields`,
  `kg.attr.place-fields`) are the declarations of the shipped `person` and `place` kinds; the Personas and Lugares
  sheets are those kinds' templates. Their text stays in `../kg/kg-entities-and-statements.md`; they are built as
  prototypes, not as columns on the entity table.

### 8. Categories are trees of kinds, for things and for people (ruled by the owner, 2026-11-30)

A project sorts what it studies. For things: textiles and linens, furniture, books, land, religious and sacred
objects, tools, art, animals, plants and crops, and beneath them sheets, shirts, candle holders, chalices. For
people: gender, sex, race, class, rank, occupation, injury and the like, in whatever terms the project's question
needs. Each is a **tree of kinds**: a category is a prototype with a parent, a sub-kind inherits its parent's
card fields and adds its own, and "the questions per category" are the effective declarations of the kind. A query
on a category includes its sub-kinds. Plain descriptors that change nothing about what is asked (colour, condition,
material) stay lists on a `select` field (`structured.schema.vocabulary-with-mapping`), as the Tema list is.

- **The person makes the trees; nothing ships into a project.** A category exists because a person made it or
  accepted it. There is no shipped starter tree. Trees are built in the Recipe Designer: "Describe what you want"
  proposes a tree in the project's own language and from its own material (a Spanish colonial inventory's tree is
  not another archive's), as part of the setup plan the person accepts or edits before anything runs
  (`structured.setup.described-makes-a-full-plan`). A small library of generic, language-neutral starter trees may
  be OFFERED there to pick from; none is applied unasked. That plan is the ONE stated exception to the rule of
  2026-11-21 that a model proposes no classes; nowhere else does a run create, rename, move, merge or retire a
  category (`ontology.model-proposes-no-kind`). Afterwards the person edits the tree through the audited
  classification actions, each undoable. **Superseded in part on 2026-12-15 (R47 of
  `../kg/entities-things-and-places.md`):** a model may add a category of things when nothing fits and the
  project's setting allows it, marked as the model's and proposed until a person accepts, renames, merges, moves
  or deletes it; and branches of a published vocabulary are offered as starter trees
  (`etp.taxonomy.starter-trees-from-a-vocabulary-are-offered`).
- **A period's seeded tree is offered, never applied (DRAFT; #8361).** The colonial property and religious tree
  (religious house, hacienda or estate, parish, chapel; priest, brother, administrator, royal official, bidder or buyer,
  enslaved person; body; object or lot, book or work; money amount; measure; office; devotion or image) is a starter
  tree in the starter library above. A project takes it only by accepting it; a proposal for an entity never defaults
  to `other`. `kg/kg-entities-and-statements.md` `kg.review.taxonomy-for-colonial-property-and-religious-records` owns
  the test and the [GAP] line.
- **Edits keep what rests on them.** Renaming keeps the key. Moving a category changes which fields its members
  inherit: a value of a field the new parent chain does not declare is kept on the entity and shown as "no longer
  asked", never dropped. Merging two categories repoints their members and children in one action and remembers the
  old key. Retiring hides a category from pickers and changes no entity.
- **An entity may be in several categories.** An altar linen is a textile and a liturgical object. The entity holds
  a set of **memberships**, each `{category, state: proposed | accepted | rejected, by, basis, cites}`; its
  `prototype_key` stays the kind that says what sort of entity it is (a thing, a person). Its card shows the fields
  of every category it is in, merged: a field named by two categories is shown once (the declaration of the
  category they share nearest the root, else of the membership accepted first, and the card says which). A query on
  any of its categories includes it; a count by category therefore counts memberships, and the table says so beside
  the total of distinct entities.
- **A run may propose a membership, never a category.** Membership in a category the person made may be proposed
  by a labelled method: a rule the person wrote ("the source's word *sabanas* is Sheets"), or a model, only where
  the model can (it says "cannot tell" and proposes nothing rather than guess). A proposal is labelled proposed and
  is in no count until a person accepts it. The source's own word is always kept beside the category and never
  replaced by it.
- **Categories about people say whose they are.** A membership of a person carries its `basis`: **the source's**
  (a source applies that word to that person; the words and their line are cited, and the label is that source's
  claim) or **the researcher's** (the historian's own grouping, marked as theirs, with the passages it rests on).
  The two are never merged, every view and export that shows one says which it is, and a run's proposal of a
  researcher's category for a person is shown as a proposal about the researcher's scheme, never as a fact about
  the person. A person is never placed in a tree of things (`kg.card.person-is-never-under-thing`). This replaces,
  for memberships a person accepts, the earlier line that Fichero assigns no category to anyone: Fichero still
  decides nothing; it proposes into the person's own scheme and says whose the category is.
- **Accepted memberships teach.** Every accepted, corrected and rejected membership is a labelled row (the
  entity's evidence lines, the category, who decided) for a classifier trained later through the one trainer and
  adopted only behind the bar (`../compute/distillation.md`, `distill.scale.everyday-corrections-are-data`,
  `distill.adopt.within-bar`); until one is adopted the proposals come from the chosen model.
- **Browsing.** The taxonomy browser is a tree as a table: each kind, how many entities are in it and beneath it,
  how many rows name them, the sum of their amounts per unit system (things only), each number opening to its rows
  (`ontology.browse.is-a-table-of-what-is-used` drawn as a tree). It is also where a tree is edited.

## What the person sees

For the card (section 7) and the trees of categories (section 8). The steps that build these screens are
`structured-data.md` Steps 4.1 and 5.2.

- **Where it opens.** A card is shown wherever its entity is: in the Inspector when an entity is selected (in the
  Entities table, on a row's `entity_ref` cell, on a mark of a map or a node of a network), and at the head of the
  entity's life page in the Reader. The taxonomy browser opens from the sidebar's Categories row under a project,
  and from a card's category chips. The setup plan that proposes a tree opens in the Recipe Designer's "Describe
  what you want" step.
- **A card.** One row per field: its label, its value, the cited words beneath, and a mark for its state (accepted,
  yours, proposed, the sources do not say). Proposed values sit together under "Proposed, not checked" with Accept,
  Correct, Reject and Not found. The entity's categories are chips, each saying whether it is proposed and, for a
  person, whether it is the source's or the researcher's; a field that two categories name is shown once.
  Selecting a field lights its words in the Source view.
- **The taxonomy browser.** A tree as a table: each category with the count of entities in it and beneath it, the
  rows that name them and, for things, the sum of their amounts per unit system; New, Rename, Move, Merge and
  Retire in the row menu and the pane's toolbar; a category about people shows whose it is.
- **Empty.** An entity with no kind shows its name and "No kind yet", with Set kind. A kind with no fields shows
  "This kind asks nothing yet" and opens the kind's editor. A project with no tree shows an empty browser that says
  no categories exist until you make or accept one, with three ways on: describe what you want, pick a starter
  tree, or New Category. A category with no members shows 0 and is not hidden.
- **Loading.** A card draws its stored values at once; a computed field (`rows.count`, `rows.sum:<field>`) shows a
  loading mark in its own row until the engine answers, and the rest of the card stays usable. While a step is
  answering a card's questions, the fields being asked say "being read" and keep their last value. The browser's
  counts load per level as it is opened.
- **Error.** A field whose question could not be answered says so in its row with the step's reason and a way to
  ask again; nothing is shown as a value. A refused action says why in words where it was tried: a person given a
  category of things, a node given an entity's kind, a run's account creating a category. If the engine cannot be
  reached, the card and the browser keep what they last showed, marked as not current, and no edit is accepted
  until it is back.
- **Acceptance.** On a scratch project with one thing, one book and one person from the worked example of
  `structured-data.md`: selecting the thing shows its card with a proposed category and a cited price; Accept moves
  both out of "Proposed, not checked" and ⌘Z puts them back; adding the thing to a second category shows the merged
  fields once; the person's card shows a source's label with its line and refuses a category of things with words;
  the browser of a new project is empty and offers the three ways on. *Tests (to write):* EntityCardSectionTests.swift,
  TaxonomyBrowserTests.swift, and a click-around under `fichero/Tests/UI/` when Step 4.1 is specified for the app.

## Behaviors

- `proto.kind.own-and-inherited-by-level` — **[OK]** (#5365, #6282) a node's effective prototype is
  its own `prototype_key`, else the first ancestor's effective prototype that declares a default for
  the node's level (`subfolders`, `pages`, `regions`, `lines`, `entries`), else none; a node's own
  kind restarts the chain beneath it; clearing it inherits again; the resolver returns the rule that
  fired and the ancestor. Test: fichero-server/tests/unit/models/test_prototype_cascade_kind.py.
- `proto.kind.declared-defaults-for-beneath` — **[OK]** (#5365) a prototype's attributes may declare
  `subfolders`, `pages`, `regions`, `lines` as prototype keys; an unknown key or a cycle through them
  is refused at save with words; `entries` keeps its meaning. Test:
  fichero-server/tests/unit/models/test_prototype_schema.py.
- `proto.kind.assign-and-propose-unchanged` — **[OK]** (#1377, #5600) `document.assign_prototype` sets
  or clears a node's own kind and stamps its source; a run proposes a kind and a person accepts or
  rejects it; a person's kind is never proposed over. Tests:
  `fichero-server/tests/unit/api/test_routes_documents.py::TestDocumentPrototypes`,
  `fichero-server/tests/unit/api/test_mutation_audit_lock.py`.
- `proto.value.set-inherited-default-empty` — **[OK]** (#5365, `catalogue.fields-cascade`) the
  effective value of a key is the node's own, else the nearest ancestor's effective value when the
  declaration says `inherits`, else the declaration's default, else empty; `effective-attributes`
  returns per key `{value, origin: here|inherited|default|empty, from: <node id or prototype key>,
  source}`; a non-inheriting key never walks up; nothing inherited is stored on the node. Test:
  fichero-server/tests/unit/api/test_effective_attributes_cascade.py.
- `proto.value.one-resolver-with-language` — **[PARTIAL]** (#5517, `source.resolve.one-cascade`) the value walk and the direction cascade share ONE ancestor walk (`node_prototypes.nearest_ancestor`); `llm/language_policy.resolve_language`'s language rung still reads its own document/project rungs and is not yet a declared `inherits` key. Spec text: the
  language, script and direction cascade and the attribute value cascade are one walk in one
  resolver; a value set on a folder resolves for its pages through the same call the language does.
  Test: fichero-server/tests/unit/llm/test_language_cascade_levels.py.
- `proto.value.sources-unchanged` — **[OK]** (#5600) a run writes only an empty or machine-set key,
  a person's edit through `document.update` makes the key theirs, a machine value names its tool,
  step, run, model and what it said; a proposal is answered as one audited action. Tests:
  `fichero-server/tests/unit/workflows/test_attributes_cite.py` (and the `structured.cite.*` tests).
- `proto.template.columns-are-the-prototype` — **[OK]** (#6282) a template is the effective
  declarations of a prototype in `order`, each an attribute column (labels per language, type, join,
  date format) or a computed column with a `source` from the fixed vocabulary; the template of a
  scope is the effective prototype of its rows, the union in first-seen order when they differ (a
  column a child prototype inherits from a shared parent appears once), and "every catalogue key,
  alphabetically" when they have none. Test: fichero-server/tests/unit/models/test_prototype_template.py.
- `proto.template.per-scope-column-choice` — **[OK]** (#6282) a person may narrow a scope's columns
  (hide columns, or show one kind's columns only); the choice is saved with the scope as a view, not
  on any prototype, the export of that scope follows it, clearing it returns to the union, and ⌘Z
  undoes it. Test: fichero-server/tests/unit/api/test_scope_column_choice.py.
- `proto.template.labels-per-language-and-order` — **[OK]** (#6282) a declaration carries
  `order`, `labels: {language: text}`, `help: {language: text}`, `join`, `name_order`, `format`,
  `inherits`, per-language labels on `options` and, for a computed column, `source`; the old single
  `label` reads as the metadata language's; a label is never shown as the key when one exists. Test:
  fichero-server/tests/unit/models/test_prototype_schema.py.
- `proto.template.edit-copies-a-builtin` — **[OK]** (#6282) a column change on a built-in prototype
  makes a project-owned child with `parent_key` the built-in, assigns it where the built-in was and
  lands the change on the child; the built-in is unchanged; later changes patch the child; ⌘Z
  undoes the patch and, the first time, the copy and the assignment together. Test:
  fichero-server/tests/unit/api/test_prototype_edit_copies_builtin.py.
- `proto.shipped.eap-prototypes` — **[OK]** (#6282) `eap_box`, `eap_digital_folder` and
  `eap_digital_folder_en` ship as JSON, load as read-only built-ins on open, migrate forward by key,
  and `eap_digital_folder`'s declarations are the thirteen columns of `catalogue-export.md` in that
  order with both labels, the instruction lines, the "|" joins, surname-first people, the Tema
  vocabulary (the team's default list, editable per project), the date format and the month names. Test:
  fichero-server/tests/unit/models/test_shipped_prototypes.py.
- `proto.runs.read-the-effective-prototype` — **[PARTIAL]** (#6087, #5636) the Catalogue stage's optional
  fields and the table extraction's questions come from the node's EFFECTIVE prototype, not its own
  key alone, so a folder beneath an `eap_box` is asked the EAP fields with no assignment of its own. Built: the stage fills a folder's EFFECTIVE prototype's declared fields (no prototype: today's fixed set) and the table step finds its units by the effective kind; the stage's prompt still names the fixed fields, so a prototype's own extra field is not yet asked.
  Test: fichero-server/tests/unit/recipes/test_catalogue_stage_reads_effective_prototype.py.
- `proto.app.inspector-says-where-from` — **[OK]** (#5365) the Inspector shows each field's value
  with its origin in words ("set here", "from Caja 12", "default of EAP digital folder", "Fichero
  (<model>)", a person's name), greys an inherited or default value, and lets a person set the node's
  own kind or clear it. Test: fichero/Tests/Unit/general/Views/Inspector/EffectiveAttributesOriginTests.swift.
- `proto.entity.card-is-the-prototype-on-an-entity` — **[PARTIAL]** (#5365, #5380 → #NEW-4) (ruled 2026-11-30: on the
  entity record) a prototype declares what it
  describes (a node, or an entity of a named kind of thing); an entity carries a `prototype_key` set or cleared by
  one audited action and resolved by `resolve_prototype_attributes`; assigning a node's kind to an entity, or an
  entity's to a node, is refused with words; no table, artifact or node holds a card apart from the entity. Code
  today: `KnowledgeEntity` (`models/knowledge.py`) has no `prototype_key` and no `attributes`.
  *Test (to write):* test_entity_card_prototype.py.
  *Built (structured-data Step 2.1, slice 1):* the entity carries `prototype_key` (`EntityCard` in `models/knowledge_prototypes.py`, which `KnowledgeEntity` takes), kept across a save and a reload, and the resolver reads its card; tests/unit/db/test_entity_card_prototype.py. *Not built:* the one audited set-or-clear action, the refusal of a node's kind on an entity and of an entity's kind on a node, and `attributes`.
- `proto.entity.values-and-sources-as-on-a-node` — **[GAP]** (#5600 → #NEW-4) an entity's field values live in its
  `attributes`, each with its source and its proposals in the shapes `workflows/attribute_sources.py` gives a node;
  a run never writes over a person's value; the entity's effective attributes return per key `{value, origin:
  here|default|empty, source}`; a computed field (`names.as_written`, `rows.count`, `rows.first_date`,
  `rows.last_date`, `rows.sum:<field>`, `statements.count:<event kind>`) is resolved on read and stored nowhere.
  *Test (to write):* test_entity_card_values_and_sources.py.
- `proto.entity.questions-answered-from-the-evidence` — **[GAP]** (#5636, #5340 → #NEW-7) a step answers a card's
  asked fields from the lines the entity's mentions, linked rows and statements rest on and from nothing else; each
  answer has a value, the words found on those lines (cited to a segment, a reading and a span), a status (found,
  not found, illegible, ambiguous) and the model's self-report kept apart; an answer whose words are on none of
  those lines is kept with `anchor: none` and reviewed first; every answer is a proposal until a person accepts it;
  a re-run asks only entities whose evidence changed. *Test (to write):* test_card_questions_from_evidence.py (a
  thing with two rows: "what did it sell for" is found and cited; "where was it made" is `not_found`; a value the
  lines do not hold is refused).
- `proto.taxonomy.is-the-prototype-tree` — **[PARTIAL]** (#5365, #1678 → #NEW-5) a project's categories, of things
  and of people, are prototypes in trees, each inheriting its parent chain's card fields and adding its own; a query,
  a filter or a count on a category includes every kind beneath it; no tree exists in a project until a person
  makes or accepts one. *Built:* a prototype with a `parent_key`, declarations merged root to leaf with a cycle
  refused (`models/node_prototypes.py` `resolve_prototype_attributes`), the audited create, patch, delete and
  restore (`api/routes/document/classifications.py`), and a kind read with those beneath it in the table step
  (`recipes/table.py` `_kinds_under`). *Not built:* prototypes that describe an entity, the dataset query including
  sub-kinds. *Test:* fichero-server/tests/unit/models/test_taxonomy_is_the_prototype_tree.py (the memberships, the counts and a cycle refused on read), fichero-server/tests/unit/api/test_taxonomy_actions.py (a cycle refused on a move).
- `proto.taxonomy.edits-keep-what-rests-on-them` — **[PARTIAL]** (#5365 → #NEW-5) rename keeps the key; a move to another
  parent keeps every value and shows a value whose field is no longer declared as "no longer asked"; a merge of two
  categories repoints their things and their children in one audited action with one undo and answers the old key;
  retiring hides a category and changes no entity. *Built:* rename, move and retire are edits of the classification value
  through `/api/classifications` (audited, undoable; a move to a descendant is refused). A value whose field is no
  longer declared is kept and reads `no_longer_asked` (`models/node_prototypes.py` `effective_node_attributes`).
  A merge of two categories is the audited action `classification.merge` (`actions/taxonomy.py`): it repoints the
  members and the children of the source into the target, removes the source, refuses a model and a target beneath
  the source, and one undo (`classification.merge_restore`, by undo alone) puts back every touched entity and child.
  *Not built:* the old key answering as the new one. *Test:* fichero-server/tests/unit/models/test_taxonomy_edits.py.
- `proto.taxonomy.category-is-proposed-and-a-person-accepts` — **[PARTIAL]** (#5365, #1678 → #NEW-5) membership of an
  entity in a category the person made is proposed by a labelled method (a person's own mapping of a source word to
  a category, applied by rule; or a model, with the words it read, which answers "cannot tell" and proposes nothing
  where it cannot); a proposal is labelled, is in no count and no export of accepted values, and becomes a
  membership only when a person accepts it; the source's word is kept beside the category; no method
  renames, moves, merges or retires a category, and none creates one except in a setup plan a person accepts
  (`structured.setup.plan-is-accepted-or-edited-before-anything-runs`) and, by the owner's ruling of 2026-12-15
  (R47), a model when nothing fits and the project's setting allows it
  (`etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`: marked as the model's, shown as proposed, its
  members counted as proposed). *Built:* a membership is proposed into a category that exists (a person's
  `basis` required for a tree of people), is in no count until a person accepts it, keeps the source's word; a run's
  or the agent's account only proposes and is refused the decision, and is refused on renaming, moving or retiring a
  category through `classification.patch`, and refused on creating one (unconditionally; there is no R47 setting yet; the
  starter-tree import is refused the same way). *Not built:* the labelled method (a rule mapping a source word, a
  model's "cannot tell"), the refusal of a model on merging a category (there is no merge), the
  project's setting for R47, and the category gate in extraction (no extraction step proposes a membership yet).
  *Test:* fichero-server/tests/unit/models/test_category_proposals.py,
  fichero-server/tests/unit/api/test_taxonomy_actions.py (a run's and an agent's account refused on deciding and on
  renaming a category; `taxonomy.restore` refused outside undo; test_a_model_or_agent_never_creates_a_category and
  test_a_model_or_agent_never_deletes_a_category), fichero-server/tests/unit/api/test_taxonomy_starter_routes.py
  (test_a_model_or_agent_never_imports_a_starter_tree).
- `proto.taxonomy.several-categories-fields-merged` — **[GAP]** (#5365 → #NEW-18) an entity holds a set of
  memberships, each with its state, maker, basis and citation; its card is the fields of its kind and of every
  category it is accepted in, a key declared by two of them shown once with the declaration that won named; a query
  on any of its categories returns it; a count by category counts memberships and gives the number of distinct
  entities beside it; removing a membership keeps the values of its fields, shown as "no longer asked".
  *Test (to write):* test_several_categories.py (an altar linen in textiles and in liturgical objects: both
  queries return it, the card shows `material` once).
- `proto.taxonomy.trees-about-people-say-whose` — **[GAP]** (#1678, #5340 → #NEW-18) a membership of a person in a
  category carries `basis: source` (the source's word for the person, cited to its line, stored and shown as that
  source's claim) or `basis: researcher` (the historian's own grouping, marked theirs); every payload, view and
  export that carries a person's category carries the basis; the two are counted apart; a person cannot be given a
  category in a tree of things. *Test (to write):* test_people_categories_say_whose.py.
- `proto.taxonomy.accepted-memberships-are-training-rows` — **[GAP]** (#5536, #5404 → #NEW-18) each accepted,
  corrected or rejected membership is written as a labelled row (the evidence lines, the category, the decision,
  who decided, person or model) to the one set the trainers read (`../compute/distillation.md`); a membership about
  a person is in the set only where the project allows it, and a classifier trained from the set proposes
  memberships only once adopted behind the bar. *Test (to write):* test_membership_training_rows.py.
- `proto.taxonomy.starter-trees-are-offered-never-imposed` — **[GAP]** (#5365 → #NEW-18) the app carries a small
  library of generic, language-neutral starter trees; the setup plan and the taxonomy browser offer them to pick
  from; a new project has no tree until the person accepts a proposed one, picks a starter or makes one by hand; a
  picked starter is copied into the project and is the person's from then on. *Test (to write):*
  test_starter_trees_offered.py (a new project lists no category).
- `proto.taxonomy.browser-is-a-table-with-counts` — **[PARTIAL]** (#5032, #1678 → #NEW-12) a Library view shows the tree
  of kinds with, per kind, the things in it and beneath it, the rows naming them and the sum of their amounts per
  unit system, each number opening to its rows; create, rename, move, merge and retire are done there.
  *Built:* the indented table with own, beneath and proposed counts (`Views/Library/Taxonomy/TaxonomyBrowserView.swift`,
  opened from "Categories…"). *Not built:* the rows naming the things, the sums per unit system, each number opening
  to its rows, and create, rename, move, merge and retire done in the browser.
  *Test:* TaxonomyBrowserTests.swift.

- `proto.tags.project-list-with-colours` — **[GAP]** (#7182; owner 2026-11-30) a project has a tag list
  (name, optional colour from the Finder's seven, order); a new project starts with the seven colour
  tags named in the project's language; a tag can be renamed (every item follows), added, removed
  (removed from every item, undoable). Test: test_project_tags (to write).
- `proto.tags.one-attribute-on-any-node` — **[PARTIAL]** (#7182; owner 2026-11-30) `tags` is one list
  attribute on a folder, document, page or region, set only through the audited `node.set_tags`
  action (add, remove, replace; undoable; recorded with who set it); the existing `tags` lists on
  notes and markup are the same words from the same project list, not a second vocabulary. Exists:
  `tags` fields on notes, workflows and markup in `models/__init__.py`; nothing on folders, documents
  or pages. Test: test_node_set_tags (to write).
- `proto.tags.label-is-first-coloured-tag` — **[GAP]** (#7182; owner 2026-11-30) an item's colour label is
  its first coloured tag; there is no other colour field. Test: in test_node_set_tags (to write).
- `proto.tags.not-inherited` — **[GAP]** (#7182; owner 2026-11-30) a folder's tag is not a value of what is
  inside it; a tag filter includes the folder's contents only when asked. Test:
  test_tag_filter (to write).
- `proto.tags.find-and-filter` — **[GAP]** (#7182; owner 2026-11-30) the items route filters by one or more
  tags; search takes `tag:<name>`; the sidebar's Tags section lists the project's tags with counts.
  Test: test_tag_filter (to write).
- `proto.app.tags-shown-everywhere` — **[GAP]** (#7182; owner 2026-11-30) sidebar rows, item-list rows and
  canvas cards show the item's tag dots trailing the name (overlapped when several, as in the Finder);
  a canvas card also gets a thin edge in its label colour; light and dark mode both read; VoiceOver
  reads the tag names. Test: TagDotsTests (to write).
- `proto.app.tags-menu-and-inspector` — **[GAP]** (#7182; owner 2026-11-30) the context menu and Edit menu
  have "Tags..." with the seven colour circles on one line and the current tags checked (several
  selected items: a tag shows as on, off or mixed); the Inspector has a token field with completion
  from the project's list; both call `node.set_tags` and undo with Command-Z. Test:
  TagsMenuTests (to write).

## Build order

### Stage 1 — The two walks in the engine
#### Step 1.1 — Declarations gain order, labels, inherits, source and the levels beneath
- Behaviours: `proto.template.labels-per-language-and-order`, `proto.kind.declared-defaults-for-beneath`
- Tests: fichero-server/tests/unit/models/test_prototype_schema.py
- Size: S
#### Step 1.2 — The kind walk and the value walk
- Behaviours: `proto.kind.own-and-inherited-by-level`, `proto.value.set-inherited-default-empty`, `proto.value.one-resolver-with-language`
- Tests: fichero-server/tests/unit/models/test_prototype_cascade_kind.py, fichero-server/tests/unit/api/test_effective_attributes_cascade.py, fichero-server/tests/unit/llm/test_language_cascade_levels.py
- Depends on: 1.1
- Size: M
#### Step 1.3 — Templates from prototypes and the shipped EAP prototypes
- Behaviours: `proto.template.columns-are-the-prototype`, `proto.template.per-scope-column-choice`, `proto.shipped.eap-prototypes`
- Tests: fichero-server/tests/unit/models/test_prototype_template.py, fichero-server/tests/unit/api/test_scope_column_choice.py, fichero-server/tests/unit/models/test_shipped_prototypes.py
- Depends on: 1.2
- Size: M

### Stage 2 — Editing and the surfaces that read it
#### Step 2.1 — A column change copies a built-in; runs read the effective prototype
- Behaviours: `proto.template.edit-copies-a-builtin`, `proto.runs.read-the-effective-prototype`
- Tests: fichero-server/tests/unit/api/test_prototype_edit_copies_builtin.py, fichero-server/tests/unit/recipes/test_catalogue_stage_reads_effective_prototype.py
- Depends on: 1.3
- Size: M
#### Step 2.2 — The Inspector says where each value came from
- Behaviours: `proto.app.inspector-says-where-from`
- Tests: fichero/Tests/Unit/general/Views/Inspector/EffectiveAttributesOriginTests.swift
- Depends on: 2.1
- Size: S

### Stage 3 — Tags and colour labels (owner 2026-11-30)
#### Step 3.1 — The project's tag list and the one tags action
- Behaviours: `proto.tags.project-list-with-colours`, `proto.tags.one-attribute-on-any-node`, `proto.tags.label-is-first-coloured-tag`
- Tests: test_project_tags (to write), test_node_set_tags (to write)
- Size: M
#### Step 3.2 — Find and filter by tag
- Behaviours: `proto.tags.not-inherited`, `proto.tags.find-and-filter`
- Tests: test_tag_filter (to write)
- Depends on: 3.1
- Size: S
#### Step 3.3 — Tags in the sidebar, the item list, the canvas, the menu and the Inspector
- Behaviours: `proto.app.tags-shown-everywhere`, `proto.app.tags-menu-and-inspector`
- Tests: TagDotsTests (to write), TagsMenuTests (to write)
- Depends on: 3.2
- Size: M

`catalogue-export.md` stage 1 depends on steps 1.1 to 1.3 here; `../ui/catalogue-table.md` on 2.1.

### Stage 4 — The card and the taxonomy (sections 7 and 8), built in `structured-data.md`'s Build order

Each step here is the step of `structured-data.md` it names, listed so that every line of sections 7 and 8 has a
step in this spec; the work is done once, there, on the resolvers of Stage 1 above.

#### Step 4.1 — The card on an entity (structured-data.md Steps 2.1 and 2.4) (#5365)
- Behaviours: `proto.entity.card-is-the-prototype-on-an-entity`, `proto.entity.values-and-sources-as-on-a-node`, `proto.entity.questions-answered-from-the-evidence`
- Tests: test_entity_card_prototype.py, test_entity_card_values_and_sources.py, test_card_questions_from_evidence.py (to write)
- Depends on: 1.2
- Size: M

#### Step 4.2 — The taxonomy is the prototype tree (structured-data.md Step 2.2) (#5365)
- Behaviours: `proto.taxonomy.is-the-prototype-tree`, `proto.taxonomy.edits-keep-what-rests-on-them`, `proto.taxonomy.category-is-proposed-and-a-person-accepts`
- Tests: test_taxonomy_is_the_prototype_tree.py, test_taxonomy_edits.py, test_category_proposals.py (to write)
- Depends on: 4.1
- Size: M

#### Step 4.3 — Several categories, trees about people, training rows, starter trees (structured-data.md Step 2.6) (#5365)
- Behaviours: `proto.taxonomy.several-categories-fields-merged`, `proto.taxonomy.trees-about-people-say-whose`, `proto.taxonomy.accepted-memberships-are-training-rows`, `proto.taxonomy.starter-trees-are-offered-never-imposed`
- Tests: test_several_categories.py, test_people_categories_say_whose.py, test_membership_training_rows.py, test_starter_trees_offered.py (to write)
- Depends on: 4.2
- Size: M

#### Step 4.4 — The taxonomy browser (structured-data.md Step 4.1) (#5365)
- Behaviours: `proto.taxonomy.browser-is-a-table-with-counts`
- Tests: TaxonomyBrowserTests.swift
- Depends on: 4.2
- Size: M

## Test matrix

To be filled at approval. Fixture: a scratch project (`seed_test_library.py`) with a box of kind
`eap_box` holding three folders (one with no kind of its own, one set to a second prototype, one
whose pages include a page with its own kind), the archive reference set on the box, one folder
overriding it; the effective prototype and the origin of every value asserted per node.

## Rulings (owner, 2026-10-29; decided)

1. A template is a prototype's column set, never a setting of its own.
2. A project, a parent folder, a subfolder and a page can each carry a prototype; a folder can change
   its prototype; a chain of prototypes for the folder, its subfolders and its pages is allowed.
3. The table view and the export use the effective prototype of the rows shown.
4. Values pass down app, library, folder, page, region, line, word, character, with an override at
   any level; the languages cascade and this one are one resolver.
5. The EAP listing preset is a prototype for digital folders.
6. (Later the same day) The team's real workbook is the model, read for structure only: one catalogue
   sheet per collection, three header rows (the funder's English, the team's Spanish, an instruction
   line), a collection-wide original reference that cascades, places and people joined "|" with
   people surname first in the revised sheet, person and place authority records with their own
   columns, and a controlled Tema list. Each is template data on the prototype or an attribute on
   the record, never a hand edit.
7. (Afternoon) Mixed kinds in one scope show the union of their columns by default, and a person can
   narrow it with a per-scope column choice. The design aim is that kinds share columns through good
   default prototypes (a common parent), so the union is rarely more than the parent's columns.

8. (2026-11-30) The card lives on the entity record: one place, versioned, one query for cards and tables.
9. (2026-11-30) A taxonomy is a tree of kinds: each category has its own card fields, a query on a category includes
   its sub-kinds, plain descriptors stay lists.
10. (2026-11-30) An entity may be in several categories; its card shows the fields of every one, a field named by
    two shown once; queries on any of them include it.
11. (2026-11-30) A run may propose a membership in a category the person made, labelled proposed, not counted
    until accepted, only where the model can; it never invents a category.
12. (2026-11-30) Categories apply to people too (gender, sex, race, class, rank, occupation, injury and the like),
    as trees the person creates; a category about a person is the source's or the researcher's and is labelled
    which; accepted memberships are training data for a classifier later.
13. (2026-11-30) The setup plan ("describe what you want") is the one stated exception to the 2026-11-21 rule: it
    may propose a category tree to accept or edit before anything runs; nowhere else proposes classes.
14. (2026-11-30) No starter tree ships into a project. The plan proposes a tree in the project's language and
    material; a small library of generic, language-neutral starter trees may be offered, never imposed.
15. (2026-12-13) A recipe step may propose tags. Tagging is an optional step of a recipe (Propose Tags): it proposes
    tags such as "has a map" or "damaged" on pages, from the project's list first, and a person accepts or rejects
    each, like any other attribute a run proposes. Nothing is tagged unasked. The step is
    `processing-model.md`'s (section I, `processing.optional.propose-tags`); what a tag is stays here (`proto.tags.*`).

## Decisions

- 2026-12-11 manager (#7493): Step 2.1 changes what a recipe run reads, a runner contract, so it follows recipes-run; the rest of kg-entities-and-statements makes names by extraction runs and stays in tier 6; kg-entity-inspector shows the card of Step 4.1 and keeps its line. (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-06-11 owner (#2081): Design session 2026-06-11: the library is ONE tree of nodes; each node has a structural kind and a prototype (class); folder, workspace and room are container prototypes; entities and aliases are node kinds; tasks, milestones and notes are prototype attributes; views (list, table, icons, map, graph, 3D) render any container; chat scopes to any container (Tinderbox-for-archives). Gaps: prototype system, alias kind, entities-as-nodes, tasks-on-any-container. (moved from the June 2026 agents roadmap, Refined order 2026-06-11, #8514)

## Open questions for the owner

1. **Tags on a folder: should its contents show the folder's colour?** Lean: no, as in the Finder; a
   filter can include a folder's contents on request (`proto.tags.not-inherited`).
2. **Should Fichero write its tags onto the original files on disk** (the Finder's own tags), so a
   tag set here shows in the Finder too, and read Finder tags at import? Lean: read at import, never
   write; the library's copy is Fichero's, the original is the person's.
3. **The star: keep it separate, or make "Starred" one of the tags?** Lean: keep it separate, as
   today (one path for each: the star is a mark, a tag is a word).

The six questions asked on 2026-11-30 for sections 7 and 8 were answered by the owner that day and are removed; the
answers are rulings 8 to 14 above.
