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
> (authorities, RDF), `kg-store-and-query.md` (how the two tables are kept and asked at scale),
> `project-gazetteer-and-names.md` (the authority lists, whose behaviours this
> spec schedules), `kg-confidence-and-provenance.md` (how sure each name, merge, statement, date,
> place and authority link is, who made it, how figures combine, what a threshold may do, and
> the search), `kg-interactions.md`, `hermeneutic-layer.md`, `../explore/networks.md`,
> `../explore/time.md`, `../explore/place.md`, `../source/cataloguing.md` and the names and
> statements steps in `../source/models-chains-and-projects.md`.
> **Revised 2026-11-20:** section J and Stage 8 added (the training set, the scorers and the trainers for the names,
> statements and linking models, read against the code, with a first measurement on a Mac). On 2026-11-21 both moved to
> `kg-confidence-and-provenance.md` (section K and Stage 8).
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired ·
> **[GAP]** intended, never built · **[BROKEN]** code contradicts the line.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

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

Which step of a recipe makes a mention, a date, a link or a statement, what each rests on, and how the kinds Set Up
offers meet an entity's kinds is `../source/processing-model.md`, section D. The entity taxonomy (kinds, categories, what is
not an entity, and the folding of concept, citation and other) is defined in one place, `ontological-layer.md`, "The
entity taxonomy, in one place"; mention, statement and proposal are defined here.

- **Name** (entity): a person, place, organisation or event the pages name, with one preferred
  form and every form as written (`names`, `aliases`). Its kinds are `ontological-layer.md`'s; a **date** is a value
  on a statement or a page, never an entity.
- **Mention**: one form on one stretch of one page's reading (anchored to the line, #5488).
- **Statement** (claim): subject, verb, object, each copied from the page, resting on its line,
  with a date and a place as values where the page gives them, and who made it.
- **Proposal**: a name, statement, merge or link a model or rule made; it stays a proposal until
  a person decides. **Decision**: verified, rejected, or merged, by a person, remembered.
- **Original**: a name's form or a statement's subject, verb and object in the language the page
  writes them. It is the record. **Translation**: the same in the project's or collection's
  target, derived from the original, with its producer and date (section K).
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
- `kg.names.are-names-not-sentences-or-bare-abbreviations` — **[PARTIAL]** (#8585) a name the names step returns is a name: a sentence (more than eight words, or a clause that ends like one) and a bare abbreviation with no expansion ("Sr.", "D.", "Dn") are not stored as entities; each is kept in the run's summary (`flagged_names`) with its reason. The names prompt reads a list or a ledger entry by entry (one entry per line, a name then an amount) as well as prose. *Built:* `svo_quality.entity_name_rejection`, called by `extract_entities_only` before a name is written; the ledger note in the names prompt (`LEDGER_NAMES_NOTE`). *Not built:* proposing an expansion for an abbreviation from the page, and showing flagged names in the review queue. *Test:* `fichero-server/tests/unit/workflows/test_kg_entity_quality_8585.py`.
- `kg.names.tagger-is-a-seed` — **[GAP]** (#5536, #5545; owner ruling 2026-10-29) the bundled
  Spanish tagger is assessed on the project's check set before it is offered as a names source;
  on the test box it is not good enough (the review, section 4.1: offices as people, given names as
  places, cut surnames, a hundred names a page), so by default it runs only as a free seed whose
  names are proposals into the canonical set and never the catalogue's names by themselves; a
  project where it measures well on the check set may choose it as the step's source; a tagger
  fine-tuned on the project's confirmed names (#5536) is measured the same way.
- Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section H: `kg.names.gate` (id kept; Step 2.1, #6768).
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
- `kg.resolve.unmistakable-auto-merge` — **[GAP]** (#6280, #4842; owner ruling 2026-10-29) **WITHDRAWN 2026-12-22 (#8479) by `graph.identity.spelling-never-joins` in `kg/generic-graph.md`: spelling alone joins nothing, even in one folder; the text below is kept as history.** a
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

- `kg.statements.subject-is-a-page-name` — **[PARTIAL]** (#8482: refused at `save_claim` and the claim create and edit routes; the statements pass is the only other writer not yet pinned) a statement's subject is one of the page's
  names, the agent of the verb, never a pronoun or a date; a dated statement with no subject
  goes to the one person or organisation named in its words; the page is read as running text
  and each statement rests on its line through the offset map
  (`source.job.find-statements.not-a-date-or-swapped`). *Tests:*
  `fichero-server/tests/unit/workflows/test_statements_dates_not_subjects.py`,
  `fichero-server/tests/unit/knowledge/test_name_quality.py`.
- `kg.statement.source-is-the-line` — **[PARTIAL]** (#8577) a statement is written only with the
  anchor to the line or span it was read from: `save_claim` given a character span of a page that
  has a reading order, and no anchor, resolves the line (segment, reading and span in it) through
  the page's line map. Every statement links to the line and page it came from; a statement whose
  evidence cannot be placed is stored as unplaced and shown as such, never with its own predicate as
  the source. *Built:* the write-time resolution (`_page_anchor.anchor_from_line_map`, called by `save_claim`); a
  statement's `source_excerpt` is the verbatim quote or the page, never its own predicate (the fallback to the
  predicate is removed); the extractor already marks a quote not found on the page `anchor_state: unplaced`.
  *Not built:* showing an unplaced statement as such in the app, filling `source_page_labels` and `source_ids`,
  and the page label of a JPG page in `_page_label`. *Test:* `fichero-server/tests/unit/workflows/test_kg_source_c.py`.
- `kg.statement.every-statement-has-a-subject-or-says-why` — **[PARTIAL]** (#8578) every statement has a
  subject (a person, place, organization or object named on the page) or an explicit
  `subject_kind: impersonal`; a date is a field of the statement, never its content; a statement with
  neither is not written. *Built:* a dated row's text is the date as the page words it, with no verb or
  object composed onto it and the date only in its date fields; a statement with no subject is not
  written. *Built:* a statement whose subject is not a page entity is recorded with its reason and counted per page in the
  run's summary (`dropped_subjects`), never dropped silently. *Not built:* `subject_kind` and the
  verbatim-subject gate in `extract_svo_only`. *Test:* `fichero-server/tests/unit/workflows/test_kg_subjects_a.py`.
- `kg.statement.source-language` — **[PARTIAL]** (#8584) a statement on a Latin page is stored in Latin: the
  verb and object are the page's own words in its language and script, the relation comes from the shared
  vocabulary, and a translation goes only into the separate display fields (`predicate_verb_en`,
  `object_phrase_en`), never as the statement. The claims prompt is given the page's language and script
  from the source model. *Built:* the prompt carries the language and script; a verb or object that is not
  on the page (a translation) is not stored and is recorded with its reason, per page, in the run's summary
  (`dropped_subjects`). *Not built:* the relation vocabulary (#8579) and the translation field's
  "machine, from <language>" label. *Test:* `fichero-server/tests/unit/workflows/test_kg_language_8584.py`.
- `kg.statement.relation-and-object-are-not-span-fragments` — **[PARTIAL]** (#8579) a statement has a relation from a
  closed vocabulary (paid, delivered, signed, owns, ...) in `predicate_canonical`, kept next to the page's words
  (`predicate_verb`); the object is a noun phrase that does not repeat the relation. *Built:*
  `knowledge/relations.py` (the vocabulary as data, the surface forms, `relation_rejection`); the claims prompt
  asks for one `relation` label from it; a statement whose verb is a span of more than four words, ends in a
  function word, is repeated in its object, or has no vocabulary relation is not written and is recorded with its
  reason in the run's summary (`dropped_subjects`); `predicate_canonical` is filled from the relation. The parser
  tier is exempt from the vocabulary rule. *Not built:* a relation proposed for review, a "statement-less note"
  store (the drop is recorded, not noted), and the removal of `trim_predicate`'s overflow into the object (its
  tests pin it; the model path now rejects before it). *Test:*
  `fichero-server/tests/unit/workflows/test_kg_relation_b.py`.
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
- `kg.dates.cleanup-is-a-model-pass` — **[GAP]** (#8359; owner ruling: every model pass proposes and a
  person accepts; no hard-coded rules decide content) a model pass, run once per claim and once per
  entity of a folder, reads the page reading that the claim or entity rests on and returns one proposal
  per date it finds, with these fields: `date` (the value, as the date form in `kg.qualifier.date-form`),
  `role` (one of `event`, `written`, `covers-period`, `lease-term`, `deposition`), `precision`,
  `source_excerpt` (the date words only, as written: never the verb phrase, a sentence, or the words
  around the date), `span` (its offsets in the segment's reading, the segment named by
  `source.extract.statements-on-segments`), and `belongs_to` (the entity or event the date is a value of).
  A proposal is stored as a row with state `proposed`; no field of a claim or entity changes until a person
  accepts that row. A rejected row stays, with the reason. Acceptance: a model fixture returns three rows
  for "en 22 de octubre de 1770" written beside a sale claim; each row carries its own date words and
  span, none is written before acceptance, and accepting one writes only its own value. *Tests:* to write:
  `test_date_cleanup_proposals.py` in fichero-server/tests/unit/kg/ (model fixtures, no pattern rule).
- `kg.dates.move-keeps-origin` — **[GAP]** (#8359) an accepted proposal moves the date into `date_values`
  of the claim or entity it belongs to, or into the claim's time fields, reusing the existing fields
  (`date_original` as written, `date_jdn` and `date_jdn_end`, `date_meta`) and adding the two fields
  `date_role` and `date_source` (the segment id and the run id that proposed it). The value the field held
  before, and where it held it (the subject slot, the claim, the entity's description or metadata), is kept
  as a prior value with its origin; nothing is moved silently and no move is a batch rewrite. Acceptance:
  accepting a date that sat in a claim's subject slot leaves the claim with the same verb and object, the
  date in `date_values` with role and source, and the old subject kept as a prior value naming its segment.
  *Tests:* to write: `test_date_move_keeps_origin.py` in fichero-server/tests/unit/kg/.
- `kg.dates.never-a-subject-or-an-entity` — **[PARTIAL]** (#8359, #8482, extends `kg.statements.dates-are-values`)
  a date is never a claim's subject or object, never an entity of its own, and never inside an entity's
  name, description or metadata; a write that would put one there is refused at the writer, with the
  proposal it came from left in `proposed`. Acceptance: a claim whose subject is a date is refused by the
  writer with the reason, and the same claim written through the proposal path has its date in
  `date_values` and a person's subject in the subject slot. *Built (#8482):* `save_claim` (ValueError), the claim create route and the claim edit route (422)
  refuse a date or a bare number as a subject; the dates section stores the date in `date_values` and
  `time_start` and gives the claim no subject. Not yet built: an entity named a date, and a date inside an
  entity's name or description. *Tests:*
  `fichero-server/tests/unit/workflows/test_date_never_subject_or_entity.py`,
  `fichero-server/tests/unit/workflows/test_extractor_svo_composition.py::test_date_svo_stores_the_date_as_a_value_never_the_subject`.
- `kg.dates.excerpt-is-the-date-words` — **[GAP]** (#8359) `source_excerpt` on a date value holds the
  date words as written and nothing else; a value whose excerpt is not a span containing the date's own
  words (the verb phrase, a sentence) is a proposal in error and is not accepted. Acceptance: for each
  accepted date the excerpt is a substring of the segment reading that parses to the stored value's words,
  and an excerpt that does not contain the value's words is refused. *Tests:* to write:
  `test_date_excerpt_is_the_date_words.py` in fichero-server/tests/unit/kg/.
- `kg.dates.merge-proposed-for-embedded-date` — **[GAP]** (#8359) where two entities differ only by a date
  embedded in their name, the pass proposes one merge with both entities' rows as evidence, and the date
  moves to `date_values` of the surviving entity on acceptance. The project under review has no such case,
  so this branch is specified and not exercised by that project. Acceptance: two fixture entities
  "Tena 1770" and "Tena" give one merge proposal; nothing is merged before acceptance. *Tests:* to write:
  `test_date_embedded_merge_proposal.py` in fichero-server/tests/unit/kg/.
- `kg.dates.step-runs-on-every-folder` — **[GAP]** (#8359) the "Work Out Dates" step runs on every folder
  of a project, not on a chosen subset: the review of 2026-12-21 found it had run on three folders and never
  on the Panama folder, Ibague or Pamplona. Acceptance: the step's run record lists every folder of the
  fixture project, and a folder with no run is reported as not yet run. *Tests:* to write:
  `test_date_step_runs_on_every_folder.py` in fichero-server/tests/unit/workflows/.
- `kg.statements.object-role` — **[GAP]** (#3808, #5541) a statement's object carries a role
  where the extraction knows it (patient, recipient, place, instrument), seeded from the
  language's dependency labels and the prompt's fields, so a renderer and a query can ask who
  received without re-parsing; coreference ("the said", honorifics, pronouns) is the
  `resolve-references` job #5541 names, between names and statements.
- `kg.statements.measured` — **[GAP]** (#5545, #5637) the bake-off compares the parser tier, a
  local model and a cloud model on the check set, precision and recall per statement, cost
  first; a prompt version is adopted only when it does not lose on the check set.
- Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section A: `kg.statements.no-invented-english` (id kept; Step 1.4, #6771).
- `kg.statements.review` — **[PARTIAL]** (#4691, #4768, #5416) a statement is `unreviewed`,
  `shortlisted`, `curated` or `rejected`; a person curates from the Claims table and the lens,
  single or multi-select, the table filters by state, and a machine actor is refused by
  `claim.transition`. Built: the routes and batch routes; not built: the table's verbs and
  filter, the refusal.
- `kg.statement.a-rerun-replaces-its-predecessor` — **[PARTIAL]** (#8575; manager ruling 2026-12-24 (a)) each
  statement records the run, the step and the recipe that wrote it (`metadata.run_id`, `step`, `recipe_id`); when
  another run of the same step writes a page, that page's statements from the step's earlier runs are marked
  `metadata.superseded_by_run`, kept as history and never deleted, and no read shows them: the claims list, the
  review queues, the graph, the entity and document inspectors. A statement a person confirmed, edited or rejected
  is never superseded, and one the re-run reproduces stays live under the new run. The page shows one live set per
  step. *Built:* (#8575; `curation_guard.supersede_earlier_runs`, `trash_visibility.visible_claims`;
  `fichero-server/tests/unit/workflows/test_kg_rerun_f.py`). *Not built:* the recipe version on each statement (nothing
  versions a recipe step yet, #6278); a step that finds nothing on a page on its re-run leaves the earlier
  statements live; statements written before runs were recorded are not superseded.
- `kg.dates.page-numbers-are-not-dates` — **[PARTIAL]** (#8586) a year is taken only from a dating context: a number alone on its line, or right after a folio, page or catalogue marker ("fol.", "p.", "n.º", "Nr."; the markers are data), is a leaf or catalogue number at the page's edge and is no year; and a year lies within 50 years of the volume's own years when the volume has them. *Built:* `knowledge/date_context.py`, used by the dates pass (`ground_date_items`) and by a claim's date. *Not built:* a period read from the source model itself (only the volume's declared years are used). *Test:* `fichero-server/tests/unit/workflows/test_kg_date_not_page_number_8586.py`.
- `kg.dates.volume-years-from-real-names` — **[OK]** (#8456, #5514) a folder or file name's
  timestamp, such as a download, export or scan stamp (`drive-download-20261222T132325Z-1-001`),
  is never a volume year; only a declared date or a name whose year stands alone or in a
  range (`Libro 1764-1770`) counts. *Test:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_download_stamp_is_no_volume_year`.
- `kg.dates.date-rows-grounded` — **[OK]** (#8456) a date the dates pass keeps is written on the
  page (its year, or its words as written); a date only in the prompt's note is never written.
  *Built (#8482):* the dates section writes only the rows `ground_date_items` keeps. *Tests:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_date_row_not_on_the_page_is_dropped`,
  `fichero-server/tests/unit/workflows/test_extractor_svo_composition.py::test_date_row_not_written_on_the_page_is_dropped`.
- `kg.dates.note-is-context-not-content` — **[OK]** (#8456) the page/volume note helps place a
  yearless date; on a page with no date the pass returns nothing, and no claim's subject is a
  date. *Test:* `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_a_page_without_a_date_gets_no_row_from_the_note`.
- `kg.lang.no-default-output-language` — **[OK]** (#8456) prose follows the segment's language,
  else the declared project languages; never a hard-coded default such as Spanish. *Test:*
  `fichero-server/tests/unit/workflows/test_statements_date_note_8456.py::test_no_section_prompt_defaults_to_spanish`.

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
progress) are a first-class spec of their own, `review-names-and-statements.md`, with its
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
| A statement's or a name form's translation | `translations` on the statement and on the name form (section K) | `predicate_verb_en`, `object_phrase_en`, `claim_text_en` (English only, no producer, no date); `translation_chain` (tags, no text) | each English display value becomes one `translation:en` entry whose producer is the statement's own extraction entry in `attribution_chain` and whose date is the statement's; then the three fields and `translation_chain` are derived from `translations` until dropped |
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
- `kg.one.mention-is-the-link` — **[PARTIAL]** (#5488, #4932, #1562) a name's tie to a page is one
  record, the mention on a segment stretch; `source_document_ids` is derived from the mentions;
  a claim's `entity_ids` is the names whose mention lies within the claim's span, computed by
  the engine, never the alias scan; the done-check counts pages by the mentions a run wrote.
  Built: `knowledge/mentions.py` (`sync_source_documents` run by the mention writer, `mention.repoint` and
  `mention.respan`; `entities_mentioned_in` read when a section's statements are written); the alias scan helpers stay for their own tests, no claim write reads them.
  Not built: the done-check still counts pages from `source_document_ids` and attribution (`recipes/done.py`
  `pages_with_names`), not from the mentions a run wrote; and `source_document_ids` is a cache that keeps pages
  already listed (`sync_source_documents` adds, and drops only a repointed page), not purely derived. Tests: fichero-server/tests/unit/knowledge/test_mention_is_the_one_link.py,
  fichero-server/tests/unit/knowledge/test_entity_ids_from_mentions_not_alias_scan.py.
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
  a merge or a decision changes what they were built from. The link table of names on
  statements (`kg.store.link-table-is-derived`, `kg-store-and-query.md`) is one more derived
  store under this rule.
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
Link prediction as suggestions is `kg/kg-predictions.md`'s (`kg.predict.suggestion-never-writes`, `kg.predict.suggestion-carries-its-reasons`, `kg.predict.measured-on-held-out`; its Steps 1.1 to 1.4); the line `kg.compare.link-prediction-is-a-suggestion` was retired into them on 2026-12-09.

- `kg.compare.winner-is-distilled-and-bundled-by-licence` — **[GAP]** (#6385, #6386) engine. For each of the four tasks the best LLM labels on the project's pages are distilled into a small tuned model where the comparison shows a small model within the band of the LLM (`distill.job.any-model-job`, `distill.adopt.within-bar`); a candidate is bundled with the app only when its licence class allows it (`source.model.licence-class`; a GPL or AGPL checkpoint carries its sheet as the YOLO cards do, `prep.licence.agpl-stated-on-the-card`) and otherwise stays a download the person chooses; the comparison tables (per task, per text class) are kept in `recipes/seed/measured-defaults.yaml` beside the readers' rows (`recipe-designer.md` Step 8.1's table, the same provenance fields). Acceptance: a task whose small student is within the band of the LLM on held-out pages is offered as the distilled card; a candidate with a non-open licence is never in the bundle manifest (`scripts/check_engine_imports_bundled.py`'s list) and is offered as a download with its sheet; the measured-defaults file holds one row per candidate per task per text class with its provenance.

### J. Teaching the names, statements and linking models (#5536, #5545, #6385, #6386)

Moved on 2026-11-21 to `kg-confidence-and-provenance.md` section K (the `kg.teach.*` behaviours, ids kept) and its Stage 8.

### K. Language: the original is the record, the translation stands beside it (#7162)

Owner direction, 2026-11-28 (Rulings). Three rules. (1) A name and a statement keep the language
they were read in, per statement and per segment; a document may hold several. (2) A project has
a translation language, chosen in onboarding, changeable later, settable per collection
(`source.project.translation-language`, `source.onboard.translation-language-is-asked` in
`../source/models-chains-and-projects.md`). (3) Wherever a statement or a name is shown, the
original and its translation are shown together; the original is the record, the translation is
derived from it, says who or what made it and when, can be corrected, and never takes the
original's place.

The **target** below is one value of the reading-level list (`source.recipe.into-what-is-a-multi-select`):
a language as `translation:<tag>` (BCP 47), or a level of the same language such as `modernised`
(open question 3). A statement's translation is a field on the statement, not a reading: a
reading belongs to a segment, and a statement is three spans and its links. The segment's own
translation reading, where one exists, is a different record, reached through the mention
(`kg.one.mention-links-segments-and-translations`).

The translation record, one per statement (or name form) and target:

| Field | Holds |
|---|---|
| `target` | `translation:<tag>` or a level name |
| `subject`, `verb`, `object`, `text` | the translated parts and the composed sentence; a part with no translation is null |
| `producer` | `kind` (`tool`, `model`, `person`), the Tool's name, the model and its prompt version, the recipe Step and run |
| `made_at` | when it was produced |
| `of` | a hash of the original's subject, verb and object as they stood |
| `state` | `machine`, `corrected` or `stale` |
| `corrected_by`, `corrected_at`, `was` | the person, the time, and the machine text the correction replaced |

- `kg.lang.statement-keeps-its-language` — **[PARTIAL]** (#7162, #6771) every statement carries the
  language its words were read in, one value per statement, taken from the resolved language of
  the segment it rests on (the cascade, app to line), never one value for the document; a
  statement whose segment has no known language holds none, never a default. Built: the fields
  (`KnowledgeClaim.source_language`, `source_languages`); extraction writes one detector value
  per page excerpt to every statement of that page (`extractors.py`, `detected_language`). Not
  built: the segment's resolved language is not asked; a page the detector cannot name is
  counted as English when the display form is filled (`source_is_english`;
  `kg.statements.no-invented-english`, #6771). Test (to write):
  `test_statement_language_is_its_segments.py` in fichero-server/tests/unit/kg/.
- `kg.lang.name-form-keeps-its-language` — **[PARTIAL]** (#7162, #1688) every form of a name keeps
  the language and script it was written in (`kg.one.names-not-aliases`). Built: `EntityName`
  holds `language` and `script` per form. Not built: extraction fills them from the mention's
  segment; a form with no known language holds none. Test (to write):
  `test_name_form_language_is_its_mentions.py` in fichero-server/tests/unit/kg/.
- `kg.lang.translation-is-a-field-on-the-statement` — **[PARTIAL]** (#7162) a statement holds a list
  `translations` of the record above, at most one current entry per target; a name form holds
  the same list. No other table, artifact or app store holds a statement's translation
  (section G). Acceptance: a statement saved with a translation returns it from the claim
  routes with every field of the record; a second write for the same target replaces the entry
  and keeps the old one in the audit. Built: `StatementTranslation` on `KnowledgeClaim` and
  `EntityName`; the claim create route takes the list, the patch route replaces each sent entry
  by target and keeps the others, and a write naming one target twice is refused (422). The routes also refuse
  (422) a write that sends more than 64 translations or a patch that would leave the claim with
  more than 64, a `target` that is neither `translation:<BCP 47>` nor a lower-case level name,
  a text field over 10,000 characters or a name field over 256, and `translations: null` on a
  patch. `corrected_by` and `corrected_at` are set by the server from the authenticated
  actor (`agent:<actor>` through an agent surface); a client-sent value is ignored. Not
  built: the English display fields are not migrated into it (section G's row), and no Swift
  test shows that no app store holds a translation. *Test:*
  `fichero-server/tests/unit/models/test_statement_translation_record.py`.
- `kg.lang.original-is-never-replaced` — **[PARTIAL]** (#7162) no write path puts translated
  words into `predicate_verb`, `object_phrase`, `text` or a name's preferred form, and grounding,
  anchoring, duplicate detection, merge proposals and the search of record read the original
  only. Built: the English display fields are outside grounding and dedup
  (`fichero-server/tests/unit/workflows/test_svo_english_display.py`). Not built: the same guard
  over `translations`. Test (to write): `test_translation_never_reaches_the_original.py`.
- `kg.lang.translated-by-a-recipe-step` — **[GAP]** (#7162) in a recipe, the Step with job
  `translate-statements` (new in the job registry: takes statements, gives statement
  translations) follows `find-statements` and runs the Tool `text_translate` with the Step's
  model, once per target the project or collection asks; it writes through one writer, which
  stamps producer, time and `of`. The `find-statements` Tool may return the translation in the
  same model call when a target is set (today's `verb_en`, `object_en`, generalised to the
  target), through the same writer. It skips a statement whose language is the target's, and
  one with no known language is translated only when the Step says so. Never twice
  (`kg.names.never-twice`): the same `of`, target, model and prompt version is not run again.
  Acceptance: on a fixture of Spanish statements with target `translation:en` every statement
  gains one record whose producer names the Step, Tool, model and prompt version; a second run
  makes no model call. Test (to write): `test_translate_statements_step.py` in
  fichero-server/tests/unit/recipes/.
- `kg.lang.edited-original-makes-it-stale` — **[GAP]** (#7162) when a statement's subject, verb
  or object changes (an edit, a merge that changes the subject's name), every translation whose
  `of` no longer matches becomes `stale`: still shown, marked stale. The Step's next run
  translates stale and missing entries only. A `corrected` entry that went stale is kept and
  never overwritten by a machine; the new machine translation is offered beside it for the
  person to take or dismiss. A changed target leaves the old target's entries in place.
  Test (to write): `test_translation_goes_stale_on_edit.py`.
- `kg.lang.translation-routes-compete-per-target` — **[GAP]** (#8183) the rule of
  `kg.lang.translation-is-a-field-on-the-statement` stands: at most one **current** translation per target language.
  Two routes into the same target (direct, or through a pivot) **compete**: each result is kept as an entry for that
  target with its route, and exactly one is current, chosen by a person or, with no person's choice, the latest run
  of the project's chosen route; the others stay as kept alternatives, shown on request, never current at once. A
  pivot's middle result is an entry for its own language (current there only if that language is a target of the
  project, otherwise an intermediate kept with the route). Several target languages and routes per project wait for
  the review's Q1; until then a project has its one shared default (`source/models-chains-and-projects.md`) and a
  route is one hop. Acceptance: a direct and a pivot translation into English of one statement give two entries with
  one current, and choosing the other swaps them and writes both choices to the audit. *Test:*
  test_statement_translation_record.py.
- `kg.lang.translation-hop-names-its-parent-revision` — **[GAP]** (#8183) every hop of a route records the exact
  revision of what it was made from: the original statement's revision for the first hop, the previous hop's entry
  and revision for the next, as a reading already names its parent reading (the parent reference in
  `fichero-server/src/fichero_server/models/__init__.py`). A hop is identified by (parent revision, from language,
  into language, step and model); the same five give the same hop, so nothing is translated twice. The evidence of a
  translated statement stays the original's anchors (`etp.statement.evidence-anchors-are-ordered`): a translation is
  never grounded on its own words. Acceptance: a two-hop entry lists both parents with their revisions, and
  re-running the route on unchanged parents writes nothing. *Test:* test_pivot_route_keeps_every_hop.py.
- `kg.lang.translation-stale-passes-down` — **[GAP]** (#8183) when a parent revision changes (the original edited, or
  a middle hop corrected by a person), every hop made from it, and every hop made from those, is marked stale with
  the revision it was made from; a stale entry stays current and shown as stale until it is re-run or a person keeps
  it, and is never replaced silently. A person's correction of a middle hop is a new revision of that hop and is
  ground truth for it (`kg.lang.correction-is-ground-truth`). Acceptance: correcting the Spanish middle of a
  Nahuatl to Spanish to English route marks the English stale and leaves the Nahuatl untouched. *Test:*
  test_pivot_route_keeps_every_hop.py.
- `kg.lang.translation-follows-clause-alignment` — **[GAP]** (#8183) a translation of a page's text is prose
  aligned by clause to line ranges, as the owner's ruling of 2026-11-08 in `source/segment-editor-crud.md`
  (`source.editor.translation-aligned-by-clause-to-line-ranges`) says; it is not one reading per line. The review's
  step D2 ("a translation is a reading on its line") reads as "on its clause's line range". A statement's
  translation is a record on the statement, not a slice of the page's translation. Acceptance: a clause spanning
  three lines has one translation aligned to the three, and the statement drawn from it keeps its anchors on the
  original lines. *Test:* test_translate_is_per_segment_language.py.
- `kg.lang.correction-is-ground-truth` — **[GAP]** (#7162, #5536) a person edits a translation in
  place; the entry becomes `corrected` with who and when, the machine text kept in `was`, one
  audited, undoable action (`kg.lens.decision-audited-undoable-teaches`). Corrected pairs
  (original, language, target, corrected text) are rows of the training set of
  `kg-confidence-and-provenance.md` section K: the translating bake-off scores candidates
  against them, and the Step gives the project's corrected pairs for the same target to the
  model as examples. A machine entry is never a training row. Test (to write):
  `test_corrected_translation_is_a_training_row.py`.
- `kg.lang.shown-together` — **[GAP]** (#7162) every surface that shows a statement or a name
  shows the original and the current translation for the scope's target together, the original
  first and marked as the record, the translation marked with its target, and its producer,
  date and state one hover or one row away: the Inspector's statement rows
  (`kg.entity.statements.row-shows-svo`), the entity views, the Entities and Claims tables (a
  translation column beside the original, never in its place), the paragraph (`kg.para.two-paragraphs`)
  and the exports (`kg.lang.exported-both`). With no target set, or a statement already in the
  target's language, the original stands alone and no empty slot is drawn. Today no file under
  `fichero/` outside the generated client names the English display fields (`git grep`,
  2026-11-28). Tests (to write): `test_claim_routes_return_original_and_translation.py`;
  `StatementRowShowsBothTests` in the app's unit tests.
- `kg.lang.name-is-not-machine-translated` — **[GAP]** (#7162; open question 2) a name's preferred
  form stays as the pages write it. A form in the target language is one more `names` entry
  with its language and its source, taken from a confirmed authority link's label
  (`kg.attr.links-proposed-per-type`) or typed by a person; a transliteration, made only when
  the target's script differs, is its own entry with its script and its scheme. Inside a
  translated statement a name keeps its original form unless such an entry exists. Test (to
  write): `test_name_in_translated_statement_keeps_its_form.py`.
- `kg.lang.exported-both` — **[GAP]** (#7162; `kg.prov.exported-as-prov`) the RDF and JSON-LD
  exports write the original and the translation as language-tagged literals, the translation
  as derived from the original with its agent and time in PROV-O terms; the CSV exports carry
  original, language, translation, target, producer and date as columns. A stale translation
  is exported marked stale or left out, by the export's option, never as current.
  Test (to write): `test_export_carries_original_and_translation.py`.

What exists in code, read on this branch on 2026-11-28 with `git grep` (no code index was
available). These lines describe; each open part is carried by the behaviour it names.

- English display fields at extraction. Exists, English only. `KnowledgeClaim` holds
  `predicate_verb_en`, `object_phrase_en` and `claim_text_en`; the statements prompts ask the
  model for `verb_en` and `object_en` in the same call (`workflows/tools/extract_all.py`), and
  `extractors.py` saves them and composes `claim_text_en`. Pinned by
  `fichero-server/tests/unit/workflows/test_svo_english_display.py`. They hold no producer, no
  date and no state; no request model under `api/routes/claim/` takes them, so a person cannot
  correct one through those routes; no file under `fichero/` outside the generated client names
  them, so no app surface shows them. When the detector names no language the page is treated
  as English and the "English" form is a copy of the original words (`source_is_english`).
  Carried by `kg.lang.translation-is-a-field-on-the-statement` and section G's migration row.
- `translation_chain` on a statement. Exists as a list of `lang:source` tags, taken by the
  claim create and update routes and unioned on merge (`api/routes/claim/curation.py`); no
  extraction path writes it, and it holds no translated text. Retired into `translations`.
- A statement's language (#6771). Exists, per page, by detection. `extractors.py` runs
  `llm/lang_detect.detect_language` once per call on the first 2,000 characters of the page
  excerpt and writes the result to `source_language` on every statement of the call; it does
  not ask the segment's, the document's or the project's recorded language. The paragraph reads
  `source_languages[0]` (`readable._claim_language`). `spacy_ner.detect_language` tells Spanish
  from English only and answers English for anything else. The spec line for #6771
  (`kg.statements.no-invented-english`) is [PARTIAL]. Carried by
  `kg.lang.statement-keeps-its-language`.
- A name form's language. The model exists (`EntityName.language`, `script`); who fills it at
  extraction was not traced in this pass. Carried by `kg.lang.name-form-keeps-its-language`.
- The same person or place across languages. `xcorpus.link.entities-across-languages` in
  `../explore/connections-across-corpora.md` is [GAP] (#3323): no pass proposes such a pair.
  What exists is a search helper, `llm/multilingual.find_cross_language_matches` behind
  `api/routes/ai/multilingual.py`, which scores a typed query against candidates by normalised
  and transliterated spelling, with `fichero-server/tests/unit/llm/test_multilingual.py`; it
  writes no proposal. A translation never merges two names: a pair across languages is a
  proposal of the folder pass (`kg.resolve.folder-pass`), decided by a person.
- The translation language as a setting. Does not exist. The Translate stage's `translate_into`
  answer exists and reaches the run that translates a page's reading
  (`source.recipe.into-what-is-a-multi-select`); no statements step reads it.
- The `translate-statements` job, the `translations` record, stale marking, correction of a
  translation, both shown together: none exists.

Requests to other specs (nothing edited there): `kg-entity-inspector.md` and `kg-tables.md` take
`kg.lang.shown-together` for their rows and columns; `../export/open-standards-profile.md` takes
`kg.lang.exported-both`; `kg-confidence-and-provenance.md` section K takes the corrected pairs
as a training-set row kind.

### L. Cards, things, works and transactions (owner 2026-11-30)

The owner's ask: a "social life of things" graph from auction inventories (who bought, sold or leased what, when,
where, for how much), each thing, book and person with a card of the fields its kind declares, every claim tied to
its line or words. It is built on this spec's two records and adds none. The path from line segments to rows is
`../source/structured-data.md`, section 11, with a worked example; the card is
`../source/attributes-and-prototypes.md`, sections 7 and 8. What this spec owns is below.

- **A card is the entity's fields, on the entity record (ruled by the owner, 2026-11-30).** The entity is still the one record of a name (`kg.one.entity-is-the-record`);
  it gains a kind (a prototype) and typed fields with sources and proposals, as a node has. Section D's person and
  place fields are the shipped `person` and `place` kinds' declarations. A row of a table points at an entity; it
  never copies it.
- **Things come from rows, not from the names step.** The names step asks for people, places, organisations and
  events (`kg.names.types`); asked to tag every sheet and candle holder on a page as a name it would flood the
  review lens. A thing enters the graph through the `entity_ref` field of an entry row
  (`structured.link.entry-fields-name-cards`), typed by the field's declaration, with the row's words as its first
  mention.
- **A transaction is an event with roles.** A sale, a lease, a valuation and a withholding from sale are kinds of
  event the project owns (`ontology.events.kinds-are-the-sections`). The event is a name of type event with a
  grouping link to its statements (`../kg/reconstruct-the-record.md`, `record.event.groups-statements-and-keeps-contradiction`);
  each statement puts one entity in one role (the one who acquires, the one who disposes, the thing, an official
  present), with the day and the place as qualifiers and the **amount as a value**, never a name: the words as
  written, the amount in its unit system's smallest unit by the project's own conversion table, and a period where
  given. The statements are written by the statements step's second reading of the row, which is given the row's
  fields and the text the row came from (`structured.claims.second-reading-takes-fields-and-text`).
- **A book is a copy; the work is the bibliography's.** The volume in the inventory is a thing with the kind `book`:
  title as written, author as written, the language the entry says or shows, volumes, format. The work it is a copy
  of is one `Reference` record (`models/knowledge.py` `Reference`: authors, title, year, a BibTeX record, already
  first-class and verifiable outside), linked from the copy by a proposal a person confirms; the title as written
  (often a translation of the original title) stays on the copy and is never replaced by the work's. No second
  bibliographic record is made. A work found only in the sources is marked "in the sources" and is kept apart
  from the works the researcher cites (ruled by the owner, 2026-11-30).
- **Parts.** A thing with parts is one entity; each part is an entity with a statement to the whole under the
  canonical verb `part_of` (`knowledge/_common.py` already folds "part of" and "is part of" to it), resting on the
  words that list it.
- **People listed among goods (ruled by the owner, 2026-11-30).** An inventory of this period may list enslaved
  people beside objects, with a valuation. The rules, each a line a test holds:
  1. **A person is a person, always.** The entity is of type person, with a person's card and a person's life page
     (`../kg/people-and-lives.md`). A person listed in an inventory is never a thing, is never given a category of
     thing, and is never drawn, counted or exported as one.
  2. **Enslavement is something done to a person, recorded as the source asserts it.** It is an event of a
     project-owned kind (held in slavery, valued, sold, leased, bequeathed, freed) with the person in the role
     "the person held" and, where the source gives them, who held them, the act, the date, the place and the amount,
     each resting on the source's words. It is never a field of the person, never a kind of person and never a
     status that outlives the event that asserts it: the person's status is stated per event, so a person held in
     one act and freed in a later one has both, in order.
  3. **The source's words are quoted, not adopted.** The row keeps the source's wording as a quotation with its
     line. Fichero's own labels, headings, column names, sentences and exports use person-first wording ("enslaved
     person", "a person held in slavery by ...", "the person who claimed ownership") and never the source's nouns
     for a person as its own.
  4. **"Enslaved person" is the source's claim.** Where a view or an export says a person was enslaved, it says
     which source says so and cites it, like any category about a person (`proto.taxonomy.trees-about-people-say-whose`).
  5. **Names are kept.** Every form of the person's name is kept as written, including a name given by the one who
     held them; a person with no name in the source is kept, described by the source's words for them, never
     dropped and never merged with another unnamed person by rule (`people.record.unnamed-people-are-kept`).
  6. **No value summed with goods.** A valuation or a price the source puts on a person is recorded on the event,
     as the source's statement. It is left out of every sum, mean and total of things, and a view that sums it at
     all does so only when asked, apart, and says on its face what it is.
  7. **The row stays.** The inventory's row is kept as the source's act and is not hidden: hiding it would hide
     what was done.

  *Practice this follows, and what was used.* People-first wording and naming the violence plainly: the
  community-sourced guide "Writing about Slavery? Teaching about Slavery? This Might Help" (initiated by
  P. Gabrielle Foreman with senior scholars of slavery). Describing records so that enslaved people can be found
  by name, keeping the creator's term available as a quotation beside the describer's term: the Duke University
  Rubenstein Library technical services guidelines for the description of slavery and enslaved people, and the
  anti-racist description resources of Archives for Black Lives in Philadelphia. Status as something that holds
  within an event and changes from event to event, never a fixed attribute of a person: the Enslaved.org ontology
  (Shimizu, Hitzler and others, "The Enslaved Ontology: Peoples of the Historic Slave Trade", Journal of Web
  Semantics, 2020) and its person metadata, where "person status" belongs to the person's part in an event. Each was
  read on 2026-11-30 in summary; the wording of Fichero's own labels is to be checked against the first before the
  manual section is written.

- `kg.card.kinds-reach-things-and-works` — **[GAP]** (#5546, #1678 → #NEW-4) the entity types every route and view
  read reach the kinds of `ontology.kinds.beyond-people` (object, building, land, image, nature, spiritual being; an animal,
  a plant or a crop is of kind nature with a category, owner ruling 2026-12-15); a
  thing is created only through a row's `entity_ref` field or by a person, never by the names step; a work is a
  `Reference`, not a new entity type. Code today: `EntityType` (`models/knowledge.py`) is person, location,
  organization, event, concept, citation, other. *Test (to write):* test_entity_kinds_things_and_works.py.
- `kg.card.person-is-never-under-thing` — **[PARTIAL]** (#1678, #4953 → #NEW-5) an entity of type person cannot be given
  a kind beneath `thing`, and a kind beneath `thing` cannot be given a person, by a person, a run or an import; the
  refusal says why; counts and sums of things leave rows whose entity is a person out unless the view asks for them
  and names them on its face. *Built:* the refusal, with its reason, by a person, a run or an import (`propose_membership`,
  `check_parent`, `classifications.py`). *Not built:* leaving person rows out of counts of things.
  *Test:* test_person_never_under_thing.py.
- `kg.card.enslavement-is-an-event-the-source-asserts` — **[GAP]** (#1678, #5340 → #NEW-19) (ruled by the owner,
  2026-11-30) that a person was held in slavery, valued, sold, leased, bequeathed or freed is an event of a
  project-owned kind whose statements give the person the role of the person held and, where the source gives
  them, the holder, the act, the date, the place and the amount, each resting on the source's words; no field,
  kind or category of the person stores it; the person's status is read from their events in date order, with the
  source of each; an amount on such an event is in no sum, mean or total of things, and a view that totals such
  amounts does so only when asked and says what it totals. *Test (to write):* test_enslavement_is_an_event.py (a
  person valued in one row and freed in a later act has two events and no status field; the sum of the inventory's
  goods is unchanged by the row).
- `kg.card.person-first-wording-in-every-view-and-export` — **[GAP]** (#4953, #5340 → #NEW-19) (ruled by the owner,
  2026-11-30) every label, heading, column name, generated sentence and exported header that Fichero writes about
  a person held in slavery is person-first and comes from one table of wordings in the engine, per language; the
  source's own words appear only as a quotation with its citation; a statement that a person was enslaved is
  shown with the source that asserts it; one test reads every string of the table and every export header against
  a list of words Fichero may not use in its own voice. *Test (to write):* test_person_first_wording.py.
- `kg.card.transaction-is-an-event-with-roles` — **[GAP]** (#5032, #3808, #5546 → #NEW-6) a sale, lease, valuation
  or withholding is an event of a project-owned kind grouping statements that each give one entity one role, with
  the date and the place as qualifiers and the amount as a typed value (words, amount in the smallest unit, unit
  system, period); two rows that record the same transaction differently stay side by side in the event. Closes,
  for amounts, the money half of `kg.names.types`. *Test (to write):* test_rows_second_reading.py.
- `kg.card.book-copy-and-work` — **[GAP]** (#5636, #5380 → #NEW-8) a book in a row is a thing of kind object with the category book (owner ruling 2026-12-15) whose
  card holds the title, author and language as written, each cited; the work is a `Reference` linked from the copy
  by a proposal with its reasons (title similarity across languages, author, an authority's record when the
  project's opt-in allows) that a person confirms or refuses; a `Reference` first met in a source carries the mark
  "in the sources" and is listed apart from the references the researcher cites until they cite it; the copy's words are never overwritten by the work's;
  several copies may link to one work and the work lists them. *Test (to write):* test_book_copy_and_work.py.
- `kg.card.parts-are-links` — **[GAP]** (#5636 → #NEW-8) a part is an entity with a `part_of` statement to its whole,
  resting on the words that list it; the whole's card lists its parts and a part's card names its whole; a price on
  the whole is never divided among the parts. *Test (to write):* test_parts_are_links.py.
- `kg.card.shown-and-edited-where-the-entity-is` — **[GAP]** (#1768, #5380 → #NEW-12) the Inspector's entity section,
  the authority sheet and the head of the life page show the card: each field with its value, the cited words, its
  state (proposed, accepted, a person's, not found) and its maker; accept, correct, reject and "not found" are the
  audited attribute actions of `structured.review.one-action-per-answer` on the entity; selecting a field lights
  its words in the Source view. *Test (to write):* EntityCardSectionTests.swift.

### M. Entities, claims and dates right end to end, for colonial property and religious records (#8357–#8366; DRAFT, review 2026-12-21)

Source: a read-only review (2026-12-21) of a test project of 18th-century Spanish colonial records (an auction,
accounts, inventories, a chapel), run through the CLI. Owner rulings: entities, categories and taxonomy must be right
end to end; every model pass proposes and a person accepts (models, not hard-coded rules; no regular expression decides
a field). Counts below are that project's, as found.

- `kg.review.every-folder-with-a-reading-is-extracted-and-reported` — **[PARTIAL]** (#8357) the entity step and the claim step
  run on every folder that has a chosen reading, queued as a reviewed pass; a per-folder coverage table shows pages
  read, pages extracted and pages failed with the reason. A step that fails never leaves partial results stored under
  the failed run without saying so: they are marked as from a failed run or taken back. Found: 15 of 263 image pages
  with entities, 18 claims in the project, the step failed 90 of 90 on one folder (a record-validation error, key,
  label and created_at None) yet stored 27 entities under it; one folder had no reading and no run. *Test (to write):*
  test_extraction_coverage_report.py (a folder of three pages, one failing: the table says 2 extracted, 1 failed and
  why; the failed run's partial rows are marked), through the real route.
  *Built (names step only):* `extract_entities_only` fails a run that has a failed page (an error is a failed page, named
  with why, not a stalled one), keeps what the other pages made, and marks each entity that run created
  `metadata.partial_run = {run_id, error}`; its summary carries `coverage` (per folder: pages selected, read, extracted, failed
  with why) and `partial` (run id, error, entity ids). Test: tests/unit/workflows/test_names_failed_run_marks_partial_8357.py.
  Not built: the claim step, the folder-wide run queued as a reviewed pass, the one-action discard of a run's partial
  entities, and the review and Activity display (the app step).

  **Decisions (2026-12-23, manager):** a failed run keeps its partial results and MARKS them partial (run id and error);
  review shows them as from a run that did not finish, and a person can discard them in one action; they are never taken
  back silently. The coverage report lives with the run's record in Activity (the run detail). The reviewed-pass queue is the
  project's existing review queue (the one the review/correct step reads); no new store.
- `kg.review.claim-is-a-typed-fact-with-a-quoted-span` — **[GAP]** (#8358) a claim step has a prompt per document kind
  and writes "X bought Y for Z on D": subject and object linked to entities, a verbatim evidence span checked against
  the reading (a span not found in the reading is rejected), a minimum shape (a subject is an entity or a clear noun
  phrase, never a date, a stamp or a bare year); a non-fact is dropped before it is stored; claims go to a review
  queue with accept, edit and reject. Found: 7 of 11 claims on one folder the same non-fact; 12 of 18 with a date as
  subject; 0 of 18 with a subject entity. *Test (to write):* test_claim_typed_fact_shape.py (a stub model returning a
  year subject, a missing span and a good claim: only the good one is stored).
- `kg.review.dates-live-in-date-fields-with-role-and-source` — **[GAP]** (#8359) a date lives in `date_values` or the
  claim's time fields with a role (event date, written date, covers-period, term of a lease, deposition), a precision,
  the original words as `source_excerpt` (the date words, not the verb phrase) and the span; never inside a name, a
  description or metadata, never a subject or an entity of its own. A reviewed model pass reads each claim's and
  entity's page reading and proposes (date, role, precision, quoted words, span, the entity or event it belongs to);
  the person accepts per row; the original text stays as evidence; two entities differing only by an embedded date are
  proposed for merge. The date step runs on every folder with a reading. Found: 0 of 66 entities carry a date; 12 of
  18 claims have a date as subject; 12 of 12 date_values cite a wrong excerpt; the step never ran on three folders.
  *Test (to write):* test_date_cleanup_pass.py (a claim with a year subject and a page giving a day and month: the
  proposal moves it to a date field with role, precision day, the quoted date words and a span; nothing is written
  until accepted).
- `kg.review.extractor-reads-and-anchors-the-chosen-reading` — **[PARTIAL]** (#8360) the entity extractor reads the chosen
  reading only and anchors each name (page and offset) in that same text; a modernised form is stored as a second name;
  a name that cannot be anchored is reported as a defect, not a note. Found: 33 of 91 supports (29 of 66 entities) had
  no anchor, "the name is not written in the page text", and names came from the noisier reading when a cleaner one
  existed. *Built:* the name pass takes each name as the text writes it (`name`) and a modern spelling as `modernised`, stored
  as a second name and never used to anchor; the run summary's `defects` lists each name the page does not write,
  with why, and a page that fails undoes its defects with its names. *Test:* test_entity_anchor_in_chosen_reading.py.
- `kg.review.taxonomy-for-colonial-property-and-religious-records` — **[GAP]** (#8361, builder #7929) a taxonomy tree
  seeded for the period gives types and subtypes: religious house, hacienda or estate, parish, chapel; priest, brother,
  administrator, royal official, bidder or buyer, enslaved person; body (junta, council, treasury); object or lot, book
  or work; money amount with currency; measure; office; devotion or image. A model pass proposes a type from the tree
  for each entity and a person accepts; `other` and `concept` stay available and are never the default. Found: the
  engine offered six types, no project defined any, `parent_id` null on 66, statues typed as persons, paintings as
  places. *Test (to write):* test_seeded_period_taxonomy.py (the tree has the listed nodes; a proposal never defaults to
  `other`; a person is never under a thing, per `kg.card.person-is-never-under-thing`).
- `kg.review.variant-names-merge-by-a-reviewed-pass` — **[GAP]** (#8362) one entity per person, hacienda or body, its
  spellings and abbreviations (D., Dn., Dr., P., Hno., Fran.co, Sn) stored on `names` with language and source, a single
  canonical form chosen by the person, honorifics outside the name. A model pass over all entities proposes merge
  groups with a reason and an evidence line from each page; a person accepts. Found: 6 queued merges none decided, at
  least 8 more groups never queued, `names` empty on 66 of 66. *Test (to write):* test_variant_merge_pass.py (three
  spellings of one name become one group with evidence; accepting writes the aliases to `names` with their source and
  keeps the person's canonical form).
- `kg.review.non-entities-are-reviewed-out` — **[GAP]** (#8363) a model pass reviews each entity with its excerpt and
  proposes keep, retype, merge into a named entity, or reject; a person accepts; the extractor skips page furniture
  (stamps, running heads, "Sello Quarto"). Found: about 14 of 66 (21%): "BOGOTA" with 16 supports, "Colegio",
  "Capilla", "esta Ciudad", "Su Magestad" typed a person. *Test (to write):* test_non_entity_review_pass.py (a stamp
  entity is proposed reject, "Colegio" merge into the college the page names; nothing changes until accepted).
- `kg.review.review-trail-and-precision` — **[GAP]** (#8365) every extraction run ends in the review queue (a sample
  first, then the rest); each entity and claim records who checked it, what (name, type, anchor, merge) and when, at
  every state change; a per-folder count of reviewed and unreviewed is shown, and `get-review-precision` reports each
  model's precision from the reviewed sample. Found: 0 of 66 entities and 0 of 18 claims reviewed, precision null for
  every maker. *Test (to write):* test_review_trail_and_precision.py (accept one of two proposals: the reviewer, what
  and when are recorded, the folder count reads 1 of 2, the maker's precision is not null).
- `kg.review.relation-kinds-and-typed-amounts` — **[GAP]** (#8366) a registry of relation kinds (sold to, bought by,
  owned by, leased to, member of, holds office of, price of, located in, annex of, signed by), each with typed ends, an
  evidence span and a role-bearing date; an amount is a typed field with value, currency and unit, not prose in an
  object phrase ("3501 pesos 1 real 25 1/2 maravedis"). A model proposes both from the reading and a person accepts.
  Found: claims with a free verb and two optional entity slots, no registry, amounts held as prose. *Test (to write):*
  test_relation_kinds_and_amounts.py (a sale line yields a "sold to" relation with typed ends and an amount of 3501
  pesos, 1 real, 25 1/2 maravedis, each with its span; an unregistered kind is refused).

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
- Tests: fichero-server/tests/unit/knowledge/test_mention_is_the_one_link.py, fichero-server/tests/unit/knowledge/test_entity_ids_from_mentions_not_alias_scan.py, fichero-server/tests/unit/kg/test_names_field_is_the_record.py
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

#### Step 4.5 — Dates moved to their role, by a reviewed model pass (#8359)
- Behaviours: `kg.dates.cleanup-is-a-model-pass`, `kg.dates.move-keeps-origin`, `kg.dates.never-a-subject-or-an-entity`, `kg.dates.excerpt-is-the-date-words`, `kg.dates.step-runs-on-every-folder`
- Tests: to write: `test_date_cleanup_proposals.py`, `test_date_move_keeps_origin.py`, `test_date_never_subject_or_entity.py`, `test_date_excerpt_is_the_date_words.py` in fichero-server/tests/unit/kg/; `test_date_step_runs_on_every_folder.py` in fichero-server/tests/unit/workflows/
- Depends on: 4.1, 4.4
- Cites, does not restate: `kg-confidence-and-provenance.md` section H (the date's form and where it comes from).
- Size: M
- Engine only. The review queue and the Inspector's date rows are a separate step.
- Defaults chosen for this step (a person may redirect any of them):
  - proposals are stored as rows `date_proposal` (one per claim or entity and run; state `proposed`, `accepted` or `rejected`), never as edits to the claim;
  - the new fields are `date_role` and `date_source` on the date value; the others are the existing ones;
  - the pass's prompt is versioned (`kg.names.prompt-is-versioned`) and tests use model fixtures, never a pattern rule.
- Open questions (for the owner, not decided here):
  1. Whether a whole-year sum (the first 1787 claim) is `covers-period` or a plain `event` date.
  2. Whether a Tena year claim that the page gives as day and month is re-proposed as a day (the pass proposes; it does not correct on its own).
  3. Whether the five roles are enough, or a sixth role (for example `payment`) is needed.
  4. Whether an accepted move also rewrites the claim's `time_start` and `time_end`, or only the value (the default here: both, from the accepted value, with the old ones kept as prior values).

#### Step 4.6 — Entities that differ only by an embedded date: one merge proposal (#8359)
- Behaviours: `kg.dates.merge-proposed-for-embedded-date`
- Tests: to write: `test_date_embedded_merge_proposal.py` in fichero-server/tests/unit/kg/
- Depends on: 4.5
- Size: S
- Specified, not exercised by the project under review (it has no such case).

### Stage 5 — Graph views on reviewed names

(Stage 6, the review surfaces, is in `review-names-and-statements.md`; it depends on stages 1 and 2.)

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

#### Step 7.4 — the winners distilled and bundled by licence; the tables kept (#6386, #6385)
- Behaviours: `kg.compare.winner-is-distilled-and-bundled-by-licence`
- Tests: test_kg_winners_distilled.py (not yet written)
- Depends on: 7.3
- Size: M

Nothing of Stages 6 and 7 is for the Monday build. The order inside each is engine first; the app shows the figures where the step card already shows the readers' (`recipe-designer.md` Step 6.1's measure table).

- test (to write): `test_kg_winners_distilled.py` in fichero-server/tests/unit/recipes/ (the student within the band offered; the non-open candidate out of the bundle manifest and offered as a download; the measured-defaults rows)

### Stage 8 — moved

Steps 8.1 to 8.7 are in `kg-confidence-and-provenance.md` Stage 8 (numbers kept, #5536, #5545, #6386, #6795).

### Stage 9 — Language: the original and its translation (#7162)

Engine first. The setting, the setup question and the Step's place in the recipe are Step 4.1
of `../source/models-chains-and-projects.md`; the second paragraph is Step 5.1 of
`kg-paragraph-realisation.md`.

#### Step 9.1 — A statement and a name form keep the language of their segment (#7162, #6771)
- Behaviours: `kg.lang.statement-keeps-its-language`, `kg.lang.name-form-keeps-its-language`
- Tests: to write: `test_statement_language_is_its_segments.py`, `test_name_form_language_is_its_mentions.py` in fichero-server/tests/unit/kg/
- Depends on: 1.5
- Size: M

#### Step 9.2 — The translation record on the statement; the English fields migrated; the original guarded (#7162)
- Behaviours: `kg.lang.translation-is-a-field-on-the-statement`, `kg.lang.original-is-never-replaced`
- Tests: `fichero-server/tests/unit/models/test_statement_translation_record.py`; to write: `test_translation_never_reaches_the_original.py` in fichero-server/tests/unit/kg/
- Depends on: 9.1
- Size: M

#### Step 9.3 — The `translate-statements` Step writes it; an edited original makes it stale (#7162)
- Behaviours: `kg.lang.translated-by-a-recipe-step`, `kg.lang.edited-original-makes-it-stale`
- Tests: to write: `test_translate_statements_step.py` in fichero-server/tests/unit/recipes/, `test_translation_goes_stale_on_edit.py` in fichero-server/tests/unit/kg/
- Depends on: 9.2
- Size: M

#### Step 9.4 — A person corrects a translation; corrected pairs are training rows (#7162, #5536)
- Behaviours: `kg.lang.correction-is-ground-truth`
- Tests: to write: `test_corrected_translation_is_a_training_row.py` in fichero-server/tests/unit/kg/
- Depends on: 9.3
- Size: S

#### Step 9.5 — Names in a translated statement; a target-language form is a name form (#7162)
- Behaviours: `kg.lang.name-is-not-machine-translated`
- Tests: to write: `test_name_in_translated_statement_keeps_its_form.py` in fichero-server/tests/unit/kg/
- Depends on: 9.2
- Size: S

#### Step 9.6 — Both shown together: the routes, the Inspector rows, the tables (#7162)
- Behaviours: `kg.lang.shown-together`
- Tests: to write: `test_claim_routes_return_original_and_translation.py` in fichero-server/tests/unit/api/, `StatementRowShowsBothTests` in fichero/Tests/Unit/general/
- Depends on: 9.3
- Size: M

#### Step 9.7 — The exports carry both, the translation as derived (#7162)
- Behaviours: `kg.lang.exported-both`
- Tests: to write: `test_export_carries_original_and_translation.py` in fichero-server/tests/unit/kg/
- Depends on: 9.2
- Size: S

### Stage 10 — Section L, built in `../source/structured-data.md`'s Build order

Each step here is the step of `../source/structured-data.md` it names, listed so that every line of section L has a
step in this spec; the work is done once, there. They wait on Step 1.5 here (the mention is the link) for a row's
words to count as a thing's mention.

#### Step 10.1 — Things and works are kinds; a person is never under a thing; a transaction is an event; books and parts (structured-data.md Steps 2.1, 2.2, 2.3 and 2.5) (#6283)
- Behaviours: `kg.card.kinds-reach-things-and-works`, `kg.card.person-is-never-under-thing`, `kg.card.transaction-is-an-event-with-roles`, `kg.card.book-copy-and-work`, `kg.card.parts-are-links`
- Tests: test_entity_kinds_things_and_works.py, test_person_never_under_thing.py, test_rows_second_reading.py, test_book_copy_and_work.py, test_parts_are_links.py (to write)
- Depends on: 1.5
- Size: M

#### Step 10.2 — The enslavement is an event the source asserts; person-first wording; the card where the entity is (structured-data.md Steps 2.7 and 4.1) (#6283)
- Behaviours: `kg.card.enslavement-is-an-event-the-source-asserts`, `kg.card.person-first-wording-in-every-view-and-export`, `kg.card.shown-and-edited-where-the-entity-is`
- Tests: test_enslavement_is_an_event.py, test_person_first_wording.py, EntityCardSectionTests.swift (to write)
- Depends on: 10.1
- Size: M

### Stage 11 — Entities, claims and dates right end to end (section M; DRAFT, #8357–#8366)

#### Step 11.1 — Coverage, anchoring and the typed claim (#8357, #8358, #8360)
- Behaviours: `kg.review.every-folder-with-a-reading-is-extracted-and-reported`, `kg.review.claim-is-a-typed-fact-with-a-quoted-span`, `kg.review.extractor-reads-and-anchors-the-chosen-reading`
- Tests: test_extraction_coverage_report.py, test_claim_typed_fact_shape.py, test_entity_anchor_in_chosen_reading.py (to write)
- Depends on: none
- Size: L

#### Step 11.2 — The reviewed passes: dates, taxonomy, variant names, non-entities (#8359, #8361, #8362, #8363)
- Behaviours: `kg.review.dates-live-in-date-fields-with-role-and-source`, `kg.review.taxonomy-for-colonial-property-and-religious-records`, `kg.review.variant-names-merge-by-a-reviewed-pass`, `kg.review.non-entities-are-reviewed-out`
- Tests: test_date_cleanup_pass.py, test_seeded_period_taxonomy.py, test_variant_merge_pass.py, test_non_entity_review_pass.py (to write)
- Depends on: 11.1
- Size: L

#### Step 11.3 — The review trail, relation kinds and typed amounts (#8365, #8366)
- Behaviours: `kg.review.review-trail-and-precision`, `kg.review.relation-kinds-and-typed-amounts`
- Tests: test_review_trail_and_precision.py, test_relation_kinds_and_amounts.py (to write)
- Depends on: 11.1
- Size: M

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

## Decisions

- 2026-12-20 owner: The statements Opus lane is resumed (0.3, row 7). (moved from the master plan of 2026-11-28, §0.4 (8), #8514)
- 2026-12-19 owner: Superseded in section 7: the knowledge graph has been worked from Alpha since 2026-12-15 (#7819) in two lanes of its own, and since 2026-12-19 the source model and statements each have a long-context Opus lane (0.3, row 7). Builder speed comes before every milestone (1.0a). Alpha 1 no longer has a date. (moved from the master plan of 2026-11-28, §7, #8514)

## Open questions for the owner

Every question this spec raised before 2026-11-28 was answered on 2026-10-29; the answers are in
Rulings and applied to the behaviours they name. The five below come from the language
direction of 2026-11-28 (#7162). Section K is written to each recommendation; an answer the
other way changes the lines named.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which section K is written to. **One translation language, or several?** *Recommendation:* one per project or collection is
   shown, and the record allows more: `translations` is a list keyed by target, so a second
   target is a second run of the Step, not a new design. Surfaces draw the original and ONE
   translation, the scope's; a person switches the shown target where more exist. Several shown
   at once is not designed (`kg.lang.shown-together`, `source.project.translation-language`).
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which section K is written to. **Are entity names translated, or only transliterated?** *Recommendation:* neither by a
   model. The preferred form stays as the pages write it; a target-language form comes from a
   confirmed authority link's label or from a person, as one more name form; a transliteration
   is made only when the target's script differs from the original's, by a named scheme, as
   its own form (`kg.lang.name-is-not-machine-translated`).
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a normalisation level of the same language. **Is modernised Spanish a translation, or a normalisation level?** *Recommendation:* a
   normalisation level of the same language (the fourth of the five reading levels; the fifth is
   `translation:<tag>`), and the translation-language setting accepts either kind of value. The
   statement record is the same for both: `target` is `modernised` or `translation:<tag>`, the
   language tag of a `modernised` entry is the original's, and the paragraph uses that
   language's own table (`kg.para.two-paragraphs`).
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: both, through one writer. **Translated in the statements call, or by a Step of its own?** *Recommendation:* both
   through one writer: the `find-statements` call returns the translation when a target is set
   (no second model call, as `verb_en` and `object_en` do today), and the `translate-statements`
   Step fills what that call did not: statements a person wrote, the parser tier's, stale ones,
   and a target added later (`kg.lang.translated-by-a-recipe-step`).
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: kept, marked stale, never overwritten. **A corrected translation whose original is then edited.** *Recommendation:* kept, marked
   stale, never overwritten; the new machine translation is offered beside it
   (`kg.lang.edited-original-makes-it-stale`).

The five questions asked on 2026-11-30 for section L are answered (below, Rulings) and removed.

## Rulings

**Owner, 2026-11-30** (things-1; relayed, in this spec's words):
- A person listed among goods is a person, always; the row is kept as the source's act; counts and sums of things
  leave such rows out unless a view asks and says so; enslavement is an event the source asserts about the person;
  Fichero's wording is person-first; the seven rules of section L hold (`kg.card.person-is-never-under-thing`,
  `kg.card.enslavement-is-an-event-the-source-asserts`, `kg.card.person-first-wording-in-every-view-and-export`).
- The card lives on the entity record (`proto.entity.card-is-the-prototype-on-an-entity`).
- Rows reach the graph by a second reading that takes the fields and the original text; proposed fields make
  proposed statements, never counted with accepted ones (`structured.claims.second-reading-takes-fields-and-text`).
- A book's canonical work is the existing bibliographic `Reference`; a work found only in the sources is marked
  apart from the works the researcher cites (`kg.card.book-copy-and-work`).
- An amount on a statement is a typed value (words, the amount in the smallest unit by the project's table, the
  unit system, a period), never a name.
- Taken as leaned, not asked: a thing enters the graph through a row's field or by a person, not through the names
  step; outside records for books and people stay off unless the project turns them on per type.

## Rulings

**Owner, 2026-11-28** (#7162; relayed, in this spec's words):
- Every name and every statement (subject, verb, object) keeps the language it was read in, per
  statement or segment; a document may be in several languages (`kg.lang.statement-keeps-its-language`,
  `kg.lang.name-form-keeps-its-language`).
- Each project has a translation language, chosen in onboarding, changeable later and settable
  per collection: the original beside a modernised form of the same language, beside English,
  or beside any other language (`source.project.translation-language`).
- The original and the translated statement are always shown together, in the Inspector, the
  entity views, the entity and statement tables, the paragraph and the export profile. The
  original is the record; the translation is derived, carries its producer (a tool or a model)
  and its date, can be corrected, and never replaces the original (`kg.lang.shown-together`,
  `kg.lang.original-is-never-replaced`, `kg.lang.correction-is-ground-truth`).
- This supersedes ruling 4 of 2026-09-18 in `kg-readable-representation.md` ("source language
  only, for now") and that spec's "never translate a claim" line; what replaces them is said
  there and in section K.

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
  `review-names-and-statements.md`.
- Merges are proposed, never automatic (**the unmistakable exception was withdrawn 2026-12-22, #8479, by `graph.identity.spelling-never-joins` in `kg/generic-graph.md`**). Anything unclear, such as a gender variant of a given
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

## Issues to file (milestone kg-entities-and-statements; parent #7162)

None is filed: this step had no access to the tracker. Each row is one build step.

| New | Step | Title | Behaviours |
|---|---|---|---|
| NEW-1 | 9.1 | A statement and a name form take their language from the segment they rest on, never one detector value per page | `kg.lang.statement-keeps-its-language`, `kg.lang.name-form-keeps-its-language` |
| NEW-2 | 9.2 | A statement holds its translations as records (target, parts, producer, date, state); the English display fields are migrated into them | `kg.lang.translation-is-a-field-on-the-statement`, `kg.lang.original-is-never-replaced` |
| NEW-3 | 9.3 | The `translate-statements` Step writes the record once per target and re-runs only stale and missing entries | `kg.lang.translated-by-a-recipe-step`, `kg.lang.edited-original-makes-it-stale` |
| NEW-4 | 9.4 | A person corrects a translation in place; corrected pairs are training rows and examples for the Step | `kg.lang.correction-is-ground-truth` |
| NEW-5 | 9.5 | A name is not machine-translated: a target-language form comes from an authority label or a person, a transliteration only across scripts | `kg.lang.name-is-not-machine-translated` |
| NEW-6 | 9.6 | The claim routes, the Inspector's statement rows and the Entities and Claims tables show the original and the translation together | `kg.lang.shown-together` |
| NEW-7 | 9.7 | The RDF, JSON-LD and CSV exports carry the original and the translation, the translation as derived with its agent and time | `kg.lang.exported-both` |
| NEW-8 | 4.1 of `../source/models-chains-and-projects.md` | A project and a folder hold a translation language; setup asks it once; the assembled recipe gains the Step | `source.project.translation-language`, `source.onboard.translation-language-is-asked`, `source.recipe.translate-statements-step` |
| NEW-9 | 5.1 of `kg-paragraph-realisation.md` (its NEW-14) | The readable route returns a second paragraph in the translation language, clause for clause with the first | `kg.para.two-paragraphs` |

## Future (ideas, not scheduled)

- Relation extraction trained on corrected statements (#5637's last clause).
- A whole-project network in an HTML view mode once the GEXF route has been used in practice
  (`../explore/networks.md`).
- CIDOC-CRM and Linked Art profiles for the export (#1678, #4826).
- Fine-tuning the Spanish tagger on confirmed names (#5536).
