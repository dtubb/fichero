## Fichero rules (every step; the brief does not repeat them)

- If a pinned derivation changes (test_derivation_version), re-pin it in the SAME commit.
- Whenever you add a tool, a workflow node or a route, run the generators in the same commit: the capability reference (scripts/generate_capability_reference.py), the OpenAPI and MCP files (the official tool, docs/contributor_manual/agents/handoff.md, "Contract regen"); a stale one fails the ready check.
- Run scripts/check_test_assertions.py and ruff on changed files; if routes/contract change, regenerate with the official tool (docs/contributor_manual/agents/handoff.md, "Contract regen"), never hand-merge generated files; a new engine .py file -> scripts/regen_engine_embed_filelist.py.
- Test through the real route/action, not only the helper (a helper-only test passed once while the route 500'd).
- A commit that builds a spec behaviour carries the trailer line `Behaviour: <id>`, and in the same step you edit the spec bullet before DONE (edit the spec bullet in the step: its status tag, a Built note, the test path). The landing only marks [OK] after landing; a Behaviour trailer with an unchanged bullet is refused before the review.
- Before writing a function, type or config, search for an existing implementation before writing one, and extend it.
- Before DONE, `bash scripts/lane_ready_check.sh --no-guards HEAD` prints READY and the guards your diff touches (scripts/check_*.py) pass; the loop runs both on your DONE and sends a red one back.
- The known-gaps lists never grow for new work: fix the gap instead. Changing an existing test, a check script or harness.toml is not: say WAITING: <why the change is needed> and stop.
- If the step cannot be done because another step or issue has not landed, end your turn with the exact line `BLOCKED: <lane/step or #issue>: <what is missing>`. The step is set aside and taken up again; no person is asked. WAITING is only for a question a person must answer.
