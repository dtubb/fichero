# Recipe step `find-where-readers-disagree` — Find where readers disagree — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: OK.** Not examined in depth; read as working.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Find where readers disagree. Workflow: none (stage `read`). Node: none. Owner code: stage `read`.
- Inputs in the source model: readings. Outputs: flags.
- Image lookup today: none (text only).
- Model today: none. Limits today: not applicable.
- Tests today: `fichero-server/tests/unit/recipes/test_find_where_readers_disagree_step_5665.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.find-where-readers-disagree.does-its-job` [OK] (#8508) — given readings, the step writes flags into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_find_where_readers_disagree_step_5665.py`.
- `step.find-where-readers-disagree.reads-no-image` [OK] (#8508) — the step reads no page image, so `step.shared.page-image` does not apply to it.
- `step.find-where-readers-disagree.model-none` [OK] (#8508) — the step runs no model, so no chooser is offered and no price is asked.
- `step.find-where-readers-disagree.no-cap` [OK] (#8508) — the step makes no cloud call, so no cap applies.
- `step.find-where-readers-disagree.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_find_where_readers_disagree_contract_8508.py`.
- `step.find-where-readers-disagree.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_find_where_readers_disagree_contract_8508.py`.
- `step.find-where-readers-disagree.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_find_where_readers_disagree_contract_8508.py`.
- `step.find-where-readers-disagree.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running find-where-readers-disagree". Test: `fichero-server/tests/unit/recipes/test_step_find_where_readers_disagree_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_find_where_readers_disagree_step_5665.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_find_where_readers_disagree_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
