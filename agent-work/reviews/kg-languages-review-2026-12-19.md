# Review: the statement, hermeneutic and ontological layers; linked data; languages, translation, dates and training

Date: 2026-12-19. Read at `integration` (HEAD `566e9771b4`). Read-only: nothing in the repository was changed.

## 0. The answer in short

1. **The model in the specs does not need replacing. The code does not yet implement it.** The umbrella spec
   (`docs/contributor_manual/specs/kg/entities-things-and-places-1-picture-and-statements.md`, "From the page to a
   statement") already takes what matters from Wikidata's statement model, the factoid model, CIDOC-CRM, PROV-O, Web
   Annotation and RiC-O, and says what it leaves out and why. Almost every line of it is tagged [GAP]. What runs today is
   a subject-verb-object triple, a spaCy gate for Spanish and English only, and an in-memory RDF graph that asserts every
   statement as a fact. Issue #8183's failure is the old code, not the new design.
2. **Six real gaps in the design**, none of which needs a triple store: (a) the unit of a character offset is never
   stated; (b) the SPARQL graph has no layers, so proposed, denied and imported statements sit beside confirmed ones as
   bare facts; (c) no "no value" or "unknown value" on a role; (d) a statement or entity that a person adds by hand has
   no stated rule for its anchor; (e) dates have three unrelated representations and no table for when a place changed
   calendar; (f) derived readings (modernised, transliterated, translated) keep no alignment to the reading they came
   from.
3. **Translation is specified for one target language per project and one hop.** Pivot chains, several targets and
   per-segment source languages need a spec change. The storage already allows a chain
   (`ContentRepresentation.derived_from_representation_id`, `language`, `script`).
4. **Spanish is hard-coded in about 30 places** (section 5). The review step is already built the right way (profiles as
   data, chosen from the project's language) and is the pattern to copy.
5. **Two of about twenty model-running steps can be trained today** (Read a Line, Find Regions). Translation,
   modernisation, review, names, statements, coreference and linking cannot.
6. **Wikimedia reuse:** the reconciliation protocol, Wikidata as an authority and source of regnal and place data, and
   CLDR are mature and should be used. Wikidata Lexemes are usable for look-up only. Abstract Wikipedia and
   Wikifunctions are not ready to depend on. A Wikibase is a publishing target, not a store to embed.

What I could not check: issue #8183's text is not in the repository (jailed, no `gh`), so I rely on the summary given.
`agent-work/` holds three files at HEAD (a code-organisation review, an image-preparation brief and a segment-editor
brief); none concerns the knowledge graph, dates or languages, so there was nothing there to reconcile. Facts about
outside projects are from memory, not from a fetch today; each uncertain one is marked.

---

## 1. The two invariants, checked first

**Invariant 1: everything goes back to the source segment.**

| Record | Anchor today | Gap |
|---|---|---|
| Statement | `source_document_id`, `source_char_start`, `source_char_end`, `source_anchor` on `KnowledgeClaim` (`kg.store.provenance-and-confidence-are-on-the-row`, [OK]) | The grounding gate accepts words found anywhere on the page; replaced by `etp.extract.grounding-is-a-verbatim-slice-with-offsets` ([GAP], row 22.3) |
| Name | mention on a segment stretch (`kg.one.mention-is-the-link`, [GAP], row 8); `kg_mentions` has no segment id (`kg.store.mention-rows-carry-the-segment`, [GAP]) | An entity reaches a page, not yet the words |
| Date on a statement | `EvidentialDateRange.source_char_start/end` exists (`models/knowledge.py:557`) | `time_start`/`time_end` are bare ISO strings with no span; the date's own words are not kept (row 22.4) |
| Document date | `HistoricalDate.original` keeps the words (`histdate.py:40`) | no character span; the heading line is found again by rule |
| Translation of a line | a reading of kind `translation` on the segment | built for whole pages in the recipe path ("Translate this page into…", `recipes/start.py:59`); the presets file it as `analysis` (`source-model.md:381`) |
| Translation of a statement | `translations` record with `of`, a hash of the original (`kg.lang.translation-is-a-field-on-the-statement`, [GAP]) | sound; add the chain (section 4) |
| Modernised reading | a transcription at level `modernised` on the segment | no alignment to the as-written text; the spec says a span found on a modernised reading is "mapped … or refused" (`etp.extract.old-spelling-matches-and-is-never-rewritten`) and nothing stores the map |
| Paragraph citation | opens the statement's page | opens the words once row 22.3 lands |

Two findings cut across all of these.

- **The unit of an offset is not stated anywhere.** Python counts code points. Swift's `String` counts grapheme
  clusters and `NSString` counts UTF-16 units. The specs say "in characters". On a page with combining abbreviation
  marks, a character outside the Basic Multilingual Plane (rare CJK, some historic scripts) or a joined emoji-style
  sequence, a span cut in the engine and drawn in the app lands on different letters. A search of the source, kg and
  export specs for "code point", "UTF-16" and "grapheme" finds nothing about offsets. This is the cheapest gap to close
  and the one most likely to bite a non-Latin script. (As I recall, the Web Annotation model counts
  `TextPositionSelector` positions in code points; that should be confirmed when the line is written.)
- **A span must name the reading it counts in, and that reading must not be normalised after it is read.** The spec
  says so (`etp.statement.evidence-and-reading-are-two-layers`). The code normalises ad hoc: `unicodedata.normalize` is
  called in 29 engine files with a mix of NFC, NFD and NFKD, and `historical-text-normalization.md` records that the
  one shared fold was ruled (its open question 1, answered 2026-10-04) and never built.

**Invariant 2: a person can add their own, with the same provenance.**

Covered in the specs: kinds as a set and categories as the historian's trees (`ontological-layer.md`), card fields as
properties under the project's address, relation types and kinds of event as project lists, genres as an open list
(`etp.extract.genres-are-guidance-on-an-open-list`), a private language tag and private script codes
(`languages-scripts-signs.md`, "Three facts"), declared signs, and the whole hermeneutic layer, which only a person
writes.

Not covered, or not found:

- **A statement or an entity added by hand.** The shape says "a statement with a reading and no span is not grounded
  and is not written". That is right for a model. I found no line that says what happens when a person types a
  statement: is the anchor required, offered, or may it be explicitly "from no page" (a fact the historian knows from
  elsewhere)? Today the app's create call sends an optional document id and no span
  (`fichero/fichero/Services/EntityService+ClaimEntityCRUD.swift:127`).
- **A vocabulary a person brings.** A SKOS file as a category tree, or a list of relation types with their inverses,
  has an export row and no import step that I found.
- **A language's data.** A person can declare a language. They cannot yet add what Fichero needs to work in it (the
  paragraph's table, month names and number words, name rules, spelling variants, a review profile) without a code
  change, except the review profile. Section 5 lists these.

Every recommendation below keeps both invariants; where one adds a record, its anchor and its maker are named.

---

## 2. The statement, hermeneutic and ontological layers against the outside models

### 2.1 What Fichero models

**In the code.** `KnowledgeClaim` (`fichero-server/src/fichero_server/models/knowledge.py`): subject, verb, object;
`subject_entity_id`, `object_entity_id`; page and character span; `confidence`, `epistemic_status`, `curation_state`,
`provenance_kind` (set by the server); `speaker_*` and `attribution_chain`; `claim_type`, `quotation_kind`, the Toulmin
fields; `time_start`, `time_end`, `time_precision`, `date_values`, `claim_recorded_at`; `source_language`;
`predicate_verb_en`, `object_phrase_en`, `claim_text_en`. `KnowledgeEntity` with `EntityName` (text, romanized,
language, script). Claim links (supports, contradicts). The hermeneutic records: `InterpretiveFramework`,
`Interpretation`, `PatternInstance` (`models/hermeneutics.py`).

**In the specs.** A statement is evidence (spans) and a reading (what Fichero makes of them); an event with one
statement per role; who says so; modality (stated, reported, hearsay, conditional, intended, obliged); polarity;
the date as written with precision and calendar; amounts with compound units; every change a revision; three voices
kept apart (the document, a voice inside it, the extractor). The ontological layer: eleven kinds as a set, hybrids, the
sources' own word kept apart from the historian's category. The hermeneutic layer: the historian's concepts, readings
and arguments, anchored, never written by a model.

One naming problem remains and is recorded in the spec itself (`hermeneutic-layer.md`, "A naming note"): "hermeneutic"
means extraction in `ui/write-layer.md` and interpretation in the code. It should be settled once; question 6.

### 2.2 Model by model

| Outside model | Already taken | Not taken, on purpose | Missing |
|---|---|---|---|
| **Wikidata / Wikibase statement** | qualifiers (date, place, amount, role), references (spans), keeping a refuted statement | rank as a field: Fichero never prefers one source by itself (part 1, "The Wikibase data model") | **no value / unknown value**; property constraints as data; a round trip that keeps qualifiers and references; lexemes |
| **RDF and SPARQL** | a read-only SPARQL operation over rdflib; N-Triples, Turtle, JSON-LD, RDF/XML out; property paths work (the spec's examples use `skos:broader*`); a mapping table to CIDOC-CRM planned as data | a triple store, SQL/PGQ (`kg-store-and-query.md`, "Prior art") | **named graphs as layers**; no bare assertion of an unconfirmed statement; a `SERVICE` refusal (row 1, not built); inference rules; shape validation |
| **CIDOC-CRM, Linked Art** | events with roles, `E13` for the act of stating, time-spans, the full mapping table (part 3, "Data model as RDF") | CRM's own voice ("it happened"): an event is always reached from its statements | the mapping is unbuilt and awaits its second review (R41) |
| **Factoid prosopography** | a statement is a factoid; two sources that disagree are two statements | closed factoid types | nothing in the design |
| **TEI** | readings as levels match `<choice><orig><reg>` and `<abbr><expan>`; language at any level matches `xml:lang`; export exists (`formats/tei.py`) | TEI as the store | TEI's `@cert` and `@resp` on a name or date in the export; `<listPerson>`, `<listPlace>`, `<listRelation>` out and in (not checked line by line in `export/exporter.md`) |
| **Web Annotation** | position and quote selectors on a named reading; a mention and a historian's reading as annotations | free-comment bodies for extraction | the offset unit (section 1); the selector state for "which version" is implied by naming the reading, which is enough |
| **PROV-O** | extraction, review and a person's decision as three activities; revisions | PROV for the voice inside the document | built only as provider and model fields today |

### 2.3 What they can do that Fichero cannot, and what to adopt, in order

1. **Say what is asserted and what is only reported, in the graph itself.** `knowledge/triples.py` (lines 160 to 190)
   writes, for every statement, the bare triple `<entity> <verb> <object>` and beside it the reified `rdf:Statement`.
   So a hearsay statement, a denied one, a rejected one and a model's unreviewed proposal are all plain facts to any
   query that does not look at the reification. `kg-confidence-and-provenance.md` (line 158) already rules the
   opposite: an unconfirmed statement "is exported as reified … never as a bare asserted triple". **Adopt named graphs
   as layers**, which rdflib's `Dataset` supports with no new store: `confirmed`, `proposed`, `imported` (one per
   authority), `historian` (the hermeneutic layer), and write the bare triple only in `confirmed` and only for a
   stated, affirmed statement. A query then chooses its layer with `GRAPH`, and the default graph is the confirmed one.
   This also answers "RDF-star or reification": keep `rdf:Statement` reification as built. RDF 1.2's triple terms are
   the cleaner form, but I am not sure the specification is final or that rdflib reads it; do not depend on it yet.
2. **No value and unknown value.** Wikidata can say "had no children" and "father: unknown" as values. Fichero has
   polarity (the event is denied) and unnamed entities (`people.record.unnamed-people-are-kept`). It cannot say that a
   role is stated to be empty ("died without heirs", "sin testar", "no price was paid"), which is different from the
   source being silent. Add two values a role may hold besides an entity or a literal: *none, the source says so* and
   *someone or something, not named*. Both carry a span like any other value.
3. **Constraints as data, for contradictions.** Wikidata's property constraints (single value, inverse, the kind a
   value must be, "conflicts with") are the general form of row 22.18 ("two once-only events that cannot both hold").
   Put the rule on the relation type and the kind of event in the project's lists, so a project adds one without code,
   and every violation is a proposal in the disagreement view (row 22.41). No reasoner.
4. **A small rule table instead of inference.** Relation types already carry `owl:inverseOf` in the mapping. rdflib
   does not act on it. Materialise inverse and symmetric relations when the graph is built (one pass over a table);
   leave transitive walks to property paths, which already work. A full OWL reasoner would add a dependency and a
   class of surprising answers for little gain at this size.
5. **Interlinking that round-trips.** Authority links exist (`knowledge/authorities.py`, seven authorities;
   `knowledge/wikidata_enrich.py` fetches a QID's statements). Missing: Wikidata's qualifiers, references and rank are
   flattened on import (`statement_to_claim_text`), and there is no export a Wikibase can load. Add an import that
   keeps them (rank maps to Fichero's curation state only for "deprecated"), and an export in a form a Wikibase takes
   (QuickStatements or Wikibase JSON), with the archive, the folio and the quotation as the reference.
6. **Federation, as already ruled.** R6 gates it. Build row 1 (refuse `SERVICE`) first. One fact to plan for: as I
   recall, the Wikidata Query Service was split in 2025 into a main graph and a scholarly-articles graph, and its
   time-outs are tight, so the look-up path through the entity API and the reconciliation protocol will be more
   dependable than federated queries for most uses.
7. **Shape validation.** `kg-enrichment.md` already rules "SHACL where a shape is declared" and none is declared. One
   shape per export profile, checked in tests, is what turns the mapping table into something a machine keeps honest.
8. **A query language for people who do not write SPARQL.** The console is for a few. The event tables, counts and
   pivots (rows 22.35 to 22.38) are the real query surface, and they are the right call.

**On a triple store:** not needed. `kg-store-and-query.md` measured DuckDB at 2 to 25 ms for the questions asked; the
in-memory RDF graph is a projection. The one thing to watch is `etp.ld.sparql-graph-is-kept-not-rebuilt`: with layers
and the full mapping the graph grows several-fold, and rebuilding it whole after every write will not hold at 500,000
statements.

---

## 3. What Wikimedia and others already do

| Project | What it gives | Maturity | For Fichero |
|---|---|---|---|
| **Reconciliation service protocol** (OpenRefine, Wikidata, VIAF, Getty, GND and others) | match many names at once against an authority; candidates with scores and types | mature and widely served; version 0.2 is the one in use, as I recall, with a later draft in progress (unsure of its state) | **Use now.** It is the `reconcile` operation of `etp.authority.one-interface`. Name the protocol version in the spec. Fichero could also *serve* it, so a historian reconciles a spreadsheet against their own project from OpenRefine; that is a small, useful step |
| **Wikidata as an authority** | QIDs, labels in many languages, dates of reigns and offices, coordinates, identifiers of other authorities | mature | **Use now** for links, for regnal tables (reign start and end) and as the hub to VIAF, GND, BNE and others. Its place and person data for colonial archives is thin; FactGrid (a Wikibase for historians, order 2 in the owner's list) is the nearer fit |
| **Wikidata Lexemes** | lemmas, forms with grammatical features, senses, per language, CC0 | usable; coverage is very uneven. A few languages are deep; I expect Classical Nahuatl, Classical Mongolian and early-modern spellings to be sparse, and did not verify | **Look-up only, later.** Link a project glossary term to a lexeme; read forms as spelling variants where they exist. Do not build the paragraph renderer on it |
| **Abstract Wikipedia / Wikifunctions** | language-independent content rendered to any language by community-written functions | Wikifunctions is live; rendering whole articles is, as far as I know, still early and covers few languages. I am not sure of its state today | **Do not depend on it.** Fichero's paragraph is a narrower and easier problem: it joins the source's own words with a small frame (lists, dates, "according to"). Abstract Wikipedia must generate every word. Watch it; reuse its constructor idea only as vocabulary |
| **Grammatical Framework and its Resource Grammar Library** | hand-written grammars for about forty languages; correct agreement and inflection | mature for major European languages; uneven beyond. Spanish and Chinese are there; I believe Mongolian is; Nahuatl is not, as far as I know | R45 already rules it a measured spike behind CLDR. That is right. It helps only where the frame must inflect words Fichero supplies |
| **Unicode CLDR** | dates, lists, numbers, plural rules, language and script names, likely scripts, for hundreds of locales | mature | **The base, as ruled (R45).** Already used in `recipes/names.py` and `llm/script_coverage.py`. It also has person-name formatting data (order of given and family name per locale); I am not sure how complete that is |
| **Wikibase** (Suite, or hosted on Wikibase Cloud) | a statement store with qualifiers, references, ranks, a SPARQL endpoint and an editing interface | mature, and heavy: MediaWiki, a SQL database, a search index and a query service | **A place to publish, not to embed.** It cannot ship inside a Mac app. An export a Wikibase can load (section 2.3, item 5) lets a project publish to its own Wikibase or to FactGrid |
| **Universal Dependencies, Stanza, spaCy models** | tokenisers, taggers and parsers trained per language on UD treebanks | mature for about seventy languages; historical varieties are few | Replace the fixed `{"es", "en"}` model table with a look-up in the model registry; a language with no model declines, as today |
| **Translation models** (NLLB-200, MADLAD-400, OPUS-MT, large language models) | many-to-many translation | NLLB-200's weights are non-commercial, as I recall, which matters for bundling; MADLAD-400 and OPUS-MT are more permissive (verify each licence). Coverage of Classical Nahuatl and Classical Mongolian is poor or absent in all; large models do better and unevenly | The Models window should offer them per language pair, with the licence read first, as it does for readers |

---

## 4. Translation and modernisation as generic, chainable steps

### 4.1 What exists

- **Language is resolved per segment already.** `llm/language_policy.py` has one resolver with rungs from the app down
  to the line (`resolve_language`, `resolve_script`, `resolve_direction`, `_segment_rungs`), and a reading can state its
  own language (`ContentRepresentation.language`, `.script`). This is the right foundation and most of the code below
  does not use it.
- **One job does three things.** `translate-transliterate-normalise` (`recipes/jobs.py`) runs the workflow
  `paleo_modernizacion` once per target (`recipes/start.py:42`). The target is a reading level or
  `translation:<tag>`; the prompt is "Translate this page into {language}". It runs per page, names no source
  language, and has no notion of reading from another translation.
- **Two older tools** (`text_translate`, `translate`) take a free-text target that defaults to English.
- **Statements** carry `predicate_verb_en`, `object_phrase_en`, `claim_text_en`: English as a fixed display language.
  Section K of `kg-entities-and-statements.md` replaces these with a `translations` record per target (Steps 9.1 to
  9.4, rows 22.26 to 22.29), not built.
- **The project setting** `source.project.translation-language` ([GAP]) is one language per project, or per folder.

### 4.2 What to specify

1. **Three jobs, not one.** Translate, transliterate and normalise differ in what they take, how they are measured
   and how they are trained. Split the job so each has its own row in the distil registry and its own measure:
   translation by chrF against corrected lines (it needs no tokeniser, so it works for any script); normalisation by
   character error rate against a corrected level; transliteration by exact match, and by rule where a published
   scheme exists.
2. **A step says from what and into what.** *From*: a reading kind and level, and optionally a language ("the
   translation into Spanish"). *Into*: a language tag or a level. The source language is the segment's resolved
   language, never a setting of the step and never a default.
3. **A route is an ordered list of languages.** Nahuatl to Spanish to English is two hops. Each hop writes its own
   reading on the same segment, with `derived_from_representation_id` naming the reading it read, so the Spanish is
   kept, shown, corrected and trained on in its own right. A corrected middle reading marks the readings made from it
   stale (the `of` hash that section K already uses for statements). The Reader's side-by-side view shows the chain.
4. **Direct against pivot is a comparison, not a rule.** The recipe designer's Compare runs the direct model and the
   route on the project's sample lines and shows both. Nothing in code prefers one.
5. **Per segment, for mixed pages.** The step groups a page's lines by resolved language and sends each group with
   its own source language; a line already in the target language is skipped and counted; a line with no known
   language is left out with a reason unless the step says otherwise. A Latin formula inside a Spanish deed, or a
   Nahuatl testament with a Spanish notarial close, is two groups on one page.
6. **A project holds translation languages, plural, each with its route.** This changes the ruling of 2026-11-28 (one
   translation language) and is question 1.
7. **The statement's translation record gains `from` and `via`**: the reading or statement text it was made from, and
   the hops. A statement translated through a pivot says so where it is shown.
8. **Modernisation is normalisation in the segment's own language.** The level prompts name Spanish habits
   ("dha -> dicha", "u/v, i/j and long s", `recipes/start.py:44` to `:53`). The words of what a level means for a
   language belong in that language's profile, beside the review lenses, with a generic text for a language that has
   none. For Chinese, "modernised" may mean punctuation and simplified characters; for Arabic, vocalisation; the
   profile says, the code does not.
9. **Anchors.** A translation or a modernised reading is anchored to its segment. Where a tool can give it, the
   derived reading also stores an alignment to its parent (pairs of character ranges). Deterministic normalisers can
   always give it; for a model's same-language level it can be computed by edit alignment; for a translation the
   line is the unit and no finer alignment is promised.

### 4.3 Where Spanish (or English) is written into code and specs

Engine paths are under `fichero-server/src/fichero_server/`.

| # | Place | What is fixed | One-line fix |
|---|---|---|---|
| 1 | `knowledge/spacy_svo.py:47`, `:104` to `:145`, `:290`, `:345` | models for `es` and `en` only; Spanish *ser* forms; default `language="es"` | the model comes from the registry by the segment's language; language-specific dependency tables become data beside the model; no default |
| 2 | `workflows/tools/extract_svo_only.py:143` | `(model or "es")` | take the language from the cascade; decline when unknown |
| 3 | `knowledge/spacy_ner.py:54` to `:69`, `:214`, `:452` to `:454`, `:516` | label maps and model preference for `en`, `es`; a name-to-code table of Spanish and English words | registry look-up; resolve names through `recipes/names.py`, which already reads CLDR |
| 4 | `workflows/tools/extractors.py:2771` to `:2781` | the page's language is the first two letters of an English name ("German" becomes `ge`, "Dutch" `du`), one value for the whole page | the segment's resolved language tag; this is `kg.lang.statement-keeps-its-language` |
| 5 | `workflows/tools/extractors.py:1650`, `:1788` to `:1796`, `:2175`; `knowledge/svo_quality.py:41` to `:88`, `:348`, `:577` to `:593` | English copula; stop-word lists for English and Spanish; Spanish first-person endings; `_PERSON_LANGUAGES = {"es"}` | function words from the language's data table; a check that needs morphology runs only where a model gives it |
| 6 | `knowledge/dedupe.py:60` to `:100` | Spanish name abbreviations, contractions, titles, and the sound classes of early-modern Spanish | a naming profile per language as data (titles, abbreviations, particles, spelling variants), extended by a project |
| 7 | `workflows/tools/_entity_writer.py:262` to `:268`, `:386`, `:444`, `:643` | honorifics and roles in English and Spanish; the Spanish two-surname rule | the same naming profile |
| 8 | `models/knowledge.py:1943` to `:1968`; `_entity_writer.py:2300`; `extract_svo_only.py:530` | `predicate_verb_en`, `object_phrase_en`, `claim_text_en`, `verb_en`, `object_en` | the `translations` record per target (rows 22.26, 22.27) |
| 9 | `knowledge/readable.py:606`, `:702`, `:820`, `:1093`; `resources/language_tables/` holds `es.json`, `en.json` only | the paragraph falls back to the English table | generate each table from CLDR (row 22.25); an unknown language uses the neutral frame, never English |
| 10 | `resources/default_workflows/paleo_modernizacion.json` | "Modernización (Spanish)", a prompt with *hacer, hijo, dijo, ciudad* | one "Modernise" preset whose words come from the language profile |
| 11 | `resources/default_workflows/paleo_translate_english.json` | target English | one "Translate" preset; the target is the project's |
| 12 | `resources/default_workflows/transcribe_paleography_es_colonial.json`, `_es_moderna.json`, `_en_secretary.json`, `_latin.json` | a workflow per language and period | one workflow and a profile each, as Review already does (`recipes/seed/review-profiles/`) |
| 13 | `recipes/start.py:44` to `:53` | level prompts with Spanish and Latin-script examples | per-language level text in the profile |
| 14 | `recipes/seed/spanish-hands/` | a seeded recipe with Spanish prompts | keep as a named example; no code path may require it (check that none does) |
| 15 | `workflows/tools/text_translate.py:65`; `translate.py:42` | default target English, `en` | no default; the project's target |
| 16 | `workflows/tools/catalogue.py:189`, `:490`, `:540` | prompt built for Spanish; output language defaults to English | the project's description language |
| 17 | `llm/catalogue_lint.py:26` | uncertainty markers for `en` and `es` | markers in the language table |
| 18 | `catalogue_sheet.py:273`, `:330`, `:360` to `:416` | `lang="es"`; header rows fixed to English then Spanish | the template's languages |
| 19 | `recipes/catalogue_step.py:298`, `:347` to `:430` | Spanish year words and "1.918" | the date reader's per-language number words (row 22.4) |
| 20 | `histdate.py:179` to `:199`, `:322`, `:550`, `:586` | month and weekday names for a few languages in code; the year 1752 for the change of calendar; English month names for repairs | month names from CLDR; the calendar change from a table (section 7) |
| 21 | `finddocs/cues.py:20` to `:60` | month names and opening cues for Spanish and English | cues are already rows; move them to data a project extends, months from CLDR |
| 22 | `llm/multilingual.py:17` to `:60` | 21 "supported languages"; hints for Spanish and English | retire in favour of the detector and CLDR (`historical-text-normalization.md` already calls its transliteration table a toy) |
| 23 | `recipes/language_guess.py:36` | function words for a few languages | a detector, or one data file |
| 24 | `retrieval/query_compiler.py:33` | Spanish stop words | the language table |
| 25 | `recipes/discovery.py:967`, `:981` | nine language words for model search | CLDR English names for every tag |
| 26 | `workflows/tools/vision_base.py:1535` and on | `language: str = "en"` on the Apple OCR functions | no default; the caller passes the resolved language (`transcribe.py` already does) |
| 27 | `workflows/tools/text_passes.py:201`; `_entity_writer.py:2162` | Spanish and German quotation marks | CLDR delimiters |
| 28 | App: `Views/Inspector/Artifacts/ArtifactsInspectorPane.swift:33` to `:42` | a fixed list of translation targets | the engine's language list |
| 29 | App: `Views/Workflow/Nodes/NodeConfigs/TranscribeNodeConfig.swift:18` to `:36`, `:128` | fixed locales, a Spanish hint | the engine's list for the chosen reader |
| 30 | App: `Views/Library/Search/SearchSnippetHighlighter.swift:31` to `:42`; `Views/Segments/SegmentsFilterBar.swift:96`; `Views/Reader/Knowledge/DocumentKGWebPane+Route.swift:139` | Spanish and English stop words; default filters `es`, `la`, `Latn`, `ltr`; `<html lang="en">` | from the engine; the pane's language and direction from the content |
| 31 | Specs: `etp.extract.old-spelling-matches-and-is-never-rewritten` lists Spanish variants inline; `kg.lang.translated-by-a-recipe-step` tests "Spanish statements with target `translation:en`"; the part 3 example queries use Spanish labels | examples, which is fine, and the only fixtures | add a second fixture in another script to each acceptance, so the test cannot pass on Spanish alone |

**The pattern that already works:** `recipes/review_profiles.py` picks a profile from the project's language, script,
material and period, and says "No review profile is made for X: the generic review is used". Profiles exist for
Aramaic, Kurrent, Secretary hand, colonial and modern Spanish, Latin and Chinese. Everything in the table should work
the same way: data chosen through the cascade, a generic fallback that says it is generic.

---

## 5. Unicode beyond code points

| Topic | Where Fichero handles it | Where it does not |
|---|---|---|
| **Grapheme clusters** | nowhere in the engine (no use of `\X`, no library) | offsets, truncation of a quotation, the "never cut in the middle of a word" rule, character error rate (a base letter and its combining mark count as two errors) |
| **Normalisation (NFC, NFD)** | 29 engine files call `unicodedata.normalize`, each for its own purpose; `transcription_accuracy.py` and `text_passes.py` use NFC; search and entity keys use NFD and NFKD folds | no single fold; no rule that a stored reading is never normalised; no map from a folded string back to raw offsets. `historical-text-normalization.md` records this as a GAP since July |
| **Historical characters: long s, abbreviation marks, MUFI** | private-use characters and declared signs are specified and partly built (`languages-scripts-signs.md`, "Signs without characters"; `models/signs.py`; pinned on a real MUFI page); Junicode is the font | NFKC/NFKD turns long s into s and destroys ligatures, and several folds use NFKD, so it must never touch a stored reading; MUFI private-use characters have no fold to a base letter for matching |
| **Script detection (ISO 15924, the Script property)** | `language_policy.script_of_text`, `resolve_script`; ISO 15924 names seeded (`recipes/seed/iso15924.txt`) | detection is by the first word of a character's Unicode name, which is approximate (Common and Inherited characters, Han against Japanese text); no per-run script for a mixed line |
| **Bidirectional text (UAX #9)** | direction is stored and resolved (`resolve_direction`, `first_strong_direction`); the spec rules that stored text is in reading order and bidi is a display rule | a generated paragraph that sets a right-to-left name inside a left-to-right frame needs directional isolates around the inserted words; I found no line or test for it. The KG web pane hard-codes `lang="en"` and no `dir` |
| **Line breaking and word boundaries (UAX #14, #29)** | `text_separates_words` and `recipes/seed/scripts-without-word-spaces.txt` tell the code a script has no spaces | nothing segments such text. Word error rate, search snippets, the "whole word" grounding rule, stop-word tests and the "Find Words" level all assume spaces. Thai, Lao, Khmer, Myanmar, Chinese, Japanese and Tibetan need a dictionary or model segmenter |
| **CLDR** | language and script names, autonyms, likely scripts (`recipes/names.py`); R45 makes it the base of the paragraph's frame | month names, number words, list patterns, quotation marks and date order are still written in code (section 4.3, rows 19 to 21, 27) |
| **Transliteration for matching** | `EntityName.romanized` exists; `anyascii` is a declared dependency | `anyascii` is imported nowhere. No name form gets a romanised key, so the same person in Cyrillic and Latin letters is two entities. `histnorm.transliteration.romanization` is a GAP |

**Recommended, in order.** (1) State the offset unit and pin it with a test on both sides of the contract. (2) Build
the one fold with its offset map and move every caller to it. (3) Take graphemes and the Script property from the
`regex` package, which is small and gives both. (4) For word boundaries in scripts without spaces, measure two
options before choosing: ICU through PyICU (the standard answer; it adds a native library to the bundle) and the
platform's own tokenizer reached from the app, which would break "the engine owns the logic". This choice is one
where an independent opinion would help. (5) A romanised key per name form, labelled with the scheme that made it, as
a matching key only and never shown as the name. `anyascii` is lossy and follows no published scheme; ICU transforms
are the better source if ICU is taken in step 4.

---

## 6. Dates

### 6.1 What exists, and it is three models

1. **The document's date** (`histdate.py`, 1,407 lines; tools `date_extract`, the preset "Work Out Dates").
   `HistoricalDate`: the words as written, a Julian Day Number range, the calendar, the precision, the source,
   a confidence, a display form. Calendars through `convertdate` and `jdcal`: Gregorian, Julian, French Republican,
   Hebrew, Islamic. Regnal years and era names are data tables. Feast days are data
   (`recipes/seed/feast-days.yaml`, names in several languages, movable feasts from Easter). Three states are kept apart:
   dated, the document says it is undated, nothing found. This is good work and the right core: an integer day
   number for order, the words kept, a range for imprecision.
2. **A statement's date** (`models/knowledge.py`): `time_start` and `time_end` as ISO strings, `time_precision`, and
   `date_values`, a list of `EvidentialDateRange` (start, end, open ends, circa, precision, historical or
   astronomical year numbering, basis, confidence, a character span). The gate `check_claim_date` accepts only four
   digits for a year, assumes Gregorian and cannot hold a year before 1.
3. **The catalogue's date** (`recipes/catalogue_step.py`, `catalogue_sheet.py`): an EDTF string built and read by
   regular expressions, for the simplest forms only.

The specs already plan the repair of the second (`etp.statement.a-date-keeps-its-words-precision-and-calendar`,
`etp.extract.dates-are-read-from-words-and-calendars`, row 22.4; `kg-confidence-and-provenance.md` section H and
Steps 2.1 to 2.4). They do not say that the three become one.

### 6.2 Gaps

- **One value type.** A date anywhere in Fichero should be one record: the span of the words (the anchor); the
  calendar it is written in; its parts in that calendar; the earliest and latest day as day numbers; the EDTF form,
  derived; the precision; *uncertain* and *approximate* as two separate marks (EDTF's `?` and `~`; today only
  `circa`); the basis (stated, inferred from the volume, inherited from the document); and what read it. The
  document date, the statement date and the catalogue date become three uses of it.
- **When a place changed calendar.** The code has a flag, `assume_julian`, that a person sets on the tool, and the
  year 1752 written into one branch (`histdate.py:322`), which is England's. Spain, Portugal and most of Italy
  changed in October 1582, France in December 1582, Spanish America in 1583 to 1584, the Protestant German states in
  1700, Britain and its colonies in 1752, Sweden in 1753, Russia in 1918, Greece in 1923. This is a table of
  jurisdiction and date, resolved through the cascade like language (a project or a folder says "written in the
  Spanish Indies"), and between the first and last adoption a converted date is a proposal that says which rule it
  used. Published tables exist; the licence of each should be read before one is copied.
- **When the year began.** `year_start_march` is a second flag, for the English style only. Years began on 1 January,
  25 March, 25 December, at Easter (France before 1564) or on 1 September (the Byzantine style) depending on place
  and period. The same table should carry it.
- **Hijri.** `convertdate`'s Islamic calendar is the arithmetic one. A date observed by the moon can fall a day or
  two either side. A converted Hijri date should carry that as its range, and a weekday in the text, when given,
  narrows it.
- **Calendars that need tables, not arithmetic.** Chinese, Japanese, Korean and Vietnamese dates (an era name, a
  year, a lunar month, sometimes a sexagenary day) convert only through tables of new moons and leap months. The
  code has two era names (Kangxi, Qianlong) and gives a year. Academic conversion tables exist (Academia Sinica's and
  the Dharma Drum authority database are the ones I know of; I have not checked their licences). The Tibetan and
  Mongolian sixty-year cycle, and Mesoamerican year counts whose correlation scholars still dispute, should be *kept
  as written with a proposed year range and its reason*, never silently converted.
- **Regnal years.** Five English monarchs are in the table, and a regnal year is counted from the accession year,
  though it ran from the accession day. Year precision with a lowered confidence is an honest stopgap. Reign dates
  for any realm can be imported from Wikidata as data, with their source, and a project adds its own (a viceroy, a
  bishop, a khan).
- **Other reckonings.** The Roman calendar (kalends, nones, ides), indictions, Anno Mundi, the Spanish Era (38 years
  ahead, used into the fourteenth century), Coptic, Ethiopian, Persian. `convertdate` covers several of these
  already; each is a small adapter behind the one reader.
- **EDTF.** There is no validator and no parser for the full grammar (unspecified digits such as `175X`, sets,
  seasons). One should be chosen or written and pinned by the specification's own examples. I am not sure which
  Python EDTF library is maintained well enough to bundle.
- **Number words and month names** are in code for a few languages (section 4.3, rows 19 and 20). The spec already
  says per-language data seeded from CLDR and extended by a project. One caution: CLDR gives rules for *writing* a
  number in words; reading one back needs the inverse built from those rules, and historical forms ("mill
  setezientos") need the project's additions and the spelling fold.
- **The RDF form.** The mapping writes bounds as `xsd:dateTime` in the Gregorian calendar so one query can order every
  date. That is fine, with two notes for the mapping's reviewers: years before 1 need care in `xsd:dateTime`, and the
  day number should also be exported, since it is the value Fichero actually sorts by.

---

## 7. The working levels, reviewed together

**Entities and names.** Extraction today is a language model plus spaCy's small models for two languages. R43 makes
it a model with a review model, and that is right. The split of one person into about nineteen entities is three
missing things at once: mentions inside a document are not linked (row 22.17, [GAP]); the spelling key is Spanish-only
code (`dedupe.py`); and resolution across a folder is proposals nobody has yet been shown in bulk. Two additions to
the design:

- *Name parts are an open, typed list.* `etp.statement.names-have-parts-and-a-short-form` names honorific, given
  names, surnames, particle and epithet. That is a European shape. Add, as types a profile may use: patronymic and
  matronymic (Russian, Icelandic, Arabic *ibn* and *bint*), clan or lineage name (Mongolian), teknonym (Arabic
  *kunya*), courtesy and art names (Chinese), religious and regnal names, and a baptismal name beside a calendrical
  or indigenous one (Nahua people in colonial records). The order of parts and what the short form is come from the
  profile.
- *A measure for splitting and lumping.* The benchmark should report, on the gold pages, entities per real person and
  people per entity (a clustering score such as B-cubed), per language. That number is the ratchet for #8183.

**Places.** The owner's order of authorities (Wikidata, FactGrid, Getty TGN, World Historical Gazetteer, then
Pleiades and GeoNames kept) is sound, with Linked Places as the exchange form. Two things to add: regional historical
gazetteers behind the same interface (for the owner's own material, HGIS de las Indias; for China, CHGIS; I did not
check either one's licence or interface), and the rule that a place's name on the page is linked as written, with
the modern name only as the authority's label.

**Dates.** Section 6.

**Statements and relations.** The shape is right. The risk is order: about eighty rows are queued before the
paragraph is trustworthy, and the benchmark that would show whether each row helps is not yet built. Build the
measure first.

**What else is missing.** Checked against the list in the brief:

| Topic | In the specs | Missing |
|---|---|---|
| Events and roles | yes (`etp.statement.an-event-with-roles-is-the-shape`) | "no value" and "unknown value" for a role |
| Quantities, money, measures | yes (`etp.extract.amounts-and-totals-are-cross-checked`; unit systems as data) | conversion between systems and over time is rightly refused; a project's exchange rates as dated, sourced statements would allow sums across currencies later |
| Titles and offices | "kinship and office are relations, never parts of a name" | an office held over a span (from, until, succeeded) as a kind of event with a list of holders; needed for regnal dating too |
| Kinship | relations with inverses | the rule table (section 2.3, item 4); derived kin (grandparent, cousin) as queries, never stored |
| Uncertainty | three separate figures (extraction, corroboration, a person's decision) in `kg-confidence-and-provenance.md` | uncertainty of *identity* ("probably the same Juan") is a proposal state only; it should be exportable as such |
| Contradiction | `contradicts` links, row 22.18, the disagreement view (row 22.41) | constraints as data (section 2.3, item 3) |
| Versioning of interpretations | statements are versioned (row 22.42); the hermeneutic links are "typed, owned and versioned" ([GAP], #7029) | a reading that rests on a statement should say which version, and be marked when that statement changes, as a span is when its page changes |
| Absence and silence | provenance gaps in a chain (`fichero:ProvenanceGap`) | none |
| Quotation inside quotation | the attribution chain with roles | none in the design; untested on real pages |
| Groups and counts | `etp.statement.a-generic-group-is-kept-and-marked` | none |
| The sources' own time words | not found | "in the time of the old governor", "before the flood": a relative date that orders two events without dating either. EDTF cannot say it; a before/after relation between events can |

---

## 8. Training at any level

| Level | Step (job) | Trainable today | What is missing |
|---|---|---|---|
| Page (image) | prepare-the-image, split-pages | no; no model | nothing to train |
| Page (script) | find-the-script | no ("not built yet") | a small classifier; the labels are the project's stated script per segment |
| Region | find-regions | **yes**: YOLO on this Mac (`training/yolo_local.py`) | |
| Line (shape) | find-lines, refine-shapes | no | a Kraken segmentation trainer; corrected lines are already stored |
| Line (text) | read-a-line, read-a-page | **yes**: Kraken here or on Hugging Face Jobs; a vision LoRA, never yet trained on real pages | |
| Line (review) | correct | no (#4642) | pairs of (draft line, corrected line) exist as soon as a person corrects; `training/line_pairs.py` is there; no trainer is offered |
| Token, sign | find-signs, identify-signs | no | |
| Line (level) | normalise / modernise | no | pairs of (as written, corrected level) per language |
| Line (language) | translate | no | pairs of (source line, corrected translation), which Step 9.4 already calls training rows for statements; none for lines |
| Entity | find-names-tag-words | the spaCy trainer exists (`training/spacy_names_local.py`); no action starts it (#5536) | the action, and a base model for a language spaCy lacks |
| Entity (same person) | coreference, resolution, linking | no; specified (`kg-confidence-and-provenance.md`, Step 8.6: pairs from merges, splits and confirmed links) | the trainer |
| Statement | find-statements | no; specified (Step 8.5, 8.7: a small language model taught by an adapter) | the set writer and the trainer |
| Statement (review) | check | "nothing to distil" in the registry | this is wrong under the owner's ruling: the review model's keep, fix and reject verdicts, corrected by a person, are a training set like any other |
| Statement (translation) | translate-statements | no | Step 9.4 |
| Dates, places | work-out-dates, place-in-a-gazetteer | rule-based; `training/tune_places.py` exists | a date reader is better as rules and tables; nothing to train |
| Embedding | make-a-vector | "chosen, not trained" | fine for now |

So: **two levels of about twenty.** What every row needs is the same four things, already built once for Read a Line:
corrections stored as pairs, a held-out part, a measure that belongs to the step, and the gate. The distil registry
(`recipes/jobs.py`, `DISTIL`) is the right home. Its "why not" sentences for `check`, `translate-transliterate-normalise`
and `find-statements` should change from "not built yet" to a named teacher, student, trainer and measure, one step
each.

Two cautions. First, a model trained on one project's corrections for a language with little data will overfit to
that scribe; the held-out pages must come from different documents. Second, "trainable at any level" needs the
training row to carry its level and its anchor, so the same corrected page yields line pairs, name spans and
statement labels; `formats-and-training.md` should say that one export gives all of them.

---

## 9. Proposed spec changes and builder steps

Each step is about a day, engine before app, with the app half in the same step or the next. "Amends row N" means it
changes a row of the umbrella's build order (`kg/entities-things-and-places-4-stages-and-steps.md`) and adds none. A step
marked **Q** waits for an owner answer (section 10). Spec paths are under `docs/contributor_manual/specs/`.

### Stage A: measure first

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| A1 | The benchmark reports, per language: entity clustering (entities per person, people per entity), statement parts found, anchors that cut their own words, dates read | the queued all-languages benchmark spec; `kg/entities-things-and-places-1-…md` (`etp.extract.statements-are-scored-part-by-part`) | `test_benchmark_reports_every_measure.py` on a fixture of three languages | a baseline file per measure and language; a number may only improve (the form of `scripts/check_coverage_ratchet.py`) |
| A2 | A check that counts language-specific literals in code: the files of section 4.3 are the allowlist, and the count per file only goes down | `harness/` (a new ratchet line in the spec that owns checks); `source/languages-scripts-signs.md`, new behaviour "no code names a language" | `test_check_language_literals.py` (a planted Spanish word list is caught) | the check itself |

### Stage B: text and anchors

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| B1 | An offset counts Unicode code points of the stored reading, with no normalisation; the contract says so; the app converts in one place | `source/source-model.md` (anchors); amends row 22.3 | `test_span_offsets_are_code_points.py`; `SpanOffsetConversionTests.swift` (combining marks, a character outside the BMP, right-to-left text) | A1's "anchors that cut their own words" at 100 per cent |
| B2 | One fold with a map back to raw offsets; stored readings are never normalised | `source/historical-text-normalization.md` (`histnorm`, the foundation line) | `test_fold_maps_back_to_raw.py` (property test) | direct `unicodedata.normalize` calls outside the module: 29 files, only down |
| B3 | Graphemes and the Script property from one module; script per run of a line | `source/languages-scripts-signs.md`, new section "Text boundaries" | `test_text_boundaries.py` (Devanagari, Arabic, Thai, Han with kana) | |
| B4 | Word boundaries for scripts without spaces: two options measured, one chosen (second opinion wanted) | the same section | the benchmark's rows for Thai, Khmer, Chinese, Japanese | A1 |
| B5 | A derived reading stores an alignment to its parent where the tool can give one; a span found on a derived level is mapped or refused | `source/readings-and-apparatus.md`; amends row 22.3 | `test_derived_reading_alignment.py` | count of statements anchored on a derived level: 0 |
| B6 | A romanised matching key per name form, with its scheme; never shown as the name | `source/historical-text-normalization.md` (`histnorm.transliteration.romanization`) | `test_name_matches_across_scripts.py` (Cyrillic and Latin; Arabic and Latin) | A1's clustering score |
| B7 | Directional isolates around inserted words in the paragraph; the web pane takes language and direction from its content | `kg/kg-paragraph-realisation.md` | `test_paragraph_isolates_mixed_direction.py`; a Swift snapshot | |

### Stage C: language from the library

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| C1 | Extraction takes each segment's resolved language; the two-letter truncation and the `"es"` defaults go | `kg/kg-entities-and-statements.md` Step 9.1; amends row 22.26 | `test_statement_language_is_its_segments.py` (already named), with a mixed-language page | A2 |
| C2 | Parser and tagger models come from the model registry by language; no fixed table | `kg/kg-entities-and-statements.md`, section A | `test_parser_tier_declines_without_a_model.py`, `test_parser_tier_uses_registry.py` | A2 |
| C3 | A language data file holds: function words, spelling variants, uncertainty markers, quotation marks; generated from CLDR where CLDR has it | `kg/kg-paragraph-realisation.md` Step 2.1; amends rows 22.24, 22.25 | `test_language_table_is_complete_or_says_what_is_missing.py` | A2 |
| C4 | A naming profile per language as data: titles, abbreviations, particles, typed parts, order, the short form; a project extends it | `kg/project-gazetteer-and-names.md`; `etp.statement.names-have-parts-and-a-short-form` | `test_naming_profile_is_data.py` (Spanish, Arabic, Chinese, Russian fixtures) | A1 clustering; A2 |
| C5 | The level texts and the transcription presets become profiles; one Modernise and one Translate preset | `source/source-model.md` (the outputs table); `source/models-chains-and-projects.md` | `test_no_preset_names_a_language.py` | A2 |
| C6 | Catalogue sheet, catalogue prompt, lint markers and document cues take the project's languages | `source/catalogue-export.md`; `source/finding-documents.md` | existing catalogue tests with a French template | A2 |
| C7 | App: language lists, the filter bar's defaults, the search highlighter, from the engine | `source/languages-scripts-signs.md` (behaviours for the app) | Swift unit tests per view | A2 (the check also reads Swift) |

### Stage D: translation as a chain

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| D1 **Q1** | Spec: a project's translation languages, each with a route; three jobs (translate, transliterate, normalise); a step says from what and into what | `source/models-chains-and-projects.md` (`source.project.translation-language`, `source.recipe.into-what-is-a-multi-select`); `source/recipes-run.md`; `kg/kg-entities-and-statements.md` section K | spec only | |
| D2 | Translate runs per segment group with the resolved source language; same-language lines skipped and counted; a translation is a reading on its line with its parent named (read "on its clause's line range": `kg.lang.translation-follows-clause-alignment`) | as D1 | `test_translate_is_per_segment_language.py` (a Latin formula in a Spanish page) | share of translation readings with a parent and a language: 100 per cent |
| D3 **Q1** | A route of two hops: each hop kept; a corrected middle reading marks what was made from it stale | as D1 | `test_pivot_route_keeps_every_hop.py` | |
| D4 **Q1** | The statement's translation record gains `from` and `via`; amends rows 22.26, 22.27 | `kg/kg-entities-and-statements.md` section K | `test_statement_translation_record.py` (already named) | |
| D5 | The translation measure (chrF on corrected lines) and Compare for direct against a route | `compute/training-and-evaluation.md` | `test_translation_measure.py` | A1 gains a translation row |
| D6 **Q1** | App: languages and routes in the Inspector and in "Into what"; the chain side by side in the Reader | `source/recipe-designer.md`; `source/readers.md` | Swift tests for the chooser and the side-by-side | |

### Stage E: dates

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| E1 | One date value for documents, statements and the catalogue: the words and their span, calendar, parts, day-number range, EDTF, precision, uncertain and approximate, basis | `kg/kg-confidence-and-provenance.md` section H; amends row 22.4 | `test_one_date_value.py`; EDTF's own examples as fixtures | parsers of date strings outside the module: only down |
| E2 | When a place changed calendar and when its year began, as a table resolved through the cascade; a converted date between first and last adoption is a proposal with its rule | `source/historical-text-normalization.md` (dates); `kg/kg-confidence-and-provenance.md` Step 2.4 | `test_calendar_change_by_place.py` (5 October 1582 does not exist in Castile; 11 February 1731 Old Style is 22 February 1732) | the benchmark's date row |
| E3 | Month names and number words per language as data, with the inverse reader | amends row 22.4 | `test_dates_from_words_and_calendars.py` (already named) in six languages | date row |
| E4 | Hijri with its range; a weekday narrows it; the Roman calendar, the Spanish Era, indictions as adapters | as E1 | fixtures with known conversions | date row |
| E5 | Table calendars (Chinese eras first) behind one interface; what cannot be converted is kept as written with a proposed range (licence read first) | as E1 | `test_era_dates_from_tables.py` | date row |
| E6 | Reign and office tables imported from Wikidata as sourced data; a project adds its own | `kg/kg-enrichment.md` | `test_regnal_year_from_table.py` | |
| E7 **Q6** | App: a date's Inspector shows the words, the calendar, the conversion and its rule, and lets a person correct each | `kg/kg-entity-inspector.md` | Swift tests | |

### Stage F: the statement layer and linked data

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| F1 **Q5** | The graph has layers (confirmed, proposed, imported, historian) as named graphs; a bare triple only for a confirmed, stated, affirmed statement | `kg/kg-store-and-query.md` section G; part 3, "Data model as RDF" | `test_unconfirmed_is_never_asserted.py` | every served example runs (`test_every_sparql_example_runs`, already named) |
| F2 | A role may hold "none, the source says so" or "not named" | part 1, "The shape of a statement" | `test_role_no_value_and_unknown_value.py` | |
| F3 | A statement or entity added by a person: the same shape, the anchor asked for, "from no page" an explicit value | part 1; `kg/kg-tables.md` | `test_hand_made_statement_anchor.py`; a Swift test of the sheet | statements with neither an anchor nor "from no page": 0 |
| F4 | Constraints on relation types and kinds of event as data; violations are proposals (generalises row 22.18) | `kg/ontological-layer.md`; part 1 | `test_constraints_are_data.py` | |
| F5 | Inverse and symmetric relations materialised from a table when the graph is built | part 3 (the relation row) | `test_inverse_relations_in_graph.py` | |
| F6 | Wikidata import keeps qualifiers, references and rank | `kg/kg-enrichment.md` section A | `test_wikidata_import_keeps_qualifiers.py` on a recorded answer | |
| F7 **Q3** | An export a Wikibase can load, with the folio and quotation as the reference; sample files | `export/exporter.md`; `kg/kg-enrichment.md` | a round-trip fixture | |
| F8 | The reconciliation protocol named and versioned; Fichero serves it for its own project | part 3 (`etp.authority.one-interface`) | `test_reconciliation_service_contract.py` | |
| F9 | A SHACL shape per export profile, checked in tests | `export/open-standards-profile.md` | shapes run on the fixtures | |
| F10 | A vocabulary brought in: a SKOS file as a category tree, a relation list with inverses, each with its source | `kg/ontological-layer.md` | `test_skos_import_is_a_tree_with_a_source.py` | |
| F11 **Q2** | "Hermeneutic" means one thing in every spec | `kg/hermeneutic-layer.md`; `ui/write-layer.md` | a word check | |

### Stage G: training

| # | Step | Spec file | Test | Ratchet |
|---|---|---|---|---|
| G1 | The distil registry names teacher, student, trainer and measure for review, normalise, translate, names, statements, same-person; one export gives rows at every level, each with its anchor | `compute/distillation.md`; `source/formats-and-training.md` | `test_every_model_step_has_a_method_or_a_reason.py` | steps with "not built yet": only down |
| G2 to G7 | One trainer per step, in the ruled order: review, names (start the spaCy trainer that exists), normalise, translate, statements, same-person | `compute/jobs-and-fine-tuning.md` | each: a tiny set trains, is measured, and the gate answers | A1 |

**Approved and open (#8183, after the second review of 2026-12-19).** A step marked **Q** waits for the owner's
answer to that question and is not built before it: D1, D3, D4, D6 (Q1), F11 (Q2), F7 (Q3), F1's default graph (Q5), E7's
display of a conversion (Q6). F3 does not wait for Q4: `kg/kg-tables.md` already says a hand-made claim may have
no source and is flagged (`kg.tables.claim.create.source-optional-flagged`); F3 completes that line with
`kg.tables.claim.unsourced-is-never-an-attestation`. Every other step is approved for building on the manager's authority, which section 10
names (the offset unit, the fold, the segmenter after measurement, the registry look-ups, the date value type,
constraints as data); each is written as a behaviour in the spec its row names, and the umbrella's build order points
to those behaviours. The second review's contracts (evidence anchors, graph projection, the statement's independent
fields, the date value, translation routes) must land in their specs before B1, E1, F1 and D2 start.

**Order.** A, then B1 and B2, then C1 to C4 in parallel with E1 and F1, then D, then the rest. A1 and A2 come first
because every later step is judged by them.

---

## 10. Questions for the owner (six)

1. **Several translation languages and routes per project?** The ruling of 2026-11-28 is one translation language.
   Recommended: a list, each with an optional route (Nahuatl, then Spanish, then English), every hop kept and shown.
2. **Is "hermeneutic" the historian's interpretation everywhere?** Recommended: yes; extraction is called extraction.
   (Step F11.)
3. **Should Fichero write an export that loads into a Wikibase, FactGrid or Wikidata?** It publishes people found in
   archives. Recommended: yes for a project's own Wikibase and FactGrid, behind the rights check; nothing to Wikidata
   itself without a separate decision.
4. **May a person add a statement with no page behind it?** (Already answered by `kg/kg-tables.md`,
   `kg.tables.claim.create.source-optional-flagged`: yes, flagged; kept here for the record.) Recommended: yes, marked "from no page", never counted as
   an attestation.
5. **Named graphs as layers, with the confirmed layer as the default a query sees?** Recommended: yes. It means the
   two example queries that ship today return fewer rows until statements are confirmed. Until answered, the
   default is the union of the `asserted`, `claims` and `mentions` graphs (`kg.sparql.named-graphs-are-fixed`); the
   typed-role rule for bare triples (`kg.sparql.assertions-come-from-typed-roles`) does not wait for this answer.
6. **A converted date between calendars: shown converted, or as written with the conversion beside it?** Recommended:
   as written first, the conversion beside it with its rule, everywhere including the paragraph.

Decisions the manager can take without the owner: the offset unit, the fold, the choice of segmenter after
measurement, the registry look-ups, the date value type, constraints as data.

## 11. Where a second, independent review would help

- The word-boundary choice for scripts without spaces (step B4), since it adds a native library or bends "the engine
  owns the logic".
- The date model (section 6), by someone who knows East Asian and Islamic chronology; my account of the conversion
  tables is from memory.
- The layers-as-named-graphs design against the CIDOC-CRM mapping, which already awaits its second review (R41); the
  two should be read together.
- The naming-profile part types (section 7), against real records in Arabic, Chinese and Mongolian.
