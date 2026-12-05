# Handoff: builder-fixes (generation 2 -> 3)

## Items
- Brief: `builder milestone <name> --spec ...` must split an over-cap brief (cap 120 lines) into smaller clusters, print one REFUSED line and exit non-zero on any remaining refusal (never a traceback), and resolve `--spec` against `--repo-dir`. Test with a fake 30-issue milestone.
- State: committed. Head `6641aad889`.
  - `17d63e2836` fix(builder): milestone splits over-cap brief, one REFUSED line, `--spec` against `--repo-dir`
  - `496be53772` refactor(builder): the over-cap split goes through the one `split_parts`, one fetch per issue
  - `6641aad889` docs(spec): `dev-workflows.tool.milestone`

## Commands run
- `python -m pytest tests/test_milestone_verb.py -q` in `fichero-builder`: 23 passed.
- Not run: the full project checks, lint, and a separate check of the 30-issue case.

## Decisions and caveats
- No HANDOFF.md existed at the start of generation 2; the item list came from `.builder-brief-builder-fixes-1.txt` and `-grep.txt` (same text).
- The brief names no land branch. `git rebase origin/main` replayed 475 commits, so it was undone with `git reset --hard ORIG_HEAD`. The branch sits on the train merge `55d32fcd66`.

## Do not
- Do not rebase onto `origin/main`. Get the land branch name from the builder first.
- Do not amend or squash after the first DONE.

## Next
- Ask the builder for the land branch, then `git fetch origin && git rebase origin/<it>`.
- Run lint and the guards for `fichero-builder`, then print DONE with the head sha.
