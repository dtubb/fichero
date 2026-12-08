# Handoff: step runs-file-by-file-7224 (branch lane-activity)

## State
All items are committed. Head before this file: b6b6abf06d, rebased on origin/integration.

- b6b6abf06d test(activity): fixes the two reds from train-20261207-140447.
  - ActivityPaneStepOutlineRunTests.midStep: file ids are "read|file:b" (files(of:) ids a file under its step), not "run|file:b".
  - ActivityBottomPanelTests.figures: the Runs tab line is now "N pages done by these runs" (ActivityPane.pagesDoneByRuns); fixture row "r" is a .run with done 30, total 90.

## Commands run
- `PYTHONPATH=fichero-server/src /Users/Shared/fichero-worker/venv/bin/python -m pytest <files> -q -p no:cacheprovider`, from the worktree root (the hook refuses cd into fichero-server).
  - test_three_file_run_outline_7224.py: pass.
  - test_remote_run_in_activity_to_spec.py (paired-mac test): fails here with 403 library_outside_allowed_locations (temp library outside the engine's allowed roots, at login). Not run on the base, so not known to be a base red. No change made; this step only adds job-tree fields.
- Swift tests were NOT run (workers cannot build). Both fixes come from reading the code; the builder's swift-tests rung is the check.

## Not to do
- Do not amend or squash; add commits only.
- Do not edit the paired-mac test or the server for the whole-tests red without evidence it fails on the base too.
- Commit with `git commit -a -F <file>` once; the hook rejects a message with no Written-By trailer.
