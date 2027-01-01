# Recipe step `translate-transliterate-normalise` — Translate, transliterate or normalise — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: BROKEN.** Translate records no language on the reading (#8494, 74 failures in one log), and still shares one job with Normalise. Its own end-to-end design is `recipe-designer.md` section 6b.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Translate, transliterate or normalise. Workflow: Modernización (Spanish) for a level; Translate to English (Historical) (`paleo_translate_english`, `start.py:787`) for a language. Node: analyze (shown to the person as `modern`). Owner code: `recipes/start.py`, `recipes/stages.py:96`.
- Inputs in the source model: a page and its reading. Outputs: a reading at a level, or a `translation` reading.
- Image lookup today: `analyze` node.
- Model today: `_override`; the standalone `translate.json` and the `text_translate` tool took a record id as provider. Limits today: one run per level or per language.
- Tests today: `fichero-server/tests/unit/recipes/test_set_up_steps_5660.py`, `fichero-server/tests/unit/recipes/test_translate_into_reaches_the_run_6452.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.translate-transliterate-normalise.does-its-job` [BROKEN] (#8494) — given a page and its reading, the step writes a reading at a level, or a `translation` reading into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_set_up_steps_5660.py`, `fichero-server/tests/unit/recipes/test_translate_into_reaches_the_run_6452.py`.
- `step.translate-transliterate-normalise.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.translate-is-its-own-step` [BROKEN] (#8494) — Translate is a separate step with its own job; `WORKFLOW_FOR_JOB` and `stages.py:96` no longer share one job with Normalise. One translator remains (`step.shared.one-translator`). Test: `fichero-server/tests/unit/recipes/test_translate_into_reaches_the_run_6452.py` plus a run-to-reading test.
- `step.translate-transliterate-normalise.reading-records-its-language` [BROKEN] (#8494) — a translation reading records the language it was translated into (`designer.translate.one-reading-per-language`, `source/recipe-designer.md`). Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.provider-from-the-run-not-a-record-id` [PARTIAL] (#8494) — the provider is resolved by `step.shared.model-ref`; a record id is never passed as a provider. Test: `fichero-server/tests/unit/workflows/test_translate_model_record_8494.py`. Built (#8494): a bare 32-hex saved-model id in the provider slot is read as the model profile it names (`workflows/model_record.py`, used by `workflows/builder.py` and `workflows/validation.py`), so the translate tool calls that record's provider and model; a record that no longer exists fails the step with "the model chosen for this step is missing ... Choose a model for this step again in its settings", naming the step. Still open: `step.shared.model-ref` (one resolver for every tool).
- `step.translate-transliterate-normalise.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.translate-transliterate-normalise.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running translate-transliterate-normalise". Test: test_step_translate_transliterate_normalise_contract_8508 (to write).
- `step.translate-transliterate-normalise.takes-the-guide` [GAP] (#9567) — expanding and modernising take the resolved guide's abbreviation and orthography rules, and what is never modernised (names, figures), instead of a prompt written for one language (`guides.steps.take-the-resolved-guide` in `reading/reading-guides.md`; `processing.normalise.profile-per-language-and-script`). Test: test_each_step_kind_sends_its_part_of_the_guide (to write).

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_set_up_steps_5660.py`, `fichero-server/tests/unit/recipes/test_translate_into_reaches_the_run_6452.py`.
- To add: test_step_translate_transliterate_normalise_contract_8508 (to write) covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
