# HANDOFF: v1-not-run-is-not-red (brief: .builder-brief-builder-speed-grep.txt)

Committed: 526448ba13 feat(builder): [train].infra_is_not_red (train.py, queue.py, check_tool.py, console.py, tests/test_train.py new cases).
Key `infra_is_not_red` is off in harness.toml (default False in train.Cfg).

Done: result "infra"/"interrupted" (train.Infra, NO_VERDICT, INTERRUPT event); infra_of_build; rung(retry=True) retry once;
check_tool.TRAIN_LIMIT (.at kills the rung group at max_run_min, .no_local = no Mac fallback); queue.rules_problem + RULES_ALERT
(no train, one alert); queue.infra_streak (2 in a row -> alert, runner put in check_tool._DEAD); SIGTERM handler sets INTERRUPT;
INFRA_RESULTS extended; console.status "trains_today". 7 new tests pass; test_train_queue, test_swift_not_run,
test_runner_failover*, test_route pass; ruff clean.

Open:
- test_train.py::test_the_python_rungs_run_while_the_swift_rungs_run... failed once on wall time (1.65 s vs 1.1 s) under load; unrelated timing, recheck.
- Spec line local.train.runner-trouble-is-not-red stays [GAP]; its "Test: owed" text should cite the new tests in test_train.py (not edited yet; own docs-only commit).
- Over ssh the kill only ends the local ssh client group; a remote build process may survive (no remote kill added): add a ponytail note or a remote kill by lock.
- "ran 0 cases" is detected for whole-tests only (INFRA_WORDS); guards/unit/security/perf only via rows that carry not_run/runner_down.
- Not run: console tests (test_console_owner, test_status_page), the Measure (journal before/after), `builder selftest`.
