# Recipe step `find-the-script` — Find the script — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: PARTIAL.** No stage page, no `_DOING` words, and no test found by name.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Find the script. Workflow: Classify Script. Node: classify. Owner code: the language-tags job; `language_guess.py` is a separate mechanism.
- Inputs in the source model: a page. Outputs: a script tag.
- Image lookup today: files-source node.
- Model today: `_override`. Limits today: per page.
- Tests today: none by name.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.find-the-script.does-its-job` [PARTIAL] (#8508) — given a page, the step writes a script tag into the source model and records nothing else. Planned test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.page-image-is-resolved` [GAP] (#8508) — the step gets its page image only from `step.shared.page-image`, never by building a path; a missing image fails that page only with the one-page "missing image" error. Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.model-by-ref` [GAP] (#8508) — the model comes from `step.shared.model-ref` and the step is listed in `CHOICE_JOBS` (`step_choices.py:15`), so Set Up offers its chooser. Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.cap` [OK] (#8508) — every cloud call reserves against the cap in `llm/spend`; a refusal is offered its fixes by `recipes/cloud_cap.py` and the run resumes through `runner.resume_capped_runs`. Pinned by `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py` and `fichero-server/tests/unit/recipes/test_raise_the_cap_in_place_6295.py`.
- `step.find-the-script.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.
- `step.find-the-script.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`); today there are none. Test: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py`.

## Tests

- Existing: none by name.
- To add: `fichero-server/tests/unit/recipes/test_step_find_the_script_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
