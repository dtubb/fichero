# Recipe step `find-regions` — Find regions — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: OK.** Works. Its second image path (`doc.path`) goes when `resolve_page_image` lands.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Find regions. Workflow: none (bespoke card). Node: none. Owner code: `recipes/regions.py`.
- Inputs in the source model: a page. Outputs: regions.
- Image lookup today: `media.current_image.current_page_image` (`regions.py:175`) and also `doc.path` (`regions.py:235`).
- Model today: pin kraken or yolo (`start.py:683`). Limits today: per page.
- Tests today: `fichero-server/tests/unit/recipes/test_find_regions_inside_page.py`, `fichero-server/tests/unit/recipes/test_regions_one_pass_5689.py`, `fichero-server/tests/unit/recipes/test_regions_step_waits_and_counts_pages_5685.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.find-regions.does-its-job` [OK] (#8508) — given a page, the step writes regions into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_find_regions_inside_page.py`, `fichero-server/tests/unit/recipes/test_regions_one_pass_5689.py`, `fichero-server/tests/unit/recipes/test_regions_step_waits_and_counts_pages_5685.py`.
- `step.find-regions.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.
- `step.find-regions.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.
- `step.find-regions.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.find-regions.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.
- `step.find-regions.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.
- `step.find-regions.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.
- `step.find-regions.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running find-regions". Test: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_find_regions_inside_page.py`, `fichero-server/tests/unit/recipes/test_regions_one_pass_5689.py`, `fichero-server/tests/unit/recipes/test_regions_step_waits_and_counts_pages_5685.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_find_regions_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
