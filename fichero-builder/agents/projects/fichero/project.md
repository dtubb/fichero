## Fichero rules (every step; the brief does not repeat them)

- If a pinned derivation changes (test_derivation_version), re-pin it in the SAME commit.
- Whenever you add a tool, a workflow node or a route, run the generators in the same commit: the capability reference (scripts/generate_capability_reference.py), the OpenAPI and MCP files (the official tool, AGENTS.md ~134); a stale one fails the ready check.
- Run scripts/check_test_assertions.py and ruff on changed files; if routes/contract change, regenerate with the official tool (AGENTS.md ~134), never hand-merge generated files; a new engine .py file -> scripts/regen_engine_embed_filelist.py.
- Test through the real route/action, not only the helper (a helper-only test passed once while the route 500'd).
- A commit that builds a spec behaviour carries the trailer the brief rules name, and in the same step you edit the spec bullet before DONE (edit the spec bullet in the step: its status tag, a Built note, the test path). The landing only marks [OK] after landing; a Behaviour trailer with an unchanged bullet is refused before the review.
- Before writing a function, type or config, search for an existing implementation before writing one, and extend it.
- Before DONE, `bash scripts/lane_ready_check.sh --no-guards HEAD` prints READY (the pinned verdict `builder done` gives is `--pinned <dir>`) and the guards your diff touches (scripts/check_*.py) pass; the loop runs both on your DONE and sends a red one back.
- The known-gaps lists never grow for new work: fix the gap instead. Changing an existing test, a check script or harness.toml is not: say WAITING: <why the change is needed> and stop.
- If the step cannot be done because another step or issue has not landed, end your turn with the exact line `BLOCKED: <lane/step or #issue>: <what is missing>`. The step is set aside and taken up again; no person is asked. WAITING is only for a question a person must answer.

## Checks your branch must pass

The reds workers hit most often; check each before DONE.
- diff-bound: at most 40 files and 2500 changed lines vs origin/integration. Rebase first (a stale base inflates it); if still over, land a first self-contained piece (tests with their code) and name what is left for part 2.
- spec-touched: if you change a file or test that a spec behaviour bullet names (path:line, path::test), update that bullet in the same branch.
- guards: run `builder-try --guards` before DONE. The size ratchet (scripts/check_python_file_size_ratchet_baseline.json) means a listed file may not grow: split or trim instead. A baseline entry may only be lowered, for a file you shrank; on a rebase conflict in a baseline take the lower number.
- pinned files (harness.toml, conftest.py, guard scripts and their baselines, the builder's test_train.py): the checks run integration's copy, not yours. Change one only when the issue is that change, and say so in DONE.
- red-on-base: a test that is also red on origin/integration is not yours; name it in DONE and move on. Never weaken or delete it.
- ready: `bash scripts/lane_ready_check.sh --no-guards HEAD` must print READY in your worktree (lint on changed files, imports).
