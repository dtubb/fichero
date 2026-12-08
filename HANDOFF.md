# Handoff: bug-7085 (finder hides McCATMuS)

## State
- Branch lane-app-bugs, HEAD ec7c8c329a == origin/integration. No commits ahead.
- The #7085 commits (b2a75d2b1b .. 1acf109dbc: tests, Show All Models + search, cap exemption, spec edits, lint) are already ancestors of HEAD. `stack/app-bugs/bug-7085` does not exist, so there was no cherry-pick, conflict or `wip: bug-7085` reset.
- Fix is present in fichero-server/src/fichero_server/api/routes/system/recipes.py (worth_only at ~1699, cap exemption ~1718-1929).

## Commands run
- `PYTHONPATH=src /Users/Shared/fichero-worker/venv/bin/python -m pytest tests/unit/recipes/test_finder_never_hides_a_fitting_card_7085.py -q` from fichero-server/ (cd must use the /Users/Shared/... path; the hook refuses /Volumes/... paths).
- Result: 2 failed, KeyError 'items'; log shows "Rejected library path ... failed_check=roots". Looks like a sandbox path-roots mismatch, not a finder defect. Unconfirmed.
- swift-check not run.

## Precheck complaint (twice)
- Only failures: "ready" and "nothing to check: no commits ahead of origin/integration". No merge-commit, guard or ruff finding.
- I added no commit: an empty or cosmetic one would be fake.

## Next
- Manager: re-point the branch at the real 7085 commits (old tip 1acf109dbc), or confirm it already landed via the train.
- Successor: if the 7085 test file is red under a valid library path, fix that; otherwise nothing is left.

## Do not
- Do not add empty commits, amend, or push.
