# Entity taxonomy — kinds, sub-kinds, statement kinds, certainty, other names and outside authorities — Design Spec (#7493, #7819)

> Milestone: entity-taxonomy
> Spec: kg/entity-taxonomy.md
> Manual: TBD — a section, "Kinds, categories and certainty", telling a historian what kinds of thing a project holds, how
> to add or rename one, how a kind decides the fields on an entity card and the columns of a table, how the sources' own
> words are kept beside yours, how to say how sure a statement is, how to give an entity other names, and how a kind is
> tied to Wikidata, the Getty vocabularies and CIDOC-CRM for import and export.
>
> Design-led (Testing Constitution). **Status: PROPOSED 2026-12-15** (written from the owner's instruction of 2026-12-15,
> paraphrased: the knowledge graph and the entity taxonomy come early, for Alpha, and the spec must exist so that it can
> be built; the owner approves). The milestone `entity-taxonomy` is planned in `roadmap.yaml` (phase "things", directly
> after `source-model`, owner 2026-12-10, #7493) and is not on GitHub yet.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built.

## Why its own spec, and what it does not repeat

The definitions are written once and stay where they are. This spec links to them and adds only what is missing:

| Already written (link, do not copy) | Where |
|---|---|
| The closed list of kinds, the sets of kinds, hybrids, concept/citation/other folded, the sources' categories, the screens "Change Kind…" and the Entities table grouped by kind | `ontological-layer.md` ("The entity taxonomy, in one place", `ontology.*`) |
| A prototype's fields, the cascade, templates as a prototype's columns, the historian's category trees (section 8) | `../source/attributes-and-prototypes.md` (`proto.*`) |
| The question set and the extraction that fills a kind's fields | `../source/structured-data.md` |
| Mentions, names, statements, review, the Entities and Claims tables | `kg-entities-and-statements.md`, `kg-tables.md` |
| One entity in the Inspector, its aliases section | `kg-entity-inspector.md` |
| How sure a name, merge, link or statement is, and who made it | `kg-confidence-and-provenance.md` |
| Authorities and RDF | `kg-enrichment.md`, `project-gazetteer-and-names.md` |

What no spec owns, and this one does: (1) how a project **adds, renames, retires and merges** the lists it owns, with the
app half of every engine capability (#7758); (2) **sub-kinds** and the sources' words as a list of their own;
(3) the **kinds of statement** and the **named levels of certainty** (item 6 of the audit of 2026-12-15); (4) **other names**
(item 7); (5) how a kind **drives** the card's fields and the tables' columns in one rule; (6) the **map from a kind to an
outside authority's class**, for import and export.

The Fable audit `manager/audit-built-no-ux-2026-12-15.md` was not readable from this worktree (its folder is another user's).
Its items 6 and 7 are taken from the brief's wording (statement kinds and certainty; aliases and other names); its KG
section and top 10 were not read, and a reviewer with the file should check the lines below against it.

## Intent (the design)

A historian opens a project and finds the kinds of thing it holds already listed: person, place, organisation, event,
object, building and the rest of `ontological-layer.md`. They never set kinds up. When their archive needs a sort the app
does not ship (a guild, a ship, a recipe), they add it under a kind as a sub-kind, name it, give it fields, and every
entity card and table that shows that sub-kind follows. They can rename it, retire it, merge it into another and move an
entity from one to another, each one undo. A statement carries a **kind** (a fact the source gives, an interpretation of
the historian's, a hypothesis) and a **level of certainty** in words ("certain", "probable", "possible", "doubtful",
"unknown"), kept apart from the engine's confidence figure and from who made it. An entity has **other names**, each with
the language and script it is written in, edited in the card. A kind or sub-kind can be tied to an outside class (a
Wikidata class, a Getty AAT term, a CIDOC-CRM class), so an export names the right class and an import lands in the right
kind. Lives in `models/knowledge.py` (`EntityType`, `ClaimType`, `EpistemicStatus`, `KnowledgeEntity.names/aliases`),
`models/node_prototypes.py`, `knowledge/authorities.py`, the Entities table and the entity card in the app.

## Prior art (what we adopt, what we do differently)

- **CIDOC-CRM and Linked Art** (E21 Person, E53 Place, E74 Group, E5 Event, E22 Human-Made Object, E55 Type): a kind
  maps to a CRM class and a sub-kind to an E55 Type. We adopt the classes as the export vocabulary (#1678, #4826) and keep
  the app's kinds closed, as `ontological-layer.md` rules; CRM does not decide our kinds.
- **Wikidata classes and Getty AAT / ULAN / TGN**: a sub-kind's `instance of` or AAT term is a mapping a person makes and
  confirms; nothing is assigned by a model. Reused: `knowledge/authorities.py` and the enrichment of `kg-enrichment.md`.
- **The factoid model (DH)** keeps the source's statement apart from the historian's reading; our statement kind and
  certainty are that split. **Linked Art's** "classified_as" is the shape of a sub-kind on an export.
- **SKOS** (`broader`, `prefLabel`, `altLabel`) is the shape of a sub-kind tree and of other names on export; `altLabel`
  carries an entity's other names.
- **Different on purpose:** the sources' own category stays in its own words and is never merged into ours
  (`ontology.sources.categories-in-their-own-words`); a model proposes, never creates a kind.

## Words

- **Kind**: one of the app's closed list (`ontological-layer.md`). **Sub-kind**: the project's finer sort under one kind
  (a guild under organisation); stored as the category tree of `attributes-and-prototypes.md` section 8, shown here under
  the name "sub-kind" only in this spec's screens, and called "category" everywhere a person reads (see Q1).
- **The sources' word**: the category as written, with who used it and about whom.
- **Kind of statement**: what sort of thing a statement is (below). **Certainty**: how sure the statement is, in words.
- **Other names**: the forms an entity is also known by, each with language and script (`kg.one.names-not-aliases`).

## Behaviours

Tests are written with the step that builds the line, named here without their folder: `test_*.py` under `fichero-server/tests/unit/knowledge/` or `.../kg/`, `test_entity_names.py` under `fichero-cli/tests/`, `*UITests.swift` under `fichero/Tests/UI/`, the other `.swift` under `fichero/Tests/Unit/general/`.

### A. Kinds and sub-kinds the project owns

- `taxonomy.sub-kind.add-under-a-kind` — **[GAP]** (#7493) a person adds a sub-kind under a kind, with a name per
  language; it appears in the card's category line, the table's filter and the graph's legend; a model's account is refused.
  Not built: tests `test_taxonomy_subkinds.py::test_add_subkind_under_kind`.
- `taxonomy.sub-kind.rename-and-retire` — **[GAP]** (#7493) rename changes the label only, every entity keeps its
  sub-kind; retire hides it from menus and keeps every statement. Not built: tests `test_taxonomy_subkinds.py::test_rename_keeps_entities`,
  `::test_retire_keeps_statements`.
- `taxonomy.sub-kind.merge-and-move` — **[GAP]** (#7493) merge moves what used one sub-kind to another and returns the
  count; moving one entity to another kind or sub-kind is one audited action; each is one undo. Not built: tests `test_taxonomy_subkinds.py::test_merge_counts_and_undoes`, `::test_move_entity_between_kinds_undoes`.
- `taxonomy.kind.closed-list-is-the-one-source` — **[PARTIAL]** (#7002) `EntityType` holds 7 values, `ontological-layer.md` 11
  kinds; one list in the engine serves the card, the table, the pickers, the MCP tool and the CLI. Not built: tests `test_kind_list_is_one.py::test_every_surface_reads_one_list`.
- `taxonomy.source-category.listed-as-written` — **[GAP]** (#7493) the sources' words are a list with the count of pages and
  who used each, opening the lines that give it; kept as written (case, spelling, language), never normalised. Not built: tests `test_taxonomy_source_words.py::test_word_kept_as_written`.

### B. Kinds of statement and certainty

- `taxonomy.statement.kind-is-a-closed-list` — **[PARTIAL]** (#7819) `ClaimType` (fact, analysis, interpretation, argument,
  historiography, theory) and `EpistemicStatus` (tentative, confirmed, rejected) exist; one list names the kinds a person
  sees and says, for each, whose voice it is (the source's, the historian's). Not built: tests `test_statement_kinds.py::test_every_claim_type_has_a_voice`.
- `taxonomy.statement.certainty-in-words` — **[GAP]** (#7819) a statement carries one of five named levels (certain,
  probable, possible, doubtful, unknown) stored beside, never inside, the engine's confidence; a person sets it, a model
  proposes it, and it never changes a statement's text. Not built: tests `test_statement_kinds.py::test_certainty_is_not_confidence`,
  `::test_model_proposal_needs_a_person`.
- `taxonomy.statement.certainty-maps-to-the-number` — **[GAP]** (#7819) each level has one number for `certainty: float`
  (`source.sure.three-kinds`) and the export; the table of numbers is in one place. Not built: tests `test_statement_kinds.py::test_level_number_round_trip`.
- `taxonomy.statement.edit-kind-and-certainty` — **[GAP]** (#7819) in the Claims table and the card a person sets the kind
  and the level in a menu, with undo; shown as a word, never a bare number. Not built: tests `StatementKindAndCertaintyTests.swift`, `EntityTaxonomyUITests.swift::testSetCertainty`.

### C. Other names

- `taxonomy.names.edit-in-the-card` — **[GAP]** (#1688, #7819) the card lists an entity's other names, each with language and
  script; add, edit, remove and make-preferred are actions with undo and the same on the route, the MCP tool and the CLI
  (`kg.entity.alias-editing`, `kg.tables.entity.alias-editing`). Not built: tests `test_entity_other_names.py::test_add_edit_remove`, `test_entity_names.py`.
- `taxonomy.names.survive-merge-and-rename` — **[PARTIAL]** (#1688) a rename that changes the name keeps the old one as an
  other name (built as the `alias` rule, `kg-tables.md`); merge and split move them. One test pins all three together.
  Not built: tests `test_entity_other_names.py::test_rename_merge_split_keep_names`.

### D. A kind drives the card and the table

- `taxonomy.card.fields-follow-the-kind` — **[PARTIAL]** (#6282, #7493) the card's fields are the effective prototype of the
  entity's kind and sub-kind, walked by the one resolver of `attributes-and-prototypes.md`; an entity with several kinds
  shows the union once, each field labelled by the kind that asks for it; an entity with no kind shows the common fields.
  Not built: tests `test_card_fields_follow_kind.py::test_union_for_hybrid`, `::test_no_kind_common_fields`.
- `taxonomy.table.columns-follow-the-kind` — **[GAP]** (#7493) the Entities table, filtered or grouped by a kind, shows that
  kind's columns, with a person's own narrowing per `proto.template.per-scope-column-choice`; no second column list.
  Not built: tests `test_card_fields_follow_kind.py::test_table_columns_are_the_card_fields`.
- `taxonomy.kind.new-sub-kind-gets-fields` — **[GAP]** (#7493) a new sub-kind starts from its kind's fields and may add or hide
  fields; a built-in prototype is copied on first edit (`proto.template.edit-copies-a-builtin`). Not built: tests `test_card_fields_follow_kind.py::test_new_subkind_inherits_then_adds`.

### E. Outside authorities

- `taxonomy.authority.map-a-kind-to-a-class` — **[GAP]** (#1678, #4826) a kind and a sub-kind each carry zero or more
  mappings (Wikidata class QID, Getty AAT id, CIDOC-CRM or Linked Art class), made and confirmed by a person; a model only
  proposes, shown dashed. Not built: tests `test_kind_authority_mapping.py::test_mapping_is_a_persons_link`.
- `taxonomy.authority.export-names-the-class` — **[GAP]** (#1678, #4826) the CIDOC-CRM/Linked Art and RDF exports write the
  mapped class for each entity (the default class for the kind when no sub-kind is mapped); an unmapped sub-kind exports
  under its kind and says so in the report, never silently. Not built: tests `test_kind_authority_mapping.py::test_export_uses_mapped_class`,
  `::test_unmapped_subkind_reported`.
- `taxonomy.authority.import-lands-in-a-kind` — **[GAP]** (#1678) an imported record's class is looked up in the mappings; a
  match gives the kind and sub-kind, no match leaves the entity with no kind and keeps the outside class as written. Not built: tests `test_kind_authority_mapping.py::test_import_class_to_kind`, `::test_unknown_class_kept_as_written`.

### F. The screens (the app half of each capability, #7758)

- `taxonomy.screen.taxonomy-lists` — **[GAP]** (#7493) the Entities table grouped by kind shows Fichero's kinds, Your
  sub-kinds, kinds of statement with their levels, and The sources' words, each row with its count (extends
  `ontology.browse.is-a-table-of-what-is-used`, no new view). Not built: tests `EntityTaxonomyUITests.swift::testGroupedByKind`.
- `taxonomy.screen.edit-kinds` — **[GAP]** (#7493) New, Rename, Retire and Map to… (the authority) on the selected row, in
  its context menu and the File and Edit menus, each with a tooltip; an alert says why a fixed kind refuses. Not built: tests `EntityTaxonomyUITests.swift::testNewRenameRetire`.
- `taxonomy.screen.move-entity` — **[PARTIAL]** (#7379) Change Kind… (`ontology.edit.kind-of-an-entity-with-undo`) also moves
  between sub-kinds; moving a selection of rows is one undo. Not built: tests `EntityTaxonomyUITests.swift::testMoveSelection`.
- `taxonomy.screen.merge-kinds` — **[GAP]** (#7380) Merge Into… on a sub-kind says how many entities move and confirms in a
  sheet; undo restores each. Not built: tests `EntityTaxonomyUITests.swift::testMergeSubKinds`.
- `taxonomy.screen.every-capability-has-a-screen` — **[GAP]** (#7758) a test lists the engine routes of this spec and fails for
  any that has no app control, on Mac, iPad and iPhone (read). Not built: tests `EntityTaxonomyAvailabilityTests.swift`.

## What the person sees

Where it opens: the Entities row in the sidebar and the table it opens, grouped by kind (View › Group By › Kind), and the entity card and Claims table.

**Acceptance.** On a fixture project with a register that calls one person "gentilhomme" and a house "maison", a historian opens Entities
grouped by kind, adds the sub-kind "Guild" under organisation, gives it a field "Patron saint", renames it "Craft guild",
moves one organisation into it and sees the field on its card and a column in the table; maps "Craft guild" to a Wikidata
class and exports: the export names that class. They open a statement, set kind "Interpretation" and certainty "Probable",
and read both as words; add the other name "Gilde" (Dutch, Latin script) to the entity, rename it and find the old name
kept; merge "Craft guild" into another sub-kind, read "3 entities moved", and undo.

States: empty ("No sub-kinds yet. Fichero's kinds are listed above."), loading (progress line, rows stay), error (reason
inline with Try Again; a refused change is an alert). iPhone and iPad read every list and edit statements and names; the
sub-kind editing is on iPad and the Mac.

## Build order

### Stage 1 — The lists the engine keeps
#### Step 1.1 — One kind list and the sources' words
- Behaviours: `taxonomy.kind.closed-list-is-the-one-source`, `taxonomy.source-category.listed-as-written`
- Tests: test_kind_list_is_one.py, test_taxonomy_source_words.py
- Size: M
#### Step 1.2 — Sub-kinds: add, rename, retire, merge, move
- Behaviours: `taxonomy.sub-kind.add-under-a-kind`, `taxonomy.sub-kind.rename-and-retire`, `taxonomy.sub-kind.merge-and-move`
- Tests: test_taxonomy_subkinds.py
- Depends on: 1.1
- Size: M
#### Step 1.3 — Kinds of statement and certainty
- Behaviours: `taxonomy.statement.kind-is-a-closed-list`, `taxonomy.statement.certainty-in-words`, `taxonomy.statement.certainty-maps-to-the-number`
- Tests: test_statement_kinds.py
- Depends on: 1.1
- Size: M
#### Step 1.4 — Other names
- Behaviours: `taxonomy.names.edit-in-the-card`, `taxonomy.names.survive-merge-and-rename`
- Tests: test_entity_other_names.py, test_entity_names.py
- Depends on: 1.1
- Size: S
### Stage 2 — Fields and authorities
#### Step 2.1 — The kind drives the card and the table
- Behaviours: `taxonomy.card.fields-follow-the-kind`, `taxonomy.table.columns-follow-the-kind`, `taxonomy.kind.new-sub-kind-gets-fields`
- Tests: test_card_fields_follow_kind.py
- Depends on: 1.2
- Size: M
#### Step 2.2 — Map a kind to an outside class, export and import
- Behaviours: `taxonomy.authority.map-a-kind-to-a-class`, `taxonomy.authority.export-names-the-class`, `taxonomy.authority.import-lands-in-a-kind`
- Tests: test_kind_authority_mapping.py
- Depends on: 1.2
- Size: M
### Stage 3 — The screens
#### Step 3.1 — Taxonomy lists, edit, move and merge
- Behaviours: `taxonomy.screen.taxonomy-lists`, `taxonomy.screen.edit-kinds`, `taxonomy.screen.move-entity`, `taxonomy.screen.merge-kinds`
- Tests: EntityTaxonomyUITests.swift
- Depends on: 1.2, 2.2
- Size: M
#### Step 3.2 — Statement kind, certainty and other names in the card; availability
- Behaviours: `taxonomy.statement.edit-kind-and-certainty`, `taxonomy.screen.every-capability-has-a-screen`
- Tests: EntityTaxonomyAvailabilityTests.swift, StatementKindAndCertaintyTests.swift
- Depends on: 1.3, 1.4, 3.1
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | level words and numbers off-main | `StatementKindAndCertaintyTests.swift` |
| Availability (Swift) | y | every route has a control | `EntityTaxonomyAvailabilityTests.swift` |
| Backend (pytest) | y | routes and rules above | `test_*.py` |
| MCP | y | tools for sub-kinds, levels, other names, mappings | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | other names, sub-kinds | `test_entity_names.py` |
| Click-around (XCUITest, Mac) | y | the acceptance journey | `EntityTaxonomyUITests.swift` |
| iPhone / iPad | y | read lists; iPad edits | `fichero/Tests/UI/ios`, `ipad` |
| Load | n | lists are small | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual (the maintainer's own) | y | `docs/user_manual/guide/` section "Kinds, categories and certainty" (TBD) |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | `fichero-mcp/**` |
| Scripter | CLI `--help` | y | `fichero-cli/**` |
| Reference | capability reference | y | generated |

## Accessibility identifiers

`taxonomy.list`, `taxonomy.row.<id>`, `taxonomy.menu.new|rename|retire|merge|map|move`, `taxonomy.statement.kind`,
`taxonomy.statement.certainty`, `taxonomy.names.list`, `taxonomy.names.add`.

## UX completeness

Every control above has a tooltip, a label, an accessibility identifier and a localized key. A refusal that asks the person
to act is an alert, not a strip. Rows are `[MISSING]` until built: the table of text per control is filled in the step that
builds the screen (3.1, 3.2).

## Issues to file (one per line group, milestone `entity-taxonomy`, each citing #7819)

The worker has no GitHub access: none of these is filed. The milestone `entity-taxonomy` is not created either.
A. kinds and sub-kinds (Steps 1.1, 1.2) · B. statement kinds and certainty (1.3, 3.2) · C. other names (1.4) · D. kind drives
card and table (2.1) · E. outside authorities (2.2) · F. screens (3.1, 3.2).

## Open questions for the owner

1. **Sub-kind or category?** `ontological-layer.md` and `attributes-and-prototypes.md` call the project's finer sort a
   "category". *Recommendation:* keep "category" in every screen and manual, and use "sub-kind" only inside specs, so
   there is one word for a person.
2. **Certainty levels.** *Recommendation:* five words (certain, probable, possible, doubtful, unknown) with fixed numbers
   (1.0, 0.75, 0.5, 0.25, none), the project may relabel but not add, so an export is the same everywhere.
3. **Statement kinds.** `ClaimType` has six values. *Recommendation:* show three to a person (the source says, I read it
   as, I suggest) and keep the six in the engine, mapped onto the three, until a real project needs more.
4. **May a project add a kind** (not a sub-kind)? *Recommendation:* no; kinds stay closed and change by a spec change, as ruled
   in `ontological-layer.md`; a project adds sub-kinds.
5. **Mapping to several authorities at once.** *Recommendation:* allow one per authority (one Wikidata class, one AAT
   term, one CRM class) per kind or sub-kind, shown together.
6. **Other names versus the sources' words.** *Recommendation:* keep them apart: an other name belongs to one entity;
   the sources' word belongs to a category and lists many entities.
7. **The audit.** The audit's KG section and top 10 were unreadable here. *Recommendation:* the reviewer reads them and
   the manager sends a new brief for any line this spec misses.
