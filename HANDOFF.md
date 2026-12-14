# HANDOFF: step 2.2 (#4609 PyMuPDF -> pypdf/pypdfium2), then 2.3 (#5650)

State: ONE WIP commit holds the production migration (no test run yet) plus the test PDF builder.
Part 2.3 (#5650; tests test_kreuzberg_cache.py, test_clean_embedded_engine_pdfium.py) is NOT started.
The hook wants paths under /Users/Shared/fichero-worker/wt-importer-spec (not /Volumes/...). BSD sed: `sed -i ''`.
Avoid typing the words of refused commands (even in heredoc text) in Bash calls.

## Done (WIP commit)
- NEW fichero-server/src/fichero_server/media/pdf_text.py: `PdfFile(path)` (pypdf: page_count, text(i), metadata(),
  outline() -> (level,title,page), has_page_labels(), page_label(i), pages(), annotations(page); pdfium_page(i) lazily
  opens pypdfium2, caller closes; close/context manager) and `page_words(pdfium_page)` -> (display_w, display_h,
  rotation, [(x0,y0,x1,y1,text)]) in the unrotated top-left frame. Checked by hand on a rotated page.
- ocr_geometry.from_pymupdf_page renamed `from_pdf_page(pdfium_page, ...)`. Provider string "pymupdf" and metadata
  format "pymupdf_words" KEPT on purpose (tests assert them; stored data uses them).
- Moved to PdfFile: importers/ingest.py (pdf_doc is a PdfFile), api/routes/document/segments.py,
  bibliography/extractor.py, loaders/pdf_loader.py, maintenance/page_text_repair.py, importers/pdf_annotations.py
  (rewritten on pypdf /Annots), workflows/tools/book_structure.py, split_chapters.py (fitz outline fallback deleted;
  `_large_heading_from_page` now uses pypdf visitor_text, UNVERIFIED against tests/unit/cli/test_split_chapters.py),
  vision_base.py (3 sites). Comments mentioning fitz reworded.
- regen_engine_embed_filelist.py was run (new engine file).
- NEW fichero-server/tests/pdf_builder.py: `make_pdf(path, pages|int, outline=, labels=, metadata=, user_password=)`
  with `Page`, `Run(x, y_from_top, text, size)`, `Annot(subtype, rect_from_top, contents, author, color)`.
  Encryption (needs `cryptography`) and labels are untested.
- The bibliography route description still says PyMuPDF on purpose (changing it needs OpenAPI/MCP regeneration).

## Todo, in order
1. Convert test FIXTURE BUILDING only (ruling 20:33: assertions, names, counts unchanged) from fitz to
   tests/pdf_builder.py in: api/test_pdf_text_layer_segments, test_routes_ingest, test_routes_storage;
   bibliography/test_bibliography_extractor + _untested_symbols (mock fitz.open / sys.modules["fitz"]: re-point the
   mock at `fichero_server.media.pdf_text.PdfFile`); cli/test_split_chapters; importers/test_a_dropped_pdf_imports,
   test_ingest_module (patch("fitz.open") FakePDF -> a PdfFile fake), test_pdf_annotations_import; llm/test_vision_pdf_llm_path;
   models/test_pdf_per_page_granularity (also its fitz.open monkeypatch near l.196), test_research_fetch_save_failure_loud;
   test_shared_fixture_library; workflows/test_book_structure, test_htr_two_pass_per_page, test_kraken_segments_pdf_page,
   test_ocr_geometry_addressing (calls from_pymupdf_page -> from_pdf_page with a pdfium page), test_ocr_geometry_first_pass,
   test_page_scoped_preprocessing, test_pdf_text_layer_read_once_per_document (counting_fitz -> count PdfFile opens),
   test_pdf_text_layer_shortcircuit, test_transcribe_pdf_text_layer; media/test_pdf_text_layer_geometry
   (the `_NoRect` fake needs get_size()->(0,0), get_rotation, get_cropbox, get_textpage).
2. WAITING candidates (expected values computed with fitz; converting changes an assertion): the rotation test in
   media/test_pdf_text_layer_geometry (`fitz.Rect(...) * page.rotation_matrix`, `get_pixmap`) and
   workflows/test_pdf_batch_render (`_fitz_size`, fitz AES encryption). Write `WAITING: <those fixtures>` naming only them.
3. Run tests one file at a time (own --basetemp under workroot/bt-<name>, GIT_CONFIG_GLOBAL scratch file,
   OMP_NUM_THREADS=2, PYTHONPATH=src, from fichero-server). Fix pypdf-vs-fitz text differences. Add new cases for
   pdf_text (PdfFile, page_words rotation and cropbox). Check tests/unit/seams/known_swallowed_exceptions.txt (new
   `except Exception` in split_chapters / pdf_text / vision_base), scripts/check_test_assertions.py, ruff on changed
   files, py-check in the foreground.
4. Swift/docs: fichero/fichero/Views/About/AboutView.swift:156 lists PyMuPDF (AGPL): drop it; api/main.py:2259
   `_NOTABLE_DISTRIBUTIONS` has "pymupdf" -> "pypdf"; docs/reference_manual/about-version-facts.md:39. Then swift-check.
5. Removal commit: PyMuPDF out of pyproject.toml (l.191, 457), requirements.txt:105, dependency-exceptions.toml:10 and
   uv.lock (regenerate with the official tool, no hand edit). Trailer: `Spec-change: PyMuPDF leaves fichero-server
   (pyproject + uv.lock); importer.no-agpl-pdf-dependency (#4609), ruled by the manager 2026-12-12`. Spec line
   importer.md:163 as its own commit with `Behaviour: importer.no-agpl-pdf-dependency`. Fix docs that name fitz.
6. Commits end `Part of #4609` / `Fixes #4609` and exactly one trailer
   `Written-By: Claude Sonnet 5.5 using Claude Code using Fichero Builder` (no Co-Authored-By). Rebase onto the land
   branch before DONE, no merge.
7. Part 2.3 (#5650): see whether test_kreuzberg_cache.py and test_clean_embedded_engine_pdfium.py already pass on the
   base (then commit a proving test with `Already built: #5650 <test>`); spec lines in importer.md. If it needs a real
   sandboxed-app run, WAITING naming 2.3.
8. End with `DONE <sha>` once.

## Do not
Edit assertions; regenerate OpenAPI; use xcodebuild, stash, or remote-update commands.
