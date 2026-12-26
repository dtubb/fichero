# Knowledge graph — any document, any languages — Design Spec (#8479)

**The graph has no list and no count of languages. A project may hold any languages and scripts in any mix, including
several in one document or one line. Nothing in code names or branches on a language, and a language never seen
before needs no code change: only data (a language profile, labels), or none at all.**

> Milestone: kg-generic
> Spec: kg/generic-graph.md
> Manual: TBD — "Events, ties and kinds in your own sources": that a project starts with nothing to set up, that kinds
> of happening grow from its sources and a person accepts them, that the source's own words are always kept, and that
> nothing joins by spelling alone.
>
> Revised 2026-12-26 (#8479) after two reviews of the landed spec; the acceptance text of its lines changed by that
> revision, as the manager's fix brief orders.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-22**, from the owner's direction of that day (the graph
> works for any kind of document in any number of languages; a fixed list of 30-50 verbs is not enough; "must be
> generic: generic documents and languages") and two independent design reviews (`manager-data/kg-generic/`), with the
> manager's rulings on where they differ. Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]**
> designed, not built. Every line cites #8479.
>
> Linked, not repeated: `kg/ontological-layer.md`, `knowledge/kg-all-languages.md`,
> `kg/entities-things-and-places-1-picture-and-statements.md`, `-2-views-and-automatic.md`,
> `-3-places-evidence-linked-data-rights.md`, `kg/people-and-lives.md`, `kg/kg-confidence-and-provenance.md`. Where
> this spec supersedes a line of those, the line is edited to say so and names the line here ("Supersedes" below).

## Intent

What a graph of any collection of documents needs is a small, stable **structure** and an open, multilingual **vocabulary**. Code knows how
evidence, statements, identities and happenings fit together. The project's data says what a kind of happening is. A
happening can exist before anyone knows what to call it, so a statement with no type is kept, searchable by its
words, and counted as untyped. Nothing is dropped for want of a type, and nothing is joined for want of evidence.

## Prior art

- **Wikidata**, **Getty AAT / SKOS** and **CIDOC-CRM / Linked Art**: ids with labels per language and mappings
  (equivalent, broader, narrower, related). Used as mapping targets and export patterns, never as the store's enum.
- **Event-centred records** (SEM, factoid prosopographies): one event, roles, statements pointing to it. Adopted from
  `kg/reconstruct-the-record.md`.
- **Entity resolution** keeps candidate generation, comparison and decision apart; here a person decides.
- **Multilingual embeddings** suggest closeness; they never establish identity.

## What exists today (read at the land branch, 2026-12-22; `git grep` with the paths the reviews cite)

| Capability | Where | Against this spec |
|---|---|---|
| `CANONICAL_VERBS`, an English exact-match table of about 56 ids, a ceiling of about 45 intended and a test that caps it | `knowledge/_common.py` (~347-499), `tests/unit/models/test_kg_canonical_verbs.py` (~130) | seed data only (`graph.types.*`) |
| Several verb fields, an English display column | `predicate_verb`, `svo_verb`, `predicate_canonical`, `predicate_verb_en`, `object_phrase_en`, `claim_text_en` in `models/knowledge.py` | one type id and glosses as records |
| One kind per entity, one `canonical_name` and `language`, a closed `SourceGenre` | `models/knowledge.py` (~296-325, 459-480, 862-874) | zero or more kinds, no privileged name, genres as data |
| Exact and normalised names join automatically | `workflows/tools/_entity_writer.py` (~1864-1871, ~1948-1961, ~2067-2079) | withdrawn (`graph.identity.spelling-never-joins`) |
| Identical subject-verb-object in one document collapse into one statement | `_entity_writer.py` (~2634-2664) | twelve monthly payments are twelve |
| Per-language abbreviations, titles and an old-spelling fold in code | `knowledge/dedupe.py` (~74-117) | data per language (`graph.lang.spelling-data-is-data`) |
| Pronoun, article and word-limit lists for four named languages | `knowledge/svo_quality.py` (~36-75, 439-450) | per-profile data, none required (`graph.lang.lists-are-data`) |
| The copula verbs of a few languages, a Vietnamese branch and a three-script fold | `knowledge/_common.py` (~215-289), `knowledge/dedupe.py` (~45-67) | data per language (`graph.lang.lists-are-data`) |
| `ClassificationValue`, a person-extensible registry with key, label, parent, builtin flag and maker | `models/knowledge.py` (~1035-1098) | **extended** into the one type-record table (`graph.types.one-record-table`) |
| `EntityMatchCandidate` (pending, accepted, rejected, decided by, method) and the reversible `EntityMergeAudit` | `models/knowledge.py` (~1643-1711, ~983-1007) | **extended** (add Cannot tell, event candidates) (`graph.identity.*`) |
| Four automatic join paths: exact name, normalised name, same-name cross-type, and the dedup-only merge | `_entity_writer.py` (~1864-1871, ~1948-1961, ~1895-1927), `merge_dedup_only.py` (~325-368) | all withdrawn (`graph.identity.spelling-never-joins`) |
| Concurrent-write recovery re-reads the row another writer made | `_entity_writer.py` (~2067-2079) | not a join; kept, treated apart |
| Unknown predicates survive as claims found by their words | `_entity_writer.py` (~2376, ~2592, ~2666), `api/routes/kg/search.py` (~132-155) | the base of `graph.untyped.*` |
| `EntityName` (with `when`), `SourceAnchor`, `SourceSupport`, the audit machinery | `models/knowledge.py` | reused |
| `EvidentialDateRange` has precision and evidence but **no calendar field** | `models/knowledge.py` (~534-550) | **extended**, not reused as is (`graph.date.*`) |

## The design

### 1. Structure is code; everything else is data

Code owns these and nothing else:

| Structure | Holds |
|---|---|
| **Entity** | an id; zero or more broad kinds (the eleven broad kinds of R2 are a small structural set of optional facets, changed by a person only; they are not the extensible vocabulary; hybrids and "no kind" are legal) |
| **Name form** | text as written, language, script, period, anchors; no privileged single name |
| **Mention** | a span linked to an entity; the link can be undone |
| **Statement** | ordered anchors into a passage, the reading, polarity, modality and the evidence state as independent values |
| **Event** | a durable id, an optional type id (an untyped happening is legal), a date that carries its calendar and precision, a place; even a one-party happening has one |
| **Role** | a position in one event: an optional type id, the source's words, its own evidence |
| **Relation** | directed, optionally time-bounded, resting on statements |
| **Source passage** | anchors into one reading revision, image region, table cell or recording interval |
| **Provenance** | source, speaker chain, extractor, reviewer, revisions, human decisions |
| **Same-as proposal** | for entities and for events: evidence, reasons, state |

Every other vocabulary (event kinds, relation types, roles, genres, categories, units, calendars) is a row of **one
type-record table**: a permanent id independent of spelling, labels per language, a definition, a broader type, inverse
or symmetric, the maker (seed, model, person), a state (proposed, accepted, retired), revisions, a redirect after a merge,
and mappings to outside vocabularies. Three vocabularies stay apart: the source's words, the project's concepts, the
outside mappings.

### 2. Flags carry behaviour

Code needs behaviour from a type, not a list of types. A type carries a few flags, each read by exactly one
deterministic feature, for example: once-per-entity (an event that two sources may disagree on), begins-existence, ends-existence
(the life band), transfers-holding (chains of holders), moves, symmetric, inverse-of, is-speech, is-state (has duration); the set of flags is itself data that a later feature may extend, not a closed list in code.
A type grown from the sources gets its flags by proposal like anything else. No list of universal happening kinds is
hardcoded; the seed is data, and its families (for example movement, transfer, creation, destruction, communication,
participation, change of state, measurement, tie) are editable rows with labels in several languages, not a list the
code knows.

### 3. Models may propose; people decide

A model may propose an event kind, a relation type or a role, after trying to reuse an existing id (the prompt carries
the labels in every language the project holds, and a passage may mix languages). A proposal shows its passages, the alternatives it did not use, how often it
occurs and the model that proposed it. A person accepts, renames, merges, rejects or retires it; a merge keeps the old
ids by redirect and is undoable. The counts of proposed and accepted types are shown apart. Kinds of thing are structure, not vocabulary: a model never adds one (`ontology.model-proposes-no-kind`, narrowed here to kinds of thing). Who may propose, rejection memory, the duplicate report and the project setting are `graph.types.*` below.

### 4. Identity: spelling alone joins nothing

Candidates come from authority ids, context embeddings of the mention, already-joined neighbours, dates, the place
hierarchy and roles; the spelling or romanised key is one signal among them. A model reads both passages and gives
reasons, each tied to a stretch of each. A person decides Same, Different or Cannot tell; the decision is remembered and
undoable. Two events are proposed as one happening when their type (or a broader type) matches, their dates overlap
within their precision, their place matches and at least one role-filler is the same entity; disagreements stay on the
event. A copy and a translation are not independent corroboration.

### 5. Search, glosses, biographies

Search resolves to concept and entity ids, explains each expanded match, and keeps an exact-original mode. Glosses are
versioned, language-tagged records in any target language; a translation is never evidence. A biography is a
deterministic view of resolved identities, with frame labels per type, per role, per language as data, falling back to
the broader type, then to quoting the source.

### 6. Contradictions between specs, resolved here

- Grounding and spans inside words: a span may start or end inside a whitespace word in any language; whether a
  boundary is acceptable is read from the text and the evidence, never from a language's profile (`graph.ground.span-inside-a-word`).
- Events for two parties: every happening has an event id, even a solitary one (`graph.event.every-happening-has-an-event`).
- Modality: reported, hearsay and conditional nest; they are not one exclusive value (`graph.statement.modality-nests`).
- Automatic join: withdrawn; every join is a proposal (`graph.identity.spelling-never-joins`).
- R47 counts and the historians' categories: model-made memberships are counted apart and labelled, and never enter a
  historian's category counts until accepted (`graph.types.counts-are-kept-apart`); R47 is extended to event kinds,
  relation types and roles.

### 7. Dates (#8482)

Every date carries its calendar, its precision and its evidence. Month and day names, era words and numerals come from
CLDR data and a language's own data, never from code. Calendars are pluggable: a calendar is a row of the type-record
table with a converter registered for it. A conversion that is not available says so, keeps the date as written and
never guesses. `EvidentialDateRange` is **extended** with a calendar and the source's words, not reused as it is. The
date lines written by step `date-words-are-data-8482` and this section are one design read from two sides; they stay
consistent, and where they differ the owner's ruling of 2026-12-22 governs.

## Behaviors

Each line has one stated *Outcome*, a check that passes or fails without judgement, and its *Test*. Test files are
under `fichero-server/tests/unit/` and are to be written unless a line says built.

Structure and evidence

- `graph.structure.code-owns-structure-only` — **[PARTIAL]** (#8479) the structures of section 1 are the only fixed
  shapes; no vocabulary of events, relations, roles or genres is an enum in code. Today's enums of vocabulary are the
  guard's allowlist (`graph.types.no-literal-vocabulary-in-code`), and the closed kinds of thing are structure.
  *Outcome:* a type added as a row appears in extraction, storage, search and the page with no code change. *Test:*
  `test_new_type_row_needs_no_code_8479.py` adds a row and an invented source and reads it back through the routes.
- `graph.structure.entity-has-zero-or-more-kinds` — **[GAP]** (#8479) an entity holds a set of kinds, possibly empty;
  `other` is no default. *Outcome:* an entity with no kind and one with two are stored and read back unchanged. *Test:*
  `test_entity_kind_set_8479.py`.
- `graph.structure.name-form-no-privileged-name` — **[PARTIAL]** (#8479) forms carry text, language, script and period
  (`EntityName`, `EntityName.when`); anchors are not all kept and `canonical_name` still privileges one. *Outcome:* three
  forms of one entity in two scripts are read back with their own language, script, period and anchors, and none is
  marked canonical by the store. *Test:* `test_name_forms_8479.py`.
- `graph.statement.independent-values` — **[PARTIAL]** (#8479; `etp.statement.five-independent-fields`, tagged
  [PARTIAL] there; origin, curation and anchors exist, `models/knowledge.py` ~1840, ~1974, ~2256) anchors, polarity,
  modality, evidence state and origin are values that change one without the others. *Outcome:* flipping polarity
  leaves modality, anchors and origin as they were. *Test:* `test_statement_values_independent_8479.py`.
- `graph.statement.modality-nests` — **[GAP]** (#8479) a statement may be reported and conditional at once. Supersedes
  the exclusive set of `etp.statement.modality-is-its-own-value`. *Outcome:* a witness's report of another's
  conditional promise stores both, and a query for conditional statements finds it. *Test:* `test_modality_nests_8479.py`.
- `graph.statement.identical-entries-stay-separate` — **[GAP]** (#8479; `_entity_writer.py` ~2634-2664, ~2382-2387,
  ~2408-2443) the unit is the anchor into the passage: a **second entry in the source** (different anchors) stays a
  separate statement, however identical its subject, verb and object; a **second reading of the same entry** (same
  anchors, another reader or model) is kept as one statement with two readings, the purpose of #4666. *Outcome:*
  twelve identical monthly entries with twelve anchors give twelve statements; two readers of one entry give one
  statement with two readings; both counts are unchanged after re-extraction. *Test:* `test_twelve_payments_are_twelve_8479.py`.
- `graph.ground.span-inside-a-word` — **[GAP]** (#8479) a span may start or end inside a word in any language, and a
  span that carries a negation keeps it, whatever form negation takes in that language (a word, an affix, a particle).
  Reconciles `etp.extract.grounding-is-a-verbatim-slice-with-offsets` and `kg.lang.spans-inside-words`. *Outcome:* an
  inflected form and a clitic-attached form each ground to their exact slice; a negated verb's slice contains its
  negation in a fixture with a separate word and one with an affix. *Test:* `test_span_inside_a_word_8479.py`.
- `graph.untyped.kept-searchable-counted` — **[PARTIAL]** (#8479; unknown predicates already survive and are found
  by their words) a statement with no type is stored, found by its words, and counted under "untyped" in the Kinds
  list. *Outcome:* an inventory of forty rows without verbs gives forty found statements, forty untyped, and no transfer.
  *Test:* `test_untyped_statement_kept_8479.py`.
- `graph.polarity.a-denial-makes-no-affirmative-event` — **[GAP]** (#8479) a negated statement creates no affirmative
  event and counts in no chain or life band. *Outcome:* "no sale took place" yields a statement with negative
  polarity and zero events. *Test:* `test_denial_makes_no_event_8479.py`.

Vocabulary as data

- `graph.types.one-record-table` — **[PARTIAL]** (#8479) `ClassificationValue` already holds key, label, parent,
  builtin flag and maker for the project's categories; it is **extended** (not replaced) into one table for event kinds,
  relation types, roles, genres, categories, units and calendars, adding labels per language, definition,
  inverse or symmetric, state, revisions, redirect and mappings. *Outcome:* every existing category survives with its
  key; a row of each new family is created, edited and read through one route. *Test:* `test_type_record_table_8479.py`.
- `graph.types.seed-is-data` — **[GAP]** (#8479) today's `CANONICAL_VERBS` and the seed families are rows with labels
  in several languages; `predicate_canonical` becomes a type id. The step that loads them changes no behaviour. The
  English-only exact matching they carried is replaced in the step after (`graph.search.resolves-to-ids`), so "the old
  answers are unchanged" holds for the load only. *Outcome:* every old slug is a row, and stored statements read back
  with the same id. *Test:* `test_seed_loaded_as_data_8479.py`.
- `graph.types.no-literal-vocabulary-in-code` — **[GAP]** (#8479) the guard the guard script `check_no_literal_vocabulary` under `scripts/`.
  *A literal* is, in any engine source file (`models/`, `knowledge/`, `workflows/`, `api/`, not tests or data files): (a) a
  collection or regex literal of three or more natural-language words (verbs, titles, abbreviations, pronouns,
  articles, copulas, month names), or (b) a comparison or branch on a language or script code or name. *Scope:* the whole
  engine, not only `knowledge/`. *Allowlist:* `scripts/literal_vocabulary_allowlist.txt` starts with today's offenders
  (`_common.py`, `dedupe.py`, `svo_quality.py` and the others the first run lists), each entry has an owner step, and a
  ratchet lets it only shrink. It replaces the ceiling of `test_kg_canonical_verbs.py`. *Outcome:* a fixture file with a
  five-verb tuple fails the guard, a fixture with none passes, and an allowlist entry that no longer matches fails.
  *Test:* `test_literal_vocabulary_guard_8479.py`.
- `graph.types.three-vocabularies-apart` — **[GAP]** (#8479) the source's words, the project's concepts and the outside
  mappings are stored and shown apart. *Outcome:* editing a concept's label leaves the source's words byte-identical
  and the mappings untouched. *Test:* `test_three_vocabularies_apart_8479.py`.
- `graph.types.flags-each-read-once` — **[GAP]** (#8479) each flag is read by one function and changes only that
  feature. *Outcome:* per flag, a round trip (set, read) and one observable consequence: once-per-entity gives one event
  with two accounts that disagree; begins/ends existence moves the life band; transfers-holding extends a chain of
  holders; moves draws a path; symmetric and inverse-of show the tie from both ends; is-speech marks a statement
  as speech; is-state gives a duration. *Test:* `test_type_flags_8479.py`, one case per flag.
- `graph.types.model-may-propose-types` — **[GAP]** (#8479; owner 2026-12-22, "must be generic: generic documents and
  languages"; R47 extended) a model may propose event kinds, relation types and roles after trying to reuse; kinds of
  thing stay with persons. The proposer is any extraction or review account marked as a model; a model never accepts,
  renames, merges, retires or flags. *Outcome:* a proposal reuses an existing id when one fits; one with nothing fitting
  is stored as proposed with its passages, alternatives, frequency and model; a call by a model to accept is refused.
  *Test:* `test_model_proposes_types_8479.py`.
- `graph.types.rejection-is-remembered` — **[GAP]** (#8479) a rejected proposal is kept with its passages and is not
  proposed again unless the project clears it. *Outcome:* the same rejected kind in a second run is stored as a hit on the
  rejection, not a new proposal. *Test:* `test_rejected_type_not_reproposed_8479.py`.
- `graph.types.person-decides-merge-undo` — **[GAP]** (#8479) accept, rename, merge, reject and retire; a merge keeps
  old ids by redirect, a chain of redirects resolves to the last, and a merge is undoable. *Outcome:* after merging A
  into B and B into C, a statement stored under A reads as C; after undoing both, A and B are back with their counts.
  *Test:* `test_type_merge_and_undo_8479.py`.
- `graph.types.duplicate-report-across-languages` — **[GAP]** (#8479) a report proposes merges of types that mean the
  same across languages (shared mappings, shared role-fillers, label embeddings as a suggestion only); a person
  decides. *Outcome:* two proposed kinds with equivalent labels in two languages appear as one proposed merge with
  both passage sets; nothing merges until accepted. *Test:* `test_duplicate_type_report_8479.py`.
- `graph.types.project-setting` — **[GAP]** (#8479; R47) a project setting: models may propose freely (default),
  only with approval, or never. *Outcome:* with "never" a proposal is dropped to the untyped state and counted; with
  "approval" it waits and is not usable; with "freely" it is usable and marked. *Test:* `test_type_proposal_setting_8479.py`.
- `graph.types.counts-are-kept-apart` — **[GAP]** (#8479) proposed and accepted types, and model-made and accepted
  category memberships, are counted apart and reversibly: accepting moves a count, undoing moves it back. *Outcome:*
  accepting a proposal changes proposed by minus one and accepted by plus one, and undo restores both. *Test:*
  `test_type_counts_apart_8479.py`.
- `graph.types.mappings-are-proposed-and-decided` — **[GAP]** (#8479) a type or a source's word maps to an outside
  vocabulary (for example Wikidata, a thesaurus, a standard model; the list is open and a mapping names its target) as
  equivalent, broader, narrower or related, with scope and reviewer; a model may propose, a person decides; export
  uses accepted mappings only. Supersedes `ontology.sources.mapping-is-a-persons-link` ("never proposes"). *Outcome:*
  an unaccepted mapping is absent from the export. *Test:* `test_type_mappings_8479.py`.
- `graph.types.zero-setup` — **[GAP]** (#8479) a new project needs no type set up: the seed, model-made types and the
  source's words are enough. *Outcome:* an empty project run on the fixtures gives entities, statements and events with
  nothing configured. *Test:* `test_zero_setup_8479.py`.
- `graph.types.reuse-bounds-growth` — **[GAP]** (#8479) a second run reuses grown types. *Outcome:* on a fixed
  fixture of 100 pages with a recorded model reply, the second run creates fewer new types than the first, and at
  most the first run's count; zero in both is a pass only if the fixture's first run created at least one. *Test:*
  `test_type_growth_falls_8479.py`.

Events and roles

- `graph.event.every-happening-has-an-event` — **[GAP]** (#8479) every happening has a durable event id, even a one-party
  one, and the id survives re-extraction. Supersedes "needs no event" in `etp.statement.an-event-with-roles-is-the-shape`.
  *Outcome:* a birth with one party has an event id, and the same id after a second run. *Test:* `test_every_happening_has_an_event_8479.py`.
- `graph.event.roles-carry-words-and-evidence` — **[GAP]** (#8479) a role holds its optional type id, the source's
  words and its own evidence; a role incompatible with its event's kind is flagged, not refused. *Outcome:* seller,
  buyer and witness stay three roles with three evidence stretches; an incompatible role shows a flag. *Test:* `test_event_roles_8479.py`.
- `graph.event.contradiction-stays-on-the-event` — **[GAP]** (#8479; `record.event.groups-statements-and-keeps-contradiction`)
  two prices, two dates or two places stay on the event with their sources. *Outcome:* a sale with two prices lists
  both, each with its account. *Test:* `test_event_keeps_contradiction_8479.py`.
- `graph.event.relations-rest-on-statements` — **[PARTIAL]** (#8479; directed edges already keep claim ids,
  `knowledge/graph.py` ~98-128) a relation is directed, time-bounded and lists the statements it rests on; "became" and
  "lives in" are not folded into office or containment. *Outcome:* a relation with no date is open-ended and one with
  a date range ends; each lists its statements. *Test:* `test_relation_rests_on_statements_8479.py`.

Dates

- `graph.date.carries-its-calendar` — **[GAP]** (#8479, #8482) every date carries a calendar next to its precision,
  and `EvidentialDateRange` is extended with it. *Outcome:* a date stored without a calendar is refused; one with a
  calendar and the source's words reads back unchanged. *Test:* `test_date_carries_calendar_8479.py`.
- `graph.date.names-from-cldr-and-data` — **[GAP]** (#8479, #8482) month, day and era names come from CLDR and
  language data; none is in code. *Outcome:* a date written with a month name in a language absent from every profile is
  read with a flagged precision and the words kept. *Test:* `test_date_names_are_data_8479.py`.
- `graph.date.calendars-are-pluggable` — **[GAP]** (#8479, #8482) a calendar is a type row with a registered converter;
  a missing converter says so, keeps the date as written, and sorts it by its own calendar only. *Outcome:* a date in
  a calendar with no converter is kept, labelled "not converted", and not guessed. *Test:* `test_calendar_plugin_8479.py`.

Identity

- `graph.identity.spelling-never-joins` — **[GAP]** (#8479; manager ruling) no join is made from spelling alone, even
  in one folder. Four automatic paths write a proposal instead: exact name (`_entity_writer.py` ~1864-1871), normalised
  name (~1948-1961), same-name cross-type (~1895-1927) and the dedup-only merge (`merge_dedup_only.py` ~325-368). The
  concurrent-write recovery (~2067-2079) is not a join and is kept, and a **person's own name rule** (~1859) stays a
  person's decision. Authority ids are evidence, never an automatic join. Supersedes `kg.resolve.unmistakable-auto-merge`
  and the exception in `people.record.person-decides`. *Outcome:* two same-named people in one register stay two on
  each of the four paths, each with a pending proposal. *Test:* `test_identical_names_stay_two_8479.py`.
- `graph.identity.candidates-from-evidence` — **[PARTIAL]** (#8479; `EntityMatchCandidate` has the methods
  `embedding_cosine`, `graph_context` and authority transfer, `models/knowledge.py` ~1653-1667, and
  `knowledge/cross_archive.py` ~45-100 gives contextual candidates) candidates come from authority ids, context
  embeddings, joined neighbours, dates, place hierarchy and roles; spelling is one signal. *Outcome:* an unrelated-name
  pair with a shared id and date is proposed; a same-spelling pair decades apart is not. *Test:* `test_identity_candidates_8479.py`.
- `graph.identity.model-reasons-tied-to-stretches` — **[PARTIAL]** (#8479; paired evidence stretches exist for
  deterministic comparisons, `cross_archive.py` ~61-67; `people.record.link-is-a-proposal-with-reasons` narrowed) a
  model reads both passages and each reason points at a stretch of each. *Outcome:* a reason without two stretch ids is
  refused. *Test:* `test_reasons_tied_to_stretches_8479.py`.
- `graph.identity.person-decides-same-different-cannot-tell` — **[PARTIAL]** (#8479; accept, reject and partial undo
  exist, `api/routes/kg/review.py` ~336-363, ~454-481; "Cannot tell" is missing) the decision is remembered and
  undoable, and Cannot tell is a stored state. *Outcome:* a pair marked Different is not proposed again; Cannot tell is
  counted; undo restores the pending proposal. *Test:* `test_identity_decision_remembered_8479.py`.
- `graph.identity.same-happening-proposal` — **[GAP]** (#8479) the event rule of section 4, with a durable event id
  across reruns; an incompatible role, a missing date or a conflicting place lowers the proposal and never blocks it.
  *Outcome:* one sale told in sources of three languages is one reviewed event with one account per source; the
  conflicting price is kept. *Test:* `test_same_happening_proposal_8479.py`.
- `graph.identity.copies-are-not-corroboration` — **[GAP]** (#8479) a copy or a translation counts as one source, and
  the lineage of a copy is kept. *Outcome:* a document and its translation give corroboration one, not two. *Test:*
  `test_copy_is_not_corroboration_8479.py`.
- `graph.identity.migrate-already-joined` — **[GAP]** (#8479) entities already joined by spelling and statements
  already collapsed are listed, each with the merge audit, as proposals to keep or split; nothing splits by itself.
  *Outcome:* on a fixture project built by the old rules, the list holds every spelling-only join and every collapsed
  group, and keep leaves the data unchanged. *Test:* `test_migrate_old_joins_8479.py`.

Search, glosses, biographies

- `graph.search.resolves-to-ids` — **[GAP]** (#8479) a query resolves to concept and entity ids; a search for a type id
  returns every language the project holds. *Outcome:* a query by one type id returns the sale statements of each
  fixture language and none of an unrelated type. *Test:* `test_search_by_type_id_8479.py`.
- `graph.search.explains-and-keeps-exact` — **[PARTIAL]** (#8479; `matched_by` exists, `api/routes/kg/search.py`
  ~46-49, ~117-128) each expanded match says why; an exact-original mode excludes expansions; embeddings suggest and
  never establish identity. *Outcome:* each expanded hit names its expansion, and exact mode returns only literal
  matches. *Test:* `test_search_explains_8479.py`.
- `graph.gloss.versioned-record-any-language` — **[PARTIAL]** (#8479) `predicate_verb_en` and the other `*_en` columns
  are English glosses; they become one gloss among many, each with language, producer and version. A translation is
  never evidence, and a corrected gloss keeps the earlier one in its history. *Outcome:* a second gloss in another
  language is added without touching the first; corrections are listed. *Test:* `test_gloss_records_8479.py`.
- `graph.biography.frames-as-data` — **[PARTIAL]** (#8479; language-table frames exist, `knowledge/readable.py`
  ~1213-1236) frame labels per type, role and language are data; fall back to the broader type, then quote the source.
  A biography renders in a language absent from the sources. *Outcome:* a type with no frame uses the broader type's
  frame; one with none quotes the source with its number. *Test:* `test_biography_frame_fallback_8479.py`.
- `graph.evidence.every-passage-opens` — **[GAP]** (#8479) every contributing passage of an event, a join and a
  biography sentence opens from it. *Outcome:* the count of openable passages equals the count of supporting anchors.
  *Test:* `test_every_passage_opens_8479.py`.

Languages

- `graph.lang.any-language-no-list` — **[GAP]** (#8479; owner 2026-12-22) no code names or branches on a language, and
  no list or count of languages exists. *Outcome:* the guard of `graph.types.no-literal-vocabulary-in-code` passes with
  an allowlist of zero. *Test:* that guard's test.
- `graph.lang.unseen-language-works` — **[GAP]** (#8479) a fixture in a language absent from every seed and profile
  (invented, with its own letters) is run through extraction, storage, search and a biography with a recorded model
  reply. *Outcome:* at least three entities, three statements and one event, a hit for a word from the text, and the
  quality tier marked "unmeasured". *Test:* `test_unseen_language_8479.py`.
- `graph.lang.lists-are-data` — **[GAP]** (#8479) the abbreviations, titles and old-spelling fold of `knowledge/dedupe.py`,
  its Vietnamese branch and script list, the copula verbs of `knowledge/_common.py`, and the pronoun, article and
  word-limit lists of `knowledge/svo_quality.py` leave code for per-language data; a language without data uses none and
  is neither refused nor penalised. *Outcome:* deleting a language's data file changes only that language's quality
  tier; the code paths run. *Test:* `test_language_lists_are_data_8479.py`.

Measurement and fixtures

- `graph.measure.cross-language-and-genre` — **[PARTIAL]** (#8479; per-language and per-genre scoring exists,
  `knowledge/statements_scorer.py` ~115-169; extends `kg.lang.matrix-scored`) false merges, missed events, role
  accuracy and evidence accuracy, per language, script, genre and task, each with its denominator. *Outcome:* the matrix
  has a cell and a denominator for each; an empty cell reads "unmeasured", not zero. *Test:* `test_matrix_cross_cells_8479.py`.
- `graph.fixtures.invented-samples` — **[GAP]** (#8479) fixtures are invented text, samples of the families that break
  things (left-to-right and right-to-left, scripts without spaces, inflected and clitic-heavy, unvocalised, historical
  spellings, mixed-language lines), never a supported list; in the genres of letter, account book, register and
  similar, which are examples and not a set. *Outcome:* the set holds at least one fixture of each family and no
  archive, person, place or library name. *Test:* `test_generic_fixture_set_8479.py`.
- `graph.fixtures.outcomes` — **[GAP]** (#8479) each of these outcomes is its own test file: one sale in sources of
  several languages (`test_outcome_sale_8479.py`); an inflected place name keeps its form and, through a person's
  accepted proposal resting on a shared authority id or place hierarchy, joins one place (`test_outcome_inflected_place_8479.py`);
  an unseen kind of act is searchable before typing, then typed, merged and undone with counts intact
  (`test_outcome_unseen_act_8479.py`); a denial, twelve payments, two namesakes and a verbless inventory are the tests
  named in their own lines above. *Outcome:* each file passes on the fixtures and fails on the code before its step.
  *Test:* those files.

## What the person sees

- **Where it opens:** a Kinds list in the project's settings (seed, accepted, proposed, untyped, apart; the proposal
  setting and the duplicate report); an event's card with its roles, accounts and dates in their own calendar; the Same /
  Different / Cannot tell page; the search bar's expanded-match explanations; the migration list.
- **Empty:** "No new kinds proposed from your sources yet."
- **Error:** a refused proposal or merge says why and changes nothing.
- **Acceptance:** a person sees a proposed kind with its quoted passages, accepts it, and every statement a person
  re-reads or retypes under it shows it (the words alone never type a statement); a query by type id finds every language.

## Build order (one day each; a user-facing step has its app half in the same step)

Dependency order; each step names its lines, files, failing fixtures and a measurable outcome.

### Stage 1 — The generic graph

#### Step 1.1 — Evidence first (#8479)
- Behaviours: `graph.identity.spelling-never-joins`, `graph.statement.identical-entries-stay-separate`
- Tests: test_identical_names_stay_two_8479.py, test_twelve_payments_are_twelve_8479.py
- Size: M

Files: `workflows/tools/_entity_writer.py` (~1864-1871, ~1895-1927, ~1948-1961, ~2382-2387, ~2408-2443, ~2634-2664), `merge_dedup_only.py` (~325-368). Failing first. Outcome: both pass and the four join paths write proposals. App: the proposals show in the existing pair queue.

#### Step 1.2 — Fixtures (#8479)
- Behaviours: `graph.fixtures.invented-samples`, `graph.fixtures.outcomes`
- Tests: test_generic_fixture_set_8479.py, test_outcome_sale_8479.py
- Size: M

Files: the fixture set under `tests/fixtures/generic_graph/`. Outcome: one fixture per family; each outcome test exists and fails for the right reason.

#### Step 1.3 — The type table (#8479)
- Behaviours: `graph.types.one-record-table`, `graph.types.seed-is-data`, `graph.types.three-vocabularies-apart`
- Tests: test_type_record_table_8479.py, test_seed_loaded_as_data_8479.py, test_three_vocabularies_apart_8479.py
- Size: M

Files: `models/knowledge.py` (extend `ClassificationValue`), `knowledge/_common.py`, one route. Outcome: every old slug is a row and stored ids are unchanged.

#### Step 1.4 — The guard (#8479)
- Behaviours: `graph.types.no-literal-vocabulary-in-code`, `graph.lang.any-language-no-list`, `graph.structure.code-owns-structure-only`
- Tests: test_literal_vocabulary_guard_8479.py, test_new_type_row_needs_no_code_8479.py
- Size: M

Files: the guard script `check_no_literal_vocabulary` under `scripts/`, its allowlist, the ceiling in `test_kg_canonical_verbs.py` retired. Outcome: the allowlist lists today's offenders and only shrinks.

#### Step 1.5 — Dates (#8479)
- Behaviours: `graph.date.carries-its-calendar`, `graph.date.names-from-cldr-and-data`, `graph.date.calendars-are-pluggable`
- Tests: test_date_carries_calendar_8479.py, test_date_names_are_data_8479.py, test_calendar_plugin_8479.py
- Size: M

Files: `models/knowledge.py` (`EvidentialDateRange`), a converter registry; consistent with the `date-words-are-data-8482` lines. Outcome: no date without a calendar; an unconverted calendar is labelled. App: dates shown in their own calendar.

#### Step 1.6 — Events and roles (#8479)
- Behaviours: `graph.event.every-happening-has-an-event`, `graph.event.roles-carry-words-and-evidence`, `graph.event.contradiction-stays-on-the-event`, `graph.event.relations-rest-on-statements`
- Tests: test_every_happening_has_an_event_8479.py, test_event_roles_8479.py, test_event_keeps_contradiction_8479.py, test_relation_rests_on_statements_8479.py
- Size: M

Files: `models/knowledge.py`, `_entity_writer.py`. Outcome: every happening has a durable event id that survives a second run. App: the event card.

#### Step 1.7 — Statement values (#8479)
- Behaviours: `graph.statement.independent-values`, `graph.statement.modality-nests`, `graph.polarity.a-denial-makes-no-affirmative-event`, `graph.untyped.kept-searchable-counted`, `graph.ground.span-inside-a-word`
- Tests: test_statement_values_independent_8479.py, test_modality_nests_8479.py, test_denial_makes_no_event_8479.py, test_untyped_statement_kept_8479.py, test_span_inside_a_word_8479.py
- Size: M

Files: `models/knowledge.py`, `_entity_writer.py`, the grounding code. Outcome: a denial makes no event and a verbless inventory makes no transfer.

#### Step 1.8 — Entity kinds, name forms and flags (#8479)
- Behaviours: `graph.structure.entity-has-zero-or-more-kinds`, `graph.structure.name-form-no-privileged-name`, `graph.types.flags-each-read-once`
- Tests: test_entity_kind_set_8479.py, test_name_forms_8479.py, test_type_flags_8479.py
- Size: M

Files: `models/knowledge.py`, the feature readers of each flag. Outcome: one observable consequence per flag.

#### Step 1.9 — Identity proposals (#8479)
- Behaviours: `graph.identity.candidates-from-evidence`, `graph.identity.model-reasons-tied-to-stretches`, `graph.identity.person-decides-same-different-cannot-tell`, `graph.identity.same-happening-proposal`, `graph.identity.copies-are-not-corroboration`
- Tests: test_identity_candidates_8479.py, test_reasons_tied_to_stretches_8479.py, test_identity_decision_remembered_8479.py, test_same_happening_proposal_8479.py, test_copy_is_not_corroboration_8479.py
- Size: M

Files: `knowledge/dedupe.py`, `models/knowledge.py` (`EntityMatchCandidate`, Cannot tell), `api/routes/kg/review.py`. Outcome: the sale fixture is one reviewed event. App: Same / Different / Cannot tell.

#### Step 1.10 — Migration of old joins (#8479)
- Behaviours: `graph.identity.migrate-already-joined`, `graph.evidence.every-passage-opens`
- Tests: test_migrate_old_joins_8479.py, test_every_passage_opens_8479.py
- Size: M

Files: a listing route over `EntityMergeAudit` and collapsed statements. Outcome: every spelling-only join and collapsed group listed; keep changes nothing. App: the list.

#### Step 1.11 — Types proposed and decided (#8479)
- Behaviours: `graph.types.model-may-propose-types`, `graph.types.rejection-is-remembered`, `graph.types.person-decides-merge-undo`, `graph.types.project-setting`, `graph.types.counts-are-kept-apart`
- Tests: test_model_proposes_types_8479.py, test_rejected_type_not_reproposed_8479.py, test_type_merge_and_undo_8479.py, test_type_proposal_setting_8479.py, test_type_counts_apart_8479.py
- Size: M

Files: the extraction prompt, the Kinds route. Outcome: the unseen-act outcome test passes. App: the Kinds list and the proposal setting.

#### Step 1.12 — Duplicates, mappings, zero setup, growth (#8479)
- Behaviours: `graph.types.duplicate-report-across-languages`, `graph.types.mappings-are-proposed-and-decided`, `graph.types.zero-setup`, `graph.types.reuse-bounds-growth`
- Tests: test_duplicate_type_report_8479.py, test_type_mappings_8479.py, test_zero_setup_8479.py, test_type_growth_falls_8479.py
- Size: M

Files: the Kinds route, the export. Outcome: a second run on the 100-page fixture creates fewer new types. App: the duplicate report.

#### Step 1.13 — One representation (#8479)
- Behaviours: `graph.search.resolves-to-ids`, `graph.search.explains-and-keeps-exact`, `graph.gloss.versioned-record-any-language`, `graph.biography.frames-as-data`
- Tests: test_search_by_type_id_8479.py, test_search_explains_8479.py, test_gloss_records_8479.py, test_biography_frame_fallback_8479.py
- Size: M

Files: `api/routes/kg/search.py`, `knowledge/readable.py`, and `knowledge/triangulation.py` and `knowledge/triples.py` repointed in the same step, RDF export. Outcome: a type-id query returns every fixture language. App: expanded-match notes.

#### Step 1.14 — Language data (#8479)
- Behaviours: `graph.lang.unseen-language-works`, `graph.lang.lists-are-data`, `graph.measure.cross-language-and-genre`
- Tests: test_unseen_language_8479.py, test_language_lists_are_data_8479.py, test_matrix_cross_cells_8479.py
- Size: M

Files: `knowledge/dedupe.py`, `knowledge/_common.py`, `knowledge/svo_quality.py` to data; the matrix. Outcome: the allowlist is empty; the unseen fixture works with its tier "unmeasured".

## Open questions

None open: the owner's direction of 2026-12-22 and the manager's rulings settle the points above.
