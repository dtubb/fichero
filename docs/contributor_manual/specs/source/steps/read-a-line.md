# Recipe step `read-a-line` — Read each line — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: BROKEN.** Kraken works. The vision-model variant is broken by the image limit (#8499).
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Read each line. Workflow: Transcribe (Kraken) and Read Lines (Kraken lines, vision model). Node: kraken-htr / kraken-lines-model. Owner code: `vision_base.py`, `llm/line_reader.py`.
- Inputs in the source model: a page with its lines. Outputs: a reading per line.
- Image lookup today: `vision_base._current_page_image_of` (`vision_base.py:3775`).
- Model today: Kraken reader (`_kraken_reader_for`), or any vision model through `_override`. Limits today: Kraken: per page with `_KrakenPageGate`. Model: `LINES_PER_CALL=16`, `MAX_LINES_PER_CALL=40` (`llm/line_reader.py:37,41`), above the 30-image provider limit; only Hugging Face pins carry `lines_per_request` (`cards.py:44`).
- Tests today: `fichero-server/tests/unit/workflows/test_every_step_sends_the_edited_image_6296.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.read-a-line.does-its-job` [BROKEN] (#8499) — given a page with its lines, the step writes a reading per line into the source model and records nothing else. Pinned by `fichero-server/tests/unit/workflows/test_every_step_sends_the_edited_image_6296.py`.
- `step.read-a-line.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.lines-per-call-from-the-model-card` [BROKEN] (#8499) — lines per call are limited by the model card's `max_images_per_prompt` through `step.shared.batching`, not by `LINES_PER_CALL` or `MAX_LINES_PER_CALL`; a call over a provider limit splits and retries once. Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.read-a-line.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running read-a-line". Test: test_step_read_a_line_contract_8508 (to write).
- `step.read-a-line.takes-the-guide` [GAP] (#9567) — the line prompt takes the resolved guide's rules for reading and, for a line attributed to a hand that has a guide, that hand's signs and up to four example lines (`guides.steps.take-the-resolved-guide`, `guides.hand.examples-by-reference` in `reading/reading-guides.md`). Test: test_each_step_kind_sends_its_part_of_the_guide (to write).

## Tests

- Existing: `fichero-server/tests/unit/workflows/test_every_step_sends_the_edited_image_6296.py`.
- To add: test_step_read_a_line_contract_8508 (to write) covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
