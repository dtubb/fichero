# Recipe step `prepare-the-image` — Prepare the image — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: OK.** Works; its `_resolve_abs_path` is the nearest thing to the shared helper.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Prepare the image. Workflow: none. Node: none. Owner code: `recipes/prepare_suggest.py`.
- Inputs in the source model: a page. Outputs: a prepared rendition.
- Image lookup today: `prepare_suggest._page_image` into `_resolve_abs_path` (`prepare_suggest.py:111`).
- Model today: none. Limits today: per page.
- Tests today: `fichero-server/tests/unit/recipes/test_prepare_images_step.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.prepare-the-image.does-its-job` [OK] (#8508) — given a page, the step writes a prepared rendition into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_prepare_images_step.py`.
- `step.prepare-the-image.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py`.
- `step.prepare-the-image.model-none` [OK] (#8508) — the step runs no model, so no chooser is offered and no price is asked.
- `step.prepare-the-image.no-cap` [OK] (#8508) — the step makes no cloud call, so no cap applies.
- `step.prepare-the-image.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py`.
- `step.prepare-the-image.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py`.
- `step.prepare-the-image.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py`.
- `step.prepare-the-image.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running prepare-the-image". Test: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_prepare_images_step.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_prepare_the_image_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
