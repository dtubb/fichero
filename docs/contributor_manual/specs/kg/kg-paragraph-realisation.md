# KG Paragraph Realisation — how a name's statements become a paragraph a person can read — Design Spec (#4750, #4832)

> Milestone: kg-readable-representation
> Manual: TBD — the knowledge-graph part of the user manual needs one section, "Reading a name's
> paragraph": what the paragraph says and does not say, how a date, a place and a doubt read,
> why a sentence is never edited as prose, and how a click reaches the statement and its page.
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-11-21), written from a review of the
> graph-to-text literature, a reading of the engine's renderer, and a measured run of that
> renderer and of a scratch prototype on a synthetic evaluation set (figures in "Measured").
> This spec owns ONE thing: the engine's pipeline from a name's statements to a paragraph, stage
> by stage, with its output shape, its rules for dates, places and doubt, its evaluation set and
> its build order. It is the buildable companion of `kg-readable-representation.md`, which keeps
> the four rulings of 2026-09-18, the three of 2026-09-12, the claim editor, the source reveal
> and the Reader pane, and it never restates them. Confidence, basis and bands are
> `kg-confidence-and-provenance.md`; how a date and a place look on other surfaces is
> `kg-rendering.md`; the statements themselves are `kg-entities-and-statements.md`.
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired ·
> **[GAP]** intended, never built · **[BROKEN]** code contradicts the line.
> `→ #N` names the issue filed for the line from this review (listed at the end); the plain
> number beside it is the older open issue that also tracks it.

## Intent (the design)

A name's paragraph is a rendering of the statements held about it, and of nothing else. A
researcher reading it should be able to tell, for every clause: which statement it states,
when and where at the precision the source gave, how many sources say so, whether a person has
checked it, and whether two sources disagree. Every clause opens its statement and its page.

The paragraph is written by rules and tables, never by a language model. The reason is
measured in the literature and is not a matter of taste: a rule realiser cannot say what is
not in its input, so every word can be traced; a model writes more fluently and cannot give
that guarantee (see "Prior art"). Fluency is earned the way the older systems earned it: by
ordering, by joining what belongs together, by not repeating the name, and by saying dates and
places as a person would.

The rulings kept, from `kg-readable-representation.md`: the unit of editing is the statement,
never the prose; sentences are re-centred on the page's name through a per-verb inverse
phrasing, and a verb with no inverse keeps its true subject; the paragraph lives in the Reader;
each sentence is in its source's language; ordering is by time unless the reader chooses by
source; doubt reads as words and as how many sources agree, never as a bare number.

Changed by the owner's direction of 2026-11-28 (#7162): "each sentence is in its source's
language" now describes the paragraph in the original, which stays the record. A project or
collection with a translation language gets a second paragraph in that language, realised from
the translations stored on the statements and shown with the first (section I).

## Measured (2026-11-21, a synthetic evaluation set, no archive data)

One invented person with 21 statements, shaped like the engine's rows: day, month, year, span,
"about" and "on or after" dates; places on the statement and inside the object; the person as
object of four statements; one statement from two sources; two sources that disagree; one
statement a person rejected; one only mentioning the person; one tentative; one with no
language; Spanish and English. The engine's `render_entry` and a scratch prototype of this
spec were run on it. The app's own loop (`EntityDigestContent.biographySentences`) prints
subject, verb and object per statement and adds nothing `render_entry` lacks.

| Measure | `render_entry` today | Prototype, no gender known | Prototype, gender known |
|---|---|---|---|
| Sentences / words | 18 / 140 | 15 / 178 | 15 / 174 |
| Statements a person rejected, stated as fact (of 1) | 1 | 0 | 0 |
| Mention-only statements inside the paragraph (of 1) | 1 | 0 | 0 |
| Dated statements whose date is stated (of 18) | 0 | 18 | 18 |
| Places not already in the object, stated (of 6) | 0 | 5 (the sixth shares its sentence's place) | 5 |
| Statements needing a doubt, dispute or inferred mark that carry one (of 5) | 0 | 5 | 5 |
| Person as object, made the subject (of 4) | 0 | 1 | 3 |
| False subjects | 0 | 0 | 0 |
| Statements whose own words sit in a clause naming only that statement (of 19) | 16 | 19 | 19 |
| Letters and digits traced to a statement field, a name or a table entry | not recorded | 820 of 820 | 795 of 795 |
| Full canonical name printed | 17 times | 2 | 2 |
| The same sentence printed twice | 1 | 0 | 0 |
| Doubled or uncontracted prepositions ("at at", "de el") | 2 | 0 | 0 |

What the renderer does today, checked in the code:

- It never reads a date except to sort (`_entry_sort_key`,
  `fichero-server/src/fichero_server/knowledge/readable.py`), never reads `time_precision`,
  `date_values[].circa`, `open_start`, `open_end` or `basis`, and never prints a place:
  `_render_group_sentence` joins subject, verb and objects only. The place glue lives in
  `render_aggregation`, which the entry path does not call.
- It reads neither `curation_state` nor `epistemic_status` nor `merged_into_id`, so a rejected
  statement is printed as fact; it reads no confidence, basis, support count or `contradicts`
  link, so two sources that disagree print the same sentence twice.
- It prints the statement's stored subject in full in every sentence; `referring_expression`
  exists and nothing calls it.
- The doubled-preposition fix (#5008) is in `render_aggregation` only, so the entry path still
  prints "arrived at at"; no Spanish contraction is made ("fue testigo de el testamento").
- A merged sentence lists objects and drops each one's date and place, and its claim ids are
  per sentence, so a click cannot tell which object belongs to which statement.

## Prior art (what we adopt)

- **The pipeline.** Reiter and Dale, [Building applied natural language generation
  systems](https://doi.org/10.1017/S1351324997001502) (Natural Language Engineering, 1997):
  content determination, document structuring, aggregation, lexicalisation, referring
  expressions, realisation. Castro Ferreira and others,
  [a comparison between pipeline and end-to-end architectures](https://aclanthology.org/D19-1052/)
  (EMNLP-IJCNLP 2019), found the explicit stages gave better text than end-to-end models and
  generalised better to unseen inputs. Moryossef, Goldberg and Dagan,
  [Step-by-Step](https://aclanthology.org/N19-1236/) (NAACL 2019), and Puduppully and Lapata,
  [macro planning](https://aclanthology.org/2021.tacl-1.31/) (TACL 2021), make the same case
  for a symbolic plan in front of any realiser. Adopted: a plan (ordered units, each naming its
  statements) is a separate, testable value before any words exist.
- **Why not a model.** Wiseman, Shieber and Rush,
  [Challenges in data-to-document generation](https://aclanthology.org/D17-1239/) (EMNLP 2017),
  showed neural generators fluent and unfaithful. On WebNLG-style triples, Kasner and Dušek,
  [Beyond traditional benchmarks](https://aclanthology.org/2024.acl-long.651/) (ACL 2024),
  report that more than 80 per cent of the outputs of open models (Llama 2, Mistral, Zephyr)
  held at least one semantic error. The checks built to catch this (PARENT,
  [Dhingra and others 2019](https://aclanthology.org/P19-1483/); entailment,
  [Dušek and Kasner 2020](https://aclanthology.org/2020.inlg-1.19/); question answering,
  [Rebuffel and others 2021](https://aclanthology.org/2021.emnlp-main.633/)) are themselves
  models and themselves err. A realiser that fills slots from the data needs none of them:
  its faithfulness is a property a unit test can assert. Adopted: rules and tables; the
  faithfulness check is an exact one (`kg.para.every-character-has-an-origin`).
- **Templates per predicate.** The WebNLG tasks
  ([Gardent and others 2017](https://aclanthology.org/P17-1017/)) have a closed set of
  predicates, and Kasner and Dušek,
  [Neural pipeline for zero-shot data-to-text generation](https://aclanthology.org/2022.acl-long.271/)
  (ACL 2022), write one template per predicate and leave only ordering, joining and smoothing
  to a model. Fichero's verbs are the source's own words and are open; so the claim's verb is
  kept as written, and a table entry exists only where a verb is inverted.
- **Referring to the same person.** Dale and Reiter,
  [the Gricean maxims in referring expressions](https://arxiv.org/abs/cmp-lg/9504020)
  (Cognitive Science, 1995), and Grosz, Joshi and Weinstein,
  [Centering](https://aclanthology.org/J95-2003/) (Computational Linguistics, 1995): name in
  full once, shorter while the person stays the centre, in full again after another person has
  been the subject. Adopted, with the rule that a short form must be one the sources attest.
- **How historians write an assertion.** Bradley and Short, "Texts into databases: the evolving
  field of new-style prosopography" (Literary and Linguistic Computing 20, 2005), and Pasin and
  Bradley, [Factoid-based prosopography and computer ontologies](https://doi.org/10.1093/llc/fqt037)
  (Digital Scholarship in the Humanities, 2015): the record is what a source says, not what is
  so. [CIDOC CRM](https://cidoc-crm.org) (ISO 21127) holds the same as events with actors, a
  time-span and a place. Adopted: doubt is said as attribution ("one source only", "according
  to one source … according to another"), not as a probability word laid over a fact.
- **Dates.** The [Extended Date/Time Format](https://www.loc.gov/standards/datetime/)
  (ISO 8601-2:2019) names the levels a date is known at: day, month, year, approximate,
  uncertain, open interval. Adopted as the levels a date is read at (table below).
- **Many languages, later.** Grammatical Framework (Ranta,
  [2004](https://doi.org/10.1017/S0956796803004738)) and Abstract Wikipedia (Vrandečić,
  [Building a multilingual Wikipedia](https://doi.org/10.1145/3425778), CACM 2021) realise one
  language-neutral structure in many languages with agreement done by grammar. Dannélls and
  others, [Multilingual access to cultural heritage content](https://aclanthology.org/W13-2715/)
  (LaTeCH 2013), did it for museum records. Adopted now: the plan is language-neutral, so a
  grammar can replace a table later without touching the stages before it. Not adopted now: a
  grammar. The paragraph in the translation language (section I, #7162) uses the same plan and
  the target's table, not a grammar.

## Words

- **Statement**: a `KnowledgeClaim` row. **Page name**: the entity the paragraph is about.
- **Role**: what the page name is in a statement: `subject` (its `subject_entity_id`),
  `object` (one of its names is a whole word of the object), else `mention`.
- **Unit**: one thing to say: one statement, or several that say the same thing.
- **Clause**: the stretch of a sentence that states one unit. **Segment**: a run of characters
  in a clause with one origin: a statement's field, a name, or a table entry.
- **Table**: a language's data: joining words, date patterns, doubt words, prepositions,
  contractions, inverse frames. Adding a language is adding a table.
- **Frame**: a table entry that states a verb from its object's side, with a slot for the
  agent and, where the verb takes one, a slot for what is left of the object.

## The pipeline

Seven stages, each a pure function with its own tests. The first five produce the **plan** and
no words; only the last two read a language's table.

| Stage | Takes | Gives | Today |
|---|---|---|---|
| 1 Select | the name, its statements | statements to say, each with its role; the mention list | role built; no filter |
| 2 Unite | selected statements, `contradicts` links | units: same statement from several sources; one passage's two halves; a dispute | built |
| 3 Order | units | units by time (or by source), undated last | built by time only |
| 4 Group | ordered units | sentences: a run of one verb joins; everything else stands alone | merges across the whole list |
| 5 Qualify | each unit | its date, place, state, doubt as values, with their basis | not built |
| 6 Word | the plan, the table | clauses: the name or its short form, the verb or its frame, the object, the qualifiers | subject + verb + object |
| 7 Trace | clauses | the paragraph, sentences, clauses and segments with offsets and origins | per sentence only |

### The output

`GET /api/kg/entities/{id}/readable` keeps its fields and gains the ones in bold.

- `paragraph`, `sentences[]`: `text`, `start`, `end`, `language`, `claim_ids`, `role`, `revoiced`.
- **`sentences[].clauses[]`**: `start`, `end` (into the paragraph), `claim_ids`, `role`,
  `revoiced`, `state` (`proposed`, `reviewed`), `doubt` (`none`, `one_source_unsure`,
  `disputed`), `sources` (a count of distinct documents), `date` (`text`, `level`, `basis`,
  `as_written`) and `place` (`text`, `entity_id`, `basis`), each null when absent.
- **`sentences[].segments[]`**: `start`, `end`, `origin`, `claim_ids`. An origin is one of
  `claim:<id>:<field>`, `entity:<id>`, `table:<language>:<key>`, `punctuation`.
- **`also_mentioned_in[]`**: `claim_id`, `text`, `document_id`, for the mention list.
- **`ordering`** (a query value, `time` or `source`), echoed in the answer.
- **`translation`** (#7162): null when the scope has no translation language; otherwise `target`,
  `paragraph` and `sentences[]` of the same shape, each clause with `translation_state`
  (`machine`, `corrected`, `stale`, `none`). A segment origin there is one of
  `claim:<id>:translation:<target>:<field>`, `claim:<id>:<field>` (an untranslated part),
  `entity:<id>`, `table:<language>:<key>`, `punctuation`.

## Behaviors

Each line's test is named and is to be written red, from the line's words, before the change.
They go in `test_paragraph_*.py` files beside
`fichero-server/tests/unit/knowledge/test_readable_representation.py`.

### A. What is said

- `kg.para.rejected-never-stated` — **[OK]** (#4647, → #6835) a statement a person rejected
  (`curation_state` or `epistemic_status` is `rejected`) or that was merged into another
  (`merged_into_id`) is in no sentence and no list. Before this, `render_entry` read none of the
  three and printed the rejected statement of the evaluation set as fact. Tests:
  `test_a_rejected_or_merged_statement_is_never_stated` (through the route) and
  `test_a_statement_is_withdrawn_when_rejected_or_merged` in
  `fichero-server/tests/unit/knowledge/test_paragraph_selection.py`.
- `kg.para.mentions-are-a-list` — **[OK]** (#4647, → #6835) a statement in which the page
  name is neither subject nor object is not in the paragraph; it is in `also_mentioned_in`
  (`claim_id`, `text`, `document_id`), in the paragraph's order. Test:
  `test_a_mention_is_listed_not_narrated` in
  `fichero-server/tests/unit/knowledge/test_paragraph_selection.py`.
- `kg.para.proposed-is-marked` — **[OK]** (#4750, → #6836) each clause says whether a person
  has reviewed its statement: `state` is `reviewed` when every statement of the clause is
  curated or confirmed, else `proposed`. The app draws the one mark `kg-rendering.md` names;
  the paragraph's words do not change. Test: `test_a_clause_says_proposed_or_reviewed` in
  `fichero-server/tests/unit/knowledge/test_paragraph_trace.py`.
- `kg.para.every-statement-is-said-once` — **[OK]** (#4750, → #6836) every selected
  statement's id is in exactly one clause, and no clause is without one. Built: every sentence
  carries its ids
  (`fichero-server/tests/unit/knowledge/test_readable_representation.py::test_render_entry_every_sentence_carries_its_claim_id`).
  Built: clauses. Test: `test_every_selected_statement_is_in_exactly_one_clause` in
  `fichero-server/tests/unit/knowledge/test_paragraph_trace.py`.

### B. Every clause keeps its statement

- `kg.para.clause-carries-claim-ids` — **[OK]** (#4841, → #6836) a sentence that states more
  than one unit has one clause per unit, each with its own offsets and its own statement ids, so
  a click on "the sale of a farm" in a joined sentence opens that statement and no other. A
  word that joins clauses (a conjunction, a shared date) belongs to the sentence and names
  every statement it joins. Tests: `test_a_joined_sentence_has_one_clause_per_unit` in
  `fichero-server/tests/unit/knowledge/test_paragraph_trace.py` and
  `test_the_route_returns_clauses_and_segments_that_slice_the_paragraph` in `fichero-server/tests/unit/api/test_routes_kg_paragraph_clauses.py`.
- `kg.para.every-character-has-an-origin` — **[PARTIAL]** (#4841, → #6836) every letter and digit
  of the paragraph lies in a segment whose origin is a field of one of the clause's own
  statements, a name of an entity one of them links, or an entry of the sentence language's
  table; `paragraph[start:end]` of a `claim:` segment is a substring of that field as stored,
  but for the first letter's case and a contraction the table lists. This is the exact form of
  `kg.read.vocabulary-closure`. Built: segments name a claim field, a table word or punctuation. Not built: an entity name as an
  origin, the first-letter case and contraction exceptions. Test: `test_every_character_traces_to_its_origin` in
  `fichero-server/tests/unit/knowledge/test_paragraph_trace.py`.
- `kg.para.deterministic` — **[OK]** (#4652, → #6836) the same statements give the same
  bytes whatever order the store returns them in, and no model is called. Built: a full sort
  key and a pure function
  (`fichero-server/tests/unit/knowledge/test_readable_representation.py::test_render_entry_ordering_is_stable_across_repeated_calls`).
  Built: a test that shuffles the input and one that fails if the network is opened. Tests:
  `test_shuffled_input_gives_the_same_paragraph`, `test_no_model_is_called` in `fichero-server/tests/unit/knowledge/test_paragraph_trace.py`.
- `kg.para.edit-re-renders-the-clause` — **[GAP]** (#4833, → #6836) correcting a statement
  changes the text of its clause and of no clause that does not share a sentence with it; the
  editor is given the statement, never the sentence's text, and nothing accepts edited prose.
  Test (to write): `test_patching_one_statement_changes_only_its_sentence`.

### C. When

A date is read from the statement's point in time (`time_start`, `time_end`,
`time_precision`), else from its first date value (`date_values`), and is said at the level
held, never finer. A statement with no stored level is said to the year.

| Level held | Spanish | English |
|---|---|---|
| day | el 14 de marzo de 1702 | on 14 March 1702 |
| month | en junio de 1731 | in June 1731 |
| year | en 1733 | in 1733 |
| a span of years | de 1746 a 1749 | from 1746 to 1749 |
| about (`circa`) | hacia 1738 | about 1738 |
| on or after (`open_end`) | en 1751 o después | in or after 1751 |
| on or before (`open_start`) | en 1751 o antes | in or before 1751 |
| worked out, not read (`basis` inferred) | the date, then "(fecha inferida)" | the date, then "(date inferred)" |
| none | under "Sin fecha conocida:" at the end | under "Undated:" at the end |

- `kg.para.date-at-stored-level` — **[PARTIAL]** (#6773, → #6837) every dated statement's clause
  states its date in the sentence's language at the level held: a year-level statement stored
  as 1 January never reads as a day; a month never gains a day. The sentence says the date
  normalised at that level; the form written on the page is kept in `date.as_written` and the
  app shows it on hover (owner ruling 2026-11-21, G3). Today no sentence has a date
  (0 of 18). Test (to write): `test_each_level_reads_as_its_row_of_the_table`.
  Built: on the entry path for a language with a table that holds `dates`, the clause says the date at its level. Test:
  `fichero-server/tests/unit/knowledge/test_paragraph_dates.py::test_each_level_reads_as_its_row_of_the_table`.
  Not built: the app's hover showing `date.as_written`.
- `kg.para.date-bound-and-about` — **[OK]** (#6773, → #6837) a bound and an approximate date
  read as the table's rows, and a date whose basis is `inferred` is followed by the table's
  "inferred" words; a bound is never said as a date. Test (to write):
  `test_a_bound_and_an_about_date_never_read_as_exact`.
  Built: the bound and about rows and the inferred words. Test:
  `fichero-server/tests/unit/knowledge/test_paragraph_dates.py::test_a_bound_and_an_about_date_never_read_as_exact`.
- `kg.para.date-leads-the-sentence` — **[OK]** (#4648, → #6837) a sentence of one unit opens
  with its date, so the paragraph reads as a chronology and consecutive sentences do not open
  with the name; in a joined sentence each object's date follows it in brackets.
  Test (to write): `test_a_single_unit_sentence_opens_with_its_date`.
  Built: a one-unit sentence opens with its date; a joined sentence follows each object with its date. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_dates.py::test_a_single_unit_sentence_opens_with_its_date`,
  `test_a_joined_sentence_follows_each_object_with_its_own_date`.
- `kg.para.order-by-time` — **[PARTIAL]** (#4648, → #6837) units are ordered by the earliest
  bound of their date, then source document, then position in it, then id; undated units come
  last under the table's "undated" words; `ordering=source` orders by document, page and
  offset. Sentences in Spanish and in English share this one chronology; there is no block per
  language (owner ruling 2026-11-21, G5). Built: order by date
  (`fichero-server/tests/unit/knowledge/test_readable_representation.py::test_render_entry_orders_by_date_then_created_at_then_id`).
  Not built: the undated lead-in, the query value, the by-source order on the route.
  Test (to write): `test_undated_units_come_last_under_their_own_words`.
  Built: the undated lead-in, said once before the first undated sentence that follows a dated one
  (`fichero-server/tests/unit/knowledge/test_paragraph_dates.py::test_undated_units_come_last_under_their_own_words`).
  Not built: the query value, the by-source order on the route, the tie-break by source document and position.

### D. Where

- `kg.para.place-stated-once` — **[OK]** (#6773, → #6838) a statement's place
  (`claim_location`, else its first place value's label) is said in its clause unless the
  object already says it; a place that qualifies several clauses of one sentence is said once
  and its segment names every statement it qualifies. Today no place is said unless the object
  holds it (0 of 6). The prototype named only some of the statements on a shared place, which
  is why this line says "every". Test (to write): `test_a_place_is_said_once_and_names_all_it_qualifies`.
  Built: on the entry path for a language with a table that holds `places`, a clause says its place after its object unless the object holds it; a merged sentence says a place every statement has once at the end, its segment naming every statement; when the statements' places differ, each object is followed by its own. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_places.py::test_a_place_is_said_once_and_names_all_it_qualifies`, `test_a_place_not_every_statement_shares_follows_its_own_object`, `test_two_places_each_follow_their_own_object`.
- `kg.para.place-says-its-basis` — **[OK]** (#6773, → #6838) a place read in the statement's
  own sentence is said plainly; a place that is only where the document was drawn up
  (`basis` source-anchored) is said as the document's place, in the table's words, never as
  where the event happened; an inferred place carries the table's "inferred" words; a place
  given relative to another is said as written. Test (to write):
  `test_a_documents_place_is_not_said_as_the_events_place`.
  Built: the document's place, the inferred words and the relative place as written. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_places.py::test_a_documents_place_is_not_said_as_the_events_place`, `test_a_place_given_relative_to_another_is_said_as_written`.
- `kg.para.place-links-its-name` — **[PARTIAL]** (#6773, → #6838) when the place is a known name,
  `place.entity_id` holds it so the app can open that name. Test (to write):
  `test_a_known_place_carries_its_entity_id`.
  Built: `place.entity_id` is the one entity whose canonical name is the place's label, else null; an entry's places are looked up in one query. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_places.py::test_a_known_place_carries_its_entity_id`, `test_every_place_of_an_entry_is_looked_up_in_one_call`, `test_a_real_entry_links_one_known_place_and_not_a_shared_name`.
  Not built: the app's link; the app does not open a place from `place.entity_id`.

### E. How sure

Doubt is decided in this order, and the first rule that fits is the only one used.

| # | When | The clause | `doubt` |
|---|---|---|---|
| 1 | a person rejected it | not said | |
| 2 | a person curated or confirmed it | said plainly | `none` |
| 3 | a `contradicts` link joins it to another selected statement | both said in one sentence, each attributed | `disputed` |
| 4 | two or more documents say it | said plainly, then "(dos fuentes)" / "(two sources)" | `none` |
| 5 | one document, and it is tentative or its measured band is low | ", al parecer," / ", apparently," and "(una sola fuente)" / "(one source only)" | `one_source_unsure` |
| 6 | anything else | said plainly | `none` |

> **Note, 2026-12-15 (the umbrella, `kg/entities-things-and-places.md`, `etp.para.attributed-by-default-and-on-confirmation`;
> #7822).** "Said plainly" in rows 2, 4 and 6 means *said without a hedge*. It does not mean said without its
> source: every clause is attributed to its source, and to its speaker where it has one, unless the project
> lists its kind of statement as plain record. A person's confirmation removes the hedge and the mark
> "proposed", never the attribution. No behaviour line below changes; the umbrella's Step 11.22 builds it.

- `kg.para.doubt-is-attribution` — **[OK]** (#4751, → #6839) rule 5: a single-source statement
  that is tentative, or whose confidence has the source `measured` and falls in the engine's
  low band, is never said as plain fact; it takes the table's hedge and its one-source words.
  Test (in `test_paragraph_doubt.py`): `test_a_single_unsure_statement_is_hedged_and_attributed`.
  Built: the low band is below 0.4, the low edge of `ConfidenceBand.band(for:)` (the engine has no
  band of its own); the hedge follows the subject (or closes a statement said as its stored text)
  and the one-source words follow the object; in a merged group an unsure object is a sentence of
  its own. Tests: `fichero-server/tests/unit/knowledge/test_paragraph_doubt.py::test_a_single_unsure_statement_is_hedged_and_attributed`,
  `test_an_unsure_object_is_not_joined_into_a_plain_sentence`, `test_a_hedge_is_served_by_the_route`.
- `kg.para.no-figure-no-hedge` — **[OK]** (#4751, → #6839) a confidence that was not measured
  (no source, or `default`) changes no word: the stored 0.5 a statement is born with is not a
  doubt (`kg.confidence.no-made-up-figure`). No number is ever printed. Test (in `test_paragraph_doubt.py`):
  `test_an_unmeasured_figure_changes_no_word`.
  Built: a confidence whose source is anything but `measured` is not read. Test:
  `fichero-server/tests/unit/knowledge/test_paragraph_doubt.py::test_an_unmeasured_figure_changes_no_word`.
- `kg.para.sources-are-counted-in-words` — **[OK]** (#4751, → #6839) rule 4: the count is of
  distinct source documents, in words from the table up to twelve, and `sources` holds the
  number. Test (in `test_paragraph_doubt.py`): `test_two_documents_read_as_two_sources`.
  Built: the count follows the object in the table's `sources` words, in digits past twelve; in a
  joined sentence each object counts its own documents. Test:
  `fichero-server/tests/unit/knowledge/test_paragraph_doubt.py::test_two_documents_read_as_two_sources`.
- `kg.para.dispute-states-both` — **[OK]** (#4751, → #6839) rule 3: two statements joined by
  a `contradicts` link are one sentence that says what they share once and what differs twice,
  each with the table's attribution, in source order ("… el 14 de marzo de 1702 según una
  fuente y en 1704 según otra"); neither is dropped or preferred. Only a stored link makes a
  dispute; the renderer never infers one. Test (in `test_paragraph_doubt.py`):
  `test_a_dispute_is_one_sentence_with_both_readings`.
  Built: the pieces both readings open with (subject, verb, object, place, date, in that order)
  are said once and the rest of each follows with the table's attribution; each statement is its
  own clause with `doubt` `disputed`; a statement a person decided, or two in a language with no
  doubt words, makes no dispute. Tests: `fichero-server/tests/unit/knowledge/test_paragraph_doubt.py::test_a_dispute_is_one_sentence_with_both_readings`,
  `test_a_confirmed_statement_in_a_dispute_is_said_plainly`, `test_a_dispute_is_served_by_the_route`.
- `kg.para.attributed-to-its-source` — **[PARTIAL]** (#7822 points 1, 2 and 6; `etp.para.attributed-by-default-and-on-confirmation`,
  `ontology.agency.recorded-as-stated-never-asserted`) a sentence is opened with the table's "según {source}," /
  "according to {source}," when a statement of it names its source or speaker (`claim_speaker`, `speaker_name`, else the
  label of the first asserter, reporter or source-document step of its attribution chain), is reported by a source (a
  reporter step), or has an agent that is not a person (its subject entity's kind is neither `person` nor `other`);
  with no name the table's generic "una fuente" / "a source" stands. A person's confirmation changes none of it.
  A group holding one such statement is attributed whole, never asserted. Built: the sentence opening, in a language with
  doubt words; its words are `table:<language>:according` and its source is a `claim:<id>:<field>` segment. Not built: a
  per-clause attribution in a joined sentence, a source's label from the document record (Step 11.12 of the umbrella),
  the project's list of plain-record kinds, a "belief" or "miracle" modality as its own value (the reported step stands
  for it), the hearsay and denial wording. Tests in `fichero-server/tests/unit/knowledge/test_paragraph_attributes_by_default.py`:
  `test_what_an_image_is_said_to_do_is_attributed_to_its_source_never_asserted`,
  `test_the_same_statement_of_a_person_is_said_plainly_and_a_confirmation_never_removes_the_attribution`,
  `test_a_statement_the_source_reports_is_attributed_whoever_the_agent_is`,
  `test_a_sentence_can_name_its_source_and_its_speaker`,
  `test_an_undated_attributed_sentence_keeps_its_attribution_after_the_undated_words`.
- `kg.para.dispute-names-its-sources` — **[PARTIAL]** (#7822 point 10) in a dispute each reading is attributed to its
  statement's own source in short form where it names one ("… según el libro de bautismos y Nóvita según el censo"),
  else with the table's "según una fuente" / "según otra". Only a stored `contradicts` link makes a dispute, so two
  birthplaces or two birth years are shown as disagreeing once the link is stored; nothing infers it. Not built: a link
  written for statements that cannot both hold (a one-valued verb such as a birth). Tests in the same file:
  `test_two_birthplaces_that_disagree_each_name_their_source`,
  `test_two_birth_years_that_disagree_say_so_in_english`,
  `test_a_disputed_statement_of_a_non_person_agent_is_not_attributed_twice`.
- `kg.para.person-decision-is-plain` — **[OK]** (#4751, → #6839) rule 2 outranks 3 to 5: a
  statement a person confirmed carries no hedge whatever its figure. Test (in `test_paragraph_doubt.py`):
  `test_a_confirmed_statement_is_never_hedged`.
  Built: a statement curated, or with `epistemic_status` confirmed, takes no hedge and no count.
  Tests: `fichero-server/tests/unit/knowledge/test_paragraph_doubt.py::test_a_confirmed_statement_is_never_hedged`,
  `test_a_confirmed_statement_in_a_dispute_is_said_plainly`.

### F. Fewer, better sentences

- `kg.para.same-statement-one-clause` — **[OK]** (#3808, → #6840) statements with the same
  subject entity, verb, object, date and language are one unit and one clause naming all of
  them. Built: identical objects are listed once and every id kept
  (`fichero-server/tests/unit/knowledge/test_readable_representation.py::test_render_entry_merge_keeps_every_source_claim_id_in_order`).
  Test (in `test_paragraph_units.py`): `test_same_statement_different_date_is_two_units`.
  Built: the date as the language's table says it is in the key, so the same object with two
  dates is two clauses, each with its own date, and the same object and date from two documents
  is one clause naming both; a unit unsure on one source is a sentence of its own. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_units.py::test_an_unsure_statement_of_another_date_is_said_apart_from_the_plain_one`,
  `test_two_dates_of_one_statement_are_two_clauses_on_the_route`.
- `kg.para.one-passage-one-sentence` — **[OK]** (#3808, → #6840) two statements with the same
  subject entity and verb that rest on the SAME stretch of one page (the same character
  range), one with a plain object and one whose object opens with a preposition, are said as
  one clause pair, the plain object first, with no conjunction between them ("vendió una casa
  a …"). Anything less than the same stretch stays two sentences, as ruled for #4836. This
  narrows that ruling: the two halves of one act from the same passage may share one sentence
  (owner ruling 2026-11-21, G2). Test (in `test_paragraph_units.py`):
  `test_two_halves_of_one_passage_are_one_sentence_and_never_coordinated`.
  Built: exactly two statements with the same subject entity, verb, language, document, page
  label and character range, one object plain and one prepositional, said with the same date,
  place and doubt, are one sentence of two clauses; three statements on one stretch, or two
  that differ in date, place or doubt, stay as they were. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_units.py::test_anything_less_than_the_same_stretch_stays_two_sentences`,
  `test_two_halves_of_one_passage_are_one_sentence_on_the_route`.
- `kg.para.inverse-pair-is-one-fact` — **[OK]** (#9155) a relation and its inverse stated from the
  other side (`child_of` / `parent_of`, `descendant_of` / `ancestor_of`, a symmetric `sibling_of`
  or `married_to`), with the same dates, are one fact in the readable paragraph: one sentence that
  cites every claim, the page entity speaking for it when it can. A repeat of one fact is already
  one unit; different dates or doubt keep claims apart. A predicate is said with a space where its
  name has an underscore, never a raw underscore. *Built:* the fold is
  `fichero-server/src/fichero_server/knowledge/readable_fold.py` (`merge_same_fact`), called by
  `readable.py`; the underscore is replaced in `paragraph.py`. *Tests:*
  `fichero-server/tests/unit/knowledge/test_readable_same_fact_9155.py::test_a_relation_and_its_inverse_are_one_statement_citing_both`,
  `test_a_predicate_with_an_underscore_is_said_with_a_space`, `test_different_facts_stay_separate`.
- `kg.para.run-is-neighbours` — **[OK]** (#4648, → #6841) only units next to each other in
  the paragraph's order, with the same subject entity, verb, language and doubt, join into one
  sentence, four at most. Today `aggregate_claims` joins every same-verb statement of the
  whole list into the place of the first, so a sentence dated 1741 holds an act of 1745 ahead
  of acts of 1744. Test (to write): `test_only_neighbours_in_order_join`.
  Was: the "Today" sentence describes the code before #6841. Test: `fichero-server/tests/unit/knowledge/test_paragraph_runs.py::test_only_neighbours_in_order_join`.
  Built: a unit is the statements with the same subject entity, verb, language, object and said date; a unit joins
  the sentence before it when both have the same subject entity, verb, language and doubt and that sentence holds
  fewer than four units; a dispute's or a passage pair's sentence joins nothing. Tests:
  `fichero-server/tests/unit/knowledge/test_paragraph_runs.py::test_a_run_is_four_units_at_most`,
  `test_neighbours_of_another_doubt_do_not_join`,
  `test_one_statement_from_two_documents_is_one_unit_with_another_statement_between`,
  `test_only_neighbours_join_on_the_route`.
- `kg.para.run-keeps-each-date` — **[PARTIAL]** (#4648, → #6841) in a joined sentence each
  object is followed by its own date and place in brackets ("… del testamento de … (1741,
  …) y de la venta de … (9 de mayo de 1743, …)"), each object its own clause. Today the
  dates and places of joined statements are dropped. Test (to write):
  `test_each_joined_object_keeps_its_date_and_place`.
  Was: the "Today" sentence describes the code before #6841.
  Built, and not the written form: in a joined sentence whose statements' places differ, each object is followed by
  its place and then its date in brackets ("un testamento en Quito (en 1741)"), not by both inside the brackets, and
  each object's clause holds its own `date` and `place`. This is the form `kg.para.date-leads-the-sentence` and
  `kg.para.place-stated-once` already state. The acceptance's bracket form has no ruling to change it, so the
  line stays [PARTIAL] until the manager or owner rules on it. This test passed on the base, so no commit of
  #6841 built the clause form. Test:
  `fichero-server/tests/unit/knowledge/test_paragraph_runs.py::test_each_joined_object_keeps_its_date_and_place`.

### G. Words

- `kg.para.table-is-data` — **[PARTIAL]** (#4650, → #6842) a language's joining words, date
  patterns, month names, doubt words, number words, prepositions, contractions and frames are
  one data file per language in the engine's resources, validated on load; the code holds no
  language's words. Today two small dictionaries in
  `fichero-server/src/fichero_server/knowledge/readable.py` hold three words each. Test (to
  write): `test_a_language_is_added_by_a_file_alone`.
  Built: `fichero-server/src/fichero_server/resources/language_tables/<language>.json`
  holds the joining, place and count words, the leading prepositions and the contractions, and
  `load_language_tables` refuses a file with a missing key or a name other than its language.
  The table format has `frames` (checked by `_check_frames`); no shipped table holds any. Test: `test_a_language_is_added_by_a_file_alone` in `fichero-server/tests/unit/knowledge/test_paragraph_tables.py`.
  Notes for the tables of fr, pt, it, de, la, ar (#7822 point 17; owner ruling 2026-12-15: build on published grammar work, no hand tables, no model).
  Looked at, with licences: Grammatical Framework's Resource Grammar Library (gf-rgl, commit de191df9dc, 2026-12) is LGPL-3 and BSD, and its README grants any licence for a grammar derived through its API; its large lexicons carry their own licences, read per file; so a build-time extraction of its `Construction<Lang>.gf` and `Structural<Lang>.gf` is allowed, and linking it is not needed. SimpleNLG is MPL-2.0 but Java and English-only in the official release (French, Spanish and German ports are separate projects); not used. Wikidata Lexemes are CC0 and carry gender and number of word forms; lookups would be cached locally and would never send a living or sensitive person's name; not needed yet.
  What the RGL holds as plain text: `and_Conj` (fr et, pt e, it e/ed, de und, la et, ar وَ), the twelve month names (fr, pt, it, de, la; Arabic months are compound vowelled nouns and Latin's are `ss` strings), the year, month and day-month-year adverb patterns (fr "le 17 mai 2013", pt "o 17 maio 2013", it "il 17 maggio 2013", de "am 17. Mai 2013"); Arabic's day and month adverbs drop the year. What it does not hold: "undated", the hedge, "according to <source>", the twelve count words as a list, the word for "times", the leading prepositions and the contractions. Those are the paragraph's frame words, and they do not come from the RGL (manager ruling 2026-12-19): they live in the per-language tables (`dates.undated`, `doubt.hedge`, `doubt.according_one` / `according_other` / `according`, `doubt.numbers`, `doubt.times`, `prepositions`, `contractions`), which `load_language_tables` reads. The RGL supplies only morphology and agreement. A shipped table that lacks a frame word takes English's for that word (`frame_word`); a language with no table takes none. Tests in `test_paragraph_tables.py`: `test_every_shipped_table_holds_the_frame_words_it_needs`, `test_a_table_without_a_frame_word_takes_english_for_that_word_and_no_table_takes_none`.
- `kg.para.no-table-is-verbatim` — **[OK]** (#4650, → #6842) a sentence in a language
  with no table is the statement's stored subject, verb and object and nothing else, with its
  year in digits in brackets; it joins nothing and takes no word from another language. Built:
  such a statement is never merged (`_is_solo_claim`). Not built: the year. Test (to write):
  `test_a_language_without_a_table_takes_no_borrowed_word`.
  Built: the year of its start date is kept. Test:
  `test_a_language_without_a_table_takes_no_borrowed_word` in `fichero-server/tests/unit/knowledge/test_paragraph_tables.py`.
- `kg.para.seams` — **[PARTIAL]** (#5008, → #6842) at the seam of verb and object a
  preposition is said once, and the table's contractions are made (Spanish de + el, a + el);
  in a joined Spanish sentence the verb's preposition is repeated before each object. Today
  the said-once rule is in `render_aggregation`, which the entry path does not call, so the
  route still prints the doubled word. Tests (to write):
  `test_the_entry_path_says_a_preposition_once`, `test_spanish_contractions_at_the_seam`.
  Built: on the entry path the object's copy of the verb's last preposition is dropped, and
  "de el" / "a el" become "del" / "al" as a segment of origin `table:es:de el`; in a joined
  sentence the verb's preposition is repeated before each object and contracted at each
  (`del rey (en 1731) y del mercado (en 1732)`), when the language's table says
  `repeats_preposition` (a boolean). Not built: a joined sentence whose objects begin with a
  preposition of their own is never merged (`_is_prepositional_object`). Tests: in `fichero-server/tests/unit/knowledge/test_paragraph_tables.py`, including
  `test_a_joined_spanish_sentence_repeats_the_preposition_and_contracts_at_each_seam` and
  `test_a_joined_spanish_sentence_repeats_a_preposition_that_does_not_contract`.
- `kg.para.name-once` — **[OK]** (#4651, → #6843) the page name is given in full in the first
  sentence. After it, while the page name stays the subject: a language whose table says the
  subject may be left out (Spanish) leaves it out; any other uses the short name. After a
  sentence whose subject is someone else, the next uses the short name. Today the full name
  is printed in every sentence (17 times in 18). Test (to write):
  `test_the_full_name_is_given_once`.
  Built: on the entry path, a sentence whose subject is the page name and whose subject text is the canonical name
  has it in full the first time; after that, a sentence that follows another with the page name as subject
  leaves the subject out when its language's table has `subject_may_drop` (Spanish: the verb then opens the sentence with a
  capital, and stays in lower case after the date or the undated words), and takes the short name
  otherwise; so does a sentence after one with another subject. A sentence with a hedge keeps a name. A dispute's or
  a passage pair's sentence is not changed. Tests in `fichero-server/tests/unit/knowledge/test_paragraph_names.py`:
  `test_the_full_name_is_given_once`, `test_a_language_that_keeps_its_subject_uses_the_short_name`,
  `test_the_next_sentence_after_another_subject_uses_the_short_name_never_a_dropped_subject`,
  `test_a_dropped_subject_is_not_said_when_the_sentence_holds_a_hedge`, `test_the_name_is_given_once_on_the_route`.
- `kg.para.short-name-is-attested` — **[PARTIAL]** (#4651, → #6843) the short name is the
  shortest of the entity's own recorded names that is made of words of the canonical name, has
  two words or more, and is no other entity's name in the project; with none, the full name.
  It is never computed from a token: `referring_expression` takes the last word, which for a
  Spanish name with two surnames is the mother's. No pronoun is used while no gender is held.
  Test (to write): `test_a_short_name_is_always_a_recorded_name`.
  Not built: the check that the short name is no other entity's name looks at other entities' canonical names only, not their aliases.
  Built: `_short_name` takes the shortest of the entity's `aliases` made of words of the canonical name, with two
  words or more, that is no other entity's canonical name (`entity_ids_by_canonical_name`); with none, the full
  name; its segment has the origin `name:<entity id>`, and the sentence keeps the claim's own subject when no
  short name exists. `referring_expression` is removed. Tests in
  `fichero-server/tests/unit/knowledge/test_paragraph_names.py`: `test_a_short_name_is_always_a_recorded_name`,
  `test_the_last_word_rule_is_gone`.
- `kg.para.name-once-replaces-old-pins` — **[PARTIAL]** (#6843) a test in
  `fichero-server/tests/unit/knowledge/test_readable_representation.py` that pins the stored subject
  printed in full in every sentence of one page, or a short name taken from the last word of the
  canonical name, asserts a behaviour `kg.para.name-once` and `kg.para.short-name-is-attested` remove.
  The change that builds those lines rewrites such a test in the same commit so that it asserts the
  new form (the full name in the first sentence, then an attested short name or a dropped subject);
  it does not delete it, and a test that asserts anything else (claim ids, order, merging, places,
  dates) is not touched. The commit names each rewritten test. Test (to write): one case per
  rewritten test, named in that commit, each failing before the code change.
- `kg.para.recentre-by-frame` — **[PARTIAL]** (#4837, → #6844) a statement whose object is the
  page name is said with the page name as subject only when: the verb, folded, has a frame in
  the language's table; what stands before the name in the object is nothing or one of the
  table's prepositions; and what stands after it is nothing or the frame has a slot for it
  ("nombró a … albacea" becomes "fue nombrada albacea por …"). Otherwise the statement keeps
  its true subject, in its place in the order, with the page name in its short form. The
  clause is `revoiced` and its frame's words have a `table:` origin. The first Spanish and
  English frames are drafted by a worker from the project's 50 most frequent verbs and reviewed
  by the owner before they ship (owner ruling 2026-11-21, G6). Test (to write):
  `test_an_object_statement_is_recentred_only_through_a_frame`.
  Not built: the short name in the object of a statement that is not re-centred (the name stays in full there); frames for the 50 most frequent verbs (three per language exist); the owner's review of the drafted frames, so the shipped tables hold none and no page is re-centred today.
  Built: `_frame_for` finds the frame in the language table's `frames`; `_recentre_pieces` builds the
  sentence; the clause is `revoiced` and the frame words have the origin `table:<language>:frame:<verb>`.
  Drafted frames (es nombró, designó, bautizó; en appointed, named, baptised; a worker's draft, not reviewed) are in
  `docs/contributor_manual/specs/kg/kg-paragraph-frames-draft.json`, which the loader does not read; the tests load them
  into the tables, and `test_the_shipped_tables_hold_no_frames_until_the_owner_reviews_them` pins that the shipped ones hold none. Tests in `fichero-server/tests/unit/knowledge/test_paragraph_frames.py`:
  `test_an_object_statement_is_recentred_only_through_a_frame`,
  `test_a_frame_without_a_slot_keeps_the_true_subject_when_text_follows_the_name`.
- `kg.para.frame-needs-agreement` — **[PARTIAL]** (#4837, → #6844) a frame lists the forms it has
  (one for all, or one per gender and number); a frame with only gendered forms is used only
  when the page name's grammatical gender is held, else the true subject is kept. Measured:
  of four object statements, one is re-centred with no gender held and three with it.
  Test (to write): `test_a_gendered_frame_waits_for_a_held_gender`.
  Not built: forms per number; only `any`, `f` and `m` exist.
  Built: `_frame_for` takes the form for the held gender (`_page_gender`), else the form `any`, else no frame;
  Tests in `fichero-server/tests/unit/knowledge/test_paragraph_frames.py`: `test_a_gendered_frame_waits_for_a_held_gender`,
  `test_gender_from_a_name_never_reaches_a_frame`, `test_a_recentred_sentence_follows_the_name_rules_on_the_route`.
- `kg.para.gender-is-evidence` — **[PARTIAL]** (#4837, → #6845) a person's grammatical gender,
  for agreement only, is a value on the name with its basis and source like any other: set by a
  person, or read from an agreeing word the page itself uses of them (a title, an adjective),
  marked as read and naming that page as its source; never guessed from a given name (owner
  ruling 2026-11-21, G4). Test (to write): `test_gender_is_never_guessed_from_a_name`.
  Built: `_page_gender` reads a held value only; nothing guesses from a name. Not built: nothing writes the value, so none is ever held. Test in `fichero-server/tests/unit/knowledge/test_paragraph_frames.py`: `test_gender_is_never_guessed_from_a_name`.

### H. The app, and what stays out

- `kg.para.app-draws-the-engines-paragraph` — **[GAP]** (#4832, #4838) the Reader draws
  `paragraph` and uses `clauses` for hit-testing; a click on a clause opens its statement and
  reveals its page (`kg.read.sentence-opens-source-highlighted`); a clause of several
  statements offers each. The app composes no sentence. Today nothing in the app calls the
  route. Test (to write): `EntityParagraphClauseTests` in the app's unit tests.
- `kg.para.no-model-in-the-path` — **[PARTIAL]** (#4652) no stage calls a language model, on
  the device or off it, and no setting turns one on. Built: `render_entry` calls none. Not
  built: the guard test (`kg.para.deterministic`); the model-written biography route still
  exists (`kg.read.no-llm`). No model smooths the prose (owner ruling 2026-11-21, G1), and the
  model-written biography route is retired (G7): the route is removed, and the descriptions it
  already wrote are labelled as model-written and kept for a person to keep or clear (the
  migration risk in `kg-readable-representation.md`). Test (to write):
  `test_no_route_writes_a_model_biography`.

### I. Two paragraphs: the original, and the translation language (#7162)

- `kg.para.two-paragraphs` — **[GAP]** (#7162; `kg.lang.shown-together`,
  `kg.lang.translation-is-a-field-on-the-statement` in `kg-entities-and-statements.md`) the
  route returns the paragraph in the original as today, and, when the name's scope has a
  translation language, a second paragraph under `translation`. Both come from ONE plan (stages
  1 to 5): the same statements, units and order, so clause n of one is clause n of the other and
  names the same statement ids. The last two stages run twice: once with each statement's
  original words and its language's table, once with each statement's current translation for
  the target and the target's table (a level such as `modernised` uses its language's table; a
  target with no table reads as `kg.para.no-table-is-verbatim`). A name is written in its
  target-language form where one is held, else as the pages write it
  (`kg.lang.name-is-not-machine-translated`). A statement with no current translation keeps its
  original words in the second paragraph with `translation_state` `none`, and a stale one is
  said and marked `stale`. The route translates nothing and calls no model
  (`kg.para.no-model-in-the-path`): it reads what the `translate-statements` Step stored. Every
  character of the second paragraph has an origin, as in the first. Acceptance: on the
  evaluation set with target `translation:en`, each name's answer holds two paragraphs with
  equal clause counts and equal statement ids clause by clause; with no target, `translation`
  is null and the first paragraph's bytes are unchanged; with any model client raising, both
  are returned. Test (to write): `test_paragraph_in_the_translation_language.py` in
  fichero-server/tests/unit/knowledge/.

## The evaluation set and its pass bar

- `kg.para.eval-set` — **[OK]** (#4841, → #6846) a synthetic set, no archive data, lives
  with the engine's test fixtures as rows shaped like the engine's: three invented names (a
  person, a place, an organisation), 26 statements each, covering every case in "Measured"
  above, in Spanish, English and Portuguese (a language with no table) and with no language. A
  case seen wrong on a real paragraph is added as an invented row before it is fixed. Test:
  `test_the_evaluation_set_covers_every_case` in
  `fichero-server/tests/unit/knowledge/test_paragraph_eval_set.py`.
- `kg.para.pass-bar` — **[PARTIAL]** (#4841, → #6846) a scorer reads the route's answer for each
  name of the set and the test fails unless, exactly:

| Measure | Bar |
|---|---|
| rejected or merged statements said | 0 |
| mention-only statements in the paragraph | 0 |
| selected statements in exactly one clause | all |
| letters and digits inside a segment with an origin | all |
| `claim:` segments that are substrings of their field | all |
| dated statements whose date is said at its level | all |
| dates said finer than held | 0 |
| places said, or already in the object | all |
| statements needing a mark (rules 3 and 5, inferred, bound) that carry it | all |
| statements a person confirmed that carry a hedge | 0 |
| false subjects (a clause's subject is neither the statement's own nor a frame's) | 0 |
| identical sentences | 0 |
| full canonical name | once per paragraph, plus once per sentence with no table |
| words in the longest sentence | 40 at most |
| the same bytes from shuffled input, five shuffles | yes |

  Built: the scorer, checked on hand-written answers; `test_the_route_answer_meets_the_pass_bar`
  runs it on the route's answer for each name and is a strict xfail until #6835 to #6844 land.
  Not built: the re-centred share report and the expected paragraphs as text.
  The share of object statements re-centred is reported and has no bar: it grows with the
  table. Reading quality beyond these counts is judged by a person on the set's paragraphs,
  kept beside the fixtures as expected text, so a change in wording shows as a diff.

## A worked example (the evaluation set's person, gender held)

The target for the evaluation set's person. It is the prototype's output but for one seam the
prototype got wrong and `kg.para.seams` rules on (the repeated "de" before "la venta").

> Inés Valcárcel Montaño nació en Villa Arenal el 14 de marzo de 1702 según una fuente y en
> 1704 según otra. El 30 de septiembre de 1722 casó con Clemente Ibarra en Villa Arenal. En
> junio de 1731 vendió una casa de teja a Baltasar Oquendo en Villa Arenal (dos fuentes). En
> 1733, al parecer, fue demandada por Baltasar Oquendo (una sola fuente). En 1734 Baltasar
> Oquendo compareció ante Inés Valcárcel. Inés Valcárcel Montaño compró dos mulas (1736).
> Hacia 1738 enviudó (fecha inferida). El 2 de noviembre de 1740 fue nombrada albacea por
> Clemente Ibarra. Fue testigo del testamento de Clemente Ibarra (1741, Villa Arenal) y de la
> venta de una estancia (9 de mayo de 1743, San Telmo del Río). In August 1744 Inés Valcárcel
> arrived at San Telmo del Río. En 1745 fue testigo de un poder. From 1746 to 1749 Inés
> Valcárcel served as administrator of the Arenal estate. In 1746 Inés Valcárcel was appointed
> by Clemente Ibarra. En 1751 o después otorgó testamento. Sin fecha conocida: era vecina de
> Villa Arenal.

Every name here is invented. The sixth sentence is a statement with no language: its own words
and its year, nothing borrowed. "Compareció ante" has no frame, so that sentence keeps its true
subject. The same statements read today: "Inés Valcárcel Montaño nació en Villa Arenal. Inés
Valcárcel Montaño nació en Villa Arenal. Inés Valcárcel Montaño casó con Clemente Ibarra. …"
for eighteen sentences, with the rejected death and the mention among them.

## Build order

Each step is one builder step (25 files at most), engine first, with the test written red from
the behaviour's words before the change. Stages 1 to 3 change the engine only.

### Stage 1 — Say only what is held, and keep every clause's statement

#### Step 1.1 — The evaluation set and its scorer, red (#6846)
- Behaviours: `kg.para.eval-set`, `kg.para.pass-bar`
- Tests: to write: `test_paragraph_eval_set.py` in fichero-server/tests/unit/knowledge/
- Size: M

#### Step 1.2 — Rejected and merged statements are never said; mentions are a list (#6835)
- Behaviours: `kg.para.rejected-never-stated`, `kg.para.mentions-are-a-list`
- Tests: to write: `test_paragraph_selection.py` in fichero-server/tests/unit/knowledge/
- Depends on: 1.1
- Size: S

#### Step 1.3 — Clauses and segments on the route; the exact faithfulness test (#6836)
- Behaviours: `kg.para.clause-carries-claim-ids`, `kg.para.every-character-has-an-origin`, `kg.para.every-statement-is-said-once`, `kg.para.deterministic`, `kg.para.proposed-is-marked`
- Tests: `test_paragraph_trace.py` in fichero-server/tests/unit/knowledge/, `test_routes_kg_paragraph_clauses.py` in fichero-server/tests/unit/api/
- Depends on: 1.2
- Size: M

#### Step 1.4 — The model-written biography route is retired; no model in the path (#4652)
- Behaviours: `kg.para.no-model-in-the-path`
- Tests: to write: `test_paragraph_no_model.py` in fichero-server/tests/unit/knowledge/
- Depends on: 1.3
- Size: S

### Stage 2 — When, where, how sure

#### Step 2.1 — A language's table is a data file; seams (#6842)
- Behaviours: `kg.para.table-is-data`, `kg.para.no-table-is-verbatim`, `kg.para.seams`
- Tests: to write: `test_paragraph_tables.py` in fichero-server/tests/unit/knowledge/
- Depends on: 1.3
- Size: M

#### Step 2.2 — Dates at the level held, and the order they give (#6837)
- Behaviours: `kg.para.date-at-stored-level`, `kg.para.date-bound-and-about`, `kg.para.date-leads-the-sentence`, `kg.para.order-by-time`
- Tests: to write: `test_paragraph_dates.py` in fichero-server/tests/unit/knowledge/
- Depends on: 2.1
- Size: M

#### Step 2.3 — Places, said once, with their basis (#6838)
- Behaviours: `kg.para.place-stated-once`, `kg.para.place-says-its-basis`, `kg.para.place-links-its-name`
- Tests: to write: `test_paragraph_places.py` in fichero-server/tests/unit/knowledge/
- Depends on: 2.1
- Size: S

#### Step 2.4 — Doubt as attribution, sources in words, disputes in one sentence (#6839)
- Behaviours: `kg.para.doubt-is-attribution`, `kg.para.no-figure-no-hedge`, `kg.para.sources-are-counted-in-words`, `kg.para.dispute-states-both`, `kg.para.person-decision-is-plain`
- Tests: `test_paragraph_doubt.py` in fichero-server/tests/unit/knowledge/
- Depends on: 2.1
- Size: M

### Stage 3 — Reads like prose

#### Step 3.1 — Units: one statement from many sources; one passage, one sentence (#6840)
- Behaviours: `kg.para.same-statement-one-clause`, `kg.para.one-passage-one-sentence`
- Tests: `test_paragraph_units.py` in fichero-server/tests/unit/knowledge/
- Depends on: 2.2
- Size: S

#### Step 3.2 — Only neighbours join, and each keeps its date and place (#6841)
- Behaviours: `kg.para.run-is-neighbours`, `kg.para.run-keeps-each-date`
- Tests: `test_paragraph_runs.py` in fichero-server/tests/unit/knowledge/
- Depends on: 3.1
- Size: M

#### Step 3.3 — The name once, then an attested short form or nothing (#6843)
- Behaviours: `kg.para.name-once`, `kg.para.short-name-is-attested`
- Tests: `test_paragraph_names.py` in fichero-server/tests/unit/knowledge/
- Depends on: 2.1
- Size: S

#### Step 3.4 — Re-centring through frames, with agreement (#6844, #6845)
- Behaviours: `kg.para.recentre-by-frame`, `kg.para.frame-needs-agreement`, `kg.para.gender-is-evidence`
- Tests: `test_paragraph_frames.py` in fichero-server/tests/unit/knowledge/
- Depends on: 3.3
- Size: M

### Stage 4 — The app draws it

#### Step 4.1 — The Reader draws the engine's paragraph; a clause opens its statement (#4838, #4832)
- Behaviours: `kg.para.app-draws-the-engines-paragraph`, `kg.para.edit-re-renders-the-clause`
- Tests: to write: `EntityParagraphClauseTests` in the app's unit tests, `test_paragraph_edit.py` in fichero-server/tests/unit/knowledge/
- Depends on: 1.3
- Size: M

### Stage 5 — The paragraph in the translation language

#### Step 5.1 — Two paragraphs from one plan; the second reads stored translations (#7162)
- Behaviours: `kg.para.two-paragraphs`
- Tests: to write: `test_paragraph_in_the_translation_language.py` in fichero-server/tests/unit/knowledge/
- Depends on: 1.3, 2.1
- Size: M

Needs Steps 9.1 and 9.2 of `kg-entities-and-statements.md` (the translation record and the
Step that fills it). Engine only; the app draws both under `kg.lang.shown-together`.

> **Note, 2026-12-15.** #7825 (a translation beside the paragraph) is merged into this design: there is one,
> the record on the statement; #7825 adds the label, the gloss and the Reader's toggle
> (`etp.lang.one-design-for-translation`, the umbrella's Steps 11.25 and 11.26). Nothing is cached by paragraph.

## Test matrix (legs this surface touches)

| Leg | Pins |
|---|---|
| Pure rule (pytest) | every stage: selection, units, order, runs, dates, places, doubt, names, frames, seams |
| Route (pytest) | the answer's clauses, segments, mention list, ordering value |
| Evaluation set (pytest) | the pass bar, on every name of the set; expected paragraphs as text |
| No model (pytest) | any model client raising fails nothing; the same bytes from shuffled input |
| App unit (Swift Testing) | a clause's offsets hit-test to its statement ids; the app composes no sentence |
| Click-around (XCUITest, a person's session) | select a name, read, click a clause, see the statement and the page |

## Decisions

- undated manager: The buildable steps of kg-readable-representation sit in the realisation spec; the rulings stay in kg/kg-readable-representation.md. (moved from the old build order, §In order, #8514)

## Open questions for the owner

Answered by the owner on 2026-11-21 (rulings G1 to G7) except question 3; the behaviours above
carry each answer. Question 9 is new on 2026-11-28.

1. **A model for smoothness, ever?** Ruled (G1): no model smooths the prose for now. The
   literature's hybrid (rules state the facts; a small model only reorders, joins and smooths; a
   checker refuses any output whose clauses do not map back) stays an experiment on the
   evaluation set behind the same pass bar, never the default (NEW-13 (owner question 1), not
   filed).
2. **One passage, one sentence.** Ruled (G2): the two halves of one act from the same passage
   may share one sentence (`kg.para.one-passage-one-sentence`). It narrows the ruling made for
   #4836 that a prepositional object never joins anything.
3. **Ruled** (manager 2026-11-30; the owner may change it): in date order, as this spec has it: order by time is the ruled default (G5, `kg.para.order-by-time`), and the earlier answer predates it. **A statement that keeps its true subject: in its place in time, or after the rest?** An
   earlier answer put it after the re-centred run; this spec keeps it in date order, since
   order by time is the ruled default. Which holds? (Open.)
4. **The date in the sentence: normalised, or as written?** Ruled (G3): normalised at the level
   held, with the written form on hover (`kg.para.date-at-stored-level`).
5. **Gender for agreement.** Ruled (G4): a person's grammatical gender may be read from an
   agreeing word on the page, marked and sourced, never guessed from a name
   (`kg.para.gender-is-evidence`).
6. **Two languages in one paragraph.** Ruled (G5): Spanish and English statements share one
   chronology (`kg.para.order-by-time`).
7. **The inverse frames.** Ruled (G6): a worker drafts the first inverse verb frames from the 50
   most frequent verbs, and the owner reviews them (`kg.para.recentre-by-frame`).
8. **The model-written biography route** (question 8 of `kg-readable-representation.md`).
   Ruled (G7): retire it (`kg.para.no-model-in-the-path`, Step 1.4).

9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the original's order, clause for clause. **The translated paragraph: its own order, or the original's?** (2026-11-28, #7162.) Open.
   *Recommendation:* the original's, clause for clause (`kg.para.two-paragraphs`), so a person
   reads the two side by side and a click on either reaches the same statement. Joining that
   differs between the two languages is given up for that.

## Future (ideas, not scheduled)

- A Grammatical Framework grammar, or a Wikifunctions renderer once Abstract Wikipedia's are
  usable outside it, in place of a language's table: the plan (stages 1 to 5) is the
  language-neutral input either needs. Agreement, case and word order then come from the
  grammar. Worth its cost at the third language with rich inflection, not before.
- The other genres (`kg.read.genre.*`): a document's regest and a place's entry are the same
  pipeline with another selection and another order.

## Issues to file (milestone kg-readable-representation)

- #6835 (NEW-1): the paragraph states rejected and merged-away statements as fact, and narrates mention-only ones; filter them and return the mention list.
- #6836 (NEW-2): the readable route returns clauses and segments (claim ids, origin, state) with the exact every-character-has-an-origin test and a shuffled-input test.
- #6837 (NEW-3): the paragraph states each statement's date at the level held (day, month, year, span, about, bound, inferred), leads with it, and puts undated last.
- #6838 (NEW-4): the paragraph states each statement's place once, with its basis, and links a known place.
- #6839 (NEW-5): doubt in the paragraph: the six ordered rules (person's decision, dispute, sources in words, single unsure source), and no hedge from an unmeasured figure.
- #6840 (NEW-6): units: the same statement from several sources is one clause (date in the key); two halves of one passage are one sentence.
- #6841 (NEW-7): only neighbouring units join, four at most, and each joined object keeps its own date and place.
- #6842 (NEW-8): a language's table is one data file (joining words, dates, doubt words, prepositions, contractions, frames); seams fixed on the entry path ("at at", "de el").
- #6843 (NEW-9): the name in full once, then an attested short name or a left-out subject; the last-word surname rule is removed.
- #6844 (NEW-10): re-centring through per-verb frames with a slot for the rest of the object and forms per gender; no frame, no re-centring.
- #6845 (NEW-11): a person's grammatical gender as a value with basis and source, for agreement only, never guessed from a name.
- #6846 (NEW-12): the synthetic evaluation set and the scorer with its pass bar, as an engine test.
- NEW-14, not filed (parent #7162): the readable route returns a second paragraph in the scope's translation language, from the same plan and the statements' stored translations, clause for clause with the first.
- NEW-13 (owner question 1), not filed: measure a small local model as a smoothing pass on the evaluation set behind the pass bar.
