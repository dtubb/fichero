# Handoff: app-bugs lane (generation 4 -> 5)

## State
- Branch lane-app-bugs, based on origin/integration (the land branch; never rebase onto main), no merge commits. Rebase onto origin/integration was a no-op in generation 4.
- #7085 fix is in the history (recipes.py worth_only / cap exemption). #6588 provider views done up to 65fdff1f7c.
- Generation 4 added no code. Ran: scripts/check_agent_commits_authored_as_claude.py -> OK.

## WAITING (maintainer ruling needed)
- Remaining #6588 items: sidebar rows for defaults, downloads and clusters. Spec 26d4b7e669 keeps the old Settings provider code until those rows exist, and they have no acceptance text. Do not start without a ruling.

## Not verified
- tests/unit/recipes/test_finder_never_hides_a_fitting_card_7085.py: 2 failed (KeyError 'items'), log shows "Rejected library path ... home=/Volumes/FicheroDev/home/fichero-worker failed_check=roots". Same with --basetemp=/Users/Shared/fichero-worker/app-bugs/bt. Likely the library path roots check rejects tmp paths outside the worker home; unconfirmed. Next try: basetemp under /Volumes/FicheroDev/home/fichero-worker, or read the roots check in fichero_server/api/main.py near line 244.
  Run from fichero-server/: `PYTHONPATH=src /Users/Shared/fichero-worker/venv/bin/python -m pytest <file> -q`.
- swift-check not run. The second guard named in generation 2 notes was never identified; find it in scripts/ if needed.

## Next
- If no ruling: `git fetch origin && git rebase origin/integration`, re-run guards, print DONE with the WAITING list.

## Do not
- No empty commits, amend, push, or rebase onto main.
