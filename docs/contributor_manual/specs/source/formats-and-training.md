# Source Model — Formats in and out, and training — Design Spec (#TBD)

> Milestone: formats-and-training
> Manual: TBD — an "Bringing work in and taking it out" section: importing a PageXML, ALTO or
> TEI project; exporting one; what each format can and cannot carry; and making a training
> set to teach a small model a new hand or script.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: DRAFT.** A slice of the source model: read `source-model.md`
> first. Evidence in "Prior art / best practices" below. The decisions the real files forced on
> the way are on the behaviours they changed. Each behaviour below carries its own tag and its
> issue — **[GAP]** was true of all of them when this was written, and the harness, PAGE XML,
> ALTO, hOCR, YOLO and the import path have since landed; TEI has not. Everything still tagged
> **[GAP]** is design unless the foundation's "What exists today" says otherwise. (Today: no PageXML,
> ALTO, TEI, MEI, hOCR or YOLO code; a Convert-to-SVG tool exists (a vision model redraws the
> page; it is not made from geometry); Parquet, IIIF, W3C annotation and RDF export ship
> through one record stream, which carries no geometry; a IIIF and W3C-annotation importer
> ships; Kraken only reads, it is not trained. `export/exporter.md` owns the exporter as a
> whole, including continuous export to disk (#4640); `importer/importer.md` owns import.
> This slice owns what the source model needs from them.)
>
> Correction 2026-11-30: the status line above says TEI has not landed, and its "Today" list says
> there is no PageXML, ALTO, TEI, hOCR or YOLO code. Both were true when written and are not now:
> TEI has its reader and writer (`fichero-server/src/fichero_server/formats/tei.py`, pinned by
> `fichero-server/tests/unit/formats/test_tei.py`), and the registry holds nine formats
> (`source.format.first-four`). MEI is still not built. Each behaviour's own tag, re-checked against
> the code on 2026-11-30, says what is built; the Behaviors heading's "every one is [GAP]" is the
> same older statement.

## Intent

Fichero has its own model, richer than any standard (ruled). The standards are the ways in
and out, and every one of them goes **both ways** (ruled). A scholar can bring in years of
work from another tool, keep working, and take it out again for a publisher, an archive, or
a model trainer, and always knows what a format could not carry.

## Prior art / best practices

Surveyed 2026-09-19 against primary sources. A fact marked "not verified" or "to recheck" was not
confirmed. Web facts go stale: recheck a version number before relying on it. No one format holds
everything: PageXML and ALTO are the geometry formats and TEI is the scholarly one, so the model
is richer than any of them and each export is a projection that says what it left out. "Cannot
hold" means "has no element of its own for": PageXML and ALTO have escape hatches (custom
attributes, tags, user-defined metadata), and tools such as Transkribus use them for hands and
structure. We read and write those hatches (`source.format.keeps-unrecognised`).

| Standard or tool | Holds | Cannot hold | What we take | Source |
|---|---|---|---|---|
| **PageXML** (2019 schema) | region > line > word > glyph; polygons; baselines; one reading order (nested groups); direction in four values; language and script at every level; several ranked readings per segment; region types (marginalia, footnote, catch-word); picture, music, map and table regions | scribal hands; editorial marks (damage, restoration); more than one reading order; links richer than "link" or "join"; signs with no Unicode | the geometry reader and writer; its losses are the "Loses" column of "The formats" | https://www.primaresearch.org/schema/PAGE/gts/pagecontent/2019-07-15/pagecontent.xsd |
| **ALTO** (4.4, 2023) | block > line > string > glyph; polygons; baselines; language; direction and reading order (since 4.3; to recheck which release added them); alternatives and confidence per word and character; tags; processing history | hands; editorial marks; typed links; several reading orders; signs with no Unicode | as PageXML | https://github.com/altoxml/schema |
| **TEI** (P5) | page surfaces and polygon zones linked to the text both ways; glosses and additions with their place; marks that reorder reading; hands and changes of hand; editorial layers (abbreviation and expansion, original and regularised, error and correction); unclear, gap, supplied, damaged, deleted; critical apparatus; a declared glyph with a picture; free links | direction is only a style hint; geometry and reading order are weaker than PageXML | the scholarly format, with its own reader and writer | https://tei-c.org/release/doc/tei-p5-doc/en/html/PH.html · https://tei-c.org/release/doc/tei-p5-doc/en/html/WD.html |
| **MEI** (music) | page surfaces and zones linked to notes; neumes | polygons: its zones are rectangles | music zones in and out | https://music-encoding.org/guidelines/dev/content/facsimilesrecordings.html |
| **W3C Web Annotation** + **IIIF** | pointing at anything: a rectangle, a polygon, a text span, a time span, one inside another; a note that replies to a note; granularity levels page, block, paragraph, line, word, glyph | it is a pointer, not a transcription model; IIIF image crops are rectangles only | the annotation as an interchange shape | https://www.w3.org/TR/annotation-model/ · https://iiif.io/api/image/3.0/ · https://iiif.io/api/extension/text-granularity/ |
| **YOLO** (layout training) | plain text, not XML: one class and one box or polygon per object | no text, no hierarchy, no order | labels in and out | https://docs.ultralytics.com/datasets/segment/ |
| **Kraken** training | trains from ALTO, PageXML, or line image plus text, and from a compiled Arrow dataset; learns lines (baseline plus polygon) and typed regions; handles right-to-left and vertical (to recheck how well it handles vertical) | works at the line: it does not train on cut-out characters; it has no YOLO segmenter | the corrected line as the unit of recognition training | https://kraken.re/4.2.0/ketos.html |
| **Kraken's Arrow file** | fast; what Kraken trains from | drops hand, century and type for each line | each row keeps what it drops (`source.train.rows-keep-context`) | https://github.com/mittagessen/kraken/blob/main/kraken/lib/arrow_dataset.py |
| **hOCR** (1.2) | polygon and box; baseline; text angle; character cuts and per-character confidence on a line without making character records; a flow id for text that continues across columns or pages; scan resolution and an image checksum (its polygon and flow properties are to recheck) | more than one reading | character cuts kept on the line | https://github.com/kba/hocr-spec/blob/master/1.2/spec.md |
| **HTR-United** | a ready-made description of a training corpus: language, script, period, hands (how many, how sure), volume, guidelines, licence, who did what, Unicode normalisation | — | a training set's description of itself (`source.train.self-describing`) | https://github.com/HTR-United/schema/blob/main/2023-06-27/schema.json |
| **CATMuS** (Hugging Face) | per-line columns: image, text, shelfmark, script type, genre, century, language, line type, and a split made by manuscript | — | the columnar row and the split by manuscript (`source.train.split-by-manuscript`) | https://huggingface.co/datasets/CATMuS/medieval |
| **SVG 2** text | text in its direction and along a path | it is a picture, not data | `source.format.svg-out` | https://www.w3.org/TR/SVG2/text.html |

Not verified: the details of tagged-PDF alt text against the PDF standard (`source.format.pdf-out`).
The IIIF Georeference extension and Allmaps are the prior art for maps and are in
`maps-and-georeference.md`, "Prior art".

## The design

### One model in the middle and one harness, and what is built first (ruled 2026-09-19)

**PageXML, ALTO and TEI are all built first**, together with YOLO's text labels, and **every
export is validated**. The maintainer ruled one general system that makes adding a format
easy. How that is met, after review:

- **One model in the middle** (the source model's own segments, passes, orders and readings)
  and **one harness** that every format uses: validate against the format's schema; write the
  loss report; run the round-trip test. That is where the real sharing is.
- **A reader and a writer for each format against that model.** PageXML, ALTO and hOCR are the
  same shape spelled differently and share nearly everything. **TEI is not the same shape**: its
  text is a document with its own structure, and the zones on the page are a second tree the
  text points into. It gets its own reader and writer (and its own build milestone), on the
  same harness. Forcing it through a table of field-to-field mappings would produce TEI
  nobody in the field accepts.
- **What already ships stays where it is.** Parquet, IIIF, W3C annotations, RDF and CSV go out
  through the exporter's one record stream (`export_service.py`); this work makes that stream
  **carry segments**, it does not build a second one. The XML family, YOLO, Kraken's formats,
  SVG made from geometry, and the map formats are the new readers and writers. The columnar
  training set rides the existing Parquet path (ruled).
- **Rights are filtered once**, in that one stream, before any writer sees a record; not in
  fourteen writers (routed to `export/exporter.md`).
- **Validation needs real schemas on disk.** The schemas are kept with Fichero (no fetching one
  at export time, in an app that works offline); an XML validator becomes a declared
  dependency; files from outside are parsed with entities and network access off.
- **The loss report and validation are for every export**, the shipped ones included (routed).

### The rules for every format

- **A format is a mapping, not a model.** Adding one adds no fields to segments.
- **Import arrives as a new pass** with its own provenance (the file, its checksum, the tool
  that made it, when). It never overwrites what is in the project. Importing the same file
  again is recognised.
- **Nothing unrecognised is thrown away.** What the model has no field for is kept on the
  segment, labelled with its source, and written back on export to the same format.
- **Export is validated** against the format's schema where it has one. An export that does
  not validate has failed, and says so.
- **Every export comes with a loss report**: plainly, what this format could not carry ("2
  reading orders reduced to 1; 14 hand attributions dropped; 3 declared signs replaced by
  placeholders").
- **Round trip is tested**: export then import gives back the same segments, shapes, orders
  and readings, less exactly what the loss report named.
- Import and export work from the app, over MCP and from the command line, and never assume
  the engine shares a disk with the app.
- Export always says which pass, which reading order, and which kind of reading it is
  writing, with sensible defaults (the working pass; the order as written; the chosen
  reading).

### The formats

| Format | In | Out | Carries | Loses (reported) |
|---|---|---|---|---|
| **PageXML** | yes | yes | regions, lines, words, glyphs; polygons; baselines; kinds; one order; direction (four); language and script; ranked readings; simple links; the format's own z-layers | extra reading orders; typed links; hands; campaigns; editorial facts; declared signs |
| **ALTO** | yes | yes | blocks, lines, strings, glyphs; polygons; baselines; language; direction and order; alternatives and confidence; tags; processing history | as PageXML, and more of the link and kind detail |
| **TEI** | yes | yes | zones linked to text; glosses and additions with place; reorder marks; hands; editorial facts; written and read pairs; apparatus for rival readings; declared signs; free links; page furniture | fine geometry below the zone in some encodings; direction beyond a style hint |
| **MEI** | yes | yes | music zones, and the notes or neumes where a music reading exists (otherwise zones only, and the loss report says so) | polygons (its zones are boxes) |
| **W3C annotations / IIIF** | yes | yes | pointers to shapes and text; notes on notes; control points for maps (specified in `maps-and-georeference.md`) | it is not a transcription format |
| **hOCR** | yes | yes | lines, words, boxes or polygons, baselines, character cuts and confidence | most scholarly detail |
| **Transkribus and eScriptorium packages** | yes (a folder; zip and METS not yet) | yes | a zip of images and PageXML, optionally with a METS file: someone else's whole project (`source.format.package-folder`) | as PageXML |
| **YOLO labels** | yes | yes | a class and a box or polygon for each object | everything else |
| **Kraken training data** | yes | yes | ALTO or PageXML; line picture plus text; the compiled Arrow file | everything but lines, regions and text |
| **Columnar dataset (Arrow / Parquet)** | yes | yes | one row per segment: picture, shape, kind, reading, language, script, hand, period, source, guideline, level, licence, split | links and structure, unless asked for as extra tables |
| **Geographic** (IIIF Georeference Annotation, GCP tables, world file / GeoTIFF, KML, GeoJSON, GeoPackage, Linked Places Format) | yes (georef, GCPs, world file) | yes | control points as segments with their CRS; the worked-out transform; places with gazetteer identifiers; places over time | specified in `maps-and-georeference.md`, whose Formats behaviours these are |
| **CSV / spreadsheet** | yes | yes | a table segment as rows and columns; each cell keeps a reference back to its segment | everything that is not the table |
| **SVG** | no | yes | the page to look at: image, shapes, text in its direction and along its baseline, descriptions | it is a picture, not data |
| **Searchable PDF** | as a source | yes | the text in place under the image; descriptions as alt text | it is a picture, not data |
| **GeoJSON, world file / GeoTIFF** | yes | yes | a georeferenced map and the places on it | everything not geographic |

Named in the earlier staged plan's standards map (folded 2026-11-30) and not in the table above;
none has a behaviour here: **abbyyXML** (one of Kraken's output formats); **METS structMap** for
structure above the page (a METS file's page order and grouping is read with a package,
`source.format.package-folder`; an order and a set export as an IIIF Range and TEI in
`../ui/canvas-organize.md`, `canvas-organize.export`); **CoNLL-U / Universal Dependencies** for
word-level analysis (`source.analysis.word-level-on-a-reading` in `source-model.md`); **ZOLO**,
which the plan listed beside TEI and gave no detail for. Its transcription guidelines (CATMuS,
Leiden) are not formats: a reading names the guideline it follows
(`source.reading.author-and-guideline` in `readings-and-apparatus.md`), and Leiden's signs are drawn
from the editorial facts (`readings-and-apparatus.md`).

### Training: from a few corrected pages to a local model

The loop:

1. A large vision model reads a few pages: regions, lines, readings.
2. A person corrects them on the page, in the editor.
3. Fichero makes a **training set** from chosen sources, pass, kinds and readings: line
   pictures (cut to the polygon, straightened on the baseline) with their readings, for a
   line recogniser (Kraken); page images with region and line shapes and kinds, for a
   segmenter (Kraken) or a layout detector (the YOLO family).
4. The small model is fine-tuned, locally or elsewhere.
5. The small model reads the rest of the collection, locally. Its output arrives as a new
   pass and new readings, like any other machine's.

What the survey established, and the design follows:

- Kraken learns from **lines**, not from cut-out characters. The unit of recognition training
  is the corrected line. Character and sign pictures still matter: for a sign classifier, for
  palaeographic comparison, and for declared signs.
- A training set is a **projection**. It is made from the project when wanted, and is never
  the record.
- Only **human-checked** readings go into a training set by default. A machine's guess must
  not be taught back to a machine as truth. A researcher can deliberately include unchecked
  readings (to bootstrap), and then the set's description says so, row by row.
- **Measuring.** A page a person has fully corrected can be marked as **ground truth**. Any
  model's pass can then be scored against it (character and word error rate, for each page
  and each hand), and the score is kept with the date, the model and the training set that
  made the model. Without this nobody can tell whether fine-tuning helped.
- The split between training, validation and test is made **by manuscript**, not by line, so
  a model is never tested on a hand it has seen.
- The engine already has a training-export route and a Hugging Face dataset bundle in hand
  (`export/exporter.md`, #4069, #2181, #1806). Training sets here **extend those**; the
  HTR-United description rides on the same bundle.
- A training set carries a **description of itself** in the field's own terms (HTR-United's:
  language, script, period, hands, volume, guidelines, licence, who did what, Unicode
  normalisation), so it can be catalogued and shared without retyping.
- Each row keeps what Kraken's own file drops: hand, script, period, source, guideline, level
  of normalisation. Mixed corpora stay usable.
- Whether training *runs inside Fichero* is a separate matter for a Kraken training spec
  (not written). This slice guarantees only that Fichero can produce, and take in, what
  training needs.

## Behaviors (every one is **[GAP]**: designed, not built; each cites its issue on milestone `source-model`, 322)

Rules for every format
- `source.format.one-model-one-harness` — **[OK]** (→ #4943) every format reads into and writes out of the one
  source model, and shares one harness for validation, the loss report and the round-trip
  test; adding a format adds a reader and a writer, and no field to segments. `formats/` holds the
  registry and `SourcePage`; **readers and writers touch no database**, which is what makes every
  format testable from a fixture with no library and stops a format learning a second way to write
  a segment. Pinned by
  `tests/unit/formats/test_harness.py::TestWritersCannotReachTheDatabase::test_the_page_a_writer_sees_holds_no_row_and_no_id_of_ours`
  and, across two formats, by
  `test_alto.py::TestTheWriterNamesItsLossesWithoutValidating::test_a_pagexml_file_crosses_to_alto_through_the_model`
  — PAGE XML in, ALTO out, with `SourcePage` the only thing between them.
  Built: there is no converter for any pair of formats; what a crossing loses is in the writer's
  loss report. The reason recorded when the harness was planned (2026-09-26): six times that day
  a fix landed on one caller and not its siblings, and five formats converted pairwise would be
  twenty converters, each mapping one fact its own way. The round-trip helper is
  `fichero-server/src/fichero_server/formats/__init__.py` (`round_trip`), and its comparison rules
  are stated once there: ids are not compared (a re-import mints new ones), positions are compared
  as a sequence and not as numbers, floats are compared to the precision the format declares (PAGE
  XML writes integer pixels, so half a pixel), and only what the loss report names is subtracted.
  A round trip also passes when a writer and its reader share one mistake, so a format's first
  test reads a file another tool wrote
  (`fichero-server/tests/unit/formats/test_escriptorium.py::TestReadingEscriptoriumsPageXml`).
- `source.format.reuses-the-one-stream` — **[GAP]** (#4943) Parquet, IIIF, W3C annotations, RDF and CSV go out
  through the exporter's existing record stream, extended to carry segments; no second stream
  is built.
- `source.format.rights-filtered-once` — **[GAP]** (#4943) restricted material is filtered in that one stream,
  not in each writer.
- `source.format.schemas-on-disk` — **[OK]** (→ #4943) schemas are kept with Fichero and validation never goes to
  the network; outside files are parsed with entities and network access off.
  `formats/schemas/` with a `PROVENANCE.md` recording every file's origin; imports are resolved
  from disk and an unvendored one **raises** rather than being fetched or ignored. Pinned by
  `tests/unit/formats/test_pagexml_read.py::TestTheFileIsParsedSafely::test_an_external_entity_is_not_resolved`
  — an archival tool is exactly the program people aim at files they did not write.
- `source.format.first-four` — **[OK]** (#4943) PageXML, ALTO, TEI and YOLO text labels are the
  first formats built on it. **PAGE XML, hOCR and YOLO are complete both ways; ALTO reads and its
  writer is complete but its export refuses** until the xlink schema ALTO imports is vendored (#5082);
  TEI is the other lane's (#4945). `first-four` is data rather than a branch: the registry is the
  only thing that knows the list, and it now holds five.
  Was `[PARTIAL]` until 2026-11-30, on the two sentences above that are no longer true. Built: ALTO
  exports, since the xlink schema is vendored (`fichero-server/src/fichero_server/formats/schemas/xlink.xsd`;
  `fichero-server/tests/unit/formats/test_alto.py::TestTheAltoRoundTrip`), and TEI has its reader
  and writer (`fichero-server/src/fichero_server/formats/tei.py`;
  `fichero-server/tests/unit/formats/test_tei.py::TestTheRoundTripHolds`). The registry loads nine
  formats on first use (`fichero-server/src/fichero_server/formats/__init__.py`, `_registry`);
  that the list is data is pinned by `fichero-server/tests/unit/formats/test_harness.py::TestTheRegistryIsData`.
  Route: `GET /api/formats`.
- `source.format.package-folder` — **[PARTIAL]** (→ #5132) a folder exported by eScriptorium or
  Transkribus, meaning page images with a PAGE XML, ALTO or hOCR file for each, dropped onto Fichero
  gives **pages carrying their passes**. It does not give a text document of raw XML beside each
  image, which is what `ingest.py` did before (it maps `.xml` to text). An image and its layout file
  are paired by the file's own `imageFilename` first, then by the same stem, looking in the same
  folder and then its parent (Transkribus writes a `page/` subfolder). Both keys ignore CASE (the Ajami ALTO
  states `.JPG` for a `.jpg`); two images differing only by case are refused by name
  (`fichero-server/tests/unit/importers/test_pairing_ignores_case.py`).
  **Files dropped together pair the same way:** `POST /api/documents/import-batch` (multipart, one
  `files` part per file) runs the same pairing over the set, so a jpg and its ALTO selected and
  dropped become one page with its pass and the ALTO its kept original, never an XML document
  (`fichero-server/tests/unit/importers/test_loose_files_dropped_together_pair.py`; the real Ajami
  set runs from the local corpus). The app's drop must send a multi-file drop there, not one
  request per file. Each pair is imported through
  the audited `format.import` action, the same path as the one-file menu import, so the pass is the
  same record. Pinned by
  `fichero-server/tests/unit/importers/test_folder_of_images_and_layout.py::TestDroppingTheFolder::test_the_images_become_pages_with_their_passes` and
  `::TestThePairing::test_the_stated_image_name_wins_over_the_stem_and_a_subfolder_finds_its_parent`.
  **Never guessed:** a layout file with no image, or with two images that match it equally, is
  reported by name with the reason in the folder action's result and the log. It is then imported
  as an ordinary file, so nothing is lost
  (`::TestThePairing::test_a_layout_file_with_no_image_is_unpaired_BY_NAME_and_never_guessed`,
  `::TestThePairing::test_two_images_sharing_a_stem_is_a_refusal_not_a_pick`). An XML that is not a
  layout format is still a text document. **Nothing that looks like interchange is silently text:** a
  format is decided by the ROOT element and its namespace, however long a comment comes before it.
  Three real Aljamiado ALTO files open with a CHOCOMUFIN report and were recognised as nothing by
  the old 2 KB window. A file whose root is ALTO, PAGE or TEI that pairs with nothing (a TEI
  edition, or a namespace no reader claims) is named with the reason
  (`fichero-server/tests/unit/importers/test_folder_of_images_and_layout.py::TestNothingThatLooksLikeInterchangeIsSilentlyText::test_an_alto_file_with_a_long_leading_comment_pairs_with_its_image`,
  `::TestNothingThatLooksLikeInterchangeIsSilentlyText::test_an_interchange_root_no_reader_claims_is_named`).
  Dropping the folder again duplicates no pass
  (`::TestDroppingTheFolder::test_dropping_it_again_duplicates_no_pass`).
  **Not built, and why PARTIAL:** a **zip** of the same (the folder ingest does not unpack
  archives); a **METS** file's page order and grouping; and showing the unpaired names in the app,
  which today sees them only in the action's result and the engine log.
  Built 2026-09-27 (found by the acceptance run of that date on the test corpus): the folder task's
  status (`GET /api/ingest/status/{id}`) carries the pairing report (`imported_as_passes`,
  `not_imported`, `unpaired`), and a folder whose every image was refused does not end `completed`:
  its error names the scans
  (`fichero-server/tests/unit/api/test_ingest_status_honesty.py::test_status_carries_the_pairing_report`,
  `::test_a_folder_whose_every_image_is_refused_is_not_completed`). A scan over the ingest pixel
  limit is still refused (`importer.image-ingest-limit-200-megapixels` in `importer/importer.md`).
  A TEI edition dropped with its scans pairs each of its pages with its scan, each line placed in
  the zone its page break names
  (`fichero-server/tests/unit/importers/test_folder_with_a_tei_edition.py::test_each_scan_carries_exactly_the_lines_of_its_own_pages`).
  Route: `POST /api/ingest/folder` (app: `ImportService.startFolderImport` in
  `fichero/fichero/Services/ImportService+Ingest.swift`), `POST /api/documents/import-batch`.
- `source.format.corpus-sidecars` — **[OK]** (→ #5174, ruled 2026-09-28) two sidecars that are not
  interchange formats still reach their page, through the same folder pairing and `format.import`:
  **a Tesseract `.box` file** (`glyph left bottom right top page`, pixels from the BOTTOM-left) becomes
  one `character` segment per line carrying its letter, placed on the size the page has recorded, and
  refused by name when the page has no recorded size
  (`fichero-server/tests/unit/importers/test_a_box_file_becomes_character_segments.py`, on a real
  Cree syllabics page, CC-BY-4.0). **A `.txt` with the same stem as an image beside it** becomes that
  page's transcription: one reading on one segment with no box, anchored to the page and marked
  `shape: unstated` (`fichero-server/tests/unit/importers/test_a_txt_beside_its_image_becomes_its_transcription.py::test_the_text_becomes_one_reading_on_its_page_with_no_box`;
  the Florentine Codex page, CC BY-NC-ND, runs from the local corpus only:
  `::test_the_florentine_codex_page_arrives_whole`). A `.txt` is never recognised by its extension:
  one with no image of its stem, or YOLO labels, is left as before
  (`::test_a_txt_with_no_image_of_its_stem_stays_an_ordinary_file`,
  `::test_yolo_labels_named_after_their_image_are_not_read_as_a_transcription`). One file can be
  forced with `fichero import-page DOC FILE --format plain-text`. Both are read only.
- `source.format.import-is-pass` — **[OK]** (→ #4943) an import arrives as a new pass with its provenance and
  overwrites nothing. `format.import` writes a pass, its segments, their readings and the file's
  order in four batches; the pass records `import_file` and `import_checksum` (fields slice 1 had
  already put there). Pinned by
  `tests/unit/formats/test_import_into_library.py::TestAnImportArrivesAsAPass`, including that **it
  does NOT become the working pass** (arriving is not winning — promoting it would answer a
  scholarly question with a file operation) and that a pre-existing pass's segments are identical
  afterwards.
  **Provenance (#5150, 2026-09-28):** the pass, its segments and readings are `external_import`,
  never `human`; `actor` is who brought the file and `provider` what the FILE says made it (PAGE
  Creator / Comments Producer / TranskribusMetadata, ALTO processingSoftware, TEI respStmt); its
  provenance is pinned by `fichero-server/tests/unit/api/test_an_import_is_the_files.py`. **It has no
  rank of its own (ruled 2026-10-04, #5443):** an import is just the first pass, ranked by date among
  the passes no person made or touched (`source.pass.working`); until then it ranked in an "imported"
  tier above every machine pass. Built 2026-10-04, pinned by
  `fichero-server/tests/unit/api/test_an_import_has_no_rank_of_its_own.py` (an import beside a newer
  run, a person's choice, an outside edit from a synced folder that still waits to be chosen).
  Was `[PARTIAL]` until 2026-11-30, with no unbuilt part named. Built:
  `fichero-server/src/fichero_server/api/routes/document/format_import.py` (the `format.import`
  action). Tests: `fichero-server/tests/unit/formats/test_import_into_library.py::TestAnImportArrivesAsAPass`
  (the pass and its segments, the file and checksum it records, not the working pass, nothing
  overwritten). The file itself is kept with its pass and comes back byte for byte
  (`fichero-server/tests/unit/api/test_import_keeps_its_original.py`, #5149).
- `source.format.import-keeps-its-file` — **[PARTIAL]** (#5149) the imported file (PAGE, ALTO, TEI, hOCR, YOLO) is kept
  with its pass, shown in the Inspector's Making section, and a person can view it. Built: the pass names its file
  and `GET /api/segments/passes/{pass_id}/original` gives it back byte for byte
  (`fichero-server/src/fichero_server/api/routes/document/segments.py`); the Making section offers Show Original on a
  pass that has one and As Imported… in its export menu
  (`fichero/fichero/Views/Inspector/Source/Sections/InspectorMakingSection.swift`). Tests:
  `fichero-server/tests/unit/api/test_import_keeps_its_original.py::test_the_pass_names_its_file_and_the_file_comes_back_byte_for_byte`,
  `::test_a_pass_not_made_from_a_file_has_no_original`,
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift` (`testExportChoicesOfferWhatTheEngineWritesPerPassAndAsImportedIsTheFile`).
  Not built: a Swift test that pins Show Original (which passes offer it, and what the sheet shows); not seen in the
  running app.
- `source.reading.line-from-its-words` — **[PARTIAL]** (→ #5433, applying the 2026-09-28 ruling that
  word readings retire in favour of LINE readings) a file that brings text only on its WORDS (an
  ALTO `String@CONTENT`, an hOCR `ocrx_word`, a PAGE `Word/TextEquiv` under a line with none of its
  own) gives each LINE a reading of the same kind: its words' readings joined with a space in the
  order the line reads them, which is the file's order, and right to left across the page for a
  right-to-left line (its direction as the cascade resolves it). The words keep their boxes and
  their own readings; a line the file already gives text keeps exactly that text. The read seam
  never answers "No reading" for a line whose words have text. **The conversion half:** a library
  imported before this has its unread lines filled the same way when the running engine opens it,
  in the existing whole-library conversion on open (`conversion_on_open`, #5222), once: a line that
  has any reading of that kind is never touched. Seen on the Acceptance library's
  `paderov-mm10/00000013.jpg`: every line said "Line N · No reading" while its words carried
  "Počinagiſie knihy Geneſis".
  Built 2026-10-04: `segment_readings.compose_line_readings` is the one path, called by
  `format_import.write_page_into_library` for the new pass and by `conversion_on_open._run` for
  the whole library, in chunks of 2,000 lines (batched reads, one transaction each, stopping
  between chunks, so a quit loses at most a chunk and the next open carries on). The joined reading
  is marked `producer_tool: line-from-its-words`, keeps the words' maker (never `human`), and is
  never read twice: a sign's instances leave it out, the page's text takes the finest level that
  has text, and the hOCR writer no longer writes a line's text beside its word spans.
  Pinned by `fichero-server/tests/unit/formats/test_a_line_reads_from_its_words.py` (the real mm10
  ALTO through the import route, the segment list and the readings route; a line with its own PAGE
  TextEquiv unchanged; the words' boxes; a right-to-left line; the page text and ALTO/TEI/hOCR
  exports hold each word once; the conversion on open, in chunks, twice; a stop between chunks).
  **Why PARTIAL:** not yet checked on screen on the paderov page; hOCR and PAGE words-only files
  take the same path but are not pinned by their own fixture; and the page's derived text still
  reads a right-to-left line through its words in the file's order.
- `source.format.file-on-its-own-is-a-document` — **[OK]** (→ #5143, ruled 2026-10-01; on-screen check of the app's report pending) a TEI, PAGE
  or ALTO file imported **on its own** (File › Import, or a drop of the file alone: no folder of
  scans, no page to put it on) becomes **one document holding every page of the file**, in the
  file's order: a page for each `<pb>` of a TEI edition, the one page of a PAGE file, each `<Page>`
  of an ALTO file. Each page carries the file's text for it as an imported pass
  (`source.format.import-is-pass`) and is labelled with the file's own page number (`<pb n>`).
  **A page whose image is not there still imports**, as a page without an image; the import names
  every such page with what it points at (`page 6 (#zone_0006)` names `…/R0000025/…`), so its scan
  can be put with it later. Nothing is left out: the Digital Genji chapter arrives as 24 pages
  holding all 11,240 letters the reader finds in it, the DTA Luther fables as 8 pages holding all
  15,051 (they used to arrive as one text document of the raw file). **(2026-10-11)** The document does not
  keep the raw XML as its own text: its text is on its pages, and its thumbnail and embedding are queued only once
  it is a document of its pages (the Genji chapter's 55,000 characters of markup took minutes to embed as search
  text, and the import's watchdog called it stalled; `test_the_document_does_not_keep_the_raw_file_as_its_text`).
  One undo takes the document
  and its pages away. Two neighbours keep their behaviour: **Import Page** onto an existing page
  takes the first page, or the `pages` named, and names the rest (#5308), and a **folder** holding
  the file and its scans gives each scan the pages that name it (`1bf7fe4b3`).
  Built in `format_import.import_file_as_pages`, called by `import.file` and `import.upload_file`;
  pinned by `fichero-server/tests/unit/importers/test_a_file_on_its_own_is_a_document.py` (page for
  page against the reader; the upload, the drop and one undo) and, for the app's File › Import
  report ("Imported Without Images"), `fichero/Tests/Unit/general/Services/ImportPagesWithoutImageTests.swift`.
  A drop elsewhere (a pane, a row) imports the same pages but does not yet show that report.
- `source.format.reimport-recognised` — **[OK]** (→ #4943) importing the same file again is recognised, not
  duplicated silently — by the mechanism the spec names, the content hash on
  `SegmentPass.import_checksum`, and **no second dedupe table**. Pinned by
  `test_import_into_library.py::TestReimportIsRecognised`: the same bytes are a 409 naming the pass
  that already holds them, a **renamed** copy is still recognised (the hash is of content), a
  different file is accepted, and the same file on another document is accepted because the hash is
  scoped to the document.
- `source.format.keeps-unrecognised` — **[OK]** (→ #4943) content the model has no field for is kept,
  labelled, and written back on export to that format — **in a format's own round trip and through a
  library**. PAGE XML's `custom` and hOCR's `x_wconf` / baseline polynomial are read into `foreign`
  and written back, pinned by
  `test_escriptorium.py::TestTheRoundTripAUserActuallyWalks::test_escriptoriums_custom_is_written_BACK_not_merely_kept`
  and `test_hocr_and_yolo.py::TestHocrRoundTrip::test_hocrs_own_baseline_is_written_back_not_declared_lost`.
  The import keeps it on the segment's `metadata["foreign"]`
  (`::test_unrecognised_content_rides_along_on_the_segment`), and `page_export` reads it back out, so
  file → library → file loses no more than file → file does, pinned by
  `test_import_into_library.py::TestWhatTheImportKeptSurvivesTheExport::test_the_library_round_trip_keeps_it_the_way_a_format_round_trip_does`.
  It was `[PARTIAL]` until 2026-09-27 because the library-page builder mapped columns and not
  `metadata["foreign"]`: the write-back half was true format-to-format and **false
  library-to-format**, which is how it passed every round trip — a round trip never puts a library in
  the middle.
  Built 2026-09-27 (found by the acceptance run of that date): the file's own element id (PAGE
  `@id`, ALTO `@ID`) is kept as `metadata.source_id` on every segment whose element has one
  (`fichero-server/tests/unit/api/test_library_keeps_what_the_file_said.py::test_every_segment_can_be_traced_to_the_element_it_came_from`).
- `source.format.export-validated` — **[OK]** (→ #4943) an export is validated against its schema; an invalid
  one is a reported failure — **and no file**, because a file that exists and does not validate is
  one somebody sends to a colleague. Validation lives in the harness, so no format implements it and
  the fifth cannot forget it.
  **THE TWO-FACTS SPLIT, which is the part most likely to be "simplified" later:** a format with no
  schema BY NATURE (YOLO labels are lines of numbers) returns no problems, while a schema MISSING
  from the install **raises**. Collapsing them would make a broken install report every export as
  valid — validation passing vacuously. Pinned by
  `test_harness.py::TestValidationNeverPassesVacuously::test_a_format_with_no_schema_has_nothing_to_report`
  and `::test_a_format_whose_schema_is_missing_RAISES_rather_than_passing`. It earned its place
  immediately: validating against PRImA's real XSD found that `primaryLanguage` is a closed list of
  language NAMES, that `script` is `"Arab - Arabic"`, that the attribute is `primaryScript`, and
  that a region's `TextEquiv` must follow its lines — four defects an unvalidated writer would have
  shipped.
- `source.format.validate-a-directory` — **[OK]** (→ #4943) one command answers the question that
  matters, **does OUR export validate?**, for every interchange file in a directory, offline:
  `PYTHONPATH=fichero-server/src .venv/bin/python scripts/validate_exports.py <dir> [-r] [--inputs]`.
  **Ruled 2026-09-27: we export the latest schema, and our export is what is tested.** Every file is
  an INPUT, in whatever version: PAGE 2013, ALTO 2 or 4.3, files invalid by their own schema. Reading
  them is how material gets in. The default reads each file, writes it back out through our writer
  for its format, and validates our output against the latest schema that writer targets (PAGE
  2019, ALTO 4.4, TEI P5, IIIF georef/1). It **exits 1 only for our own failures**: an export that
  does not validate, or a recognised file we could not read or write, which is ours too. It also
  exits 1 when nothing was exported, because an empty directory is not a pass. Each input's own
  validity is printed alongside **as information**, in five outcomes: valid, INVALID, **other
  version** (a version we vendor no schema for, such as ALTO 2.x, whose schema states no licence),
  no schema, and unrecognised. PAGE 2013 and ALTO 4.2 and 4.3 are vendored so that inputs in those
  versions can be checked against their own version's schema. ALTO keeps one namespace for all of
  4.x, so the version is told by the schema file a file declares. **Real files are not all valid:**
  Kraken's ALTO omits the required `OtherTag@LABEL` and uses 4.4's `Page@LANG` while declaring 4.3.
  A Transkribus table page carries `DU_*` attributes. Allmaps' earlier-dialect annotation fails
  georef/1. Every one of them exports valid through our writer. `--inputs` checks the inputs alone.
  Pinned by
  `tests/unit/formats/test_export_validation.py::TestTheDefaultIsOurExport::test_the_fixtures_pass_because_every_one_of_our_exports_validates`,
  `::TestTheDefaultIsOurExport::test_one_invalid_export_of_ours_is_a_red`,
  `::TestTheDefaultIsOurExport::test_nothing_exported_is_not_a_pass`,
  `::TestTheScriptSaysWhatItDidNotCheck::test_a_version_we_vendor_no_schema_for_is_neither_valid_nor_invalid`,
  `::TestTheScriptSaysWhatItDidNotCheck::test_pagexml_2013_is_checked_against_2013_not_2019` and
  `::TestTheScriptSaysWhatItDidNotCheck::test_alto_4_3_is_told_from_4_2_by_the_file_it_declares`.
  **The corpus lane's files find our own failures:** run recursively over `fixtures/`, three of the
  corpus files do not export (two PAGE files, a segment with no shape written without `<Coords>`;
  one Transkribus TEI refused on read): the corpus lane's two defect classes, fixed next.
- `source.format.every-writer-is-validated` — **[OK]** (→ #4943) a format cannot ship a writer with
  nothing checking its output. The guard is parametrised over the registry, so registering a format
  adds a case, and the case fails until the format has **either** a schema or a checker written from
  its normative text **and** a file somebody else wrote, **or** an entry in a reviewed list of formats
  with no schema by nature (hOCR is HTML, YOLO is numbers), each with its reason. **Every real
  fixture, in any version, must re-export valid against the latest schema.** That check found the
  TableCell defect, and it is the one the maintainer's ruling makes central. Pinned by
  `tests/unit/formats/test_export_validation.py::test_a_format_that_writes_has_a_schema_or_says_why_not`,
  `::test_a_format_with_a_schema_has_a_third_party_file_to_export` and
  `::test_every_real_file_re_exports_valid`. To show the guard is not vacuous, both cases were
  shown firing against a throwaway format with no schema and one with a schema but no real file.
- `source.format.loss-report` — **[PARTIAL]** (#4943, → #6800; pinned by `tests/unit/formats/test_pagexml_round_trip.py::TestTheLossesAreDeclaredNotDiscovered::test_several_readings_survive_but_WHICH_ONE_COUNTS_is_reported_lost`) every export states what it could not carry.
  **Measured 2026-11-20 on a library page (see "Measured on a library" below): five things leave
  no trace in the report.** ALTO drops every outline (`formats/alto.py::write` writes
  `HPOS`/`VPOS`/`WIDTH`/`HEIGHT` and never a `Shape`) and every editorial fact; PAGE XML and ALTO
  drop the names and dates that stand on a line (`RECORD_MARKS` is read only by `formats/tei.py`);
  and no writer is handed the segment's own type (`Segment.kind_raw`) or any confidence
  (`page_export.py::page_from_library` copies neither onto `PageSegment`), so none can say it lost
  them. The format-to-format round-trip tests pass because the reader fills the same hole the
  writer left (an ALTO box read back becomes a four-point polygon); only a library page shows it.
  **The round trip subtracts exactly what the loss report names** (ruled 2026-09-26). That makes
  honesty the acceptance criterion rather than completeness, which is the only way this work is ever
  finishable — no format carries everything. A writer that drops something silently fails its round
  trip; a writer that drops something and says so passes. So every future loss is a test change
  somebody has to write down, rather than a silent regression: **a loss discovered later is a bug, a
  loss declared in advance is a specification.**
  Built: the report is a record, not a log line. `LossReport`
  (`fichero-server/src/fichero_server/formats/harness.py`) holds the format and a list of losses,
  each with `what` (in the model's words), `count` (so one line's language and every line's are
  different reports) and `why` (a sentence a reader can follow without knowing the format). Notes
  of the same `what` and `why` merge into one count; an export that lost nothing returns an empty
  list, not nothing. Tests: `fichero-server/tests/unit/formats/test_harness.py::TestTheLossReport`.
Round trips (export then import returns the same segments, shapes, orders and readings, less
what the loss report named), one for each format that goes both ways:
- `source.format.round-trip-pagexml` — **[OK]** (→ #4944) the PAGEXML round trip holds — **and it holds
  BECAUSE the losses are declared, which is the behaviour being met rather than a caveat on it.**
  PAGE XML cannot carry which reading counts, provenance, the cascade's `level`, or a
  project-declared script; each is named by the writer, and the round trip subtracts exactly those.
  A later reader should not conclude that PAGE XML carries everything. Pinned by
  `tests/unit/formats/test_pagexml_round_trip.py` (11 tests) and, against a file another tool wrote,
  `test_pagexml_real_file.py::TestWritingItBackDeclaresWhatItLost::test_the_losses_are_the_ones_we_declared_and_nothing_silent`.
- `source.format.round-trip-alto` — **[OK]** (#4943, #6799) the ALTO round trip holds, now that the xlink
  schema ALTO imports is vendored (#5082). Structure, nesting, words, their text, a BCP 47 language
  and boxes to a pixel of the declared page; script, direction and alternative readings are named by
  the writer and subtracted, because ALTO carries geometry and text and little else. Pinned by
  `tests/unit/formats/test_alto.py::TestTheAltoRoundTrip` (5 tests). Outlines held since #6799
  (measured 2026-11-20, before it: a Kraken line whose outline has a median of 71 points came back as
  a 4-point box, with nothing named); see `source.format.alto-out-outlines`.
- `source.format.round-trip-tei` — **[OK]** (#4945) the TEI round trip holds.
  Was `[GAP]` until 2026-11-30. Built: `fichero-server/src/fichero_server/formats/tei.py` registers
  `tei` with `round_trips=True`; the round trip is pinned by
  `fichero-server/tests/unit/formats/test_tei.py::TestTheRoundTripHolds`, and what TEI cannot carry
  by `::TestWhatItCannotCarryIsReportedNotDropped` (see `source.format.tei-in`).
- `source.format.round-trip-hocr` — **[OK]** (→ #4944) the HOCR round trip holds, to a pixel of the
  page's own declared `bbox`, with hOCR's own properties written back rather than declared lost.
  Pinned by `tests/unit/formats/test_hocr_and_yolo.py::TestHocrRoundTrip` (3 tests: the words and
  their text, the boxes to a pixel, and hOCR's own baseline written back).
- `source.format.round-trip-yolo` — **[OK]** (→ #4944) the yolo round trip holds **for the geometry**,
  which is what the format carries; everything else is in the loss report and the round trip
  subtracts exactly that. Identity cannot survive a format with no ids, so the comparison is by
  sequence and position — the rule that already applies everywhere, made unavoidable here. Pinned by
  `test_hocr_and_yolo.py::TestYoloIsHonestAboutLosingAlmostEverything::test_the_geometry_survives_and_that_is_what_round_trips`
  and `::test_the_centre_first_conversion_is_not_off_by_half_a_box`.
- `source.format.round-trip-columnar` — **[GAP]** (#4946) the columnar round trip holds.
- `source.format.export-choices` — **[OK]** (→ #4943) an export names the pass, reading order and reading kind
  it writes, with defaults. Pinned by
  `fichero-cli/tests/test_export_page_command.py::test_export_page_calls_the_one_route_with_the_choices`
  and by the route's own `test_page_export_route.py`. (The CLI test root was outside `TEST_ROOTS`
  until 2026-09-27, so this behaviour's only evidence was in the one place the pipeline could not
  read — which is why it still read `[GAP]`.)
  Built, app half (#5162): the Inspector's Making section offers, for each pass, every format the
  engine writes for that kind of pass (As Edited: PAGE XML, ALTO, TEI, hOCR, YOLO for a text pass;
  IIIF Georeference and QGIS Points for a georeferencing pass) and As Imported…, which saves the
  pass's original file (`fichero/fichero/Models/PageExportChoice.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorMakingSection.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testExportChoicesOfferWhatTheEngineWritesPerPassAndAsImportedIsTheFile`). The order and the
  reading kind are not chosen in the app, only stated in the report; File › Export Page As still
  offers three fixed formats on macOS only (`PageExportRunner.Format` in
  `fichero/fichero/App/Menus/PageExportRunner.swift`): both are
  `source.format.export-page-as-offers-every-choice` below (#5162).
- `source.format.everywhere` — **[PARTIAL]** (→ #4943, #5162) import and export work from the app, MCP and the
  command line, with a remote engine. One engine route each way and three thin surfaces over them,
  so no surface has an import or export path of its own.
  **Out**: `GET /api/documents/{id}/export/{format}`, `fichero export page`
  (`fichero-cli/tests/test_export_page_command.py`), `fichero_page_export`
  (no test today: see the note of 2026-11-30 at the end of this line).
  **In**: `POST /api/documents/{doc_id}/import`
  (`test_import_into_library.py::TestTheImportRoute`), `fichero import-page DOC FILE`
  (`fichero-cli/tests/test_import_page_command.py`; not an `import` group, which shadowed
  `fichero import <file>`: `::test_file_import_and_page_import_both_resolve`), `fichero_page_import`
  (`test_mcp_server.py::test_page_import_posts_the_file_and_hands_back_what_landed`).
  The CLI mirrors the app's honesty rather than reporting success: the format that was
  **recognised**, a note when the file's name disagreed with its bytes, the count of shapes the
  engine repaired, and — pinned by
  `test_import_page_command.py::test_reimporting_the_same_bytes_is_an_answer_with_status_zero` —
  **status 0** for a re-import of the same bytes, because a nightly script must not break on "you
  already have this" and must still be able to tell it from a file that was refused. On MCP the loss
  report and the repair count are handed back as data, since a model told only that a file was
  written will describe it as complete.
  This entry read "**Neither on MCP, and no CLI import**" until 2026-09-27, and the first half was
  wrong when it was written: `fichero_page_export` landed in the same commit as the CLI's export
  (`6a458b251`, whose subject says "the route, the CLI and MCP"). The tag was written from what the
  spec's prose expected rather than from the MCP server, which is the error this programme keeps
  making in different costumes.
  Was `[OK]` until 2026-11-30. Built: the export route, the CLI's two commands and both MCP tools
  (`fichero_page_export` is a route-table entry and `fichero_page_import` a function in
  `fichero-mcp/src/fichero_mcp/server.py`). Not built: a test for the MCP export. The test named
  above, `test_page_export_builds_the_route_and_returns_the_choices_and_losses`, is no longer in
  `fichero-mcp/tests/test_mcp_server.py` (`git grep fichero_page_export` finds no test), so
  nothing pins that the MCP answer carries the choices and the losses. Not built, app half: page
  export from the File menu on iOS, and an import report for a drop on a pane or a row
  (`source.format.export-page-as-offers-every-choice`, #5162).

Measured on a library (review of 2026-11-20). Ten real page images in a scratch library: six
15th-century French manuscript pages, one early-modern Spanish notarial page and three Colombian
colonial pages, each segmented by Kraken's bundled segmenter (32 to 150 lines a page) with a
person's reading typed on five lines; the seven that have ground truth (six ALTO files with
SegmOnto zones, one Transkribus PAGE file) were also imported as a second page each. Every page
was exported as ALTO, PAGE XML and TEI and checked against the schemas as published (ALTO 4.4 XSD
from loc.gov, PAGE 2019 XSD from primaresearch.org, `tei_all.rng` from tei-c.org), then exported,
imported into a fresh page and exported again. What held: **51 of 51 exports are valid against the
published schemas** (the vendored ALTO, PAGE and xlink files are the published ones, byte for byte
bar line endings); reading order, baselines, nesting, text, `&` and `<` survive; the same page
exported twice is the same bytes; `tests/unit/formats` and `tests/unit/export` are 531 passed, 5
skipped. What did not hold is the lines below. `→ #N` names the issue that tracks the fix
(milestone export-roundtrip).
- `source.format.alto-out-outlines` — **[OK]** (#4943, #6799) an ALTO export writes a
  segment's outline as `Shape/Polygon` when it has one, on blocks, lines and strings, beside the
  box ALTO requires; a re-import reads the same points back. A four-point outline within one unit
  of its box corners is not written: the box says it. Pinned by
  `tests/unit/api/test_alto_writes_outlines_6799.py` (3 tests: a 71-point Kraken line back to half a
  pixel, 124 of the eScriptorium file's 125 outlines written, a box written as a box). Measured
  2026-11-20, before #6799: 0 `Polygon` elements in 10 exports of 1,044 Kraken lines and in 6
  re-exports of ALTO files that arrived with 124 to 148 line polygons each.
- `source.format.kind-raw-out` — **[PARTIAL]** (#4943, #6749, → #6801) a segment's own type
  (`Segment.kind_raw`: a SegmOnto zone or line type, a layout model's label, Kraken's region type)
  is written in each format's own place: ALTO as a declared `OtherTag` the element references,
  PAGE XML as `custom="structure {type:…;}"`, TEI as `@type` on the zone. A type the file itself
  stated on import keeps the file's own form. Today the type travels only inside the format it
  came in (`foreign["alto:tags"]`, `foreign["custom"]`): the six SegmOnto ALTO pages re-export to
  ALTO with their 4 to 6 zone types and 133 to 155 references each, and to PAGE XML and TEI with
  none; the Transkribus page's 48 structure types reach PAGE XML and neither ALTO nor TEI; a Kraken
  pass's region type (`text`) reaches no file. None of it is in a loss report.
  **Built:** (#6801; `tests/unit/formats/test_type_and_confidence_reach_the_writers_6801.py`) PAGE XML, ALTO and TEI write the type of a library page's segment. **Not built:** hOCR and YOLO.
- `source.format.confidence-out` — **[PARTIAL]** (#4943, → #6801) a shape's confidence and a
  reading's confidence go out where the format has a place (PAGE `Coords@conf` and
  `TextEquiv@conf`, ALTO `String@WC`, TEI `@cert`), and are a named loss where it has none. Today
  only a cut word's confidence is written (`page_export.py::CUT_FACTS`); 0 of 30 PAGE exports
  carry a `conf`.
  **Built:** (#6801; `tests/unit/formats/test_type_and_confidence_reach_the_writers_6801.py`) PAGE XML writes both; ALTO writes a reading's confidence on a word and on a line's own
  String and names the rest as lost; TEI's `@cert` is high, medium or low, not a number, so TEI names both as
  lost. **Not built:** hOCR and YOLO.
- `source.format.who-made-it-out` — **[PARTIAL]** (#4943, → #6802) a file says what made the pass and
  whether each line's reading is a person's or a machine's: ALTO `Processing` steps, PAGE
  `Metadata/Creator` and a per-line mark, TEI `respStmt` with `@resp` on the line. Today PAGE and
  TEI name the pass's maker only (`kraken:blla` on a page whose five readings a person typed), ALTO
  names nobody (0 `Processing` elements), and the count of unreviewed machine lines is the only
  per-reading fact (`fichero-machine-made-lines`).
  **Built:** (#6802; `tests/unit/core/test_who_made_it_round_trips_6802.py`) PAGE XML writes a per-line `fichero-maker` mark in `custom`, ALTO an `OtherTag` referenced from the line's `TAGREFS` plus a `Processing` step naming the producer, TEI a `<lb resp>` with a `<respStmt>` in `titleStmt`. **Not built:** ALTO has no per-line mark beyond the tag.
- `source.format.round-trip-through-a-library` — **[PARTIAL]** (#4943, #6439, → #6802) export, import into a
  fresh page, export again gives the same file but for the two ids (`fichero-source`,
  `fichero-pass`), less what the loss report named. **Holds** for geometry, order and text once the ids and the maker are set aside: 17 of 17
  pages in ALTO, 16 of 17 in PAGE XML and in TEI (the seventeenth is `source.format.reimport-adds-no-reading`). **Does
  not hold** for who made what: a person's five readings come back as five "machine-made, not
  chosen" lines, and TEI's `sourceDesc` changes from the maker to the imported file's name, so the
  second file differs from the first in every format. Ruled 2026-11-21 (the owner, #6802): an
  import restores a person's authorship persistently; until it is built the first export names
  the loss.
  **Built:** (#6802; `tests/unit/core/test_who_made_it_round_trips_6802.py`) a person's maker on a line's first reading comes back as a human reading by that name, in PAGE XML, ALTO and TEI. **Not built:** a machine's maker is not restored on import; TEI's `sourceDesc` and the ids still differ.
- `source.format.reimport-adds-no-reading` — **[PARTIAL]** (#4943, → #6803) importing a file
  Fichero exported adds no reading the file does not hold. Today a line whose reading carries
  abbreviation markup gets a plain reading derived at import (`formats/abbreviation_markup.py`),
  the export writes both, and the next import derives a third: one page of 48 segments went from 85 readings to
  122 in one round trip through PAGE XML (110 through TEI), its PAGE file from 541 to 692 lines,
  and which reading counts flipped from the marked-up one to the plain one.
  **Built:** (#6803; `tests/unit/formats/test_reimport_adds_no_reading_6803.py`) a reading the file holds that equals a line's opened text is marked as the derived one and no other is added; two round trips through PAGE XML and TEI keep the readings. **Not built:** TEI has no place for a reading's level, so the derived reading comes back from TEI as a written one; which reading counts is not compared.
- `source.format.undeclared-losses-are-declared` — **[PARTIAL]** (#4943, → #6800) until the lines
  above are built, each writer names what it drops: ALTO the outlines, the editorial facts, the
  names and dates on a line, the segment types and confidences it was not handed; PAGE XML the
  names and dates, and editorial facts other than `unclear` (this last one it already names).
  Measured 2026-11-20: a line with a `deleted` and an `unclear` fact exported to TEI as `<del>` and
  `<unclear>` (valid), to PAGE XML with the `unclear` in `custom` and the deletion named lost, and
  to ALTO with neither and no loss named. **Built:** ALTO, hOCR and YOLO name each editorial fact
  and the names and dates on a line, PAGE XML the names and dates
  (`formats/harness.py::LossReport.note_marks_not_written`; pinned by
  `tests/unit/core/test_export_names_what_it_drops_6800.py`, 5 tests); ALTO writes the outlines
  (`source.format.alto-out-outlines`). A library page exported as ALTO, PAGE XML and TEI, imported
  into a fresh page and read out again keeps its kinds, text, shapes to a pixel, editorial facts and
  names, less what the report named (`tests/unit/core/test_library_round_trip_6800.py`, 3 tests).
  **Not built:** the segment types and confidences, which no writer is handed (`PageSegment` has no
  field for them: `source.format.kind-raw-out`, `source.format.confidence-out`, → #6801); and TEI's
  names, which a TEI re-import does not make into mentions while the TEI report names no loss
  (not compared by that test).
  **Built:** (#6801) the segment types and confidences are handed to PAGE XML, ALTO and TEI; that test does not compare them.
- `source.format.export-cost` — **[PARTIAL]** (#4943, → #6804) a page's export costs time in step
  with its file, not its row count times a lookup. Measured: writing and validating take 3 to 5 ms
  a page; building the page (`page_export.py::page_from_library`) takes 130 to 900 ms, a median of
  4 ms a segment, because readings, counting and editorial facts are looked up one segment at a
  time, and each format builds the page again. A 150-line page is 0.7 s a format; a thousand such
  pages in three formats is about 35 minutes. Target: the page built once for every format asked
  for, readings and facts read for the page in one query each, under 100 ms for a 150-line page.
  The first TEI export in a process also waits 7 to 8 s for the schema to compile.
  Was measured earlier, on 2026-09-27 (the acceptance run; MacBookPro17,1, M1, macOS 27.0, engine
  from source, median of 5 runs after one discarded cold run, 1-minute load about 11): exporting the
  densest test-corpus page (4,525 segments, a reading on every word) as ALTO took 4.73 s (max
  5.04 s), about 1 ms a segment, before #6804.
  **Built:** (#6804; `fichero-server/tests/unit/core/test_page_built_once_in_few_queries_6804.py`) a page's readings, reading choices and editorial facts are read once for the page: the database reads of a 3-line and a 40-line page are equal in PAGE XML, ALTO and TEI. **Not built:** the page built once for several formats; a time measured against the 100 ms target.
- `source.format.names-in-every-tei` — **[PARTIAL]** (#5603, → #6805) every name and date the
  record holds on the page is written inline in TEI with its entity, what found it and how sure.
  Today only a mention anchored to a line is written (2 of the 21 mentions the free name-finder
  made on one page; the other 19 carry a page-text span and no segment), as
  `<persName ref="fichero:entity:…">` with no `@resp` or `@cert`, and statements are not written
  at all.
  **Built:** (#6805; `fichero-server/tests/unit/core/test_export_reads_the_record.py::test_tei_names_say_how_sure_and_what_made_them`) a name written inline carries `@cert` (high, medium or low from the mention's confidence) and `@resp` naming a `<respStmt>` for the person or the provider and model that found it. **Not built:** the mentions with no line (19 of 21 on that page); statements in TEI; `@resp` on a date.

Open questions from the review of 2026-11-20:
1. May an import restore a person's authorship of a reading when the file is one Fichero wrote
   (it carries `fichero-source` and `fichero-pass`)? The rule that a file never claims a person's
   judgement says no; an identical round trip says yes. A middle course: restore it only when the
   library already holds that reading by that person, and say "claimed by the file" otherwise.
   **Ruled 2026-11-21 (the owner, #6802):** an import restores a person's authorship persistently
   (`source.format.round-trip-through-a-library`).
2. SegmOnto in PAGE XML: `custom="structure {type:…;}"` (what eScriptorium and Transkribus
   read) alone, or also `TextRegion@type` where PAGE's own list has a match?

Each format (one import and one export behaviour each)
- `source.format.pagexml-in` · `source.format.pagexml-out` — **[OK]** (→ #4944). `pagexml-in` is pinned by
  `test_pagexml_real_file.py::TestReadingARealFile` (13 tests) against **OCR-D ground truth**, not a
  file we wrote: a lookalike would test our idea of the format. Reading 2013 and 2019 namespaces,
  writing 2019 (the choice is empirical — see the note at the writer).
  Built 2026-09-27 (found by the acceptance run of that date): a page export through a library
  writes each line inside the region it was imported in and invents no region for a line that had
  one (`fichero-server/tests/unit/api/test_library_keeps_what_the_file_said.py::test_a_page_export_invents_no_region_for_a_line_that_had_one`),
  and it writes the page in the order its text is read in
  (`fichero-server/tests/unit/api/test_page_text_follows_the_file.py::test_the_export_writes_the_page_in_the_same_order`;
  the order itself is `source.order.named-multiple` in `segments-and-geometry.md`).
- `source.format.alto-in` — **[OK]** (→ #4944), pinned by `test_alto.py::TestReadingARealAltoFile` against a
  real file from the ALTO project's own corpus, in the **v2** namespace with `MeasurementUnit`
  `mm10`. Normalised coordinates are unit-free (the page declares its size in the same unit); a
  non-pixel page reports **no** pixel grid rather than a wrong one, and an unknown unit is refused
  rather than assumed.
  Built 2026-09-27 (found by the acceptance run of that date: 0 of 647 baselines had survived): a
  `TextLine`'s `BASELINE` (the space form and the comma form) is kept and written back on export,
  and a block's or line's `TAGREFS` type is kept as its `kind_raw`
  (`fichero-server/tests/unit/api/test_library_keeps_what_the_file_said.py::test_alto_baselines_survive_the_library_and_its_export`,
  `::test_block_and_line_types_are_kept_as_the_files_own_names`).
- `source.format.alto-out` — **[PARTIAL]** (#4943, #6799, → #6800, → #6801, → #6802): the writer emits and validates against **ALTO 4.4**,
  the latest release (ruled 2026-09-27), declaring it (`SCHEMAVERSION` and the schema file, since
  4.x shares one namespace), and names what it cannot carry. (Measured 2026-11-20: valid against
  the published 4.4 schema on all 17 library pages; it did not write outlines, `Processing`, or
  tags for a type the file did not bring, and did not name outlines, editorial facts or names as
  lost. Since #6799 and #6800 it writes outlines and names the editorial facts and names it drops:
  `source.format.alto-out-outlines`, `source.format.undeclared-losses-are-declared`. `Processing`
  and the types are still missing: `source.format.who-made-it-out`, `source.format.kind-raw-out`.) `Page@LANG`, which 4.4 added, is
  written when it is a BCP 47 tag and is no longer a loss
  (`test_alto.py::TestARealHebrewExportStatesItsLanguageWhereAltoDoesNotAllowIt::test_the_page_language_is_written_back_in_4_4_and_is_no_longer_a_loss`).
  An **untranscribed** word or line is written `CONTENT=""` and not left without `String`. The schema
  requires a `String` in every `TextLine` and a `CONTENT` on every `String`, and allows it to be
  empty. A segmented page nobody has read yet is the ordinary case, and omitting the attribute refused
  15 of 239 real pages (`test_alto.py::TestAnUntranscribedPageExportsValid::test_untranscribed_words_and_lines_export_valid`,
  `::TestAnUntranscribedPageExportsValid::test_an_empty_content_comes_back_as_no_reading_not_an_empty_one`). It also invents the `TextBlock` and `TextLine` a bare `String` needs
  (→ #5084) — **marked `fichero-implicit-` and dropped again on re-import**, so a scholar who exports
  and re-imports gets their word back rather than a block nobody drew. Pinned by
  `test_alto.py::TestTheImplicitParentIsWrittenAndMarked` (5 tests, including that a real page with
  proper parents invents nothing).
  **Built:** (#6802; `tests/unit/core/test_who_made_it_round_trips_6802.py`) `Processing/processingSoftware` is written, naming the producer. **Not built:** the segment types (`source.format.kind-raw-out`).
- `source.format.tei-in` · `source.format.tei-out` — **[OK]** (→ #4945), pinned by
  `tests/unit/formats/test_tei.py::TestTheRoundTripHolds` — granularity and nesting, language,
  script and direction both ways, right-to-left text byte for byte, shapes and baselines to the
  pixel, the reading order as a sequence, and words as segments inside their line. **Residue:** no
  real third-party TEI file is vendored (the one found was CC BY-NC-SA, which cannot go into this
  repository's history), so TEI is the one format whose reader is tested only against our own
  output — the weakness a real file exposed three times in PAGE XML.
- `source.format.tei-kept-header-parsed-safely` — **[OK]** (#6806, 2026-11-27 audit) the `<teiHeader>` a TEI page was read with
  and is written back with is parsed by the one `safe_parser` (no entities, no DTD, no network): a stored header that
  declares an entity is reported as not written, never expanded and never a crash. *Test:*
  `tests/unit/formats/test_tei.py::TestDialectsAHandWrittenFileStandsInFor::test_a_stored_header_with_an_external_entity_does_not_read_the_file`.
- `source.format.mei-in` · `source.format.mei-out` **[GAP]** (#4945)
- `source.format.w3c-in` · `source.format.w3c-out` **[GAP]** (#4946)
- `source.format.hocr-in` · `source.format.hocr-out` — **[OK]** (→ #4944), pinned by
  `tests/unit/formats/test_hocr_and_yolo.py::TestReadingHocr` and `::TestHocrRoundTrip`.
  **hOCR is the honest `schema=None` case**: HTML with an agreed microformat, so there is nothing to
  validate against — a different fact from a schema missing off an install, which raises. It is read
  with an **HTML** parser, not the XML one (real engine output has unclosed `<meta>` tags; our own
  writer's output proved it). `x_wconf`, `x_size` and the baseline POLYNOMIAL are kept verbatim and
  written back, rather than converted into points that would claim a precision the file lacks.
  **Residue**: the fixture is ours, not a real engine's — `tesseract` is not installed here and the
  Apache-2.0 third-party corpus has no bounding boxes (see `fixtures/PROVENANCE.md`).
- `source.format.foreign-package-in` · `source.format.foreign-package-out` — **[GAP]** (#4946) a Transkribus or
  eScriptorium project as a whole.
- `source.format.yolo-in` · `source.format.yolo-out` — **[OK]** (→ #4944), pinned by
  `test_hocr_and_yolo.py::TestYoloIsHonestAboutLosingAlmostEverything`. Five numbers a line, so
  **YOLO is the loss report's hardest case and its best evidence**: no text, no language, no order,
  no nesting, no identity, and the writer names every one of those. A format that carries four
  numbers per box SHOULD produce a long report, and a short one would mean the writer was not
  looking. The centre-first conversion (YOLO stores a box's centre, the model its top-left corner)
  is pinned on its own, because it is the half-a-box error a naive reader makes. A malformed line is
  **refused, never skipped** — a training set with silently dropped boxes teaches a model to miss
  exactly those.
  Built 2026-09-27 (found by the acceptance run of that date: a drop-capital zone was stored as
  kind `word` with no class name): a one-file label upload sends the dataset's class names with it
  and each segment keeps its class name as `kind_raw`; class names are never taken from a file the
  caller did not send
  (`fichero-server/tests/unit/api/test_library_keeps_what_the_file_said.py::test_a_one_file_yolo_upload_uses_the_datasets_class_names`,
  `::test_an_upload_never_takes_class_names_from_a_file_it_did_not_send`).
- `source.format.kraken-in` · `source.format.kraken-out` **[PARTIAL]** (#4946)
  Was `[GAP]` until 2026-11-30. Built, out: a Kraken training set is written as PAGE XML beside
  each page's photograph, the form `ketos train -f page` reads
  (`fichero-server/src/fichero_server/training/kraken_set.py`, `export_training_set`). Tests:
  `fichero-server/tests/unit/training/test_kraken_training_set.py::test_each_page_is_page_xml_beside_its_photograph`.
  Not built: the ALTO form, line picture plus text in Kraken's own layout, the compiled Arrow file,
  and reading any of them in (`kraken-in`); none of it is a format in the registry.
- `source.format.columnar-in` · `source.format.columnar-out` **[GAP]** (#4946)
- `source.format.geo-in` · `source.format.geo-out` **[PARTIAL]** (#4946, → #5125, #5126) umbrellas for the geographic
  formats; each is specified and tracked in `maps-and-georeference.md`'s Formats behaviours.
- `source.format.table-in` · `source.format.table-out` — **[GAP]** (#4946) a table segment as CSV or a
  spreadsheet, each cell carrying a reference to its segment.
- `source.format.svg-out` — **[GAP]** (#4946) the page as SVG, text in its direction and along its baseline,
  with descriptions.
- `source.format.pdf-out` — **[GAP]** (#4946) a searchable PDF with text in place and descriptions as alt text.

Training
- `source.train.set-from-selection` — **[PARTIAL]** (#4947) a training set is made from chosen sources, pass, kinds
  and readings.
  Was `[GAP]` until 2026-11-30. Built: `build_training_set` in
  `fichero-server/src/fichero_server/training/kraken_set.py` makes a set from the pages in a chosen
  scope (folders reach the pages in their subfolders), from the newest pass read by a named teacher
  (a model id, or `person` for the lines a person corrected), with named pages held out. Tests:
  `fichero-server/tests/unit/training/test_kraken_training_set.py::test_each_page_is_page_xml_beside_its_photograph`,
  `fichero-server/tests/unit/training/test_training_scope_5710.py::test_a_folder_in_scope_reaches_the_pages_in_its_subfolders`.
  A region set for a layout detector is made from the regions a person drew
  (`fichero-server/src/fichero_server/training/yolo_set.py`;
  `fichero-server/tests/unit/training/test_yolo_regions_training.py`). Not built: choosing a pass
  by name, the kinds, or the kind of reading (the set always writes lines, as written).
- `source.train.line-pictures` — **[PARTIAL]** (#4947) line pictures are cut to the polygon and straightened on the
  baseline.
  Was `[GAP]` until 2026-11-30. Built: `crop_line` in `fichero-server/src/fichero_server/llm/line_cut.py`
  cuts a line to its polygon (what lies outside is painted the paper's colour) and turns it upright by
  the line's recorded orientation; `fichero-server/src/fichero_server/training/line_pairs.py` writes
  one such picture per line of a training set. Tests:
  `fichero-server/tests/unit/training/test_line_pairs.py::test_the_picture_is_the_cut_the_teacher_read`.
  Not built: straightening on the baseline (a curved line stays curved).
  Not yet: cutting in bulk for a training set is to run as throttled background work through the one
  cropper, `fichero-server/src/fichero_server/media/segment_pictures.py` (`segment_picture`,
  `source.segment.picture-by-shape`), which today is called by the picture route and by
  `fichero-server/src/fichero_server/workflows/tools/sources.py`; no training export calls it.
  A hand-corrected page's words and characters, and how their cuts reach ALTO, PAGE and the training set,
  are `../ui/segment-editor.md` (`segment-editor.export-carries-every-edit`, `segment-editor.corrections-train`).
- `source.train.human-checked-by-default` — **[PARTIAL]** (#4947) only human-checked readings are included by
  default; including others is deliberate and is recorded row by row in the set.
  Was `[GAP]` until 2026-11-30. Built: a set whose teacher is `person` holds only the lines a person
  corrected, and a set read by a model counts in its manifest how many lines a model read and how
  many a person checked (`fichero-server/src/fichero_server/training/kraken_set.py`). Tests:
  `fichero-server/tests/unit/training/test_train_on_the_persons_corrections_5700.py::test_the_set_holds_only_the_lines_a_person_corrected`,
  `fichero-server/tests/unit/training/test_kraken_training_set.py::test_the_manifest_crosses_no_path_and_says_who_read_the_lines`.
  Not built: `person` as the default (the training routes require a teacher to be named), and the
  record row by row (the manifest counts lines for the whole set).
- `source.train.ground-truth` — **[PARTIAL]** (#4947) a fully corrected page can be marked as ground truth.
  Was `[GAP]` until 2026-11-30. Built: the audited, undoable `segment.pass_ground_truth` action marks
  a page's pass (`fichero-server/src/fichero_server/api/routes/document/segments.py`). Tests:
  `fichero-server/tests/unit/recipes/test_import_ground_truth.py::test_marking_afterwards_is_audited_and_undo_unmarks`.
  Not built: a control in the app. The mark, its grains and its sidebar are specified in
  `ground-truth.md` (`truth.mark.on-a-page`), which has the build step.
- `source.train.measured` — **[PARTIAL]** (#4947) a model's pass can be scored against ground truth by page and by
  hand, and the score is kept with the date, model and training set.
  Was `[GAP]` until 2026-11-30. Built: the evaluation job reads the held-out pages with each model,
  scores each page against the pass a person made or marked ground truth, and keeps every evaluation
  on the model's card, beside the training set the card names
  (`fichero-server/src/fichero_server/training/evaluation.py`). Tests:
  `fichero-server/tests/unit/training/test_evaluation_job.py::test_scores_land_on_the_model_and_are_read_back`,
  `fichero-server/tests/unit/recipes/test_import_ground_truth.py::test_the_evaluation_takes_the_marked_pass_as_its_reference`.
  Not built: a score by hand.
- `source.train.model-lineage` — **[PARTIAL]** (#4947) a pass made by a fine-tuned model names that model, and the
  model names the training set it came from.
  Was `[GAP]` until 2026-11-30. Built: a trained reader lands with a card naming its base, its
  teacher, its training set's counts, its held-out pages and its job
  (`fichero-server/src/fichero_server/training/landing.py`). Tests:
  `fichero-server/tests/unit/training/test_trained_reader_lands.py::test_a_landed_reader_can_be_used_by_name_and_says_where_it_came_from`.
  Not built: a test that a pass made by a trained reader names it.
- `source.train.split-by-manuscript` — **[GAP]** (#4947) training, validation and test are split by manuscript.
  Not yet: the only split is by page. A page is held out of training when the caller names it or
  when the project's one-in-ten draw falls on it (`fichero-server/src/fichero_server/training/held_out.py`),
  so a test page can be in a hand the model has seen.
- `source.train.self-describing` — **[GAP]** (#4947) a training set carries a description in HTR-United's terms.
- `source.train.rows-keep-context` — **[GAP]** (#4947) each row keeps hand, script, period, source, guideline
  and level.
- `source.train.sign-pictures` — **[GAP]** (#4947) pictures of characters and declared signs can be exported as
  a labelled set.
- `source.train.output-is-pass` — **[PARTIAL]** (#4947) a fine-tuned model's output arrives as a new pass and new
  readings.
  Was `[GAP]` until 2026-11-30. Built: a landed reader resolves by name like a downloaded one, so a
  transcription run that names it writes a pass as any reader's run does
  (`fichero-server/src/fichero_server/training/landing.py`;
  `fichero-server/tests/unit/training/test_trained_reader_lands.py::test_a_landed_reader_can_be_used_by_name_and_says_where_it_came_from`).
  Not built: a test of the pass and readings such a run writes.
- `source.train.projection-only` — **[PARTIAL]** (#4947) a training set is made on demand and is never the record.
  Was `[GAP]` until 2026-11-30. Built in `fichero-server/src/fichero_server/training/kraken_set.py`
  (`build_training_set` reads the library and writes files under a directory the caller names, or
  only counts when given none); no test pins that the library is unchanged by it.

## Build order

The steps cover every behaviour above that is not `[OK]`, and the two lines of "Triaged from the
backlog" below. A paired line (`…-in` · `…-out`) is named by both ids.

### Stage 1 — An export says what it lost and who made it

#### Step 1.1 — Every writer names what it drops, and hOCR and YOLO say what became of a type and a confidence (#4943)
- Behaviours: `source.format.loss-report`, `source.format.undeclared-losses-are-declared`, `source.format.kind-raw-out`, `source.format.confidence-out`
- Tests: fichero-server/tests/unit/core/test_export_names_what_it_drops_6800.py (extended), fichero-server/tests/unit/formats/test_type_and_confidence_reach_the_writers_6801.py (extended)
- Size: M

#### Step 1.2 — A file says who made each line, an import gives a machine's maker back, and ALTO writes the types
- Behaviours: `source.format.who-made-it-out`, `source.format.round-trip-through-a-library`, `source.format.alto-out`
- Tests: fichero-server/tests/unit/core/test_who_made_it_round_trips_6802.py (extended), fichero-server/tests/unit/formats/test_alto.py (extended)
- Depends on: 1.1
- Size: M

#### Step 1.3 — A re-import through TEI adds no reading and keeps which reading counts (#6803)
- Behaviours: `source.format.reimport-adds-no-reading`
- Tests: fichero-server/tests/unit/formats/test_reimport_adds_no_reading_6803.py (extended)
- Depends on: 1.2
- Size: S

#### Step 1.4 — Every name, date and statement of the page is in its TEI (#6805)
- Behaviours: `source.format.names-in-every-tei`
- Tests: fichero-server/tests/unit/core/test_export_reads_the_record.py (extended)
- Size: M

#### Step 1.5 — A page is built once for every format asked for, inside the time target (#6804)
- Behaviours: `source.format.export-cost`
- Tests: fichero-server/tests/unit/core/test_page_built_once_in_few_queries_6804.py (extended)
- Size: S

### Stage 2 — Import and the surfaces

#### Step 2.1 — Words-only hOCR and PAGE files give their lines a reading, and a right-to-left page's text reads in order (#5433)
- Behaviours: `source.reading.line-from-its-words`
- Tests: fichero-server/tests/unit/formats/test_a_line_reads_from_its_words.py (extended)
- Size: S

#### Step 2.2 — A zip or a METS package imports as the folder does, and the app shows the names that paired with nothing (#5132)
- Behaviours: `source.format.package-folder`, `source.format.foreign-package-in`
- Tests: fichero-server/tests/unit/importers/test_folder_of_images_and_layout.py (extended), fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift (extended)
- Size: M

#### Step 2.3 — The MCP page export is pinned, and File › Export Page As offers every format and choice, on iOS too (#5162)
- Behaviours: `source.format.everywhere`, `source.format.export-page-as-offers-every-choice`
- Tests: fichero-mcp/tests/test_mcp_server.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Size: M

#### Step 2.4 — A test pins Show Original for a pass made from a kept file (#5149)
- Behaviours: `source.format.import-keeps-its-file`
- Tests: fichero-server/tests/unit/api/test_import_keeps_its_original.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Size: S

### Stage 3 — The one stream carries segments

#### Step 3.1 — The exporter's record stream carries segments, and restricted material is filtered there once (#4943)
- Behaviours: `source.format.reuses-the-one-stream`, `source.format.rights-filtered-once`
- Tests: fichero-server/tests/unit/core/test_export_service.py (extended)
- Size: M

#### Step 3.2 — W3C annotations and IIIF bring segments in and take them out (#4946)
- Behaviours: `source.format.w3c-in`, `source.format.w3c-out`
- Tests: fichero-server/tests/unit/importers/test_iiif_import.py (extended), fichero-server/tests/unit/core/test_export_service.py (extended)
- Depends on: 3.1
- Size: M

#### Step 3.3 — The columnar dataset, one row per segment, in, out and round trip (#4946)
- Behaviours: `source.format.columnar-in`, `source.format.columnar-out`, `source.format.round-trip-columnar`
- Tests: fichero-server/tests/unit/core/test_export_service.py (extended), fichero-server/tests/unit/formats/ (to write: test_columnar_round_trip)
- Depends on: 3.1
- Size: M

#### Step 3.4 — A table segment as CSV or a spreadsheet, each cell pointing back at its segment (#4946)
- Behaviours: `source.format.table-in`, `source.format.table-out`
- Tests: fichero-server/tests/unit/formats/ (to write: test_table_csv)
- Depends on: 3.1
- Size: M

### Stage 4 — More formats on the harness

#### Step 4.1 — A whole project goes out as a package of images and PAGE XML, with an optional METS file (#4946)
- Behaviours: `source.format.foreign-package-out`
- Tests: fichero-server/tests/unit/formats/ (to write: test_package_out)
- Depends on: 2.2
- Size: M

#### Step 4.2 — MEI music zones in and out (#4945)
- Behaviours: `source.format.mei-in`, `source.format.mei-out`
- Tests: fichero-server/tests/unit/formats/ (to write: test_mei)
- Size: M

#### Step 4.3 — Kraken's own data: the ALTO form, line picture plus text and the Arrow file, in and out (#4946)
- Behaviours: `source.format.kraken-in`, `source.format.kraken-out`
- Tests: fichero-server/tests/unit/training/test_kraken_training_set.py (extended), fichero-server/tests/unit/formats/ (to write: test_kraken_data)
- Size: M

#### Step 4.4 — The geographic formats still owed, as `maps-and-georeference.md` lists them (#4946)
- Behaviours: `source.format.geo-in`, `source.format.geo-out`
- Tests: fichero-server/tests/unit/formats/test_iiif_georef.py (extended)
- Size: M

#### Step 4.5 — The page as SVG made from its geometry (#4946)
- Behaviours: `source.format.svg-out`
- Tests: fichero-server/tests/unit/formats/ (to write: test_svg_out)
- Size: M

#### Step 4.6 — A searchable PDF with the text in place (#4946)
- Behaviours: `source.format.pdf-out`
- Tests: fichero-server/tests/unit/formats/ (to write: test_pdf_out)
- Size: M

### Stage 5 — Training sets

#### Step 5.1 — A set from a chosen pass, kinds and readings, a person's readings unless asked otherwise (#4947)
- Behaviours: `source.train.set-from-selection`, `source.train.human-checked-by-default`, `source.train.projection-only`
- Tests: fichero-server/tests/unit/training/test_kraken_training_set.py (extended), fichero-server/tests/unit/training/test_train_on_the_persons_corrections_5700.py (extended)
- Size: M

#### Step 5.2 — Each row keeps its context, the set describes itself in HTR-United's terms, and the split is by manuscript (#4947)
- Behaviours: `source.train.rows-keep-context`, `source.train.self-describing`, `source.train.split-by-manuscript`
- Tests: fichero-server/tests/unit/training/test_kraken_training_set.py (extended), fichero-server/tests/unit/training/test_held_out_one_in_ten.py (extended)
- Depends on: 5.1
- Size: M

#### Step 5.3 — Line pictures straightened on the baseline, and sign pictures as a labelled set (#4947)
- Behaviours: `source.train.line-pictures`, `source.train.sign-pictures`
- Tests: fichero-server/tests/unit/training/test_line_pairs.py (extended), fichero-server/tests/unit/training/ (to write: test_sign_picture_set)
- Size: M

#### Step 5.4 — A page is marked ground truth from the app, and a score is kept by hand as well as by page (#4947)
- Behaviours: `source.train.ground-truth`, `source.train.measured`
- Tests: fichero-server/tests/unit/recipes/test_import_ground_truth.py (extended), fichero-server/tests/unit/training/test_evaluation_job.py (extended)
- Size: M

#### Step 5.5 — A trained reader's run is a pass that names the reader (#4947)
- Behaviours: `source.train.model-lineage`, `source.train.output-is-pass`
- Tests: fichero-server/tests/unit/training/test_trained_reader_lands.py (extended)
- Size: S

### Stage 6 — The test corpus

#### Step 6.1 — Samples for the scripts, layouts and scale the corpus lacks (#5248)
- Behaviours: `source.format.corpus-fills-the-missing-shapes`
- Tests: fichero-server/tests/unit/formats/test_real_corpus.py (extended)
- Size: M

## Test matrix

To be filled at approval. Each format needs a real sample file from the field as a fixture,
and its schema for validation.

## Open questions

Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`.

## History

- **2026-11-30:** `build-notes-formats-harness.md` (the harness and PAGE XML first, #4943, #4944)
  and the standards and training-data parts of `source-survey.md` (survey of 2026-09-19) were
  folded into this spec and removed. The notes' three open questions were answered before the
  fold: write PAGE XML 2019-07-15 and read both (`source.format.pagexml-in`); an import does not
  become the working pass (`source.format.import-is-pass`); an export that does not validate
  writes no file (`source.format.export-validated`).
- **2026-11-30:** the acceptance run of 2026-09-27 (real test-corpus pages imported into an
  acceptance library, read back, exported and timed) was folded in and its file removed. Its
  import and export defects are `Built 2026-09-27` notes on `source.format.package-folder`,
  `source.format.alto-in`, `source.format.pagexml-in`, `source.format.yolo-in` and
  `source.format.keeps-unrecognised`; its export timing is on `source.format.export-cost`. Its
  order and direction findings are in `segments-and-geometry.md` (`source.order.named-multiple`),
  `languages-scripts-signs.md` (`source.dir.per-segment`, `source.dir.reader-lays-out`) and
  `segment-editor.md` (`source.textedit.every-direction`).
- **2026-11-30:** the UX-wiring audit of 2026-09-27 (where the app reaches what the engine does)
  was folded into the owner specs and removed. Held here: the app's export choices in the
  Inspector's Making section, as a `Built, app half` note on `source.format.export-choices`; what
  File › Export Page As still lacks is `source.format.export-page-as-offers-every-choice`.

## Triaged from the backlog (2026-10-04)
- `source.format.export-page-as-offers-every-choice` **[GAP]** (#5162): File > Export Page As lists every format the engine writes, lets the person choose the pass, reading order and reading kind, and works on iOS as on the Mac. (Inspector > Making's Export landed in 08e6dc8b8; file extensions in bb1d5b5d7.)
- `source.format.corpus-fills-the-missing-shapes` **[GAP]** (#5248): the test corpus has a 10-20 page sample, with a README row naming source and licence, for Cyrillic (Digital Peter), Catalan and Latin (AMSMB), Portuguese and Latin (iForal), Arabic in four hands (BADAM), dense commentary layout, SegmOnto ALTO (HTRomance) and a ~600-page local-only scale set; only non-NC files are vendored, and each download waits for the maintainer's OK.
