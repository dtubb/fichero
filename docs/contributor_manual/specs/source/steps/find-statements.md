# Recipe step `find-statements` — Find statements — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: PARTIAL.** The workflow display name says SVO, against `test_no_svo_in_user_facing_strings.py`; no page-level resume. Its picture-and-statements design is in `kg/entities-things-and-places-1-picture-and-statements.md` (R51, R52).
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Find statements. Workflow: Extract SVO -> Claims (`extract-svo`). Node: extract-svo. Owner code: the statements job.
- Inputs in the source model: entities and a text. Outputs: claims.
- Image lookup today: none (text only).
- Model today: `_override`. Limits today: per page.
- Tests today: `fichero-server/tests/unit/recipes/test_find_statements_candidates_5637.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.find-statements.does-its-job` [PARTIAL] (#8508) — given entities and a text, the step writes claims into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_find_statements_candidates_5637.py`.
- `step.find-statements.reads-no-image` [OK] (#8508) — the step reads no page image, so `step.shared.page-image` does not apply to it.
- `step.find-statements.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py`.
- `step.find-statements.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.find-statements.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py`.
- `step.find-statements.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py`.
- `step.find-statements.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py`.
- `step.find-statements.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running find-statements". Test: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_find_statements_candidates_5637.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_find_statements_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
