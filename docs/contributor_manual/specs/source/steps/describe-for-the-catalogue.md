# Recipe step `describe-for-the-catalogue` — Describe for the catalogue — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: PARTIAL.** A bespoke card: failure is all or nothing (`_did_no_page`), and no doing-words.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Describe for the catalogue. Workflow: none (bespoke card). Node: none. Owner code: `recipes/runner.py` `_run_card` and the card's own module.
- Inputs in the source model: text. Outputs: catalogue records.
- Image lookup today: none (text).
- Model today: `_override` branches in `start.py:665-682`. Limits today: its own loop.
- Tests today: none by name.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.describe-for-the-catalogue.does-its-job` [PARTIAL] (#8508) — given text, the step writes catalogue records into the source model and records nothing else. Planned test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.
- `step.describe-for-the-catalogue.reads-no-image` [OK] (#8508) — the step reads no page image, so `step.shared.page-image` does not apply to it.
- `step.describe-for-the-catalogue.model-by-ref` [GAP] (#8508) — the card's model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS`, not from its own `start.py` branch. Test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.
- `step.describe-for-the-catalogue.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.describe-for-the-catalogue.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.
- `step.describe-for-the-catalogue.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.
- `step.describe-for-the-catalogue.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.
- `step.describe-for-the-catalogue.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running describe-for-the-catalogue". Test: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py`.

## Tests

- Existing: none by name.
- To add: `fichero-server/tests/unit/recipes/test_step_describe_for_the_catalogue_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
