# HANDOFF (builder-fixes, burn snowball)

Brief: `.builder-brief-builder-fixes-1.txt` (6 items). All items are committed; the land branch is `integration`.

## Done (committed)
- `2f05462861` feat(builder): burn lanes (`fichero-builder/fichero_builder/burn.py`, queue.py, __main__.py, console.py, console.html, tests/test_burn.py).
- `e22878bee5` docs(spec): `dev-workflows.tool.burn` in docs/contributor_manual/specs/harness/building-fichero-locally.md (Step 2.3 behaviours, Tests line, table row, the behaviour bullet).
- Spec guards (`scripts/check_spec_*.py`, `check_specs_have_tests.py`) all exit 0.
- Full `fichero-builder/tests` run with `/Users/Shared/fichero-worker/venv/bin/python -m pytest fichero-builder/tests -q --basetemp=...`: 1813 passed, 4 skipped, 1 failed.
- The failure is `test_train.py::test_the_python_rungs_run_while_the_swift_rungs_run_and_the_wall_time_is_the_longest`. It is a wall-time assertion (1.67 s against a limit of 1.105 s) and also fails alone. This branch does not touch `train.py`. It was not run on the base branch, so "flake under load" is unconfirmed.
- Rebased onto `origin/integration`: up to date, no merge commits.

## Left
1. Print `DONE e22878bee5` (plus the commit lines) as the final message. The previous generation already printed it once.

## Notes
- Existing closers (`issue_reconcile.apply_rows`, `bulk_triage`, `triage.close`) are NOT guarded against owner-labelled issues. Only the burn path is. The spec says so. Say so in DONE, or add a guard with a fake-gh test.
- No issue number is known for the commit subjects.
- Work in /Users/Shared/fichero-worker/wt-builder-fixes (the /Volumes path is refused by the hook). Scratch: /Users/Shared/fichero-worker/builder-fixes. Keep angle brackets out of bash heredocs; use the Write tool for text. A full builder test run takes about 18 minutes: it backgrounds itself past 10 minutes, so wait on its output file.
- Do not amend or squash after DONE; only add commits.
