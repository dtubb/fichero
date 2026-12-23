# Recipe step `transcribe-speech` — Transcribe speech — step contract (#8508)

> Milestone: recipe-designer
> Manual: TBD — the step's section under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, written from the owner's request on #8508 (paraphrased: every recipe step behaves the same way, and each has its own spec of what works and what does not). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> **Step status: PARTIAL.** Not examined by the audit; the status is unknown until a step file line is checked.
>
> Owns: this one step's contract. Does not own: the shared mechanisms every step uses (`source/steps/shared-mechanisms.md`), the screens (`source/recipe-designer.md`), the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`). The index of all steps is `source/recipe-designer.md` section "The recipe steps, one spec each".

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

## Facts

- Display name (Set Up): Transcribe speech. Workflow: Transcribe Audio. Node: whisper. Owner code: the audio job.
- Inputs in the source model: audio. Outputs: text.
- Image lookup today: none (audio).
- Model today: local Whisper. Limits today: per file.
- Tests today: none by name.

## Behaviours

Each line is one testable behaviour. A line that says "the shared rule" is defined once in the shared spec and not repeated here.

- `step.transcribe-speech.does-its-job` [PARTIAL] (#8508) — given audio, the step writes text into the source model and records nothing else. Planned test: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py`.
- `step.transcribe-speech.reads-no-image` [OK] (#8508) — the step reads no page image, so `step.shared.page-image` does not apply to it.
- `step.transcribe-speech.model-none` [OK] (#8508) — the step runs no model, so no chooser is offered and no price is asked.
- `step.transcribe-speech.no-cap` [OK] (#8508) — the step makes no cloud call, so no cap applies.
- `step.transcribe-speech.resumes-by-page` [GAP] (#8508) — the step notes each finished page through `step.shared.step-result` and a restart skips them; today the step is adopted only from its run checkpoint (`_adopt_step_run`). Test: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py`.
- `step.transcribe-speech.cancels-from-any-state` [PARTIAL] (#8505) — Stop works while running, paused, and paused at the cap, through `step.shared.cancellable-context`; a repeated start with the same request id does nothing (`step.shared.idempotent-start`). A workflow step stops through its child run, but `workflow stop` on a paused child returns `not_running`. Test: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py`.
- `step.transcribe-speech.per-page-failures` [PARTIAL] (#8508) — the step returns `step.shared.step-result`: pages done and pages failed with the reason of each; one failed page never fails the others. A workflow step already reports "2 of 5 pages done; 3 failed" through `_did_no_page`. Test: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py`.
- `step.transcribe-speech.progress-wording` [GAP] (#8507) — the doing-words come from the registry entry (`step.shared.registry`), a sentence naming what the step is doing now; the run never says "Running transcribe-speech". Test: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py`.

## Tests

- Existing: none by name.
- To add: `fichero-server/tests/unit/recipes/test_step_transcribe_speech_contract_8508.py` covers every [GAP] and [BROKEN] line above through the real route that starts the step, not only a helper (a helper-only test once passed while the route returned 500).
