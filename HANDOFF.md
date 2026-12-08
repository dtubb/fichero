# Handoff: the 5-part section (steps 1.4 to 1.8), state at this head

Brief: `.builder-brief-audited-action-layer-grep.txt` in the worktree root. Branch `lane-audited-action-layer`. No push. DONE not yet printed.

## Commands that work (the hook refuses `cd` to a subdirectory and Write under the /Volumes path; use /Users/Shared/fichero-worker/wt-audited-action-layer)

    cd /Users/Shared/fichero-worker/wt-audited-action-layer/fichero-server
    export GIT_CONFIG_GLOBAL=/Users/Shared/fichero-worker/audited-action-layer/gitconfig OMP_NUM_THREADS=2 PYTHONPATH=src \
      FICHERO_LIBRARY_ALLOWED_ROOTS=/Volumes/FicheroDev/fichero-worker:/Users/Shared/fichero-worker
    /Users/Shared/fichero-worker/venv/bin/python -m pytest <one file> -q --basetemp=/Users/Shared/fichero-worker/bt-x -p no:cacheprovider

Without FICHERO_LIBRARY_ALLOWED_ROOTS the route tests get 403. ruff: /Users/Shared/fichero-worker/bin/ruff check <files>.
Commit messages: write to a file in /Users/Shared/fichero-worker/audited-action-layer/, git commit -F, last line
`Written-By: Claude Sonnet 5.5 using Claude Code using Fichero Builder`, no Co-Authored-By.

## Part 1.4 (#4831): partly done, the rest is WAITING

- 2fff948f89: refresh_external_authority, delete_trained_model, verify_prediction are `by-design` in scripts/routes_action_layer_allowlist.json
  (cache / on-disk PyKEEN store, no library row); a test pins the real allowlist. The guard reports 3 violations, 8 by-design.
- Left: rebuild_kg (kg/rebuild.py), train (kg/pykeen.py), apply_prediction_run (kg/predictions.py). The spec says they become job-shaped actions
  (the action records the start and the job id; the job works outside the write transaction). Not built: the routes' responses change from the
  result to a job id (CLI fichero-cli/src/fichero_cli/client.py:1934, generated CLI and Swift clients, EntityTypeMappingTests.swift list these paths),
  and a new TaskType plus queue handler (workflows/task_types.py, job_task_queue(...).create_task as in api/routes/workflow/tasks.py) would be needed.
  That is a response-contract and design choice: end with `WAITING: step 1.4 job-shaped rebuild_kg/train/apply_prediction_run: the response becomes a job id`
  unless a ruling exists. #4831 stays open (no `Fixes #4831`).

## Part 1.5 (#4084): done

- 321f1a22ec: audit_routes_outside_action_layer.py --check is a ratchet against scripts/routes_outside_action_layer_baseline.json (330 unreviewed
  handlers); 5 new tests in test_audit_routes_outside_action_layer.py. Spec bullet set to PARTIAL (4cdcc98f2a). Part of #4084 only (the 330 are not each classed).
- Part 1.8 deletes routes in api/routes/workflow/orchestration.py: remove their baseline entries in the same commit (a stale entry fails the ratchet).

## Part 1.6 (#4435): done

- 6343c042d3: action research.browser_save in api/routes/research/tools.py (inverse document.delete); the route builds its context in its body
  (action_context(http, library_path, None, None)); the OpenAPI operation equals tests/contracts/openapi.json; test
  test_a_browser_save_writes_one_audit_row_and_its_inverse_takes_the_document_back. Has `Behaviour: audit.research-source-actions` and `Fixes #4435`.
  Capability reference and contract checks showed no change.

## Part 1.7 (#7231): not started; analysis in scratch

Target: scripts/check_undo_coverage.py refuses a baseline reason that is the generic "no undo registration in current tree"
(280 entries in scripts/check_undo_coverage_known_gaps.json end with it, 5 of them "pre-existing drift ..."). Test first in
fichero-server/tests/unit/scripts/test_check_undo_coverage.py (new case: the guard refuses the generic reason; every real baseline reason passes).
Plan: re-reason the 280 by script, from facts only:
- the handler's own body calls registry.invoke("<action>") and the action is undoable with an invert: "undoable in the engine (`<action>`, audited, with an inverse); the app registers no undo for it yet";
- the action is registered undoable=False: "audited, registered not undoable (`<action>`); no reason for the missing inverse is recorded yet";
- no registry.invoke( in the handler's own body: "unclassed: the handler calls no `registry.invoke(` in its own body, so it writes no audit row and has no inverse; its class is owed (#4084)".
Scratch script /Users/Shared/fichero-worker/audited-action-layer/s/analyse.py maps operationId to handler by an AST scan
(refined run: 94 invoke, 179 bare, 6 ambiguous, 1 no match = POST /api/documents/import, which has no operationId in the scan; the run takes over 2 minutes: run it in the background and write its out.json before using it).
The 7 unmapped need a hand look (DELETE /api/projects/{project_id} and DELETE /api/research/projects/{project_id} have two same-named delete_project handlers, one invokes research.project.delete). Never claim "read-only" for an entry without a probe.
The guard should print the count of "unclassed" reasons. The spec bullet stays PARTIAL while any unclassed entry remains; `Fixes #7231` only if none remain.

## Part 1.8 (#7230): not started

Fold the agent-write policy into registry.invoke for a model actor, the decision on the ActionAudit row; delete /api/agents/write*,
/api/policies/orchestration* (api/routes/workflow/orchestration.py, llm/orchestration_policy.py, agent_write_audit), then regenerate the OpenAPI/MCP/CLI
contracts (harness.toml [check] regen / rebake; AGENTS.md "Contract regen"), the capability reference, and scripts/regen_engine_embed_filelist.py if a .py file is added.
Tests first in fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py: a holding rule stops a model actor's action in registry.invoke, the decision is
on the audit row, the submit/approve/audit routes are gone. Large (contracts, Swift callers); if it cannot be done without a guess, say WAITING naming only it.

## At the end

py-check in the foreground, `git fetch origin && git rebase origin/<land branch the brief names>`, then print `DONE <sha>` once (plus the WAITING lines).
HANDOFF.md is untracked: do not commit it. Do not: delete a test, push, overwrite audited-action-layer-part2, hand-edit a generated file.

## Update after the train red (swept at head 25436df078)

Commits added on this branch since the lines above:
- 12665a09c5 lowered the swallowed-exception baseline for delete_entity_impl from 2 to 1 (test_the_baseline_is_not_stale; seam file 8 passed).
- 25436df078 moved the AuthoritySnapshot import in tests/unit/api/test_routes_entity_curation.py to module level (ruff F821 from py-check).

Open, not fixable by a worker:
- The pinned guard "diff deletes or weakens existing tests" flags test_mutation_log_names_its_actor.py, test_routes_entity_curation.py and kg/test_mutations.py. The removed tests covered MutationLog rows and POST /api/kg/mutations/{id}/undo, which #7228 deletes. It needs the maintainer's ruling (approve the removal, or name tests to port to ActionAudit undo). I wrote WAITING for it; do not rename tests to hide the removal.
- /Users/Shared/fichero-worker/bin/swift-check has a shell syntax error at line 14, so the 41 changed Swift files are not compiled. Report it; do not edit the script.
- py-check: only base-red guards remain (check_docs_paths, check_engine_imports_bundled, check_file_placement); leave them.
- After the AuthoritySnapshot import change, 6 of 10 authority tests in test_routes_entity_curation.py failed with "Rejected library path" for my --basetemp under bt-ec. Probably the temp location; not checked on the base. Re-run with a basetemp the library roots accept.

Do not: push, delete a test, force-move audited-action-layer-part2, amend after DONE.

## Note from the generation that read the old (steps 1.2/1.3) handoff

That generation made no commits and no changes. It tried `git rebase origin/main` and aborted it: origin/main is not this
branch's base (298 commits apart), so do not rebase onto it. The brief you follow must name the land branch; if it does not, ask the builder.

## Update: step 1.2 (#7228) red-fix round

- Commits of this round (on top of the #7228 core): `22a686d07c` spec line of `audit.one-log-not-two` no longer cites the
  deleted `api/routes/kg/mutations.py` (carries a `Spec-change:` trailer naming "the manager"; no ruling file was found,
  so the maintainer should confirm); `8d4f728a76` `_citation_debt.json` missing_file 212 -> 211.
  `check_spec_acceptance.py` and `check_spec_citations.py` pass at that head.
- The branch head has since moved (later commits for #7231, #4435 and others are on it); the working tree also has
  uncommitted and staged edits to the undo-coverage guard and allowlist files that are NOT part of this round. I did not
  touch or commit them.
- BLOCKED: the ladder's pinned-checks rung reports "the diff deletes or weakens existing tests" for
  `fichero-server/tests/unit/api/test_mutation_log_names_its_actor.py`,
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`,
  `fichero-server/tests/unit/kg/test_mutations.py`. The rule is `weakened_tests` in the pinned `pipeline/checks.py`: a
  removed test function, fewer `assert`s or more skips per file. These removals cover behaviour this step deletes (the
  `/api/kg/mutations` list/undo route, the `created_by` call-site guard). The red ends in `needs-maintainer`; a worker has
  no way to clear it except `approve-checks` by the maintainer. I did not read the `test_routes_entity_curation.py` diff.
- Do not: rewrite assertions just to keep test names and assert counts (that games the check). Ask the maintainer to
  approve the removals, or to name tests to keep.
- Not run: ruff on the changed files, merge-commit check after the head moved (`git log --merges origin/integration..HEAD`
  was empty earlier).
