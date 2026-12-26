# Language literals audit (#8480, #8479)

The engine must not hardcode any language: Spanish, English or any other, in any combination (owner, 2026-12-22). This is the
audit of `fichero-server/src/fichero_server` (UI strings belong to localisation and are out of scope). The guard
`scripts/check_language_literals.py` counts four kinds of site per file in `scripts/check_language_literals_known_gaps.json`; the
list may only shrink. The language-neutral code `und` is not a language and is not counted.

Fixes, one of three kinds: **profile** (move the words to per-language data loaded by the language profile,
`kg.lang.profile-resolved`, `specs/knowledge/kg-all-languages.md`), **model** (replace the table by a model step that reads the
text in its own language), **delete**. Every site below keeps working for the languages it names today until its fix lands; the
break column is what happens for any other language.

Ranked by user impact (a wrong or empty knowledge graph for a non-English or non-Spanish source comes first):

1. `knowledge/_common.py` CANONICAL_VERBS, copula and generic-object lists.
2. `workflows/tools/extractors.py` `source_is_english` branches (no copula, no verb fallback for any other language).
3. `knowledge/dedupe.py` name key (titles, abbreviations, old-spelling fold of one language and period for every language).
4. `knowledge/svo_quality.py` pronoun, month, weekday and filler gates.
5. `knowledge/spacy_ner.py` / `spacy_svo.py` Spanish-or-English label maps and articles.
6. Spanish record keys, `*_en` pivot columns, `histdate.py`, the rest.

## Sites

| Site (file, count) | Language | What it does | What breaks for another language | Fix |
|---|---|---|---|---|
| `knowledge/_common.py` word-list x3 (`CANONICAL_VERBS` ~352, `_COPULA_VERBS` ~249, `_GENERIC_COPULA_OBJECTS` ~215) | English | Exact-match verb table maps a predicate to a canonical relation; copula and generic-noun lists drop "X is a thing" claims | A Dutch or unseen-language predicate never maps, so every relation is `other` and no generic claim is dropped | profile: per-language verb and copula data; unmapped verbs go to a model step |
| `workflows/tools/extractors.py` lang-branch x4 (`source_is_english` 2717, 2892, 2902, 3319) | English | Sets the copula `is` and the verb/object fallback only when the source is English | Every other language gets an empty copula and no fallback, so its claims are thinner | delete the flag; read the copula and fallback from the profile |
| `workflows/tools/extractors.py` word-list x1 (`_GROUNDING_STOPWORDS` 1790) | English/Spanish | Words ignored when grounding a claim in its source text | A language with other function words grounds on noise | profile: stop words per language |
| `workflows/tools/extractors.py` lang-key x5 (`item.get("nombre")` 2622, 2817, 3303) | Spanish | Reads a Spanish key from model output as a name | A record keyed in any other language yields no name | delete: the extraction schema names one key |
| `workflows/tools/extractors.py` en-column x1 (3325) | English | `claim_text_en` pivot | English is the one pivot language | model: store the claim in its source language, translate on read |
| `knowledge/dedupe.py` word-list x2 (`_MARKED_ABBREVIATIONS` 81, `_TITLES` 97) | One language and period | Abbreviation, title and old-spelling fold used as the name key | Names in other languages merge or split wrongly | profile: name-key rules per language |
| `knowledge/svo_quality.py` word-list x6 (`_GROUNDING_STOPWORDS` 84, `_MONTHS` 119, `_WEEKDAYS` 128, `_RELATIVE_DAYS` 132, `_DATE_FILLER` 135, `_FILLER_WORDS` 344) | Spanish and English | Gates that drop pronoun, date and filler "entities" | Other languages' dates and fillers pass as entities | profile: month, weekday and filler data per language |
| `knowledge/spacy_ner.py` word-list x3 (`_PERSON_DESCRIPTOR_STOPWORDS` 114, `_LEADING_ARTICLES` 134, `_LEADING_STOPWORDS` 135); lang-branch x2 (516 `lang == "es"`) | Spanish | Strips leading articles and descriptors; picks the Spanish or English label map | Any other language strips nothing and gets the English label map | profile: articles and label map per language |
| `knowledge/spacy_svo.py` lang-branch x1 (290) | Spanish | Spanish-only branch in the SVO reader | Other languages take the English path | profile |
| `knowledge/entity_vectors.py` word-list x1 (`_OVERLAP_STOPWORDS` 26) | English | Stop words ignored in token overlap | Overlap counts function words in other languages | profile |
| `knowledge/wikidata_enrich.py` lang-branch x1 (201) | English | Keeps the English label | Another language's label is skipped when the English one exists | profile: preferred label languages from the project's languages |
| `workflows/tools/extract_all.py` word-list x1 (`_SUBJECT_PRONOUNS` 393); en-column x4 (342, 350, 704, 712) | English | Pronoun gate; `verb_en`/`object_en` schema fields | Other languages' pronouns pass; English is the pivot | profile; model (as `*_en` above) |
| `workflows/tools/_entity_writer.py` en-column x3 (2301-2303) | English | Writes the `*_en` columns | as above | model |
| `models/knowledge.py` en-column x3 (1954, 1962, 1966) | English | `predicate_verb_en`, `object_phrase_en`, `claim_text_en` columns | English is the one pivot language | model: migrate to a per-language text table |
| `workflows/tools/catalogue.py` lang-key x10 (1002, 1234, ...) | Spanish | Reads `nombre`, `evento` from catalogue rows | Rows in other languages have no name | delete: map columns by the sheet's declared headers |
| `workflows/tools/extraction_invariants.py` lang-key x2 (`_NAME_CANONICAL_KEYS` 28) | Spanish | Name keys include Spanish ones | as above | delete |
| `workflows/tools/consistency_check.py` word-list x1 (`_NUMBER_WORDS` 20) | English | Number words read as numbers | Other languages' number words are not read | profile |
| `api/routes/ingest/core.py` lang-key x2 (1296) | Spanish | Name from `nombre`/`titulo` | as above | delete |
| `importers/legacy_10_archive.py` lang-key x8 (128, 594...) | Spanish | Importer of one Spanish-keyed archive | Only that archive's shape imports | keep as the archive's own format; list shrinks only when it is moved to a per-format mapping file |
| `importers/sergio_import.py` lang-key x1 (174) | Spanish | Same, one importer | same | same |
| `histdate.py` word-list x6 (`_MONTHS` 179, `_WEEKDAYS` 199, `_FR_MONTHS` 210, `_FULL_MONTHS` 551, `_WEEKDAY_ABBREVIATIONS` 656, `_MONTH_NAMES` 1179) | English, French (and Spanish months in `recipes/catalogue_step.py`) | Reads and writes dates from month and weekday names | Dates written in another language are not parsed; messages name English months | profile: calendar names per language |
| `recipes/catalogue_step.py` word-list x1 (`_MONTHS_ES` 300) | Spanish | Spanish month names in a date regex | other languages' dates are not read | profile (with `histdate.py`) |
| `finddocs/cues.py` word-list x1 (`MONTHS` 19) | several | Month cues for finding documents | cues exist for named languages only | profile |
| `db/__init__.py` word-list x1 (`_SEARCH_STOPWORDS` 610) | English | Stop words dropped from a search | Other languages search on function words | profile |
| `formats/abbreviation_markup.py` word-list x2 (34, 105) | none: markup syntax (`$.`, `abbrev{}`) | Format tokens, not a language | nothing; a false positive of the name pattern | delete from the list: rename the constants |
| `recipes/answers.py` word-list x1 (`NORMALISE_TITLES` 273) | English | Display titles of normalise modes (UI text) | UI string, localisation's | delete from the list when localised |
| `llm/multilingual.py` lang-branch x4 (252, 256, 262, 266) | many, by code | Picks the prompt wrapper and token budget per language | an unseen code takes the default branch | profile: the wrapper and budget in the language profile |
| `loaders/iiif_loader.py` lang-branch x1 (239) | English | Prefers `en` among IIIF labels | the manifest's own language is not preferred | profile: the project's languages first |
| `catalogue_sheet.py` lang-branch x1 (360) | English, Spanish | Writes two label rows, `en` and `es` | a sheet in another language gets no labels | profile: the project's languages |

The guard scans all of `fichero-server/src/fichero_server`, wider than the folders the brief lists (knowledge, workflows, recipes and
so on), on purpose: the audit found sites in `api`, `importers`, `llm`, `loaders` and `db`, and a literal added there is as much
a hardcoded language as one in `knowledge`.

The app's Swift was searched for the same literals and none outside localisation was found (language-code comparisons,
`source_is_english`, Spanish record keys, month and weekday lists); Swift is audited here but not guarded, because the guard reads
Python only. Extending it to Swift is the first item of the later pass below.

Not counted by the guard (a later pass, ranked after the above): word lists in prompt text, Swift sources, and regexes over words
inside functions. The guard's four detectors catch module-level lists, language-code comparisons, Spanish record keys and
`*_en` fields; widen them in the step that removes the last site of a kind.

## Not in this step

The fixes to the top three sites (1 to 3 above) are separate steps: each needs the language profile loader of
`kg.lang.profile-resolved` and a Spanish, a Dutch and an unseen-language fixture that behave like English.
