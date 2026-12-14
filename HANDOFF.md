# HANDOFF (branch lane-kg-confidence-and-provenance)

## State
- Step 8.2 done and committed (guards green: undo, endpoint matrix, dead files, folder organization). The page-checked route answers `audit_id`; the app call is `DocumentService.markChecked` (Services/DocumentService.swift).
- Step 8.3 done and committed (7d488f1d34): `knowledge/names_scorer.py` (`score_names`, `noise_band`, `offer`); tests test_names_scorer.py, test_names_error_table.py, test_names_cheapest_as_good.py (11 pass); spec lines updated (scorer OK, error table OK, cheapest-as-good PARTIAL, names only); embed filelist regenerated.
- Step 8.4 is NOT started in code (only explored). No DONE has been printed for 8.3 or 8.4.

## Step 8.4 to build (spec kg-confidence-and-provenance.md: `kg.teach.one-set-three-writers`, `kg.teach.spacy-trained-on-this-mac`)
1. Writers over `names.jsonl` (from `knowledge/names_set.write_names_set`): spaCy DocBin (a span not on token edges is dropped AND counted on the manifest), chat lines (page as question, names as a list of exact text and kind as answer; the prompt is not versioned yet, so say the version is absent), token BIO tags (blank-tokenizer offsets). Dropped counts go on manifest.json under a `writers` key. Test: tests/unit/knowledge/test_names_set_writers.py (the three forms agree on every surviving span; dropped count on the manifest). The raw-reading text class (via `actions/highlight_reanchor.find_quote`; names_set.py has a ponytail comment) is optional: if skipped, say "Not built" in the spec line.
2. spaCy trainer job modelled on `training/yolo_local.py`: kind e.g. `train-names-on-this-mac`, model `spacy:train`, `Gentle` from `training/local.py`, a `TRAINER` seam, `register_job_kinds`, module added to `execution/jobs._KIND_MODULES`; `start()` refuses a set under a threshold in words. Trains in process from the stock pipeline or `spacy.blank`, stops on validation score with patience, keeps the best, lands a folder at the path `llm/local_models.spacy_pipeline_path(name)` reads (MODELS_BASE/spacy/<name>-<SPACY_PIPELINE_VERSION>, needs config.cfg) with a card.json naming set sha, base, seed and scores. Test: tests/unit/knowledge/test_spacy_names_trainer.py (a twelve-page fixture trains on CPU, loads by its pin through `knowledge/spacy_ner._stored_path`, card holds set, base and scores; a small set is refused in words).
3. `recipes/jobs.DISTIL["find-names-tag-words"]` and the `train_offers.WAYS` sentence: do NOT add a new action or route (it would need entries in the pinned known-gap files, which workers may not edit; the pinned-check rung goes red). Edit the sentences only to say what is true; read tests/unit/recipes/test_train_offers_5660.py first.
4. Update the spec's two behaviours (GAP to OK or PARTIAL with Built / Not built notes) and the Tests line of Step 8.4; run `python3 scripts/regen_engine_embed_filelist.py`.
5. Then rebase onto origin/integration (it was up to date at the last check), run guards (`python3 scripts/check_undo_coverage.py`, `check_endpoint_coverage_matrix.py`, `check_dead_files.py`, `check_folder_organization.py`), ruff, and print DONE.

## How to run
- Tests: `cd fichero-server && FICHERO_LIBRARY_ALLOWED_ROOTS=/Users/Shared/fichero-worker PYTHONPATH=src /Users/Shared/fichero-worker/venv/bin/python -m pytest <files> -q -p no:cacheprovider` (without the env var the client fixture gets 403 from the tmp library path). spaCy is in that venv.
- Contract regeneration, only if a response model changes: `FICHERO_PYTHON_BIN=/Users/Shared/fichero-worker/venv/bin/python PYTHONPATH=fichero-server/src:fichero-cli/src:fichero-mcp/src ./fichero-server/scripts/sync_openapi_schema.sh` (about 6 minutes).
- Commit messages go in a file under /Users/Shared/fichero-worker/kg-confidence-and-provenance/ (writes to /tmp are refused); `git commit -F`.

## Do not
- Edit scripts/*_known_gaps.json (pinned). Do not rebase onto main (the land branch is origin/integration).
- Use the shared stash command, xcodebuild, or the Xcode Python 3.9 (no pytest).
- Add a Swift file under fichero/fichero/Models (folder guard) or an unused type (dead-file guard).
