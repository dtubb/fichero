# Handoff: step pace-to-landing (#6589), branch lane-builder-fixes

State: every item is committed; head ae624cb874 (rebased on origin/integration, no merge commits). Last DONE sent: ae624cb874.

Commits (oldest first):
- 54ffdf46b6 feat: pile rule in `follow_capacity` (queue.py) + `[train].size_floor` (train.py, `_pick_train`)
- fae674096a / 64b3635352 docs(spec): first edited acceptance text (red), then fixed to Built notes
- 6fe615ad86 fix: 20 min hold gates only the pile and room rules (PACE_LAST set only on those); floor capped at max_steps; one pass counts waiting and pile
- ae624cb874 docs(spec): citation follows the renamed test

Tests run (green): tests/test_train_queue.py, tests/test_loop_lane_set.py (50 passed); ruff clean; check_spec_acceptance and check_spec_citations OK.
Known failing, not mine: tests/test_train.py::test_the_python_rungs_run_while_the_swift_rungs_run_and_the_wall_time_is_the_longest (wall-clock assertion, I changed nothing it measures; not run on the base).

Not done:
- Console and `builder status` lines (steps waiting to land, landing rate, writers and why).
- Measure numbers before/after from the journal.
- Briefs 1 and 3 had not landed: the floor reads the one size memory; "infra" = INFRA_RESULTS in queue.py (error, rules-error, cancelled, timeout). Revisit when they land.
- harness.toml untouched: size_floor 0, lanes_max unset (the manager turns them on).

Do not: edit acceptance text of a spec line (use Built/Not built notes); rename a test without fixing its spec citation; amend or squash.
