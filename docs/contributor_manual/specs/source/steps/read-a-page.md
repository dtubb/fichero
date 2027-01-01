# Recipe step `read-a-page` — Read the whole page — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: BROKEN.** Broken for OpenRouter models with no price row: 197 refusals in one hour (#8503).
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Read the whole page. Workflow: Transcribe HTR. Node: transcribe. Owner code: `vision_base.py`, `recipes/assemble.py`.
- Inputs in the source model: a page. Outputs: a page reading.
- Image lookup today: the same `vision_base` path.
- Model today: any model through `_override`; the cloud pick is `assemble._cloud_text_pick`. Limits today: per page; one cap reserve per call.
- Tests today: `fichero-server/tests/unit/recipes/test_cloud_text_pick_and_every_step_chooses_6088.py`.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.read-a-page.does-its-job` [BROKEN] (#8503) — given a page, the step writes a page reading into the source model and records nothing else. Pinned by `fichero-server/tests/unit/recipes/test_cloud_text_pick_and_every_step_chooses_6088.py`.
- `step.read-a-page.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.unpriced-model-asked-once` [BROKEN] (#8503) — a model with no price row is asked about once before page 1 (`step.shared.unpriced-asked-once`), never refused on every page. Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.read-a-page.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.expert-read-checks` [PARTIAL] (#9538) — the expert-read variant of this step (a pinned model and version, temperature fixed where the provider allows, a versioned prompt stored with the recipe) numbers its lines, places each onto the page's own line boxes and checks them in code: a line's product (quantity times rate), the page total, the total carried to the next page, and that every line lands on a box; a failed check flags that line for review. Built: the checks, the placement and the pass in `fichero-server/src/fichero_server/recipes/expert_read.py`, pinned by `fichero-server/tests/unit/recipes/test_expert_read_checks_9538.py`. Not built: the registered recipe job, the model call, the pass row and the Recipes window entry.
- `step.read-a-page.expert-read-reproducible` [PARTIAL] (#9538) — the pass is labelled as an expert read with its model and recipe version, and stores the hash of each input (page image, line boxes, prompt, model pin); a rerun over the same inputs gives the same pass and a changed input changes the hash. Pinned by `fichero-server/tests/unit/recipes/test_expert_read_checks_9538.py`. Not built: storing the pass row.
- `step.read-a-page.image-size-is-set` [PARTIAL] (#9541) — the step sends the model the page at the longest side its recipe names (`max_image_dimension` on the transcribe node, default 2048 written in the node's config schema; 0 sends the source at its own size), bounded from the page's own image and never enlarged; each reading's artifact data stores the side used (`image_max_dimension`), so a rerun sends the same picture. Pinned by `fichero-server/tests/unit/workflows/test_page_read_image_size_9541.py`. Not built: a PDF page is drawn at 300 dpi, so a PDF image layer richer than that is not sent at its own size.
- `step.read-a-page.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running read-a-page". Test: test_step_read_a_page_contract_8508 (to write).
- `step.read-a-page.takes-the-guide` [GAP] (#9567) — the step's prompt is the page-read frame, the page's facts and the rules of the guide resolved for that page from the source model (`guides.steps.take-the-resolved-guide` in `reading/reading-guides.md`); the step's workflow node carries no prompt naming a language, a script or a period, and the reading records the guide's versions (`guides.record.reading-stores-its-guide`). Test: test_each_step_kind_sends_its_part_of_the_guide (to write).

## Tests

- Existing: `fichero-server/tests/unit/recipes/test_cloud_text_pick_and_every_step_chooses_6088.py`.
- To add: test_step_read_a_page_contract_8508 (to write) covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
