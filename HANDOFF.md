# Handoff: step 1.5 (#7253), branch lane-undo-trash-rollback
Commits: 7509b2e6b6 (TrashStore.documents), 88d9b879ca (folder view routing, read-only gates, TrashPane deleted),
ef016b2c67 / 2a2ced9d3a (spec line), then the citation fix commit (head).
Swift written without a build; tests in TrashStoreTests.swift not run.
Open: scripts/check_spec_acceptance.py vs check_spec_citations.py disagree on line 130 (acceptance text cites the deleted
TrashPane.swift path). Fixed with a Spec-change trailer (manager ruling = step 1.5 answer). Re-run both guards with
/Users/Shared/fichero-worker/venv/bin/python scripts/<name>.py; if acceptance still fails, the trailer must be on the commit
that changed the line.
Not built: Trash columns, delete-one-for-good (no engine route), Reader check. No Preview Trash branch exists (grep shown in spec).
Do not amend after DONE; add commits only.
