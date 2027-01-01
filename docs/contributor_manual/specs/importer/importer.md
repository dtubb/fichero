# Importer

> Milestone: importer
> Manual: docs/contributor_manual/guide/09-ingest.md

**Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on the owner's delegation**

Tier 1 in the retired build order. This is the one spec for getting files into a
project: a dropped file, a set of files, a folder, a spreadsheet, and what the engine does to each page once it
has landed (thumbnail and text; the embedding and the draft entities are in the audit of `importer.nothing-automatic-audit`), how an import survives a quit, and how a linked
original is found again. Capture and clipping (camera, share sheet, a page by its address) is its own feature
with its own milestone and spec, `docs/contributor_manual/specs/importer/capture-and-clip.md`.

Review of 2026-12-06: kept and shrunk. The subject is live and tier 1, so the spec stays; the history that had
grown around it (standing rulings, measured narratives, the legacy milestone fold, the issue map, the triage
lists and the answered owner questions) is cut, because each is now either a behaviour below, a closed issue,
or an answer in the retired questions list. Every behaviour was checked against the code
on that date.

## Intent (the design)

A person drops a folder of scans on a project and gets, at once, a folder in the sidebar that fills in. Each
file becomes a page exactly once. The original is copied, moved or linked, as the person chose. Text that the
file already carries is taken; a thumbnail follows in the background without slowing the machine. Any other job
the engine starts by itself is a step of the chosen recipe or is listed, with its verdict, in the audit table below
(the search embedding stays automatic at import: Decisions, 2026-12-27). Nothing fails silently: a file that cannot be read says why, on the page and in Activity. A quit in
the middle loses nothing and is offered again at the next open. A linked original that has moved is found
again, or the page says in words that it is missing.

There is one way through the engine for each job, whoever asks:

| Job | The one path | Action |
| --- | --- | --- |
| one file | `import_file_impl` in `fichero-server/src/fichero_server/api/routes/ingest/core.py` | `import.file` |
| a set of files (pairs a layout file with its image) | `import_file_set`, same file | `import.files` |
| a folder | `import_folder_impl`, same file | `import.folder` |
| a spreadsheet of records | the xlsx route, same folder | `import.xlsx` |

A client on the same machine hands the engine paths, in every mode. A client on another machine uploads bytes;
the upload route stages them and calls the same set importer. No step in this spec adds a second path for a
job that has one; a step that needs a new way in adds a thin entry that calls the path above.

## Prior art / best practices

- Finder and Photos: a drop shows its destination at once and fills in; a re-drop does not duplicate.
- rsync: a file whose path, size and date are unchanged is skipped without being read. The importer makes the
  same trade for a re-drop (`importer.resumable-redrop-skips-without-reading`).
- Lightroom and DEVONthink: linked originals carry a bookmark, and one "locate folder" relinks everything
  under it.
- Earlier documents this spec replaces (kept for history, not to be worked from):
  `agent-work/design/legacy-10-import-review.md`,
  `agent-work/proposals/2026-05-30-milestone-audit-importers.md`,
  `agent-work/proposals/2026-05-31-reality-check-importers.md`,
  `agent-work/proposals/maps-import-survey-2026-05-15.md`.

## Behaviors

### One path for each job

Found on 2026-12-06: the same job is done by more than one body of code. Each is broken until one is kept and
the other deleted; that is built and closed (Steps 1.1 to 1.5 of the earlier stage plan, listed under Build order).

- `importer.one-path.one-file-import-body` — **[OK]** (#7240) one body imports one file: `import_file_impl`
  (action `import.file`, `fichero-server/src/fichero_server/api/routes/ingest/core.py`). The upload action
  `import.upload_file` (`fichero-server/src/fichero_server/api/routes/document/documents.py`) and the research
  browser's save (`fichero-server/src/fichero_server/api/routes/research/tools.py`) both call it. The upload action
  saves the bytes and calls it in copy mode under the file's own name; the research save calls it;
  `import_uploaded_file_impl` is deleted. Who may import does not change (manager ruling 2026-12-06): the body is one function, and
  each door keeps its own gate. `import.file` stays owner-only because it reads a path on the engine's disk (#6325);
  `import.upload_file` and the research save carry their own bytes, so they keep today's check (write access to
  the library) and call the shared body, not the `import.file` action.
  Tests: `fichero-server/tests/unit/importers/test_upload_provenance.py`,
  `fichero-server/tests/unit/models/test_research_fetch_save_failure_loud.py`. Why: a rule added to one body (the
  import-root check, the audit row, the folder announcement) is otherwise missing from the other.
- `importer.one-path.one-set-importer` — **[OK]** (#7241) one body imports a set of files and pairs each
  layout file with its image. `import_file_set` (by path; also what the synced folder uses) is that body. The
  upload route (`POST /api/documents/import-batch`) stages its files, same-named ones kept apart, and calls it
  with the staged files and the count of uploads that share each image's name; `import_dropped_set` is deleted.
  Tests: `fichero-server/tests/unit/importers/test_same_named_uploads_import.py`,
  `fichero-server/tests/unit/api/test_dropped_files_pair_like_a_folder.py`,
  `fichero-server/tests/unit/importers/test_loose_files_dropped_together_pair.py` (its real Ajami set is found by original name under `FICHERO_TEST_CORPUS`, #9504).
  *Built:* an uploaded file that is empty or over the upload limit is named in the answer's `failed` with its
  reason and the rest of the set is imported (#5220); a request with no file left is refused, 422 or 413.
- `importer.one-path.local-client-sends-paths` — **[OK]** (#5220) the Mac client sends paths in every mode and
  uses the set route for files and the folder route for folders. `importFiles` in
  `fichero/fichero/Services/ImportService.swift` sends two or more loose files as one `POST /api/ingest/files`
  request in copy, link or move mode (`makeSetIngestBody`), and one file through `POST /api/ingest/file`; the
  multipart upload of one file (`uploadFileContents`) is deleted. The one-file upload route
  `POST /api/documents/import` is deleted; the batch upload route (`POST /api/documents/import-batch`) takes one
  file or many and is for clients on another machine, including the command line.
  Tests: `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`,
  `fichero-server/tests/unit/importers/test_upload_provenance.py`
  (`test_the_one_file_upload_route_is_gone_from_the_contract`).
- `importer.copy-mode-drop-pairs-layout-with-image` — **[OK]** (#5220) a layout file (ALTO, PAGE, hOCR)
  dropped with its image becomes that page's layout in every mode, whatever the case of the names. The pairing
  plan is by path and by upload, case ignored
  (`fichero-server/tests/unit/importers/test_pairing_ignores_case.py`,
  `fichero-server/tests/unit/importers/test_loose_files_dropped_together_pair.py`,
  `fichero-server/tests/unit/api/test_dropped_files_pair_like_a_folder.py`), and the Mac client's copy-mode drop
  sends its files as one by-path set request
  (`fichero/Tests/Unit/general/Services/ImportServiceTests.swift`, `copyModeDropSendsOneByPathSetRequest`).
- `importer.dead-fe-surface-cleanup` — **[OK]** (#3288) the Mac client has one import service and one mode
  type. `IngestMode` is declared once (`fichero/fichero/Services/ImportServiceTypes.swift`); `Document.ingestMode`
  reads the engine's lower-case metadata through it. `DocumentService` has no `ingestFolder`; the AppleScript
  import command calls `ImportService.importFiles` and refuses a mode other than link, copy or move
  (`fichero/Tests/Unit/general/Services/ImportServiceTests.swift`, `oneIngestModeAndNoSecondFolderIngest`;
  `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift`, `importRefusesAnUnknownMode`).
- `importer.language-detection-says-not-reliable` — **[OK]** (#7242) one detector answers what language a
  text is in, and says when it cannot tell. *Built:* `detect_language` in
  `fichero-server/src/fichero_server/llm/multilingual.py` is the only one; it tells a script by its character
  range and Latin-script prose by function words (English or Spanish), and otherwise answers `und` with
  `is_reliable` False. `fichero-server/src/fichero_server/llm/lang_detect.py` keeps no detector of its own:
  `detected_language_name` returns the name of a reliable answer (any language it names, such as Russian) or the
  caller's default. `fichero-server/src/fichero_server/knowledge/spacy_ner.py` has none: `extract_entities` with
  no language given returns no entities when the detector says it is not reliable
  (`fichero-server/tests/unit/llm/test_language_detection_not_reliable_5572.py`).

### What a file becomes

- `importer.text-extracted-by-default` — **[OK]** an import takes the text a file already carries unless the
  caller says not to (`fichero-server/tests/unit/importers/test_ingest_default_extract_text.py`).
- `importer.a-folder-is-never-one-file` — **[OK]** a folder handed to the one-file path is refused in words and
  imported as a folder by the client (`fichero-server/tests/unit/importers/test_a_folder_is_never_one_file.py`).
- `importer.import-roots-checked-resolved` — **[OK]** a path is checked against the allowed import roots after
  its links are resolved, so a link that leaves a root is refused
  (`fichero-server/tests/unit/security/test_a_link_out_of_an_import_root_is_refused_6261.py`).
- `importer.move-import-leaves-file-at-destination` — **[OK]** a move import leaves the file in the project and
  not at its source (`fichero-server/tests/unit/security/test_library_membership_and_ingest_mode_api.py`).
- `importer.alto-multi-page-reads-every-page` — **[OK]** an ALTO file that holds several pages gives each page its
  own lines (`fichero-server/tests/unit/importers/test_alto_multi_page_reads_every_page.py`).
- `importer.folder-status-names-its-folder` — **[OK]** (#5584) a folder import's status (`GET /api/ingest/status/{task_id}`) answers the id of the
  folder it made (`_made_folder_id`; `fichero-server/tests/unit/recipes/test_setup_through_mcp_edges.py`).
- `importer.same-name.files-from-different-folders-both-import` — **[OK]** (#7241) files of one name from
  different folders all come in, each its own page keeping its name, by every way in; a layout file that could
  belong to two images of one name pairs with neither and is listed as unpaired with that reason. *Built:* by
  path and by upload, through the one set importer; a layout file whose own name matches no image and which
  names inside an image that is in the drop twice pairs with neither
  (`fichero-server/tests/unit/importers/test_same_named_uploads_import.py`).
- `importer.format-coverage-gaps` — **[PARTIAL]** (#7263) every format the importer accepts either yields a page
  with its text or says in words why not. *Built:* the fixture set of accepted formats; a legacy `.doc` lands with
  its text; audio, video and HEIC stills with no text carry `no_text_reason`, a sentence
  (`fichero-server/tests/unit/importers/test_ingest_format_fixtures.py`). Transcribing audio is not this spec's
  work; the reason on the page is. The Reader prints that sentence where the page's text would be: the Mac app's
  Reader is the engine's document view, so the tests are the engine's
  (`test_a_page_with_no_text_carries_the_importers_reason` in `fichero-server/tests/unit/api/test_routes_views.py`,
  `test_an_empty_page_says_the_importers_reason` in `fichero-server/tests/unit/core/test_document_view_template.py`).
  *Not built:* no Swift test shows the sentence in the app's Reader pane. Test (to write): the Reader pane prints the page's no-text sentence (#8148, Step 8.6).
- `importer.image-ingest-limit-200-megapixels` — **[OK]** (#5183) an image up to 200 megapixels imports and
  opens. *Built:* the limit, and the display-size picture an image of 70 megapixels opens from, its original
  untouched (`fichero-server/tests/unit/loaders/test_ingest_limit_200mp.py`). The `derivatives: queue stalled`
  lines at 0 of 2 and 0 of 4: a thumbnail that takes longer than the 60-second deadline moved nothing and was not
  counted as work in flight, so the queue was called stalled; a picture being made is now shown as "Making a page
  picture" and is a stall only past the 15-minute ceiling an embed has
  (`fichero-server/tests/unit/importers/test_stall_watchdog_counts_movement_5807.py`,
  `test_one_long_page_picture_is_work_not_a_stall`). The cause was read from the code and reproduced in that test;
  the sweep library's own log was not to hand to check it against.
- `importer.timecoded-transcript-ingest` — **[PARTIAL]** (#975) `.srt`, `.vtt` and `.sbv` files import as timecoded
  segments. *Built:* the loader, and a subtitle file beside an audio or video file of the same name becomes that
  recording's text and transcript artifact (`fichero-server/tests/unit/loaders/test_transcript_loader.py`); a
  folder import makes no document of the file a recording took, and a `.json` of the recording's name that holds
  timecoded segments with their speakers attaches the same way (same test file).
  *Not built:* the Inspector's click-to-seek (no player seek exists in the app). Test (to write): a click on a transcript segment seeks the player to its start (Step 8.16).
- `importer.spreadsheet-import-reachable-from-app` — **[PARTIAL]** (#4210) a spreadsheet of records imports from
  Data ▸ Import…. *Built:* the engine's reader and its action `import.xlsx`
  (`fichero-server/tests/unit/loaders/test_xlsx_reader.py`); File ▸ Import… on a spreadsheet reads it first and
  the person picks a document per record or one for the file (`ImportService+Spreadsheet.swift`). *Not built:* a
  column-mapping panel; only that per-record / one-document choice exists. The engine names a row's document from
  a `name` or `title` key and keeps every other mapped key as metadata (`import_xlsx_impl`); it gives a `date` or a
  `text` key no meaning (`importer.spreadsheet-date-and-text-keys`). Test (to write): the panel maps columns to
  fields (Step 9.3).
- `importer.spreadsheet-date-and-text-keys` — **[GAP]** (#4210) a spreadsheet row's `date` column becomes its
  document's date and its `text` column the page's text, not loose metadata. Test (to write): a row with a `date`
  and a `text` cell makes a document with that date and that text
  (`fichero-server/tests/unit/loaders/test_xlsx_reader.py`, Step 8.8).

### PDFs

- `importer.pdf.pages-render-through-pdfium` — **[OK]** (#7243) every place that turns a PDF page into a picture
  uses pypdfium2. Why: PyMuPDF's licence is the one hard block on any build that is not AGPL, and the owner ruled
  it replaced now (the retired questions list, question 33).
  *Built:* the page renders go through `PdfPages` in `fichero-server/src/fichero_server/media/pdf_render.py`, at
  the size and orientation PyMuPDF gave, a rotated page and an encrypted one included, and with PyMuPDF
  unimportable (`fichero-server/tests/unit/workflows/test_pdf_batch_render.py`). PDF text and metadata are
  `importer.no-agpl-pdf-dependency`.
- `importer.no-agpl-pdf-dependency` — **[PARTIAL]** (#4609) no module reads a PDF through PyMuPDF: text and metadata
  come through pypdf, pictures through pypdfium2, the dependency is gone from the lock, and a guard fails the
  build if `fitz` or `pymupdf` is imported again.
  *Built:* a PDF's info dictionary (title, author, subject, keywords, creation date) is read through pypdfium2
  (`PdfPages.info`; `fichero-server/tests/unit/bibliography/test_bibliography_extractor.py`); a page's text layer
  is read through pypdfium2 (`PdfPages.text`) by the page-text repair and by `PDFLoader`, which also takes its
  page count and info dictionary there (`fichero-server/tests/unit/workflows/test_metadata_tools_never_write_page_text.py`,
  `fichero-server/tests/unit/loaders/test_loaders_untested_symbols.py`); the chapter split and the book structure
  read the outline, the page labels, each page's text and its heading sizes through pypdfium2 (`PdfPages.outline`,
  `label`, `sized_runs`; `fichero-server/tests/unit/cli/test_split_chapters.py`,
  `fichero-server/tests/unit/workflows/test_book_structure.py`); a page's words with their boxes are read through
  pypdfium2 (`PdfPages.words`, which joins pdfium's characters into words, and `rotation`), and the import (page
  count, page text, page labels, word boxes), the text-layer segments route and the vision step (text, word
  boxes, page count) read there (`from_pdf_text_layer` in `media/ocr_geometry.py`;
  `fichero-server/tests/unit/media/test_pdf_text_layer_geometry.py`,
  `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`,
  `fichero-server/tests/unit/workflows/test_ocr_geometry_first_pass.py`); a PDF's annotations
  (kind, rectangle, quads, text, author and colour) are read through pypdfium2 (`PdfPages.annotations`, which reads
  the colour `/C` after dropping the annotation's appearance stream in memory, because pdfium answers no colour
  while one is there; `fichero-server/tests/unit/importers/test_pdf_annotations_import.py`); no engine module
  imports `fitz` or `pymupdf`, held by `test_no_engine_module_imports_pymupdf` in
  `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`. *Built (#9508):* a PDF's
  pages commit in batches of `_PDF_PAGE_BATCH` (`fichero-server/src/fichero_server/importers/ingest.py`), so the geometry
  test's fakes follow the batched write (`fichero-server/tests/unit/media/test_pdf_text_layer_geometry.py`); the PDF split
  helpers live in `fichero-server/src/fichero_server/importers/pdf_split.py`. *Not built:* the
  dependency's removal: PyMuPDF is still in the engine's `pyproject.toml` (the engine's dependencies and the app
  bundle's list), its lock and `fichero-server/dependency-exceptions.toml`. No test file imports it: each writes
  its PDFs (annotations, turned text and an AES-256 encrypted file included) with
  `fichero-server/tests/pdf_writer.py`, and the two that compared pdfium's output with PyMuPDF's now compare it
  with written-out sizes and recorded boxes; held by `test_no_test_file_imports_pymupdf`,
  `fichero-server/tests/unit/media/test_pdf_writer.py`. Text and metadata read through pypdfium2, not pypdf (Decisions, 2026-12-27); pypdf stays only for a PDF's
  chapter outline in the app bundle's list. A text-layer artifact still records its provider as `pymupdf`
  (`importer.pdf.text-layer-provider-is-named-pdfium`). Test (to write): the dependency lists and the lock name no
  PyMuPDF (Step 8.2).
- `importer.pdf.text-layer-provider-is-named-pdfium` — **[GAP]** (#4609) a page's text-layer artifact records its
  provider as `pdfium`, and saved rows that say `pymupdf` still read. Why: the name PyMuPDF must not outlive the
  library. Test (to write): a new text layer records `pdfium`, and a saved `pymupdf` row opens unchanged
  (`fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`, Step 9.2).
- `importer.pdf.text-layer-provider-label-in-app` — **[GAP]** (#4609) the app labels a text layer whose provider is `pdfium` "PDF text layer", as it does `pymupdf`, never as a raw key. Why: the provider rename (`importer.pdf.text-layer-provider-is-named-pdfium`) would otherwise show a raw key in the scope menu. Test (to write): both keys give the same label (`WorkflowBarProviderLabelTests.swift` (new, in `fichero/Tests/Unit/general/Views/Shell/`), Step 9.8).
- `importer.kreuzberg-pdf-uses-bundled-pdfium` — **[PARTIAL]** (#5650) Kreuzberg's PDF work in the sandboxed app loads
  the pdfium the bundle ships and never looks for one on the machine. *Built:* the engine hardlinks the pdfium the bundle ships (`prepare_pdfium` in `fichero-server/src/fichero_server/loaders/kreuzberg_cache.py`), and in the sandboxed app deliberately skips Kreuzberg for PDFs (a copy is quarantined and a symlink got the engine killed; so #5650's "bundle and symlink" is a rejected shape), reading them with pypdfium2 (held by the two quarantine test files in `tests/unit/loaders`). *Not built:* a PDF whose text could not be read in that app says why: today it can be a PDF with no text and no reason. Test (to write): such a PDF carries a `no_text_reason` in words (`test_pdf_no_text_reason_in_sandbox.py` (new, in `fichero-server/tests/unit/loaders/`), Step 8.3).
- `importer.pdf-import-from-link-and-drop` — **[PARTIAL]** (#2386) a PDF imports by link and by drop, each page a
  page. *Built:* PDFs import through the same file and folder paths as every other file; a dropped PDF is a `pdf`
  document holding the text of every page, as a copy and as a link
  (`fichero-server/tests/unit/importers/test_a_dropped_pdf_imports.py`). *Not built:* import from a web address
  (#2106, owned by `capture-and-clip.md`); the drop in the running app is untested, and the path on iPad
  is unchecked. Test (to write): a dropped PDF and a PDF link each reach the one import path in the app's drop loader (Step 8.7).

- `importer.pdf.text-layer-as-words-with-boxes` — **[GAP]** (#9386, #9022; owner 2026-12-31; Fichero Server) importing a
  PDF with a text layer reads it through pdfium (never PyMuPDF, `importer.no-agpl-pdf-dependency`) into the source model as
  page, blocks, lines and words, each word with its bounding box on the page, its font size and bold, italic and
  superscript flags, and its place in the reading order; a ligature or a hyphenated break is resolved to the word with the
  original glyph span kept; right-to-left and vertical text is kept in logical order; no model runs. Acceptance: fixtures
  of a two-column article, a footnoted humanities article, a right-to-left PDF and a CJK PDF give the expected word count,
  every box inside its page, and the expected reading order; a hyphenated word is one word whose span covers both glyph runs.
- `importer.pdf.scanned-page-says-why-it-has-no-words` — **[GAP]** (#9386, #6664; Fichero Server) a page with no text
  layer has no words and says why (a scan), never an empty list read as a failure. Acceptance: a scanned page returns
  zero words and the reason `no text layer`, and a page with a layer returns no reason.
- `importer.pdf.structure-from-layout` — **[GAP]** (#9386; Fichero Server) columns, headers and footers, footnotes,
  figure and table captions, section headings and the References section are detected from geometry and font alone, no
  model, and recorded as region types on the source model; the citations extraction reads the References region, and an
  in-text citation marker keeps its page anchor. Acceptance: on the fixtures the columns are joined in reading order, a
  footnote is typed as a footnote, the References region is found, and a marker's anchor names its page and word boxes.

### Dropping onto the app

- `import.content-pane-drop-scoped` — **[OK]** (#4458) the drop target for outside files is the content column,
  not the whole window with its sidebar (`fichero/Tests/Unit/general/Views/Shell/ContentPaneDropTargetTests.swift`).
- `import.folder-shows-at-once` — **[PARTIAL]** (#4182) the moment an import or a IIIF add is accepted, its folder
  is in the sidebar with a spinner on its row; pages fill in as they arrive; a failed import leaves the row with
  its reason, never a vanished row. *Built:* the engine makes and announces the folder before it answers
  (`fichero-server/tests/unit/importers/test_folder_shows_at_once.py`); the client marks and clears the row
  (`fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift`); the row's label, rendered, draws the
  spinner while the import runs, the error mark once it failed and the plain icon after
  (`fichero/Tests/Unit/general/Views/FolderRowDrawsItsImportMarkTests.swift`, which reads the label's test-only
  probe). *Not built:* the reveal of the row is untested (Test (to write): an accepted import scrolls its row into view,
  Step 9.4), and a corpus import answers no folder id (`importer.corpus-import-answers-its-folder`).
- `importer.corpus-import-answers-its-folder` — **[GAP]** (#4182) a folder import that holds a manifest answers
  the id of the folder the person dropped, so the client can mark and reveal its row. Decided: the corpus root folder, made before the start answer and reused on a re-drop (Decisions). Test (to write): a manifest drop's start answer names
  the corpus root folder, and a re-drop answers the same one (`fichero-server/tests/unit/importers/test_manifest_folder_drop.py`, Step 8.9).
- `import.dock-drop-folder-reliable` — **[PARTIAL]** (#4182) a folder dropped on the Dock icon imports like one
  dropped on the window and the sidebar updates live. *Built:* the app takes the URL and imports it through the same batches as a window drop
  (`DroppedURLs.appOpenImportBatches`; `ExternalFileDropLoaderBehaviorTests`). *Not built:* the row's live
  update on a Dock drop is not exercised by a test. Test (to write): a Dock drop marks and clears the folder row as a
  window drop does (Step 8.14).
- `importer.remote-folder-upload` — **[PARTIAL]** (#4579) a client on another machine sends a whole folder and gets
  the same folder of pages a local drop gives. Still wanted: it is the only way a phone or a second Mac imports
  more than loose files. Built as an entry to the one set importer, not a new importer.
  *Built:* `POST /api/documents/import-batch`, when every part's filename is a path inside one folder, rebuilds the
  tree under a temp folder from the parts' relative paths and runs `import.folder` on it
  (`fichero-server/tests/unit/importers/test_same_named_uploads_import.py`); the command line's
  `fichero import <folder>` sends the folder in one such request, each file under its path inside the folder, and
  prints the documents made and the folder's id (`FicheroClient.import_folder`;
  `fichero-server/tests/unit/cli/test_cli_client.py`, `fichero-server/tests/unit/cli/test_cli_commands.py`).
  The command line opens each file only while it is read into the request, so the open-file limit does not bound
  the folder (`test_import_folder_sends_more_files_than_the_process_may_hold_open` in
  `fichero-server/tests/unit/cli/test_cli_client.py`).
  *Not built:* the route answers when the import ends, so neither client shows progress; the command line sends
  the folder in one request, bounded by the engine's upload limit. Test (to write): the route answers a task id at
  once and the status route follows it (Step 8.10).
- `importer.attach-file` — **[PARTIAL]** (#9374) a record that has no file gets one, and a record's file can be replaced,
  without making a second record. A literature record made from a citation takes its PDF later, and a better scan
  replaces a poor one; importing a copy beside it and linking `copy_of` left two records for one source.
  *Built:* `POST /api/documents/{doc_id}/file` (the undoable action `import.upload_file` with `attach_to`) copies the upload into the
  library and points the record at it, so its id, name, metadata, note and links stay; a PDF's pages are made from
  the new file and the old file's pages go to the Trash; a folder record, an empty upload and a missing record are refused,
  and a plain upload from a path outside the library is still a 400 (`test_an_upload_path_outside_the_library_is_refused`)
  (`fichero-server/tests/unit/api/test_attach_file_to_a_record.py`). The command line (`fichero documents attach-file`)
  and the MCP tool (`fichero_documents_attach_file`) are generated from the route. *Built, app half:* `DocumentService.attachFile` (`POST /api/documents/{doc_id}/file`) sends the
  bytes and `FileAttached.registerUndo` files the audit row for ⌘Z (`fichero/fichero/Services/DocumentService+PageIO.swift`).
  The opener is **Attach File…** beside Import Page From… in the reader's File ▸ Export menu and the reader head's
  context menu, for one document (`PageImportRunner.attachFile`, `fichero/fichero/App/Menus/ReaderExportCommands.swift`).
  *Not built:* a drop target for it, and a Swift test of the menu item (written without a Swift test run);
  undo gives the record its old file back and leaves the pages made from the new one
  (`test_undo_of_a_replace_gives_back_the_first_file`).
  *Checked (#9374):* all 8 tests of `test_attach_file_to_a_record.py` pass on the base, so the API, command line and MCP halves are built; the bullet stays [PARTIAL] for the drop target.
- `importer.remote-folder-from-the-mac-app` — **[GAP]** (#4579) the Mac app connected to an engine on another
  machine sends a dropped folder through that route and shows its progress. Test (to write): a drop of a folder on a
  remote connection makes one folder request, not a request per file
  (`fichero/Tests/Unit/general/Services/ImportServiceTests.swift`, Step 9.5).

### After a page lands

- `importer.derivative-generation-visible-failure` — **[OK]** a thumbnail or embedding that fails marks the page
  and says why in Activity (`fichero-server/tests/unit/importers/test_derivative_failures_are_loud_6584.py`,
  `fichero-server/tests/unit/api/test_post_ingest_derivatives.py`).
- `importer.embeddings-auto-at-import` — **[OK]** a page with text is embedded after import with no step asked for
  (`fichero-server/tests/unit/api/test_post_ingest_derivatives.py`).
- `importer.background-throttled` — **[OK]** background work yields to the person: it runs below the foreground
  and backs off under load (`fichero-server/tests/unit/core/test_background_compute.py`).
- `importer.scale.no-embed-job-for-a-page-without-text` — **[OK]** a page with no text gets no embed job; its
  thumbnail landing is what finishes it (`fichero-server/tests/unit/api/test_post_ingest_derivatives.py`).
- `importer.scale.edited-image-cache-is-bounded` — **[OK]** the cache of edited page pictures has a size limit and
  drops the oldest first (`fichero-server/tests/unit/api/test_edited_image_cache_is_bounded.py`).
- `importer.scale.thumbnail-alias-costs-no-space` — **[OK]** a page's thumbnail is one file with two names, so the
  second name costs nothing (`fichero-server/tests/unit/db/test_thumbnail_alias_sync.py`).
- `importer.no-model-work-at-import` — **[OK]** (#4822) import queues only what import itself needs (thumbnails,
  text, embed) and never a segment-lines job; which segmenter runs on a page (Kraken, YOLO or none) is a step of the
  project's recipe, set in the recipe designer, run through the runner and shown in Activity like every step
  (`prep.regions.open-default`, `prep.yolo.regions-card` in `source/image-preparation.md`, `recipes-run.steps.find-lines`
  in `source/recipes-run.md`). *Built:* a page image gets a thumbnail job and no segment job, with Kraken installed
  or not; a recipe's find-regions step with the Kraken provider runs Kraken's segmenter on an imported page
  (`fichero-server/tests/unit/api/test_post_ingest_derivatives.py`). Kraken is still provisioned when a recipe picks it.
- `importer.nothing-automatic-audit` — **[PARTIAL]** (#4822, owner 2026-12-10: nothing runs automatically unless it is a step of the
  chosen recipe; `recipes.nothing-automatic-outside-the-recipe` in `source/recipe-designer.md`) every job the engine starts
  without a person asking or a recipe step running it, read from the queueing paths on 2026-12-11. Verdicts: *import-itself*
  (thumbnails, page pictures, text already in the file), *recipe-step* (belongs in the recipe, a `[GAP]` line there), *owner to
  decide*, *person-asked* (a person's action started it), *upkeep* (the library's own data, no model).

  | Job | Where it starts | File | Verdict |
  |---|---|---|---|
  | `thumbnail` | at import | `importers/derivatives.py` `queue_derivatives` | import-itself |
  | `segment-lines` | at import: removed (#4822) | `importers/derivatives.py` | recipe-step (find-regions) |
  | `embed` | at import | `importers/derivatives.py` `queue_derivatives` | import-itself (search embedding stays automatic; Decisions 2026-12-27) |
  | `nlp-draft` (names) | at import, only when the ingestion setting is on (default off); removed by Step 8.4 | `importers/derivatives.py`, `importers/nlp_draft.py` | recipe-step (`find-names-tag-words`): `recipes.auto-names-draft-is-a-step` |
  | `embed` after a correction | a person's edit, after a quiet period | `actions/page_text_cache.py` `queue_reembed` | import-itself (search embedding stays automatic; Decisions 2026-12-27) |
  | `read-names-again` | a person's correction, same setting as `nlp-draft` | `actions/page_text_cache.py` | recipe-step, with `nlp-draft` |
  | `embed-knowledge` backfill | a claims or entity search finds vectors missing | `api/routes/kg/claim_search.py`, `db/embeddings.py` | import-itself (search embedding stays automatic; Decisions 2026-12-27) |
  | tie of a reading to lines | a page reading is saved, or lines arrive | `checking/tie_text.py` | recipe-step: `recipes.auto-tie-text-is-a-step` |
  | knowledge-graph retrain | every tenth review label | `api/routes/kg/review.py` | recipe-step: `recipes.auto-retrain-is-a-step` |
  | reader search | Set Up's save | `recipes/discovery.py` | owner to decide: `recipes.auto-set-up-search-is-a-step` |
  | image-marker repair, run-log tidy | library open, once | `maintenance/image_marker_repair.py`, `workflows/run_log_tidy.py` | upkeep |
  | edited picture | a person edits a page picture | `importers/derivatives.py` `enqueue_edited_picture` | person-asked |
  | synced-folder reads, kept export, downloads, training, schedules, file watchers | a person set them up or pressed the button | `sync_folder.py`, `kept_export.py`, `llm/local_models.py`, `training/`, `workflows/scheduler.py` | person-asked |

  *Not changed in code:* the names draft is off by default and its queueing is entangled with the run's "stages the run takes"
  (`recipes/runner.py`), so removing it is Steps 8.4 and 9.7; the embeddings are decided (Decisions, 2026-12-27). Test (to write): a guard fails when the engine queues a job kind that this table does not list (Step 8.15).
- `importer.nlp-auto-at-import` — **[PARTIAL]** (#4830) import makes no draft entities: names are drafted only by the
  recipe's names step (`find-names-tag-words`; owner ruling 2026-12-26, #4830 closed: the automatic path is a bad idea
  and is removed, not turned on). *Built:* the draft pass and its rules, below; the pass is off by default
  (`_DEFAULT_ENABLED` is false in `fichero-server/src/fichero_server/importers/nlp_draft.py`). *Not built:* the
  switch and the automatic queueing at import are still in the code. Test (to write): an imported page queues no
  `nlp-draft` job and a correction no `read-names-again`, whatever the setting, and the recipe's names step still runs the pass (Step 8.4); then the setting and its key are deleted (`importer.nlp-auto-setting-removed`, Step 9.7). One owner for this change: `recipes.auto-names-draft-is-a-step` in `source/recipe-designer.md` points here. The purge in the
  app is not built and is no longer a precondition (Decisions, 2026-12-27).
- `importer.nlp-auto-setting-removed` — **[GAP]** (#4830) the ingestion setting for the automatic names pass, and the code that reads it, do not exist. Why: owner ruling 2026-12-26: the automatic path is removed, not turned on. Test (to write): no module imports `auto_nlp_enabled` and the run's "what runs by itself" lists no setting for it (`test_auto_nlp_setting_removed.py` (new, in `fichero-server/tests/unit/api/`), Step 9.7).
- `importer.nlp-rows-marked-unreviewed` — **[OK]** every draft row is marked as a draft and unreviewed
  (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-never-overwrites-curated-rows` — **[OK]** the draft pass never changes a row a person made or
  accepted (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-scoped-to-new-and-stranded-only` — **[OK]** the pass runs on new pages and on pages left without
  one, never again on a page that has had it (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-language-picks-the-model` — **[OK]** the page's language picks the model; a language with no
  model gets no pass (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-one-coalesced-event-per-document` — **[OK]** one change event is sent for a document, however
  many rows the pass made (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-draft-quality-gate` — **[OK]** a candidate below the quality bar is not written
  (`fichero-server/tests/unit/api/test_nlp_draft_import.py`).
- `importer.nlp-audited-purge` — **[OK]** one audited action removes every draft row and nothing else
  (`fichero-server/tests/unit/api/test_nlp_draft_purge_action.py`).
- `importer.bilingual-content-does-not-duplicate-kg-rows` — **[GAP]** (#1798) a page that holds a text and its
  translation gives one set of entities and claims, each tagged with its language, not two. No library to hand
  shows the fault, so the step builds a two-language fixture first. Test (to write): a two-language fixture page yields each entity once, tagged with its language (`test_bilingual_entities_once.py` (new, in `fichero-server/tests/unit/llm/`), Step 8.5). Kept and tagged by the owner's answer
  (the retired questions list, question 47).
- `importer.repair-redrop-no-reembed` — **[OK]** (#4617) a re-drop made to repair a project embeds only new
  or changed text. *Built:* a row whose text and model are unchanged is skipped
  (`fichero-server/tests/unit/db/test_embed_skips_unchanged_4617.py`). *Built:* a re-embed that replaces a row
  compacts the vector table at once, leaving one live version (`test_re_embedding_changed_text_leaves_one_row_and_one_stored_version`).

### Progress and scale

- `importer.bulk-import-activity-visible` — **[OK]** (#3308) a running import shows its progress in Activity
  as one row that moves, not one event per file. *Built:* the coalescing
  (`fichero-server/tests/unit/api/test_post_ingest_derivatives.py`); at 100,000 pages one started and one completed
  row and a progress frame every fifth page.
- `importer.scale.prepare-pages-counts-what-lands` — **[OK]** (#3308) the "Prepare pages" row counts a page
  when its thumbnail lands, so the count moves through the whole wait. *Built:* for a page with no text, and for an
  image with text (its embed does not count it again; it stays pending until the embed ends)
  (`fichero-server/tests/unit/api/test_post_ingest_derivatives.py`); a PDF's thumbnail job makes each page's
  thumbnail and counts the page as it lands, the PDF itself with its own thumbnail, and the embed counts none of them
  (same test file, `TestAPdfsPagesAreCountedAsTheirPicturesLand`).
- `importer.scale.five-thousand-pages-budget` — **[PARTIAL]** (#7264) a folder of 5,000 page images linked from a
  solid-state disk is all rows within 5 minutes, shows its first thumbnail within a minute, has every thumbnail
  within 20 minutes, keeps the engine under 1.5 GB and adds under 1 GB to the project. *Built:* the soak script
  that drives a folder import and two kills against these figures
  (`fichero-server/tests/unit/scripts/test_import_soak.py`, against a fake engine). *Not built:* a run against a
  real engine each night (Test (to write): the nightly tier runs the soak on a real engine and records the figures, Step 8.12), and the same figures at 100,000 files (`importer.archive-scale-and-remote-storage`).
- `importer.scale.a-linked-file-is-read-once` — **[PARTIAL]** (#7264) a link import reads each file's bytes once.
  *Built:* one read, counted (`fichero-server/tests/unit/importers/test_a_linked_file_is_read_once.py`). *Not
  built:* how many times the disk is asked about each file is neither reduced nor measured; the soak run counts
  it. Test (to write): the soak records disk calls per file (Step 8.12).
- `importer.archive-scale-and-remote-storage` — **[GAP]** (#5544) an import of 80,000 to 400,000 images finishes
  within the 5,000-page budget scaled up, with the window usable throughout. This is the import half; the
  storage half (originals on a network share or an object store) was split off by the owner's answer
  (the retired questions list, question 50) to #7248 and belongs to
  `docs/contributor_manual/specs/source/synced-folder.md`. Test (to write): the nightly soak at 100,000 files meets the scaled
  budget and the window stays usable (Step 9.6).

### An import survives a quit

- `importer.resumable-redrop-skips-without-reading` — **[OK]** (#739) dropping a folder again onto the place it
  was imported to brings in only what is missing, makes no second copy, and does not open a file whose path,
  size and date match what its import recorded (`fichero-server/tests/unit/importers/test_ingest_dedup_scope.py`,
  `fichero-server/tests/unit/importers/test_a_linked_file_is_read_once.py`). A file changed without its size or
  date changing is not noticed; that is the trade rsync makes and it is accepted here.
- `importer.resume.jobs-are-queued-with-each-batch` — **[OK]** (#7245) a page's thumbnail job is written in
  the transaction that saves the page, so thumbnails start while the folder is still coming in and a quit leaves
  no page without its job. *Built:* for the folder route
  (`fichero-server/tests/unit/importers/test_import_survives_a_quit.py`); the synchronous `import.folder` action, which
  the command line uses, writes its own import row when none is running for the folder and ends it done, cancelled or
  failed (same test file).
- `importer.resume.held-queue-is-not-stalled` — **[OK]** (#7245) after a restart the pages that wait for
  Continue are shown as held, counted from where they were, and never called stalled. *Built:* held, and no
  stall said (`fichero-server/tests/unit/importers/test_held_queue_is_not_stalled.py`); after Continue the count
  starts at the thumbnails made before the quit, and the open reads of each pending page its id, file type,
  metadata and whether it has text, not the text (same test file).
- `importer.resume.no-twin-rows-at-open` — **[OK]** (#7245; related #6209, #6595) opening a project leaves one
  job row per page and stage. *Built:* a waiting, paused or running row is reused
  (`fichero-server/tests/unit/importers/test_held_queue_is_not_stalled.py`); a page whose thumbnail job is done and
  that is still pending gets no second thumbnail row at open, and still gets its embed row (same test file).
- `importer.resume.an-interrupted-import-is-offered-again` — **[OK]** (#7246) an import cut off by a quit or
  a crash is remembered in the project and offered at the next open: "Import of Letters stopped at 1,000 of
  2,000 files", Continue or Dismiss. *Built:* the import's own job row is held at open, Continue runs it again with no page
  twice, and deleting the offered row removes it and runs nothing
  (`fichero-server/tests/unit/importers/test_import_survives_a_quit.py`).
- `importer.resume.launch-alert-is-one-row-per-queue` — **[OK]** (#7246) what the quit stopped is listed as
  one item for the import's queue, and Continue is one statement however
  many pages it holds. *Built:* one item named "Processing imported pages, N pages" and one UPDATE
  (`fichero-server/tests/unit/execution/test_continue_is_one_statement.py`); the app's alert shows the one-item list as
  one line (`fichero/Tests/Unit/general/Models/ActivityLaunchAlertTests.swift`). *Note (#9587):* that test file gained cases for
  the alert with a remote engine; the one-item list is unchanged.

### Linked and copied originals

- `importer.originals.link-records-what-a-relink-needs` — **[OK]** a linked page records its path, a bookmark, its
  size, its checksum and its source date at import
  (`fichero-server/tests/unit/importers/test_locate_originals_5672.py`).
- `importer.originals.copy-is-a-clone-on-the-same-disk` — **[OK]** a copy import onto the disk the files are on
  takes no extra space, and the stored path is relative to the project so a renamed project still finds them
  (`fichero-server/tests/unit/importers/test_ingest_package_paths.py`).
- `importer.originals.missing-asks-in-an-alert` — **[OK]** (#7077) a project with missing originals asks in an
  alert on the window, "Originals are missing", with "Locate…" and "Not Now", once per open; never a banner in
  the app's main window (`fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`).
- `importer.originals.bookmark-followed` — **[PARTIAL]** (#6733) before a page says its original is missing, its
  bookmark is tried; a file found after a rename or a move is relinked silently and a fresh bookmark saved, so
  the next move is followed too. *Built:* `follow_bookmark` in
  `fichero-server/src/fichero_server/importers/relink.py`, tested. *Not built:* nothing calls it (checked 2026-12-27: no caller in the engine or the app); it also writes directly, not through the audited action, so wiring it means making it a plan entry of `document.relink_originals`. Test (to write): the missing check reports a bookmark hit as a plan entry of `document.relink_originals` and saves nothing itself; a moved and renamed original is found by its bookmark, twice in a row (Step 9.1).
- `importer.originals.retry-finds-and-relinks` — **[GAP]** (#6733) a thumbnail that says "Original unavailable"
  offers Retry; Retry tries the bookmark, then the last folder used and the project's known roots, relinks what
  it finds and offers to relink the other missing originals of that folder. Still wanted: it is the fix at the
  place the person meets the fault. Test (to write): the engine finds one original by a retry and lists the rest of its folder (Step 10.1); the app offers them (Step 11.1).
- `importer.originals.retry-offers-folder-in-app` — **[GAP]** (#6733) Retry on "Original unavailable" in the app calls the engine's retry, relinks the one it finds and offers to relink the other missing originals of that folder. Why: the person meets the fault there. Test (to write): Retry relinks one original and offers the rest (`OriginalsRetryOffersFolderTests.swift` (new, in `fichero/Tests/Unit/general/Models/`), Step 11.1).
- `importer.originals.locate-folder-relinks-all` — **[OK]** (#6733) File ▸ Locate Originals takes a folder and
  relinks every missing original under it, by name and size and then by checksum, and reports how many it
  relinked and how many are still missing. *Built:* the plan and the relink
  (`fichero-server/tests/unit/importers/test_locate_originals_5672.py`); the sentence "Relinked N. Still missing: M." and the picked folder's
  grant, access started on the panel URL, a read-write security-scoped bookmark minted, the engine granted, and a
  refused mint stops the pick with the folder and the reason (#7076; `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`,
  `RefusedMintAtLibraryOpenTests`).
- `importer.originals.one-is-it-there-test` — **[PARTIAL]** (#6828) one test of "is this original there?" serves
  the sheet, the thumbnail and Retry, so they cannot disagree. *Built:* the engine's one test
  (`fichero-server/tests/unit/importers/test_original_is_there_6733.py`); when none is missing the engine's answer
  has `pages` 0 and the sentence "All N originals were found.", N the linked pages it asked about, which the sheet
  prints as it prints the missing sentence (same test file; a project that links no original answers the same object with `pages` 0 and the sentence "No missing originals", never null (#8609); a page that links an IIIF image has no file to check and is listed in `linked_not_a_file`, never missing; `fichero-server/tests/unit/importers/test_missing_originals_is_an_object_8609.py`). The
  sheet's first line is the engine's sentence and nothing of its own: before the answer is read it prints no
  sentence (`theSheetPrintsTheEnginesSentence` in
  `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`). *Not built:* no test shows what the sheet
  prints after an empty answer (the server no longer answers null); Retry
  using the one test is Step 10.1.
- `importer.originals.missing-check-is-bounded` — **[PARTIAL]** (#6828) asking which originals are missing costs
  one listing per source folder, gives up on a volume that does not answer within 10 seconds and names it. *Built:* the engine's half
  (`fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`); the app asks once per open of the
  project and again only after a relink, and looks each page up in a set of the project's answer, which a
  folder's answer in Locate Originals does not replace
  (`fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`). *Not built (found 2026-12-27, tests run):*
  the engine's call budget fails: `test_500_linked_pages_in_5_folders_cost_at_most_one_call_a_page` counts 633
  filesystem calls for 500 pages in 5 folders against the 505 it allows. Test (to write): none new; that test must
  pass again.
- `importer.missing-original-fails-in-words` — **[PARTIAL]** (#5818) a step that needs an original that is not
  there stops with a sentence that names the file and where it was last, and is never a blank page or a silent
  skip; a document resumed after a restart finds its source the same way. *Built:* the words
  (`fichero-server/tests/unit/importers/test_missing_original_fails_in_words_5818.py`,
  `fichero-server/tests/unit/jobs/test_a_waiting_run_says_what_it_waits_for_5818.py`); a copy intake whose copy
  fails and a leave-in-place intake of a file that is not there record no page, and a copied page resumed after a
  restart has its thumbnail made from the copy in the project (the three tests at the end of
  `test_missing_original_fails_in_words_5818.py`); a page resumed at open whose original is gone ends its
  thumbnail job `failed` naming the file and is not queued again at the next open (#5408;
  `fichero-server/tests/unit/importers/test_resumed_page_without_its_original_says_why_5408.py`). *Not built:* a page whose original is reached only through a
  sandbox bookmark has no test showing it resolves after a restart. Test (to write): that case (Step 10.2).

### Corpora

- `importer.folder-jsonl-corpus-manifest` — **[OK]** (#1632) a folder that holds a JSONL manifest imports its
  records with their fields. Still wanted for research corpora that come as a manifest and files. It waits for
  IIIF and the W3C annotation model, which the owner put first (the retired questions list, question 49). *Built:* a dropped folder that holds `manifest.jsonl` runs the manifest importer
  instead of the plain ingest: pages with their text, names, dates and entities, the drop target as the corpus
  parent, images referenced and not copied, a refused entity a warning, a re-drop repairing a pathless earlier import
  (`fichero-server/tests/unit/importers/test_manifest_folder_drop.py`). A folder tree with one manifest per
  subfolder is not scanned; only the dropped folder's own `manifest.jsonl` is read.
- `importer.merge-portable-library-output` — **[PARTIAL]** (#1651) the output a cluster run brings back merges into
  the project it came from, with no page twice. Still wanted for work done off the machine. Same wait. *Built:* `fichero
  import-project <dir-or-duckdb> --library <lib>` tells a DuckDB output from an IIIF folder; a DuckDB's documents,
  entities and claims go through the manifest importer's routes by their ids, a second run adds nothing, each row
  carries `source_project` and `source_model` in its metadata (`fichero-server/tests/unit/importers/test_project_merge_1651.py`).
  *Left:* the IIIF folder is read by the IIIF importer without that stamp (Test (to write): an IIIF folder merged
  twice adds nothing and stamps each row, Step 8.11), and its annotations as boxes wait for the W3C annotation
  importer (#1646, owned by `source/iiif.md`).

## What the person sees

- **Opener.** Data ▸ Import… opens a file panel with the mode (Copy, Move, Link). A drop on the content pane,
  or on the Dock icon, starts the same import. File ▸ Locate Originals… opens the Locate Originals sheet.
- **Empty.** An empty project's content pane says files can be dropped there. The Locate Originals sheet with
  nothing missing says "All N originals were found."
- **Loading.** The import's folder is in the sidebar at once with a spinner on its row. Activity shows one row
  for the import and one "Prepare pages" row whose count moves as thumbnails land.
- **Error.** A file that cannot be read is listed by name with its reason when the import ends, and the import
  carries on with the rest. A failed thumbnail marks its page. A missing original says "Original unavailable"
  with Retry. A failed import leaves its folder row with the reason.
- **After a quit.** At the next open one alert lists what stopped, one line for each import, with Continue and
  Dismiss.
- **Attach File (#9374).** Opener: Attach File… in the reader's File ▸ Export menu and its head's context menu,
  enabled for one document, opens a file panel whose button reads Attach. Empty: a cancelled panel changes
  nothing. Loading: none is shown; the record updates when the engine answers. Error: a refusal (a folder, an
  empty file, a record gone) is an alert titled "Attach File Failed" in the engine's words. ⌘Z gives the record
  its old file back.

### Acceptance (end to end, on a scratch project)

1. A folder of 5,000 pages (PDF, JPEG and TIFF, some with an ALTO file beside them), dropped on the content
   pane, on the Dock icon or through Data ▸ Import…, shows its folder at once and fills it in; every page lands
   once with its thumbnail and, where it has text, its embedding, within
   `importer.scale.five-thousand-pages-budget`. Copy, Move and Link give the same pages and the same pairing.
2. A quit in the middle is offered again at the next open, and Continue finishes it with no page twice.
3. A linked original moved to another folder is found by its bookmark, or by Locate Originals once for the
   whole folder; a page whose original is gone says so in words.
4. No PDF is read through PyMuPDF.
5. The engine holds one body for one file and one for a set; the Mac client holds one import service.
6. A record with no file, given a PDF through Attach File…, keeps its name, note and links and shows the PDF's
   pages; Attach File… again with another PDF replaces them, and ⌘Z brings the first file back.

## Build order

Waves: Step N.x is wave N (waves 8 to 11); no step depends on a later wave. Waves are numbered from 8 because Steps 1.1 to 7.3 of the
earlier stage plan are built and closed (below). Steps of wave 8 that share a file or the API contract are chained with After (8.8, 8.9, 8.10); the rest run in parallel. Each step lands its own edit to this spec file, so the builder lands them
one after another. Swift steps were written without a Swift test run; the Python tests cited were run on 2026-12-27.

Built and closed under the earlier stage plan (the behaviours are [OK] above; the closed issues keep their old titles):
1.1 one file body (#8149), 1.2 one set importer (#8150), 1.3 the client sends paths (#8151), 1.4 one import service (#8152),
1.5 one language detector (#8153), 2.1 pdfium page renders (#8154), 3.1 drops (#8157), 3.5 large images (#8161), 4.1 no model work at
import (#8163), 4.3 Activity counts (#8165), 4.5 re-embed replaces its row (#8167), 5.1 and 5.2 resume (#8169, #8170), 6.2 the Locate
Originals sheet (#8172), 7.1 a JSONL manifest folder (#8174). The other closed issues of that plan (#8155, #8156, #8158 to #8160,
#8162, #8164, #8166, #8168, #8171, #8173, #8175, #8176) closed before their behaviours were [OK]; their work is the steps below.

### Wave 8 — Independent repairs and tests

#### Step 8.1 — the Locate Originals check stays inside its call budget
- Behaviours: `importer.originals.missing-check-is-bounded`
- Files: `fichero-server/src/fichero_server/importers/relink.py`, `fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`
- Done when: `test_500_linked_pages_in_5_folders_cost_at_most_one_call_a_page` passes (500 pages in 5 folders: at most 505 filesystem calls; it counts 633 today); the 10-second give-up test still passes. Look first at commit 83ee296a9e ("how many were found", #8172), where the extra calls most likely arrived
- Tests: `fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`
- Size: S

#### Step 8.2 — PyMuPDF leaves the dependency lists
- Behaviours: `importer.no-agpl-pdf-dependency`
- Files: `fichero-server/pyproject.toml`, `fichero-server/uv.lock`, `fichero-server/requirements.txt`, `fichero-server/dependency-exceptions.toml`, `fichero-server/src/fichero_server/api/main.py`, `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`
- Done when: neither `pyproject.toml` list, the lock, `requirements.txt` (line 105 today) nor `dependency-exceptions.toml` names PyMuPDF, and the About box's notable-distributions list in `api/main.py` no longer lists it (new test `test_the_dependency_lists_and_the_lock_name_no_pymupdf`, which reads all four files); `test_no_engine_module_imports_pymupdf` and the PDF text and render tests still pass; `test_no_test_file_imports_pymupdf` passes in a run of the whole `tests/unit/importers` and `tests/unit/media` directories, not only alone (it failed once in a 66-file run)
- Tests: `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`
- Size: M

#### Step 8.3 — a PDF whose text could not be read in the sandboxed app says why (#5650)
- Behaviours: `importer.kreuzberg-pdf-uses-bundled-pdfium`
- Files: `fichero-server/src/fichero_server/loaders/kreuzberg_cache.py`, `test_pdf_no_text_reason_in_sandbox.py` (new, in `fichero-server/tests/unit/loaders/`)
- Done when: in the sandboxed app, where Kreuzberg is skipped for PDFs on purpose, a PDF whose text could not be read carries a `no_text_reason` in words (new test); the comments in `kreuzberg_cache.py` that say "falls back to fitz" name pypdfium2; `test_pdfium_quarantined_skips_the_probe.py` and `test_clean_embedded_engine_pdfium.py` still pass
- Tests: `test_pdf_no_text_reason_in_sandbox.py` (new, in `fichero-server/tests/unit/loaders/`), `fichero-server/tests/unit/loaders/test_pdfium_quarantined_skips_the_probe.py`, `fichero-server/tests/unit/scripts/test_clean_embedded_engine_pdfium.py`
- Size: S

#### Step 8.4 — import queues no names pass (#4830)
- Behaviours: `importer.nlp-auto-at-import`
- Files: `fichero-server/src/fichero_server/importers/derivatives.py`, `fichero-server/src/fichero_server/actions/page_text_cache.py`, `fichero-server/tests/unit/api/test_nlp_draft_import.py`
- Done when: an imported page queues no `nlp-draft` job and a correction queues no `read-names-again`, whatever the setting (`auto_nlp_enabled` stays and returns False so nothing else breaks); the recipe's names step still runs the pass (`test_nlp_draft_import.py`; the rules tests keep passing). A saved `ingestion.auto_nlp = on` is ignored and existing draft rows are left alone
- Tests: `fichero-server/tests/unit/api/test_nlp_draft_import.py`
- Size: M

#### Step 8.5 — a text and its translation make one set of rows: the fixture first (#1798)
- Behaviours: `importer.bilingual-content-does-not-duplicate-kg-rows`
- Files: `test_bilingual_entities_once.py` (new, in `fichero-server/tests/unit/llm/`)
- Done when: a two-language fixture page is built and a test asserts each entity once, tagged with its language; if it passes the behaviour is [OK]; if it fails, the step names the file that makes the duplicate in the spec's Decisions and files the repair as the next step (the repair is not part of this step)
- Tests: `test_bilingual_entities_once.py` (new, in `fichero-server/tests/unit/llm/`)
- Size: S

#### Step 8.6 — the Reader pane shows a page's no-text sentence (#8148)
- Behaviours: `importer.format-coverage-gaps`
- Files: `ReaderNoTextSentenceTests.swift` (new, in `fichero/Tests/Unit/general/Views/`)
- Done when: a Swift test shows the Reader pane printing the importer's `no_text_reason` for an audio file and a HEIC still
- Tests: `ReaderNoTextSentenceTests.swift` (new)
- Size: S

#### Step 8.7 — a PDF by link and by drop reaches the one import path (#2386)
- Behaviours: `importer.pdf-import-from-link-and-drop`
- Files: `fichero/Tests/Unit/general/Services/ExternalFileDropLoaderBehaviorTests.swift`
- Done when: a dropped PDF file and a PDF link each make one by-path import request (new tests in `ExternalFileDropLoaderBehaviorTests`)
- Tests: `fichero/Tests/Unit/general/Services/ExternalFileDropLoaderBehaviorTests.swift`
- Size: S

#### Step 8.8 — a spreadsheet's date and text columns mean something (#4210)
- Behaviours: `importer.spreadsheet-date-and-text-keys`
- Files: `fichero-server/src/fichero_server/api/routes/ingest/core.py`, `fichero-server/tests/unit/loaders/test_xlsx_reader.py`
- Done when: a row with a `date` and a `text` cell makes a document with that date and that text (new test in `test_xlsx_reader.py`); other keys stay metadata
- Tests: `fichero-server/tests/unit/loaders/test_xlsx_reader.py`
- Size: S

#### Step 8.9 — a corpus import answers its root folder's id (#4182)
- Behaviours: `importer.corpus-import-answers-its-folder`
- Files: `fichero-server/src/fichero_server/api/routes/ingest/core.py`, `fichero-server/tests/unit/importers/test_manifest_folder_drop.py`
- Done when: the corpus root folder is made before the start answer, as the plain folder path does, and the answer names its id; dropping the same folder again reuses that root and answers the same id (new tests in `test_manifest_folder_drop.py`)
- Tests: `fichero-server/tests/unit/importers/test_manifest_folder_drop.py`
- After: 8.8
- Size: M

#### Step 8.10 — a folder upload from another machine answers a task id and is followed (#4579)
- Behaviours: `importer.remote-folder-upload`
- Files: `fichero-server/src/fichero_server/api/routes/document/documents.py`, `fichero-cli/src/fichero_cli/client.py`, `fichero-server/tests/unit/cli/test_cli_client.py`, `fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json`, `fichero-server/tests/unit/importers/test_same_named_uploads_import.py`
- Done when: `POST /api/documents/import-batch` with a folder's parts answers a task id at once and the status route reports its progress to the end (new test in `test_same_named_uploads_import.py`); the staged folder is removed by the task when it ends, done or failed, and not before (a copy import reads every file; new test); loose-file uploads stay synchronous; `fichero import-folder` follows the task and still prints the documents made (new test in `test_cli_client.py`); the contract is regenerated here, once; same-named files in different folders still import
- Tests: `fichero-server/tests/unit/importers/test_same_named_uploads_import.py`, `fichero-server/tests/unit/importers/test_ingest_folder_name_collision.py`, `fichero-server/tests/unit/cli/test_cli_client.py`
- After: 8.9
- Size: M

#### Step 8.11 — an IIIF folder merged twice adds nothing and is stamped (#1651)
- Behaviours: `importer.merge-portable-library-output`
- Files: `fichero-server/src/fichero_server/importers/project_merge.py`, `fichero-server/tests/unit/importers/test_project_merge_1651.py`
- Done when: an IIIF folder merged by `fichero import-project` twice adds no page the second time and each row carries `source_project` and `source_model` (new test in `test_project_merge_1651.py`)
- Tests: `fichero-server/tests/unit/importers/test_project_merge_1651.py`
- Size: M

#### Step 8.12 — the soak runs each night against a real engine (#7264)
- Behaviours: `importer.scale.five-thousand-pages-budget`, `importer.scale.a-linked-file-is-read-once`
- Files: `scripts/soak_run.py`, `fichero-server/tools/import_soak.py`, `fichero-server/tests/unit/scripts/test_import_soak.py`
- Done when: the nightly tier runs the 5,000-page soak on a real engine and records the budget figures and the disk calls per file; the fake-engine tests still pass
- Tests: `fichero-server/tests/unit/scripts/test_import_soak.py`, `fichero-server/tests/unit/scripts/test_soak_run_6732.py`
- Size: M

#### Step 8.13 — the Locate Originals sheet takes a null answer (#8609)
- Behaviours: `importer.originals.one-is-it-there-test`
- Files: `fichero/fichero/Models/OriginalsStore.swift`, `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`
- Done when: a null body from `missing-originals` does not fail to decode; the sheet prints the sentence it printed before (new test in `OriginalsStoreTests`)
- Tests: `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`
- Size: S

#### Step 8.14 — a Dock drop marks and clears the folder row (#4182)
- Behaviours: `import.dock-drop-folder-reliable`
- Files: `fichero/Tests/Unit/general/Services/ExternalFileDropLoaderBehaviorTests.swift`
- Done when: a Dock drop of a folder marks its row importing and clears it when the import ends, as a window drop does (new test in `ExternalFileDropLoaderBehaviorTests`)
- Tests: `fichero/Tests/Unit/general/Services/ExternalFileDropLoaderBehaviorTests.swift`
- After: 8.7
- Size: S

#### Step 8.15 — a guard lists every job the engine queues by itself
- Behaviours: `importer.nothing-automatic-audit`
- Files: `test_nothing_automatic_audit.py` (new, in `fichero-server/tests/unit/importers/`)
- Done when: a test fails when the engine queues a job kind that the audit table in this spec does not list; today's table (after Step 8.4 removes the `nlp-draft` and `read-names-again` rows) passes
- Tests: `test_nothing_automatic_audit.py` (new)
- After: 8.4
- Size: M

#### Step 8.16 — a transcript segment seeks the player (#975)
- Behaviours: `importer.timecoded-transcript-ingest`
- Files: `fichero/fichero/Views/Preview/MediaStreamPreview.swift`, `fichero/fichero/Models/SegmentsPane.swift`, `TranscriptSeekTests.swift` (new, in `fichero/Tests/Unit/general/Views/`)
- Done when: a click on a transcript segment in the Inspector seeks the player to the segment's start (built here; the seek is not in the app today; new Swift test)
- Tests: `TranscriptSeekTests.swift` (new)
- Size: M

### Wave 9 — Steps that follow a wave-8 step

#### Step 9.1 — a moved original is found by its bookmark and relinked through the audited action (#6733)
- Behaviours: `importer.originals.bookmark-followed`
- Files: `fichero-server/src/fichero_server/importers/relink.py`, `fichero-server/src/fichero_server/api/routes/document/documents.py`, `fichero-server/tests/unit/importers/test_locate_originals_5672.py`
- Done when: the missing check reports a page whose bookmark finds the file as "found by bookmark" and makes it a plan entry of `document.relink_originals`; the audited action applies it, undoable (`follow_bookmark` no longer saves by itself); the read saves nothing (new test); a moved and renamed original is found by its bookmark, twice in a row (new test in `test_locate_originals_5672.py`); the call-budget test of Step 8.1 still passes with 50 missing bookmarked pages; a volume that does not answer is given up on once
- Tests: `fichero-server/tests/unit/importers/test_locate_originals_5672.py`, `fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`
- After: 8.1
- Size: M

#### Step 9.2 — a text layer records its provider as pdfium (#4609)
- Behaviours: `importer.pdf.text-layer-provider-is-named-pdfium`
- Files: `fichero-server/src/fichero_server/importers/ingest.py`, `fichero-server/src/fichero_server/media/ocr_geometry.py`, `fichero-server/src/fichero_server/workflows/tools/vision_base.py`, `fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json`, `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`
- Done when: a new text layer records `pdfium`; `pymupdf` stays a member of the provider type so a saved row that says `pymupdf` opens unchanged (new test in `test_pdf_text_layer_segments.py`); the contract is regenerated here; the stored `format` value `pymupdf_words` is not renamed (Decisions)
- Tests: `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`
- After: 8.2, 8.10
- Size: M

#### Step 9.8 — the app labels the pdfium text layer and keeps the pymupdf label (#4609)
- Behaviours: `importer.pdf.text-layer-provider-label-in-app`
- Files: `fichero/fichero/Views/Shell/Toolbar/WorkflowBarPolicy+ScopeMenu.swift`, `WorkflowBarProviderLabelTests.swift` (new, in `fichero/Tests/Unit/general/Views/Shell/`)
- Done when: the provider key `pdfium` is labelled "PDF text layer" and `pymupdf` keeps the same label (new Swift test)
- Tests: `WorkflowBarProviderLabelTests.swift` (new, in `fichero/Tests/Unit/general/Views/Shell/`)
- After: 9.2
- Size: S

#### Step 9.3 — a spreadsheet imports from a column-mapping panel (#4210)
- Behaviours: `importer.spreadsheet-import-reachable-from-app`
- Files: `fichero/fichero/Services/Import/ImportService+Spreadsheet.swift`, `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- Done when: choosing an `.xlsx` in the import panel shows its columns, the person maps them to name, date and text, and `import.xlsx` receives the mapping (new test in `ImportServiceTests`)
- Tests: `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- After: 8.8
- Size: M

#### Step 9.4 — an accepted import reveals its folder row (#4182)
- Behaviours: `import.folder-shows-at-once`
- Files: `fichero/fichero/Views/Sidebar/Sections/SidebarView+Helpers.swift`, `fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift`
- Done when: an accepted import scrolls and selects its folder row (the reveal is built here if the sidebar has none), with a corpus import using the id from Step 8.9 (new test in `FolderImportTrackerTests`)
- Tests: `fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift`
- After: 8.9
- Size: S

#### Step 9.5 — the Mac app sends a folder to a remote engine as one request (#4579)
- Behaviours: `importer.remote-folder-from-the-mac-app`
- Files: `fichero/fichero/Services/ImportService.swift`, `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- Done when: a folder drop on a remote connection makes one folder request and shows the task's progress (new test in `ImportServiceTests`)
- Tests: `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- After: 8.10, 9.3
- Size: M

#### Step 9.6 — an import of 100,000 files meets the scaled budget (#5544)
- Behaviours: `importer.archive-scale-and-remote-storage`
- Files: `fichero-server/tools/import_soak.py`, `fichero-server/tests/unit/scripts/test_import_soak.py`
- Done when: a recorded nightly run of the soak at 100,000 files, on a named machine, meets the 5,000-page budget scaled up and the window stays usable; the unit test (fake engine) covers only the scaled figures
- Tests: `fichero-server/tests/unit/scripts/test_import_soak.py`
- After: 8.12
- Size: M

#### Step 9.7 — the auto-names setting is gone (#4830)
- Behaviours: `importer.nlp-auto-setting-removed`
- Files: `fichero-server/src/fichero_server/importers/nlp_draft.py`, `fichero-server/src/fichero_server/importers/derivatives.py`, `fichero-server/src/fichero_server/actions/page_text_cache.py`, `fichero-server/src/fichero_server/recipes/runner.py`, `test_auto_nlp_setting_removed.py` (new, in `fichero-server/tests/unit/api/`)
- Done when: `auto_nlp_enabled`, `_DEFAULT_ENABLED` and the `ingestion.auto_nlp` key are gone; `what_runs_by_itself` no longer prints the "Settings > General > Ingestion" wording; the tests that patched or imported `auto_nlp_enabled` (19 files, for example `test_names_follow_a_correction.py`, `test_held_queue_is_not_stalled.py`, `test_import_survives_a_quit.py`) pass without it
- Tests: `test_auto_nlp_setting_removed.py` (new, in `fichero-server/tests/unit/api/`)
- After: 8.4
- Size: M

### Wave 10 — The app half of originals

#### Step 10.1 — Retry finds and relinks: the engine half (#6733)
- Behaviours: `importer.originals.retry-finds-and-relinks`
- Files: `fichero-server/src/fichero_server/importers/relink.py`, `fichero-server/tests/unit/importers/test_locate_originals_5672.py`
- Done when: a retry of one missing original tries the bookmark, the last folder and the project's known roots, plans the relink of the one it finds and lists the other missing originals of that folder (new test in `test_locate_originals_5672.py`)
- Tests: `fichero-server/tests/unit/importers/test_locate_originals_5672.py`
- After: 9.1
- Size: M

#### Step 10.2 — a bookmark-only original resolves after a restart (#5818)
- Behaviours: `importer.missing-original-fails-in-words`
- Files: `fichero-server/tests/unit/importers/test_missing_original_fails_in_words_5818.py`
- Done when: a page whose original is reached only through a sandbox bookmark resolves after a restart (new test in `test_missing_original_fails_in_words_5818.py`)
- Tests: `fichero-server/tests/unit/importers/test_missing_original_fails_in_words_5818.py`
- After: 9.1
- Size: S

### Wave 11 — The app half of Retry

#### Step 11.1 — Retry on "Original unavailable" offers the rest of its folder (#6733)
- Behaviours: `importer.originals.retry-offers-folder-in-app`
- Files: `fichero/fichero/Models/OriginalsStore.swift`, `OriginalsRetryOffersFolderTests.swift` (new, in `fichero/Tests/Unit/general/Models/`)
- Done when: Retry on a missing original calls the engine's retry, relinks the one found and offers to relink the rest of its folder (new test)
- Tests: `OriginalsRetryOffersFolderTests.swift` (new, in `fichero/Tests/Unit/general/Models/`)
- After: 10.1
- Size: M

#### Step 11.2 — attach or replace a record's file (#9374)
- Behaviours: `importer.attach-file`
- Files: `fichero-server/src/fichero_server/api/routes/document/attach_file.py`, `fichero-server/tests/unit/api/test_attach_file_to_a_record.py`
- Done when: a record gets a file or its file is replaced from the API, the command line, the MCP tools and the app's Attach File… item, keeping its id, metadata, note and links; the app's drop target remains
- Tests: `fichero-server/tests/unit/api/test_attach_file_to_a_record.py`
- Size: M

### Wave 12 — Born-digital PDFs as words with boxes (#9386)

#### Step 12.1 — The text layer is imported as words with boxes, and says why a scan has none (#9386)
- Behaviours: `importer.pdf.text-layer-as-words-with-boxes`, `importer.pdf.scanned-page-says-why-it-has-no-words`
- Tests: test_pdf_words_with_boxes.py (to write, in `fichero-server/tests/unit/loaders/`; the four fixtures; each fails first)
- Files: the engine's PDF loader and its pdfium page reader.
- Done when: test_pdf_words_with_boxes.py passes on the four fixtures.
- After: 9.2
- Size: M

#### Step 12.2 — Structure from layout: columns, footnotes, captions, headings, References (#9386)
- Behaviours: `importer.pdf.structure-from-layout`
- Tests: test_pdf_layout_structure.py (to write, in `fichero-server/tests/unit/loaders/`)
- Files: the engine's PDF loader and the source model's region types.
- Done when: test_pdf_layout_structure.py passes on the four fixtures.
- After: 12.1
- Size: M

## Test matrix

| Area | Engine unit | Engine, real run | Swift unit | Guard |
| --- | --- | --- | --- | --- |
| One path | pairing, same-name, upload through the one body | — | one by-path request per drop | removed symbols stay removed; one `IngestMode`; one `detect_language` |
| PDFs | render, text, page count | bundled pdfium in the shipped engine | — | no `fitz` import, not in the lock |
| Ways in | formats, large image, transcript, remote folder | — | Dock drop, folder row, spreadsheet panel | — |
| After landing | derivatives, draft pass, counts, re-embed | nightly soak, 5,000 and 100,000 files | — | — |
| Resume | held queue, twin rows, one statement | soak's two kills | launch alert | — |
| Originals | bookmark, relink plan, bounded check, words | — | alert, sheet sentences, one ask per open | — |
| Corpora | manifest, merge | soak at archive scale | — | — |

## Out of scope (owned elsewhere)

- Import on iPhone and iPad is copy only: `transport.ios-import-is-copy-only`, Step 3.4 of
  `docs/contributor_manual/specs/transport/transport-http-uds.md` (#3282).
- A page by its address, the share sheet, Services, the camera queue: `capture.*` in
  `docs/contributor_manual/specs/importer/capture-and-clip.md` (#2106 moved there).
- IIIF manifests and W3C annotations in, and their progress: `docs/contributor_manual/specs/source/iiif.md`
  (#1646, #7040).
- Originals on a network share or an object store, and a folder kept in step:
  `docs/contributor_manual/specs/source/synced-folder.md` (#7248).
- A drop onto a sidebar row: the sidebar's own spec and milestone (#4520).
- Embedding a page once per version of its text: #5954.

## Decisions

- 2026-12-31 owner (#9386): for born-digital PDFs the text layer is imported as words with bounding boxes and a layout structure, read through pdfium with no model, for any language and script (Steps 12.1, 12.2).
- 2026-12-01 owner: q.33 #4609: replace PyMuPDF with pypdfium2 and pypdf now or later? Answer: Now: an early importer step. (moved from the questions list, #8514)
- 2026-12-01 owner: q.47 #1798: bilingual text? Answer: Kept, and tagged. (moved from the questions list, #8514)
- 2026-12-01 owner: q.48 #4830: the NLP draft? Answer: Off until the purge UI exists. SUPERSEDED by the owner ruling of 2026-12-26 (the automatic names pass is removed; Decisions below). (moved from the questions list, #8514)
- 2026-12-01 owner: q.50 #5544: one issue or several? Answer: Split. (moved from the questions list, #8514)
- 2026-12-27 manager (engineering): a PDF's text and metadata are read through pypdfium2, which the engine already uses for pictures, not pypdf; pypdf stays only for a PDF's chapter outline. One dependency fewer than the earlier plan.
- 2026-12-27 manager (engineering): a corpus import answers its corpus root folder's id, the root being made before the start answer and reused on a re-drop (a corpus drop makes no folder document of its own; the manifest importer builds the others in the background).
- 2026-12-27 manager (engineering): the draft purge in the app is dropped as a precondition; owner ruling 2026-12-26 removed the automatic names pass (#4830), so there is nothing to purge by default.
- 2026-12-27 manager (engineering): the importer's storage-backend half (#7248) and Keep arranged (#5480) belong to `source/synced-folder.md`.
- undated: Decision with no spec home or a partial one: Importing an old archive in place without copying it (deleted legacy-10-import-review.md, 772a64cbb2; the file names private research material: path only). The in-place case is not verified in the spec. Phase 4. (moved from the master plan of 2026-11-28, §15.1 row 14, #8514)

- 2026-12-27 manager: the search embedding stays automatic at import (local, cheap; not the removed auto-NLP drafting); it is listed as import-itself in the audit table, and Step 8.15's table freezes that answer.
- 2026-12-27 manager: no per-person purge of old name drafts in the app; the engine's audited purge action stays.
- 2026-12-27 manager (engineering): the stored `format` value `pymupdf_words` is not renamed (saved rows keep reading); only the provider key changes to `pdfium`, and `pymupdf` stays in the provider type.
- 2026-12-27 independent review (Fable), findings fixed: a bookmark hit is a plan entry of the audited relink action, not a write in a read (9.1); the names setting is removed in two steps (8.4, 9.7); the Kreuzberg step aims at `kreuzberg_cache.py` and a visible reason (8.3); the provider rename covers the type, the contract and the Swift label (9.2, 9.8); PyMuPDF leaves `requirements.txt` and the About list (8.2); the folder upload keeps its staged folder until the task ends and carries its CLI and contract (8.10), kept as one step because the answer shape and its clients must land together; same-file clashes chained (8.8 to 8.9 to 8.10, 9.3 to 9.5, 8.4 to 8.15); the corpus root is made before the answer (8.9); 8.16, 9.4 and 10.1 name production files, and Retry is split engine (10.1) and app (11.1); 8.5 builds the fixture first; 9.6 needs a recorded nightly run.
- 2026-12-27 manager: engine-startup #5628 waits for a second report. IIIF #5324, #5325, #5671 and #1646 are closed as not planned with a pointer to the spec parent; iiif Step 1.6 stays low priority and comes after access control (4.3).

## Open questions for the creative director

None open. The two earlier questions (search embedding at import, a purge of name drafts) are decided above (2026-12-27).
