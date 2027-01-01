# Recipe step `correct` — Review the reading — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: BROKEN.** Broken: a relative `files/4_/...` path opened one page of four (#8504); also exposed to #8499.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Review the reading. Workflow: Review the Reading. Node: r1, r3 (`transcribe_review`), reference-search. Owner code: `transcribe_review.py`.
- Inputs in the source model: a page and its reading. Outputs: a review artifact and lines.
- Image lookup today: `inputs["files"]` from the workflow (`transcribe_review.py:494`), then `Image.open(page.path)` (`:372`): not the reader's lookup.
- Model today: `_override`; the unsure-line variant by `review_certainty_bar`. Limits today: `lines_per_request_for(model) or LINES_PER_CALL`.
- Tests today: `fichero-server/tests/unit/recipes/test_review_follows_script_language_and_date_6128.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.correct.does-its-job` [BROKEN] (#8504) — given a page and its reading, the step writes a review artifact and lines into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_review_follows_script_language_and_date_6128.py`.
- `step.correct.page-image-is-resolved` [BROKEN] (#8504) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Built: `process_vision` (`workflows/tools/vision_base.py`) sends a page's stored image whenever the lookup finds one, and `MissingPageImage` fails the page with "missing image" when it does not. Test: `fichero-server/tests/unit/workflows/test_review_resolves_page_image_8504.py`.
- `step.correct.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: test_step_correct_contract_8508 (to write).
- `step.correct.lines-per-call-from-the-model-card` [BROKEN] (#8504) — lines per call are limited by the model card's `max_images_per_prompt` through `step.shared.batching`, not by `LINES_PER_CALL` or `MAX_LINES_PER_CALL`; a call over a provider limit splits and retries once. Test: test_step_correct_contract_8508 (to write).
- `step.correct.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.correct.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: test_step_correct_contract_8508 (to write).
- `step.correct.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: test_step_correct_contract_8508 (to write).
- `step.correct.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: test_step_correct_contract_8508 (to write).
- `step.correct.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running correct". Test: test_step_correct_contract_8508 (to write).
- `step.correct.takes-the-guide` [GAP] (#9567) — each review pass takes the resolved guide's rules for review, one pass per group of sections that has rules, is asked about named lines and failed checks, and proposes without rewriting the page (`guides.steps.take-the-resolved-guide` in `reading/reading-guides.md`). Test: test_each_step_kind_sends_its_part_of_the_guide (to write).

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_review_follows_script_language_and_date_6128.py`.
- To add: test_step_correct_contract_8508 (to write) covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
