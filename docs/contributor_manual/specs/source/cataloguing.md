# Source Model — Cataloguing and metadata: fields on prototypes, entries that show — Design Spec (#5365)

> Milestone: cataloguing
> Manual: TBD — a section, "Cataloguing", explaining how a project's kinds of document (a letter, a
> sale record, a diary entry) carry their fields, how values are proposed from the page and
> confirmed, how a catalogue entry is made from them, and how it is exported to standard schemas.
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-10-03). Item 2 and 3 of
> the spec plan (the retired master plan of 2026-11-28, section 16). Builds on the prototypes that already exist (`models/node_prototypes.py`,
> #2591), the job registry (`describe-for-the-catalogue`, `extract-to-a-table` in
> `models-chains-and-projects.md`), and the cascade (`languages-scripts-signs.md`).

## Intent

A catalogue entry tells a reader what an item **is**: what kind of document, who, when, where,
how long, in what condition, and where it is held. Today Fichero's catalogue entry is a narrative a
language model writes (200 to 450 words for a long file, `resources/prompts/catalogue/narrative_v2.md`)
followed by tables. It is too long, and it analyses. The maintainer's ruling (2026-10-03): **show,
not tell; no AI analysis.**

So a catalogue entry is made from **facts**: the item's metadata fields and the claims that cite
it, each confirmed by a person or marked as proposed. Its prose is a fixed rendering of those facts
(template realisation, the deterministic half of the NLG pipeline), not a model's summary. A
language model may **propose a field's value from the page**, for a person to confirm; it never
writes the entry.

## Prior art

- **Archival description standards:** ISAD(G) (title, dates, level, extent, creator, scope and
  content, conditions of access), its XML form EAD, and Dublin Core for simple items. Fichero maps
  to them; it does not invent its own vocabulary where one fits.
- **Tinderbox prototypes** (the model Fichero's prototypes follow): a note inherits attributes and
  their defaults from its prototype; a change to the prototype reaches every note that inherits.
- **Reiter and Dale's NLG pipeline:** content selection, then document planning, then realisation.
  The selection here is the item's confirmed facts; realisation is a template per kind of document.
  No step chooses what to say beyond the facts.

## What exists today

- **Prototypes with inheritable attributes** (`models/node_prototypes.py`): a prototype names a
  class with `attributes`, merged parent to child; unknown keys and cycles raise.
- **The catalogue workflow tool** (`workflows/tools/catalogue.py`, 1,633 lines): groups documents by
  case, asks a model for a nine-section JSON (summary, keywords, tables of people, places, dates
  and so on) built partly from extracted claims (`_build_data_from_claims`), and renders it as
  Markdown. Its prompt asks for evidentiary verbs and forbids interpretation, but the entry is
  still a model's prose.
- **Document metadata** is a free dictionary per document; there are no declared fields, types or
  vocabularies.

## Where imports from research land

An import a research agent stages and a person accepts (`research.result.import-is-staged`, `ui/research-agent.md`)
arrives in its research folder with what the source's own record stated: the holding institution, the shelfmark, the
record's address, the licence as a URI and the date it was fetched. These are the first values of the item's fields
on its prototype (institution, reference code, conditions of access), recorded as stated by the source and so not a
model's proposal, and its citation is made from them. No behaviour of this spec changes.

## The design

**Fields live on prototypes.** A prototype (for example `letter`, `sale-record`, `diary-entry`,
`map`) declares its fields: name, type (text, date or date range, number, person, place,
controlled term, extent, condition), a controlled vocabulary where one applies, whether it is
required, and its mapping to ISAD(G) and Dublin Core. A document with that prototype has those
fields; it inherits defaults from the prototype and from the folder above it, by the same cascade
as language. A recipe or profile can ship its prototypes (the flagship ships `letter`,
`notarial-record` and `administrative-record`).

**Values are proposed, then confirmed.** Each value records where it came from: typed by a person,
taken from a confirmed claim, imported from a file, or **proposed** by the
`describe-for-the-catalogue` job (a model reading the page). A proposed value shows as proposed
until a person accepts or changes it, and is never exported as confirmed.

**An entry shows; it does not tell.** A catalogue entry is rendered from the fields alone, by a
template per prototype:

> **Letter**, 12 March 1789, from Juan de Arriaga (Popayán) to Pedro Ortega (Cartagena).
> 2 leaves. Spanish. Damaged at the lower margin. Names: 6 people, 3 places.

Every phrase is a field. Nothing is interpreted, summarised or characterised. An empty field is
left out, not filled. A proposed value is marked as proposed in the entry. Long files get the same
entry with their extent; their contents are reached through the item, not described in prose.

**A "contents" field, if a project wants one,** holds a short list of what the item contains, built
from confirmed claims (the parties and object of a sale; the dated entries of a diary), each item
linking to the text it came from. A model may propose it; a person confirms it.

**Export.** Entries and fields export to ISAD(G) as EAD, to Dublin Core, to CSV and Excel (one
row per item, one column per field), and into IIIF manifests' `metadata`.

## Behaviors

- `catalogue.fields-on-prototypes` — **[PARTIAL]** (#5365) a prototype declares its fields with type,
  vocabulary, whether required, and standard mappings; a document with that prototype has them. The
  foundation (what a prototype is to a node, how a node inherits one, a template as a prototype's
  columns) is `attributes-and-prototypes.md` (`proto.*`); this line points there.
  Built: `fichero-server/src/fichero_server/models/prototype_schema.py` (`AttributeDecl`: `type`, `options`,
  `required`) and `fichero-server/src/fichero_server/models/node_prototypes.py` (`effective_node_attributes`).
  Tests: `fichero-server/tests/unit/models/test_prototype_schema.py`,
  `fichero-server/tests/unit/api/test_effective_attributes_cascade.py`. Not built: a declaration has no
  mapping to ISAD(G) or Dublin Core.
- `catalogue.fields-cascade` — **[OK]** (#5365) a field's default comes from the prototype and the
  folders above, and the value shown says where it came from: `attributes-and-prototypes.md`
  (`proto.value.set-inherited-default-empty`) owns the walk.
  Built: `fichero-server/src/fichero_server/models/node_prototypes.py` (`effective_node_attributes`); the
  Inspector words each value's origin. Tests: `fichero-server/tests/unit/api/test_effective_attributes_cascade.py`,
  `fichero/Tests/Unit/general/Views/Inspector/EffectiveAttributesOriginTests.swift`.
- `catalogue.values-proposed-then-confirmed` — **[PARTIAL]** (#5365) a value records its origin (typed,
  claim, import, proposed); a proposed value is shown as proposed until a person confirms it and is
  never exported as confirmed.
  Built: `fichero-server/src/fichero_server/workflows/attribute_sources.py` records per key whether a person
  or a run set the value (the run, its model, what it said, `accepted_by`), and the catalogue workbook's
  Notas sheet lists each source and marks a proposal nobody answered
  (`fichero-server/src/fichero_server/catalogue_sheet.py`, `notes_sheet`). Tests:
  `fichero-server/tests/unit/workflows/test_attributes_cite.py`,
  `fichero-server/tests/unit/export/test_catalogue_sheet_formats.py`. Not built: the origins `claim` and
  `import`; a value the Catalogue stage fills is written as the attribute's value
  (`fichero-server/src/fichero_server/recipes/catalogue_step.py`, `put_in_attributes`), not held as proposed,
  and the Excel export's `attr:` column prints it with no mark.
- `catalogue.entry-shows-not-tells` — **[GAP]** (#5365) a catalogue entry is rendered from the fields
  by a template per prototype; every phrase is a field; empty fields are left out; no model writes
  the entry.
- `catalogue.no-ai-analysis` — **[GAP]** (#5365) no catalogue surface shows a model's summary,
  interpretation or characterisation of an item; the existing narrative prompt is retired. Until then, model-written entries follow `catalogue.model-entry-is-concise` (#5968).
- `catalogue.model-entry-is-concise` — **[PARTIAL]** (#5968; owner ruling 2026-10-20; until `catalogue.entry-shows-not-tells` replaces model-written entries) every catalogue, summary or folder entry a model writes is a concise statement of what the item contains, in the records' own vocabulary, with no interpretation: an entry for a long file or a folder aims at 150-200 words and is NEVER longer than 200 (owner, restated 2026-10-20): the cap is stated in every such prompt and enforced by the checker and the lint; only a short formulaic record may be shorter, and no entry is padded; a folder entry says what the folder holds (document types and counts), its date span, the principal parties and places as the records name them, and its language(s). The crucial rule is NO ANALYSIS. It never says what a record suggests, reveals or means, its significance, themes or mood, or a purpose the record does not state; words like "suggests", "likely", "appears to", "reveals", "highlights", "sheds light", "provides insight", "important" and "notably" are banned; what a record says is quoted or attributed ("states that …"); names, dates and sums are verbatim and [ilegible]/[uncertain] markers stay. Each prompt that writes such text gets a new version (never a shipped version edited in pla ENFORCED AT WRITE TIME, not only asked for: each produced entry (the catalogue narrative, folder and collection summaries) is checked before it is stored; a finding is sent back to the model once with the finding in the prompt; an entry still over 200 words is cut at the last sentence that ends within 200; a banned word that remains is stored FLAGGED (`lint_flags` on the catalogue data or the folder's metadata, and a warning in the log), never silently. A banned word inside a quotation is the record's own and is not a finding only when the quotation is verbatim in the source text; the model's own framing in quote marks is still flagged (where no source text is at hand, every quotation is taken as the record's: not built). Built (unrun): the live catalogue narrative used inline "150-300 word" prompts and now uses the registered `narrative_v3`; `narrative_v3` and `folder_v1` state the cap and the ban (folder and collection summaries use `folder_v1`, so `style`/`include_themes`/`include_statistics` no longer shape them; removing those config keys needs an OpenAPI regen, held); `llm/catalogue_lint.py` FAILS over 200 words, a banned word or a repeated sentence, and only WARNS under 150 for a long item. Tests (unrun, M4): `fichero-server/tests/unit/llm/test_catalogue_lint_5968.py` (pure checker, the prompts state the cap, and a lint over `golden_catalogue/`, today four SYNTHETIC hand-written recordings, which prove the lint and nothing about a model) and the write-time order with a fake model. Not done: the live comparison on 5 folders (the M4 run writes outputs; `scripts/lint_catalogue_outputs.py <dir>` lints them).
- `catalogue.folder-description-fields` — **[BROKEN]** (#6087, #6169; owner ruling 2026-10-26, which REVERSES the 2026-10-24 ruling: a person who read the labelled-field version preferred the old plain description, because 'creator and hands' made an accused person a 'creator' and the book/film field list does not fit a court case) the Catalogue stage of a started recipe writes, LAST and at folder level, ONE archival DESCRIPTION per folder: a single prose paragraph of 150-200 words, never longer than 200 (`catalogue.model-entry-is-concise` stands in full: records' own vocabulary, no analysis, banned words, enforced at write time with the same retry, cut and flag), giving the key names and events as the records name them (who, what, where, when, and the outcome if the folder states one). It writes NO labelled fields by default (no Title, Dates, Extent, Creator and hands, Arrangement, Condition or Access points). The fields are OPTIONS, not defaults, offered in this fixed order (owner 2026-10-26; the labels are the person's own list and are shown as written, in Spanish): Tu nombre; Nombre de carpeta digital; Digital File Name (First); Nombre de archivo digital (segundo); Número de archivos digitales en carpeta; Título del documento; Referencia original de archivo físico; Fecha de inicio del proceso legal; Lugares mencionados (pueblos, regiones, países, ríos, quebradas, cerros, minas, fincas y otros referentes geográficos); Nombres de personas mencionadas; Descripción breve del documento: ¿sobre qué es?; Problemas para resolver. Every field the person turns on is saved as an ATTRIBUTE of the folder (one attribute per field, under the label as written), so a folder's fields are its attributes and can be viewed, filtered and sorted as a TABLE with a row per folder and a column per field, in the order above (owner 2026-10-26). A value the model fills is attributed to "Fichero (<model>)", the model as the person's setup names it (for example "Fichero (Google Gemini 3.1 Fast)"); that is the "Tu nombre" of a generated value, and a value a person types carries their own name (owner 2026-10-26). The person may choose which to include (or fill them by a prototype on the folder, `catalogue.fields-on-prototypes`), saved as the folder's attributes, and any field the model fills is told never to invent (a field with no evidence in the records stays empty). The field labels are shown in the project's METADATA LANGUAGE (owner 2026-10-26): the language of the records chosen at onboarding, or a separate metadata language the person picks there (onboarding offers the choice and defaults to the project's primary language); the twelve Spanish labels above are the Spanish set, other languages get translated labels, any label can be edited, and the field attribute keeps one stable key whatever the label says. It is written in the records' own language (the Catalogue workflow's "auto": the project's primary language, else detected from the folder's text). It uses a NEW prompt version (`folder_description_v4`; shipped versions are never edited in place), and folders already described are NOT re-run (`never-rerun-a-model-pass`): a person's own reading is never retracted. The description is stored as a `catalogue.narrative` artifact on the folder and as its `description` reading (`recipes/catalogue_step.py`). Test: `tests/unit/recipes/test_catalogue_stage_6087.py` (pins the paragraph form, the 200-word cap, no fields by default, the optional fields never invented). Not done: the live run on real pages (e2e), the person's field-choice control (the twelve options above, in that order) and the folder-attributes table view. Was `[PARTIAL]` (re-tagged 2026-11-30 against the code). Built: the stage writes one `catalogue.narrative` artifact per folder, held to the 200-word cap with the retry, cut and flag (`fichero-server/src/fichero_server/recipes/catalogue_step.py`, `describe_folders`, `_cap_description`). Built and not as this line says: the stage asks `folder_description_v4` (`get_prompt("catalogue", "folder_description", version=4)` in the same file), and that prompt tells the model to write the labelled fields Title, Dates, Dates EDTF, Extent, Creator and hands, Scope and content, Arrangement, Language and script, Condition and Access points before Description, on every folder; `ATTRIBUTE_FIELDS` saves nine of them as attributes. Tests: `fichero-server/tests/unit/recipes/test_catalogue_stage_6087.py` pins the 150 to 200 word Description and its cut at 200 (`test_the_description_field_is_150_to_200_words_show_dont_tell_and_cut_at_200_6123`); no test pins "no fields by default". Not built: a description with no labelled fields by default, the field-choice control (`catalogue.export.new-optional-fields` in `catalogue-export.md`) and the table view (`../ui/catalogue-table.md`).
- `source.recipe.catalogue-follows-new-material` — **[OK]** (#6087) `describe-for-the-catalogue` is a Start job that needs a text model, and the one Start runs it after every other stage (once, on the run's last batch, over every page the run covered, or the folder's pages alone on a folder's run). A folder is described from its pages' readings and its subfolders' descriptions, deepest first. A folder whose covered pages and readings are unchanged since its saved description is left alone, so pages added later (a new folder, or pages in an existing one) redo the new folder and the folders above it that cover them, and no other. Cost: a folder is described again whenever anything under it changed, so a big import into a deep tree redoes each covering folder once (one model call each, a folder's pages cut to a fixed budget), never every folder. It runs last of the work steps and before the exports, so a kept export and the site carry this run's descriptions. A folder with no reading in it gets no description, and the step says how many. When a reading step before it ends failed or partial, only the folders whose pages were all read are described: a folder is UNREAD, and skipped, if it holds a page that was due to be read (one of the run's own pages, not called blank, with a line not left out) and has no text, or a page whose read failed in this run; a blank verso, a page left out, an excluded page or a parent node (a photograph or PDF that holds cut pages) never blocks a folder. The skipped folders are named in the step's `why`; the step ends `partial` if some folder was described and `not run` if none was. It is not held back by the reading step's end (the step judges each folder itself). Tests: `tests/unit/recipes/test_catalogue_counts_its_folders_when_it_starts_6275.py` (`test_the_catalogue_step_describes_the_folders_the_reading_filled`, `test_a_folder_read_in_full_is_catalogued_though_another_folders_read_failed`, `test_a_blank_verso_a_left_out_page_and_a_parent_node_never_block_a_folder`, `test_a_page_whose_read_failed_blocks_its_folder_though_it_has_some_text`, `test_a_page_the_run_noted_failed_blocks_its_folder_even_with_no_lines_but_a_blank_one_does_not`, `test_the_readers_are_unfinished_by_any_kind_the_step_takes_and_an_old_run_waits_on_every_step_before`) (#6275). Built: `fichero-server/src/fichero_server/recipes/catalogue_step.py` (`folders_to_describe`, `unread_pages`, `describe_folders`) and the step's place in `STEP_ORDER` (`fichero-server/src/fichero_server/recipes/assemble.py`). Tests: `fichero-server/tests/unit/recipes/test_catalogue_stage_6087.py` (deepest first, a second run changes nothing, a new folder redoes itself and its parent only, a folder with no reading, last work step before the exports), `fichero-server/tests/unit/recipes/test_catalogue_counts_its_folders_when_it_starts_6275.py`.
- `catalogue.contents-from-claims` — **[GAP]** (#5365) an optional contents field lists what the item
  contains from confirmed claims, each item linked to its text.
- `catalogue.recipes-ship-prototypes` — **[GAP]** (#5365, #5364) a recipe or profile can carry its
  prototypes and their fields.
- `catalogue.export-standards` — **[PARTIAL]** (#5365) fields export to EAD (ISAD(G)), Dublin Core, CSV and
  Excel, and IIIF manifest metadata. The cataloguer's workbook in the archive's own template (one row per
  folder, the EAP preset, the typed access points, the Notas provenance sheet) is `catalogue-export.md`
  (#6282); the table that shows and edits the same columns is `../ui/catalogue-table.md`.
  Built: the Excel export's one `attr:<key>` column per field (`fichero-server/src/fichero_server/export_service.py`)
  and the catalogue workbook as XLSX and CSV (`catalogue.export.xlsx-and-csv` in `catalogue-export.md`). Tests:
  `fichero-server/tests/unit/api/test_routes_export.py::TestExcelExportAttributes`. Not built: EAD, Dublin Core,
  and the fields in a IIIF manifest's `metadata`.
- `catalogue.fields-parse-wherever-written` — **[OK]** (#6270, engine) each labelled field of the model's answer lands in its own attribute even when the model writes it inline after another ("... de mayo de 1918. Access points: A; B": the access points are a list, not the end of Condition), and a prose label (Scope and content, Description) ends the field before it. The numeric years agree with the Dates text: a year written in Spanish words ("mil novecientos seis" = 1906) counts, and a range whose first year cannot be read has no `catalogue_date_start` or `catalogue_date_end` rather than the end year as both. Test: `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py`.
- `catalogue.dates-read-colombian-year-forms` — **[OK]** (#6270, engine) the year range reads the forms a Colombian archive writes: a number before "de <month>" is a day, not a short end year ("1913 - 19 de febrero de 1918" is 1913–1918); Spanish thousands punctuation ("1.918" is 1918); years in words as a fallback ("mil novecientos nueve"); and a three-digit 8xx/9xx with the 1 dropped ("del 914") is 18xx/19xx only beside a full year within 30 years. Test: `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py`. An amount is not a year: `1.xxx` is a year only for 1.8xx-2.0xx and not before a unit (pesos, reales, folios, fojas, hojas, varas, centavos, $); a dropped-1 year needs "del/de/a/al" before it and is never inside a folio or money phrase; "19 al 25 de mayo de 1910" is two days of one month; a reversed range is ordered; dates and ranges separated by ";" run from the earliest to the latest, start/end and normalised from the same parse. *Tests:* `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py::test_several_dates_and_ranges_run_from_the_earliest_to_the_latest`, `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py::test_amounts_with_a_dot_are_not_years`, `::test_a_three_digit_number_in_a_folio_or_money_phrase_is_not_a_year`, `::test_a_reversed_range_is_ordered_in_the_interval`, `::test_al_joins_two_days_of_one_month`, `::test_approximate_and_uncertain_is_percent`. A dotted year (`1.918`) is read as a year only straight after a month name or "año(s)" ("Marzo 4 de 1.918", "4 de marzo de 1.918", "marzo 1.918", "año de 1.910", "del año 1.915"), and only when what follows it (and the last number of a range it starts, "1.900 a 1.950") is the end, punctuation, y/e/a/al/hasta, "de <mes>" or a bracket that does not open a unit ("marzo 1.900 en pesos", "marzo 1.900 (pesos)", "mayo de 1.900 a 1.950 pesos" give no year); every other dotted number ("pesos 1.918", "1.850 a 1.900", "1.918,50") stays a number. A short end year ("1850-60") is read only before punctuation or a joining word ("1910 - 12 hojas" is not 1912). *Tests:* `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py::test_a_dotted_number_is_a_year_only_in_a_date_context`, `::test_a_short_end_year_is_read_only_before_punctuation_or_a_joining_word`, `::test_money_and_counts_give_no_year_and_real_dates_are_read` (the table of both lists).
- `catalogue.dates-normalised-edtf` — **[OK]** (#6270, engine) beside the original `catalogue_dates` text, `catalogue_date_normalised` holds the Dates field as an EDTF/ISO 8601 interval ("1906-03/1918-02-19") at the precision the text supports (year, month or day; one date when both ends agree), `?` after an uncertain date and `~` after an approximate one. Each side is read by the existing historical-date parser (`histdate.parse_historical_date`, Spanish months included); a side it cannot read takes the year the span found. A day written after the month ("Mayo 8 de 1906") is kept, as is "8 de mayo de 1906". Test: `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py`.
- `catalogue.scope-and-arrangement-are-attributes` — **[OK]** (#6267, engine) the labelled fields "Scope and content" and
  "Arrangement" of a folder's description are saved as its attributes `catalogue_scope_content` and `catalogue_arrangement`, like
  the other fields (a person's own value is never overwritten; Description stays prose). *Test:*
  `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_scope_and_arrangement_are_parsed_as_attributes`.
- `catalogue.promote-is-undoable-and-idempotent` — **[OK]** (#6267, engine) the action `folder.promote_catalogue` (`folder_id`, or the
  whole project; `recursive`) re-reads each folder's latest `catalogue.narrative` and puts it in the folder's content and attributes
  through `put_in_content` and `put_in_attributes`, with no model call: folders described before a field existed gain it without a rerun.
  A folder already promoted from the same artifact changes nothing on a second call; one audited step, undone to what each folder held.
  *Tests:* `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_promote_gives_an_earlier_folder_the_new_keys_and_is_idempotent`,
  `::test_promote_is_undone_to_what_the_folder_held`. If the re-index after an undo cannot be queued, the text is still put back and the failure goes to the failure ledger (`search|reembed`), which `/api/health` reads when it repeats (`test_an_undo_whose_reembed_cannot_be_queued_still_restores_and_tells_the_health_ledger`).
- `catalogue.excel-export-prints-description-once` — **[OK]** (#6267) in the Excel export a folder whose content is its catalogue
  description (`catalogue_content_from` set) does not also append its `catalogue.*` artifacts to its text, so the description prints once. The
  Markdown, Word and site exports still print a promoted folder's `catalogue.*` artifacts beside its content (every export prints only the latest `catalogue.narrative`, a rerun's older ones are left out). *Tests:* `fichero-server/tests/unit/api/test_routes_export.py::TestCatalogueTextOnlyDroppedInExcel::test_word_and_site_text_are_unchanged`, `::test_word_export_still_prints_both`, `fichero-server/tests/unit/api/test_routes_export.py::TestExcelExportAttributes::test_a_promoted_folders_description_prints_once`.
- `catalogue.promote-reaches-every-depth-and-undo-is-narrow` — **[OK]** (#6267) `folder.promote_catalogue` with `recursive` walks every folder
  below the one given, at any depth. Its undo puts back the content (and queues the re-embed search needs, as saving the content did) and only the
  metadata, attribute and attribute-source keys promote changed; a key a person set or edited since stays, and so does content changed since (with the keys that go with it). *Tests:* `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_recursive_promote_reaches_every_depth`,
  `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_undo_restores_content_queues_a_reembed_and_leaves_other_keys`,
  `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_undo_leaves_a_value_a_person_set_after_promote_and_other_sources`, `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_undo_leaves_content_changed_since_promote`.
- `catalogue.dotted-year-with-no-month` — **[OK]** (#6283) a dotted year with no month or "año" before it is not read on its own, though the other side of a range keeps its date ("1.909 – mil novecientos nueve" is 1909); alone it gives no date ("1.909 - 1.918", "1.909 a 1.918", "en 1.912", "de 1.918", "Bogotá, 1.918", "1.909 - 1.918, 120 folios") gives no date: it cannot be told from an amount, and a lost date is better than a money year. *Test:* `fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py::test_money_and_counts_give_no_year_and_real_dates_are_read` (`KNOWN_GAPS`). Was `[GAP]`: the line states what the parser does today (the dotted year is left unread), and the test pins it. Built: `fichero-server/src/fichero_server/recipes/catalogue_step.py` (`_DOTTED_YEAR`, `_dedot`).
- `catalogue.undo-keeps-the-dates-together` — **[OK]** (#6270) undoing a promote leaves `catalogue_dates`, `catalogue_date_start`, `catalogue_date_end` and `catalogue_date_normalised` as a group when a person edited or confirmed any of them, and a plain edit to a promoted key gets a person source, not the run's. *Tests:* `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_undo_keeps_the_dates_group_when_a_person_edited_the_text`, `::test_undo_keeps_the_dates_group_when_a_person_confirmed_the_dates`.
- `catalogue.language-is-a-code-not-a-prefix` — **[OK]** (#6267) the Spanish `[incierto]` marker applies for `es`, `es-CO`, `spa` or `Spanish`, not for a
  language that merely starts with those letters ("estonian"). *Test:* `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_a_language_code_is_matched_not_a_prefix`.
- `catalogue.fields-parse-risk` — **[GAP]** (#6267) a label is found by its text, so a sentence in a field that happens to begin with a label word and
  a colon ("Dates: are torn away", "Access points: rivers ...") starts a new field there. The prompt asks the model for the labels on their own lines; a
  field with prose of that shape is read wrongly until the labels are structured (structured labels are the fix, tracked in #6267; no test: the gap is the spec).
- `catalogue.excel-carries-the-normalised-date` — **[OK]** (#6270) `catalogue_date_normalised` is an `attr:` column of the Excel Documents sheet like the
  other attributes. *Test:* `fichero-server/tests/unit/api/test_routes_export.py::TestCatalogueTextOnlyDroppedInExcel::test_excel_has_the_normalised_date_column`.
- `catalogue.promote-reparses-with-the-current-parser` — **[OK]** (#6267) `folder.promote_catalogue` re-parses the saved description with the
  current parser and overwrites the folder's `catalogue_*` attributes an earlier run wrote (a value a person set is never touched); the undo puts the
  old values back. *Test:* `fichero-server/tests/unit/recipes/test_catalogue_promote_scope_arrangement_6267.py::test_promote_overwrites_a_machine_value_the_old_parser_got_wrong_and_undo_restores_it`.
- `catalogue.labels-start-a-field-after-a-closing-mark` — **[OK]** (#6267) a multi-word label (Access points, Creator and hands, Language and script,
  Scope and content) starts its field after any space, and any label after a closing bracket or quote, so a name list is never the Condition. In a Spanish
  description the English `[uncertain]` marker is `[incierto]` in the attribute (the description's own text still carries it until a new prompt version).
  *Tests:* `::test_access_points_after_a_closing_bracket_are_not_the_condition`, `::test_the_english_uncertain_marker_is_spanish_in_a_spanish_attribute`.
- `catalogue.description-marker-is-in-its-own-language` — **[OK]** (#6277) engine. A folder description a model writes carries the uncertainty and illegible markers of the language it is written in (`[incierto]` and `[ilegible]` in Spanish), in the description's own text as well as in the attribute. Today `folder_description_v1` to `v3` tell the model to keep the markers as written, so a Spanish description holds the English `[uncertain]`. A new prompt version names the markers of the description language; the shipped versions are not edited. *Test:* `fichero-server/tests/unit/recipes/test_folder_description_marker_language.py` (written, red before the change): the newest folder description prompt for `es` names `[incierto]` and never `[uncertain]`, and a Spanish description holding `[uncertain]` fails the prompt lint. *Built:* `folder_description_v5` is v4 with the two markers filled in for the description's language (`catalogue_step.description_prompt`), and the stage writes with it; v1 to v4 are not edited. The markers are one table, `llm/catalogue_lint.MARKERS` (English and Spanish), which the attribute parser reads too; a language with no row is asked for the English markers and is not checked. The lint reports another listed language's marker as an error: the entry is sent back to the model once, and stored flagged if it still holds one (the text itself is not rewritten).
- `catalogue.a-rerun-is-the-next-version` — **[OK]** (#6267) a folder described again saves its `catalogue.narrative` as version n+1 citing the earlier as
  `source_artifact_id`; the latest (version, then time) is what promote reads and what the Excel export prints. *Test:* `::test_a_rerun_is_version_two_and_promote_reads_the_latest`.
- `catalogue.excel-claims-and-entities-reach-their-pages` — **[OK]** (#6267) in the Excel export a claim with no page label shows its page's name in
  `source_page_label`, and an entity's `source_document_ids` also lists the documents whose claims name it. *Test:* `fichero-server/tests/unit/api/test_routes_export.py::TestExcelExportAttributes::test_claims_have_a_page_label_and_entities_reach_their_documents`.
- `catalogue.excel-export-carries-attributes` — **[OK]** (owner goal 2026-10-28) `POST /api/export/excel`'s Documents sheet has one
  `attr:<key>` column per attribute key across the exported rows, and folder rows (the catalogue describes folders) beside the
  documents; `document_count` counts both. *Test:* `fichero-server/tests/unit/api/test_routes_export.py::TestExcelExportAttributes`.

## Build order

The cataloguer's workbook, its typed access points, the dates the model returns as EDTF and the stage's new
optional fields are built by `catalogue-export.md`'s own build order; no step here repeats them. The
declarations, the two walks and the templates are `attributes-and-prototypes.md`'s. A step with no
`Depends on` line waits on no other step.

### Stage 1 — The folder description the Catalogue stage writes today

#### Step 1.1 — A folder's description is one prose paragraph, and its fields are options (#6169)
- Behaviours: `catalogue.folder-description-fields`
- Tests: fichero-server/tests/unit/recipes/test_catalogue_stage_6087.py (extended)
- Size: M

#### Step 1.2 — A sentence that begins with a label word does not start a new field (#6267)
- Behaviours: `catalogue.fields-parse-risk`
- Tests: fichero-server/tests/unit/recipes/test_catalogue_fields_inline_and_spoken_dates_6270.py (extended)
- Depends on: 1.1
- Size: S

#### Step 1.3 — A model-written entry is linted on five real folders (#5968)
- Behaviours: `catalogue.model-entry-is-concise`
- Tests: fichero-server/tests/unit/llm/test_catalogue_lint_5968.py (extended)
- Depends on: 1.1
- Size: S

### Stage 2 — Fields that map to the standards and say where a value came from

#### Step 2.1 — A field's declaration carries its ISAD(G) and Dublin Core mapping (#5365)
- Behaviours: `catalogue.fields-on-prototypes`
- Tests: fichero-server/tests/unit/models/test_prototype_schema.py (extended)
- Size: S

#### Step 2.2 — A value records its origin and stays proposed until a person confirms it (#5365)
- Behaviours: `catalogue.values-proposed-then-confirmed`
- Tests: fichero-server/tests/unit/workflows/test_attributes_cite.py (extended), fichero-server/tests/unit/api/test_routes_export.py (extended), fichero/Tests/Unit/general/Views/Inspector/EffectiveAttributesOriginTests.swift (extended)
- Size: M

#### Step 2.3 — A recipe or profile carries its prototypes and their fields (#5365)
- Behaviours: `catalogue.recipes-ship-prototypes`
- Tests: fichero-server/tests/unit/models/test_shipped_prototypes.py (extended)
- Depends on: 2.1
- Size: S

### Stage 3 — An entry made from the fields

#### Step 3.1 — A catalogue entry is rendered from the fields by a template per prototype (#5365)
- Behaviours: `catalogue.entry-shows-not-tells`, `catalogue.contents-from-claims`
- Tests: fichero-server/tests/unit/recipes/ (to write: test_catalogue_entry_from_fields)
- Depends on: 2.2
- Size: M

#### Step 3.2 — No catalogue surface shows a model's summary; the narrative prompt is retired (#5365)
- Behaviours: `catalogue.no-ai-analysis`
- Tests: fichero-server/tests/unit/recipes/ (to write: test_catalogue_entry_from_fields), fichero/Tests/Unit/general/Views/Inspector/ (to write: CatalogueEntryFromFieldsTests)
- Depends on: 3.1
- Size: M

### Stage 4 — Export to the standards

#### Step 4.1 — Fields export to EAD, Dublin Core and a IIIF manifest's metadata (#5365)
- Behaviours: `catalogue.export-standards`
- Tests: fichero-server/tests/unit/api/test_routes_export.py (extended), fichero-server/tests/unit/export/ (to write: test_catalogue_export_standards)
- Depends on: 2.1, 2.2
- Size: M

## Test matrix

To be filled at approval. Fixtures: real items from the maintainer's projects (a Jesuit letter, a
1740 sale record, a diary entry), with the entry each should render and the EAD each
should export.

## Decisions

- 2026-10-03 owner: Specs to write 2 and 3: catalogue entries that show, not tell (facts of each item from metadata fields and claims, no AI interpretation; #5365 prototypes); cataloguing and metadata on prototypes. (moved from the master plan of 2026-11-28, §16, #8514)

## Open questions

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation (one path): retired from the catalogue; prose is written from statements by the knowledge graph's paragraphs. **Retire the narrative catalogue, or keep it as an optional, labelled "description by a model"?**
   Recommendation: retire it from the catalogue; the knowledge graph's readable summaries
   (`kg/kg-readable-representation.md`) are where prose belongs, written from claims.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Which prototypes ship first?** Recommendation: `letter`, `notarial-record` (sale, will,
   contract), `diary-entry`, `map`, `photograph`, from the five real projects.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a project's own lists, AAT optional. **Controlled vocabularies:** a project's own lists first, with mappings to Getty AAT for kinds of
   document where a project wants them. Recommendation: own lists, AAT optional.

## Future (ideas, not scheduled)
- (#4399) Multi-level cataloguing epic with LLM-proposed grouping; large product vision
