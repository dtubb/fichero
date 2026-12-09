# Handoff: app-bugs lane (generation 3 -> 4)

## State
- Branch lane-app-bugs, based on origin/integration (the land branch; never rebase onto main), 13 commits ahead before this one, no merge commits.
- #7085 fix is already in the history (recipes.py worth_only / cap exemption). #6588 provider views done up to 65fdff1f7c.
- Generation 3 added no code. Ran: scripts/check_agent_commits_authored_as_claude.py -> OK. ruff: no .py files in the diff.

## WAITING (maintainer ruling needed)
- Remaining #6588 items: sidebar rows for defaults, downloads and clusters. Spec 26d4b7e669 keeps the old Settings provider code until those rows exist, and they have no acceptance text. Do not start without a ruling.

## Not verified
- The second guard named in generation 2 notes was never identified; find it in scripts/ if needed.
- tests/unit/recipes/test_finder_never_hides_a_fitting_card_7085.py was red (KeyError 'items', "Rejected library path ... failed_check=roots"), probably a sandbox path-roots mismatch. Unconfirmed. Run from fichero-server/ with the /Users/Shared/... path: `PYTHONPATH=src /Users/Shared/fichero-worker/venv/bin/python -m pytest <file> -q`.
- swift-check not run.

## Next
- If no ruling: `git fetch origin && git rebase origin/integration`, re-run guards, print DONE with the WAITING list.

## Do not
- No empty commits, amend, push, or rebase onto main.
