# Handoff: importer-spec steps 2.2 + 2.3 (branch step-2.2)

## State
- 2.2 (#4609): committed (head before this file: ec72659be4). PyMuPDF gone from fichero-server/src and fichero-mcp; grep for `import fitz|from fitz|import pymupdf|fitz.open` finds nothing. Spec lines name their tests.
- 2.3 (#5650): NOT started. WAITING (see below).

## Tests run (python /Users/Shared/fichero-worker/venv/bin/python, cwd fichero-server, PYTHONPATH=src, GIT_CONFIG_GLOBAL=<scratch file>, OMP_NUM_THREADS=2)
- tests/unit/importers/test_pdf_split_falls_back_when_text_is_missing.py + tests/unit/media/test_pdf_text.py: 18 passed.
- tests/unit/api/test_pdf_text_layer_segments.py: 4 failed, 1 passed. The 4 fail with 403 library_outside_allowed_locations: the tmp .fichero package resolves under /Volumes/FicheroDev/..., not an allowed root. Looks environmental (volume path), not the PDF code; NOT confirmed against the base.
- Not run: py-check, ruff, scripts/check_test_assertions.py, tests/unit/workflows, test_pdf_batch_render.py, other migrated test files, 2.3 test files.
- Use /Users/Shared/fichero-worker/... paths: the hook refuses cd to /Volumes/... paths.

## Todo for successor
1. Rebase onto the land branch: `git fetch origin && git rebase origin/<branch>` (not done).
2. Run the checks listed under "Not run", foreground, one pytest at a time.
3. Check whether the 4 failures also occur on the base; if so they are environmental.
4. 2.3: WAITING: needs (a) a build-time way to extract Kreuzberg's own pdfium bytes (5,525,792 B) into the bundle, none found in repo; (b) an in-process Kreuzberg PDF path that cannot freeze, or other isolation: a design choice; (c) a live sandboxed-app test. Relevant code: scripts/place_pdfium_for_kreuzberg.py, fichero-server/src/fichero_server/loaders/kreuzberg_cache.py (prepare_pdfium, kreuzberg_pdf_usable returns False when sandboxed). Tests to extend: tests/unit/importers/test_kreuzberg_cache.py, tests/unit/scripts/test_clean_embedded_engine_pdfium.py. Do not guess; say WAITING naming 2.3 only.

## Do not
Amend/squash after DONE; edit assertions in tests; push.
