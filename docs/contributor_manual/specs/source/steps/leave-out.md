# Recipe step `leave-out` — Leave out — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: OK.** Works, and it is one of two steps that resume by page.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Leave out. Workflow: none (bespoke card). Node: none. Owner code: `recipes/leave_out.py`.
- Inputs in the source model: lines. Outputs: left-out marks.
- Image lookup today: its own `leave_out._open_image`, which reads a rendition `.path` (`leave_out.py:170,210`): the third lookup.
- Model today: none (own rules). Limits today: per page; notes each page finished (`page_finished`).
- Tests today: `fichero-server/tests/unit/recipes/test_leave_out.py`, `fichero-server/tests/unit/recipes/test_leave_out_account_in_the_run_status.py`, `fichero-server/tests/unit/recipes/test_leave_out_is_a_set_up_toggle.py`, `fichero-server/tests/unit/recipes/test_leave_out_reads_page_box.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.leave-out.does-its-job` [OK] (#8508) — given lines, the step writes left-out marks into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_leave_out.py`, `fichero-server/tests/unit/recipes/test_leave_out_account_in_the_run_status.py`, `fichero-server/tests/unit/recipes/test_leave_out_is_a_set_up_toggle.py`, `fichero-server/tests/unit/recipes/test_leave_out_reads_page_box.py`.
- `step.leave-out.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py`.
- `step.leave-out.model-none` [OK] (#8508) — the step runs no model, so no chooser is offered and no price is asked.
- `step.leave-out.no-cap` [OK] (#8508) — the step makes no cloud call, so no cap applies.
- `step.leave-out.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Leave Out already does this. Test: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py`.
- `step.leave-out.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py`.
- `step.leave-out.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py`.
- `step.leave-out.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running leave-out". Test: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_leave_out.py`, `fichero-server/tests/unit/recipes/test_leave_out_account_in_the_run_status.py`, `fichero-server/tests/unit/recipes/test_leave_out_is_a_set_up_toggle.py`, `fichero-server/tests/unit/recipes/test_leave_out_reads_page_box.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_leave_out_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
