# Knowledge graph — any language, any kind of document — Design Spec (#8479)

> Milestone: kg-generic
> Spec: kg/generic-knowledge-graph.md
> Manual: TBD — "Names, events and ties in every language": that the kinds of happening and tie a project uses are
> proposed from its own sources and accepted by a person, that the source's own words are kept and counted, how a
> translation sits beside the original, and how a search in one language finds the others.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-22**, from the owner's direction of that day: the
> knowledge graph must work across any number of languages and any kind of document; the cross-language pieces are
> specified generically, not tuned to one archive or genre; a fixed list of 30-50 verbs is fragile. A slice of
> `kg/ontological-layer.md`, `knowledge/kg-all-languages.md` and `kg/entities-things-and-places.md`; those own what
> they own, and this file links them and restates none of their lines.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built. Every non-[OK] line
> cites an issue.

## Intent

A project may hold letters, legal records, accounts and registers, in many languages, about the same people, places
and happenings. The graph must hold one entity per real referent and one event per happening, whatever the language
or kind of document that says so, and must let a person ask in any language. It must not do this with a word list
written for one archive. What is common across documents is a small core of kinds of happening; everything beyond it
grows from the project's own sources, is accepted by a person, and keeps the source's own words.

## Prior art

- **Wikidata** keeps a property for each kind of tie, in many languages, with the labels as data; **CIDOC-CRM** names
  a small core of event classes (acquisition, transfer of custody, beginning and end of existence, move, measurement)
  and lets an extension add more. Both are used here as export targets, never as the store's own enum.
- **Event-centred records** (the SEM model, the factoid model of prosopographies) hold one event with roles, and the
  statements that describe it point to it. Fichero already designed the same shape in `kg/reconstruct-the-record.md`
  and adopts it.
- **Multilingual sentence embeddings** put passages in different languages near one another by meaning; they are the
  reader's tool for matching and search, not a ruling on identity.

## What exists today (read at the land branch, 2026-12-22; found with `git grep`)

| Capability | Where | Against this spec |
|---|---|---|
| A statement keeps the source's verb, an English display gloss and an id from a hardcoded dict | `predicate_verb`, `predicate_verb_en`, `predicate_canonical` in `models/knowledge.py`; `CANONICAL_VERBS`, `canonical_verb` in `knowledge/_common.py` (about 50 ids; `tests/unit/models/test_kg_canonical_verbs.py` caps the variants at 120) | a code enum; section 1 makes it seed data |
| A statement keeps its language | `kg.lang.statement-keeps-its-language` [PARTIAL], `kg/kg-entities-and-statements.md` | built in part |
| A name keeps its language | `kg.lang.name-form-keeps-its-language` [PARTIAL]; `derived_aliases` in `models/knowledge.py` | forms exist; the source of each is not kept |
| Aggregation never crosses languages | `kg/kg-entities-and-statements.md` | stays, except by an accepted match (section 3) |
| A place can link to a gazetteer | `kg/entities-things-and-places-3-places-evidence-linked-data-rights.md` | used as an authority id in section 3 |
| One multilingual search model | the search index | section 6 adds the filter and the name expansion |
| No event record, no role on an object, no list of relation types, no counted source word | `kg/ontological-layer.md`, "What existed at the ruling" | sections 1 and 2 |

## The design

### 1. Vocabulary is data, not code

A **kind** is a record of the project: an id, a label in each language the project works in, a parent kind, the source
words that name it with their counts, and optional **mappings** to an outside vocabulary (a Wikidata property, a
CIDOC-CRM class). Three layers, one table:

- **The core** (shipped as seed data, changed only by a spec change): something begins or ends; something passes from
  one party to another (ownership, an office, money, goods, a message); a party's role or state changes; parties meet,
  act together or are in dispute; something moves; something is measured or counted; one thing stands in a tie to
  another.
- **The project's kinds**, each under a core kind, grown from its sources: a model reads the passages and proposes a
  kind and the source words that express it; a person accepts, merges two, renames or rejects; nothing is added
  without that.
- **The source's own words**, one row per distinct word or formula per language, with how many statements use it,
  kept as written (`ontology.sources.categories-in-their-own-words`). A word is linked to a kind only by a person
  (`ontology.sources.mapping-is-a-persons-link`).

A verb no accepted kind covers stays **unmapped** and is shown as such; it is never forced under the nearest kind.
`CANONICAL_VERBS` becomes the seed rows of the core's words, loaded as data, and `predicate_canonical` becomes a
reference to a kind id or empty.

*This changes the ruling of 2026-11-21 recorded in `kg/ontological-layer.md` ("a model does not propose classes,
types or higher-order structures"). The owner's direction of 2026-12-22 is the later one; the ontology spec's line is
edited in the step that builds this section, with a `Spec-change` trailer.*

### 2. Events and roles

Statements that describe one happening point to one **event record** (`record.event.groups-statements-and-keeps-contradiction`,
`kg/reconstruct-the-record.md`) of a kind from section 1. The event holds **roles**, each a party and a position in
the happening (`ontology.role.is-a-position-in-a-statement`), so the object of a statement has a role too
(`kg.statements.object-role`). When sources disagree (two dates, two amounts, two parties) the event keeps each value
with its source side by side; no value is chosen, averaged or dropped.

### 3. Matching across languages and sources

A proposal that two entities are one referent, or that two statements describe one event, is made from authority ids
(a gazetteer or authority-file id both carry), dates, places, the event's kind and the parties' roles, with a model
reading both passages for meaning (`etp.predict.meaning-is-never-predicted-from-spelling-alone`). Spelling alone is
never the reason. Each proposal shows its evidence (which id, which date, which sentence of each passage) and is
decided by a person; an undecided proposal changes no graph.

### 4. Name forms

An entity holds every form it is written in, each with its language, its script and the source it came from. A
keyword search for an entity searches all its forms, so a name typed in one spelling finds the passages written in
the others. A form is added by a person or accepted from a proposal; it is never rewritten.

### 5. Glosses

A gloss is a translation into the reader's language shown beside the source's own words, labelled with the model and
the date, made when asked and cached by passage, target language and model. It is never shown in place of the source,
never exported as the source, and never an input to matching (section 3) or to the kind a statement gets.

### 6. Search

One multilingual index holds passages, names and statements. A query in any language finds those in the others by
meaning, and by form for names (section 4). A language filter narrows results. Per-language keyword handling
(accents, stems, compounds) comes from the language's profile (`kg.lang.profile-resolved`,
`knowledge/kg-all-languages.md`), never from a branch on a language code in the search path.

### 7. Biography and publishing

A person's life reads as lines grouped by event; each line is in the source's words with its gloss beside it, and where
sources disagree the lines say so. A public version carries only lines a person accepted, and passes the living-person
rule (`people.privacy.living-date-holds-back-proposals`, `kg/people-and-lives.md`): a possibly living person is left
out unless a person says otherwise.

## Behaviors

Section 1 — vocabulary

- `kg.generic.vocabulary-is-data` — **[GAP]** (#8479; owner 2026-12-22) kinds, their labels, their parent and their
  mappings are rows of the project; the code holds no list of kinds beyond the shipped core seed. *Acceptance:* a
  project that adds a kind sees it in the picker and the filters with no code change; a test finds no kind name
  compared as a string literal outside the seed loader. *Test (to write):* `test_vocabulary_is_data_8479.py`.
- `kg.generic.core-is-small-and-universal` — **[GAP]** (#8479) the core has the seven kinds of section 1 and every
  seed verb belongs to one. *Acceptance:* the seed rows map every id of today's `CANONICAL_VERBS` to a core kind or
  list it as unmapped; no core kind is named for a genre. *Test (to write):* `test_core_kinds_cover_the_seed_8479.py`.
- `kg.generic.canonical-verbs-are-seed-data` — **[GAP]** (#8479) `CANONICAL_VERBS` is loaded as seed rows, not read as
  an enum; `predicate_canonical` holds a kind id or nothing. *Acceptance:* a statement whose verb matches no seed has
  an empty `predicate_canonical` and is shown unmapped, and no 120-variant cap applies. *Test (to write):* the same
  file as the previous line, and an update of `test_kg_canonical_verbs.py`.
- `kg.generic.kinds-are-proposed-from-the-sources` — **[GAP]** (#8479) a model reads passages and proposes kinds with
  the source words that express them; a person accepts, merges, renames or rejects; an unaccepted proposal is not a
  kind. *Acceptance:* a fixture of passages in five languages gives proposals whose source words are quoted; accepting
  one makes a kind under a core kind; rejecting one leaves no row. *Test (to write):* `test_kinds_are_proposed_not_added_8479.py`.
- `kg.generic.source-words-are-kept-and-counted` — **[GAP]** (#8479; `ontology.sources.categories-in-their-own-words`)
  each distinct source word or formula per language is a row with its count and its statements, never replaced by a
  label. *Acceptance:* two statements using one word give one row of count two; renaming the kind changes no word.
  *Test (to write):* `test_source_words_are_counted_8479.py`.
- `kg.generic.mappings-are-optional-and-for-export` — **[GAP]** (#8479) a kind may carry mappings to Wikidata
  properties and CIDOC-CRM classes; export uses them where present and omits them where not. *Acceptance:* an exported
  statement of a mapped kind carries the outside id; one of an unmapped kind carries none and no guess. *Test (to
  write):* `test_kind_mappings_in_export_8479.py`.
- `kg.generic.unmapped-stays-unmapped` — **[GAP]** (#8479) a verb with no accepted kind is shown "unmapped" and counted;
  no nearest-kind fallback exists. *Acceptance:* a fixture verb unlike every seed is unmapped after a full run. *Test
  (to write):* in `test_vocabulary_is_data_8479.py`.

Section 2 — events and roles

- `kg.generic.one-event-per-happening` — **[GAP]** (#8479; `record.event.groups-statements-and-keeps-contradiction`)
  statements describing one happening point to one event record of a kind. *Acceptance:* three statements in three
  languages about one fixture happening share one event; a different happening has its own. *Test (to write):*
  `test_one_event_per_happening_8479.py`.
- `kg.generic.roles-on-the-event` — **[GAP]** (#8479; `kg.statements.object-role`) an event holds roles, each a party
  and a position, and a statement's object may carry one. *Acceptance:* a transfer event has a giver, a receiver and a
  thing, each a role of its own. *Test (to write):* `test_event_roles_8479.py`.
- `kg.generic.contradiction-stays-on-the-event` — **[GAP]** (#8479) two sources giving two dates or two amounts for one
  event leave both on it, each with its source, and no summary line picks one. *Acceptance:* a fixture with two dates
  shows both and a count of two. *Test (to write):* `test_event_keeps_contradiction_8479.py`.

Section 3 — matching

- `kg.generic.match-uses-evidence-not-spelling` — **[GAP]** (#8479; `etp.predict.meaning-is-never-predicted-from-spelling-alone`)
  a proposal's evidence is drawn from authority ids, dates, places, event kinds, roles and a model's reading of both
  passages. *Acceptance:* two entities spelled alike with different dates and places are not proposed; two spelled
  differently, in different scripts, with the same authority id and date are. *Test (to write):* `test_match_evidence_8479.py`.
- `kg.generic.proposal-shows-evidence-and-waits` — **[GAP]** (#8479) every proposal lists its evidence and changes
  nothing until a person decides. *Acceptance:* the graph is unchanged after a run; accepting one merges, rejecting one
  is remembered and not proposed again. *Test (to write):* the same file as the previous line.
- `kg.generic.aggregation-crosses-languages-only-by-decision` — **[GAP]** (#8479) aggregation still never crosses
  languages on its own; an accepted match is what lets one entity or event carry statements of several languages.
  *Acceptance:* before acceptance counts are per language; after, one entity counts all. *Test (to write):* same file.

Section 4 — name forms

- `kg.generic.name-forms-with-language-script-source` — **[PARTIAL]** (#8479, #7162) each form carries language and
  script; its source is not yet kept. *Acceptance:* a form added from a register page names that page and its language.
  *Test (to write):* `test_name_form_has_source_8479.py`.
- `kg.generic.keyword-search-expands-to-forms` — **[GAP]** (#8479) a keyword search for an entity searches every form.
  *Acceptance:* a fixture entity written three ways is found by each in passages written in the other two ways. *Test
  (to write):* `test_search_expands_to_name_forms_8479.py`.

Section 5 — glosses

- `kg.generic.gloss-beside-never-instead` — **[PARTIAL]** (#8479, #7162; `kg.lang.translation-is-a-field-on-the-statement`)
  `predicate_verb_en` is an English gloss kept beside the verb; other target languages and the model-and-date label are
  not built. *Acceptance:* a gloss for a chosen language shows model and date and the source's words stay in place.
  *Test (to write):* `test_gloss_is_beside_the_source_8479.py`.
- `kg.generic.gloss-on-demand-and-cached` — **[GAP]** (#8479) a gloss is made when asked and reused for an equal
  passage, language and model. *Acceptance:* the second ask calls no model. *Test (to write):* same file.
- `kg.generic.gloss-never-used-for-matching` — **[GAP]** (#8479) no matching, kind or merge input reads a gloss.
  *Acceptance:* the match inputs of a fixture run are identical with the glosses deleted. *Test (to write):* same file.

Section 6 — search

- `kg.generic.one-multilingual-index` — **[PARTIAL]** (#8479) one multilingual model serves search; that names and
  statements share the one index is not established. *Acceptance:* a query in one language returns passages, names and
  statements written in another. *Test (to write):* `test_cross_language_search_8479.py`.
- `kg.generic.language-filter` — **[GAP]** (#8479) results can be filtered by language. *Acceptance:* a filter of one
  language returns none of another. *Test (to write):* same file.
- `kg.generic.keyword-handling-by-profile` — **[GAP]** (#8479; `kg.lang.profile-resolved`) accents, stems and compounds
  come from the language profile. *Acceptance:* a language added by profile alone is searched with its own handling;
  no language code is compared in the search path. *Test (to write):* same file.

Section 7 — biography and publishing

- `kg.generic.biography-lines-by-event` — **[GAP]** (#8479) a life's lines are grouped by event, each in the source's
  words with a gloss, disagreements shown. *Acceptance:* a fixture life with two sources for one event shows both lines
  under it. *Test (to write):* `test_biography_by_event_8479.py`.
- `kg.generic.public-version-accepted-only` — **[GAP]** (#8479; `people.privacy.living-date-holds-back-proposals`) a
  public version carries only accepted lines and omits a possibly living person unless a person says otherwise.
  *Acceptance:* an unaccepted line and a person born inside the cutoff are absent from the published output. *Test (to
  write):* `test_public_version_8479.py`.

Section 8 — the fixture set

- `kg.generic.fixture-set` — **[GAP]** (#8479) one fixture set of at least five languages and three kinds of document
  (a letter, a legal record, an account or register) about the same places, people and happenings, with no archive,
  place or genre name in any behaviour of this file. *Acceptance:* the set loads; a key file names, per document, its
  language, kind and the referents and happenings it mentions, and the tests read it. *Test (to write):*
  `test_generic_fixture_set_8479.py`.
- `kg.generic.outcome-one-entity-per-referent` — **[GAP]** (#8479) after a run and the accepted proposals of the key,
  each real referent is one entity with all its forms. *Test (to write):* `test_outcome_entities_8479.py`.
- `kg.generic.outcome-one-event-per-happening` — **[GAP]** (#8479) each happening of the key is one event with its
  roles and kept contradictions. *Test (to write):* `test_outcome_events_8479.py`.
- `kg.generic.outcome-any-language-search` — **[GAP]** (#8479) every key query in each language finds the key's
  passages, names and statements in the other languages. *Test (to write):* `test_outcome_search_8479.py`.
- `kg.generic.outcome-no-type-outside-the-core-unless-accepted` — **[GAP]** (#8479) after a run, every kind in use is a
  core kind or one a person accepted; none appears from a proposal alone. *Test (to write):* `test_outcome_kinds_8479.py`.

## What the person sees

- **Where it opens:** a "Kinds" list in the project's settings (core kinds fixed, project kinds editable, proposals
  waiting); an entity's and an event's cards; the search bar's language filter; a gloss chip beside a statement.
- **Empty:** no proposals: "No new kinds proposed from your sources yet."
- **Loading:** a gloss shows "Translating…" beside the source's words, never over them.
- **Error:** a gloss or proposal that fails says so and leaves the source's words and the graph untouched.
- **Acceptance:** a person sees a proposed kind with the quoted words, accepts it, and every statement using those
  words shows the kind; a query in one language finds a passage written in another.

## Surface

Each behaviour above that has an engine route is made from it (the command line, MCP and AppleScript are generated,
never hand-written): kinds list, accept, merge, rename and reject; event read; gloss on demand; search with `--language`.

## Build order

1. The kind table, the core seed and `CANONICAL_VERBS` loaded as seed rows (section 1 lines).
2. The event record and roles (section 2), after `record.event.*` in `kg/reconstruct-the-record.md`.
3. Proposals of kinds from sources and of matches, with evidence (sections 1 and 3).
4. Name-form source, gloss labels, search expansion and filter (sections 4 to 6).
5. Biography and publishing (section 7); the fixture set and outcome tests (section 8) are written first, as failing
   tests, and gate every step above.

## Open questions (for the owner; nothing below is ruled)

1. The ontology spec of 2026-11-21 says a model does not propose classes; section 1 reverses that for kinds of
   happening and tie. Confirm the reversal covers those kinds only, and that entity kinds (person, place, thing) stay closed.
2. Is a kind's parent always a core kind, or may a project kind sit under another project kind?
