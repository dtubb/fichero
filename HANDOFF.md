# HANDOFF (#7336 cloud steps fast; brief: .builder-brief-activity-1.txt)

Run tests with: `cd fichero-server && PYTHONPATH=src /Users/Shared/fichero-worker/venv/bin/python -m pytest <file> -q`
(write via /Users/Shared/fichero-worker/wt-activity paths; the /Volumes path is refused by the hook).

## Done
- dbdb20e6fd `feat(cloud): 8 in flight...`: `workflows/circuit_breaker.py` (PROVIDER_CALLS_AT_ONCE 8, `_throttled`, `CAP_CUT_SPACING_SECONDS`, 529 = slow-down), `execution/jobs.py` LANES network 8, spec lines (recipes-run cloud-in-flight PARTIAL; activity-pane 4 -> 8). Test `tests/unit/workflows/test_cloud_in_flight_7336.py` (6 pass).
- NOT yet verified: the wider existing suites (test_in_flight_budget_6671, test_one_cap_per_provider_6584, test_reads_follow_memory_5537 (asserts peak == min(8, cap)), test_activity_models_6588, anything grepping LANES/circuit_breaker, test_provider_share). A background run was started; rerun them one at a time (the batch run exceeded 120 s) and fix any that pin 4.

## Findings (what already exists; reuse, do not duplicate)
- Per-provider slot + backoff + breaker: `workflows/circuit_breaker.py` (`call_with_breaker`, `_take_slot`, `_Cap`, `_answered`). Calls inside a lane thread skip the provider slot; the network lane width (jobs.LANES) then governs.
- Vision reads (the Normalise/Translate level runs go through `analyze` -> `process_vision` -> `llm.vision`, `llm/__init__.py` ~2870-3040). `process_vision` fans pages out with gather (vision_base.py ~6340), remote cap `REMOTE_VISION_FAN_OUT_CONCURRENCY` 12 (workflows/builder.py).
- Provider batch API already exists for page reads above a threshold: `llm/provider_batch.py`, `remote_read/cloud_batch.py`, `recipes/start.py:goes_as_provider_batch` (jobs read-a-line/read-a-page only). Cost already books batch price and `cache_read_tokens` (`llm/usage.py`).
- One run per level: `recipes/start.py` ~line 760 loop `for target in asked` appends a run per level (LEVEL_PROMPTS) -> four runs each over every page.

## Left (each its own commit with its test + spec line, trailer `Spec-change: owner, ...`)
1. Cache marker (`recipes-run.speed.cloud-prompt-cached`, test_cloud_prompt_cache_marker_7336): in `llm.vision` send the shared instructions as the first text block with `cache_control: {"type":"ephemeral"}` for anthropic/openrouter; page context + images after, never marked. Plan: in `vision_base._process_file` (~4400) put `thinking_preamble+prompt+ref_section+output_constraint` first and the page `build_context_section` last (line ~5591 slices `final_prompt[len(thinking_preamble):]`, keep preamble first); pass the shared prefix to `vision()` via a ContextVar (new `llm/cloud_pages.py`) so the ~10 `prompt=final_prompt` call sites stay unchanged. Check tests that assert the prompt order (test_llm_prompting, vision tests).
2. One call, four outputs (`recipes-run.speed.one-call-many-outputs`, test_one_call_four_outputs_7336): plan = a memo in `llm/cloud_pages.py`: `analyze` gets a `together` list (all levels' key + prompt) in tool_config; `vision()` (after the provider_batch seam, skipped when `in_a_batch()`) finds which level's prompt is in `prompt`, makes ONE request returning JSON keyed by level (shared prefix cached), memoises the dict per (config, images, page context), and returns that level's text; the other level runs hit the memo, so all save logic is reused. Missing key = raise (page fails alone), no silent fallback. Start.py loop must pass `together` to every level run. Add a `pack(items, token_budget)` helper for short pages/lines and test it.
3. "Cheaper, later": let a step setting (e.g. `cheaper_later`) make `goes_as_provider_batch` true below the threshold and for the translate-transliterate-normalise job; Activity shows waiting on the provider; test_cloud_batch_api_7336. Spec parked note in recipes-run.md section 2 says text-step capture needs `is_capturing()` guards on every write path: analyze/process_vision has one (vision_base ~4060); verify.
4. Pipelining (page goes to cloud as soon as its local read is done) is `recipes-run.speed.pages-flow-between-stages` (#7329): not in this lane; say so in DONE.
5. Commit message of the last commit needs the 30-page before/after (pages/min, tokens, cost): cannot be measured headless without a key; state that honestly.
6. Before DONE: `git fetch origin && git rebase origin/integration` (the brief names the land branch; confirm), no merge commits.

Do not: use git stash/push/xcodebuild; edit protected files; add a second concurrency mechanism beside circuit_breaker.
