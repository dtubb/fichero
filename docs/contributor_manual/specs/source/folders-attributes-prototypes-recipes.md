# Source model: folders, attributes, prototypes and recipes — Design Spec (#8370)

> Milestone: source-model
> Manual: TBD — a section, "What a folder knows about its pages", telling a researcher that a project, a folder, a
> sub-folder, an item and a region each hold facts about the material (its languages, scripts, direction, hands,
> period, the recipe that reads it, the kind of record it holds), that a fact set on a folder holds for everything
> inside it until something below says otherwise, and that every value says where it came from.
>
> Design-led (Testing Constitution). **Status: DRAFT — written 2026-12-21 (#8370), not approved.** Written from the
> owner's ruling of 2026-12-21, paraphrased: think through how the source model works with folders, attributes and
> prototypes; not all of it is implemented, and it should be. The ruling has four parts, which are this spec's four
> sections of behaviours: recipes are not tied to projects; one inheritance chain for everything the source model
> holds; prototypes declare what a folder's or an item's records are; attributes are the source model's fields on a
> unit.
>
> **This spec reconciles; it does not restate.** The parts already have owners, listed under "How the existing specs
> fit". Where an owning spec already has the line, this spec names its id and adds nothing. A line is written here
> only where the ruling asks for something no spec says, or where two specs say it in two ways and one answer is
> needed. Every claim about the code was read on disk on 2026-12-21; engine paths are relative to
> `fichero-server/src/fichero_server/`, app paths to `fichero/fichero/`.
>
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the part named · **[GAP]** not built. Each line says
> its half: **Fichero Server** or **app**. A test with a path exists; a test "to write" does not.
>
> **Issues.** #8370 is this spec. The ruling names #8351 (a folder's own recipe), then #8350, #8352, #8353 and #8355
> together for the chain, then #8364 and #8369 together for prototypes. Which of the grouped issues owns which line
> is this spec's reading, marked on each line, and is the reviewer's to correct; it is question 1 below.

## Intent (the design)

A historian's archive is a tree: a project, its folders and sub-folders, the items in them, and the regions and lines
on each page. What is true of the material is nearly always true of a branch of that tree: this box is in Ottoman
Turkish in Arabic script, right to left, in two hands, from the 1790s, and holds account entries. Today the app
holds those facts in several places that do not agree on their levels: the project's Set Up answers hold some, a
page holds some, a segment holds some, a prototype's fields hold others, and the recipe is the project's alone.

The intent is one model. **A unit** is any node of the tree: the project, a folder, a sub-folder, an item, a region,
a line. **A fact** is one thing the source model holds about a unit: its languages, scripts, direction and column
order, fonts, hands, material, period, reading profile, recipe, prototype and attributes. Every fact is resolved the
same way: the unit's own value, else the nearest unit above that states one, up to the project. Every answer says
the level it came from and how it was determined. A recipe is one of those facts, so a folder can have its own, and
any recipe can be run on any unit. A prototype is one of those facts, and it says what the records in a unit are and
which fields they have. The fields are attributes, and an attribute that is also a fact of the source model (a
catalogue description's language) is that fact, held once.

## How the existing specs fit

| Part | Owner | What this spec adds |
|---|---|---|
| Segments, readings, the anchor, the one store | `source-model.md` and its slice files | nothing |
| Language, script, direction, column order, fonts, and their cascade | `languages-scripts-signs.md` (`source.lang.*`, `source.dir.*`, `source.fonts.*`) | the folder rungs for language and script (section B) |
| Setting those facts on the project and on a node; reading the resolved answer | `build-notes-readings-cascade-orders.md`, "Slice 9"; the routes of `api/routes/document/source_settings.py` | one read for every fact, one vocabulary of sources (section B) |
| A node's prototype, its fields, the value cascade, who set a value | `attributes-and-prototypes.md` (`proto.*`) | records declared by a folder's prototype; the kinds of record shipped (section C) |
| A question set over a collection; entries cut from lines; a step that answers a prototype's fields | `structured-data.md` (`structured.*`) | nothing beyond the links of section C |
| A catalogue description's fields; proposed then confirmed | `cataloguing.md`, `catalogue-export.md` (`catalogue.*`) | a description's language and access points feeding the unit (section D) |
| Recipes, the Start plan, a run on a folder, a step run again | `models-chains-and-projects.md` (`source.recipe.*`, `source.resolve.one-cascade`, `source.profile.*`), `recipes-run.md`, `recipe-designer.md`, `recipes-run-by-themselves.md` | a folder's own recipe; a recipe named for one run (section A) |
| Hands | `../source-model/hands.md` (`hands.*`) | hands as a fact on the chain (section B) |
| The Recipes window | `../ui/recipes-window.md` | nothing; its Run… is one of section A's doors |

`models-chains-and-projects.md` already asks for one resolver (`source.resolve.one-cascade`, [GAP], #4949) and
`attributes-and-prototypes.md` for one ancestor walk shared with language (`proto.value.one-resolver-with-language`,
[PARTIAL], #5517). Section B is the same promise, made for every fact the ruling lists; those two lines stand, and
the steps here are the ones that close them.

## What exists today (read on disk 2026-12-21)

- **One ancestor walk.** `models/node_prototypes.py::nearest_ancestor` walks `parent_id` upward. The attribute value
  walk (`effective_node_attributes`), the kind walk (`resolve_node_prototype`) and the direction cascade
  (`llm/language_policy.py::stated_source`) call it. Nothing else does.
- **Attributes.** `effective_node_attributes` answers every field of a node as `{value, origin, from, source}`, with
  `origin` one of `here`, `inherited`, `default`, `empty`. Only a field its prototype marks `inherits` walks up.
  `workflows/attribute_sources.py` records who set a value as `by: person` or `by: machine` (with the run, the model
  and what it cites), and keeps a run's proposals apart from accepted values (`proposals`, `answered`).
- **Prototypes.** A node's kind is its own `prototype_key`, else the default an ancestor's kind declares for the
  node's level. `models/prototype_schema.py` allows a default for `subfolders`, `pages`, `regions`, `lines` and
  `entries`; `node_level` answers only `subfolders`, `pages` or `regions`. Shipped kinds
  (`models/shipped_prototypes.py`, `resources/prototypes/`): book, chapter, container, interview, letter, map, note,
  opening, page, primary source, secondary source, translation, and the three EAP kinds. No auction lot, account
  entry, inventory line or archival description is shipped.
- **Language, script, direction.** `resolve_language`, `resolve_script` and `resolve_direction` walk a reading, the
  segment, the segment's parent segments, the page, and the project. Direction also reads the nearest folder or file
  above the page that states one (#5172). Language and script do not: `GET /api/source-settings/resolve` passes the
  page and the project's facts, and no folder. `PUT /api/source-settings` accepts a folder as a node, so a language
  can be stated on a folder and is then read by nothing below it. An answer carries `level` (`project`, `document`,
  `segment`, `reading`) and `source` (`user`, `detected`, `metadata`, `derived-from-script`).
- **Material, period, hands, the reading profile.** They are the project's Set Up answers, kept in the project
  folder's `recipe/setup.yaml` (`recipes/project.py`; `recipes/hands.py` for when it was written and which hand).
  The review's profile is chosen from those project answers (`recipes/review_profiles.py::choose`). A folder can
  answer two of Prepare Images' questions for itself (`recipes/folder_answers.py`) and have its own reader
  (`recipes/folder_overrides.py`, #6135). No folder, item or region holds a material, a period, a hand list or a
  profile of its own.
- **Recipes.** A project has one recipe, `recipe/recipe.yaml` in the project folder. `POST
  /api/recipes/project/start` runs that recipe on the whole project, on one folder (`folder_id`), on named pages
  (`documents`), on named segments (`segments`), for chosen steps (`steps`, `redo`). It takes no recipe: no run can
  name a recipe other than the project's. No folder stores a recipe; `sync_folder.py` records "Not built yet:
  running a subfolder's own recipe". The same route is a generated MCP tool (`fichero_recipes_start_project`) and
  CLI command (`recipes_start_project_post`). In the app, a folder's menu has "Run a Step Again on This Folder" and
  a selection of pages or segments has "Run Step…" (`App/Menus/FocusedCommands/`); each runs steps of the project's
  recipe.
- **A catalogue description.** Its fields are attributes (`recipes/catalogue_step.py`), among them the language and
  `catalogue_access_points`. Neither `catalogue_step.py` nor `catalogue_sheet.py` calls the language policy, so a
  description's language does not reach the unit's language. Access points are read only by the workbook export
  (`catalogue_sheet.py`), which lists the ones it could not type.

## The design

### 1. The chain

```
project → folder → sub-folder → item → region → line
```

An item is a file or a page of one. A sub-folder is a folder; the chain has as many folder rungs as the tree has. A
fact is resolved from the unit upward: the first unit that states a value answers. Stating "unknown" after looking is
a value and stops the walk for that fact alone (`source.lang.unknown-stops-its-own-fact`). Nothing inherited is
copied down: it is read through the walk each time, so changing a folder's value changes what every unit below
answers, and clearing a unit's own value returns it to the inherited one.

### 2. The facts, and where each lives today

| Fact | Held today | Levels it can be stated at today | Owner of its meaning |
|---|---|---|---|
| Language(s), script(s) | the page's and segment's columns with their meta; the project's Set Up answers | project, item, region, line, reading; a folder can be written, not read | `languages-scripts-signs.md` |
| Direction and column order | the same, and the nearest folder or file above | every level | `source.dir.per-segment`, `source.dir.ttb-lr` |
| Fonts | the attribute cascade, the recipe's defaults, the project's answers | `source.fonts.chosen-at-three-levels` | `languages-scripts-signs.md` |
| Hands | the project's Set Up answer; found hands as records | project | `../source-model/hands.md` |
| Material, period | the project's Set Up answers | project | `models-chains-and-projects.md`, section 7c |
| Reading profile | chosen from the project's answers | project | `source.job.review-is-built-from-the-project-and-a-profile` |
| Recipe | one file in the project folder | project | `models-chains-and-projects.md` |
| Prototype | `prototype_key` on a node, or an ancestor kind's default | folder, item, region | `attributes-and-prototypes.md` |
| Attributes | `Document.attributes` with their sources | folder, item, region | `attributes-and-prototypes.md` |

### 3. An answer says its level and its source

Every resolved fact is answered in one shape: the value, the **level** it came from (the unit's own, or "inherited
from" the named unit above), and the **source**, how it was determined. The sources are five, in the ruling's words:
**person** (someone set it), **file** (the file's own metadata carried it), **manifest** (an import manifest, a IIIF
manifest or a sidecar said it), **catalogue** (a catalogue description said it) and **guessed** (a detector or a
model worked it out). A person's value is never replaced by one from another source; the other four yield to a
person and to each other in the order written. Today's two vocabularies map onto the five: `user` and `by: person`
are person; `metadata` is file or manifest, by which carried it; `detected`, `derived-from-script` and `by: machine`
are guessed.

### 4. A recipe is a fact on the chain

The recipe a unit is read by is its own folder's recipe, else the nearest folder's above, else the project's. The
project's recipe is the default the folders inherit, no more. A run is a recipe and a scope: any recipe the person
can see (the project's, a folder's, one of My Recipes, a built-in one) on any unit or selection of units. Running a
recipe on a folder does not make it the folder's recipe; setting it does. A run records the recipe and version it
ran (`source.recipe.recorded-on-what-it-made`).

### 5. A prototype says what the records are

A folder's or an item's prototype declares the kind of record it holds: an auction lot, an account entry, an
inventory line, a letter, an archival description. The record kind's fields are attributes
(`structured.schema.typed-fields`). A recipe step fills them: the model proposes each value with what it read it
from, and a person accepts, corrects or rejects it (`catalogue.values-proposed-then-confirmed`,
`structured.extract.step-in-a-recipe`). A record cut from lines is an entry (`structured.entry.*`).

### 6. Attributes are the source model's fields

An attribute whose meaning is a fact of the chain is that fact. A catalogue description's language and script are
the unit's language and script, with source catalogue, on the level the description describes. Access points are
proposals of entities for the unit, accepted by a person as any proposal is. No fact is held in two fields that can
disagree: where a field shows a fact, it reads the fact.

## What the person sees

- **Where it opens.** The Inspector of any selected unit (the project, a folder, an item, a region, a line), in a
  section named Source. The same section, the same rows, at every level.
- **A row.** The fact's name, its value, and one secondary line: "Set here" with its source ("by a person", "from
  the file", "from the manifest", "from the catalogue", "guessed"), or "Inherited from <unit's name>" with the same.
  A row inherited is drawn secondary; a value set here is drawn primary and has Clear, which returns the row to the
  inherited value.
- **Recipe.** The Source section's Recipe row says the folder's recipe or "Inherited from <project or folder>", with
  Choose Recipe… and Run…. A folder's, an item's and a selection's context menu has Run Recipe ▸, listing the
  unit's recipe first, then the others; the Recipes window's Run… asks for the scope.
- **Records.** A folder whose prototype declares its records says so in one row ("Records: Account entry") and its
  table shows the record kind's fields as columns (`proto.template.columns-are-the-prototype`). A proposed value is
  drawn as proposed until accepted.
- **Empty.** A fact nothing states says "Not set", never a default written as if stated; a project with no recipe
  says so and offers Set Up….
- **Loading.** The section draws its rows at once from the last answer and updates in place; it shows no spinner in
  place of the rows.
- **Error.** If Fichero Server cannot resolve a unit's facts, the section says what failed in one sentence and
  offers Try Again; it never shows the last unit's values under the new unit's name.
- **Acceptance.** Set the language of a folder to Ottoman Turkish. Every item, region and line under it that states
  none shows "Ottoman Turkish · Inherited from <that folder>". Set a recipe on a sub-folder: Start on that
  sub-folder plans its recipe, Start on its parent plans the parent's for the rest. Clear both: every row returns to
  what the project says.

## Behaviors

### A. Recipes are not tied to projects (ruling part 1; #8351)

- `source.scope.project-recipe-is-the-default` — **[PARTIAL]** (#8351; Fichero Server) the project's recipe is the
  recipe a folder is read by when no folder above the unit has one. *Built:* one recipe a project, kept as
  `recipe/recipe.yaml` (`recipes/project.py`), read by every Start. *Not built:* it being a default, since nothing
  can replace it for a folder. *Test:* `fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py` (a folder is
  read by the project's recipe); test_folder_recipe_inherits_8351.py, test_a_folder_with_no_recipe_is_read_by_the_projects
  (to write).
- `source.scope.folder-has-its-own-recipe` — **[GAP]** (#8351; Fichero Server) a folder can be given a recipe of its
  own, stored with the folder in the form a project's is, set and cleared by one audited, undoable action each.
  Today no folder stores a recipe; a folder has only its own reader (`recipes/folder_overrides.py`) and two Prepare
  Images answers (`recipes/folder_answers.py`). *Test (to write):* test_folder_recipe_inherits_8351.py,
  test_a_folder_recipe_is_set_cleared_and_undone.
- `source.scope.recipe-resolves-by-the-chain` — **[GAP]** (#8351, #4949; Fichero Server; closes the recipe part of
  `source.resolve.one-cascade`) the recipe a unit is read by is the nearest folder's above it, else the project's,
  found by the one ancestor walk, and the answer names the level it came from. Start on a folder plans, for each
  page, the recipe that page resolves to, so a sub-folder with its own recipe is read by its own inside a run of its
  parent. *Test (to write):* test_folder_recipe_inherits_8351.py,
  test_a_subfolders_recipe_wins_inside_a_run_of_its_parent.
- `source.scope.any-recipe-on-any-scope` — **[PARTIAL]** (#8351; Fichero Server) any recipe can be run on any
  folder, item or selection, for one run, without becoming that unit's recipe. *Built:* the scope. Start runs on the
  project, a folder (`folder_id`), named pages (`documents`) or named segments (`segments`), for chosen steps.
  *Not built:* the recipe. Start takes none and always runs the project's saved recipe. *Test:*
  `fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py`,
  `fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py` (the scopes);
  test_start_takes_a_recipe_8351.py, test_a_named_recipe_runs_on_a_folder_and_the_folders_recipe_is_unchanged (to
  write).
- `source.scope.same-run-from-app-cli-mcp` — **[PARTIAL]** (#8351; app, CLI and MCP) the run of the line above is
  offered from a folder's, an item's and a selection's context menu (Run Recipe ▸), from the Recipes window's Run…
  (`recipes-window.recipe.use-run-share`), from the CLI and from MCP, each naming the recipe and the scope and each
  starting the same run. *Built:* the CLI command and the MCP tool are generated from Start's route, with its
  scopes; the app's folder menu and selection menus run steps of the project's recipe. *Not built:* a recipe named
  in any of the four; Run Recipe ▸; the Recipes window. *Test (to write):* RunRecipeMenuTests,
  theMenuListsTheUnitsRecipeFirstAndStartsOneRun; test_start_takes_a_recipe_8351.py,
  test_the_generated_cli_and_mcp_start_carry_the_recipe.

### B. One inheritance chain for every fact (ruling part 2; #8350, #8352, #8353, #8355)

- `source.inherit.one-walk-for-every-fact` — **[PARTIAL]** (#8350, #4949, #5517; Fichero Server; closes
  `proto.value.one-resolver-with-language`) every fact of the table in "The design", section 2, is resolved by the
  one ancestor walk over project → folder → sub-folder → item → region → line, and no fact has a walk of its own.
  *Built:* `nearest_ancestor` serves attribute values, the kind and direction. *Not built:* language and script
  (their own page and project rungs), hands, material, period, the reading profile and the recipe. *Test:*
  `fichero-server/tests/unit/models/test_prototype_cascade_kind.py`,
  `fichero-server/tests/unit/api/test_effective_attributes_cascade.py` (the walk, for kinds and values);
  test_one_chain_for_every_fact_8350.py, test_no_fact_is_resolved_outside_the_one_walk (to write).
- `source.inherit.language-and-script-walk-folders` — **[OK]** (#8350, #4938, #8352; Fichero Server) a language or a
  script stated on a folder is the answer for every item, region and line under it that states none, as a direction
  already is. *Built:* direction reads the nearest folder above the page (#5172); `PUT /api/source-settings` writes
  a language or script on a folder; `resolve_language` and `resolve_script` take the nearest folder above the page as
  their source rung (#8352). *Test:*
  `fichero-server/tests/unit/llm/test_language_cascade_levels.py` (the rungs built);
  `fichero-server/tests/unit/api/test_folder_settings_are_inherited_8352.py`.
- `source.inherit.material-period-hands-per-level` — **[GAP]** (#8352; Fichero Server) material, period and hands can
  be stated on a folder, a sub-folder and an item, and resolve by the chain; the project's Set Up answers are the
  project rung, not a separate store. Today they are project answers alone (`recipe/setup.yaml`, `recipes/hands.py`).
  *Test (to write):* test_one_chain_for_every_fact_8350.py,
  test_a_folders_period_and_hands_override_the_projects_for_its_pages.
- `source.inherit.reading-profile-per-level` — **[GAP]** (#8353; Fichero Server) the reading profile a unit is read
  with is chosen from the unit's resolved facts (its language, script, material, period and hand), so a folder in
  another hand is read with the profile for that hand; a profile can also be set on a folder and resolves by the
  chain. Today `review_profiles.choose` reads the project's answers alone. *Test (to write):*
  test_reading_profile_per_folder_8353.py, test_the_profile_follows_the_folders_facts.
- `source.inherit.answer-says-level-and-source` — **[PARTIAL]** (#8355; Fichero Server) every resolved fact is
  answered as its value, the level it came from (the unit's own, or inherited from a named unit) and its source.
  *Built:* attributes (`origin`, `from`, `source` of `effective_node_attributes`; `proto.app.inspector-says-where-from`)
  and language, script and direction (`level`, `basis`; `source.lang.says-where-from`). *Not built:* the same shape
  for both, an inherited language naming the unit it came from, and the facts not yet on the chain. *Test:*
  `fichero-server/tests/unit/api/test_source_settings.py`,
  `fichero-server/tests/unit/api/test_effective_attributes_cascade.py`; test_one_chain_for_every_fact_8350.py,
  test_every_answer_names_its_level_and_its_source (to write).
- `source.inherit.source-is-one-of-five` — **[GAP]** (#8355; Fichero Server) a fact's source is one of person, file,
  manifest, catalogue, guessed, the same five for every fact; a person's value is never replaced by another source.
  Today attributes say `person` or `machine` and language says `user`, `detected`, `metadata` or
  `derived-from-script`. The stored words may stay; the answer a surface reads uses the five. *Test (to write):*
  test_fact_sources_8355.py, test_each_stored_source_maps_to_one_of_the_five and
  test_no_source_replaces_a_persons_value.
- `source.inherit.one-read-answers-a-unit` — **[GAP]** (#8355, #8350; Fichero Server) one read answers every fact of
  one unit, at any level, in the shape above; the Inspector, the CLI and MCP read it and compute none of it. Today
  there are two reads: `GET /api/source-settings/resolve` (language, script, direction, encoding) and the effective
  attributes on the document route. *Test (to write):* test_unit_facts_route_8355.py,
  test_one_read_answers_every_fact_of_a_folder_an_item_and_a_line.
- `source.inherit.set-and-clear-at-any-level` — **[PARTIAL]** (#8350; Fichero Server) any fact can be set on any unit
  of the chain and cleared again, each one audited, undoable action; clearing returns the unit to the inherited
  value and writes nothing below it. *Built:* language, script and direction on the project and a node
  (`PUT /api/source-settings`) and on a segment (`segment.update`); attributes and the prototype on a node. *Not
  built:* material, period, hands, the reading profile and the recipe. *Test:*
  `fichero-server/tests/unit/api/test_source_settings.py`; test_one_chain_for_every_fact_8350.py,
  test_clearing_a_units_value_returns_the_inherited_one (to write).
- `source.inherit.inspector-shows-every-fact` — **[GAP]** (#8355; app) the Inspector's Source section shows, for the
  selected unit at any level, every fact as a row with "Set here" or "Inherited from <unit>" and its source, with
  Clear on a value set here ("What the person sees"). Today the app reads `source-settings` for a segment alone
  (`Services/SegmentService.swift`) and attribute origins for a node. *Test (to write):* SourceSectionTests,
  aRowSaysSetHereOrInheritedFromWithItsSource and clearReturnsTheInheritedValue.

### C. Prototypes declare what the records are (ruling part 3; #8364, #8369)

- `source.records.prototype-declares-the-records` — **[PARTIAL]** (#8364; Fichero Server) a folder's or an item's
  prototype declares the kind of record it holds, and the records under it take that kind unless one states its
  own. *Built:* a node's kind, own or inherited by level (`proto.kind.own-and-inherited-by-level`); a kind may
  declare a default for `subfolders`, `pages`, `regions`, `lines` and `entries` (`models/prototype_schema.py`).
  *Not built:* `node_level` answers `subfolders`, `pages` or `regions` only, so a line or an entry is never given
  the kind its folder declares by the kind walk. *Test:*
  `fichero-server/tests/unit/models/test_prototype_cascade_kind.py`; test_record_kinds_8364.py,
  test_an_entry_takes_the_record_kind_its_folder_declares (to write).
- `source.records.shipped-record-kinds` — **[PARTIAL]** (#8364, #5365; Fichero Server; with
  `structured.schema.inventory-set-ships` and `catalogue.recipes-ship-prototypes`) the record kinds the ruling names
  ship as prototypes with their fields: auction lot, account entry, inventory line, letter, archival description.
  Today letter and the three EAP kinds ship; the other four do not. *Built:* auction lot (`auction_lot`), account entry (`account_entry`), inventory line (`inventory_line`) and letter
  (`letter`) ship as JSON files in `resources/prototypes/`, with their fields in order, a heading per field, a date
  role on the date and entity links on people. *Not built:* the archival description kind (#8369), the prototype
  and record command group in the CLI. *Test:*
  `fichero-server/tests/unit/models/test_shipped_prototypes.py` (what ships); `test_record_kinds_8364.py`.
- `source.records.a-step-fills-the-fields` — **[PARTIAL]** (#8369, #5636; Fichero Server) a recipe step fills a
  record's fields from its lines: the model proposes each value with what it read it from, and nothing is a value
  until a person accepts it. *Built:* a run's answers to a prototype's fields with their sources
  (`attribute_sources.write_answers_from_run`), proposals kept apart from values (`proposals`, `answered`), entries
  under a kind (`recipes/table.py`); `structured.extract.step-in-a-recipe` and
  `catalogue.values-proposed-then-confirmed` are both [PARTIAL]. *Not built:* what those two lines name as owed;
  this line adds only that the step reads the record kind from the chain
  (`source.records.prototype-declares-the-records`) rather than from the step's own setting. *Test (to write):* test_record_kinds_8364.py,
  test_the_step_fills_the_fields_of_the_kind_the_folder_declares.
- `source.records.accepting-is-one-action` — **[GAP]** (#8369; app) a proposed field is drawn as proposed, with
  what it was read from, and Accept, Correct and Reject are each one undoable action from the table and from the
  Inspector; Accept All acts on the selection. *Test (to write):* RecordFieldsReviewTests,
  aProposedFieldIsAcceptedCorrectedOrRejectedInOneAction.

### D. Attributes are the source model's fields (ruling part 4; #8370)

- `source.fields.catalogue-language-feeds-the-unit` — **[GAP]** (#8370; Fichero Server) a catalogue description's
  language and script are the described unit's language and script, with source catalogue, at the level the
  description describes; they yield to a person's value. Today the description's language is an attribute
  (`catalogue.language-is-a-code-not-a-prefix`) that the language policy never reads. *Test (to write):*
  test_catalogue_feeds_the_unit_8370.py, test_a_folder_descriptions_language_is_its_pages_language.
- `source.fields.access-points-feed-entity-proposals` — **[GAP]** (#8370; Fichero Server; with
  `catalogue.export.access-points-typed-by-the-graph`) each access point of a description is proposed as an entity
  for the unit, of the type the graph gives it, and a person accepts it as any proposal. Today
  `catalogue_access_points` is read by the workbook export alone. *Test (to write):*
  test_catalogue_feeds_the_unit_8370.py, test_each_access_point_is_one_entity_proposal.
- `source.fields.nothing-stored-twice` — **[GAP]** (#8370; Fichero Server) no fact of the chain is held in two
  fields: an attribute that means a fact reads and writes that fact, and a check fails when a prototype declares a
  field that duplicates one. *Test (to write):* test_catalogue_feeds_the_unit_8370.py,
  test_changing_the_fact_changes_the_field_and_the_other_way; test_check_no_fact_declared_twice (scripts).

## Build order

Fichero Server before the app in each stage. Stage 1 and Stage 2 do not wait on each other; Stage 3 needs Step 2.3;
Stage 4 needs Step 2.1 and Step 2.3.

### Stage 1 — Recipes on any unit

#### Step 1.1 — A folder's own recipe, resolved by the chain (#8351)
- Behaviours: `source.scope.project-recipe-is-the-default`, `source.scope.folder-has-its-own-recipe`, `source.scope.recipe-resolves-by-the-chain`
- Tests: test_folder_recipe_inherits_8351.py (to write), fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py
- Area: Fichero Server, recipes (`recipes/project.py`, `recipes/start.py`, `recipes/runner.py`)
- Size: M

A folder stores a recipe in the form a project's is stored, set and cleared by an audited, undoable action. The
recipe a page is read by is found by `nearest_ancestor`, else the project's, and the Start plan groups a folder's
pages by the recipe each resolves to. The reader override and the two Prepare Images answers a folder has today
become values of that folder's recipe and their two modules are deleted in this step, with their callers moved.

#### Step 1.2 — Start takes a recipe: any recipe on any scope (#8351)
- Behaviours: `source.scope.any-recipe-on-any-scope`
- Tests: test_start_takes_a_recipe_8351.py (to write), fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py
- Area: Fichero Server, recipes (`api/routes/system/recipes.py`, `recipes/start.py`)
- Depends on: 1.1
- Size: M

Start's body gains the recipe to run, by id, beside its scopes; absent, the unit's resolved recipe runs. A named
recipe runs once on the scope and changes no unit's recipe. The plan, the cost and the egress gate are computed for
the named recipe. The run records the recipe and version (`source.recipe.recorded-on-what-it-made`).

#### Step 1.3 — Run Recipe from the context menu, the Recipes window, the CLI and MCP (#8351)
- Behaviours: `source.scope.same-run-from-app-cli-mcp`
- Tests: RunRecipeMenuTests (to write), test_start_takes_a_recipe_8351.py (to write)
- Area: app, menus (`App/Menus/FocusedCommands/`); the generated CLI and MCP surfaces, regenerated
- Depends on: 1.2
- Size: M

The folder's, the item's and the selection's context menu gain Run Recipe ▸, built on the run sheet that Run Step…
already presents, listing the unit's recipe first. The CLI command and the MCP tool are regenerated from the route,
never edited by hand. The Recipes window's Run… is that window's own step and calls the same route.

### Stage 2 — One chain

#### Step 2.1 — Language and script walk folders, by the one walk (#8350)
- Behaviours: `source.inherit.one-walk-for-every-fact`, `source.inherit.language-and-script-walk-folders`
- Tests: test_one_chain_for_every_fact_8350.py (to write), fichero-server/tests/unit/llm/test_language_cascade_levels.py
- Area: Fichero Server, language (`llm/language_policy.py`, `api/routes/document/source_settings.py`)
- Size: M

`resolve_language` and `resolve_script` read the nearest folder or file above the page that states the fact, through
`nearest_ancestor`, as `resolve_direction` does; the rungs above the page come from one function for the three
facts. A language written on a folder today and read by nothing is then read; a test finds such values in a fixture
and shows the pages below answer them.

#### Step 2.2 — Material, period, hands and the reading profile on a folder and an item (#8352, #8353)
- Behaviours: `source.inherit.material-period-hands-per-level`, `source.inherit.reading-profile-per-level`
- Tests: test_one_chain_for_every_fact_8350.py (to write), test_reading_profile_per_folder_8353.py (to write)
- Area: Fichero Server, recipes (`recipes/hands.py`, `recipes/review_profiles.py`, `recipes/project.py`)
- Depends on: 2.1
- Size: M

The three facts become values a unit can state, resolved by the walk, with the project's Set Up answers as the
project rung. `review_profiles.choose` is given the unit's resolved facts in place of the project's answers, and a
profile set on a folder is read first.

#### Step 2.3 — One read for a unit's facts, each with its level and one of five sources (#8355)
- Behaviours: `source.inherit.answer-says-level-and-source`, `source.inherit.source-is-one-of-five`, `source.inherit.one-read-answers-a-unit`, `source.inherit.set-and-clear-at-any-level`
- Tests: test_unit_facts_route_8355.py (to write), test_fact_sources_8355.py (to write), fichero-server/tests/unit/api/test_source_settings.py
- Area: Fichero Server, the source-settings routes (`api/routes/document/source_settings.py`, `models/node_prototypes.py`)
- Depends on: 2.1, 2.2
- Size: M

The resolve route answers every fact of a unit at any level in one shape, built from the answers the resolvers and
`effective_node_attributes` already give; the document route's separate block of effective attributes is removed
and its readers moved. The five sources are a mapping over the stored words, in one place. Set and clear exist for
each fact at each level.

#### Step 2.4 — The Inspector's Source section at every level (#8355)
- Behaviours: `source.inherit.inspector-shows-every-fact`
- Tests: SourceSectionTests (to write)
- Area: app, Inspector (`Views/Inspector/`, `Services/SegmentService.swift`)
- Depends on: 2.3
- Size: M

One section draws the rows of Step 2.3's read for the selected unit, whatever its level, replacing the segment-only
source settings rows and the node's attribute-origin rows. The app computes no level, source or inherited value.

### Stage 3 — Records

#### Step 3.1 — A folder's prototype declares its records; the five record kinds ship (#8364)
- Behaviours: `source.records.prototype-declares-the-records`, `source.records.shipped-record-kinds`
- Tests: test_record_kinds_8364.py (to write), fichero-server/tests/unit/models/test_shipped_prototypes.py
- Area: Fichero Server, prototypes (`models/node_prototypes.py`, `models/shipped_prototypes.py`, `resources/prototypes/`)
- Size: M

`node_level` answers `lines` and `entries` for a line and an entry, so the kind walk gives each the kind its folder
declares. The four missing record kinds are added as prototype files with their fields, in the form the EAP kinds
have; `structured.schema.inventory-set-ships` is closed by the inventory line.

#### Step 3.2 — A step fills a record's fields; a person accepts (#8369)
- Behaviours: `source.records.a-step-fills-the-fields`, `source.records.accepting-is-one-action`
- Tests: test_record_kinds_8364.py (to write), RecordFieldsReviewTests (to write)
- Area: Fichero Server, recipes (`recipes/table.py`, `workflows/attribute_sources.py`); app, the table and the Inspector
- Depends on: 3.1, 2.3
- Size: M

The step that answers a prototype's fields reads the record kind from the chain. The app draws a proposed value as
proposed with what it was read from, and Accept, Correct and Reject each call the existing answer action once.

### Stage 4 — Attributes are the facts

#### Step 4.1 — A description's language and access points feed the unit; no fact is held twice (#8370)
- Behaviours: `source.fields.catalogue-language-feeds-the-unit`, `source.fields.access-points-feed-entity-proposals`, `source.fields.nothing-stored-twice`
- Tests: test_catalogue_feeds_the_unit_8370.py (to write), test_check_no_fact_declared_twice (scripts, to write)
- Area: Fichero Server, the catalogue step (`recipes/catalogue_step.py`, `catalogue_sheet.py`) and a check in `scripts/`
- Depends on: 2.1, 2.3
- Size: M

The catalogue step writes a description's language and script as the described unit's facts with source catalogue,
through the source-settings write path, and the description's field reads them back. Each access point becomes one
entity proposal for the unit. A check fails when a prototype declares a field that duplicates a fact of the chain.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Python) | y | the one walk; the five sources; the recipe a unit resolves to | fichero-server/tests/unit/models/, fichero-server/tests/unit/llm/, fichero-server/tests/unit/recipes/ |
| Backend (pytest) | y | the one read for a unit; set and clear; Start with a recipe | fichero-server/tests/unit/api/, fichero-server/tests/unit/recipes/ |
| MCP and CLI | y | the generated Start carries the recipe and the scope | test_start_takes_a_recipe_8351.py (to write) |
| Pure rule (Swift) | y | a row says set here or inherited, with its source | SourceSectionTests (to write) |
| Click-around (XCUITest, Mac) | later | set a folder's language, read it on a line below, clear it | — |
| iPhone / iPad | later | the Source section is the Mac's | — |

## Accessibility identifiers

`source.section` · `source.section.row.<fact>` · `source.section.row.<fact>.clear` · `source.section.recipe.choose` ·
`source.section.recipe.run` · `source.menu.runRecipe` · `source.records.field.<key>.accept` ·
`source.records.field.<key>.reject`.

## Open questions for the owner

1. **Which issue owns which line.** The ruling names #8350, #8352, #8353 and #8355 together, and #8364 and #8369
   together. This spec reads them as: #8350 the one walk and its folder rungs; #8352 material, period and hands;
   #8353 the reading profile; #8355 the level and source shown; #8364 the record kinds; #8369 a step filling them.
   Is that the split?
2. **A named recipe inside a folder with its own.** A recipe run by name on a parent folder: does it also run on a
   sub-folder that has its own recipe, or leave that sub-folder out? This spec's position: it runs on everything in
   the scope, because the person named both.
3. **The order of the four sources below a person.** File, manifest, catalogue, guessed, as written in the ruling,
   or catalogue above the file's own metadata?
4. **Tags.** `proto.tags.not-inherited` says a folder's tag is not a value of what is inside it. This spec leaves
   that line as it is: tags are attributes that do not walk. Is that still wanted under "one chain for everything"?

## One owner and the rulings (#8407)

Owner of the inheritance resolver (#8318, #8321, #8352, #8355, #8369, under #8370) and of recipe resolution (#8323, #8351, #8370): one resolver (`source_settings.py:445-460`, `language_policy.py:600-616`) and one design, this spec. The other issues are closed into it as their work lands; link them, do not copy their lines here.

Rulings from the independent review of the 2026-12-21 findings (owner's later rulings win):

- **Detection is evidence (#8321 vs #8355).** A detector's or a model's answer is a guess in the sense of "3. An answer says its level and its source". A setting is applied only when a person accepts it, or a folder setting exists; nothing applies a guess on its own.
- **A folder's choice wins over automatic language matching (#8323 vs #8351).** The recipe a unit is read by is the chain's ("4. A recipe is a fact on the chain"), never replaced by a recipe picked because the language matches. A one-run override is explicit: the person names the recipe for that run, and it does not become the unit's recipe.
- **Provenance (#8336 vs #8394).** An import whose provenance is unknown is asked about and stays "unknown" until answered; it is never defaulted to machine or to person. This spec's sources are the five of section 3; "unknown" is the absence of an answer, not a sixth source.
