# Knowledge Graph — names, statements, review and the graph — Design Spec (#6283, #6280, #5380)

> Milestone: kg-entities-and-statements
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
> (authorities, RDF), `project-gazetteer-and-names.md` (the authority lists, whose behaviours this
> spec schedules), `kg-confidence-and-provenance.md` (how sure each name, merge, statement, date,
> place and authority link is, who made it, how figures combine, what a threshold may do, and
> the search), `kg-interactions.md`, `hermeneutic-layer.md`, `../explore/networks.md`,
> `../explore/time.md`, `../explore/place.md`, `../source/cataloguing.md` and the names and
> statements steps in `../source/models-chains-and-projects.md`.
> **Revised 2026-11-20:** section J and Stage 8 added (the training set, the scorers and the trainers for the names,
> statements and linking models, read against the code, with a first measurement on a Mac).
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired ·
> **[GAP]** intended, never built · **[BROKEN]** code contradicts the line.

## Intent (the design)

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

## Prior art (what we adopt)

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

## Words

- **Name** (entity): a person, place, organisation or event the pages name, with one preferred
  form and every form as written (`names`, `aliases`). Types: `person`, `location`,
  `organization`, `event`; `concept` only for a thing a project declares; a **date** is a value
  on a statement or a page, never an entity.
- **Mention**: one form on one stretch of one page's reading (anchored to the line, #5488).
- **Statement** (claim): subject, verb, object, each copied from the page, resting on its line,
  with a date and a place as values where the page gives them, and who made it.
- **Proposal**: a name, statement, merge or link a model or rule made; it stays a proposal until
  a person decides. **Decision**: verified, rejected, or merged, by a person, remembered.
- **Lens**: a scoped review list (a folder's people; a folder's places; one name's statements).

## Behaviors

### A. Extraction: which model, versioned, costed, never twice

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
- `kg.names.gate` — **[PARTIAL]** (#5008, #6768) a name
  saved is somebody or somewhere: a whole-name date or a bare role word is refused, a name is
  never trimmed, a role word never refuses a longer name (`svo_quality.usable_entity_name`;
  `source.job.find-names.not-a-date-or-a-role`). Built: tested for a date in figures. Not
  built: a bare month name, a weekday, a century, a relative day and a date written out in words
  all pass as names (probed 2026-11-20; two month names were stored as a person and an
  organisation in a ten-page run of the tagger), which is one of the three ways a date reaches
  the graph views as a node (`kg.graph.dates-are-never-nodes`). *Test:*
  `fichero-server/tests/unit/knowledge/test_name_quality.py`.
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

### B. Resolution and merge: proposals, per folder, never automatic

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
- `kg.resolve.unmistakable-auto-merge` — **[GAP]** (#6280, #4842; owner ruling 2026-10-29) a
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

### C. Statements: one of the names says or is said something, on its line

- `kg.statements.subject-is-a-page-name` — **[OK]** a statement's subject is one of the page's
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
- `kg.statements.object-role` — **[GAP]** (#3808, #5541) a statement's object carries a role
  where the extraction knows it (patient, recipient, place, instrument), seeded from the
  language's dependency labels and the prompt's fields, so a renderer and a query can ask who
  received without re-parsing; coreference ("the said", honorifics, pronouns) is the
  `resolve-references` job #5541 names, between names and statements.
- `kg.statements.measured` — **[GAP]** (#5545, #5637) the bake-off compares the parser tier, a
  local model and a cloud model on the check set, precision and recall per statement, cost
  first; a prompt version is adopted only when it does not lose on the check set.
- `kg.statements.no-invented-english` — **[PARTIAL]** (#4914, #6771) a name with no statement gets no English "is" on a page that
  is not English (`source.extract.no-english-verb-on-another-language`). Built: for a page whose
  language the detector names. Not built: `_write_kg_rows` decides English from a detector run
  on the first 2,000 characters of the excerpt it is handed (500 characters from the import
  draft) and counts "could not tell" as English, without asking the document's recorded
  language or the project's; on ten Spanish pages 10 of 123 names got "is a person", "is a
  location" or "is a organization" (measured 2026-11-20). The page's resolved language
  (`llm.language_policy.resolve_language`, which the draft already computes) decides, and
  undetermined is never English. *Test:*
  `fichero-server/tests/unit/workflows/test_svo_fallback.py`.
- `kg.statements.review` — **[PARTIAL]** (#4691, #4768, #5416) a statement is `unreviewed`,
  `shortlisted`, `curated` or `rejected`; a person curates from the Claims table and the lens,
  single or multi-select, the table filters by state, and a machine actor is refused by
  `claim.transition`. Built: the routes and batch routes; not built: the table's verbs and
  filter, the refusal.

### D. The attribute link: folder names become the catalogue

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

### E. Review lenses

The Mac review surfaces themselves (layout, verbs in place, keyboard flow, the flagged group,
progress) are a first-class spec of their own, `../ui/review-names-and-statements.md`, with its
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

### F. The graph views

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

### F2. Before building

- `kg.build.step-zero-checks-the-map` — **[GAP]** (#6283; owner, 2026-10-29) before any other
  step, a builder confirms the review's map (`agent-work/status/briefs/kg-review-2026-10-29.md`,
  sections 2 to 7: what is built and where, what is stale, how extraction runs) against the
  current code and a real library, read-only, and corrects this spec's tags and the review where
  they are wrong, in one commit, before building on them; the test pins that every module and
  route the spec names exists and that the duplicate stores of section G are the ones in the code.

### G. One source of truth: the record for each fact, and the copy it retires

The rule: a fact is written once, in its record; a copy is either derived from the record by the
engine on read (or on change, rebuildable) or retired. A migration is an audited, scan-first,
idempotent action that reads the copy, writes what the record lacks, and leaves the record's own
values alone; never a batch rewrite of a person's work.

| Fact | The record | Copies today | Migration |
|---|---|---|---|
| A name (person, place, organisation, event): preferred form, forms as written, type, state, maker | `KnowledgeEntity` (`names`, `curation_state`, `attribution_chain`) | the per-document `entities` artifact (`workflows/tools/entities.py`, `importers/manifest_import.py`) read by the app's `ArtifactEntityStore` for list rows and table cells; the folder's `catalogue_access_points` attribute (superseded by `catalogue_people`, `catalogue_places`, `catalogue_institutions`, typed by the graph at promote); the catalogue tool's people and places tables (`_build_data_from_claims`); `aliases` beside `names` | artifact names become page-scoped entities through `upsert_entity`, then the artifact and the app store go; access points become proposals (section D); the catalogue tables read `document_entity_ids`; `aliases` derived from `names` |
| A name's tie to a page: which stretch of which line | the mention: `source_supports` entry with its `source_anchor` on the segment (#5488) | `source_document_ids` on the entity; the alias scan's `entity_ids` on every claim; `pages_with_names` reading `source_document_ids` for the done-check | `source_document_ids` derived from the mentions (kept as a column only as a cache the engine fills); `entity_ids` recomputed as the names whose mention lies in the claim's span; the done-check reads mentions by run |
| A statement: subject, verb, object, line, maker | `KnowledgeClaim` (`subject_entity_id`, the role ids, `source_segment_id`, span) | the dated rows with the date as subject; the `claim_text_en` glosses; the parser's English "is" rows | dates become values (section C); glosses stay display-only; English rows pruned by the standing rule |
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
- `kg.one.mention-is-the-link` — **[GAP]** (#5488, #4932, #1562) a name's tie to a page is one
  record, the mention on a segment stretch; `source_document_ids` is derived from the mentions;
  a claim's `entity_ids` is the names whose mention lies within the claim's span, computed by
  the engine, never the alias scan; the done-check counts pages by the mentions a run wrote.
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
  a merge or a decision changes what they were built from.
- `kg.one.app-has-two-stores` — **[PARTIAL]** (#4984, #3186) `EntityStore` and `ClaimStore`
  are the app's only holders of names and statements; built: the stores; not built: the
  Claims table and the Inspector's knowledge section reading them, the artifact store retired.


### I. Compared on our own pages: names (#6385), then statements, coreference and links (#6386)

The owner asked (2026-11-07) how Fichero should find names, relations, coreference and authority links in OCR and HTR text, and whether tuning any of it is a recipe step. The answer is measured, not argued: every candidate is scored on the project's hand-labelled check set (`kg.names.measured`, Step 1.4), separately on clean text and on HTR text with its errors, through the ONE bake-off harness (`recipes/bakeoff.py`, one comparison code path, as the reader bake-off is), its figures kept with the run; nothing is bundled before its licence is read (`source.model.licence-class`, `cards.OPEN_LICENCES`; everything the app needs ships inside); output lands only in the claims layer with provenance, reviewable and curated, never silently written (`kg.statements.grounded`, `kg.statements.review`; the readable paragraph's rulings of 2026-09-18: the unit of editing is the claim, every edit audited and training data); corrections persist and feed the fine-tune; the best LLM labels are distilled into a small tuned model (`compute/distillation.md`, recipes distil step models). spaCy stays for tokens, sentences and lemmas whatever wins at names.

- `kg.compare.names-candidates-on-the-check-set` — **[GAP]** (#6385) engine. The names bake-off (`find-names-tag-words`) scores, per entity type (people, places, organisations and institutions, events; regiments and ships as organisations until the type list says otherwise), precision and recall on the project's check set, for each candidate that fits: (1) spaCy's transformer NER, stock and fine-tuned (`SpacyNERProvider`, `workflows/ner/providers.py`); (2) GLiNER zero-shot with the project's labels given at run time, then fine-tuned on a few hundred corrected spans; (3) the LLM-labelled set (local or cloud, `LLMNERProvider`) distilled into a small tagger; (4) a model trained on historical OCR-noisy text (the HIPE and Impresso lineage, a byte-level variant included); (5) NuNER or NuExtract zero-shot; (6) later, not in the comparison: entity linking to authority records (Step 7.3). Each candidate is a card with its licence class and where it runs; one whose licence is not open is measured by the by-hand script on a scratch engine and never bundled or offered. The figures are kept with the run and shown on the step card as `kg.names.measured` says, with the text class named (clean, HTR). Acceptance: on a fixture check set of ten pages with confirmed names, the harness reports precision and recall per type for every fitting candidate, twice (the clean text and the HTR text), through the one comparison path (a counting seam on `bakeoff` sees one scorer); a candidate whose card's licence is not in `OPEN_LICENCES` is in the by-hand table and absent from the step's candidates; the figures are on the run and the card.
- `kg.compare.names-fine-tune-is-a-recipe-step` — **[GAP]** (#6385, #5536) engine and app. When a person corrects names on a page the corrections are the labelled set (`kg.names.one-canonical-set`'s resolved proposals, exported as spans with their types), a recipe step `tune-names` fine-tunes the chosen tagger on them through the one trainer (`compute.tune.one-trainer-three-places`: this Mac for spaCy on an 8 GB Mac and GLiNER's small models, Hugging Face Jobs otherwise), the tuned model is measured on the held-out check pages against the stock one and the LLM (the same scorer), and the project uses it only when it wins past the band and the person takes it (`compute.tune.not-default-until-chosen`, `compute.tune.adopted-by-the-recipe`). Offered after the threshold the path sets (a few hundred corrected spans), as `recipe-designer.md` Step 11.1 offers Teach a model. Acceptance: 300 corrected spans on a fixture project produce a training set the trainer reads; a fake trainer returns a tagger whose figures sit beside the stock and LLM figures on the step card; the project's default changes only on the person's choice; the offer appears at the threshold and not before.
- `kg.compare.relations-candidates-on-the-check-set` — **[GAP]** (#6386) engine. The statements bake-off (`find-statements`, `kg.statements.measured`, Step 4.3) scores precision and recall of (subject, verb, object) statements on the check set, clean and HTR, for: GLiREL; REBEL (seq2seq triples); GLiNER multitask and GLiFormer relations; a schema-constrained LLM pass (NuExtract, or a local or cloud LLM with structured output, the prompt versioned, `kg.names.prompt-is-versioned`); and the deterministic spaCy SVO proposals that exist (`knowledge/spacy_svo.py`, the baseline). Every candidate's output goes through the grounding contract (`kg.statements.grounded`: no invented text, the span on the page) before it is scored, so a fluent model that invents is scored as wrong. KG construction pipelines built for retrieval (GraphRAG, LightRAG, AutoSchemaKG) are read for ideas and not candidates: they do not produce scholarly claims with provenance. Acceptance: on the fixture check set each candidate's statements are scored after the grounding filter, twice (clean, HTR); an invented statement counts against its candidate; the spaCy baseline's figures appear beside the rest.
- `kg.compare.coreference-candidates-on-the-check-set` — **[GAP]** (#6386) engine. Same person across a page or a document: fastcoref, spaCy's coreference, and an LLM pass are scored on the check set's confirmed mention chains (a mention is the link, `kg.one.mention-is-the-link`), by chain precision and recall; a resolved chain becomes a proposal in the folder resolution pass (`kg.resolve.folder-pass`), never a merge on its own (`kg.resolve.unclear-is-flagged`, `kg.resolve.person-wins`). Acceptance: on a fixture with confirmed chains the three candidates are scored; a chain the model resolves lands as a proposal with its evidence in the to-review route and merges nothing.
- `kg.compare.linking-candidates-on-the-check-set` — **[GAP]** (#6386, #6385 item 6) engine. Linking an entity to an authority record (`knowledge/authorities.py`'s canonical URIs: Wikidata, the gazetteers, the authority files): GLiNER-Linker with reranking, ReFinED, BLINK and GENRE, and plain Wikidata and authority-file lookups are scored on the check set's confirmed links (accuracy at 1, and the share left unlinked when nothing fits), clean and HTR; a link is a proposed `same_as` per type (`kg.attr.links-proposed-per-type`, Step 3.3), confirmed by a person, and the existing Wikidata enrichment (`knowledge/wikidata_enrich.py`) then runs on confirmed links only. Acceptance: on a fixture with confirmed links each candidate's accuracy and unlinked share are reported; every link a candidate makes is a proposal row, none written as fact; enrichment runs for a confirmed link and not for a proposed one.
- `kg.compare.link-prediction-is-a-suggestion` — **[GAP]** (#6386) engine. The PyKEEN link predictor that exists (`knowledge/pykeen_predictor.py`, TransE by default, RotatE as a second card) suggests missing edges into the review queue only (`kg.claim.review-queue`), each with its score and the statements it rests on, and never writes an edge; its suggestions are scored on held-out edges of the check set (hits at 10). Acceptance: predicted edges appear as review-queue rows with score and evidence and no claim row exists until a person accepts one; hits at 10 is reported on the held-out edges.
- `kg.compare.winner-is-distilled-and-bundled-by-licence` — **[GAP]** (#6385, #6386) engine. For each of the four tasks the best LLM labels on the project's pages are distilled into a small tuned model where the comparison shows a small model within the band of the LLM (`distill.job.any-model-job`, `distill.adopt.within-bar`); a candidate is bundled with the app only when its licence class allows it (`source.model.licence-class`; a GPL or AGPL checkpoint carries its sheet as the YOLO cards do, `prep.licence.agpl-stated-on-the-card`) and otherwise stays a download the person chooses; the comparison tables (per task, per text class) are kept in `recipes/seed/measured-defaults.yaml` beside the readers' rows (`recipe-designer.md` Step 8.1's table, the same provenance fields). Acceptance: a task whose small student is within the band of the LLM on held-out pages is offered as the distilled card; a candidate with a non-open licence is never in the bundle manifest (`scripts/check_engine_imports_bundled.py`'s list) and is offered as a download with its sheet; the measured-defaults file holds one row per candidate per task per text class with its provenance.

### J. Teaching the names, statements and linking models: the set, the labels, the scorers, the trainers (#5536, #5545, #6385, #6386)

The loop is `compute/distillation.md`'s (teach, correct, train, evaluate, run anywhere, publish), and it is not restated
here. This section says what that loop needs for the three knowledge-graph steps and does not have: which corrections
are ground truth, the one file a training set is, how each step is scored, and which small models are trained where.
Read against the code on 2026-11-20. What exists: a name is a mention with a span in the page's text
(`workflows/tools/extractors.write_mentions`, read back by `export_service.record_mentions`); a person's rulings on a
mention are kept per span (placed or fixed: `MENTION_CORRECTED_BY`; taken away: `MENTIONS_REFUSED`, the routes
`/mentions/repoint` and `/mentions/respan` in `api/routes/entity/entities.py`); an entity and a claim each carry a
review state (`EntityCurationState`, `ClaimCurationState`); every merge, split and authority link is an audit row
(`EntityMergeAudit`); the step's offer says in words that no trainer exists (`recipes/train_offers.WAYS`,
`recipes/jobs.DISTIL`: names "not built yet", statements "not built yet", vectors "nothing to distil"). What does not
exist: any code that turns those rulings into a training set, any scorer for names, statements or links (the evaluation
job scores readers by CER and nothing else, `training/evaluation.py`), any trainer for a tagger or a language model
(the only LoRA trainer is the vision one, `training/hf_vision_lora_train.py`), and any mark that says a page's names
were checked through.

**A first measurement (2026-11-20, by hand, on an M4 Mac with 24 GB; no Fichero code, because none exists).** It proves
the pipeline runs and what it costs; it does not show how good any model is, because the labels were a model's and no
person checked them. 72 transcribed English diary pages (about 700 characters each), split by volume: 48 to train on
(three volumes), 8 to stop on (a fourth), 16 held out (a fifth). The teacher was an open 7-billion-parameter language
model at 4 bits under MLX; the kinds were person, place, organization and date; the scorer was the strict one of
`kg.teach.names-scorer`.

| | Result | Time | Memory | Size |
| --- | --- | --- | --- | --- |
| Teacher labels 72 pages | 916 names returned, 60 (6.6%) not written on the page as returned and so not usable; 1,008 mentions kept | 10.7 s a page (20 tokens a second); 13 minutes in all | 4.8 GB | 4.3 GB download |
| spaCy's stock small English pipeline, as shipped, on the 16 held-out pages | F1 0.18 against the teacher (precision 0.17, recall 0.20) | 0.016 s a page | 0.6 GB | 15 MB |
| spaCy trained from that pipeline on the 48 pages (679 mentions), 30 passes, best pass kept by the 8 validation pages | F1 0.48 (precision 0.51, recall 0.46); person 0.45, place 0.56, organization 0.24 on 21, date 0.50 on 15 | 41 s to train on the CPU | 0.6 GB | 15 MB |
| spaCy trained from nothing on the same pages | F1 0.47; organization 0.00 on 21 | 30 s | 0.6 GB | 4 MB |
| A 1.5-billion-parameter open language model at 4 bits, asked with no training | F1 0.27 (precision 0.59, recall 0.18); 7 of 16 answers could not be read as a list | 4.0 s a page | 1.4 GB | 0.9 GB download |
| The same model with a LoRA adapter (8 layers, 0.17% of its weights, 150 steps of 2 pages) under MLX's trainer | F1 0.55 (precision 0.61, recall 0.50); person 0.62, place 0.62; 2 of 16 answers unreadable; 29 of 165 names (18%) not written on the page | 5.4 minutes to train; 3.3 s a page to run | 5.0 GB while training, 1.6 GB to run | a 22 MB adapter |

What it shows for the design: (1) both trainers run on a Mac in minutes inside 5 GB, so `kg.teach.spacy-trained-on-this-mac`
and `kg.teach.extractor-lora-on-this-mac` need no machine elsewhere to start; (2) on 48 pages the adapter beats the tagger by
seven points and costs two hundred times the seconds a page, which is the trade `kg.teach.cheapest-as-good-is-offered` must
put in front of a person, and 48 pages is too few to settle it; (3) three of 679 spans did not fall on spaCy's token
edges and were dropped, so the count must be on the manifest (`kg.teach.one-set-three-writers`); (4) a small model taught by
an adapter still returns names that are not on the page (18%) and answers that are not a list (2 of 16), so grounding
and a counted refusal come before scoring (`kg.teach.teacher-names-must-stand-on-the-page`); (5) organization and date
had 21 and 15 held-out mentions and their figures differ by up to 24 points between the two tagger runs, which is why a kind under 20
mentions is not judged (`kg.teach.names-scorer`); (6) the error table was the useful output: after training the tagger's
errors were 68 missed, 48 invented, 33 wrong boundary, 8 wrong kind. Not measured: anything against a person's
corrections, HTR text with its errors, Spanish, statements, linking, a Hugging Face Job, a cluster.

- `kg.teach.precision-from-review-decisions` — **[OK]** (#5545) engine. Before any check set exists, the engine
  answers, per maker (provider, model, prompt version, run) and per kind of name, how many of its names a person
  verified, rejected or merged away, and how many of its statements a person curated or rejected: the precision of each
  maker on what was reviewed, with the count reviewed beside it and the words "of the reviewed, not of all" on every
  figure. It reads the review states and the attribution chain that exist; it needs no new data. It is not recall and
  never stands in for the check set. Built (`knowledge/review_precision.precision_from_review_decisions`): a name
  merged into another counts as right, a shortlisted statement is not counted as reviewed; a names run records no
  prompt version and a claim no run today, so those fields read none. *Test:*
  `fichero-server/tests/unit/knowledge/test_precision_from_review_decisions.py` (two makers, one with 8 verified and 2
  rejected names, one unreviewed: 0.80 on 10 for the first, "not reviewed" for the second).
- `kg.teach.page-is-checked-for-names` — **[PARTIAL]** (#5545) engine and app. A page counts as ground truth for names
  only when a person has marked its names checked: every name on it is confirmed or placed and what is left is not a
  name. A tagger learns "not a name" from every word that carries no label, so a page with three confirmed names of
  twenty teaches it to miss seventeen; pages with some names confirmed and no mark are never in a training or
  held-out set, and the set says how many were left out for it. The mark is per page and per kind of work (names;
  statements, separately), names who made it and when, and is cleared in words when the page's text changes under it
  (a correction of the reading after the mark). The check set of `kg.names.measured` is the pages that carry the mark.
  Built (engine): the audited, undoable action `page.mark_checked` (`work`: names or statements,
  `api/routes/document/page_checked.py`), which returns the page's state; the mark keeps who, when and a fingerprint
  of the page text a mention's offsets count in, and reads as cleared, in words, once that text differs
  (`knowledge/page_checked.checked_state`); `checked_pages` lists the marked pages. Not built: the mark in the app
  with its read route (a route no app code calls is a gap in the endpoint coverage matrix, so the two come together),
  and the set's count of pages left out for want of it (the builder, `kg.teach.names-set-from-corrections`).
  *Test:* `fichero-server/tests/unit/knowledge/test_page_checked_for_names.py` (a marked page is in, per kind of work, and
  undo takes the mark away; correcting its reading clears the mark and says so). Not yet tested: an unmarked page
  with confirmed names left out of the set and counted.
- `kg.teach.names-set-from-corrections` — **[GAP]** (#5536) engine. One builder writes the names set from the
  checked pages: for each page its standing text (`actions/page_text_cache.standing_text`) and its mentions as spans
  (start, end, kind, entity) from the one mention reader (`export_service.record_mentions`), leaving out names a
  person rejected and spans a person took away, and never including a name with no place on the page (an unanchored
  mention is counted and left out). Overlapping spans keep the longer. The set is split by document (a folder or a
  volume), never by page within one, into train, validation and held-out, and the held-out pages are the ones no
  candidate saw (`training.set.held-out-picked-across-folder`). The set is one file of lines, each
  `{"id", "document", "split", "text_class", "text", "spans": [[start, end, kind, entity_id]]}`, with a manifest
  beside it: the pass each page's text came from, counts per kind and per split, and what was left out and why. The
  same pages and rulings give the same file. *Test (to write):* test_names_set_from_corrections.py (a fixture project
  with two folders: spans read back at their offsets; a rejected name and a refused span absent; an unanchored name
  counted; no document on both sides of the split; a second build is byte-identical).
- `kg.teach.one-set-three-writers` — **[GAP]** (#5536, #6385) engine. Every trainer reads that one file through a
  writer, and no trainer has a set of its own: spaCy's binary documents (a span that does not fall on token edges is
  dropped and counted on the manifest, never silently); chat lines for a language model (the page as the question, the
  names as a list of exact text and kind as the answer, the prompt the registry's versioned one,
  `kg.names.prompt-is-versioned`); tokens with begin and inside tags for a token classifier on Hugging Face. Both text
  classes are written when the page has both (the corrected reading and the raw reading it was corrected from, the
  spans carried across by `actions/highlight_reanchor`'s re-anchoring), because the model will run on raw readings.
  *Test (to write):* test_names_set_writers.py (the three forms of one fixture set agree on every span that survives;
  the dropped count is on the manifest).
- `kg.teach.teacher-names-must-stand-on-the-page` — **[PARTIAL]** (#5488, #5337) engine. A teacher's name becomes a
  lesson only where its text is found on the page as written; one that is not is kept unanchored with its reason and
  never enters a set, and the share a teacher lost this way is on its run and its card, because a teacher that
  rewrites spellings teaches nothing. Built: the anchoring and the reason (`write_mentions`, `NAME_NOT_WRITTEN`). Not
  built: the share per run, and a teacher run for names as a step with a sample (`distill.loop.teacher-any-step`).
  *Test (to write):* test_teacher_names_grounded_share.py (a fake teacher returns ten names, two respelled: eight
  mentions, two unanchored, "2 of 10 not on the page" on the run).
- `kg.teach.names-scorer` — **[GAP]** (#5545) engine. One function scores names for every candidate, in the bake-off
  and after training (`training.eval.names-precision-recall` is this line's figure): a predicted mention is right when
  its start, its end and its kind all match a checked one; precision, recall and F1 per kind and over all, each with
  the number of checked mentions it rests on, and a kind with fewer than 20 checked mentions reads "too few to judge"
  and is never ranked on. Beside the strict figures, the same three counting any overlap with the right kind, so a
  boundary habit is told from a miss. The spread of F1 over three held-out splits is the names noise band, as the
  readers' is (`training.regression.noise-band-one-number`). *Test (to write):* test_names_scorer.py (a perfect, a
  boundary-off-by-one, a wrong-kind and an empty prediction each give their known figures; a kind with five
  mentions reads too few).
- `kg.teach.names-error-table` — **[GAP]** (#5545) engine. With every names score comes a table of what went wrong,
  each row with its count and three examples a person can open on the page: the wrong kind (the right stretch, named a
  place when it is a person); the wrong boundary (a title or an office taken into the name, a surname cut); invented
  (a stretch that overlaps no checked name: a role, a common noun, a date); missed entirely; and, for a language
  model, a name it returned that is not written on the page. The table is per kind and per text class, kept with the
  run, and is what the step card shows under the figures (`training.errors.*` in
  `compute/training-and-evaluation.md` is the readers' form of the same idea). *Test (to write):*
  test_names_error_table.py (one fixture page with one error of each kind: five rows of one, each with its example).
- `kg.teach.spacy-trained-on-this-mac` — **[GAP]** (#5536) engine. The names trainer for a tagger is spaCy, trained
  whole on this Mac as a job in the local machine-learning lane (`compute.tune.on-this-mac`), from the language's
  stock pipeline when one is installed and from an empty one otherwise, with the project's kinds as its labels; it
  stops on the validation pages, not on a fixed count of passes; the pipeline it writes lands in the model store as a
  folder the step can be pinned to (`knowledge/spacy_ner._stored_path`, `runtime.spacy.pin-is-honoured`) with a card
  that names its set, its base, its seed and its scores; it is offered only above the threshold the offer names
  (`recipes/train_offers.WAYS` loses its "no spaCy trainer" sentence) and is never the step's model until the gate
  passes it and a person takes it (`distill.gate.one-rule`). The same script runs as a Hugging Face Job and on a
  cluster with no change (`compute.tune.one-trainer-three-places`); it needs no accelerator. *Test (to write):*
  test_spacy_names_trainer.py (a twelve-page fixture set trains on CPU in the test, the pipeline loads from the store
  by its pin, its card holds set, base and scores; a set under the threshold is refused in words).
- `kg.teach.extractor-lora-on-this-mac` — **[GAP]** (#5240, #6385; #6795 "A small language model taught to find
  names and statements: LoRA with mlx-lm on this Mac, the same set as a PEFT job elsewhere") engine. A small open
  language model is taught to answer the names prompt (and, from the statements set, the statements prompt) by an
  adapter: on an Apple-silicon Mac with MLX's trainer as a job in the local lane, on Hugging Face Jobs or a cluster
  with the transformers trainer the vision LoRA uses (`training/hf_vision_lora_train.py`), from the same chat lines.
  Its answers go through the same grounding as any model's (a name not on the page is dropped and counted;
  `kg.statements.grounded`) before they are scored. The adapter lands as a model the step can choose, merged and
  converted as the vision student is (`training/mlx_landing.py`, `compute.tune.convert-for-mlx`). It is offered when
  the tagger's score on the held-out pages is below the teacher's by more than the bar, never by default: it is the
  costlier student. *Test (to write):* test_extractor_lora_set_and_landing.py (a recording stand-in for the trainer:
  the chat lines it is given match the set; the adapter it returns lands with a card; an answer naming a string not
  on the page is dropped before scoring).
- `kg.teach.statements-set-and-scorer` — **[GAP]** (#5545, #5637, #6386) engine. The statements set is the claims a
  person curated on pages marked checked for statements, each as subject, verb and object with their spans and the
  entities they resolve to; rejected claims are kept as counted wrong answers. A predicted statement is right when its
  subject and object fall on the checked statement's spans (or resolve to the same entities) and its verb is the same
  after the normaliser the claims table uses; precision is always reported; recall only on pages marked checked for
  statements, and where there are none the figure reads "precision only". The error table names: a wrong subject, a
  wrong object, a wrong verb, an invented statement, a statement about a date or a role as if it were a person
  (`kg.statements.grounded` already refuses the ungrounded ones before scoring). `kg.statements.measured` and
  `kg.compare.relations-candidates-on-the-check-set` use this scorer and no other. *Test (to write):*
  test_statements_set_and_scorer.py (five curated and two rejected claims on a fixture page: a candidate repeating a
  rejected claim loses precision; a page not marked gives precision only).
- `kg.teach.linking-set-and-scorer` — **[GAP]** (#6386, #6280) engine. The linking set is read from decisions that
  already exist: every merge a person made is a pair that is one thing; every split, undone merge and rejected
  proposal is a pair that is two; every authority link a person confirmed is a name with its record
  (`EntityMergeAudit`, the resolution rules). A resolver (the folder pass's rules, an embedder with a threshold, a
  language model asked) is scored on held-out pairs by precision and recall of the pairs it would propose, and a
  linker by the share of names whose first candidate is the confirmed record and the share it rightly leaves
  unlinked. The two similarity thresholds the writer uses (`knowledge/entity_vectors.py`, 0.92 and 0.75) are
  constants that were never measured; where an embedder is used to propose at all (`kg.resolve.folder-pass` rules it
  out as a source of merges), its threshold is the one this scorer finds for the project and is shown with the
  figure. Teaching an embedder on these pairs is the vectors row of `compute/distillation.md` and is not scheduled before the scorer
  shows the stock embedder losing to the rules. *Test (to write):* test_linking_set_and_scorer.py (three merges, one
  split and one rejected proposal: five pairs with their truth; a resolver proposing the split pair loses precision).
- `kg.teach.cheapest-as-good-is-offered` — **[GAP]** (#5941, #6385) engine. For each of the three steps the
  candidates measured on the same held-out pages are listed with score, the seconds a page takes here, the memory
  they hold and the cost of the whole project, and the one offered is the cheapest whose score is within the noise
  band of the best (the readers' rule, `recipes/bakeoff.recommend`, with the names scorer in place of CER); the
  sentence says so ("as good as the hosted model on 40 pages, free, 0.02 s a page"). A person may choose any other.
  *Test (to write):* test_names_cheapest_as_good.py (a tagger within the band of a hosted model is offered; one
  outside it is listed, not offered).
- `kg.teach.runs-anywhere-and-is-published` — **[GAP]** (#5971, #5240) engine. A trained tagger is a folder that runs
  wherever the engine runs, the remote runner included; an adapter runs under MLX on a Mac and under transformers
  elsewhere, and its card names both builds (`compute.engine.same-card-resolves-by-platform`). Publishing either to
  the person's Hugging Face account is the one publishing path (`compute/jobs-and-fine-tuning.md` Stage 2): private
  unless the person says otherwise each time, with the card's set counts, scores per kind and error table, and never
  the pages or the names themselves unless the project's rights allow it. *Test (to write):*
  test_names_model_card_for_publishing.py (the card of a trained tagger holds counts and scores and no page text).

## Build order

### Stage 0 — Check what is running today

#### Step 0.1 — The review's map confirmed against the code and the data (#6283)
- Behaviours: `kg.build.step-zero-checks-the-map`
- Tests: fichero-server/tests/unit/kg/test_kg_spec_map_matches_code.py
- Size: S

### Stage 1 — Names a person can review (engine first)

#### Step 1.1 — Versioned prompts and the no-rerun rule (#6278, #6127)
- Behaviours: `kg.names.prompt-is-versioned`, `kg.names.never-twice`
- Tests: fichero-server/tests/unit/llm/test_names_statements_prompts_versioned.py, fichero-server/tests/unit/recipes/test_names_never_twice_same_model_and_prompt.py
- Size: S

#### Step 1.2 — One canonical set: a draft is a proposal, resolved, never left beside (#6285, #4869)
- Behaviours: `kg.names.one-canonical-set`, `kg.names.says-who-made-it`
- Tests: fichero-server/tests/unit/recipes/test_draft_never_counts_as_done.py, fichero-server/tests/unit/kg/test_draft_taken_back_when_model_writes_page.py, fichero-server/tests/unit/kg/test_entity_says_who_made_it_to_spec.py
- Depends on: 1.1
- Size: M

#### Step 1.3 — The folder lens route (#4978, #2020)
- Behaviours: `kg.lens.folder-names`, `kg.lens.statements-of-a-scope`
- Tests: fichero-server/tests/unit/api/test_folder_names_lens_route.py, fichero-server/tests/unit/api/test_entity_scope_leaks_and_page_links.py
- Depends on: 1.2
- Size: M

#### Step 1.4 — The check set and the measured step (#5545)
- Behaviours: `kg.names.measured`, `kg.names.cost-shown-first`, `kg.names.tagger-is-a-seed`
- Tests: fichero-server/tests/unit/recipes/test_names_check_set_precision_recall.py, fichero-server/tests/unit/recipes/test_names_paths_offer_the_chooser.py
- Depends on: 1.1
- Size: M

#### Step 1.5 — The mention is the link; entity_ids and source pages derived (#5488, #1562)
- Behaviours: `kg.one.mention-is-the-link`, `kg.one.names-not-aliases`, `kg.one.mention-links-segments-and-translations`
- Tests: fichero-server/tests/unit/kg/test_mention_is_the_one_link.py, fichero-server/tests/unit/kg/test_entity_ids_from_mentions_not_alias_scan.py, fichero-server/tests/unit/kg/test_names_field_is_the_record.py
- Depends on: 1.2
- Size: M

### Stage 2 — Resolution as proposals, per folder

#### Step 2.1 — Stop write-time similarity pairs; withdraw the old queue (#6280, #4842)
- Behaviours: `kg.resolve.no-write-time-embedding-pairs`
- Tests: fichero-server/tests/unit/kg/test_writer_queues_no_similarity_pairs.py, fichero-server/tests/unit/kg/test_old_similarity_pairs_withdrawn_not_rejected.py
- Size: S

#### Step 2.2 — The folder resolution pass (#6280, #5107)
- Behaviours: `kg.resolve.folder-pass`, `kg.resolve.person-wins`, `kg.resolve.unmistakable-auto-merge`, `kg.resolve.unclear-is-flagged`
- Tests: fichero-server/tests/unit/kg/test_folder_resolution_pass_proposes_groups.py, fichero-server/tests/unit/kg/test_person_decision_wins_over_a_run.py, fichero-server/tests/unit/kg/test_unmistakable_merge_rule.py, fichero-server/tests/unit/kg/test_unclear_names_are_flagged_not_merged.py
- Depends on: 2.1
- Size: M

#### Step 2.3 — The to-review route: every flagged item with its evidence; decisions audited (#1677, #4828)
- Behaviours: `kg.lens.to-review`, `kg.lens.decision-audited-undoable-teaches`
- Tests: fichero-server/tests/unit/api/test_to_review_lens_route.py, fichero-server/tests/unit/api/test_review_decisions_audited_and_undoable.py
- Depends on: 2.2
- Size: M

#### Step 2.4 — Known names given to the prompts (#5725)
- Behaviours: `kg.names.known-names-given`
- Tests: fichero-server/tests/unit/workflows/test_names_prompt_carries_known_names.py
- Depends on: 2.2
- Size: S

#### Step 2.5 — The lens in the app: proposals, merge and split, the sidebar count (#5110, #4828)
- Behaviours: `kg.lens.proposals`, `kg.resolve.merge-and-split-have-a-door`, `kg.lens.counts-in-the-sidebar`
- Tests: fichero/Tests/Unit/general/Views/Library/FolderNamesLensTests.swift, fichero/Tests/Unit/general/Views/Library/ToReviewLensTests.swift
- Depends on: 2.3, 1.3
- Size: M

### Stage 3 — The attribute link to the catalogue

#### Step 3.1 — Folder people, places and institutions as attributes (#6283, #5365)
- Behaviours: `kg.attr.folder-names-are-attributes`, `kg.attr.entry-shows-state`
- Tests: fichero-server/tests/unit/kg/test_folder_names_become_attributes.py, fichero-server/tests/unit/recipes/test_access_points_read_as_proposed_names.py, fichero-server/tests/unit/api/test_routes_export.py
- Depends on: 2.2
- Size: M

#### Step 3.2 — The authority sheet and its export (#5380, #5603)
- Behaviours: `kg.attr.authority-sheet`, `kg.attr.authority-sheet-export`, `kg.lens.one-name`, `kg.attr.person-fields`, `kg.attr.place-fields`
- Tests: fichero-server/tests/unit/api/test_authority_sheet_route.py, fichero-server/tests/unit/api/test_authority_sheet_export_rows.py, fichero/Tests/Unit/general/Views/Reader/AuthoritySheetInReaderTests.swift
- Depends on: 3.1
- Size: M

#### Step 3.3 — Links proposed per type (#4758, #3528)
- Behaviours: `kg.attr.links-proposed-per-type`, `kg.attr.sheets-are-views`
- Tests: fichero-server/tests/unit/kg/test_authority_links_proposed_per_type.py, fichero-server/tests/unit/api/test_person_and_place_sheets_are_views_of_entities.py
- Depends on: 3.2
- Size: S

#### Step 3.4 — Every name list reads the record: catalogue tables, entities artifact, app stores (#5597, #3861, #5365)
- Behaviours: `kg.one.entity-is-the-record`, `kg.one.entities-artifact-retired`, `kg.one.catalogue-reads-the-record`, `kg.one.app-has-two-stores`
- Tests: fichero-server/tests/unit/kg/test_entities_artifact_migrates_to_scoped_entities.py, fichero-server/tests/unit/workflows/test_catalogue_tables_read_the_entity_record.py, fichero/Tests/Unit/general/Models/EntityStoreIsTheOnlyNameHolderTests.swift
- Depends on: 3.1, 1.5
- Size: M

### Stage 4 — Statements worth reading

#### Step 4.1 — Dates are values, never subjects (#5008, #4659)
- Behaviours: `kg.statements.dates-are-values`
- Tests: fichero-server/tests/unit/workflows/test_dates_stored_as_values_not_claims.py, fichero-server/tests/unit/kg/test_dated_rows_repair_is_scan_first.py
- Size: M

#### Step 4.2 — Curation from the Claims table and the lens (#4691, #4768, #5416)
- Behaviours: `kg.statements.review`
- Tests: fichero-server/tests/unit/api/test_claim_transition_refuses_a_machine_actor.py, fichero/Tests/Unit/general/Views/Library/ClaimsTableCurationTests.swift
- Depends on: 4.1
- Size: S

#### Step 4.3 — Measured statements; object roles (#5545, #5637, #3808)
- Behaviours: `kg.statements.measured`, `kg.statements.object-role`, `kg.names.types`
- Tests: fichero-server/tests/unit/recipes/test_statements_bakeoff_precision_recall.py, fichero-server/tests/unit/knowledge/test_object_role_from_parse.py
- Depends on: 1.4
- Size: M

#### Step 4.4 — Dates and places have one home; derived stores follow (#5597, #4600, #5361)
- Behaviours: `kg.one.dates-one-home`, `kg.one.places-one-home`, `kg.one.derived-stores-follow-the-record`
- Tests: fichero-server/tests/unit/kg/test_dates_artifact_and_catalogue_dates_derive_from_the_record.py, fichero-server/tests/unit/kg/test_claim_place_points_at_the_place_entity.py, fichero-server/tests/unit/kg/test_derived_stores_rederive_on_change.py
- Depends on: 4.1
- Size: M

### Stage 5 — Graph views on reviewed names

(Stage 6, the review surfaces, is in `../ui/review-names-and-statements.md`; it depends on stages 1 and 2.)

#### Step 5.1 — Named edge rules with evidence; GEXF and GraphML out (#5032, #5034)
- Behaviours: `kg.graph.edge-rule-is-named`, `kg.graph.export-first`
- Tests: fichero-server/tests/unit/kg/test_edge_rules_carry_evidence.py, fichero-server/tests/unit/kg/test_gexf_graphml_export_opens_in_a_parser.py
- Size: M

#### Step 5.2 — Measures as lens columns; the neighbourhood with a legend (#5551, #4605)
- Behaviours: `kg.graph.measures-are-columns`, `kg.graph.neighbourhood`
- Tests: fichero-server/tests/unit/kg/test_scope_measures_named_by_rule.py, fichero/Tests/Unit/general/Views/Library/GraphEdgeLegendTests.swift
- Depends on: 5.1, 2.5
- Size: M

#### Step 5.3 — Timeline, map and paragraph read the reviewed values (#5037, #4600, #4832)
- Behaviours: `kg.graph.timeline-and-map-read-values`, `kg.graph.paragraph-from-reviewed`
- Tests: fichero-server/tests/unit/kg/test_timeline_map_rows_from_values.py, fichero/Tests/Unit/general/Views/Inspector/ParagraphUsesEngineRendererTests.swift
- Depends on: 4.1, 3.3
- Size: M

### Stage 6 — Names compared on our own pages; the fine-tune as a recipe step (#6385)

#### Step 6.1 — the names bake-off over the candidates, per type, clean and HTR, licence read first (#6385)
- Behaviours: `kg.compare.names-candidates-on-the-check-set`
- Tests: fichero-server/tests/unit/kg/test_spacy_ner.py, fichero-server/tests/unit/recipes/test_candidates_filtered_then_ranked_4950.py, test_names_bakeoff_candidates.py (not yet written)
- Depends on: 1.4
- Size: M

Order: the check set gains the HTR text beside the clean text per page (the page's raw reading and its corrected one); the candidate cards (spaCy stock and tuned, GLiNER, the distilled tagger, the HIPE-lineage model, NuNER) with licence class and place; the bake-off's names scorer per type over the one path; the by-hand script for non-open candidates on a scratch engine (the Step 8.1 pattern). The decision the owner asked for is the table this step produces, read on the test-box check set first.

- test (to write): `test_names_bakeoff_candidates.py` in fichero-server/tests/unit/recipes/ (per-type precision and recall for each fitting candidate, clean and HTR; one scorer; the non-open candidate absent from the step and present in the by-hand table; figures on the run and the card)

#### Step 6.2 — `tune-names`: corrections are the labelled set, the tagger fine-tunes through the one trainer, measured against stock and the LLM, adopted only when taken (#6385, #5536)
- Behaviours: `kg.compare.names-fine-tune-is-a-recipe-step`
- Tests: fichero-server/tests/unit/training/test_adopt_past_the_noise_band_5700.py, test_tune_names_step.py (not yet written)
- Depends on: 6.1
- Size: M

Order: the span export from resolved proposals; the `tune-names` job on the one trainer (spaCy here on 8 GB, GLiNER small here, else Hugging Face); the measure beside stock and LLM; the offer at the threshold through Teach a model's page. The spaCy trainer #5536 names is this step. The span export, the scorer and the spaCy trainer themselves are Stage 8's Steps 8.2 to 8.4 (section J); this step is the recipe step that starts them and the offer.

- test (to write): `test_tune_names_step.py` in fichero-server/tests/unit/training/ (the span set from 300 corrections; the fake trainer's tagger measured beside the other two; the default unchanged until taken; the offer at the threshold)

### Stage 7 — Statements, coreference and links compared; suggestions never written; the winners distilled (#6386)

#### Step 7.1 — relation extraction compared after the grounding filter (#6386)
- Behaviours: `kg.compare.relations-candidates-on-the-check-set`
- Tests: fichero-server/tests/unit/knowledge/test_spacy_svo_validator.py, fichero-server/tests/unit/knowledge/test_svo_quality.py, test_statements_bakeoff_candidates.py (not yet written)
- Depends on: 4.3, 6.1
- Size: M

- test (to write): `test_statements_bakeoff_candidates.py` in fichero-server/tests/unit/recipes/ (each candidate scored after grounding, clean and HTR; an invented statement counts against; the SVO baseline beside)

#### Step 7.2 — coreference compared; a resolved chain is a proposal (#6386)
- Behaviours: `kg.compare.coreference-candidates-on-the-check-set`
- Tests: test_coreference_bakeoff.py (not yet written)
- Depends on: 7.1
- Size: S

- test (to write): `test_coreference_bakeoff.py` in fichero-server/tests/unit/recipes/ (the three candidates scored on chains; a chain lands as a proposal with evidence and merges nothing)

#### Step 7.3 — entity linking compared; a link is a proposal per type; enrichment on confirmed links only (#6386)
- Behaviours: `kg.compare.linking-candidates-on-the-check-set`
- Tests: fichero-server/tests/unit/kg/test_wikidata_enrich.py, test_linking_bakeoff.py (not yet written)
- Depends on: 3.3, 7.1
- Size: M

- test (to write): `test_linking_bakeoff.py` in fichero-server/tests/unit/recipes/ (accuracy at 1 and the unlinked share per candidate, clean and HTR; every link a proposal; enrichment only on a confirmed link)

#### Step 7.4 — link prediction as suggestions; the winners distilled and bundled by licence; the tables kept (#6386, #6385)
- Behaviours: `kg.compare.link-prediction-is-a-suggestion`, `kg.compare.winner-is-distilled-and-bundled-by-licence`
- Tests: fichero-server/tests/unit/kg/test_pykeen_predictor.py, test_kg_winners_distilled.py (not yet written)
- Depends on: 7.3
- Size: M

Nothing of Stages 6 and 7 is for the Monday build. The order inside each is engine first; the app shows the figures where the step card already shows the readers' (`recipe-designer.md` Step 6.1's measure table).

- test (to write): `test_kg_winners_distilled.py` in fichero-server/tests/unit/recipes/ (predicted edges as review rows with score and evidence; hits at 10; the student within the band offered; the non-open candidate out of the bundle manifest and offered as a download; the measured-defaults rows)

### Stage 8 — Teaching the names, statements and linking models (#5536, #5545, #6386)

Section J's behaviours, engine first. Steps 8.1 to 8.3 need nothing from Stages 6 and 7 and make their bake-offs
possible: the names scorer of Step 8.3 is the scorer Steps 1.4 and 6.1 call, and Step 8.4 is the trainer Step 6.2
starts. Each step is one builder step of at most 25 files.

#### Step 8.1 — precision from the review decisions that exist (#5545)
- Behaviours: `kg.teach.precision-from-review-decisions`
- Tests: fichero-server/tests/unit/knowledge/test_precision_from_review_decisions.py
- Size: S

- test: `test_precision_from_review_decisions.py` in fichero-server/tests/unit/knowledge/ (per maker and kind: verified, rejected, merged and the precision on the reviewed, with its count; an unreviewed maker reads "not reviewed"; the same for curated and rejected statements)

#### Step 8.2 — a page marked checked for names; the names set, one file with a manifest (#5545, #5536)
- Behaviours: `kg.teach.page-is-checked-for-names`, `kg.teach.names-set-from-corrections`, `kg.teach.teacher-names-must-stand-on-the-page`
- Tests: fichero-server/tests/unit/workflows/test_entity_reject_survives_reimport.py, test_page_checked_for_names.py (not yet written), test_names_set_from_corrections.py (not yet written), test_teacher_names_grounded_share.py (not yet written)
- Depends on: 8.1
- Size: M

Order: the mark as a route with its audit row and its clearing when the page's text changes; the builder over `record_mentions`; the split by document; the manifest; the share of a run's names that do not stand on the page.

#### Step 8.3 — the names scorer and its error table, through the one comparison path (#5545)
- Behaviours: `kg.teach.names-scorer`, `kg.teach.names-error-table`, `kg.teach.cheapest-as-good-is-offered`
- Tests: test_names_scorer.py (not yet written), test_names_error_table.py (not yet written), test_names_cheapest_as_good.py (not yet written)
- Depends on: 8.2
- Size: M

#### Step 8.4 — the set's three writers and the spaCy trainer as a job on this Mac (#5536)
- Behaviours: `kg.teach.one-set-three-writers`, `kg.teach.spacy-trained-on-this-mac`
- Tests: fichero-server/tests/unit/knowledge/test_one_spacy_pipeline_per_model_5370.py, test_names_set_writers.py (not yet written), test_spacy_names_trainer.py (not yet written)
- Depends on: 8.3
- Size: M

Order: the writers; the job kind beside `train-on-this-mac` with the gentle callbacks (`training/local.Gentle`); landing in the model store with a card; the offer's sentence and threshold (`recipes/train_offers.WAYS`, `recipes/jobs.DISTIL`).

#### Step 8.5 — statements: the set from curated and rejected claims, the scorer (#5545, #5637)
- Behaviours: `kg.teach.statements-set-and-scorer`
- Tests: fichero-server/tests/unit/knowledge/test_svo_quality.py, test_statements_set_and_scorer.py (not yet written)
- Depends on: 8.3
- Size: M

#### Step 8.6 — linking: the pairs from merges, splits and confirmed links, the scorer, the measured threshold (#6386, #6280)
- Behaviours: `kg.teach.linking-set-and-scorer`
- Tests: fichero-server/tests/unit/kg/test_models_propose_merges_to_spec.py, test_linking_set_and_scorer.py (not yet written)
- Depends on: 8.3
- Size: M

#### Step 8.7 — a small language model taught by an adapter, here and elsewhere; the card for publishing (#5240, #5971)
- Behaviours: `kg.teach.extractor-lora-on-this-mac`, `kg.teach.runs-anywhere-and-is-published`
- Tests: fichero-server/tests/unit/training/test_vision_lora_trainer.py, test_extractor_lora_set_and_landing.py (not yet written), test_names_model_card_for_publishing.py (not yet written)
- Depends on: 8.4, 8.5
- Size: M

Order: the MLX trainer as a job in the local lane with its memory read before it starts (`training.fit.by-memory-before-start`); the same chat lines as a Hugging Face Job; grounding before scoring; landing; the card.

## Test matrix (legs this surface touches)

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

## Open questions for the owner

None. Every question this spec raised was answered on 2026-10-29; the answers are in Rulings and
applied to the behaviours they name.

## Rulings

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
  `../ui/review-names-and-statements.md`.
- Merges are proposed, never automatic unless unmistakable: identical after accents and marked
  abbreviations are normalised, same type, on the same pages or folder
  (`kg.resolve.unmistakable-auto-merge`). Anything unclear, such as a gender variant of a given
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

## Future (ideas, not scheduled)

- Relation extraction trained on corrected statements (#5637's last clause).
- A whole-project network in an HTML view mode once the GEXF route has been used in practice
  (`../explore/networks.md`).
- CIDOC-CRM and Linked Art profiles for the export (#1678, #4826).
- Fine-tuning the Spanish tagger on confirmed names (#5536).
