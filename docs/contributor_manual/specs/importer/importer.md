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
(the embedding waits for the owner's ruling on search embedding). Nothing fails silently: a file that cannot be read says why, on the page and in Activity. A quit in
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
the other deleted; Stage 1 does that before anything else is built on the importer.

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
  `fichero-server/tests/unit/importers/test_loose_files_dropped_together_pair.py`.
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
  *Not built:* no Swift test shows the sentence in the app's Reader pane.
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
  *Not built:* the Inspector's click-to-seek.
- `importer.spreadsheet-import-reachable-from-app` — **[PARTIAL]** (#4210) a spreadsheet of records imports from
  Data ▸ Import…. *Built:* the engine's reader and its action `import.xlsx`
  (`fichero-server/tests/unit/loaders/test_xlsx_reader.py`); File ▸ Import… on a spreadsheet reads it first and
  the person picks a document per record or one for the file (`ImportService+Spreadsheet.swift`). *Not built:* a
  column-mapping panel; only that per-record / one-document choice exists. The engine names a row's document from
  a `name` or `title` key and keeps every other mapped key as metadata (`import_xlsx_impl`); it gives a `date` or a
  `text` key no meaning, so what the panel's date and text choices do is not yet said here.

### PDFs

- `importer.pdf.pages-render-through-pdfium` — **[OK]** (#7243) every place that turns a PDF page into a picture
  uses pypdfium2. Why: PyMuPDF's licence is the one hard block on any build that is not AGPL, and the owner ruled
  it replaced now (the retired questions list, question 33).
  *Built:* the page renders go through `PdfPages` in `fichero-server/src/fichero_server/media/pdf_render.py`, at
  the size and orientation PyMuPDF gave, a rotated page and an encrypted one included, and with PyMuPDF
  unimportable (`fichero-server/tests/unit/workflows/test_pdf_batch_render.py`). PDF text and metadata are
  `importer.no-agpl-pdf-dependency`.
- `importer.no-agpl-pdf-dependency` — **[GAP]** (#4609) no module reads a PDF through PyMuPDF: text and metadata
  come through pypdf, pictures through pypdfium2, the dependency is gone from the lock, and a guard fails the
  build if `fitz` or `pymupdf` is imported again. Tests:
  `test_no_engine_module_imports_pymupdf_and_the_lock_does_not_carry_it` in
  `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`;
  `test_a_real_pdf_split_without_kreuzberg_has_the_page_count_and_each_pages_own_text` and
  `test_no_other_engine_module_imports_pymupdf` (its list of modules still on PyMuPDF is empty) in
  `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`;
  `fichero-server/tests/unit/media/test_pdf_text.py` for the reader (`media/pdf_text.py`).
  *Built:* a PDF's info dictionary is read through pypdf (`PdfFile.metadata`;
  `fichero-server/tests/unit/bibliography/test_bibliography_extractor.py`); a page's text layer is read through
  pypdf (`PdfFile.text`) by the page-text repair and by `PDFLoader`, which also takes its page count and info
  dictionary there (`fichero-server/tests/unit/workflows/test_metadata_tools_never_write_page_text.py`,
  `fichero-server/tests/unit/loaders/test_loaders_untested_symbols.py`); the chapter split and the book structure
  read the outline, the page labels, each page's text and its heading sizes through pypdf (`PdfFile.outline`,
  `page_label`, its pages' text; `fichero-server/tests/unit/cli/test_split_chapters.py`,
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
  `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`. PyMuPDF is out of
  `fichero-server/pyproject.toml`, `requirements.txt` and `uv.lock`, and no module under `fichero-server/src` or
  `fichero-server/tests` imports `fitz` or `pymupdf`. No test file imports it: each writes its PDFs (annotations,
  turned text and an AES-256 encrypted file included) with `fichero-server/tests/pdf_writer.py`, and the two that
  compared pdfium's output with PyMuPDF's now compare it with written-out sizes and recorded boxes; held by
  `test_no_test_file_imports_pymupdf`, `fichero-server/tests/unit/media/test_pdf_writer.py`.
  A text-layer artifact still records its provider as `pymupdf`, the value saved rows and the app's menu read.
- `importer.kreuzberg-pdf-uses-bundled-pdfium` — **[GAP]** (#5650) Kreuzberg's PDF work in the sandboxed app loads
  the pdfium the bundle ships and never looks for one on the machine. Still wanted: in the shipped app a
  missing library is a PDF with no text and no reason.
  *Built:* the staging script places Kreuzberg's own pdfium in the bundle (`scripts/place_kreuzberg_own_pdfium.py`);
  in the sandboxed app the engine links Kreuzberg's bind path to it and runs the extraction on a thread of the
  engine process, with no worker; a bundle without the file turns Kreuzberg off for PDFs and logs the missing path
  (`fichero-server/tests/unit/importers/test_kreuzberg_cache.py`,
  `fichero-server/tests/unit/scripts/test_clean_embedded_engine_pdfium.py`). *Not built:* the proof in the
  launched sandboxed app; outside the sandbox the dev and fork() worker paths are unchanged.
- `importer.pdf-import-from-link-and-drop` — **[PARTIAL]** (#2386) a PDF imports by link and by drop, each page a
  page. *Built:* PDFs import through the same file and folder paths as every other file; a dropped PDF is a `pdf`
  document holding the text of every page, as a copy and as a link
  (`fichero-server/tests/unit/importers/test_a_dropped_pdf_imports.py`). *Not built:* import from a web address
  (#2106, owned by `capture-and-clip.md`); the drop in the running app is untested, and the path on iPad
  is unchecked.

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
  probe). *Not built:* the reveal of the row is untested, and a corpus import answers no folder id: a manifest can
  make several top folders and which one the start answer names is not said here. Tracked with the Dock drop, the
  same step.
- `import.dock-drop-folder-reliable` — **[PARTIAL]** (#4182) a folder dropped on the Dock icon imports like one
  dropped on the window and the sidebar updates live. *Built:* the app takes the URL and imports it through the same batches as a window drop
  (`DroppedURLs.appOpenImportBatches`; `ExternalFileDropLoaderBehaviorTests`). *Not built:* the row's live
  update on a Dock drop is not exercised by a UI test.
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
  *Not built:* the Mac app connected to an engine on another machine sends no folder; the route answers when the
  import ends, so neither client shows progress; the command line sends the folder in one request, bounded by the
  engine's upload limit.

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
  | `embed` | at import | `importers/derivatives.py` `queue_derivatives` | owner to decide (search embedding) |
  | `nlp-draft` (names) | at import, only when the ingestion setting is on (default off) | `importers/derivatives.py`, `importers/nlp_draft.py` | recipe-step (`find-names-tag-words`): `recipes.auto-names-draft-is-a-step` |
  | `embed` after a correction | a person's edit, after a quiet period | `actions/page_text_cache.py` `queue_reembed` | owner to decide (search embedding) |
  | `read-names-again` | a person's correction, same setting as `nlp-draft` | `actions/page_text_cache.py` | recipe-step, with `nlp-draft` |
  | `embed-knowledge` backfill | a claims or entity search finds vectors missing | `api/routes/kg/claim_search.py`, `db/embeddings.py` | owner to decide (search embedding) |
  | tie of a reading to lines | a page reading is saved, or lines arrive | `checking/tie_text.py` | recipe-step: `recipes.auto-tie-text-is-a-step` |
  | knowledge-graph retrain | every tenth review label | `api/routes/kg/review.py` | recipe-step: `recipes.auto-retrain-is-a-step` |
  | reader search | Set Up's save | `recipes/discovery.py` | owner to decide: `recipes.auto-set-up-search-is-a-step` |
  | image-marker repair, run-log tidy | library open, once | `maintenance/image_marker_repair.py`, `workflows/run_log_tidy.py` | upkeep |
  | edited picture | a person edits a page picture | `importers/derivatives.py` `enqueue_edited_picture` | person-asked |
  | synced-folder reads, kept export, downloads, training, schedules, file watchers | a person set them up or pressed the button | `sync_folder.py`, `kept_export.py`, `llm/local_models.py`, `training/`, `workflows/scheduler.py` | person-asked |

  *Not changed in code:* the names draft is off by default and its queueing is entangled with the run's "stages the run takes"
  (`recipes/runner.py`), so removing it needs the owner's ruling on `importer.nlp-auto-at-import`; embeddings wait for the
  owner's ruling on search embedding.
- `importer.nlp-auto-at-import` — **[PARTIAL]** (#4830) draft entities are made from a page's text at import.
  *Built:* the draft pass and its rules, below. *Not built:* it is off (`_DEFAULT_ENABLED` is false in
  `fichero-server/src/fichero_server/importers/nlp_draft.py`) and stays off until a person can purge the drafts
  from the app; the owner ruled that order (the retired questions list, question 48).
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
  shows the fault, so the step builds a two-language fixture first. Kept and tagged by the owner's answer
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
  real engine each night, and the same figures at 100,000 files.
- `importer.scale.a-linked-file-is-read-once` — **[PARTIAL]** (#7264) a link import reads each file's bytes once.
  *Built:* one read, counted (`fichero-server/tests/unit/importers/test_a_linked_file_is_read_once.py`). *Not
  built:* how many times the disk is asked about each file is neither reduced nor measured; the soak run counts
  it.
- `importer.archive-scale-and-remote-storage` — **[GAP]** (#5544) an import of 80,000 to 400,000 images finishes
  within the 5,000-page budget scaled up, with the window usable throughout. This is the import half; the
  storage half (originals on a network share or an object store) was split off by the owner's answer
  (the retired questions list, question 50) to #7248 and belongs to
  `docs/contributor_manual/specs/source/synced-folder.md`.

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
  one line (`fichero/Tests/Unit/general/Models/ActivityLaunchAlertTests.swift`).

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
  `fichero-server/src/fichero_server/importers/relink.py`, tested. *Not built:* nothing calls it.
- `importer.originals.retry-finds-and-relinks` — **[GAP]** (#6733) a thumbnail that says "Original unavailable"
  offers Retry; Retry tries the bookmark, then the last folder used and the project's known roots, relinks what
  it finds and offers to relink the other missing originals of that folder. Still wanted: it is the fix at the
  place the person meets the fault.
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
  prints as it prints the missing sentence (same test file; a project that links no original answers null). The
  sheet's first line is the engine's sentence and nothing of its own: before the answer is read it prints no
  sentence (`theSheetPrintsTheEnginesSentence` in
  `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`). *Not built:* no test shows what the sheet
  prints after a null answer (if the client refuses a null body, the store keeps the answer before it); Retry
  using the one test is Step 6.1.
- `importer.originals.missing-check-is-bounded` — **[OK]** (#6828) asking which originals are missing costs
  one listing per source folder, gives up on a volume that does not answer within 10 seconds and names it. *Built:* the engine's half
  (`fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`); the app asks once per open of the
  project and again only after a relink, and looks each page up in a set of the project's answer, which a
  folder's answer in Locate Originals does not replace
  (`fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift`).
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
  sandbox bookmark has no test showing it resolves after a restart.

### Corpora

- `importer.folder-jsonl-corpus-manifest` — **[OK]** (#1632) a folder that holds a JSONL manifest imports its
  records with their fields. Still wanted for research corpora that come as a manifest and files. It waits for
  IIIF and the W3C annotation model, which the owner put first (the retired questions list, question 49). *Built:* a dropped folder that holds `manifest.jsonl` runs the manifest importer
  instead of the plain ingest: pages with their text, names, dates and entities, the drop target as the corpus
  parent, images referenced and not copied, a refused entity a warning, a re-drop repairing a pathless earlier import
  (`fichero-server/tests/unit/importers/test_manifest_folder_drop.py`). A folder tree with one manifest per
  subfolder is not scanned; only the dropped folder's own `manifest.jsonl` is read.
- `importer.merge-portable-library-output` — **[GAP]** (#1651) the output a cluster run brings back merges into
  the project it came from, with no page twice. Still wanted for work done off the machine. Same wait. *Built:* `fichero
  import-project <dir-or-duckdb> --library <lib>` tells a DuckDB output from an IIIF folder; a DuckDB's documents,
  entities and claims go through the manifest importer's routes by their ids, a second run adds nothing, each row
  carries `source_project` and `source_model` in its metadata (`fichero-server/tests/unit/importers/test_project_merge_1651.py`).
  *Left:* the IIIF folder is read by the IIIF importer without that stamp, and its annotations as boxes wait for
  the W3C annotation importer (#1646).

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

## Build order

Dependency order. Stage 1 removes the duplicate paths first, so every later step lands on one path. Stage 2 is
early by the owner's answer on PyMuPDF. Stage 7 waits for the IIIF spec's work.

### Stage 1 — One path for each job

#### Step 1.1 — one body imports a file (#7240)
- Behaviours: `importer.one-path.one-file-import-body`
- Tests: new: the upload route and the research save each make their page through `import_file_impl` (the import-root check runs on the staged file; the upload writes one audit row); new: a guard that `import_uploaded_file_impl` is gone; the new tests are cases in `fichero-server/tests/unit/importers/test_upload_provenance.py` and `fichero-server/tests/unit/models/test_research_fetch_save_failure_loud.py`
- Size: M

#### Step 1.2 — one set importer (#7241)
- Behaviours: `importer.one-path.one-set-importer`, `importer.same-name.files-from-different-folders-both-import`
- Tests: `fichero-server/tests/unit/importers/test_same_named_uploads_import.py` and `fichero-server/tests/unit/api/test_dropped_files_pair_like_a_folder.py` stay green through `import_file_set`; new: a guard that `import_dropped_set` is gone; new: a layout file that names its image pairs with the right twin; the new tests are cases in `fichero-server/tests/unit/importers/test_same_named_uploads_import.py`
- Depends on: 1.1
- Size: M

#### Step 1.3 — the Mac client sends paths in every mode; one upload route (#5220)
- Behaviours: `importer.one-path.local-client-sends-paths`, `importer.copy-mode-drop-pairs-layout-with-image`
- Tests: `fichero/Tests/Unit/general/Services/ImportServiceTests.swift` and `fichero/Tests/Unit/general/Services/DropGrantsBeforeIngestTests.swift` extended: a copy-mode drop of an image and its ALTO file sends one by-path set request; new: the one-file upload route is gone from the contract; the new tests are cases in `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- Depends on: 1.2
- Size: M

#### Step 1.4 — one import service and one IngestMode in the Mac client (#3288)
- Behaviours: `importer.dead-fe-surface-cleanup`
- Tests: new: a guard that finds one `IngestMode` type and no `ingestFolder` on `DocumentService`; new: the AppleScript import command goes through `ImportService`; the new tests are cases in `fichero/Tests/Unit/general/Services/ImportServiceTests.swift` and `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift`
- Depends on: 1.3
- Size: S

#### Step 1.5 — one language detector (#7242)
- Behaviours: `importer.language-detection-says-not-reliable`
- Tests: `fichero-server/tests/unit/llm/test_language_detection_not_reliable_5572.py` extended to the two former callers; new: a guard that one `detect_language` is defined under `fichero-server/src`; the new tests are cases in `fichero-server/tests/unit/llm/test_language_detection_not_reliable_5572.py`
- Size: S

### Stage 2 — PDFs without PyMuPDF

#### Step 2.1 — PDF pages render through pypdfium2 (#7243)
- Behaviours: `importer.pdf.pages-render-through-pdfium`
- Tests: new: a PDF page renders to the same size and orientation through pypdfium2, a rotated page and an encrypted one included; the new tests are cases in `fichero-server/tests/unit/workflows/test_pdf_batch_render.py`
- Size: M

#### Step 2.2 — PDF text and metadata through pypdf; PyMuPDF removed (#4609)
- Behaviours: `importer.no-agpl-pdf-dependency`
- Tests: new: no module under `fichero-server/src` imports `fitz` or `pymupdf`, and neither is in the lock; new: a PDF's text and page count match the fixtures' recorded values; the new tests are cases in `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py` and `fichero-server/tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py`
- Depends on: 2.1
- Size: M

#### Step 2.3 — Kreuzberg uses the bundled pdfium (#5650)
- Behaviours: `importer.kreuzberg-pdf-uses-bundled-pdfium`
- Tests: new: Kreuzberg's PDF call resolves its library inside the bundle path it is given and fails in words when it is absent; the new tests are cases in `fichero-server/tests/unit/importers/test_kreuzberg_cache.py` and `fichero-server/tests/unit/scripts/test_clean_embedded_engine_pdfium.py`
- Depends on: 2.2
- Size: S

### Stage 3 — Every way in

#### Step 3.1 — drops: the Dock icon, a PDF by link and by drop, the folder row drawn (#4182)
- Behaviours: `import.dock-drop-folder-reliable`, `import.folder-shows-at-once`, `importer.pdf-import-from-link-and-drop`
- Tests: `fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift`; new: a Dock drop makes the same request as a window drop; new: a PDF by link and by drop each make their pages; new: the folder row shows the spinner and the error mark; the new tests are cases in `fichero/Tests/Unit/general/Services/ExternalFileDropLoaderBehaviorTests.swift` and `fichero/Tests/Unit/general/Models/FolderImportTrackerTests.swift`
- Depends on: 1.3
- Size: M

#### Step 3.2 — a spreadsheet imports from Data ▸ Import… (#4210)
- Behaviours: `importer.spreadsheet-import-reachable-from-app`
- Tests: `fichero-server/tests/unit/loaders/test_xlsx_reader.py`; new: choosing an `.xlsx` in the import panel calls `import.xlsx` and shows its records; the new tests are cases in `fichero-server/tests/unit/loaders/test_xlsx_reader.py` and `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`
- Depends on: 1.4
- Size: M

#### Step 3.3 — a folder from another machine (#4579)
- Behaviours: `importer.remote-folder-upload`
- Tests: new: a folder uploaded with its relative paths makes the same folders and pages as a local drop, same-named files in different folders included; the new tests are cases in `fichero-server/tests/unit/importers/test_same_named_uploads_import.py` and `fichero-server/tests/unit/importers/test_ingest_folder_name_collision.py`
- Depends on: 1.3
- Size: M

#### Step 3.4 — formats that land without text say why (#7263)
- Behaviours: `importer.format-coverage-gaps`
- Tests: `fichero-server/tests/unit/importers/test_ingest_format_fixtures.py` extended with a `.doc`, a HEIC still and an audio file with no transcript
- Size: M

#### Step 3.5 — a very large image opens from a preview (#5183)
- Behaviours: `importer.image-ingest-limit-200-megapixels`
- Tests: `fichero-server/tests/unit/loaders/test_ingest_limit_200mp.py`; new: an image above 64 megapixels gets a downsampled preview and the original is untouched; the new tests are cases in `fichero-server/tests/unit/loaders/test_ingest_limit_200mp.py`
- Size: M

#### Step 3.6 — a transcript attaches to its recording (#975)
- Behaviours: `importer.timecoded-transcript-ingest`
- Tests: `fichero-server/tests/unit/loaders/test_transcript_loader.py`; new: an `.srt` beside a recording of the same name becomes that recording's segments; the new tests are cases in `fichero-server/tests/unit/loaders/test_transcript_loader.py`
- Depends on: 1.2
- Size: M

### Stage 4 — After a page lands

#### Step 4.1 — import queues no model work (#4822)
- Behaviours: `importer.no-model-work-at-import`, `importer.nothing-automatic-audit`
- Tests: new: a page image gets no segmentation job at import, and a recipe's find-regions step runs Kraken on an imported page; the new tests are cases in `fichero-server/tests/unit/api/test_post_ingest_derivatives.py`
- Size: M

#### Step 4.2 — the draft purge in the app, then the draft pass on (#4830)
- Behaviours: `importer.nlp-auto-at-import`
- Tests: `fichero-server/tests/unit/api/test_nlp_draft_import.py`, `fichero-server/tests/unit/api/test_nlp_draft_purge_action.py`; new: the purge is reachable from the app and the pass is on by default once it is; the new tests are cases in `fichero-server/tests/unit/api/test_nlp_draft_purge_action.py` and `fichero-server/tests/unit/api/test_nlp_draft_import.py`
- Size: M

#### Step 4.3 — the import's Activity rows count what lands (#3308)
- Behaviours: `importer.bulk-import-activity-visible`, `importer.scale.prepare-pages-counts-what-lands`
- Tests: `fichero-server/tests/unit/api/test_post_ingest_derivatives.py` extended: a page with text is counted when its thumbnail lands; one coalesced row at 100,000 files
- Size: M

#### Step 4.4 — the soak runs each night against a real engine (#7264)
- Behaviours: `importer.scale.five-thousand-pages-budget`, `importer.scale.a-linked-file-is-read-once`
- Tests: `fichero-server/tests/unit/scripts/test_import_soak.py`; new: the nightly tier runs the soak on a real engine and records the budget figures and the disk calls per file; the new tests are cases in `fichero-server/tests/unit/scripts/test_import_soak.py` and `fichero-server/tests/unit/scripts/test_soak_run_6732.py`
- Depends on: 4.3
- Size: M

#### Step 4.5 — a re-embed replaces its vector row (#4617)
- Behaviours: `importer.repair-redrop-no-reembed`
- Tests: `fichero-server/tests/unit/db/test_embed_skips_unchanged_4617.py` extended: re-embedding changed text leaves one version of the row
- Size: S

#### Step 4.6 — a text and its translation make one set of rows (#1798)
- Behaviours: `importer.bilingual-content-does-not-duplicate-kg-rows`
- Tests: new: a two-language fixture page yields each entity once, tagged with its language; the new tests are cases in `fichero-server/tests/unit/llm/test_multilingual.py`
- Size: S

### Stage 5 — An import survives a quit

#### Step 5.1 — resume, engine: counts from what is made, no twin rows, the synchronous action's row (#7245)
- Behaviours: `importer.resume.held-queue-is-not-stalled`, `importer.resume.no-twin-rows-at-open`, `importer.resume.jobs-are-queued-with-each-batch`
- Tests: `fichero-server/tests/unit/importers/test_held_queue_is_not_stalled.py` and `fichero-server/tests/unit/importers/test_import_survives_a_quit.py` extended with the three residues
- Size: M

#### Step 5.2 — resume, alert: the sentence, Dismiss, one line per import (#7246)
- Behaviours: `importer.resume.an-interrupted-import-is-offered-again`, `importer.resume.launch-alert-is-one-row-per-queue`
- Tests: `fichero-server/tests/unit/execution/test_continue_is_one_statement.py`; new: Dismiss drops the held import and leaves its pages; new: a Swift test of the alert against the one-item list; the new tests are cases in `fichero-server/tests/unit/execution/test_continue_is_one_statement.py` and `fichero/Tests/Unit/general/Models/ActivityLaunchAlertTests.swift`
- Depends on: 5.1
- Size: M

### Stage 6 — Originals

#### Step 6.1 — the bookmark is followed; Retry relinks (#6733)
- Behaviours: `importer.originals.bookmark-followed`, `importer.originals.retry-finds-and-relinks`
- Tests: new: a moved and renamed original is found by its bookmark, twice in a row; new: Retry finds one and offers the rest of its folder; the new tests are cases in `fichero-server/tests/unit/importers/test_locate_originals_5672.py` and `fichero/Tests/Unit/general/Services/EngineBookmarkPayloadTests.swift`
- Size: M

#### Step 6.2 — the Locate Originals sheet: one test, one ask, its counts (#6828)
- Behaviours: `importer.originals.one-is-it-there-test`, `importer.originals.missing-check-is-bounded`, `importer.originals.locate-folder-relinks-all`
- Tests: `fichero-server/tests/unit/importers/test_original_is_there_6733.py`, `fichero-server/tests/unit/importers/test_missing_originals_is_bounded.py`, `fichero/Tests/Unit/general/Models/OriginalsStoreTests.swift` extended: one ask per open, the sheet's three sentences
- Depends on: 6.1
- Size: M

#### Step 6.3 — a page is recorded only with an original that resolves (#5818)
- Behaviours: `importer.missing-original-fails-in-words`
- Tests: `fichero-server/tests/unit/importers/test_missing_original_fails_in_words_5818.py` extended: a failed copy leaves no page; a document resumed after a restart finds its source in the derivative stage
- Depends on: 1.1
- Size: M

### Stage 7 — Corpora and archive scale

#### Step 7.1 — a folder with a JSONL manifest (#1632)
- Behaviours: `importer.folder-jsonl-corpus-manifest`
- Tests: new: a folder with a manifest imports its records and fields through the folder path; the new tests are cases in `fichero-server/tests/unit/importers/test_manifest_folder_drop.py`
- Depends on: 1.2
- Size: M

#### Step 7.2 — a cluster's output merges into its project (#1651)
- Behaviours: `importer.merge-portable-library-output`
- Tests: new: a returned output merges with no page twice and its readings attached to the pages they were made from; the new tests are cases in `fichero-server/tests/unit/importers/test_imported_pages_counted_once_5690.py`
- Depends on: 7.1
- Size: M

#### Step 7.3 — an import of 80,000 to 400,000 images (#5544)
- Behaviours: `importer.archive-scale-and-remote-storage`
- Tests: new: the nightly soak at 100,000 files meets the scaled budget and the window stays usable; the new tests are cases in `fichero-server/tests/unit/scripts/test_import_soak.py`
- Depends on: 4.4
- Size: M

## Test matrix

| Area | Engine unit | Engine, real run | Swift unit | Guard |
| --- | --- | --- | --- | --- |
| One path (Stage 1) | pairing, same-name, upload through the one body | — | one by-path request per drop | removed symbols stay removed; one `IngestMode`; one `detect_language` |
| PDFs (Stage 2) | render, text, page count | bundled pdfium in the shipped engine | — | no `fitz` import, not in the lock |
| Ways in (Stage 3) | formats, large image, transcript, remote folder | — | Dock drop, folder row, spreadsheet panel | — |
| After landing (Stage 4) | derivatives, draft pass, counts, re-embed | nightly soak, 5,000 and 100,000 files | purge reachable | — |
| Resume (Stage 5) | held queue, twin rows, one statement | soak's two kills | launch alert | — |
| Originals (Stage 6) | bookmark, relink plan, bounded check, words | — | alert, sheet sentences, one ask per open | — |
| Corpora (Stage 7) | manifest, merge | soak at archive scale | — | — |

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

- 2026-12-01 owner: q.33 #4609: replace PyMuPDF with pypdfium2 and pypdf now or later? Answer: Now: an early importer step. (moved from the questions list, #8514)
- 2026-12-01 owner: q.47 #1798: bilingual text? Answer: Kept, and tagged. (moved from the questions list, #8514)
- 2026-12-01 owner: q.48 #4830: the NLP draft? Answer: Off until the purge UI exists. (moved from the questions list, #8514)
- 2026-12-01 owner: q.50 #5544: one issue or several? Answer: Split. (moved from the questions list, #8514)
- undated: Decision with no spec home or a partial one: Importing an old archive in place without copying it (deleted legacy-10-import-review.md, 772a64cbb2; the file names private research material: path only). The in-place case is not verified in the spec. Phase 4. (moved from the master plan of 2026-11-28, §15.1 row 14, #8514)

## Open questions for the creative director

None. The eight questions the draft carried are answered in the retired questions list
(questions 32, 33 and 47 to 50) and applied above.
