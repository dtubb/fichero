# Handoff: bug-7085 (finder hides McCATMuS)

## State
- Branch lane-app-bugs, HEAD ec7c8c329a == origin/integration. No commits ahead.
- The #7085 commits (b2a75d2b1b .. 1acf109dbc: tests, Show All Models + search, cap exemption, spec edits, lint) are already ancestors of HEAD. `stack/app-bugs/bug-7085` does not exist, so there was no cherry-pick, conflict or `wip: bug-7085` reset.
- Fix is present in fichero-server/src/fichero_server/api/routes/system/recipes.py (worth_only at ~1699, cap exemption ~1718-1929).

## Generation 2 notes
- Land branch is origin/integration (NOT main). The branch is rebased on it and 11 commits ahead, head 9aae264aa1 before this commit.
  A rebase onto origin/main was tried by mistake and reset; never rebase onto main (generated contract-identity conflicts).
- Guards passed by hand on the mistaken tree; re-run both on the real tree before DONE.
- Every item under "Not done" is WAITING on a maintainer design call: the spec (26d4b7e669) keeps the old Settings provider code until
  defaults, downloads and clusters have sidebar rows, and those rows have no acceptance text. Do not start them without a ruling.
  If no ruling comes: re-run the guards, rebase on origin/integration, print DONE with that WAITING list.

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
