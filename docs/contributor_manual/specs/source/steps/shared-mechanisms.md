# Recipe steps — the shared mechanisms every step uses (#8508)

> Milestone: recipe-designer
> Manual: TBD — "How a step picks its model" and "Costs while it runs" under "Designing your recipe" (see `source/recipe-designer.md`)
> **Status: DRAFT 2026-12-23, from the owner's request on #8508 (paraphrased: review every recipe step so they behave consistently). Code read: origin/integration caefd9e636, read-only; nothing here was run.**
>
> Owns: the ten mechanisms below, defined once. Each step's file (`source/steps/<step-id>.md`) cites a mechanism by id and does not restate it. Does not own: the run (`source/recipes-run.md`), failure kinds (`compute/runner-reliability.md`), the names rule (`source/processing-model.md` section F).

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the code contradicts the intent.

Today the steps do the same jobs in different ways, which is behind #8494, #8499, #8503, #8504, #8505, #8506 and #8507.

## Mechanisms

- `step.shared.page-image` [GAP] (#8499, #8504) — one `resolve_page_image(db, doc, library_root)` returns an absolute path or a typed one-page "missing image" error; every step calls it and none builds a path. Today there are five lookups: `current_page_image` (readers, regions), `page.path` (review `transcribe_review.py:372`, regions `regions.py:235`), `inputs["files"]` (review `:494`), a rendition `.path` (`leave_out.py:170,210`) and `_resolve_abs_path` (`prepare_suggest.py:111`). A missing image fails that page only. Test: `fichero-server/tests/unit/recipes/test_resolve_page_image_8508.py`, including the relative `files/4_/...` path of #8504.
- `step.shared.images-per-prompt` [GAP] (#8499) — a model card carries `max_images_per_prompt` (default 20); the hard-coded `LINES_PER_CALL=16` and `MAX_LINES_PER_CALL=40` (`llm/line_reader.py:37,41`) and the Hugging Face-only `lines_per_request` (`cards.py:44`) go. Test: `fichero-server/tests/unit/llm/test_max_images_per_prompt_8508.py`.
- `step.shared.batching` [GAP] (#8499) — one `batched(items, limit)` helper in the vision call layer, used by readers and review; a 400 that names an image limit splits the call and retries once, then fails the page, not the run. Test: `fichero-server/tests/unit/llm/test_batched_splits_on_a_limit_error_8508.py`.
- `step.shared.model-ref` [GAP] (#8494) — one `resolve_model_ref(ref)` accepts a record id, `provider/model` or a pin and returns provider and model; it fails clearly when the record is gone. Every tool and card uses it (replacing `start._override` branches at `start.py:652-686`), and every model-run job is in `CHOICE_JOBS` (`step_choices.py:15`, 8 jobs today). Test: `fichero-server/tests/unit/recipes/test_resolve_model_ref_8508.py`.
- `step.shared.one-price-source` [PARTIAL] (#8503) — one price table, filled for OpenRouter from its published prices; the one lookup path exists (`llm/usage._registry_entry`, `llm/spend.has_listed_price`, `price_call`, `CloudModelUnpriced` at `spend.py:470`) but many `openrouter/` rows are missing. Test: `fichero-server/tests/unit/llm/test_openrouter_prices_8508.py`.
- `step.shared.unpriced-asked-once` [BROKEN] (#8503) — a model with no price is asked about once per run, before page 1 (accept, or choose another model); today the refusal repeats per page (197 in one hour). Test: `fichero-server/tests/unit/recipes/test_unpriced_asked_once_8508.py`.
- `step.shared.step-result` [GAP] (#8508) — every step kind, cards included, returns `{pages_done, pages_failed[{page, reason}]}` and notes each finished page, so `_did_no_page` (`runner.py:1535`) and `PAGE_NOTED_JOBS` (`runner.py:2162`) are not needed. Test: `fichero-server/tests/unit/recipes/test_step_result_8508.py`.
- `step.shared.registry` [GAP] (#8507) — one registry of `{id, display_name, doing_words, workflow_id, node_label}` read by the Recipes window, Activity (`activity_recipes.py:85`), the workflow node labels (set when a preset ships), the CLI and the MCP; today `runner._DOING` (`runner.py:2164`) covers 10 jobs of about 19 and the rest say "Running <job id>". Test: `fichero-server/tests/unit/recipes/test_step_registry_8508.py`.
- `step.shared.cancellable-context` [GAP] (#8505) — one cancellable step context is passed to every step; Stop works from any state, including paused at the cap, and no step polls `_stop_asked` by hand (`runner.py:662`, `:535`, `:2047`). Test: `fichero-server/tests/unit/recipes/test_step_context_cancel_8508.py`.
- `step.shared.idempotent-start` [GAP] (#8508) — a start carries a request id; the same id twice starts one run. Test: `fichero-server/tests/unit/recipes/test_start_request_id_8508.py`.
- `step.shared.status-snapshot` [GAP] (#8506) — run status is served from a snapshot written at each page boundary, never from the live run lock. Test: `fichero-server/tests/unit/recipes/test_status_never_waits_8508.py`.
- `step.shared.one-translator` [GAP] (#8494) — one translate step (Stage 20 of `source/recipe-designer.md`); `translate.json` and the `text_translate` tool are deleted in the same step that moves their callers. Test: `fichero-server/tests/unit/recipes/test_one_translator_8508.py`.

## Order of work

1. `step.shared.page-image`, `images-per-prompt`, `batching`, `model-ref`, `one-price-source`, `unpriced-asked-once` (the four reading and cost bugs).
2. `step.shared.registry`, then `step-result`.
3. `step.shared.cancellable-context`, `idempotent-start`, `status-snapshot`, then `one-translator`.
