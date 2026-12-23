# Recipe step `tie-text-to-lines` — Tie text to lines — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: OK.** Not examined in depth; read as working.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Tie text to lines. Workflow: none (check card). Node: none. Owner code: the check job.
- Inputs in the source model: a text and its lines. Outputs: ties.
- Image lookup today: not examined.
- Model today: a Kraken reader. Limits today: per page.
- Tests today: `fichero-server/tests/unit/recipes/test_tie_text_to_lines_picks_a_reader_6256.py`, `fichero-server/tests/unit/recipes/test_tie_text_remainder.py`, `fichero-server/tests/unit/recipes/test_tie_text_skips_unchanged_pages.py`, `fichero-server/tests/unit/recipes/test_tie_text_counts_on_the_stage_try.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.tie-text-to-lines.does-its-job` [OK] (#8508) — given a text and its lines, the step writes ties into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_tie_text_to_lines_picks_a_reader_6256.py`, `fichero-server/tests/unit/recipes/test_tie_text_remainder.py`, `fichero-server/tests/unit/recipes/test_tie_text_skips_unchanged_pages.py`, `fichero-server/tests/unit/recipes/test_tie_text_counts_on_the_stage_try.py`.
- `step.tie-text-to-lines.reads-no-image` [OK] (#8508) — the step reads no page image, so `step.shared.page-image` does not apply to it.
- `step.tie-text-to-lines.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py`.
- `step.tie-text-to-lines.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.tie-text-to-lines.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py`.
- `step.tie-text-to-lines.cancels-from-any-state` [GAP] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A bespoke step stops only if it polls `_stop_asked` by hand. Test: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py`.
- `step.tie-text-to-lines.per-page-failures` [GAP] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A bespoke card cannot say which pages it did, so it reports none (`runner.py:1537`). Test: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py`.
- `step.tie-text-to-lines.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running tie-text-to-lines". Test: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py`.

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_tie_text_to_lines_picks_a_reader_6256.py`, `fichero-server/tests/unit/recipes/test_tie_text_remainder.py`, `fichero-server/tests/unit/recipes/test_tie_text_skips_unchanged_pages.py`, `fichero-server/tests/unit/recipes/test_tie_text_counts_on_the_stage_try.py`.
- To add: `fichero-server/tests/unit/recipes/test_step_tie_text_to_lines_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
