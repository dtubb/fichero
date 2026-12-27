# Entities, things and places, part 4: the Alpha order, the stages and the steps — Design Spec (#7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places-4-stages-and-steps.md
> Superseded in part 2026-12-22 (#8479): the generic-graph build order in `kg/generic-graph.md` re-orders and adds steps for events, roles, type records, dates and migration; where the two disagree that order governs.
> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 4 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

## The stages and the steps

### The statements lane: the plan (#8183, audited 2026-12-20)

The statements lane builds rows 22.1 to 22.27 and the engine half of 22.42 and 22.74: the shape, the anchors, the
checks, the extraction, the review and the paragraph. Rows 22.28 to 22.81 (translation, the recipe's stages, the
views, the outputs, the automatic run, the queue, Read the Graph, biographies, render-review-repair) belong to the
other lanes the Alpha order names and keep their steps' text below.

**What the audit found.** Every [GAP] and [PARTIAL] line of parts 1 and 2 was checked against the engine, the app and
their tests at integration `7fd9be1723`. One line is built whole: `etp.para.the-renderers-own-repairs`, now [OK]
(`fichero-server/tests/unit/knowledge/test_paragraph_repairs.py`). In part 1, 31 lines are built in part and 37 are
not built. In part 2, 28 are built in part and 38 are not built. Each line built in part now says what is built, with
its test, and what is not. Of the test files Stage 11 names, three exist: `test_paragraph_repairs.py` (Step 11.8, all
green), `test_paragraph_attributes_by_default.py` (Step 11.22, in part) and `fichero-server/tests/unit/kg/test_review_queue.py`.
That last file pins the same-entity pairs of an older spec, not Step 11.65. Nothing in Steps 11.1 to 11.92 is
skipped as already built.

**The plan.** One step a day, in this order. Each step lists its lines, the files it touches (engine paths under
`fichero-server/src/fichero_server/`), its test and the issue it cites. A step builds only its lines, and its test
is red before the change. The order is the review's (`agent-work/reviews/kg-languages-review-2026-12-19.md`,
section 9: measure first, then anchors, then the shape) over the "Waits for" column of the Alpha order.

| Day | Step | Lines | Files | Test | Issue |
|---:|---|---|---|---|---|
| 1 | The scorer scores by part, by language and by genre, with cost, time and the ten-page note | `etp.extract.statements-are-scored-part-by-part` (on `kg.teach.statements-set-and-scorer`) | `knowledge/statements_scorer.py` | test_statement_scorer.py | #7943 |
| 2 | The gold set: domains, languages, a held-out third, its credits (R46) | `etp.extract.gold-set-spans-domains-and-languages` | `fichero-server/tests/fixtures/` (new gold folder), a coverage reader | test_gold_set_coverage.py | #7943 |
| 3 | Offsets are code points; the app converts in one function | `etp.statement.anchor-offsets-are-half-open-code-points` | `core/utf16_offsets.py`, `models/anchors.py`, `ReaderMark.swift`, `InspectorStatements.swift`, `ClaimSourceRequest.swift` | test_anchor_offsets_are_code_points.py, SpanOffsetConversionTests.swift | #7939 |
| 4 | A quotation is checked exactly; ambiguous and unplaced are outcomes | `etp.statement.quotation-is-checked-exactly`, `etp.statement.ambiguous-and-unplaced-are-outcomes` | `workflows/tools/extractors.py` (`_fuzzy_anchor`), `models/knowledge.py` | test_quotation_is_checked_exactly.py, test_anchor_outcomes.py | #7939 |
| 5 | A claim's evidence is an ordered list of anchors, and so is each component | `etp.statement.evidence-anchors-are-ordered` | `models/knowledge.py`, `models/anchors.py`, `workflows/tools/extractors.py`, a migration | test_evidence_anchors_are_ordered.py | #7939 |
| 6 | Page-only claims migrate; the mention index is rebuilt from the record | `etp.statement.page-only-claims-migrate`, `etp.statement.mention-index-is-not-the-evidence` | `db/migrations/`, `db/__init__.py`, `knowledge/rebuild.py` | test_page_only_claims_migrate.py, test_mention_index_rebuilds_from_record.py | #7939 |
| 7 | An anchor names its reading and is carried by characters (`readings.replace_stretch`, today called only by tests) | `etp.statement.anchor-names-its-revision` | `models/readings.py`, `actions/page_text_cache.py` | test_anchor_names_its_revision.py | #7939 |
| 8 | Polarity, modality and the evidence state: five fields that never stand in for one another | `etp.statement.five-independent-fields`, `etp.statement.modality-is-its-own-value`, `etp.statement.a-denial-is-kept-and-is-not-a-rejection` | `models/knowledge.py`, a migration, the claim routes | test_statement_five_fields.py, test_modality_values.py, test_denial_is_not_rejection.py | #7937 |
| 9 | An event with roles; evidence and reading as two layers | `etp.statement.an-event-with-roles-is-the-shape`, `etp.statement.evidence-and-reading-are-two-layers` | `models/knowledge.py`, a migration | test_event_roles_shape.py, test_statement_evidence_and_reading.py | #7937 |
| 10 | Who says so: the reporter step with its span, a step per voice | `etp.statement.who-says-so-is-a-named-field` | `workflows/tools/_entity_writer.py` (`_detect_speaker` and the chain it writes) | test_reported_speech_fills_attribution.py | #7937 |
| 11 | The graph projection is a function of the five fields (the default graph a query sees waits for Q5) | `etp.statement.graph-projection-is-deterministic` | `knowledge/triples.py` | test_graph_projection.py | needs an issue |
| 12 | Grounding by offsets replaces the share-of-words gate | `etp.extract.grounding-is-a-verbatim-slice-with-offsets` | `knowledge/svo_quality.py`, `workflows/tools/extractors.py` | test_grounding_by_offsets.py | #7939 |
| 13 | Old spellings match by listed variants and are never rewritten | `etp.extract.old-spelling-matches-and-is-never-rewritten` | `workflows/tools/extractors.py`, a variant list per language under `resources/` | test_grounding_spelling_tolerance.py | #7939 |
| 14 | One date value | `kg.qualifier.date-value-*` in `kg/kg-confidence-and-provenance.md`, `etp.statement.a-date-keeps-its-words-precision-and-calendar` | `models/knowledge.py`, `histdate.py` | test_statement_dates_shape.py | #7940 |
| 15 | Dates from words and calendars; the four-digit gate removed | `etp.extract.dates-are-read-from-words-and-calendars` | `histdate.py`, month names and number words per language under `resources/`, `workflows/tools/extract_all.py` | test_dates_from_words_and_calendars.py | #7940 |
| 16 | An amount in its parts, in a declared unit system | `etp.extract.amounts-and-totals-are-cross-checked` (parts) | `knowledge/units.py` | test_amount_cross_checks.py (parts) | #7941 |
| 17 | Words against figures, lines against the stated total | `etp.extract.amounts-and-totals-are-cross-checked` (checks) | `workflows/tools/consistency_check.py`, `knowledge/units.py` | test_amount_cross_checks.py | #7941 |
| 18 | A living person is not sent to a model unasked | `etp.extract.a-living-person-is-not-sent-unasked` | `workflows/tools/extract_all.py`, `models/rights.py`, the Waiting for You list | test_living_person_check_in_extraction.py | #7942 |
| 19 | The model extracts into the shape: one versioned schema and prompt | `etp.extract.a-model-extracts-into-the-shape` | `workflows/tools/extract_all.py`, `workflows/tools/extractors.py` | test_extraction_schema_shape.py | #7945 |
| 20 | The same path for every language and script | `etp.statement.the-shape-is-language-neutral` | `knowledge/svo_quality.py`, `knowledge/_common.py` | test_shape_is_language_neutral.py | #7945 |
| 21 | People and places as worded; status; a person listed as property | `etp.extract.people-and-places-as-worded`, `etp.statement.status-and-occupation-as-worded`, `etp.statement.a-person-listed-as-property-is-never-a-link-of-a-chain` | `workflows/tools/extract_all.py`, `workflows/tools/_entity_writer.py` | test_extraction_people_and_places.py, test_status_as_worded.py, test_person_listed_as_property.py | #7946 |
| 22 | Things as worded and valuations; an image is a thing (waits for row 10's kinds) | `etp.extract.things-as-worded-and-valuations`, `etp.statement.an-image-is-a-thing-apart-from-whom-it-shows` | `workflows/tools/extract_all.py`, `knowledge/units.py` | test_extraction_things_and_valuations.py, test_image_is_a_thing.py | #7947 |
| 23 | The document's own facts and its label | `etp.extract.the-documents-own-facts-give-the-source-a-label` | `workflows/tools/extract_all.py`, `knowledge/readable.py` | test_document_facts_and_source_label.py | #7948 |
| 24 | Genres as an open list with guidance; no code branches on one | `etp.extract.genres-are-guidance-on-an-open-list` | `models/knowledge.py` (`SourceGenre` as the seed), the prompt builder | test_genres_are_open_guidance.py, test_no_code_branches_on_a_genre.py | #7949 |
| 25 | The review model judges a page's statements in one call; its provenance | `etp.extract.a-review-model-judges-each-statement-by-page`, `etp.extract.provenance-says-proposer-reviewer-and-reason` | a review step beside `workflows/tools/extract_all.py`, `models/knowledge.py` | test_review_stage_by_page.py, test_statement_provenance_of_review.py | #7824 |
| 26 | The parser tier's faults mended | `etp.extract.the-parser-tier-is-an-optional-proposer` | `knowledge/spacy_svo.py` | test_parser_tier_shape.py | #7823 |
| 27 | Short mentions linked as proposals across a document and a folder | `etp.extract.mentions-in-one-document-are-linked-as-proposals` | `knowledge/spacy_ner.py`, `knowledge/dedupe.py` | test_mentions_linked_as_proposals.py | #7951 |
| 28 | Once-only events that disagree are proposed | `etp.extract.once-only-events-that-disagree-are-proposed` | `api/routes/kg/claim_analysis.py`, a seeded list | test_once_only_contradictions.py | #7952 |
| 29 | A changed extractor keeps what was decided | `etp.extract.a-changed-extractor-keeps-what-was-decided` | `workflows/curation_guard.py` | test_reextraction_keeps_decisions.py | #7953 |
| 30 | The run says its model, its cost and its fit | `etp.extract.the-run-says-its-model-its-cost-and-its-fit` | `recipes/start.py`, `recipes/cloud_cap.py` | test_extraction_run_estimate.py | #7954 |
| 31 | The bake-off on the gold set | Step 11.21's lines | `knowledge/statements_scorer.py`, `recipes/bakeoff.py` | test_statement_scorer.py (bake-off cases) | #7955 |
| 32 | The paragraph attributes every clause by default | `etp.para.attributed-by-default-and-on-confirmation` | `knowledge/readable.py` | test_paragraph_attributes_by_default.py | #7822 |
| 33 | An event is one sentence; a teller is named once | `etp.para.an-event-is-one-sentence-and-a-teller-is-named-once` | `knowledge/readable.py`, `knowledge/paragraph.py`, the language tables | test_paragraph_events_and_tellers.py | #7822 |
| 34 | Gold pages end to end | `etp.para.gold-pages-are-read-end-to-end` | tests only | test_gold_pages_end_to_end.py | #7956 |
| 35 | The frame from CLDR; Grammatical Framework as a spike | `etp.para.the-frame-comes-from-published-locale-data` | `knowledge/language_tables.py`, `resources/language_tables/` | test_paragraph_frame_from_locale_data.py | #7957 |
| 36 | Every change is a revision | `etp.statement.every-change-is-a-revision` | `models/knowledge.py`, `api/routes/claim/claims.py`, `api/routes/claim/curation.py` | test_statement_revisions.py | #7972 |
| 37 | Evidence re-anchored when the transcription changes | `etp.statement.evidence-is-re-anchored-when-the-transcription-changes` | `models/readings.py`, `actions/page_text_cache.py` | test_statement_reanchoring.py | #7972 |
| 38 | What prose needs of the shape | the five lines of Step 11.85 (`etp.statement.gender-is-recorded-only-from-the-sources-words` and the four after it) | `models/knowledge.py`, `workflows/tools/extract_all.py` | test_shape_for_prose.py | #8018 |
| 39 | The Inspector shows the statement's shape (app) | `etp.screen.the-statement-shape-is-seen` | `ClaimAttributionView.swift`, `InspectorStatements.swift` | StatementShapeInspectorTests.swift | #7938 |
| 40 | Genres listed and edited; a document's genre in its Inspector (app) | `etp.screen.genres-are-listed-and-edited` | the project's lists view, the document Inspector | GenresListTests.swift | #7950 |

A step that turns out larger than a day is split before it starts, by the rules below. Step 11.1 is days 8 to 10,
Step 11.3 is days 3 to 7, 12 and 13, Step 11.4 is days 14 and 15, Step 11.5 is days 16 and 17, Step 11.7 is days 1
and 2, and Step 11.40 is days 36 and 37. The lines days 3 to 7 add to those steps come from row 22.3's amendment.

**Needs an issue** (for the manager to file):
- Day 11, `etp.statement.graph-projection-is-deterministic`. The line cites only #8183, the review, and no Stage 11
  step builds it; `kg/kg-store-and-query.md` reads it for its `asserted` graph.

Rules for every step, here and in the children: engine before app, and the app half in the same step or the next;
each step ships alone, with its tests red then green; **at most 40 files and 2,500 lines changed**, so a step that
would be larger is split before it starts (the second pass split eleven of the first draft's steps: one adapter,
one reader, one viewer, one screen to a step); no step deletes or weakens a test; a step that adds a route adds
its screen or names the step that does (#7820). "Size" is S for a step expected under 800 lines and M for one
under 2,500; no step is L.

### The Alpha order, by step, across the child specs (#7819)

The order of work is the milestone's issue order in the GitHub Project (one plan, owner 2026-12-23, #8514);
this table records the dependencies: the column "Waits for" names the rows a row
needs, every one of them above it, and a check walks the column (the manager's; this pass ran it by hand). Steps
owned by a child keep their issue and are built from the child's text; steps of this spec are marked "here". With
two lanes (R1), the engine lane and the app lane each take the next row whose waits are met.

**Alpha has no fixed date** (R22). **Alpha 1** ships when the first taxonomy and knowledge screens are in the app:
kinds (row 12), cards (row 22), the paragraph (row 23) and Suggested (row 25: the suggestions already built, R39). **Rows 22.1 to
22.81 were added on 2026-12-15, after the critical review, and sit above the paragraph** (R43): they are what
makes a statement worth reading as prose. They are numbered under 22 so that no other row's number, and no
sentence of this spec that cites one, changes. Row 23 still waits for nothing: the Reader's wiring is built early
and shows whatever the engine gives, which improves as rows 22.1 to 22.81 land; it is not a claim that the
paragraph is right before they do. The builder runs them in nine lanes (the checks, the gold set, the
translation, the recipe's two halves and the views' two halves beside the extraction and the paragraph), each taking the next row whose waits are met. The rest of Alpha
follows in two more cuts, and **rights come before anything leaves** (R25): rows 27 to 32 are above the first
export (row 37).

**Approved and open (#8183).** The language and statement review of 2026-12-19
(`agent-work/reviews/kg-languages-review-2026-12-19.md`, sections 9 and 10) amends rows 22.3, 22.4, 22.18 and 22.24
to 22.27 and adds no row. What it amends is approved for building except where a row says it waits for one of the
owner's questions of that review (Q1 translation routes, Q5 the default graph a query sees, Q6 showing a converted
date); a step waiting on a question is not started before the answer.

| # | Step | Owner | Waits for | What a historian gets |
|---:|---|---|---|---|
| | **Cut 1: Alpha 1, the first taxonomy and knowledge screens** | | | |
| 1 | A `SERVICE` clause is refused | Step 1.1 here | nothing | a query can no longer send the project's names to another server |
| 2 | The written entity views mounted or deleted | Step 1.2 here (#4828) | nothing | the entity page that is written is seen |
| 3 | How many sources back a fact | Step 1.3 here | nothing | which facts rest on one witness |
| 4 | A statement's links, listed and removed | Step 1.4 here | nothing | supports and contradicts, seen |
| 5 | Curation rules listed; the Mentions column, documents and neighbours | Step 1.5 here | nothing | a rule made by mistake can be found |
| 6 | Prompts are versioned; nothing is run twice | `kg/kg-entities-and-statements.md` Step 1.1 (#6278) | nothing | |
| 7 | One canonical set of names | the same, Step 1.2 (#4869; #6285 is closed) | 6 | |
| 8 | The mention is the link | the same, Step 1.5 (#5488) | 7 | every name opens the words that name it |
| 9 | An entity is its mentions; unnamed ones are kept | `kg/people-and-lives.md` Step 1.1 (#7001) | 8 | the record every life stands on |
| 10 | The closed list of kinds, all eleven, as a set on an entity; kinds of event (R2) | the same, Step 1.2 (#7002) with the kinds half of Step 6.1 | 9 | a chalice, a river and a saint are no longer "Other" |
| 11 | The lists as one answer; hybrids; an entity known by the sources' word; the project's types become categories | `kg/ontological-layer.md` Step 1.1 (#7377) | 10 | a devotional image is one record with two kinds |
| 12 | **Kinds on the entity**, in whose words; Change Kind with undo | the same, Step 1.3 (#7379) | 11 | the first screen of the taxonomy |
| 13 | An entity carries a card through the one resolver | `../source/structured-data.md` Step 2.1 | 10 | fields on a thing |
| 14 | Category trees; a person is never under a thing | the same, Step 2.2 | 13 | textiles › clothes; altar furniture › candlesticks |
| 15 | Several categories on one entity; trees about people, labelled whose; starter trees (R29) | `../source/structured-data.md` Step 2.6 | 14 | an entity in two categories has both cards |
| 16 | Books: the copy, the work, the title as written (R29) | the same, Step 2.5 | 14 | |
| 17 | Entries cut from a run of pages | the same, Step 1.1 | nothing | an inventory becomes rows |
| 18 | Amounts, how a thing left, the shipped inventory set | the same, Step 1.3 | 17 | |
| 19 | Rows link to cards and make their statements | the same, Step 2.3 | 13, 18 | |
| 20 | A card's questions answered from the entity's own evidence | the same, Step 2.4 | 19 | |
| 21 | Entries and cards as rows; counts by category | the same, Step 3.1 | 14 | |
| 22 | **The card** in the Inspector; the category browser (the card at the head of the life page arrives with row 46) | the same, Step 4.1 | 20, 21 | the card seen and edited |
| 22.1 | The statement shape: evidence and reading, roles in an event, who says so, modality, a denial, the date as written | Step 11.1 here (#7937) | nothing | a sale is one event with its seller, buyer, thing, price and notary, each opening its words |
| 22.2 | The Inspector shows who says so, how it is said, a denial, the roles of an event and the date as written | Step 11.2 here (#7938) | 22.1 | what the engine now holds about a statement is seen where the statement is |
| 22.3 | Grounding is a verbatim slice with offsets; old spellings match and are never rewritten. Amended (#8183): the anchor contract first, `etp.statement.evidence-anchors-are-ordered` to `etp.statement.page-only-claims-migrate` in part 1 (review steps B1, B5); the offset conversion is the app's one existing converter | Step 11.3 here (#7939) | 22.1 | a name on the page can no longer be joined to a verb from another sentence |
| 22.4 | Dates read from words, Roman numerals, feast days and other calendars; the date gate replaced. Amended (#8183): one date value first, the date-value behaviours of `kg/kg-confidence-and-provenance.md` section H (review steps E1 to E5); the gate's year zero is fixed by `kg.qualifier.date-value-year-numbering` before it is replaced; showing a conversion waits for Q6 | Step 11.4 here (#7940) | 22.1 | a deed dated in words is dated, and a Hijri date keeps its original |
| 22.5 | Amounts and measures read as written; words against figures and lines against totals are cross-checked | Step 11.5 here (#7941) | 22.1 | an account whose words and figures differ is flagged, with both readings |
| 22.6 | A living person is never sent to a model unasked: the check in the extraction, review and translation path | Step 11.6 here (#7942) | nothing | an interview is not posted to a service by a recipe |
| 22.7 | The gold set rebuilt across domains and languages, with a held-out third, and a statement scorer | Step 11.7 here (#7943) | 22.1 |  |
| 22.8 | The paragraph's own repairs: years before 1000 and their order, article and capital, a label once, the English short name, the same object twice, "as of" | Step 11.8 here (#7944) | nothing | 875 is printed and sorted as 875 |
| 22.9 | A model extracts into the richer shape: events with roles, who says so, modality, denials, dates as written | Step 11.9 here (#7945) | 6, 22.3, 22.4, 22.6 | the witnesses' words are the witnesses', and "never paid" is kept |
| 22.10 | People and places as worded: kinship, status, occupation, the name as written, signing, unnamed people; the place's parents and the tie to it | Step 11.10 here (#7946) | 9, 22.9 | "resident of" and "native of" are two answers; who could not sign is found |
| 22.11 | Things as worded: quantity, material, measurements, condition, dating method, holder and number; a valuation as an attestation; an image is a thing | Step 11.11 here (#7947) | 22.5, 22.9 | "two saws, one mended" are two things with two conditions and two prices |
| 22.12 | The document's own facts, and a label for the source: kind of writing, date, place, who drew it up or certified it, folio, who signed | Step 11.12 here (#7948) | 22.9 | "according to her will of 1748" can be said |
| 22.13 | Genres are an open list a project extends, each with guidance for the model; no code branches on one | Step 11.13 here (#7949) | 22.12 | a project on ships' logs writes five sentences of guidance and extraction improves |
| 22.14 | Genres listed, added and edited in the app; a document's genre in its Inspector | Step 11.14 here (#7950) | 22.13 | the list is the historian's to extend |
| 22.15 | A review model second-guesses every statement of a page in one call: keep, fix or reject, with a reason | Step 11.15 here (#7824) | 22.9 | what the extractor got wrong is caught, and the historian sees why |
| 22.16 | The parser tier stays as an optional proposer, in the same shape and under the same checks | Step 11.16 here (#7823) | 22.3, 22.4 | a project with no model still gets proposals, and they are honest |
| 22.17 | Short and repeated mentions in one document are linked as proposals; two people of one name are never merged | Step 11.17 here (#7951) | 8, 22.9 | a life gains the statements that named its subject by a short form |
| 22.18 | Two once-only events that cannot both hold are proposed as a disagreement. Amended (#8183): generalised to constraints as data (review step F4, `kg/ontological-layer.md`) | Step 11.18 here (#7952) | 4, 22.4 | two birthplaces read as two sources disagreeing |
| 22.19 | When the extractor changes, what was decided is kept: new proposals beside old statements, nothing confirmed replaced | Step 11.19 here (#7953) | 6, 22.9 | a better model does not undo a year of decisions |
| 22.20 | The run says its model, its cost and its fit before it starts: local by default, cloud when chosen, under the cap | Step 11.20 here (#7954) | 22.15 | nobody learns the price of an archive after it is spent |
| 22.21 | The bake-off on the gold set: the parser tier, a local model with and without review, the cloud models chosen | Step 11.21 here (#7955) | 22.7, 22.15, 22.16 | which model to trust for which language and genre, measured |
| 22.22 | The paragraph attributes by default, and stays attributed when a person confirms | Step 11.22 here (#7822) | 22.8, 22.12 | "according to the book of miracles, it healed a child", before and after confirmation |
| 22.23 | Gold pages through extraction, review and the paragraph, scored end to end | Step 11.23 here (#7956) | 22.7, 22.15, 22.22 |  |
| 22.24 | A language's table is a data file; seams. Amended (#8183): the table also holds function words, spelling variants, uncertainty markers and quotation marks, from CLDR where it has them (review step C3) | `kg/kg-paragraph-realisation.md` Step 2.1 (#6842) | nothing |  |
| 22.25 | The frame's lists, dates and plurals from published locale data; Grammatical Framework measured as a spike. Amended (#8183): the same CLDR source as 22.24 (review step C3) | Step 11.24 here (#7957) | 22.24 | French, Portuguese, Italian, German, Latin and Arabic lives join their clauses |
| 22.26 | A statement keeps its language; the translation is a record on the statement; the English fields migrated. Amended (#8183): the language is the segment's resolved one, never a name cut to two letters (review step C1; `kg.lang.language-tag-resolved` in `knowledge/kg-all-languages.md`); the record's `from` and `via` wait for Q1 | `kg/kg-entities-and-statements.md` Steps 9.1 and 9.2 (#7162) | 8, 22.1 |  |
| 22.27 | The translate-statements step writes the record; an edited original makes it stale; the living check before it sends. Amended (#8183): each hop names its parent's revision and staleness passes down the route (`kg.lang.translation-hop-names-its-parent-revision`, `kg.lang.translation-stale-passes-down` in `kg/kg-entities-and-statements.md` section K); routes of more than one hop wait for Q1 | the same, Step 9.3 (#7162) | 22.6, 22.26 |  |
| 22.28 | Two paragraphs from one plan; the second reads stored translations | `kg/kg-paragraph-realisation.md` Step 5.1 (#7162) | 22.24, 22.26 |  |
| 22.29 | The translated paragraph's label, the name kept, an institution glossed once, a period term in brackets, the same passage opened | Step 11.25 here (#7825) | 22.27, 22.28 | a translation that cannot be mistaken for the record |
| 22.30 | The knowledge pipeline is a recipe: Extract, Review, Check, Write, Paragraph, each a stage with its settings | Step 11.27 here (#7959) | 22.3, 22.4, 22.5, 22.6, 22.13, 22.15 | the path from a page to a paragraph is seen, and each part can be changed |
| 22.31 | The five knowledge stages in the Recipe Designer: a stage page each, with its model, guidance, schema version and cap | Step 11.28 here (#7960) | 22.30 | a historian chooses the model that extracts and the one that reviews, where every other stage is chosen |
| 22.32 | Try the knowledge stages on a sample page: the extracted and the reviewed statements, with every verdict, and nothing written | Step 11.29 here (#7961) | 22.30 |  |
| 22.33 | The sample page's extracted and reviewed statements side by side in the Recipe Designer, with the verdicts and the page | Step 11.30 here (#7962) | 22.31, 22.32 | before a run, a historian sees what the models would make of one of their pages, and why each statement was kept, fixed or refused |
| 22.34 | The bake-off is a recipe comparison: knowledge stages compared on the project's sample pages and on the gold set, in the designer's Compare | Step 11.31 here (#7963) | 22.21, 22.30 | "Compare" on the Extract stage says which model to trust on these pages, measured |
| 22.35 | View data from the statement graph, every mark with its statements; a table for each kind of event with columns from its roles, totals with units | Step 11.32 here (#7964) | 22.5, 22.9 |  |
| 22.36 | The event tables in the app: sorted, filtered, grouped, totalled, exported; a cell opens its statements and their words on the page | Step 11.33 here (#7965) | 22.35 | "all valuations: thing, material, condition, amount, appraiser, date, folio" as a table that opens its sources |
| 22.37 | Counts, sums and medians over time and by category at any level, and a pivot across two dimensions, with units and with disagreement shown | Step 11.34 here (#7966) | 14, 22.35 |  |
| 22.38 | Charts and the pivot drawn in the app: bars, lines and stacks over time and by category; a bar or a cell opens its statements | Step 11.35 here (#7967) | 22.36, 22.37 | what was valued, by category and decade, seen at a glance and opened to the page |
| 22.39 | The network, the timeline and the map read the shape: edges are kinds of event, dates are spans at their precision, places keep their hierarchy and uncertainty | Step 11.36 here (#7968) | 22.35 |  |
| 22.40 | The network, timeline and map in the app draw what the shape holds, and every node, edge, bar and pin opens its statements | Step 11.37 here (#7969) | 22.39 | who is joined to whom through sales and baptisms, in a chosen period |
| 22.41 | The disagreement view: rival statements side by side, each with its source and its words, and the checks that failed | Step 11.38 here (#7970) | 22.5, 22.18, 22.36 | where the sources disagree, in one place, never averaged away |
| 22.42 | Every change to a statement is a revision, never an overwrite; evidence is re-anchored when the transcription changes | Step 11.40 here (#7972) | 22.1 | a model's fix and a person's edit can both be seen and undone |
| 22.43 | Adding sources runs the project's default knowledge recipe in the background: local by default, cloud only when chosen and under the cap, with a setting for how much runs unasked | Step 11.60 here (#7974) | 22.20, 22.30 | a folder dropped in is read, extracted, reviewed and checked without opening the Recipe Designer |
| 22.44 | The automatic run in the app: progress and estimate, the setting, and a notification when a folder is done with its counts and what needs your eye | Step 11.62 here (#7975) | 22.43 | "Tena 1770: 8 pages read, 212 statements, 9 need your eye" |
| 22.45 | Every folder has an overview, generated from the graph: its calendar, index, glossary, valuations, quality report, people by role, map and timeline, each section present once its step has landed | Step 11.63 here (#7976) | 22.35 |  |
| 22.46 | The folder's Overview page in the app: opened from the folder, updating as runs finish, every line opening its statements and their words on the page | Step 11.64 here (#7977) | 22.36, 22.45 | a tester adds a folder, waits, and sees what is in it without building anything |
| 22.47 | One queue of what needs a person: failed checks, proposed categories and memberships, same-entity proposals, disagreements and changed evidence, with decisions in bulk | Step 11.65 here (#7978) | 22.15, 22.17 |  |
| 22.48 | The review queue in the app: Knowledge › Needs Your Eye, filtered by kind and folder, each item beside its words on the page, accept or fix many at once | Step 11.66 here (#7979) | 22.2, 22.47 | one place to spend twenty minutes and leave the folder better |
| 22.49 | A re-run does only what changed (a new page, a corrected transcription, a better model) and keeps every decision, re-anchoring evidence | Step 11.61 here (#7980) | 22.19, 22.42, 22.43 | correcting one line of a transcription re-reads that page, and what was confirmed on it stays confirmed |
| 22.50 | A statement's history in the Inspector: its versions side by side, who made each and why, and revert | Step 11.41 here (#7981) | 22.2, 22.42 | "proposed by one model: 3,501 · fixed by another: 3,051, the figures and the total agree · confirmed by a person" |
| 22.51 | Extraction speaks the taxonomy: kinds from the closed list, the project's categories first, the sources' word always kept | Step 11.42 here (#7973) | 11, 12, 14, 22.9, 22.15 | a chasuble lands under liturgical vestments if the project has that branch; its own word, "casulla", stays beside it either way |
| 22.52 | A model may add a category when nothing fits: reused first, placed under the best parent, named in the project's language, marked as a model's, and the person's to accept, rename, merge, move or delete | Step 11.68 here (#7982) | 22.51 | a project with no tree for tools gets "herramientas" with its nine members, marked proposed, and its historian keeps, renames or deletes it |
| 22.53 | Starter trees offered from a published vocabulary: branches of the Getty AAT's Objects facet, picked, renamed, pruned and extended by the person | Step 11.43 here (#7983) | 15 | a project starts with "lighting devices › candlesticks" instead of an empty tree, if it wants to |
| 22.54 | Proposed memberships and model-made categories reviewed in bulk: accept, rename, merge, move or delete, many at once, each opening its words | Step 11.44 here (#7984) | 22.51, 22.52 | forty proposed candlesticks are accepted in one sitting; "herramientas de labranza", made by a model, is renamed and kept |
| 22.55 | Indexes of persons, places, things and subjects, with folio references and the variants of each name grouped | Step 11.45 here (#7985) | 22.10, 22.35 |  |
| 22.56 | A calendar of documents (regesta): one entry per document, generated from its own facts and its events | Step 11.46 here (#7986) | 22.12, 22.35 |  |
| 22.57 | A concordance and glossary of the sources' own terms: each with its contexts, its variants, its dates and the category a person accepted | Step 11.47 here (#7987) | 14, 22.10, 22.35 |  |
| 22.58 | "What needs your eye": a report of failed totals, words against figures, missing prices and dates, unidentified items, refused spans and changed evidence | Step 11.48 here (#7988) | 22.3, 22.5, 22.35 |  |
| 22.59 | The indexes, the calendar of documents, the glossary and "What Needs Your Eye" in the app, every entry opening its source | Step 11.49 here (#7989) | 22.36, 22.55, 22.56, 22.57, 22.58 | an index a historian would have made by hand, a calendar of the volume, the sources' vocabulary, and a worklist |
| 22.60 | A document's results in its Inspector: its calendar entry, its paragraph, its statements and a quality badge | Step 11.67 here (#7990) | 22.2, 22.56, 22.58 | select a document and read what it says, in one line and in full |
| 22.61 | Price series by category and year: medians and ranges in one unit, outliers flagged, conversion only by a stated rate | Step 11.51 here (#7991) | 22.37 |  |
| 22.62 | Lists of people by role: every notary, witness, godparent, appraiser or buyer, with dates, places and the documents that name them | Step 11.55 here (#7992) | 22.10, 22.35 | the witnesses of a notary's register, counted |
| 22.63 | Coverage on the archive's own structure, who proposed, changed and confirmed, and where the record is uncertain or silent | Step 11.74 here (#7993) | 22.15, 22.35 |  |
| 22.64 | The project's vocabulary in use: kinds, categories, kinds of event and roles with their counts and the sources' terms behind each | Step 11.75 here (#7994) | 11, 22.35 |  |
| 22.65 | Coverage, provenance, gaps and the vocabulary in use, in the app, each count opening what it counts | Step 11.78 here (#7995) | 22.36, 22.63, 22.64 | "folios 14 to 58: all read, 31 reviewed by a person"; a paragraph of method with real numbers |
| 22.66 | The graph explored from one entity, paths between two, and co-occurrence in a document or an event, as data with the statements behind every edge | Step 11.69 here (#7996) | 22.39 |  |
| 22.67 | The graph explorer in the app: start from an entity, expand, filter, ask how two are connected, and see who appears together | Step 11.71 here (#7997) | 22.40, 22.66 | "how is the notary connected to the hacienda?" answered with the documents that say so |
| 22.68 | Family trees from stated kinship, and hierarchies: a place in a place, an office in an institution, the category tree | Step 11.72 here (#7998) | 14, 22.39 |  |
| 22.69 | Structural predictions by stated rules, with their reasoning: the same entity across pages, an unreadable unit from the page's other prices, a missing official from the co-signers; meaning is never predicted from spelling alone | Step 11.79 here (#7999) | 22.5, 22.17, 22.47 | "perhaps the same estate (0.82: same kind, names share five of six words)"; "reales, because every other per-unit price on this page is in reales" |
| 22.70 | The checks run over a graph that already exists, and report its health: counts, flags and proposals nobody decided | Step 11.80 here (#8012) | 22.3, 22.4, 22.5 |  |
| 22.71 | The Graph Health page: what an existing graph holds, what fails which check, and what waits undecided, with Run Again | Step 11.81 here (#8013) | 22.36, 22.70 | "18 statements over 14 of 858 pages; 11 have a date as their subject; 6 proposals were never decided" |
| 22.72 | One view-data endpoint for each built-in view, one JSON shape each, cached and recomputed when the graph changes; the who-did-what matrix and the flow of kinds through acts | Step 11.82 here (#8015) | 22.35 |  |
| 22.73 | Read the Graph in the app, first the network with its entity panel: every statement of the selected entity, with folio and quote, opening the page | Step 11.83 here (#8016) | 22.72 | click a name in the network and read everything the sources say of it, each line one click from its page |
| 22.74 | What prose needs of the shape: gender only from the source's words, name parts and a short form, a reading beside a garbled span, an inherited date range, and generic groups marked | Step 11.85 here (#8018) | 22.1, 22.12, 22.15 |  |
| 22.75 | A biography of any entity, made from the graph in sentences: by document in date order, each sentence with its source number, attributed, and quoting the source where no phrase fits | Step 11.86 here (#4750) | 22.1, 22.24 | a page a historian can read and check: who she was called, what each document says of her, with whom she appears, and the list of sources |
| 22.76 | The biography at the head of every entity's page, with a language switch, every sentence opening its source, and Copy and export as Markdown, DOCX and TEI | Step 11.87 here (#8019) | 22.75 | open a person and read their life as the documents tell it; copy it into a chapter with its notes |
| 22.77 | A graph-fix proposal is checked before anyone sees it: its evidence is a verbatim slice of the page, its operation is one of the list, and what it names exists | Step 11.88 here (#8020) | 22.3 |  |
| 22.78 | Render, review, repair: a review model reads each deterministic output beside its pages, and every finding caused by the graph becomes a typed, evidenced fix proposal in the review queue | Step 11.89 here (#8021) | 22.30, 22.42, 22.47, 22.75, 22.77 | reading a biography shows that two estates are one and that a sale has no buyer; the graph is offered both fixes, with the words that prove them |
| 22.79 | Graph-fix proposals in the app: in the review queue with their evidence and the sentence that prompted them, the Review Outputs stage in the Recipe Designer, and the setting for accepting them | Step 11.90 here (#8022) | 22.31, 22.48, 22.78 | "Merge these two estates? Both are 'the hacienda of … and its annex'; f. 28v and f. 57r" with Accept |
| 22.80 | A flagged sentence of a biography or a paragraph carries a mark: click it for the finding, the source's words and the proposed fix, accept or reject there, and the text is drawn again; Check This Biography; the Overview shows how much has been reviewed | Step 11.91 here (#8023) | 22.76, 22.78 | reading a biography, a historian fixes the graph without leaving the page |
| 22.81 | The Statements recipe in plain words: Find statements, Check statements, Check the write-ups, Ask me; its options with their defaults; a progress line for each folder; and no "SVO" anywhere a person reads | Step 11.92 here (#8024) | 22.31, 22.44 | "Auction of 1779: 9 pages read, 134 statements, 23 corrections waiting" |
| 23 | **The paragraph** drawn in the Reader | `kg/kg-paragraph-realisation.md` Step 4.1 (#4838); its Steps 1.1 to 1.3 are built (#6846, #6835, #6836 closed). The Reader's wiring: it draws whatever the engine gives | nothing | an entity read as prose, every clause opening its statement |
| 24 | A link is a proposal with reasons; the person decides | `kg/people-and-lives.md` Step 1.3 (#7003) | 9 | "are these two the same" is a decision |
| 25 | **Suggested** in the Inspector, showing the suggestions that are built (R39) | Step 1.14 here | nothing | a likely link or fact, labelled as a suggestion, decided where the entity is |
| 26 | The paragraph says who says so: attribution, disagreement, agency that is not a person's as the source states it; the tables for French, Portuguese, Italian, German, Latin and Arabic; lives in more than one language | #7822 (`kg/kg-paragraph-realisation.md` Stages 2 and 3; its Step 2.4 is #6839); attribution itself is row 22.22, the repairs row 22.8, the tables rows 22.24 and 22.25 | 23, 22.22, 22.25 | "según el libro de milagros, sanó a un niño", never "sanó a un niño" |
| 26.1 | The translated paragraph in the Reader, labelled "Translation · machine · from <language>", with a way back | Step 11.26 here (#7958) | 23, 22.29 | the original and its translation, never confused |
| | **Cut 2: rights before anything leaves, then the graph and its export** | | | |
| 27 | A rights record on an entity | Step 2.1 here | nothing | a sacred object restricted as a thing |
| 28 | A statement follows its evidence and its entities | Step 2.2 here | 27 | |
| 29 | Sensitivity; sensitive by default asks first | Step 2.3 here | 14, 27 | human remains and labelled items are asked about |
| 30 | **The one gate**, behind the RDF export, the SPARQL endpoint and the table exports | Step 2.4 here | 28, 29 | what is restricted does not leave |
| 31 | One audit row per export and per publish | Step 2.6 here | 30 | where the material went |
| 32 | The Rights section in the Inspector; the withheld report; the asks-first sheet | Step 2.7 here | 30, 31 | rights seen and set, and true when set |
| 33 | The mapping as one table, checked against the vocabularies | Step 4.1 here | 11, 14 | |
| 34 | The base address; kinds, categories and cards in the graph | Step 4.2 here | 13, 30, 33 | the taxonomy can be asked |
| 35 | Statements carry their provenance; imported facts say their source | Step 4.3 here | 33 | |
| 36 | The endpoint answers the project's own people only | Step 4.5 here | 30 | |
| 37 | **Export** the graph and the tables, with what was withheld; Export Knowledge Graph in the File menu | Step 4.6 here; `kg/kg-enrichment.md` Step 1.2 (#4827) | 31, 32, 34, 35 | the taxonomy exported, rights applied |
| 37.1 | TEI of the transcription with persName, placeName, objectName, date and measure tagged from the statements | Step 11.54 here (#8000) | 22.10, 22.11, 30 |  |
| 37.2 | A citation for each statement, in the project's style, and as CSL data | Step 11.56 here (#8001) | 22.12, 30 |  |
| 37.3 | Catalogue records from the graph: a Linked Art record for a thing, and a record for a person | Step 11.57 here (#8002) | 22.11, 33, 37 |  |
| 38 | The image and the candlestick as fixtures | Step 3.5 here | 12, 14 | |
| 39 | One of every record type is found by a query | Step 4.7 here | 34, 35, 38 | |
| 40 | The graph measured at 500,000 statements; its age said | Step 4.4 here | 34 | (R5: the number the store is ruled on) |
| | **Cut 3: lives, chains, places and search** | | | |
| 41 | Split and merge, with undo | `kg/people-and-lives.md` Step 1.4 (#7004) | 24 | |
| 42 | The fit between two lives | the same, Step 3.1 (#7011) | 24 | |
| 43 | The review pairs, decided by key | the same, Step 3.2 (#7012) | 41, 42 | "are these two the same" has a screen |
| 44 | Relations as typed links | the same, Step 1.5 (#7005) | 10, 24 | |
| 45 | The life page as data | the same, Step 2.1 (#7007) | 44 | |
| 46 | The life page in the Reader | the same, Step 2.2 (#7008) | 45 | a life read, every line sourced |
| 47 | Life pages for things, nature and the spiritual (the rest of Step 6.1) | the same, Step 6.1 (not filed) | 10, 45 | the life of a house or a saint |
| 48 | The life band and the people around a person | the same, Step 4.1 (#7014) | 45 | |
| 49 | Who names whom; the lists counted | the same, Step 4.2 (#7015) | 48 | the grouping and counts the next row stands on |
| 50 | Types and category trees edited in the Entities table, grouped by kind, with their counts | `kg/ontological-layer.md` Step 1.4 (#7380) | 12, 14, 49 | the historian's own taxonomy, edited where it is used |
| 51 | Statement kinds and certainty levels in the Entities table | Step 1.6 here | 50 | "sworn testimony" and "hearsay", counted |
| 52 | A thing is its mentions; same-thing reasons | `kg/things-and-their-lives.md` Step 1.1 (#7381) | 9, 10, 24 | the candlestick's three mentions joined |
| 52.1 | Two records compared over time: an inventory against a later one or an auction, what is in both, what is gone, what was sold, what changed condition or value | Step 11.50 here (#8003) | 22.11, 22.35, 52 |  |
| 53 | Transaction kinds seeded, with roles | the same, Step 1.2 (#7382) | 19, 52 | sale, gift, bequest, pawn, move |
| 54 | The chain as data: links, gaps, forks, three strands | the same, Step 2.1 (#7383) | 53 | |
| 54.1 | Flows of ownership and custody: from whom to whom, how much, in a period, as data for a flow diagram | Step 11.52 here (#8004) | 22.35, 54 |  |
| 54.2 | The comparison, the price series and the flows drawn in the app, each mark opening its statements | Step 11.53 here (#8005) | 22.38, 22.61, 52.1, 54.1 | what left an estate between two inventories; what candlesticks cost by decade; where a college's things went |
| 55 | Events for every kind | Step 3.1 here | 53 | a church has a beginning and an end |
| 56 | Strands as an open list; a chain for an added strand | Step 3.3 here | 54 | "use", and a project's own questions |
| 57 | One model of a life for every kind | `kg/ontological-layer.md` Step 1.2 (#7378) | 11, 48, 54 | |
| 58 | The chain on the life page, and exported | `kg/things-and-their-lives.md` Step 2.2 (#7384) | 30, 47, 54 | who held it, with the gaps |
| 59 | Strands added and renamed; the strand menu on the life page | Step 3.4 here | 50, 56, 58 | |
| 60 | Lives, chains, strands and tracks in the graph | Step 4.8 here | 33, 56 | |
| 61 | The example queries; the house and the person as fixtures | Step 4.9 here | 38, 60 | "every object given to a confraternity between 1700 and 1750" |
| 62 | The gazetteer and the name list as views; the preferred form | Step 5.1 here | 12 | |
| 63 | Links confirmed; what an authority adds kept apart | Step 5.2 here; `kg/kg-enrichment.md` Step 2.2 (#1674) | 24, 62 | |
| 64 | Merges proposed; quality shown | Step 5.3 here | 24, 62 | the worklist of unresolved names |
| 65 | The track of an entity | Step 5.4 here | 53 | |
| 66 | The track drawn; "as of" and Linked Places get a door (the historical map as ground waits, outside this table, for `../source/maps-and-georeference.md` Step 5.2) | Step 5.5 here | 65 | where the image was, and which page says so |
| 67 | The gazetteer and the name list exported | Step 5.6 here | 30, 62 | |
| 68 | Names, things, places, statements and categories as their own rows in a keyword search | Step 10.1 here; `kg/kg-rendering.md` Step 1.5 (#4604) draws them | 11, 14 | typing "blandón" finds the candlesticks |
| 69 | A search compiles to SPARQL | Step 10.2 here; `../ui/search.md` Step 5.1 (#7207) | 34 | |
| 70 | Graph tokens, on Fichero Server | Step 10.3 here | 69 | |
| 71 | Graph in the search button's menu, written with tokens | Step 10.4 here; `../ui/search.md` Step 3.9 | 70 | "altar furniture and beneath" without a query language |
| 72 | Results as rows that open | Step 10.5 here | 71 | |
| 73 | Show Query, Save, Run Again, Export Results | Step 10.6 here; `kg/kg-store-and-query.md` Steps 5.2 and 5.3 (#7549) | 30, 72 | |
| 73.1 | A view is saved, placed on the canvas and exported as an image, as CSV and as the SPARQL that made it | Step 11.39 here (#7971) | 73, 22.36, 22.38 | a chart in a chapter can be re-run and checked by someone else |
| 73.2 | A data package: the tables of the views as CSV and XLSX, the graph as RDF, and a README of provenance | Step 11.58 here (#8006) | 37, 73.1 |  |
| 73.3 | The exports in the app: TEI, citations, catalogue records and the data package under File › Export, each saying first what is withheld | Step 11.59 here (#8007) | 32, 37.1, 37.2, 37.3, 73.2 | a researcher hands a repository a package it can keep |
| 74 | Ask shows its search before it runs | Step 10.7 here | 71 | |
| 75 | Counts and spans | Step 10.8 here | 60, 70 | |
| 76 | Gaps in chains | Step 10.9 here | 60, 70 | "things with gaps in their chain", asked in the search field |
| 77 | Sources disagree | Step 10.10 here | 70 | |
| 78 | The gate behind every other door | Step 2.5 here | 30 | |
| 79 | Copyright status from the vocabularies | Step 2.8 here | 27, 32 | |
| 80 | The Local Contexts Hub connection; labels carried (R7) | Step 2.9 here | 29, 32 | a community's labels, read from the Hub |
| 81 | Labels refreshed; who decided | Step 2.10 here | 80 | |
| 82 | The whole-project graph as a scope; Rebuild Graph as a command | Step 1.7 here | nothing | |
| 83 | Unmerge a statement; find duplicates in bulk | Step 1.8 here | nothing | |
| 84 | Include an item in a project's graph, or leave it out | Step 1.10 here | nothing | |
| 85 | Comments on names and statements | Step 1.11 here | nothing | |
| 86 | Statements grouped and compared by who says them | Step 1.12 here | nothing | what each witness says, side by side |
| 87 | The second SPARQL door is a documented alias, behind the same refusals | Step 1.13 here | 1, 30 | |
| 88 | The click-around walk of Alpha's acceptance | Step 4.10 here | 32, 37, 46, 58, 61, 66, 73 | |
| 89 | One predictor per project; training; reasons; decide with undo | `kg/kg-predictions.md` Steps 1.1 to 1.4 (#7365 to #7368); they wait, outside this table, for `kg/kg-store-and-query.md` Stage 2 and `../compute/correct-measure-distil.md` Steps 1.1 to 2.2 | 24 | |
| 90 | The predictor's suggestions replace the built ones in the Suggested section, with no change of screen | the same, Step 2.1 (#7369) | 25, 89 | a measured band in words on every suggestion |
| 90.1 | Clusters and centrality by named, deterministic methods, with their parameters shown | Step 11.70 here (#8008) | 22.66, 90 |  |
| 90.2 | Sequences: the usual order of kinds of event in a process, and the cases that break it | Step 11.73 here (#8009) | 22.35, 90 |  |
| 90.3 | Small multiples, and two collections compared: the same view for each folder, period or project, on one scale | Step 11.76 here (#8010) | 22.37, 90 |  |
| 90.4 | Family trees and hierarchies, sequences, clusters and small multiples drawn in the app | Step 11.77 here (#8011) | 22.38, 22.68, 90, 90.2, 90.3 | a family as the sources state it; the usual course of a lawsuit and the three that ran otherwise |
| 90.5 | The rest of Read the Graph: the who-did-what matrix, page and statements side by side, the timeline of documents, flows, sequence strips, values by category and the vocabulary in use | Step 11.84 here (#8017) | 22.38, 22.73, 90 | a page on the left, what was read from it on the right, each statement lighting its words |

**After Alpha**, in this order: a source can be the thing (Step 3.2); the published site's static RDF (Step
4.11); the Linked Art profile (Step 4.12); the outside sources in the owner's order (Stage 6, each adapter a
step); searching by steps, by distance and by what may leave (Steps 10.11 to 10.13); library entries (Stage 7);
archaeological data with the matrix editor (Stage 8); 3D models, point clouds and reflectance images (Stage 9);
the time-period stamp retired (Step 1.9, after `kg/kg-predictions.md` Step 3.3); the guard's baseline empty (Step
1.15); and, before 1.0, the mapping and the labels reviewed twice, independently, and validated by machine (Step 4.13, R41). The stages below are
numbered by subject, not by order; the table is the order. The other steps of the children (the rest of the
stitch bench, the rest of the paragraph, predictions' journey, the concept sheet) follow their own orders beside
these.

### Stage 1 — A hole closed, and what is built, seen

#### Step 1.1 — A `SERVICE` clause is refused
- Behaviours: `etp.ld.service-is-refused-until-asked-for`
- Tests: test_sparql_service_is_refused.py
- Size: S

Fichero Server. A bug in what ships, filed as one and built first.

#### Step 1.2 — The written entity views are mounted or deleted
- Behaviours: `etp.screen.written-views-are-mounted`
- Tests: EntitiesScreensReachabilityTests.swift
- Size: M

App. One decision per view, recorded on #4828.

#### Step 1.3 — How many sources back a fact, in the Inspector and as a column
- Behaviours: `etp.screen.fact-cross-check`
- Tests: FactCrossCheckTests.swift
- Size: S

App, on routes that exist.

#### Step 1.4 — A statement's links listed, edited and removed in the Inspector
- Behaviours: `etp.screen.statement-links`
- Tests: StatementLinksInspectorTests.swift
- Size: S

App, on routes that exist.

#### Step 1.5 — Curation rules listed; the Mentions column, documents and neighbours
- Behaviours: `etp.screen.curation-rules-list`, `etp.screen.entity-browsing-aids`
- Tests: CurationRulesListTests.swift, EntityBrowsingAidsTests.swift
- Size: M

App, on routes that exist.

#### Step 1.6 — Statement kinds and certainty levels in the Entities table
- Behaviours: `etp.screen.statement-kinds-and-certainty`
- Tests: OntologyTableEditTests.swift
- Size: S

App, on routes that exist. After `kg/ontological-layer.md` Step 1.4, whose table and commands it uses.

#### Step 1.7 — The whole-project graph as a scope; Rebuild Graph as a command
- Behaviours: `etp.screen.whole-project-graph`, `etp.screen.rebuild-graph-is-a-command`
- Tests: WholeProjectGraphScopeTests.swift, RebuildGraphCommandTests.swift
- Size: M

App, on a page and a route that exist (R17).

#### Step 1.8 — Unmerge a statement; find duplicates in bulk
- Behaviours: `etp.screen.statement-unmerge-and-bulk-duplicates`
- Tests: StatementUnmergeTests.swift, FindDuplicatesTests.swift
- Size: M

App, on routes that exist.

#### Step 1.9 — The time-period stamp is retired
- Behaviours: `etp.screen.time-period-stamp-is-retired`
- Tests: test_time_period_stamp_is_gone.py
- Size: S

After `kg/kg-predictions.md` Step 3.3 (#7374). Its tests are replaced by that step's, none deleted before.

#### Step 1.10 — Include an item in a project's graph, or leave it out
- Behaviours: `etp.screen.inclusion-in-a-projects-graph`
- Tests: InclusionInGraphTests.swift
- Size: S

App, on routes that exist (R37).

#### Step 1.11 — Comments on names and statements
- Behaviours: `etp.screen.comments-on-names-and-statements`
- Tests: test_kg_comments_write.py, CommentsInspectorTests.swift
- Size: M

The read route exists; the step adds the audited write if the action layer has none (R37).

#### Step 1.12 — Statements grouped and compared by who says them
- Behaviours: `etp.screen.statements-by-speaker`
- Tests: StatementsBySpeakerTests.swift
- Size: M

App: the two written speaker views, mounted (R37).

#### Step 1.13 — The second SPARQL door is a documented alias
- Behaviours: `etp.screen.second-sparql-door-is-a-documented-alias`
- Tests: test_sparql_alias_is_the_same_door.py
- Depends on: 1.1
- Size: S

Fichero Server (R37). After Step 2.4, whose gate both doors pass.

#### Step 1.14 — Suggested in the Inspector, showing the suggestions that are built
- Behaviours: `etp.screen.suggested-shows-what-is-built`
- Tests: SuggestedSectionTests.swift
- Size: M

App, on routes that exist (R39). `kg/kg-predictions.md` Step 2.1 (#7369) later changes what feeds the section, not the screen.

#### Step 1.15 — Every capability has a screen: the guard's baseline for these families is empty
- Behaviours: `etp.screen.every-capability-has-a-screen`
- Tests: EntitiesScreensReachabilityTests.swift
- Depends on: 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.10, 1.11, 1.12, 1.13, 1.14
- Size: S

Closes last, after the children's screens; the guard itself is #7820's.

### Stage 2 — Rights of cultural property

#### Step 2.1 — A rights record on an entity
- Behaviours: `etp.rights.on-an-entity`
- Tests: test_rights_on_an_entity.py
- Size: M

Fichero Server, on `models/rights.py` and the one permission check.

#### Step 2.2 — A statement follows its evidence and its entities
- Behaviours: `etp.rights.a-statement-follows-its-evidence-and-its-entities`
- Tests: test_statement_rights_are_derived.py
- Depends on: 2.1
- Size: S

Fichero Server.

#### Step 2.3 — Sensitivity marks; sensitive by default asks first; held when nobody is there
- Behaviours: `etp.rights.sensitivity-is-set-by-a-person`, `etp.rights.sensitive-by-default-asks-first`
- Tests: test_sensitivity_marks.py, test_sensitive_by_default_asks_first.py
- Depends on: 2.1
- Size: M

Fichero Server: the marks, the defaults, the store of decisions and the held list (R40). The sheet and the Waiting for You list are Step 2.7's.

#### Step 2.4 — The one gate, behind the RDF export, the SPARQL endpoint and the table exports
- Behaviours: `etp.rights.one-gate-for-everything-that-leaves`
- Tests: test_one_gate_for_what_leaves.py
- Depends on: 2.2, 2.3
- Size: M

Fichero Server. With `source.rights.exports-leave-out` of `../source/rights-and-access.md`.

#### Step 2.5 — The gate behind every other door
- Behaviours: `etp.rights.the-gate-is-behind-every-other-door`
- Tests: test_every_door_calls_the_gate.py
- Depends on: 2.4
- Size: M

IIIF, the site, MCP, the command line, what Ask sends, outside look-ups. Split by door if it passes 2,500 lines.

#### Step 2.6 — One audit row per export and per publish
- Behaviours: `etp.rights.every-release-is-audited`
- Tests: test_release_audit.py
- Depends on: 2.4
- Size: S

Fichero Server (R3).

#### Step 2.7 — The Rights section in the Inspector; the withheld report; the asks-first sheet; Waiting for You
- Behaviours: `etp.rights.seen-and-set-in-the-app`
- Tests: RightsInspectorTests.swift, test_rights_api_refuses.py, SensitiveAsksFirstSheetTests.swift, WaitingForYouListTests.swift
- Depends on: 2.4, 2.6
- Size: M

App. Never before Step 2.4: a Rights section must be true when set. With `source.rights.restricted-is-said`. Two batches (the section; the sheet and the list) if it passes 2,500 lines.

#### Step 2.8 — Copyright status from the vocabularies; the licence of exported data
- Behaviours: `etp.rights.statements-and-licences-from-the-vocabularies`
- Tests: test_rights_vocabularies.py
- Depends on: 2.1
- Size: M

Fichero Server, then the field in the Rights section.

#### Step 2.9 — The Local Contexts Hub connection; labels carried
- Behaviours: `etp.rights.hub-connection-reads-the-projects-labels`, `etp.rights.community-labels-are-carried-never-invented`
- Tests: test_hub_connection.py, LocalContextsSettingsTests.swift, test_community_labels_are_carried.py
- Depends on: 2.3, 2.7
- Size: M

R7. Built against the Hub's API v2 and tested on its sandbox with recorded answers; the step reads the response's field names from the API, which the review of 2026-12-15 could not confirm. Engine and app may be two batches.

#### Step 2.10 — Labels refreshed; who speaks and who decided
- Behaviours: `etp.rights.labels-refresh-and-say-who-decided`
- Tests: test_labels_refresh.py, test_who_decided_is_required.py
- Depends on: 2.9
- Size: S

### Stage 3 — Lives

#### Step 3.1 — Events for every kind
- Behaviours: `etp.life.events-for-every-kind`
- Tests: test_event_kinds_for_every_kind.py
- Size: S

Fichero Server. After `kg/things-and-their-lives.md` Step 1.2, whose seeded list it extends.

#### Step 3.2 — A source can be the thing
- Behaviours: `etp.life.a-source-can-be-the-thing`
- Tests: test_source_is_the_thing.py
- Size: M

Fichero Server, then the "this thing itself" group on the entity's page (R9).

#### Step 3.3 — Strands as an open list; a chain for an added strand
- Behaviours: `etp.life.strands-are-a-seeded-open-list`, `etp.life.an-added-strand-is-a-chain-like-any-other`
- Tests: test_strands_are_an_open_list.py, test_chain_for_an_added_strand.py
- Size: M

Fichero Server (R31). After `kg/things-and-their-lives.md` Step 2.1, whose three strands become the first three of the list.

#### Step 3.4 — Strands added and renamed; the strand menu on the life page
- Behaviours: `etp.screen.strands-are-added-and-renamed`
- Tests: StrandsEditTests.swift, StrandsOnLifePageTests.swift
- Depends on: 3.3
- Size: M

App. After `kg/things-and-their-lives.md` Step 2.2 and `kg/ontological-layer.md` Step 1.4.

#### Step 3.5 — The worked examples as fixtures: the image and the candlestick
- Behaviours: `etp.life.worked-examples-are-fixtures`
- Tests: test_etp_worked_examples.py
- Size: M

The fixture harness and the first two examples. The house and the person are added by Step 4.9, the book by Step 7.4, the find by Step 8.4.

### Stage 4 — Linked data

#### Step 4.1 — The mapping as one table, checked against the pinned vocabularies
- Behaviours: `etp.ld.mapping-is-one-table`
- Tests: test_rdf_mapping_table.py
- Size: M

Fichero Server: the data file, the check against each vocabulary's own schema file (CIDOC-CRM 7.1.3, CRMarchaeo 2.1.1, CRMsci 3.2, CRMdig 5.0, the Linked Art context), the generated reference page. No export changes in this step. The table says "reviewed 2026-12-15, awaiting an expert" until Step 4.13.

#### Step 4.2 — The base address; kinds, categories and cards in the graph
- Behaviours: `etp.ld.base-address-is-the-projects`, `etp.ld.kinds-categories-and-cards-in-the-graph`
- Tests: test_rdf_base_address.py, test_rdf_kinds_categories_cards.py
- Depends on: 4.1, 2.4
- Size: M

Fichero Server.

#### Step 4.3 — Statements carry their provenance; imported facts say their source
- Behaviours: `etp.ld.statements-carry-their-provenance`, `etp.ld.import-says-where-it-came-from`
- Tests: test_rdf_statement_provenance.py, test_imported_facts_say_their_source.py
- Depends on: 4.1
- Size: M

#### Step 4.4 — The graph measured at 500,000 statements; its age said; brought up to date in place
- Behaviours: `etp.ld.sparql-graph-is-kept-not-rebuilt`
- Tests: test_sparql_graph_is_cached.py
- Depends on: 4.2
- Size: M

Measures first, on the 8 GB M1, and adds the ratchet case; the numbers decide R5's "only if slow".

#### Step 4.5 — The endpoint answers the project's own people only
- Behaviours: `etp.ld.endpoint-is-not-public`
- Tests: test_sparql_endpoint_callers.py
- Depends on: 2.4
- Size: S

R27.

#### Step 4.6 — Export the graph and the tables, with what was withheld
- Behaviours: `etp.ld.export-profiles`
- Tests: test_export_profiles.py
- Depends on: 4.2, 4.3, 2.4, 2.6
- Size: M

With `kg/kg-enrichment.md` Step 1.2 (#4827: the command in the File menu). The first step of this spec that lets anything leave.

#### Step 4.7 — One of every record type is found by a query
- Behaviours: `etp.ld.everything-is-queryable`
- Tests: test_everything_is_queryable.py
- Depends on: 4.2, 4.3, 3.5
- Size: S

The conformance test names what is not yet in the fixtures and grows with them.

#### Step 4.8 — Lives, chains, strands and tracks in the graph
- Behaviours: `etp.ld.lives-in-the-graph`
- Tests: test_rdf_lives.py
- Depends on: 4.1, 3.3
- Size: M

After `kg/things-and-their-lives.md` Step 2.1.

#### Step 4.9 — The example queries; the house and the person as fixtures
- Behaviours: `etp.ld.examples-a-historian-would-run`
- Tests: test_sparql_examples_run.py
- Depends on: 4.8, 3.5
- Size: M

#### Step 4.10 — The click-around walk of Alpha's acceptance
- Behaviours: `etp.ld.the-acceptance-walk-is-a-test`
- Tests: EntitiesWorkedExamplesUITests.swift
- Depends on: 4.6, 4.9
- Size: M

App. After the screens its sentences name.

#### Step 4.11 — The published site carries the RDF as files
- Behaviours: `etp.ld.public-site-gets-a-static-export`
- Tests: test_site_static_rdf.py
- Depends on: 4.6, 2.5
- Size: S

R27. With `../export/public-site.md`.

#### Step 4.12 — The Linked Art profile
- Behaviours: `etp.ld.linked-art-profile`
- Tests: test_linked_art_profile.py
- Depends on: 4.8
- Size: M

Offered below the Release tier until Step 4.13 (R33; #4826).

#### Step 4.13 — The mapping and the labels are reviewed twice, independently, and validated by machine before 1.0
- Behaviours: `etp.ld.mapping-is-expert-reviewed-before-1-0`
- Tests: test_mapping_review_gate.py
- Depends on: 4.1
- Size: S

R41 (correcting R33). The test is the gate and runs the machine validation (Linked Art's JSON-LD shapes, the CIDOC-CRM RDFS); the two reviews are two separate sessions' work, recorded in the data file.

### Stage 5 — Places

#### Step 5.1 — The gazetteer and the name list as views of the Entities table; the preferred form
- Behaviours: `gazetteer.one-per-project`, `names.one-per-project`, `names.preferred-form-rule`
- Tests: test_project_gazetteer.py, test_project_name_list.py, test_preferred_form_rule.py
- Size: M

On the folded spec's fixtures.

#### Step 5.2 — Links confirmed; what an authority adds kept apart
- Behaviours: `gazetteer.links-proposed-confirmed`, `gazetteer.enrichment-kept-apart`
- Tests: test_authority_links_are_confirmed.py, test_enrichment_is_kept_apart.py
- Depends on: 5.1
- Size: M

After `kg/kg-enrichment.md` Step 2.2 (#1674) and `kg/people-and-lives.md` Step 1.3.

#### Step 5.3 — Merges proposed; quality shown
- Behaviours: `names.merge-is-a-proposal`, `gazetteer.quality-shown`
- Tests: test_name_list_merge_proposals.py, test_gazetteer_quality_counts.py
- Depends on: 5.1
- Size: M

After `kg/people-and-lives.md` Step 1.3.

#### Step 5.4 — The track of an entity
- Behaviours: `etp.place.track-of-an-entity`
- Tests: test_entity_track.py
- Size: S

Fichero Server.

#### Step 5.5 — The track drawn on either map; "as of" and Linked Places get a door
- Behaviours: `etp.place.track-drawn-on-either-map`, `etp.place.as-of-and-linked-places-have-a-door`
- Tests: EntityTrackMapTests.swift, PlaceAsOfTests.swift
- Depends on: 5.4
- Size: M

The historical map as ground waits for `../source/maps-and-georeference.md` Step 5.2; the contemporary map does not.

#### Step 5.6 — The gazetteer and the name list exported
- Behaviours: `gazetteer.export`
- Tests: test_gazetteer_export.py
- Depends on: 5.1, 2.4
- Size: M

### Stage 6 — Outside sources behind one interface

#### Step 6.1 — The interface, the registry, Wikidata as its first adapter
- Behaviours: `etp.authority.one-interface`
- Tests: test_authority_source_interface.py
- Size: M

With `kg/kg-enrichment.md` Step 2.1 (#4757).

#### Step 6.2 — Nothing restricted is sent unasked
- Behaviours: `etp.authority.nothing-restricted-is-sent-unasked`
- Tests: test_outside_lookup_passes_the_gate.py, OutsideLookupSheetTests.swift
- Depends on: 6.1, 2.5
- Size: M

R30. Before any new adapter.

#### Step 6.3 — FactGrid
- Behaviours: `etp.authority.factgrid`
- Tests: test_authority_factgrid.py
- Depends on: 6.2
- Size: S

#### Step 6.4 — The Getty vocabularies; categories matched to AAT
- Behaviours: `etp.authority.getty`
- Tests: test_authority_getty.py
- Depends on: 6.2
- Size: M

One adapter, three vocabularies.

#### Step 6.5 — The World Historical Gazetteer
- Behaviours: `etp.authority.whg`
- Tests: test_authority_whg.py
- Depends on: 6.2
- Size: S

With #5123.

#### Step 6.6 — The Biblioteca Nacional de España
- Behaviours: `etp.authority.bne`
- Tests: test_authority_bne.py
- Depends on: 6.2
- Size: S

#### Step 6.7 — The Bibliothèque nationale de France
- Behaviours: `etp.authority.bnf`
- Tests: test_authority_bnf.py
- Depends on: 6.2
- Size: S

#### Step 6.8 — The Gemeinsame Normdatei
- Behaviours: `etp.authority.gnd`
- Tests: test_authority_gnd.py
- Depends on: 6.2
- Size: S

#### Step 6.9 — PeriodO
- Behaviours: `etp.authority.periodo`
- Tests: test_authority_periodo.py
- Depends on: 6.2
- Size: S

#### Step 6.10 — Europeana
- Behaviours: `etp.authority.europeana`
- Tests: test_authority_europeana.py
- Depends on: 6.2, 2.8
- Size: S

#### Step 6.11 — Nomisma
- Behaviours: `etp.authority.nomisma`
- Tests: test_authority_nomisma.py
- Depends on: 6.2
- Size: S

#### Step 6.12 — VIAF and the Library of Congress
- Behaviours: `etp.authority.viaf-and-loc`
- Tests: test_authority_viaf_and_loc.py
- Depends on: 6.2
- Size: S

R13.

#### Step 6.13 — Pleiades and GeoNames
- Behaviours: `etp.authority.pleiades-and-geonames`
- Tests: test_authority_pleiades_and_geonames.py
- Depends on: 6.2
- Size: S

R13.

#### Step 6.14 — A federated query, asked for
- Behaviours: `etp.ld.federated-query-is-asked-for`
- Tests: test_sparql_federation_is_gated.py
- Depends on: 6.1, 6.2
- Size: M

R6. Until this lands, Step 1.1's refusal stands.

### Stage 7 — Library entries

#### Step 7.1 — Work, edition and copy
- Behaviours: `etp.lib.work-edition-copy`
- Tests: test_work_edition_copy.py
- Size: M

After `../source/structured-data.md` Step 2.5.

#### Step 7.2 — MARC records import
- Behaviours: `etp.lib.marc-records-import`
- Tests: test_marc_records_import.py
- Depends on: 7.1
- Size: M

#### Step 7.3 — BIBFRAME and Dublin Core records import
- Behaviours: `etp.lib.bibframe-and-dublin-core-import`
- Tests: test_bibframe_and_dublin_core_import.py
- Depends on: 7.1
- Size: M

#### Step 7.4 — A copy has a life; seen in the app; the book as a fixture
- Behaviours: `etp.lib.copy-has-a-life`, `etp.lib.seen-in-the-app`
- Tests: test_copy_has_a_life.py, LibraryRecordsImportTests.swift
- Depends on: 7.2, 3.2
- Size: M

#### Step 7.5 — Library exports
- Behaviours: `etp.lib.exports`
- Tests: test_library_export.py
- Depends on: 7.1, 2.4
- Size: S

R16: BIBFRAME and Dublin Core out; no MARC out.

### Stage 8 — Archaeological data

#### Step 8.1 — Finds, contexts and find spots
- Behaviours: `etp.arch.find-context-spot`
- Tests: test_arch_find_context_spot.py
- Depends on: 2.3
- Size: M

Human remains sensitive by default from the first step.

#### Step 8.2 — Stratigraphic relations
- Behaviours: `etp.arch.stratigraphy-is-relations`
- Tests: test_arch_stratigraphic_relations.py
- Depends on: 8.1
- Size: S

#### Step 8.3 — Registers import as tables
- Behaviours: `etp.arch.registers-import-as-tables`
- Tests: test_arch_registers_import.py
- Depends on: 8.2
- Size: M

#### Step 8.4 — Finds and contexts seen in the app; the find as a fixture
- Behaviours: `etp.arch.seen-in-the-app`
- Tests: ArchContextPageTests.swift
- Depends on: 8.2
- Size: M

#### Step 8.5 — The matrix drawn from the relations
- Behaviours: `etp.arch.matrix-is-drawn-from-the-relations`
- Tests: test_arch_matrix_layout.py, ArchMatrixViewTests.swift
- Depends on: 8.2
- Size: M

R14. The layout on Fichero Server, the drawing in the Reader; two batches if it passes 2,500 lines.

#### Step 8.6 — The matrix edited where it is drawn
- Behaviours: `etp.arch.matrix-is-edited-where-it-is-drawn`
- Tests: test_arch_matrix_edits.py, ArchMatrixEditTests.swift
- Depends on: 8.5
- Size: M

R14.

#### Step 8.7 — Phases, features and the matrix's checks
- Behaviours: `etp.arch.matrix-phases-and-checks`
- Tests: test_arch_matrix_phases_and_checks.py
- Depends on: 8.6
- Size: M

R14.

#### Step 8.8 — The matrix and the excavation's records exported
- Behaviours: `etp.arch.matrix-exports`, `etp.arch.exports`
- Tests: test_arch_matrix_export.py, test_arch_export.py
- Depends on: 8.5, 2.4
- Size: M

#### Step 8.9 — A matrix made elsewhere is read
- Behaviours: `etp.arch.matrix-imports`
- Tests: test_arch_matrix_import.py
- Depends on: 8.6
- Size: M

R36 and R42. The table of relations (CSV edge list) first; Graphviz DOT second.

### Stage 9 — 3D models, point clouds and reflectance images

#### Step 9.1 — A 3D model is a source kind
- Behaviours: `etp.model3d.is-a-source-kind`
- Tests: test_3d_model_is_a_source.py
- Size: M

With #5366. glTF and GLB are converted to USDZ on import with GLTFKit2 (MIT; approved, R34) through the platform's own USDZ writer, the original kept.

#### Step 9.2 — The 3D viewer
- Behaviours: `etp.model3d.viewer`
- Tests: Model3DViewerTests.swift
- Depends on: 9.1
- Size: M

#### Step 9.3 — A point and an area on a model are segments
- Behaviours: `etp.model3d.point-and-area-are-segments`
- Tests: test_3d_segment.py
- Depends on: 9.2
- Size: M

#### Step 9.4 — Object Capture as a recipe tool; the headset later
- Behaviours: `etp.model3d.object-capture-is-a-recipe-tool`, `etp.model3d.vision-pro-later`
- Tests: test_object_capture_tool.py, ObjectCaptureToolTests.swift
- Depends on: 9.1
- Size: M

The headset is not built in this step or any other; the line is carried here so it has a home.

#### Step 9.5 — Models, clouds and reflectance images export with their marks
- Behaviours: `etp.model3d.exports-with-its-marks`
- Tests: test_3d_model_export.py
- Depends on: 9.3, 2.4
- Size: S

#### Step 9.6 — A point cloud is a source kind
- Behaviours: `etp.model3d.point-cloud-is-a-source-kind`
- Tests: test_point_cloud_is_a_source.py
- Size: M

R15, R35. PLY by Fichero's own reader; LAS and LAZ with laspy and its lazrs backend (BSD-2-Clause, MIT); E57 with pye57 (MIT, over libE57Format, BSL-1.0). One reader a batch if it passes 2,500 lines.

#### Step 9.7 — The point cloud viewer
- Behaviours: `etp.model3d.point-cloud-viewer`
- Tests: PointCloudViewerTests.swift, test_point_cloud_tiles.py
- Depends on: 9.6
- Size: M

R15. The tiling on Fichero Server, the renderer in the app; two batches if it passes 2,500 lines.

#### Step 9.8 — A reflectance image is a source kind
- Behaviours: `etp.model3d.rti-is-a-source-kind`
- Tests: test_rti_is_a_source.py
- Size: M

R15.

#### Step 9.9 — The reflectance image's light
- Behaviours: `etp.model3d.rti-relight-viewer`
- Tests: RTIViewerTests.swift, test_rti_render.py
- Depends on: 9.8
- Size: M

R15.

#### Step 9.10 — Marks on clouds and reflectance images
- Behaviours: `etp.model3d.marks-on-clouds-and-reflectance-images`
- Tests: test_cloud_and_rti_segments.py
- Depends on: 9.3, 9.7, 9.9
- Size: M

R15.

### Stage 10 — Searching the graph

#### Step 10.1 — Names, things, places, statements and categories as their own rows
- Behaviours: `etp.search.keyword-rows-for-every-kind`
- Tests: test_search_rows_for_every_kind.py, SearchEntityRowsTests.swift
- Size: M

Fichero Server, on the search route that exists; the rows are drawn with `kg/kg-rendering.md` Step 1.5 (#4604). `kg/kg-confidence-and-provenance.md` Step 4.4 (#6770) later extends the same route.

#### Step 10.2 — A search compiles to SPARQL by one function
- Behaviours: `etp.search.compiles-to-sparql-by-one-function`
- Tests: test_search_compiles_to_sparql.py
- Depends on: 4.2
- Size: M

Fichero Server. With `../ui/search.md` Step 5.1 (#7207: one request carries every kind).

#### Step 10.3 — Graph tokens on Fichero Server
- Behaviours: `etp.search.graph-is-written-with-tokens`
- Tests: test_graph_search_tokens.py, GraphSearchTokensTests.swift
- Depends on: 10.2
- Size: M

The tokens for kind, category, relation, role, event, date and place first; a token whose data is not built yet (strand, holder, rights) is added by the step that builds the data. The Swift test is Step 10.4's batch.

#### Step 10.4 — Graph in the search button's menu
- Behaviours: `etp.search.three-ways-of-writing-one-search`
- Tests: SearchKindMenuGraphTests.swift
- Depends on: 10.3
- Size: M

App. With `../ui/search.md` Step 3.9 (one grammar of tokens in the field).

#### Step 10.5 — Results as rows that open
- Behaviours: `etp.search.results-are-rows-that-open`
- Tests: GraphSearchResultsTests.swift
- Depends on: 10.4
- Size: M

#### Step 10.6 — Show Query, Save, Run Again, Export Results
- Behaviours: `etp.search.every-search-opens-saves-reruns-and-exports`
- Tests: SearchShowQueryTests.swift, test_search_export_results.py
- Depends on: 10.5, 2.4
- Size: M

With `kg/kg-store-and-query.md` Steps 5.2 and 5.3 (#7549).

#### Step 10.7 — Ask shows its search before it runs
- Behaviours: `etp.search.ask-shows-its-search-first`
- Tests: test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift
- Depends on: 10.4
- Size: M

#### Step 10.8 — Counts and spans
- Behaviours: `etp.search.counts-and-spans`
- Tests: test_search_counts_and_spans.py
- Depends on: 10.3, 4.8
- Size: M

#### Step 10.9 — Gaps in chains
- Behaviours: `etp.search.gaps-in-chains`
- Tests: test_search_gaps_in_chains.py
- Depends on: 10.3, 4.8
- Size: S

#### Step 10.10 — Sources disagree
- Behaviours: `etp.search.sources-disagree`
- Tests: test_search_sources_disagree.py
- Depends on: 10.3
- Size: S

#### Step 10.11 — Within steps by relation
- Behaviours: `etp.search.within-steps-by-relation`
- Tests: test_search_within_steps.py
- Depends on: 10.3
- Size: M

After `kg/kg-store-and-query.md` Step 2.4 (#6758: every walk bounded).

#### Step 10.12 — Near and far
- Behaviours: `etp.search.near-and-far`
- Tests: test_search_near_and_far.py
- Depends on: 10.3
- Size: M

#### Step 10.13 — What may leave
- Behaviours: `etp.search.what-may-leave`
- Tests: test_search_what_may_leave.py
- Depends on: 10.3, 2.4
- Size: S

### Stage 11 — From the page to a statement

Added 2026-12-15 (R43). Every step here is language agnostic and corpus agnostic: what differs by language
or by genre is data, and each step's tests include at least one page in a right-to-left script and one in a
script that is neither Latin nor Arabic where the step reads text. Engine before app; every step at most 40 files and 2,500 lines. The checks (11.3 to
11.6, 11.18), the gold set (11.7, 11.21, 11.23) and the translation (11.25, with the children's steps) can be
built beside the extraction (11.1, 11.9 to 11.13, 11.15 to 11.17, 11.19, 11.20) and the paragraph and app steps
(11.2, 11.8, 11.14, 11.22, 11.24, 11.26); the recipe's stages and their pages in the Recipe Designer (11.27 to
11.31) follow the checks and the review; the views (11.32 to 11.39, "Making sense of it: views") follow the first
extraction. Steps 11.40 to 11.92 are the fifth pass: a statement's versions (11.40, 11.41), the taxonomy in
extraction (11.42 to 11.44, 11.68), the deterministic outputs (11.45 to 11.59), the automatic run, the folder's
Overview and the one review queue (11.60 to 11.67), more of the graph (11.69 to 11.78) the structural
predictions (11.79) the health of a graph that exists (11.80, 11.81) the two built-in sets of views (11.82 to 11.84) the biography (11.85 to 11.87) render, review, repair (11.88 to 11.91) and the Statements recipe in plain words (11.92).

#### Step 11.1 — The statement shape: evidence and reading, roles in an event, who says so, modality, a denial, the date as written (#7937)
- Behaviours: `etp.statement.evidence-and-reading-are-two-layers`, `etp.statement.an-event-with-roles-is-the-shape`, `etp.statement.who-says-so-is-a-named-field`, `etp.statement.modality-is-its-own-value`, `etp.statement.a-denial-is-kept-and-is-not-a-rejection`
- Tests: test_statement_evidence_and_reading.py, test_event_roles_shape.py, test_reported_speech_fills_attribution.py, test_modality_values.py, test_denial_is_not_rejection.py
- Size: M

Fichero Server: the record and its migration only; no extractor changes. `speaker_*` and `attribution_chain` are used as they are. The step adds every field of the shape; the lines on dates, status, a person listed as property, an image and the review's provenance are tested by the steps that first fill them (11.4, 11.10, 11.11, 11.15).

#### Step 11.2 — The Inspector shows who says so, how it is said, a denial, the roles of an event and the date as written (#7938)
- Behaviours: `etp.screen.the-statement-shape-is-seen`
- Tests: StatementShapeInspectorTests.swift
- Depends on: 11.1
- Size: M

App, on the fields of Step 11.1; every row opens its words on the page.

#### Step 11.3 — Grounding is a verbatim slice with offsets; old spellings match and are never rewritten (#7939)
- Behaviours: `etp.extract.grounding-is-a-verbatim-slice-with-offsets`, `etp.extract.old-spelling-matches-and-is-never-rewritten`
- Tests: test_grounding_by_offsets.py, test_grounding_spelling_tolerance.py
- Depends on: 11.1
- Size: M

Fichero Server. Replaces the share-of-words test in `knowledge/svo_quality.py`; the old function stays for the callers this step does not move, marked as not a grounding check.

#### Step 11.4 — Dates read from words, Roman numerals, feast days and other calendars; the date gate replaced (#7940)
- Behaviours: `etp.extract.dates-are-read-from-words-and-calendars`, `etp.statement.a-date-keeps-its-words-precision-and-calendar`
- Tests: test_dates_from_words_and_calendars.py, test_statement_dates_shape.py
- Depends on: 11.1
- Size: M

Fichero Server. Related: #3314, #4936, #5542 (calendars on a segment; feast days).

#### Step 11.5 — Amounts and measures read as written; words against figures and lines against totals are cross-checked (#7941)
- Behaviours: `etp.extract.amounts-and-totals-are-cross-checked`
- Tests: test_amount_cross_checks.py
- Depends on: 11.1
- Size: M

Fichero Server. One reader of amounts, shared with `../source/structured-data.md` Step 1.3 (Alpha row 18): whichever is built first builds it in `knowledge/units.py`, and the other uses it.

#### Step 11.6 — A living person is never sent to a model unasked: the check in the extraction, review and translation path (#7942)
- Behaviours: `etp.extract.a-living-person-is-not-sent-unasked`
- Tests: test_living_person_check_in_extraction.py
- Size: S

Fichero Server (R30, R40). The held pages appear in the Waiting for You list, whose screen is Step 2.7's.

#### Step 11.7 — The gold set rebuilt across domains and languages, with a held-out third, and a statement scorer (#7943)
- Behaviours: `etp.extract.gold-set-spans-domains-and-languages`, `etp.extract.statements-are-scored-part-by-part`
- Tests: test_gold_set_coverage.py, test_statement_scorer.py
- Depends on: 11.1
- Size: M

Fichero Server tests and fixtures. Measurement only: no rule, prompt example or test of another step may be taken from a gold page.

#### Step 11.8 — The paragraph's own repairs: years before 1000 and their order, article and capital, a label once, the English short name, the same object twice, "as of" (#7944)
- Behaviours: `etp.para.the-renderers-own-repairs`
- Tests: test_paragraph_repairs.py
- Size: M

Fichero Server renderer, on statements that are already right (#7822 points 7, 8, 11, 12, 14, 15, 16). Waits for no extraction step.

#### Step 11.9 — A model extracts into the richer shape: events with roles, who says so, modality, denials, dates as written (#7945)
- Behaviours: `etp.extract.a-model-extracts-into-the-shape`, `etp.statement.the-shape-is-language-neutral`
- Tests: test_extraction_schema_shape.py, test_shape_is_language_neutral.py
- Depends on: 11.1, 11.3, 11.4, 11.6
- Size: M

Fichero Server: the schema, the prompt and the write path, with the checks of Steps 11.3 and 11.4 applied to every value. Ships the example query "everyone a source says could not sign".

#### Step 11.10 — People and places as worded: kinship, status, occupation, the name as written, signing, unnamed people; the place's parents and the tie to it (#7946)
- Behaviours: `etp.extract.people-and-places-as-worded`, `etp.statement.status-and-occupation-as-worded`, `etp.statement.a-person-listed-as-property-is-never-a-link-of-a-chain`
- Tests: test_extraction_people_and_places.py, test_status_as_worded.py, test_person_listed_as_property.py
- Depends on: 11.9
- Size: M

Fichero Server: the schema of Step 11.9 extended, with the write path for each new part.

#### Step 11.11 — Things as worded: quantity, material, measurements, condition, dating method, holder and number; a valuation as an attestation; an image is a thing (#7947)
- Behaviours: `etp.extract.things-as-worded-and-valuations`, `etp.statement.an-image-is-a-thing-apart-from-whom-it-shows`
- Tests: test_extraction_things_and_valuations.py, test_image_is_a_thing.py
- Depends on: 11.9, 11.5
- Size: M

Fichero Server. Feeds the entries and cards of `../source/structured-data.md`; makes no second inventory model.

#### Step 11.12 — The document's own facts, and a label for the source: kind of writing, date, place, who drew it up or certified it, folio, who signed (#7948)
- Behaviours: `etp.extract.the-documents-own-facts-give-the-source-a-label`
- Tests: test_document_facts_and_source_label.py
- Depends on: 11.9
- Size: M

Fichero Server. The label is what Step 11.22 attributes to.

#### Step 11.13 — Genres are an open list a project extends, each with guidance for the model; no code branches on one (#7949)
- Behaviours: `etp.extract.genres-are-guidance-on-an-open-list`
- Tests: test_genres_are_open_guidance.py, test_no_code_branches_on_a_genre.py
- Depends on: 11.12
- Size: M

Fichero Server (R43). The app half is Step 11.14.

#### Step 11.14 — Genres listed, added and edited in the app; a document's genre in its Inspector (#7950)
- Behaviours: `etp.screen.genres-are-listed-and-edited`
- Tests: GenresListTests.swift
- Depends on: 11.13
- Size: S

App, on the routes of Step 11.13.

#### Step 11.15 — A review model second-guesses every statement of a page in one call: keep, fix or reject, with a reason (#7824)
- Behaviours: `etp.extract.a-review-model-judges-each-statement-by-page`, `etp.extract.provenance-says-proposer-reviewer-and-reason`
- Tests: test_review_stage_by_page.py, test_statement_provenance_of_review.py
- Depends on: 11.9
- Size: M

Fichero Server (#7824). A fix passes the same checks as a proposal.

#### Step 11.16 — The parser tier stays as an optional proposer, in the same shape and under the same checks (#7823)
- Behaviours: `etp.extract.the-parser-tier-is-an-optional-proposer`
- Tests: test_parser_tier_shape.py
- Depends on: 11.3, 11.4
- Size: M

Fichero Server (#7823). Nothing built is dropped; the tier is no longer the base.

#### Step 11.17 — Short and repeated mentions in one document are linked as proposals; two people of one name are never merged (#7951)
- Behaviours: `etp.extract.mentions-in-one-document-are-linked-as-proposals`
- Tests: test_mentions_linked_as_proposals.py
- Depends on: 11.9
- Size: S

Fichero Server. The proposals are decided where every same-entity proposal is (`kg/people-and-lives.md` Step 1.3, Alpha row 24).

#### Step 11.18 — Two once-only events that cannot both hold are proposed as a disagreement (#7952)
- Behaviours: `etp.extract.once-only-events-that-disagree-are-proposed`
- Tests: test_once_only_contradictions.py
- Depends on: 11.4
- Size: S

Fichero Server. The links are seen and decided in the Inspector's links list (Step 1.4).

#### Step 11.19 — When the extractor changes, what was decided is kept: new proposals beside old statements, nothing confirmed replaced (#7953)
- Behaviours: `etp.extract.a-changed-extractor-keeps-what-was-decided`
- Tests: test_reextraction_keeps_decisions.py
- Depends on: 11.9
- Size: S

Fichero Server; stands on versioned prompts (`kg/kg-entities-and-statements.md` Step 1.1, #6278).

#### Step 11.20 — The run says its model, its cost and its fit before it starts: local by default, cloud when chosen, under the cap (#7954)
- Behaviours: `etp.extract.the-run-says-its-model-its-cost-and-its-fit`
- Tests: test_extraction_run_estimate.py
- Depends on: 11.15
- Size: S

Fichero Server, shown in the recipe's run sheet that exists.

#### Step 11.21 — The bake-off on the gold set: the parser tier, a local model with and without review, the cloud models chosen (#7955)
- Behaviours: `etp.extract.statements-are-scored-part-by-part`
- Tests: test_statement_scorer.py
- Depends on: 11.7, 11.15, 11.16
- Size: S

Fichero Server; numbers feed the model-precision screen (#7758). Cloud spend at most five dollars; only public-domain, invented or expressly permitted pages leave the Mac.

#### Step 11.22 — The paragraph attributes by default, and stays attributed when a person confirms (#7822)
- Behaviours: `etp.para.attributed-by-default-and-on-confirmation`, `etp.para.an-event-is-one-sentence-and-a-teller-is-named-once`
- Tests: test_paragraph_attributes_by_default.py, test_paragraph_events_and_tellers.py
- Depends on: 11.12, 11.8
- Size: M

Fichero Server renderer (#7822 points 1, 2, 6, 10). `kg.para.person-decision-is-plain` stands: no hedge. Until Step 11.12's label exists for a document the clause says "according to a source".

#### Step 11.23 — Gold pages through extraction, review and the paragraph, scored end to end (#7956)
- Behaviours: `etp.para.gold-pages-are-read-end-to-end`
- Tests: test_gold_pages_end_to_end.py
- Depends on: 11.7, 11.22, 11.15
- Size: S

Fichero Server tests, with recorded model answers; the paragraph's hand-made evaluation set stays.

#### Step 11.24 — The frame's lists, dates and plurals from published locale data; Grammatical Framework measured as a spike (#7957)
- Behaviours: `etp.para.the-frame-comes-from-published-locale-data`
- Tests: test_paragraph_frame_from_locale_data.py
- Size: M

Fichero Server (#7822 point 17). OWNER QUESTION OPEN: the owner ruled that point 17 builds on Grammatical Framework; the review found it buys little while statements keep their own words. This step builds the locale-data frame (published work, deterministic) and reports the spike; it removes nothing and decides nothing.

#### Step 11.25 — The translated paragraph's label, the name kept, an institution glossed once, a period term in brackets, the same passage opened (#7825)
- Behaviours: `etp.lang.one-design-for-translation`
- Tests: test_translation_one_design.py
- Size: S

Fichero Server (#7825, merged into #7162's design). The Reader's half is Step 11.26.

#### Step 11.26 — The translated paragraph in the Reader, labelled "Translation · machine · from <language>", with a way back (#7958)
- Behaviours: `etp.screen.the-translated-paragraph-is-labelled`
- Tests: TranslatedParagraphReaderTests.swift
- Depends on: 11.25
- Size: S

App; the screen half of Step 11.25, on the Reader's paragraph (Alpha row 23).

#### Step 11.27 — The knowledge pipeline is a recipe: Extract, Review, Check, Write, Paragraph, each a stage with its settings (#7959)
- Behaviours: `etp.recipe.knowledge-pipeline-is-five-stages`
- Tests: test_knowledge_recipe_stages.py
- Depends on: 11.13, 11.15, 11.3, 11.4, 11.5, 11.6
- Size: M

Fichero Server: the stages and their settings as recipe data, on the recipe engine that exists (`../source/recipe-designer.md`, `../source/processing-model.md`). The Recipe Designer's pages are Step 11.28.

#### Step 11.28 — The five knowledge stages in the Recipe Designer: a stage page each, with its model, guidance, schema version and cap (#7960)
- Behaviours: `etp.screen.knowledge-stages-in-the-recipe-designer`
- Tests: KnowledgeStagesDesignerTests.swift
- Depends on: 11.27
- Size: M

App, on Step 11.27, in the Recipe Designer's stage pages (`../source/recipe-designer.md`, sections 5 to 8).

#### Step 11.29 — Try the knowledge stages on a sample page: the extracted and the reviewed statements, with every verdict, and nothing written (#7961)
- Behaviours: `etp.recipe.try-on-a-sample-page-writes-nothing`
- Tests: test_knowledge_recipe_dry_run.py
- Depends on: 11.27
- Size: M

Fichero Server: the dry run. Its screen is Step 11.30.

#### Step 11.30 — The sample page's extracted and reviewed statements side by side in the Recipe Designer, with the verdicts and the page (#7962)
- Behaviours: `etp.screen.extracted-and-reviewed-side-by-side`
- Tests: KnowledgeTrySideBySideTests.swift
- Depends on: 11.29, 11.28
- Size: M

App, on Step 11.29.

#### Step 11.31 — The bake-off is a recipe comparison: knowledge stages compared on the project's sample pages and on the gold set, in the designer's Compare (#7963)
- Behaviours: `etp.recipe.bake-off-is-a-recipe-comparison`
- Tests: test_knowledge_recipe_compare.py
- Depends on: 11.21, 11.27
- Size: M

Fichero Server, with its rows in the Compare table that exists (`../source/recipe-designer.md`, section 8). One comparison path: the recipe's own (`recipes/bakeoff.py`), given the statement scorer.

#### Step 11.32 — View data from the statement graph, every mark with its statements; a table for each kind of event with columns from its roles, totals with units (#7964)
- Behaviours: `etp.view.every-view-is-derived-from-statements-by-a-query`, `etp.view.a-table-for-each-kind-of-event`
- Tests: test_view_marks_have_evidence.py, test_event_tables.py
- Depends on: 11.9, 11.5
- Size: M

Fichero Server. Builds on the dataset query and record stream that exist (`../explore/tables-and-counts.md`, `kg/kg-tables.md`); no model anywhere in a view.

#### Step 11.33 — The event tables in the app: sorted, filtered, grouped, totalled, exported; a cell opens its statements and their words on the page (#7965)
- Behaviours: `etp.screen.event-tables-open-their-statements`
- Tests: EventTablesTests.swift
- Depends on: 11.32
- Size: M

App, in the table view that exists (`kg/kg-tables.md`, the Dataset view modes).

#### Step 11.34 — Counts, sums and medians over time and by category at any level, and a pivot across two dimensions, with units and with disagreement shown (#7966)
- Behaviours: `etp.view.charts-count-and-sum-with-units-and-show-disagreement`, `etp.view.a-pivot-counts-across-two-dimensions`
- Tests: test_view_counts_and_pivot.py
- Depends on: 11.32
- Size: M

Fichero Server. Extends `explore.count.by-category-rolls-up`, `explore.count.sums-keep-units-apart` and `explore.count.cross-table-of-two-fields` to the statement shape; their lines stay theirs.

#### Step 11.35 — Charts and the pivot drawn in the app: bars, lines and stacks over time and by category; a bar or a cell opens its statements (#7967)
- Behaviours: `etp.screen.charts-and-pivot-open-their-statements`
- Tests: KGChartsAndPivotTests.swift
- Depends on: 11.34, 11.33
- Size: M

App, with Swift Charts as the kind chart that exists does (`EntityKindChartView`, `explore.count.kind-chart-is-the-first-tenant`).

#### Step 11.36 — The network, the timeline and the map read the shape: edges are kinds of event, dates are spans at their precision, places keep their hierarchy and uncertainty (#7968)
- Behaviours: `etp.view.network-timeline-and-map-read-the-shape`
- Tests: test_view_network_timeline_map.py
- Depends on: 11.32
- Size: M

Fichero Server: the data for three views that exist (`../explore/networks.md`, `../explore/time.md`, `../explore/place.md`; #5551, #5037). Their lines stay theirs.

#### Step 11.37 — The network, timeline and map in the app draw what the shape holds, and every node, edge, bar and pin opens its statements (#7969)
- Behaviours: `etp.screen.network-timeline-and-map-open-their-statements`
- Tests: KGViewsOpenStatementsTests.swift
- Depends on: 11.36
- Size: M

App: `KGTimelineView`, `KGMapView`, `KGScopeMapView` and the graph view, as Library view modes where #5037 asks.

#### Step 11.38 — The disagreement view: rival statements side by side, each with its source and its words, and the checks that failed (#7970)
- Behaviours: `etp.view.disagreements-side-by-side`
- Tests: test_disagreement_view.py, DisagreementViewTests.swift
- Depends on: 11.18, 11.5, 11.33
- Size: M

Fichero Server and app (a small route and a table); beside the search question "sources disagree" (Step 10.10).

#### Step 11.39 — A view is saved, placed on the canvas and exported as an image, as CSV and as the SPARQL that made it (#7971)
- Behaviours: `etp.view.views-are-saved-placed-on-the-canvas-and-exported-with-their-query`
- Tests: test_view_export_carries_its_query.py, KGViewSaveAndCanvasTests.swift
- Depends on: 11.33, 11.35
- Size: M

Fichero Server and app; on the saved-view record (ruled 2026-10-04, #5063: it stores the question and re-runs on open) and Show Query (Step 10.6).

#### Step 11.40 — Every change to a statement is a revision, never an overwrite; evidence is re-anchored when the transcription changes (#7972)
- Behaviours: `etp.statement.every-change-is-a-revision`, `etp.statement.evidence-is-re-anchored-when-the-transcription-changes`
- Tests: test_statement_revisions.py, test_statement_reanchoring.py
- Depends on: 11.1
- Files: fichero-server/src/fichero_server/knowledge/statement_revisions.py, fichero-server/src/fichero_server/knowledge/statement_reanchor.py, fichero-server/src/fichero_server/api/routes/claim/revisions.py
- Done when: every save of a statement that changes its shape writes a revision with who and why, a revision can be reverted by a route, and re-anchoring moves a span to where its words now sit.
- Size: M

Fichero Server (#7972). The history's screen is Step 11.41.

*Built:* (#7972) revisions, the revert and revisions routes, and `reanchor_statements`. *Not built:* nothing calls the re-anchoring when a reading is replaced; the curation and re-extraction writers do not record who changed a statement.

#### Step 11.41 — A statement's history in the Inspector: its versions side by side, who made each and why, and revert (#7981)
- Behaviours: `etp.screen.a-statements-history-is-seen-and-reverted`
- Tests: StatementHistoryTests.swift
- Depends on: 11.40, 11.2
- Files: fichero/fichero/Services/StatementService.swift, fichero/fichero/Views/Inspector/Source/Sections/StatementHistoryView.swift, fichero/fichero-core/Sources/FicheroCore/Statements/StatementHistory.swift
- Done when: the Inspector lists a statement's versions with who made each and why, and Revert to This Version restores one.
- Size: S

App, on Step 11.40.

*Built:* (#7972) the History view and Revert to This Version. *Not built:* the side-by-side view of both readings.

#### Step 11.42 — Extraction speaks the taxonomy: kinds from the closed list, the project's categories first, the sources' word always kept (#7973)
- Behaviours: `etp.extract.speaks-the-taxonomy`
- Tests: test_extraction_speaks_the_taxonomy.py
- Depends on: 11.9, 11.15
- Size: M

Fichero Server (#7973; `kg/ontological-layer.md`, "The entity taxonomy, in one place"). Needs the kinds as one answer (#7377, #7379) and the category trees (`../source/structured-data.md` Step 2.2); the trees are edited where #7380 puts them.

#### Step 11.43 — Starter trees offered from a published vocabulary: branches of the Getty AAT's Objects facet, picked, renamed, pruned and extended by the person (#7983)
- Behaviours: `etp.taxonomy.starter-trees-from-a-vocabulary-are-offered`
- Tests: test_starter_trees_from_a_vocabulary.py, StarterTreesOfferTests.swift
- Size: M

Fichero Server and app (#7973, part 2). On the starter trees of `../source/structured-data.md` Step 2.6 (R29). A pinned snapshot ships as data; the live Getty adapter is Step 6.4.

#### Step 11.44 — Proposed memberships and model-made categories reviewed in bulk: accept, rename, merge, move or delete, many at once, each opening its words (#7984)
- Behaviours: `etp.screen.proposed-memberships-and-categories-are-reviewed-in-bulk`
- Tests: MembershipsBulkReviewTests.swift
- Depends on: 11.42
- Size: M

Also waits for Step 11.68, which has the later number (Alpha row 22.54 waits for rows 22.51 and 22.52). App (#7973, part 4, and R47); accepted and refused memberships are training rows (`proto.taxonomy.accepted-memberships-are-training-rows`). The same rows appear in the one review queue (Step 11.66).

#### Step 11.45 — Indexes of persons, places, things and subjects, with folio references and the variants of each name grouped (#7985)
- Behaviours: `etp.out.indexes`
- Tests: test_out_indexes.py
- Depends on: 11.32, 11.10
- Size: M

Fichero Server. The index as a genre of reading is `kg/kg-readable-representation.md`'s (#4653); this is its data from the statement shape.

#### Step 11.46 — A calendar of documents (regesta): one entry per document, generated from its own facts and its events (#7986)
- Behaviours: `etp.out.calendar-of-documents`
- Tests: test_out_calendar_of_documents.py
- Depends on: 11.32, 11.12
- Size: M

Fichero Server. The regest as a genre is `kg/kg-readable-representation.md`'s (#4653); composed by the paragraph's tables, no model.

#### Step 11.47 — A concordance and glossary of the sources' own terms: each with its contexts, its variants, its dates and the category a person accepted (#7987)
- Behaviours: `etp.out.concordance-and-glossary`
- Tests: test_out_glossary.py
- Depends on: 11.32, 11.10
- Size: M

Fichero Server. Beside `explore.corpus.keyword-in-context` and `../explore/concepts-and-terms.md`, whose lines stay theirs.

#### Step 11.48 — "What needs your eye": a report of failed totals, words against figures, missing prices and dates, unidentified items, refused spans and changed evidence (#7988)
- Behaviours: `etp.out.what-needs-your-eye`
- Tests: test_out_quality_report.py
- Depends on: 11.32, 11.5, 11.3
- Size: M

Fichero Server. Gathers what the checks already flag; decides nothing.

#### Step 11.49 — The indexes, the calendar of documents, the glossary and "What Needs Your Eye" in the app, every entry opening its source (#7989)
- Behaviours: `etp.screen.indexes-calendar-glossary-and-report`
- Tests: KGOutputsFirstFourTests.swift
- Depends on: 11.45, 11.46, 11.47, 11.48, 11.33
- Size: M

App, on Steps 11.45 to 11.48, as forms of the table view of Step 11.33.

#### Step 11.50 — Two records compared over time: an inventory against a later one or an auction, what is in both, what is gone, what was sold, what changed condition or value (#8003)
- Behaviours: `etp.out.comparison-of-two-records-over-time`
- Tests: test_out_compare_two_records.py
- Depends on: 11.32, 11.11
- Size: M

Fichero Server. Rests on a thing being its mentions (`kg/things-and-their-lives.md` Step 1.1, #7381): only accepted same-thing links join two lines.

#### Step 11.51 — Price series by category and year: medians and ranges in one unit, outliers flagged, conversion only by a stated rate (#7991)
- Behaviours: `etp.out.price-series`
- Tests: test_out_price_series.py
- Depends on: 11.34
- Size: M

Fichero Server; on the counts of Step 11.34.

#### Step 11.52 — Flows of ownership and custody: from whom to whom, how much, in a period, as data for a flow diagram (#8004)
- Behaviours: `etp.out.flows-of-ownership-and-custody`
- Tests: test_out_flows.py
- Depends on: 11.32
- Size: M

Fichero Server. `explore.count.flows` owns the diagram; this is its data from chains (`kg/things-and-their-lives.md` Step 2.1, #7383).

#### Step 11.53 — The comparison, the price series and the flows drawn in the app, each mark opening its statements (#8005)
- Behaviours: `etp.screen.comparisons-series-and-flows`
- Tests: KGCompareSeriesFlowsTests.swift
- Depends on: 11.50, 11.51, 11.52, 11.35
- Size: M

App, on Steps 11.50 to 11.52.

#### Step 11.54 — TEI of the transcription with persName, placeName, objectName, date and measure tagged from the statements (#8000)
- Behaviours: `etp.out.tei-tagged-from-statements`
- Tests: test_out_tei_from_statements.py
- Depends on: 11.10, 11.11
- Size: M

Fichero Server. TEI out is the source model's (`source.format.tei-out`, #4945, #7791); this adds the tags the statements give. Passes the gate for what leaves (Step 2.4).

#### Step 11.55 — Lists of people by role: every notary, witness, godparent, appraiser or buyer, with dates, places and the documents that name them (#7992)
- Behaviours: `etp.out.lists-of-people-by-role`
- Tests: test_out_people_by_role.py
- Depends on: 11.32, 11.10
- Size: S

Fichero Server, shown in the event tables of Step 11.33 (a 'by role' grouping; no new screen).

#### Step 11.56 — A citation for each statement, in the project's style, and as CSL data (#8001)
- Behaviours: `etp.out.a-citation-for-each-statement`
- Tests: test_out_statement_citations.py
- Depends on: 11.12
- Size: S

Fichero Server. Citation rendering is `../source/citations-and-bibliography.md`'s (`cite.record.archival-form`, `cite.record.style-is-per-project`; #7694); this gives every statement one.

#### Step 11.57 — Catalogue records from the graph: a Linked Art record for a thing, and a record for a person (#8002)
- Behaviours: `etp.out.catalogue-records`
- Tests: test_out_catalogue_records.py
- Depends on: 11.11
- Size: M

Fichero Server. The Linked Art profile is `etp.ld.linked-art-profile` (Step 4.12); this is the single record. Offered below the Release tier until Step 4.13's reviews (R41).

#### Step 11.58 — A data package: the tables of the views as CSV and XLSX, the graph as RDF, and a README of provenance (#8006)
- Behaviours: `etp.out.data-package`
- Tests: test_out_data_package.py
- Depends on: 11.39
- Size: M

Fichero Server. A layer of the open bundle (`profile.bundle.is-an-ro-crate`, `../export/open-standards-profile.md`); passes the gate and is one audit row.

#### Step 11.59 — The exports in the app: TEI, citations, catalogue records and the data package under File › Export, each saying first what is withheld (#8007)
- Behaviours: `etp.screen.the-exports-are-in-the-export-menu`
- Tests: KGOutputsExportMenuTests.swift
- Depends on: 11.54, 11.56, 11.57, 11.58
- Size: S

App, on Steps 11.54 and 11.56 to 11.58; the withheld report and the asks-first sheet are Step 2.7's.

#### Step 11.60 — Adding sources runs the project's default knowledge recipe in the background: local by default, cloud only when chosen and under the cap, with a setting for how much runs unasked (#7974)
- Behaviours: `etp.auto.adding-sources-runs-the-knowledge-recipe`
- Tests: test_auto_run_on_added_sources.py
- Depends on: 11.27, 11.20
- Size: M

Fichero Server (R48). On the recipe stages of Step 11.27 and the run estimate of Step 11.20; the run is an ordinary run in the Activity window, under the spend cap (`ai.where.cloud-spend-cap`, `designer.budget.run-cap`).

#### Step 11.61 — A re-run does only what changed (a new page, a corrected transcription, a better model) and keeps every decision, re-anchoring evidence (#7980)
- Behaviours: `etp.auto.a-rerun-does-only-what-changed-and-keeps-what-was-decided`, `etp.auto.an-existing-graph-is-kept-as-an-earlier-layer`
- Tests: test_auto_rerun_is_incremental.py, test_rerun_keeps_the_earlier_layer.py
- Depends on: 11.60, 11.40, 11.19
- Size: M

Fichero Server (R48). On Step 11.19 (a changed extractor keeps what was decided) and Step 11.40 (revisions and re-anchoring).

#### Step 11.62 — The automatic run in the app: progress and estimate, the setting, and a notification when a folder is done with its counts and what needs your eye (#7975)
- Behaviours: `etp.screen.the-run-is-seen-set-and-announced`
- Tests: KGAutoRunTests.swift
- Depends on: 11.60
- Size: M

App (R48), on Step 11.60. Uses the Activity window and the notification setting that exist (`settings.general.notify-recipe-finished`, `activity.run.where-and-estimate`).

#### Step 11.63 — Every folder has an overview, generated from the graph: its calendar, index, glossary, valuations, quality report, people by role, map and timeline, each section present once its step has landed (#7976)
- Behaviours: `etp.auto.every-folder-has-an-overview`
- Tests: test_folder_overview.py
- Depends on: 11.32
- Size: M

Fichero Server (R48). Composes the views and outputs that exist; makes nothing of its own.

#### Step 11.64 — The folder's Overview page in the app: opened from the folder, updating as runs finish, every line opening its statements and their words on the page (#7977)
- Behaviours: `etp.screen.the-folder-overview-page`
- Tests: KGFolderOverviewTests.swift
- Depends on: 11.63, 11.33
- Size: M

App (R48), on Step 11.63. Alpha 1 shows it.

#### Step 11.65 — One queue of what needs a person: failed checks, proposed categories and memberships, same-entity proposals, disagreements and changed evidence, with decisions in bulk (#7978)
- Behaviours: `etp.review.one-queue-for-what-needs-a-person`
- Tests: test_review_queue.py
- Depends on: 11.15, 11.17
- Size: M

Fichero Server (R48). Gathers proposals that exist under one list; `kg.claim.review-queue` (#372) and the Waiting for You list keep their lines and feed it.

#### Step 11.66 — The review queue in the app: Knowledge › Needs Your Eye, filtered by kind and folder, each item beside its words on the page, accept or fix many at once (#7979)
- Behaviours: `etp.screen.the-review-queue`
- Tests: KGReviewQueueTests.swift
- Depends on: 11.65, 11.2
- Size: M

App (R48), on Step 11.65. Mounts or replaces the unmounted `ClaimReviewQueueSheet` (`kg.claim.review-queue`, #372): read it first and reuse what fits.

#### Step 11.67 — A document's results in its Inspector: its calendar entry, its paragraph, its statements and a quality badge (#7990)
- Behaviours: `etp.screen.results-are-where-the-document-is`
- Tests: KGInspectorResultsTests.swift
- Depends on: 11.46, 11.48, 11.2
- Size: S

App (R48). The entity's page (life, paragraph, history, links) is `kg/people-and-lives.md`'s and rows 23 to 26; this step adds only the document's side.

#### Step 11.68 — A model may add a category when nothing fits: reused first, placed under the best parent, named in the project's language, marked as a model's, and the person's to accept, rename, merge, move or delete (#7982)
- Behaviours: `etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`
- Tests: test_model_made_categories.py
- Depends on: 11.42
- Size: M

Fichero Server (R47, the owner's ruling of 2026-12-15, which supersedes the 2026-11-30 rule that a model proposes no category; #7973). Kinds stay the closed list. People are never in a tree of things.

#### Step 11.69 — The graph explored from one entity, paths between two, and co-occurrence in a document or an event, as data with the statements behind every edge (#7996)
- Behaviours: `etp.view.a-graph-is-explored-from-one-entity`, `etp.view.paths-between-two-entities`, `etp.view.co-occurrence-in-a-document-or-an-event`
- Tests: test_graph_explore_paths_cooccurrence.py
- Depends on: 11.36
- Size: M

Fichero Server. The network is `../explore/networks.md`'s (`explore.network.*`, #5551); the neighbourhood and Find Path routes exist. This reads the event shape and adds filters and co-occurrence.

#### Step 11.70 — Clusters and centrality by named, deterministic methods, with their parameters shown (#8008)
- Behaviours: `etp.view.clusters-and-centrality-are-named-methods`
- Tests: test_graph_measures_named.py
- Depends on: 11.69
- Size: M

Fichero Server. `explore.network.measures-are-named` and `explore.network.layout-is-a-method` own the rule; this computes over the event shape.

#### Step 11.71 — The graph explorer in the app: start from an entity, expand, filter, ask how two are connected, and see who appears together (#7997)
- Behaviours: `etp.screen.the-graph-is-explored-in-the-app`
- Tests: KGGraphExplorerTests.swift
- Depends on: 11.69, 11.37
- Size: M

App, on Step 11.69 and the graph view of Step 11.37.

#### Step 11.72 — Family trees from stated kinship, and hierarchies: a place in a place, an office in an institution, the category tree (#7998)
- Behaviours: `etp.view.family-trees-and-hierarchies`
- Tests: test_trees_and_hierarchies.py
- Depends on: 11.36
- Size: M

Fichero Server. Ties are `kg/people-and-lives.md`'s; the place hierarchy is "Places" here; the category tree is `../source/structured-data.md`'s.

#### Step 11.73 — Sequences: the usual order of kinds of event in a process, and the cases that break it (#8009)
- Behaviours: `etp.view.the-usual-order-of-events-and-what-breaks-it`
- Tests: test_event_sequences.py
- Depends on: 11.32
- Size: M

Fichero Server.

#### Step 11.74 — Coverage on the archive's own structure, who proposed, changed and confirmed, and where the record is uncertain or silent (#7993)
- Behaviours: `etp.view.coverage-on-the-archives-own-structure`, `etp.view.who-proposed-changed-and-confirmed`, `etp.view.uncertainty-and-gaps`
- Tests: test_coverage_provenance_gaps.py
- Depends on: 11.32, 11.15
- Size: M

Fichero Server. `people.view.archive-shape-and-gaps` and `etp.search.gaps-in-chains` keep their lines.

#### Step 11.75 — The project's vocabulary in use: kinds, categories, kinds of event and roles with their counts and the sources' terms behind each (#7994)
- Behaviours: `etp.view.the-projects-vocabulary-in-use`
- Tests: test_vocabulary_in_use.py
- Depends on: 11.32
- Size: S

Fichero Server. The one table of `ontology.browse.is-a-table-of-what-is-used` is its home; this fills it from the statement shape.

#### Step 11.76 — Small multiples, and two collections compared: the same view for each folder, period or project, on one scale (#8010)
- Behaviours: `etp.view.small-multiples-and-two-collections-compared`
- Tests: test_small_multiples_and_compare_collections.py
- Depends on: 11.34
- Size: M

Fichero Server. `explore.corpus.compare-two-sets` and `explore.saved.compare-two` keep their lines.

#### Step 11.77 — Family trees and hierarchies, sequences, clusters and small multiples drawn in the app (#8011)
- Behaviours: `etp.screen.trees-sequences-measures-and-multiples`
- Tests: KGTreesSequencesMultiplesTests.swift
- Depends on: 11.72, 11.73, 11.76, 11.35
- Size: M

App, on Steps 11.70, 11.72, 11.73 and 11.76 (the measures where landed).

#### Step 11.78 — Coverage, provenance, gaps and the vocabulary in use, in the app, each count opening what it counts (#7995)
- Behaviours: `etp.screen.coverage-provenance-gaps-and-vocabulary`
- Tests: KGCoverageVocabularyTests.swift
- Depends on: 11.74, 11.75, 11.33
- Size: M

App, on Steps 11.74 and 11.75.

#### Step 11.79 — Structural predictions by stated rules, with their reasoning: the same entity across pages, an unreadable unit from the page's other prices, a missing official from the co-signers; meaning is never predicted from spelling alone (#7999)
- Behaviours: `etp.predict.structural-predictions-are-deterministic-and-reasoned`, `etp.predict.meaning-is-never-predicted-from-spelling-alone`
- Tests: test_structural_predictions.py, test_meaning_not_from_spelling.py
- Depends on: 11.17, 11.5, 11.65
- Size: M

Fichero Server. Feeds Suggested and the one review queue; the learned predictor (`kg/kg-predictions.md`, PyKEEN link prediction, Alpha rows 89 and 90) keeps its lines and feeds the same places for larger graphs.

#### Step 11.80 — The checks run over a graph that already exists, and report its health: counts, flags and proposals nobody decided (#8012)
- Behaviours: `etp.view.graph-health-of-an-existing-graph`
- Tests: test_graph_health_of_existing_graph.py
- Depends on: 11.3, 11.4, 11.5
- Size: M

Fichero Server. The baseline of 2026-12-15 (umbrella, "The baseline: the graph that exists") is what this must report on a library made by the old extractor. It writes nothing but flags.

#### Step 11.81 — The Graph Health page: what an existing graph holds, what fails which check, and what waits undecided, with Run Again (#8013)
- Behaviours: `etp.screen.the-graph-health-page`
- Tests: KGGraphHealthTests.swift
- Depends on: 11.80, 11.33
- Size: S

App, on Step 11.80.

#### Step 11.82 — One view-data endpoint for each built-in view, one JSON shape each, cached and recomputed when the graph changes; the who-did-what matrix and the flow of kinds through acts (#8015)
- Behaviours: `etp.view.built-in-views-work-on-any-graph`, `etp.view.who-did-what-matrix`, `etp.view.flows-of-kinds-through-acts`
- Tests: test_view_data_endpoints.py, test_who_did_what_matrix.py
- Depends on: 11.32
- Size: M

Fichero Server (R49). The two built-in sets, Read the Graph and Graph Health, are served as data; the app draws them natively. The same data feeds CSV, DOT and an HTML report.

#### Step 11.83 — Read the Graph in the app, first the network with its entity panel: every statement of the selected entity, with folio and quote, opening the page (#8016)
- Behaviours: `etp.screen.read-the-graph-network-and-entity-panel`
- Tests: KGReadTheGraphNetworkTests.swift
- Depends on: 11.82
- Size: M

App (R49). Native SwiftUI (a graph canvas and Swift Charts), not a web view. Alpha 1 shows it.

#### Step 11.84 — The rest of Read the Graph: the who-did-what matrix, page and statements side by side, the timeline of documents, flows, sequence strips, values by category and the vocabulary in use (#8017)
- Behaviours: `etp.screen.read-the-graph-the-other-views`
- Tests: KGReadTheGraphViewsTests.swift
- Depends on: 11.83, 11.35
- Size: M

App (R49), on Step 11.82's data; native. If the seven exceed the step, ship page-and-statements and the matrix first and say so in DONE.

#### Step 11.85 — What prose needs of the shape: gender only from the source's words, name parts and a short form, a reading beside a garbled span, an inherited date range, and generic groups marked (#8018)
- Behaviours: `etp.statement.gender-is-recorded-only-from-the-sources-words`, `etp.statement.names-have-parts-and-a-short-form`, `etp.statement.a-garbled-span-has-a-reading-beside-it`, `etp.statement.an-undated-document-inherits-a-range-marked-inherited`, `etp.statement.a-generic-group-is-kept-and-marked`
- Tests: test_shape_for_prose.py
- Depends on: 11.1, 11.12, 11.15
- Size: M

Fichero Server (R50; five lessons of the biography prototype). Fields on entities, spans and documents; the extraction and review prompts fill them.

#### Step 11.86 — A biography of any entity, made from the graph in sentences: by document in date order, each sentence with its source number, attributed, and quoting the source where no phrase fits (#4750)
- Behaviours: `etp.out.a-biography-is-made-from-the-graph`, `etp.out.a-category-summary-for-a-class-of-things`
- Tests: test_biography_renderer.py, test_category_summary.py
- Depends on: 11.1
- Size: M

Also waits for `kg/kg-paragraph-realisation.md` Step 2.1 (Alpha row 22.24). Fichero Server (R50). On the paragraph renderer and its language tables (`kg/kg-paragraph-realisation.md`; `kg/people-and-lives.md` owns the life page); no model. Owned by #4750 (`kg.read.biography`, `kg/kg-readable-representation.md`): a biography route and `EntityDigestView` exist (#1352) and are built on, not replaced; #5008 (a date where the subject should be) is fixed by reading roles.

#### Step 11.87 — The biography at the head of every entity's page, with a language switch, every sentence opening its source, and Copy and export as Markdown, DOCX and TEI (#8019)
- Behaviours: `etp.screen.the-biography-heads-the-entity-page`
- Tests: KGBiographyEntityPageTests.swift
- Depends on: 11.86
- Size: M

App (R50), on Step 11.86. Alpha 1 shows it, beside the network's entity panel (Step 11.83) where that has landed.

#### Step 11.88 — A graph-fix proposal is checked before anyone sees it: its evidence is a verbatim slice of the page, its operation is one of the list, and what it names exists (#8020)
- Behaviours: `etp.extract.a-graph-fix-proposal-is-checked-before-it-is-shown`
- Tests: test_graph_fix_proposal_checks.py
- Depends on: 11.3
- Size: S

Fichero Server (R51). The proposal record and its deterministic validation; the loop that makes proposals is Step 11.89.

#### Step 11.89 — Render, review, repair: a review model reads each deterministic output beside its pages, and every finding caused by the graph becomes a typed, evidenced fix proposal in the review queue (#8021)
- Behaviours: `etp.recipe.outputs-are-reviewed-and-findings-become-graph-fixes`
- Tests: test_render_review_repair_loop.py
- Depends on: 11.88, 11.86, 11.27, 11.40, 11.65
- Size: M

Fichero Server (R51). A recipe stage, "Review outputs", after Extract and Review, part of the default automatic run (R48). Generic: no rule for any corpus.

#### Step 11.90 — Graph-fix proposals in the app: in the review queue with their evidence and the sentence that prompted them, the Review Outputs stage in the Recipe Designer, and the setting for accepting them (#8022)
- Behaviours: `etp.screen.graph-fix-proposals-are-seen-and-decided`
- Tests: KGGraphFixProposalsTests.swift
- Depends on: 11.89, 11.66, 11.28
- Size: M

App (R51), on Step 11.89, in the queue of Step 11.66 and the Designer pages of Step 11.28.

#### Step 11.91 — A flagged sentence of a biography or a paragraph carries a mark: click it for the finding, the source's words and the proposed fix, accept or reject there, and the text is drawn again; Check This Biography; the Overview shows how much has been reviewed (#8023)
- Behaviours: `etp.screen.a-flagged-sentence-is-fixed-where-it-is-read`
- Tests: KGOutputMarksInlineTests.swift
- Depends on: 11.89, 11.87
- Size: M

App (R51), on Step 11.89 and the biography of Step 11.87. Alpha 1 shows the marks on biographies.

#### Step 11.92 — The Statements recipe in plain words: Find statements, Check statements, Check the write-ups, Ask me; its options with their defaults; a progress line for each folder; and no "SVO" anywhere a person reads (#8024)
- Behaviours: `etp.recipe.the-statements-recipe-in-plain-words`, `etp.screen.the-statements-recipe-and-its-options`
- Tests: KGStatementsRecipeTests.swift, test_no_svo_in_user_facing_strings.py
- Depends on: 11.28, 11.62
- Size: M

App, with the engine's names for the stages (R52). Code may keep svo_* names; nothing a person reads says SVO.
