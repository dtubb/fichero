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

What a graph of history needs is a small, stable **structure** and an open, multilingual **vocabulary**. Code knows how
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
| English-only pronoun and word-limit gates | `knowledge/svo_quality.py` (~36-75, 439-450) | per-profile data |
| `EntityName`, `SourceAnchor`, `EvidentialDateRange`, `SourceSupport`, the audit machinery | `models/knowledge.py` | reused as they are |

## The design

### 1. Structure is code; everything else is data

Code owns these and nothing else:

| Structure | Holds |
|---|---|
| **Entity** | an id; zero or more broad kinds (the eleven of R2 are optional facets, hybrids and "no kind" are legal) |
| **Name form** | text as written, language, script, period, anchors; no privileged single name |
| **Mention** | a span linked to an entity; the link can be undone |
| **Statement** | ordered anchors into a passage, the reading, polarity, modality and the evidence state as independent values |
| **Event** | a durable id, a type id, a time with its precision and calendar, a place; even a one-party happening has one |
| **Role** | a position in one event: a type id, the source's words, its own evidence |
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
deterministic feature: once-per-entity (an event that two sources may disagree on), begins-existence, ends-existence
(the life band), transfers-holding (chains of holders), moves, symmetric, inverse-of, is-speech, is-state (has duration).
A type grown from the sources gets its flags by proposal like anything else. No list of universal happening kinds is
hardcoded; the seed is editable families (movement, transfer, creation, destruction, communication, participation,
change of state, measurement, tie) with labels in several languages.

### 3. Models may propose; people decide

A model may propose an event kind, a relation type or a role, after trying to reuse an existing id (the prompt carries
the labels in the page's language). A proposal shows its passages, the alternatives it did not use, how often it
occurs and the model that proposed it. A person accepts, renames, merges, rejects or retires it; a merge keeps the old
ids by redirect and is undoable. The counts of proposed and accepted types are shown apart. Kinds of thing stay closed.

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

- Grounding and spans inside words: a span may start or end inside a whitespace word where the language's profile
  allows it; elsewhere the refusal stands (`graph.ground.span-inside-a-word`).
- Events for two parties: every happening has an event id, even a solitary one (`graph.event.every-happening-has-an-event`).
- Modality: reported, hearsay and conditional nest; they are not one exclusive value (`graph.statement.modality-nests`).
- Automatic join: withdrawn; every join is a proposal (`graph.identity.spelling-never-joins`).
- R47 counts and the historians' categories: model-made memberships are counted apart and labelled, and never enter a
  historian's category counts until accepted (`graph.types.counts-are-kept-apart`).

## Behaviors

Structure and evidence

- `graph.structure.code-owns-structure-only` — **[GAP]** (#8479) the structures of section 1 are the only fixed shapes;
  no vocabulary is an enum. *Test:* `test_structure_only_in_code_8479.py` finds no enum of event kinds, relation types,
  roles or genres in `models/` or `knowledge/`.
- `graph.structure.entity-has-zero-or-more-kinds` — **[GAP]** (#8479) an entity holds a set of kinds, possibly empty;
  `other` is no default. *Test:* `test_entity_kind_set_8479.py`: an entity with none and one with two are stored and read back.
- `graph.structure.name-form-no-privileged-name` — **[PARTIAL]** (#8479) forms carry text, language and script
  (`EntityName`); period and anchors are not all kept, and `canonical_name` still privileges one. *Test:* `test_name_forms_8479.py`.
- `graph.statement.five-independent-values` — **[GAP]** (#8479; `etp.statement.five-independent-fields`) anchors,
  polarity, modality and evidence state are independent values. *Test:* `test_statement_values_independent_8479.py`.
- `graph.statement.modality-nests` — **[GAP]** (#8479) a statement may be reported and conditional at once. Supersedes
  the exclusive set of `etp.statement.modality-is-its-own-value`. *Test:* `test_modality_nests_8479.py`: a witness's
  report of another's conditional promise stores both.
- `graph.statement.identical-entries-stay-separate` — **[GAP]** (#8479) identical subject, verb and object in one
  document stay separate statements when their anchors differ. *Test:* `test_twelve_payments_are_twelve_8479.py`; and
  unchanged after re-extraction.
- `graph.ground.span-inside-a-word` — **[GAP]** (#8479) a span may start or end inside a word where the language
  profile allows it; a verb span still keeps its negating word. Reconciles `etp.extract.grounding-is-a-verbatim-slice-with-offsets`
  and `kg.lang.spans-inside-words`. *Test:* `test_span_inside_a_word_8479.py`.
- `graph.untyped.kept-searchable-counted` — **[GAP]** (#8479) a statement with no type is stored, found by its words,
  and counted under "untyped". *Test:* `test_untyped_statement_kept_8479.py`: an inventory with no verbs makes no invented
  transfer and every row is found by its words.
- `graph.polarity.a-denial-makes-no-affirmative-event` — **[GAP]** (#8479) a negated statement creates no affirmative
  event and counts in no chain or life band. *Test:* `test_denial_makes_no_event_8479.py`.

Vocabulary as data

- `graph.types.one-record-table` — **[GAP]** (#8479) one table holds event kinds, relation types, roles, genres,
  categories, units and calendars, with the fields of section 1. *Test:* `test_type_record_table_8479.py`.
- `graph.types.seed-is-data` — **[GAP]** (#8479) today's `CANONICAL_VERBS` and the seed lists are loaded as rows with
  labels in several languages; `predicate_canonical` becomes a type id; no behaviour changes. *Test:*
  `test_seed_loaded_as_data_8479.py`: every old slug is a row; the old query answers are unchanged.
- `graph.types.no-literal-vocabulary-in-code` — **[GAP]** (#8479) a guard fails the build on a literal verb, title,
  abbreviation or language code in `knowledge/` code; it replaces the ceiling test of `test_kg_canonical_verbs.py`.
  *Test:* `scripts/check_no_literal_vocabulary.py` and its fixture.
- `graph.types.three-vocabularies-apart` — **[GAP]** (#8479) the source's words, the project's concepts and the outside
  mappings are stored and shown apart. *Test:* `test_three_vocabularies_apart_8479.py`.
- `graph.types.flags-each-read-once` — **[GAP]** (#8479) each flag of section 2 is read by one function; a type with a
  flag set changes only that feature. *Test:* `test_type_flags_8479.py`, one case per flag.
- `graph.types.model-may-propose-types` — **[GAP]** (#8479; owner 2026-12-22, "must be generic: generic documents and
  languages") a model may propose event kinds, relation types and roles after trying to reuse; narrows
  `ontology.model-proposes-no-kind` to kinds of thing. *Test:* `test_model_proposes_types_8479.py`: a proposal reuses an
  existing id when one fits; one with nothing fitting is stored as proposed with its passages.
- `graph.types.person-decides-merge-undo` — **[GAP]** (#8479) accept, rename, merge, reject and retire; a merge keeps
  old ids by redirect and is undoable with every statement and count intact. *Test:* `test_type_merge_and_undo_8479.py`.
- `graph.types.counts-are-kept-apart` — **[GAP]** (#8479) proposed and accepted types, and model-made and accepted
  category memberships, are counted apart. *Test:* `test_type_counts_apart_8479.py`.
- `graph.types.mappings-are-proposed-and-decided` — **[GAP]** (#8479) a type or a source's word maps to Wikidata, AAT,
  CIDOC-CRM or Linked Art as equivalent, broader, narrower or related, with scope and reviewer; a model may propose,
  a person decides; export uses accepted mappings only. Supersedes `ontology.sources.mapping-is-a-persons-link` ("never
  proposes"). *Test:* `test_type_mappings_8479.py`.
- `graph.types.zero-setup` — **[GAP]** (#8479) a new project needs no type set up: the seed, model-made types and the
  source's words are enough. *Test:* `test_zero_setup_8479.py`.
- `graph.types.reuse-bounds-growth` — **[GAP]** (#8479) a second run reuses grown types; new types per 100 pages falls.
  *Test:* `test_type_growth_falls_8479.py`.

Events and roles

- `graph.event.every-happening-has-an-event` — **[GAP]** (#8479) every happening has a durable event id, even a one-party
  one. Supersedes "needs no event" in `etp.statement.an-event-with-roles-is-the-shape`. *Test:* `test_every_happening_has_an_event_8479.py`.
- `graph.event.roles-carry-words-and-evidence` — **[GAP]** (#8479) a role holds its type id, the source's words and its
  own evidence. *Test:* `test_event_roles_8479.py`: witness, seller and buyer stay distinct.
- `graph.event.contradiction-stays-on-the-event` — **[GAP]** (#8479; `record.event.groups-statements-and-keeps-contradiction`)
  two prices or two dates stay on the event with their sources. *Test:* `test_event_keeps_contradiction_8479.py`.
- `graph.event.relations-rest-on-statements` — **[GAP]** (#8479) a relation is directed, time-bounded and lists the
  statements it rests on; "became" and "lives in" are not folded into office or containment. *Test:* `test_relation_rests_on_statements_8479.py`.

Identity

- `graph.identity.spelling-never-joins` — **[GAP]** (#8479; manager ruling) no join is made from spelling alone, even in
  one folder; the three automatic paths of `_entity_writer.py` write a proposal. Supersedes
  `kg.resolve.unmistakable-auto-merge` and the exception in `people.record.person-decides`. *Test:*
  `test_identical_names_stay_two_8479.py`: two same-named people in one register stay two.
- `graph.identity.candidates-from-evidence` — **[GAP]** (#8479) candidates come from authority ids, context embeddings,
  joined neighbours, dates, place hierarchy and roles; spelling is one signal. *Test:* `test_identity_candidates_8479.py`:
  an unrelated-name pair with a shared id and date is proposed; a same-spelling pair decades apart is not.
- `graph.identity.model-reasons-tied-to-stretches` — **[GAP]** (#8479; `people.record.link-is-a-proposal-with-reasons`)
  a model reads both passages and each reason points at a stretch of each. *Test:* `test_reasons_tied_to_stretches_8479.py`.
- `graph.identity.person-decides-same-different-cannot-tell` — **[GAP]** (#8479) the decision is remembered and
  undoable. *Test:* `test_identity_decision_remembered_8479.py`.
- `graph.identity.same-happening-proposal` — **[GAP]** (#8479) the event rule of section 4; one reviewed event keeps
  one account per source. *Test:* `test_same_happening_proposal_8479.py`.
- `graph.identity.copies-are-not-corroboration` — **[GAP]** (#8479) a copy or a translation counts as one source.
  *Test:* `test_copy_is_not_corroboration_8479.py`.

Search, glosses, biographies

- `graph.search.resolves-to-ids` — **[GAP]** (#8479) a query resolves to concept and entity ids; a search for a type id
  returns every language the project holds. *Test:* `test_search_by_type_id_8479.py`.
- `graph.search.explains-and-keeps-exact` — **[GAP]** (#8479) each expanded match says why; an exact-original mode
  exists; embeddings suggest and never establish identity. *Test:* `test_search_explains_8479.py`.
- `graph.gloss.versioned-record-any-language` — **[PARTIAL]** (#8479) `predicate_verb_en` and the other `*_en` columns
  are English glosses; they become one gloss among many, each with language, producer and version. A translation is never
  evidence. *Test:* `test_gloss_records_8479.py`.
- `graph.biography.frames-as-data` — **[GAP]** (#8479) frame labels per type, role and language are data; fall back to
  the broader type, then quote the source. *Test:* `test_biography_frame_fallback_8479.py`.

Languages

- `graph.lang.any-language-no-list` — **[GAP]** (#8479; owner 2026-12-22) no code names or branches on a language, and
  no list or count of languages exists. *Test:* the guard of `graph.types.no-literal-vocabulary-in-code`.
- `graph.lang.unseen-language-works` — **[GAP]** (#8479) a fixture in a language absent from every seed and profile
  gives entities, statements, events and search, with only its quality tier marked unmeasured. *Test:* `test_unseen_language_8479.py`.
- `graph.lang.spelling-data-is-data` — **[GAP]** (#8479) abbreviations, titles and the old-spelling fold leave
  `knowledge/dedupe.py` for per-language data. *Test:* `test_dedupe_spelling_is_data_8479.py`.

Measurement and fixtures

- `graph.measure.cross-language-and-genre` — **[GAP]** (#8479) extends `kg.lang.matrix-scored` with false merges, missed
  events, role accuracy and evidence accuracy, per language, script, genre and task. *Test:* `test_matrix_cross_cells_8479.py`.
- `graph.fixtures.invented-samples` — **[GAP]** (#8479) fixtures are invented text, samples of the families that break
  things (left-to-right and right-to-left, scripts without spaces, inflected and clitic-heavy, unvocalised, historical
  spellings, mixed-language lines), never a supported list; kinds: letter, account book, register, notarial act, diary,
  oral-history transcript, inventory. *Test:* `test_generic_fixture_set_8479.py`.
- `graph.fixtures.outcomes` — **[GAP]** (#8479) outcome tests: one sale told in sources of several languages is one
  reviewed event with one account per source, right roles and the conflicting price kept (`test_outcome_sale_8479.py`);
  an inflected place name keeps its form and joins one place (`test_outcome_inflected_place_8479.py`); an unseen kind of
  act is searchable before typing, then typed, merged and undone with counts intact (`test_outcome_unseen_act_8479.py`);
  the others are the tests above.

## What the person sees

- **Where it opens:** a Kinds list in the project's settings (seed, accepted, proposed, apart); an event's card with its
  roles and accounts; the Same / Different / Cannot tell page; the search bar's expanded-match explanations.
- **Empty:** "No new kinds proposed from your sources yet."
- **Error:** a refused proposal or merge says why and changes nothing.
- **Acceptance:** a person sees a proposed kind with the quoted passages, accepts it, and every statement using those
  words shows it; a query by type id finds every language.

## Build order (one day each)

1. **Evidence first.** Spec lines: `graph.identity.spelling-never-joins`, `graph.statement.identical-entries-stay-separate`,
   and the fixtures `graph.fixtures.*`. Files: `workflows/tools/_entity_writer.py` (~1864-1871, ~1948-1961, ~2067-2079,
   ~2634-2664); tests above, written failing first.
2. **Type table.** `graph.types.one-record-table`, `.seed-is-data`, `.no-literal-vocabulary-in-code`. Files: `models/knowledge.py`,
   `knowledge/_common.py`, one route; `test_seed_loaded_as_data_8479.py`; the guard replaces the ceiling test.
3. **Events and roles.** `graph.event.*`, `graph.statement.modality-nests`, `graph.polarity.*`, `graph.untyped.*`. Files:
   `models/knowledge.py`, `_entity_writer.py`; `test_every_happening_has_an_event_8479.py`.
4. **Identity proposals.** `graph.identity.*`, `graph.ground.span-inside-a-word`. Files: `knowledge/dedupe.py`, the
   proposal route; `test_same_happening_proposal_8479.py`.
5. **Types proposed and decided.** `graph.types.model-may-propose-types` to `.reuse-bounds-growth`; `test_model_proposes_types_8479.py`.
6. **One representation.** `graph.search.*`, `graph.gloss.*`, `graph.biography.*` on events and roles; RDF export.
7. **Language data.** `graph.lang.*`, `graph.measure.*`; per-language spelling data out of `knowledge/dedupe.py`;
   `test_unseen_language_8479.py`.

## Open questions

None open: the owner's direction of 2026-12-22 and the manager's rulings settle the points above.
