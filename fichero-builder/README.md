# Fichero Builder — the harness map

Plain Python 3.12 on the standard library; imports nothing from the engine (`tests/test_no_engine_import.py`). Spec:
`docs/contributor_manual/specs/harness/building-fichero-locally.md` (the one harness spec: the verbs under "Absorbed from
`dev-workflows.md`", what they read and write on GitHub under "Absorbed from `issues-and-labels.md`"). Run it as `python -m fichero_builder <verb>` from `fichero-builder` with `PYTHONPATH=.`; the rules
file is `harness.toml` in the repo root (or the pinned copy).

## Two users, one boundary

The owner runs the verbs; workers and the ladder run as a second macOS user (`[jail]`) over a scratch tree they own.
The owner cannot read the worker's session files, the worker cannot write the owner's journal: `builder work` is the one
place the chain crosses (`as_worker`), and land trusts the owner's check row because a worker could forge its own. A
pinned copy of the rules (`pinned-<sha7>`, made by `builder landed`) judges every check, never the worker's tree.

## Modules

| Module | Owns | Public | Tests |
|---|---|---|---|
| `check_tool.py` | the ladder: pinned checks, ready, diff bound, red-on-base, pytest rungs, guards, contract | `load`, `run_ladder`, `pytest_rung`, `red_on_base`, `ladder` | `fichero-server/tests/unit/workflows/test_check_tool.py` |
| `land_tool.py` | the land gate: a READY verdict keyed to the exact range, the public/private boundary | `gate`, `unreviewed`, `write_verdict`, `risky_paths` | `test_land_tool.py` (server) |
| `jail.py`, `start_tool.py`, `policy_hook.py` | the second user, the start path, the refused-actions hook | `load`, `prepare`, `trust_folder` | `test_start_tool.py` (server), `test_pi_policy_extension.py` |
| `session.py`, `watcher.py`, `budget.py` | what a session file says; caps, prices, decisions; machine memory | `read`, `assess`, `cost_of`, `refusals` | `test_session.py`, `test_watcher.py`, `test_budget.py` |
| `run.py` | one worker: start, watch, nudge, handoff + successor, the DONE end; `--feed` keeps the session across steps | `run`, `Procs`, `with_done_line` | `test_dry_run.py`, `test_main.py` |
| `pi_rpc.py` | the Pi worker kind over RPC | `Pi` | `test_pi_rpc.py`, `test_pi_live_helpers.py` |
| `brief_tool.py` | an issue + trusted comments + where the code is, as a brief; cluster briefs with the rules | `fetch_issue`, `build`, `cluster`, `localise` | `test_brief_tool.py` (server) |
| `small_worker.py` | the small-worker rule: one step, a brief of at most 120 lines naming a test, the role's `diff_bound:` | `brief_problems`, `diff_bound` | `test_small_worker.py` |
| `stale.py` | the lane's current step past `[loop].stale_hours.<state>` gets one action and a `stale` row per tick | `act`, `HOURS` | `test_stale.py` |
| `spec_tool.py`, `steps.py` | the spec-writer brief; build-order steps as issues under the spec's milestone | `run`, `ensure_labels` | `test_spec_verb.py`, `test_steps_verb.py`, `test_steps_name.py` |
| `milestone.py` | a milestone's issues placed under steps, one brief per step, waits and the step's map | `build_order`, `plan`, `write_briefs`, `where_map` | `test_milestone_verb.py` |
| `work.py` | run → rebase → patches → fetch → check → review → land gate as one process; the `ladder` lock | `main`, `after_run`, `run_cmd`, `do_*`, `ensure_pinned` | `test_work_verb.py` |
| `landed.py` | after a verdict: push (`--push` only), refresh, pin, jail root, scratch, issues, spec [OK] | `main`, `update_issues`, `mark_specs_ok` | `test_landed_verb.py` |
| `queue.py` | one long-running worker per lane, fed step by step: check, review, land, next brief into the same session | `add`, `run`, `tick_lane`, `Procs` | `test_queue_verb.py` |
| `triage.py` | GitHub metadata by the rulings: labels, needs-spec, milestones, assignees, the build-order file | `Triage`, `first_open`, `build_order` | `test_triage_verb.py` |
| `codemap.py` | jcodemunch where the jail worker can run it; the search behind a step's Where list | `provide`, `provide_all`, `index_prefix`, `search` | `test_codemap.py` |
| `mcp_servers.py` | the MCP servers a worker gets: jcodemunch and jdocmunch always, then role × stack ∩ project | `delivered` | `test_mcp_servers.py` |
| `mcp_server.py` | `builder mcp`: the builder's own MCP server on stdio; the console's reads and controls as tools | `serve`, `call`, `TOOLS` | `test_mcp_server.py` |
| `build.py` | the dev DMG through the project's own script; a full release is refused | `main` | `test_build_verb.py` |
| `journal.py`, `models.py` | the append-only JSONL journal and its locks; one model per role | `append`, `read`, `Lock`, `for_role` | `test_journal.py`, `test_model_config.py` |

## The chain as verbs

`steps` (issues from a spec) → `milestone [--enqueue]` (briefs per step, one lane) → `queue run` (one session per lane:
`run --feed` as the worker; per step `work.after_run` then `landed`) → `watch`. `work` and `run` stay the one-brief path. `triage` keeps GitHub current; `landed` is the only closer of
issues. `scripts/harness_land.py` stays the hand-run ladder path.

## How the builder scales (2026-12-18)

The spec is "Builder speed plan (owner, 2026-12-18)" in the harness spec (the `local.pace.*` lines), with the train
lines it cites and `docs/contributor_manual/specs/harness/github-ci.md`. The target is 7 landings an hour, sustained.

- **`builder try`** (`try_run.py`): a worker proves its committed work through the loop, and never holds a
  credential. `--tests <paths>` and `--guards <names>` run on GitHub's hosted runners (`python-check.yml`,
  `guards.yml`); `--compile` and `--swift-tests [FicheroTests/Suite[/test]]` run `swift.yml`. The loop pushes the
  work to a try ref only after the public-boundary check and a gitleaks scan pass, and starts only a workflow that
  reads no secret and deploys nothing. A try never lands anything.
- **The routes of a try.** GitHub first. Tries hold at most `[ci].try_share` of GitHub's `[ci].max_concurrent` jobs;
  a `--tests` or `--guards` try queues while the share stays full, for up to six times `[ci].try_wait_s` and at most 55 minutes from its ask, then says NOT RUN
  and the worker tries again. Only the manager's switch `[ci].try_local_fallback = true` makes it run in the worker's
  own tree after `try_wait_s` and say FELL BACK. A Swift try says NOT RUN: a worker never runs Xcode's tools. Planned, not built
  (`local.pace.swift-try-routes`): a free Mac gate slot while GitHub's share is full, then Xcode Cloud as paid
  overflow, at 0 hours unless the owner raises it.
- **`swift.yml`**: builds and unit-tests the macOS app on a push to the land branch (report-only), and runs one mode
  (compile, tests, an iOS Simulator build) when the builder dispatches it. It keeps DerivedData and the Swift
  packages in GitHub's cache, so a warm build is incremental.
- **The runners** are GitHub's free standard ones (`xcode-27` for macOS): the repository is public, so they have no
  minutes cap. The paid `-xlarge` runners are never used.
- **Trains.** A train carries steps of one area (`[train].by_area`: docs, app, other), so a red in one area's train
  does not turn another area's steps back. A second train may be stacked on the first (`[train].overlap`,
  `[train].overlap_min_green`). The plan: one train per area running at the same time
  (`local.train.areas-run-at-once`), trains stacked three deep per area with the extra ones on GitHub's runners, and
  a second train on GitHub (`hosted_track.py`, `[train].hosted_track`: off, report, on).
- **The work-in-progress cap and session length.** `[loop].lanes` counts the sessions writing at once;
  `[loop].max_in_flight` caps the steps past DONE and not yet landed, so finished work does not pile up faster than
  the checks land it. The cap is planned to rise to 35 to 40 only once checks are cheap
  (`local.pace.wip-cap-follows-check-minutes`). A lane's session is fed up to `[queue].session_max_steps` steps
  before a fresh one starts; the context bound starts a fresh one sooner.
- **The measures**, all from journal rows, never from a model's own report: landings per hour (beside the lane
  count), review rounds per landing (the `red` rows of a step before its `landed` row), cost per landing, and
  minutes per check. A change to the builder is judged by its measure in the week before and the week after.

## Journal rows (event → meaning)

`worker` a generation started · `cost` a generation ended (end: done, done-unsaid, lane-done, handoff, parked, gone) · `step` a lane's step ended (seq, sha, moved) · `reading` turns and tokens before a run's first commit · `watch` a
decision (nudge, park, alert, handoff, false done) · `work` one chain step · `check` a ladder result · `landed` one
landing step (verdict … issues, specs, done) · `queue` a transition · `triage` one metadata change (dry rows marked) ·
`steps` / `spec` a filed issue or brief · `build` a dev DMG (sha, ok, dmg, log).

## What reviewers hold the harness to

- A refusal is a `QUESTION:` line or a `REFUSED` row, never a traceback.
- No worker-chosen name reaches git as the owner (branches are `work-<name>`, `pinned-<sha7>`, `step-N.M`).
- Every `gh` call in a test goes to a fake; a real run of triage's write path is the owner's call, never a test's.
- A reverted or weakened test goes red on base; a pinned file (`conftest.py`, `ruff.toml`, `check_*.py`) needs a maintainer batch.
- Nothing pushes except `builder landed --push`, typed by a person.

## Running the tests

From `fichero-builder`, one pytest at a time, each with its own `--basetemp` and a scratch `GIT_CONFIG_GLOBAL`:

```
PYTHONPATH=. GIT_CONFIG_GLOBAL=/path/scratch/gitconfig-none python -m pytest tests -q -p no:cacheprovider --basetemp=/path/scratch/bt-1
```

The server-side harness tests run from `fichero-server` with `PYTHONPATH=src:../fichero-builder`.
