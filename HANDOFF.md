# HANDOFF (branch step-5.1, parts 5.1 5.2 6.1 6.2 6.3)

Env: python /Users/Shared/fichero-worker/venv/bin/python, run from fichero-server with PYTHONPATH=src,
GIT_CONFIG_GLOBAL=/Users/Shared/fichero-worker/importer-spec/gitcfg, OMP_NUM_THREADS=2.
Use --basetemp under the /private/tmp scratchpad (a basetemp under the workroot makes the ingest path check refuse the folders).
Write each commit message to a NEW file (a stale file was reused once); BSD sed needs `sed -i ''`.

## Done
- 5.1: no twin thumbnail row at open; sync import.folder writes and ends its import row (Part of #7245); spec lines OK.
- 5.2: "Import of X stopped at n of m files" in the launch alert, Dismiss test, Swift one-item-list test (NOT RUN, no Swift build possible here); Fixes #7246 on the spec commit.
- 6.2: OriginalsStore.loadMissingOnce + Set lookup; relink reloads project-wide (Swift, NOT RUN); Fixes #6828 on the Swift commit.
- 6.1: spec line locate-folder-relinks-all -> OK only (summary sentence is built and tested). Part of #6733.
- 6.3: three tests, all pass on the base (Already built lines in the commit). Part of #5818.

## Left
- 5.1 held-queue-is-not-stalled stays PARTIAL and needs a ruling, report WAITING: (a) after Continue the count starts at 0 of the held pages, not at thumbnails made (jobs.continue_after_quit -> derivatives.arm_released_pages; which pages count as "made" is unspecified); (b) db/manager.py resume_pending_derivatives reads every pending Document whole.
- 6.1 not done: bookmark-followed (follow_bookmark called by nothing), retry-finds-and-relinks (Swift UI), sheet text "All N originals were found." (LocateOriginals.swift:81).
- 6.3: edit the spec line importer.missing-original-fails-in-words "Not built" text to cite the three new tests; keep PARTIAL unless the sandbox bookmark case is shown.
- Before DONE: git fetch origin && git rebase origin/integration; scripts/check_test_assertions.py and ruff on changed py files; py-check in the foreground.
- Final: DONE <sha>, WAITING for the 5.1 held-queue items, say the Swift tests were not run.
