# HANDOFF base-reds hosted-ci-reds (#6589)

Pinned files (`.github/workflows/tests.yml`, `harness.toml`) are not in this branch; the manager lands these edits.

## .github/workflows/tests.yml
1. Job `builder` (Builder's own suite), step `Builder tests`: replace the `run:` with
   `uv run --frozen --python 3.12 --extra history --extra roadmap --with pytest --with ruff==0.17.6 python -m pytest tests -q -p no:cacheprovider`
   Why: `--no-project` left out duckdb (history extra) and PyYAML (roadmap extra): test_status_page x2, history.py; ruff 0.16.6 differs from fichero-server/uv.lock's 0.17.6 (test_github_ci_files ruff pin).
2. Same job, `astral-sh/setup-uv` `cache-dependency-glob`: `fichero-builder/pyproject.toml` and `fichero-builder/uv.lock` (two lines, `|` block).
3. Same job, new step before `Builder tests`: `Install zsh`, `run: sudo apt-get update -qq && sudo apt-get install -y --no-install-recommends zsh`. Why: scripts/start_dev_local_engine.sh tests run /bin/zsh (test_start_dev_local_engine x6).
4. Job `swift`: `timeout-minutes: 90` -> `45` (run 47968629996 hung 70 min). Add to test_github_ci_files.py's swift test: `assert swift["timeout-minutes"] == 45`. Also in that file's builder-dispatch test, read the step by name `Builder tests` and assert the ruff pin.

## harness.toml
- `[check].daily_tests`: add `fichero-server/tests/unit/scripts/test_check_swift_source_guardrails.py`, `.../api/test_body_dropping_sites_3931.py`, `.../api/test_change_stream_segment_ids.py`, `.../api/test_mcp_tools_write_through_registry.py`, `.../llm/test_language_detection_not_reliable_5572.py`.
- `[check.whole_tests]` per-batch list: add `.../api/test_change_stream_segment_ids.py` and `.../llm/test_language_detection_not_reliable_5572.py`.
- tests/test_verify_whole_lists.py `temp_only`: add `scripts/test_check_swift_source_guardrails.py`.
- The vector-index perf test goes in the search workload w3.
  Why: test_verify_whole_lists failed (hosted run 48871197987).

## Classified CI-environment-only (the workflow change above fixes them)
duckdb/PyYAML absent: test_status_page x2. No /bin/zsh: test_start_dev_local_engine x6. Unpinned ruff: test_github_ci_files. 7 GB hosted Mac: test_only_the_readings_asked_for download test, engine-macos. No energy counter: test_process_rusage_5358.
Builder tests that pass here and likely failed on an older harness.toml (no `[perf.machines.m4air]`): test_perf_sweep x6, test_milestone_verb, test_remote_list.

## Not examined (need a full engine install / hosted logs)
The engine failures in the 2026-12-13 list (imported-page fixture drift, segment-conversion, openapi, recipe-run, release-guard, kreuzberg DOC, check_tool, etc.) and the Swift unit-test failure in run 48871197987: more than 10 causes, none reproduced here.
