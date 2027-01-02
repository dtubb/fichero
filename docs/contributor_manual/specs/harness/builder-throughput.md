# Builder throughput: run everything, land the green, fix the red, never restart — Design Spec

> Milestone: Builder
> Manual: docs/contributor_manual/how-fichero-is-built.md
> Spec: building-fichero-locally.md (the one harness spec). This file is its throughput plan of 2026-12-14; a line here
> that carries or replaces a line there says so, and that line there points back.

> **Status: DRAFT — written 2026-12-14 from the owner's direction of that day, the throughput review (#7762), the
> research report of the same day and a critical review of the first draft.** Tags as in the harness spec: [OK] built
> and tested by name · [PARTIAL] exists, not wired · [GAP] not built. Read against `origin/integration` at `30d2e48172`.
> Function names are given without line numbers where the code moves often; find them by name.

## Intent

The owner, 2026-12-14: "One issue: trying to land too much, one thing would stop everything. Better to run all things,
then fix errors. Not restart." And: foundations, core and the reds come first; the builder's work serves them.

What the owner observes when this is done: a single red test, flaky case, conflict, slow rung or builder restart no
longer stops the line. Everything that can run runs; what is green lands; each red goes to its own fix; nothing that
was proven is thrown away. The first target is two to three times today's landings a day at the same quality, then a
new measurement. Ten times is the direction, and it is reached only if the later section's triggers fire.

Four rules every line below serves:

1. **Run everything.** A red in one place never stops a rung, a train or a lane that it does not touch.
2. **Land the green.** Only a red that the batch itself made fails it. A red already on the base is a fact in a list.
3. **Fix the red.** Each red has one owner and one clock: a fix step, a revert, or a parked step. None waits unseen.
4. **Never restart.** New builder code, a config key the running code does not know, or a bad deploy costs no check, no
   train and no lane; a bad deploy is undone with one command.

## The arithmetic

Landings a day = trains a day × steps a train × share of trains that land. Measured 2026-12-10 to 12-14:
46 × 1.37 × 0.44 = 28 (measured: 26.8). The pipe loses most at the third factor: 128 of 230 trains landed nothing.

| Why a train landed nothing (230 trains, 5 days) | Trains | Train hours | Answered by |
|---|---|---|---|
| red, a step's own (guards 16, whole-tests 10, swift-tests 9, security 6 steps sent back) | 39 | 15.1 | Phase 3 (fewer reds reach a train) |
| unresolved: "the base did not run: it judges nothing" | 30 | 7.9 | Phase 1 (no base run when the list answers) |
| cancelled: the base rerun could not place a failing case's file | 22 | 3.5 | Phase 1 (`local.reds.case-ids-are-placed`) |
| swift-held: no Swift runner passed its canary, or benched | 14 | 3.9 | `local.train.runner-trouble-is-not-red` (built, off) |
| conflict | 8 | 0 | already cheap |
| cancelled, other | 5 | 3.9 | — |
| timeout, error | 7 | 6.4 | `local.train.runner-trouble-is-not-red` |
| unresolved, other | 3 | 1.9 | Phase 1 |

53 more trains ran a base run only to learn that every failing case was red on the base too; one builder test was
named in 30 of those rows. 52 trains (the second and third rows) proved nothing because of the base, not the steps.

## Baseline and the numbers to compare

Measured from `journal.jsonl` on the builder Mac, 2026-12-10 00:00 to 2026-12-15 00:00 local time.

| # | Metric | How it is computed | Baseline (5 days) | After Phases 0 to 3 |
|---|---|---|---|---|
| 1 | Landings a day | `queue` rows with `state == "landed"`, by date of `ts` | 26.8 (34, 21, 20, 36, 23) | 55 to 80 |
| 2 | Trains a day | `train` rows that carry `result` | 46 | 45 to 55 |
| 3 | Steps a train | per `train` row with `result`: max(len(`steps`), len(`landed`) + len(`again`) + len(`back`)) | 1.37 (164 of 230 carried one) | 2 to 3 |
| 4 | Share of trains green | `result == "green"` over all `train` rows with `result` | 44% (102 of 230) | 75% or more |
| 5 | Check wait | per (lane, step): `queue` `done` to the next `queue` `checking`; median and 90th percentile, minutes | 0.5 / 7 to 56 by day | 90th under 10 |
| 6 | Check duration | `activity` `kind == "check"`: `state == "start"` to `"end"` by `key` | 1.5 to 6 / 13 to 37 by day | unchanged |
| 7 | Train duration | `seconds` of each `train` row with `result` | 10 / 47 | unchanged |
| 8 | Sends a landed step | `queue` `sent` rows of a (lane, step) before its `landed` row, mean | 3.4 | 2.5 or less |
| 9 | Checks a landed step | `queue` `checking` rows of a (lane, step) before its `landed` row, mean | 2.6 | 2.0 or less |
| 10 | Lead time | first `queue` `done` to `landed`, median minutes | 115 (48 to 206 by day) | under 60 |
| 11 | Decision wait | step-holding alerts (see below) open over 60 min before their `alert-answer`, a day | 27 | under 10 |
| 12 | Restart cost | checks with a `start` and no `end` at a `loop` `restarted` row, and minutes from the first `queue` `drain-held` to that row | 9 checks, 130 drain minutes in 5 days; 24 restarts, 20 follows | 0 false blocks |
| 13 | Deploy faults | `loop` rows `lane-error`; `slots` rows `slots-cfg-refused` | 51 lane-errors on 12-12 to 12-14 | 0 after a follow |
| 14 | Issues | opened and closed in 7 days (`gh issue list --search`) | 349 opened, 88 closed | opened at most closed + 10 |

Step-holding alert: an `alert` row whose `what` contains one of `WAITING`, `silent-session`, `parked: blocked`,
`fix rounds spent`, `pinned`, `red-on-base`, `slow-step`, `the brief asks`, `the worktree has no comm`, `NOT READY`.
Over 60 min in the window, by class: red-on-base 26, pinned 24, the brief asks 20, WAITING 14, parked: blocked 14,
slow-step 11, NOT READY 10, no commits 9, fix rounds spent 6.

Train rung runs and reds in the window (`rungs` of each `train` row, `phase == "train"`): whole-tests 198 runs, 55 not
ok, 19.7 h; swift-tests 135, 67 not ok, 24.5 h; build 138, 3, 24.7 h; security 221, 22, 20.3 h; guards 221, 21, 4.3 h;
perf 221, 0, 11.8 h; unit 221, 0, 0.3 h.

Until `local.throughput.before-after-report` is built, the same numbers come from this script, run on the builder Mac
with the two dates as arguments (it reads the journal and writes nothing):

```python
import collections, datetime as dt, json, os, sys
SINCE, UNTIL = sys.argv[1], sys.argv[2]  # e.g. 2026-12-10 2026-12-15
HOLD = ("WAITING", "silent-session", "parked: blocked", "fix rounds spent", "pinned", "red-on-base", "slow-step",
        "the brief asks", "the worktree has no comm", "NOT READY")
T = dt.datetime.fromisoformat
D = collections.defaultdict
landed, trains, sends, checks, per = D(int), D(list), D(int), D(int), D(list)
done, first_done, wait, lead, alerts, stalls, faults = {}, {}, D(list), D(list), {}, D(int), D(int)
for line in open(os.path.expanduser("~/.local/state/fichero-builder/journal.jsonl"), "rb"):
    if b'"event": "runner"' in line or b'"event": "slots"' in line and b"refused" not in line:
        continue
    try:
        r = json.loads(line)
    except ValueError:
        continue
    ts = r.get("ts", "")
    if not SINCE <= ts < UNTIL:
        continue
    d, e, k = ts[:10], r.get("event"), (r.get("lane"), r.get("step"))
    if e == "queue":
        s = r.get("state")
        if s == "sent": sends[k] += 1
        elif s == "done": done[k] = ts; first_done.setdefault(k, ts)
        elif s == "checking":
            checks[k] += 1
            if k in done: wait[d].append((T(ts) - T(done.pop(k))).total_seconds() / 60)
        elif s == "landed":
            landed[d] += 1; per[d].append((sends.pop(k, 0), checks.pop(k, 0)))
            if k in first_done: lead[d].append((T(ts) - T(first_done.pop(k))).total_seconds() / 60)
    elif e == "train" and "result" in r:
        n = max(len(r.get("steps") or []), len(r.get("landed") or []) + len(r.get("again") or []) + len(r.get("back") or {}))
        trains[d].append((r["result"], n, (r.get("seconds") or 0) / 60))
    elif e == "alert" and any(h in (r.get("what") or "")[:200] for h in HOLD):
        alerts[r.get("id")] = ts
    elif e == "alert-answer" and r.get("id") in alerts:
        t0 = alerts.pop(r["id"])
        stalls[t0[:10]] += (T(ts) - T(t0)).total_seconds() > 3600
    elif e == "loop" and r.get("state") == "lane-error" or e == "slots" and r.get("state") == "slots-cfg-refused":
        faults[d] += 1
def q(v, p): v = sorted(v); return round(v[min(len(v) - 1, int(p * len(v)))], 1) if v else None
print("day landed trains green% steps/train sends checks wait50 wait90 train50 train90 lead50 stalls faults")
for d in sorted(set(landed) | set(trains)):
    t, v = trains[d], per[d] or [(0, 0)]
    print(d, landed[d], len(t), round(100 * sum(x[0] == "green" for x in t) / max(1, len(t))),
          round(sum(x[1] for x in t) / max(1, len(t)), 2), round(sum(x[0] for x in v) / len(v), 2),
          round(sum(x[1] for x in v) / len(v), 2), q(wait[d], .5), q(wait[d], .9), q([x[2] for x in t], .5),
          q([x[2] for x in t], .9), q(lead[d], .5), stalls[d], faults[d])
```

## What is already built and only waits for its key

Read from the committed `harness.toml` at `30d2e48172` and the live file on 2026-12-14. `[train]` and `[loop]` are read
from the live file each tick; `[check]` from the pinned copy of the committed file. No phase below builds these; the
manager flips them by the rollout rule, one at a time, and the report shows what each did.

| Key | Committed | Live | Flip to | Line in the harness spec |
|---|---|---|---|---|
| `[train].infra_is_not_red` | unset (false) | unset | true, with Phase 1 | `local.train.runner-trouble-is-not-red` |
| `[train].python_at_once` | unset | true | commit true | `local.train.python-rungs-at-once` |
| `[train].min_steps` / `max_wait_min` | 4 / 45 | 1 / 15 | live 3 / 15; `gather_min` live 1, `lone_wait_min` live 3 (#8217) | `local.train.start`, `local.train.lone-step-leaves-early` |
| `[train].max_steps` | unset (6) | 8 | commit 8 | `local.train.size-follows-the-last-result` |
| `[train].size_min` | 3 | 3 | 3 (committed) | `local.train.size-has-a-floor` (below) |
| `[tip].every_min` | no `[tip]` table: the tip watch is off | off | 60, with Phase 2 | `local.tip.watch-runs-everything` |
| `[loop].max_rounds` | unset (3) | unset | 2, with Phase 3 | — |

## What the person sees

- **Where it opens:** nothing in the app. The maintainer reads the builder's status pane in the web view and the
  journal; the hosted track shows as a second train line beside the local one.
- **Empty:** with `[train].hosted_track = "off"`, or fewer than `hosted_min_steps` waiting steps, no second line is
  shown.
- **Loading:** a dispatched hosted run shows as "running" with its rungs; a run that has not started is a wait, never
  a red.
- **Error:** a red rung names the rung and the case, after known-red subtraction; a timeout returns its steps to the
  local queue and says so.
- **Acceptance:** with the track on, landings per hour are reported beside the same figure with it off.

## Behaviours

### Phase 0. Safety: a deploy of the builder never stops the line

2026-12-14 20:3x: a push added `[check].runner_hours` and `slots_min`; for about a minute the running loop read the
newer pinned rules with older code, refused `[check]` as unknown keys, wrote 15 `lane-error` rows and blocked 8 steps
that had nothing wrong. Separately the loop sat "draining for a re-exec" with no check starting, because with steps
always in their checks the chains never all end. Tests: owed, new cases in `fichero-builder/tests/test_follow_landed.py`
and a new file for the rollback. Serves: reliable.

- `local.safe.follow-before-refuse` [OK] (#7762) — when the pinned rules do not load on the running code and the
  landed builder code knows the keys (`check_tool.newer_code_knows` says so), the loop follows first and refuses
  nothing: no `lane-error` row, no blocked step, no alert, no change to the slot count (the last good count stands, no
  `slots-cfg-refused` row); the follow ignores `[loop].follow_min_s` for this one case, one `loop` row `followed` with
  `why = "rules-newer"`, and the re-exec comes at once. A step whose check would have read those rules stays in the
  state it had and is checked by the new process. Rules that the landed code does not know either are a real error and
  refuse as today. Behind `[loop].follow_before_refuse` (unset = today). Test: owed, in the builder's follow tests (a
  pinned `[check]` with a key only the landed code knows: one `followed` row, a re-exec, no `lane-error`, no blocked
  step, the slot count unchanged; a key no code knows still refuses). *Tests:* `fichero-builder/tests/test_follow_landed.py`, `fichero-builder/tests/test_loop_survives.py`.
  Built (#9191): the train-boarding path (`rules_problem`: `[check]`, `[train]` and `[ci]` loaded together) follows once on ANY refusal, not only a `newer_code_knows` one, since a `[ci]` value newer than the code names no keys; when the follow finds nothing new it alerts as today. Test: `fichero-builder/tests/test_train_queue.py::test_a_rules_problem_follows_the_landed_code_first_and_boards_no_train_or_alert`. The test file's #8354 additions (the lone-step tests) leave this test as it is.
  Built note (2026-12-29, #8700): the loop case runs on a tmp root with no milestones.txt, so it stubs `roadmap.order_tick`.
  Built note (2026-12-30, #8747): the same test file also holds the cancelled-second-train case (`local.train.speculative-cancel-is-no-result`); it changes nothing here.
  Built note (#8720): the rules gate in `tick` runs for every `[train]` setting, not only `infra_is_not_red`; this test's rules-problem case keeps its meaning.
  Built note (#9183): `[train]` now also loads the area tables for builder, engine and the Swift-and-Python area with a `testers` key; an unknown tester name refuses like any other bad `[train]` value.
- `local.train.stopped-train-clears-build-tree-lock` [OK] (#8672; built 2026-12-27) — a train stopped at its time limit ends the git processes it started on the stable build trees and removes a build-tree `index.lock` no live git holds; a train that finds such a lock (older than its own start) clears it, journals a `git-lock` row, and goes on; a lock a live git holds is waited for (600 s, 30 s on a stop), then the train ends as infra. *Tests:* `fichero-builder/tests/test_git_locks.py`. Built note (#8745): the cleanup never walks `worktrees/`, so a sibling worktree's lock is never removed.
- `local.loop.workers-reread-each-tick` [OK] (#8702; built 2026-12-27) — `[queue].workers` is read again on every tick (`run` takes `worker_slots` from harness.toml after `reload_rules`), so raising it starts the new slots at the next tick with no graceful stop; a file that does not parse keeps the last count. *Test:* `fichero-builder/tests/test_loop_survives.py::test_a_workers_change_in_harness_toml_is_used_by_the_next_tick_without_a_restart`.
- `local.loop.lanes-resize-mid-run` [OK] (#8702; owner ruling 2026-12-27; built 2026-12-28) — `[loop].lanes` is read again on every tick and resizes the chain pool mid-run: raising it starts the new slots at the next tick; lowering it lets running steps finish and starts no new one above the cap. A file that does not parse, or holds a wrong type, keeps the last count. A `--lanes` flag on `builder loop` or `builder queue run` wins over the file for the life of the run. The pool exists when the loop runs with a heartbeat (the live loop) or with more than one lane. *Tests:* `fichero-builder/tests/test_loop_survives.py::test_raising_loop_lanes_grows_the_pool_at_the_next_tick`, `::test_lowering_loop_lanes_starts_nothing_above_the_cap_and_leaves_running_steps`, `::test_a_lanes_flag_keeps_its_count_over_the_file_at_every_tick`, `::test_queue_run_passes_whether_lanes_was_given_so_a_flag_keeps_its_count`.
- `local.loop.workers-scale-itself` [OK] (#9403; built 2026-12-31) — with `[queue].workers_max` set, `queue.follow_capacity` (the one writer-count path, `local.flow.writers-follow-the-checks`) also follows the machine and never rewrites harness.toml: one writer off when the 15-minute load is over the ceiling (`load_ceiling` of the `[machines]` entry with role land, 30 by default), swap is over 85%, or a runner's latest row is unreachable; one on only when the 15-minute load average is under half the ceiling; never under 2 or over `workers_max` (`[loop].lanes_max` is the cap when set); these rules move it at most once per 10 minutes. Each step is a `capacity` row with its reason. Without `workers_max` they do nothing. *Tests:* `fichero-builder/tests/test_worker_scale.py`.
- `local.safe.drain-has-a-short-clock` [OK] (#7762) — a drain (new code on disk, `DRAIN`) ends by a re-exec at the
  first of: no chain is running, or `[loop].drain_grace_s` seconds have passed (unset = 900, today's `DRAIN_MAX_S`
  behaviour; the manager sets 120). A check cut by that re-exec goes again from `queue.json` with its remembered rung
  verdicts; a running train is awaited as today and resumes from its `run-<train id>.json` if cut. While a drain lasts
  under the grace, checks that are already queued still start: only a new train does not. Test: owed, in the builder's
  follow tests (chains that never all end: the re-exec comes at the grace, one `loop` row `restarted` naming the cut
  checks, each goes again once; with the key unset the wait is 900 s). *Tests:* `fichero-builder/tests/test_loop_survives.py`.
- `local.safe.rules-only-edit-no-drain` [GAP] (#7762) — a change to `harness.toml` alone (no `fichero_builder` source
  changed) starts no drain and no re-exec: the loop reads the rules again in place at the next tick (the `[check]`,
  `[jail]`, `[train]`, `[models]`, `[loop].tell` ... it read once at its start), one `loop` row `rules-reread`; a file
  that does not load leaves the procs as they were and writes one `loop` row `rules-reread-refused`. `[queue]`, `[train]`
  and `[tip]` are read on every tick by `reload_rules`, each with its own `*-cfg-refused` row, apart from this reread. The reread leaves the loop's own
  parts as they are (`queue.KEEP_ON_REREAD`: the watchdog with its `loop_start`, the nightly's runners, the `deps`,
  `gh_watch` and worker-cli jobs, the tip watch's closure): a change of what those read waits for a restart. Only a
  changed source re-execs. Test: `test_loop_survives` (a rules-only edit: no drain, no re-exec, one re-read; a code change with a live
  session and a running chain re-execs within `drain_grace_s`; `test_lane_role`: the watchdog survives a reread and a refused one leaves `TRAIN` and `[queue]` alone).
- `local.queue.no-step-waits-on-a-missing-pane` [GAP] (#7762) — an external lane (not paused, not held, no `no_session`
  alert) whose cursor step has been `queued` over 30 min with no registered pane raises ONE alert naming it, with the
  actions `make-worker` (the lane becomes `kind = worker` when its worktree is under `[jail].workroot`, else refused) and
  `park`. A step whose `start_after` is more than 2 h ahead shows the time in `why_waiting` (`starts after <time>`), and
  one alert a day lists such steps. Tests `fichero-builder/tests/test_external_lane_waits.py`.
- `local.queue.retired-head-is-not-unlanded-work` [GAP] (#7821) — a step in state `retired` or `dropped` is not another lane's
  unlanded work: `other_heads` skips it, so a step is not refused for committing what a retired or dropped step once held.
  Test `fichero-builder/tests/test_work_tree.py`.
- `local.burn.a-lane-never-stops-silently` [GAP] (#7769) — a step carries the `milestone` it was added with and `burn add`
  records the milestone on the lane whatever `add` was; `continue_lane` falls back to the newest step's milestone, and a
  lane that still has none writes one `burn` row `state=no-milestone` instead of stopping without a word. Test
  `fichero-builder/tests/test_burn.py` (its #8414 tests of how a burn verdict closes an issue belong to `local.close.one-decision`).
- `local.train.start-row-and-named-waits` [GAP] (#7816) — every train writes one `train-start` row (`id`, `steps`, `area`,
  `state=started`) when it starts (its own event: `train` rows stay one per train, written at its end); the heavy-lock label
  of a rung names the ladder key of its own thread; the build lock file names its holder, and a train that waits for it
  writes one `build-lock-wait` check row naming the holder (the daily builds when they hold it). Tests
  `fichero-builder/tests/test_heavy_lock.py` (#9189: its slot-count tests count a gate dir each, not a host), `test_train_queue.py` (`test_heavy_lock.py` also holds the #8288 tests of `local.flow.placement-row`, `.atomic-reserve` and `.ring-interleave`, specified in building-fichero-locally.md). Built 2026-12-29 (#8091): `test_heavy_lock.py` also holds `test_a_train_that_waits_during_a_daily_build_gets_the_lock_before_the_daily_builds_next_step`, a test of `dev-workflows.run.build-incremental`, specified in building-fichero-locally.md; its threads wait on events with a 30 s ceiling, not fixed counts. Built 2026-12-30 (#8728): `test_heavy_lock.py` also holds `test_a_default_build_lock_caller_gives_up_at_build_lock_wait_s_with_a_wait_expired_row`, a test of `local.reliable.build-lock-wait-is-bounded`, specified in building-fichero-locally.md. Built 2026-12-31 (#8728): it also holds `test_a_daily_build_whose_runner_build_waits_out_the_lock_could_not_run_there`, a test of the same bullet.
- `local.tests.core-first` [GAP] (#8426, #8425) — the train's Swift selection runs `swift test` on a local Swift package (the
  `swift-core` rung: no app host, so it may run on a hosted macOS runner) for any change under it, and the app-hosted rungs
  (`swift-tests`, `ui`, `ui-smoke`) only when a changed file lies outside the packages. Test: `test_swift_batches.py::test_a_core_only_change_runs_swift_test_and_no_app_host_batch`.
- `local.builder.test-semaphore` [PARTIAL] (#8262) — at most `[jail].test_slots` (default 2; not in harness.toml, the code's default stands) test
  runs go at once on the Mac. A slot is a flock file in the workroot's test-slots dir (a crash frees it). A jailed worker's `pytest`
  is a wrapper first on the worker session's PATH (`work.run_cmd`, and `Jail.argv` for other jailed commands); the try's local fallback (`builder try`, kind tests) and the
  check's pytest rung hold a slot while they run on this Mac (a rung placed on a runner holds none). A run that finds every slot taken waits and says so on stderr, naming the holders
  (the holder-side wait is also a journal `lock` row); no workroot = no semaphore. `python -m pytest` bypasses the wrapper.
  The workroot is writable by the jail user, so slot files are opened with `O_NOFOLLOW` (a non-regular file is refused), the slots dir is opened with `O_DIRECTORY|O_NOFOLLOW` and its files through that handle (a symlinked dir is refused; a slot file that is not a regular file with one link, such as a planted hard link, is refused), made by `mkdir(mode=0o755)` when first created, with no chmod, so the umask can narrow it (the owner creates the dir and the slot and gate files when it installs the wrapper; the jail user locks them read-only, so no mode is world-writable), a slot file that does not exist and cannot be created by this user is skipped, and when none exists the run goes ahead without a slot and says so,
  and the wrapper is written through a temp name and `os.replace` into a `.bin` that must be this user's own directory (otherwise no wrapper is installed and the run takes no slot). Not guarded: a jailed run can hold every slot and stall other jailed runs, whose wrapper waits without a limit. The owner's check rung and `builder try`'s local fallback wait at most `pytest_slots.OWNER_WAIT_S` (600 s) for a slot or the `swift-launch` gate, then say so (journal row) and run without a slot, so a jailed process holding `LOCK_EX` on a 644 slot or gate file cannot hang them. Test: `fichero-builder/tests/test_test_slots.py::test_the_owners_wait_is_bounded_for_a_held_slot_and_a_held_gate_then_runs_without_a_slot`.
  Built: `fichero_builder/pytest_slots.py`. Tests: `fichero-builder/tests/test_test_slots.py`.
- `local.builder.xdist-small` [PARTIAL] (#8262) — a pytest rung that names fewer than `check_tool.XDIST_MIN_FILES` (4) test files runs as one
  process, no xdist (each child is a full interpreter plus fixtures); a larger selection and a whole-tests run keep xdist. A worker's
  `-n auto` is held to `[jail].test_workers` (default 1). Heavy Python admission pauses while a Swift test host launches on this Mac:
  `_swift_here` holds the `swift-launch` gate file of the test-slots dir exclusively for the run, a new test slot waits (and says so) until it ends, a run already in a slot goes on. The wait for the gate is 5 s; a gate held longer, planted as a link or unopenable is logged (stderr and a `gate-skipped` journal row) and the Swift run goes on without it: the gate never fails a Swift rung.
  A Swift run on a runner never asks (no Python slot is taken there). Not measured: no journal was readable on the Mac that built it (swap growth, pytest p95, local fallbacks a day, steps an hour are owed).
  Built: `check_tool.XDIST_MIN_FILES`, `pytest_slots.swift_launch`. Tests: `fichero-builder/tests/test_runner_cores.py` (incl. `::test_the_lock_and_the_dev_extra_carry_pytest_xdist`, #7212), `fichero-builder/tests/test_test_slots.py`.
- `local.train.size-has-a-floor` [OK] (#7762) — `[train].size_min` (unset = 1: no floor, the size halves down to 1 as
  `local.train.size-follows-the-last-result` has it). With it set, the size the memory keeps after a train's result is never
  under min(`size_min`, `max_steps`): a red, unresolved, timed-out or error train halves the size only down to the floor, and
  a green one doubles it as before (`train.next_size`). The search inside a red train still names its culprit and sends it
  back, and a step an unresolved train left unjudged still boards alone next (`local.train.unresolved-rides-alone`): neither
  reads the size. A size typed with `queue train-size` under the floor stands until the next train's result; a size read from the memory file under the floor (written before it) is lifted to it once, on that read, except the docs area's (#6589). Unlike
  `[train].size_floor` (which lifts one pick and leaves the memory at 1), this floor is the memory itself, so the writers'
  pace (`landing_rate`) and the train row's `size` read it too. Measured 2026-12-15 and 12-16: 21 of 103 trains took every
  seat their size allowed while more steps waited; a floor of 4 would have given them 41 more seats. 34 of the 67
  one-step trains carried one step because only one waited (`[train].min_steps = 1` in the live rules), which no size
  changes. 2026-12-27 (#8701): which waiting steps take the seats is GitHub Order first (`local.train.fair-boarding`); the size rules here are unchanged. 2026-12-29 (#9171): a hosted green on the whole-tests rung covers the owed dirs, so a step is never locked out by `owed_wait_until` (`local.train.whole-tests-first-green-wins`). Tests: `fichero-builder/tests/test_train_queue.py::test_with_size_min_the_size_never_falls_under_the_floor_after_any_result`,
  `fichero-builder/tests/test_train_queue.py::test_size_min_unset_is_no_floor_the_size_halves_down_to_one`,
  `fichero-builder/tests/test_train_queue.py::test_with_size_min_a_red_train_does_not_halve_the_next_ones_size`,
  `fichero-builder/tests/test_train_queue.py::test_with_size_min_the_train_after_a_red_carries_four_and_its_search_still_names_the_culprit`,
  `fichero-builder/tests/test_train_queue.py::test_with_size_min_steps_left_unresolved_still_board_alone`. Serves: fast. Built (#8309): a train the loop timed out halves the memory through the same `train_size.remember`, the floor applying. The
  same file holds `local.train.start`'s test that a due train starts before the lane sweep (#8557), which reads no size. Its cleared-step landing tests belong to `local.train.cleared-steps-land-off-cursor`. The same file also holds the hold-order tests of `local.train.live-order-only` and `local.train.conflict-holders-only` (#8759, #8760), which read no size. Its cleared-step landing tests belong to `local.train.cleared-steps-land-off-cursor`. Still held after #8567 (a train restarted on the new tip): `test_with_size_min_the_size_never_falls_under_the_floor_after_any_result` and the size_min tests above pass unchanged. Built (#8799): the file's fake for the ladder's base targets `work.check_since`; no assertion changed. Pinned for the committed value by `fichero-builder/tests/test_train_queue.py::test_the_committed_harness_sets_the_train_size_floor`.
- `local.check.cited-issue-must-exist` [GAP] (#7817) — `do_check` asks `gh issue view` for each issue number the range
  cites, before any rung or train, and fails naming the numbers that resolve to no issue; a `gh` failure that is not a
  missing number judges nothing. The landing's issues step reports such a number as a warning and goes on: a pushed step is
  never refused for it. Test `fichero-builder/tests/test_cited_issues.py`.
- `local.safe.known-good-sha` [OK] (#7762) — the state dir's `builder-good.json` holds the last builder code sha that
  ran `[loop].good_after_min` minutes (unset = 60) with at least one landing and no canary condition
  (`local.safe.canary-reverts`), with the time and the landings counted. `builder rollback` (no argument: that sha;
  `--to <sha>`: another) writes the state dir's `follow.pin`; the loop's follow moves its checkout to the pinned sha
  and re-execs, follows no newer tip while the pin stands, and raises one alert `loop-rolled-back` naming both shas.
  While the pin stands, a `[check]` key the pinned code does not know is left out with one `rules` row
  `ignored-while-rolled-back` naming it (the only case an unknown key does not refuse). `builder rollback --release`
  removes the pin and the next follow goes to the tip. Test: owed, in a new builder test file (a good sha is recorded
  only after the minutes and a landing; `rollback` moves the checkout and holds it; an unknown key is one row, not a
  refusal; `--release` follows the tip). *Tests:* `fichero-builder/tests/test_safety.py`.
- `local.safe.canary-reverts` [PARTIAL] (#7762) — for `[loop].canary_min` minutes (unset = 30) after a re-exec onto a code
  sha that is not the known-good one, the loop watches four conditions: a `loop` row `lane-error`; a `slots` row
  `slots-cfg-refused`; three ticks in a row whose `took` is over 60 s; no landing for 90 min while a step waited in
  `done` or `train` the whole time (this one is watched at any time). `[loop].canary` decides what a trip does: unset
  or `"off"` nothing; `"alert"` one alert naming the condition and the rows; `"revert"` the alert and `builder
  rollback` to the known-good sha, at most once in 6 hours. A trip never touches a worker session, a check or a train.
  Test: owed, in the same new file (each condition trips once on a fixture journal; `revert` writes the pin once and a
  second trip inside 6 h only alerts; the known-good sha itself never trips the first three).

### Phase 1. One list of known reds: only a new red fails a train

The builder keeps four lists today: `base-reds.json` (Swift cases red on the land branch), `pytest-base-reds.json`
(the same for pytest, written by the step's ladder and the nightly), `flaky.json` (Swift cases green on a rerun) and
`known-reds.json` (pytest cases with an issue). A train still runs the base to learn what it could have read, and when
that run does not happen the train proves nothing. This phase makes `base-reds.json` the one list, read before any
base run. No new store. Tests: owed, new cases in `fichero-builder/tests/test_train.py` and
`fichero-builder/tests/test_red_on_base_cases.py`. Serves: reliable, fast.

- `local.reds.one-list` [PARTIAL] (#7762) — with `[train].reds_list = true` (unset = today's four files) `base-reds.json`
  holds every known red of the land branch, of any rung. An entry is keyed by the case's full id (a pytest node id
  with its path from the repo root, a Swift case as the test log names it, `guard:<script name>` for a guard) and
  carries what it has today (`first_seen`, `line`, `base`, `plan`) plus `kind` (`pytest`, `swift`, `guard`), `state`
  (`base-red`, `flaky`), `passes` (green runs in a row), `seen_base` (the newest base sha it was red on) and `fix` (the
  lane and step of its fix step, when filed). The key `_bases` holds, for the last 20 base shas a rung was run on, the
  rung, its red cases, what it covered (dirs or suites, or `all`) and who ran it (a train id, `tip-watch`,
  `tip-full`). On the first load with the key on, the entries of the other three files are copied in once (one
  `reds` row `migrated` with the counts) and those files are no longer written; with the key off nothing changes.
  One writer: every change goes through `train.base_reds_seen` and one new function beside it, under the existing
  `base-reds` lock. Test: owed, in the builder's train tests (the three old files become entries with their kind and
  state; a second load copies nothing; the key off writes the old files).
- `local.reds.only-new-reds-fail-a-train` [PARTIAL] (#7762) — a train's red rung is judged in this order, in
  `train.against_base`, `train.guards_against_base` and the whole-tests judge: (1) failing cases that are entries of
  the list are not the train's; (2) for the rest, a `_bases` record of this rung on the candidate's base sha that
  covered the case answers it with no run: red there is a new entry, green there is the train's new red; (3) only
  cases still unjudged run on the base, once, and the result is written to `_bases` and the list. A train whose every
  failing case is an entry is green for that rung and runs no base run and no search. The train's journal row gains
  `known_reds` (the count subtracted) and `base_runs` (0 or 1 a rung). The culprit search, the flaky rerun and the
  send-back for a new red are unchanged. Test: owed, in the builder's train tests (two trains on one base with the
  same failing case: one base run, not two; a candidate whose only reds are entries lands with `base_runs` 0; a new
  red beside an entry is searched and sent back, and the entry is not named in the finding).
- `local.reds.case-ids-are-placed` [PARTIAL] (#7762) — a failing pytest case is recorded with its path from the repo root,
  and the base rerun of named cases finds its file in any dir of the candidate's tree, not only under the configured
  whole-tests dirs. 22 trains in five days were cancelled as "no whole-tests dir or tree path holds
  test_security_rung.py": the file was a builder test and its id had lost its dir. A case whose file is in no tree is
  run by its whole dir; it never cancels the train. Test: owed, in the builder's train tests (a red builder test on
  the candidate: the base rerun runs that one file; the train is judged, not cancelled).
- `local.reds.listed-cases-still-run` [GAP] (#7762) — an entry is never skipped: its case runs in every train and tip
  run as before and only its verdict is left out. A `base-red` entry leaves the list when it passes in a run on the
  land branch (the tip watch, the nightly, a base run) or in a train that lands; a `flaky` entry after 3 green runs in
  a row, as `local.train.flaky-cases` has it. A case matching a glob of `[train].reds_never` (unset = the contract
  tests dir, the security guards and the migration tests, listed in the committed rules) is never added as `flaky`,
  and as `base-red` only from a run on the land branch itself. Test: owed, in the builder's train tests (an entry that
  passes in a landing train is gone; a `reds_never` case green on a rerun is still the train's red).
- `local.reds.each-entry-has-a-fix-step-a-cap-and-an-end` [PARTIAL] (#7762) — an entry older than
  `[train].reds_fix_after_min` (unset = 120) with no `fix` gets one fix step at the front of the lane that last
  landed a change to the case's file (`queue.front_step`, as the tip watch files one), or of the lane `base-reds-now`
  when none did; the brief is the entry's case, file and last failure line. This replaces the one manager alert and
  the hand-taken `base-reds-brief.md` of `local.train.base-reds-named`. More than `[train].reds_max` entries (unset =
  25) raise one alert and, while over, no new `flaky` entry is added: a case green on a rerun is the train's red
  again. An entry older than `[train].reds_expire_h` (unset = 72) raises one alert naming it and its fix step, and its
  lane takes no new step until that fix step lands; trains keep boarding. `builder status` prints the count, the
  oldest entry's age and the entries with no fix step. Test: owed, in the builder's train tests (an entry at 121 min
  has one fix step on the owning lane and a second pass files none; entry 26 is not added; an entry at 73 h holds its
  lane's next step and no train).

### Phase 2. A red tip is reverted first when one landing made it

- `local.tip.revert-first` [GAP] (#7762) — with `[tip].revert_first = true` (unset = today: a fix step, and a revert
  step only after `FIX_MIN` 120 min) the tip watch files the revert step at once when all four hold: the case was red
  twice on the tip (the watch's own rerun); it was green at the sha in `tip-green.json`; the bisect over the landings
  since names exactly one landing; and fewer than `[tip].reverts_day` (unset = 2) reverts were filed this day. The
  revert step boards alone on the next train of its area and its train runs the rung that was red and, for a diff
  under the build paths, the build. The fix step is filed on the culprit's lane in the same pass; its brief carries
  the red output and says the landing was reverted and the fix lands the change again with the test green. From the
  first red cycle until the revert lands, the red cases are `base-red` entries (`local.reds.one-list`), so trains keep
  boarding. Any condition not met is today's path. Test: owed, in `fichero-builder/tests/test_tip_watch.py` (one
  landing named and red twice: a revert step and a fix step in one cycle, and the area boards; two landings named, or
  the third revert of a day: a fix step only, the clock as today).
- `local.tip.watch-is-on-hourly` [GAP] (#7762) — the committed rules carry `[tip].every_min = 60` and the watch's
  real-runner path is proven once on the machines: a seeded break (a commit on a scratch land branch that fails one
  named pytest case and one named Swift case) is found, bisected to its landing and filed, and the run is recorded in
  `base-reds-log.md`. Until that record exists `revert_first` is refused by the rules check. This is the
  real-runner proof `local.tip.watch-runs-everything` still owes. Test: owed, in the builder's tip-watch tests (`revert_first` with
  no drill record refuses; the drill's fixture repo ends with one escape row naming the seeded landing).

### Phase 3. Two fix rounds, the mechanical fix first

3.4 sends and 2.6 checks a landed step; each extra round costs a check slot and a train seat.

- `local.rework.mechanical-fix-is-not-a-round` [GAP] (#7762) — a red that an autofix class of `[check].autofix`
  explains whole (`autofix.plan` returns a fix for every failing line) is fixed by the loop in one commit and checked
  again before anything is sent to the worker, and counts as no fix round, for a red at the step's check and for a
  red a train sent back alike. A red with a printed remedy but no class (`autofix.fix_hints`) goes to the worker with
  the command first in the finding, as today. Test: owed, in `fichero-builder/tests/test_autofix.py` (a train
  send-back that is only a stale allowlist entry: one autofix commit, one check, `fix_rounds` unchanged, no `sent`
  row). Built: `test_autofix.py` also holds the trailer-order cases (#7313).
- `local.rework.two-rounds-then-set-aside` [GAP] (#7762) — the committed rules carry `[loop].max_rounds = 2` (the code
  default stays 3). A step past the cap is parked with every finding and one alert, as `fix-rounds-spent-parks` does
  today, and its lane goes on. `builder status` prints the count of steps parked by the cap in the last 24 h, and the
  report of `local.throughput.before-after-report` prints, for each guard and each review lens, the reds that reached
  a check twice in the window with no autofix class and no hint, most frequent first: that list is the queue for new
  classes. Test: owed, in `fichero-builder/tests/test_loop.py` (#9189 adds `::test_a_drain_holds_no_check_start_while_a_train_runs_9189` there; round 3 is not sent with the key at 2; the lane's
  next step starts in the same tick). Also in `test_loop.py` (#8733): the fix-rounds test of `run.loop-fix-rounds` (see building-fichero-locally.md). Still owed: #8564 added only an intake test to that file, and it also holds
  `dev-workflows.run.piece-by-piece-landing`'s tests (#8553), which change no round count. #8562 added a SIGTERM test to the
  same file (`local.loop.stop-starts-nothing`, `test_a_sigterm_mid_tick_sends_no_new_step_and_starts_no_check_and_exits_when_in_flight_ends`);
  it is not this bullet's test, which is still owed. #8738 added `test_a_restart_mid_review_starts_the_review_again_and_lands_once` there (`local.restart-resumes-the-night`); it is not this bullet's test either. #8703 updated two stale expectations in that file, `test_done_snapshots_the_lanes_head_into_a_land_tree_and_a_red_tells_its_pane_and_a_re_done_re_takes` (the landed head is refused as #8649 and 9ce7e5d0319 refuse it) and `test_a_bounced_piece_comes_back_alone_an_independent_later_piece_lands_and_a_dependent_one_waits_naming_it` (piece 3 is checked from piece 1's tip); neither changes a round count. #8496 added two land-tree tests to the same file
  (`dev-workflows.run.loop-external-land-writable`); they change no round count either. #8484 added two tell tests there (`local.queue.tell-names-its-step`), likewise no round count. #8565 added three tests there for `local.no-commit-is-never-landed` (a step whose work is already on origin), none of them this bullet's test, which is still owed. (#9175 added review-round tests to the same test file; they change nothing this bullet states.)

### Phase 4. Take out what does not pay

Every key is a thing to keep right at three in the morning. The review of the first draft found switches added on
2026-12-14 that are off, or that say with three keys what one says. Each removal below deletes a behaviour line of the
harness spec, so its commit carries a `Spec-change:` trailer naming the manager's ruling of 2026-12-14 on #7762.

- `local.lean.one-slot-key` [GAP] (#7762) — the ladder slot count is `[check].parallel` and nothing else: with
  `slots_from_runners` on, the count is the fit runners (each inside its `runner_hours`) capped at `parallel`, and at
  least 1 when one runner is reachable; `slots_per_runner` and `slots_min` are removed, and a rules file that still
  carries them loads with one `rules` row `key-retired` each until the committed file drops them (code first, then the
  rules: `local.safe.follow-before-refuse`). With no runner reachable the count is 0 and one alert says so; a floor is
  never applied to a fleet that is not there. Test: owed, in `fichero-builder/tests/test_route.py` (no reachable
  runner: 0 slots and one alert; three fit runners and `parallel = 2`: 2; a retired key loads with its row).
  Built note (#8592 train-slot-reserved, 2026-12-29): `slots_min` still stands; this bullet's removal is not done, and its
  tests above are still owed. The train reserve (a host over its load keeps one slot while a train waits) is not part of
  this bullet; its tests are `fichero-builder/tests/test_route.py::test_a_host_over_its_load_keeps_one_train_slot_while_another_host_is_under`
  and `::test_when_every_host_is_over_its_load_only_the_slots_min_floor_counts`; with `slots_from_runners` off a train holds no slot
  (`::test_with_slots_from_runners_off_a_train_starts_with_zero_free_slots`).
- `local.lean.swap-reads-pressure-only` [GAP] (#7762) — `budget.swap_tight` refuses a machine only when its memory
  pressure is warn or critical, or when no pressure reading exists and swap is over `SWAP_MB_MAX`; the growth rule and
  the hard bound go. Test: owed, in `fichero-builder/tests/test_budget.py` (19 GB of swap at normal pressure is not
  tight; 1 GB at critical is).
- `local.lean.unused-switches-go` [GAP] (#7762) — three switches of 2026-12-14 are removed unless the report shows
  each on and paying by the end of Phase 3: `[check].build_lock_per_runner` and its per-entry trees, locks and
  test-host lock (commit `441be09bc2`), until a second build runner is in `build_remotes`; `[train].gather_min`
  (`[train].min_steps = 2` with `max_wait_min` says the same); `[train].reuse_train_greens` and `train-greens.json`,
  unless it was turned on and the journal shows `rung-reused` rows saving more than an hour a day. Kept switches get
  their two faults fixed instead: the `train-greens.json` write takes a lock (`train.py`, the `rung` closure), and a
  test command's wait for the test-host lock is not counted against its timeout (`check_tool.py`, beside
  `TEST_HOST_LOCK`). Test: owed, in the builder's train and remote-build tests (for each switch kept: its fault's
  case; for each removed: the rules refuse the key after the committed file drops it).
- `local.lean.journal-is-small` [GAP] (#7762) — the `loop` `tick` row no longer carries `lanes` (the per-lane cursor
  list, in every row of a 362 MB file); the journal is rotated at local midnight to `journal-<date>.jsonl` in the state
  dir, the readers that need history (`journal.rows`, the report, the console's day views) read the last
  `[loop].journal_days` files (unset = 7), and files older than 30 days are compressed. `[loop].only` is pruned by the
  loop of lane names whose every step is landed or dropped, with one `queue` row `only-pruned`. Test: owed, in
  `fichero-builder/tests/test_journal_cached.py` (a row before midnight is read after the rotation; the tick row has
  no `lanes`; a finished lane leaves `only`).
- [PARTIAL] `local.lean.journal-cache-is-bounded` (#8550) — the loop held 4.7 GB after 36 h and the status page 2.2 GB within 25 minutes of a
  restart, because `journal.read_cached` kept every parsed row of every key for the life of the process. A reader that passes `cap`
  keeps the newest `cap` rows of its key (never over `HARD_CAP`); with no `cap` (the default) a key keeps every row, so the
  history readers see all of theirs: `bulk_triage` apply, recheck and undo read only `triage-bulk` and `landed` rows by marker,
  and `roadmap_rows` reads by time window. Only the loop's tick path and the status page pass a cap; the status page reads `journal.status_rows()` (noise skipped at parse time, a
  `TAIL_ROWS` window) plus the last 20 `tick` rows for the heartbeat; the tick-path readers (`heartbeat_check`, the velocity check,
  `run._spent_today` and `_spent_week`) use cached filtered readers (`velocity_rows`, `cost_rows`, `markers`), never the whole-file
  `journal.read()`. Test: `fichero-builder/tests/test_journal_bounded.py` (`test_cached_rows_stay_under_the_cap_over_many_ticks_and_renders`,
  `test_a_cap_keeps_the_newest_rows_and_new_bytes_still_parse`, `test_the_rendered_rows_are_in_time_order`,
  `test_the_tick_path_readers_never_read_the_whole_file`).
  The Roadmap keeps its full 90 days: `journal.roadmap_rows()` reads only `landed` queue, `eta` and `burn-verdict` rows by a 90-day time window, never the row cap.
  Test: `test_the_roadmap_keeps_a_90_day_old_landing_past_the_row_cap`.
  An old backlog-triage batch is still undone past the caps: `fichero-builder/tests/test_bulk_triage.py::test_undo_reaches_an_old_batch_beyond_the_journal_row_caps`.
  Alert lookups read by marker, uncapped: the console's open-alert list and `queue.answer` read `journal.alert_rows()` (every `alert` and `alert-answer` row), so an alert older than the caps is still shown and answerable.
  Test: `test_an_unanswered_alert_older_than_the_caps_is_listed_open_and_answerable`.
  Every alert reader goes through `alert_rows()`: `queue.answer`, `close_alerts`, `auto_retry_mechanical`, `start_error_block`, `stray_alert` and the `plan` alert's duplicate check, `waiting.save_ruling`, and `check_tool._rung_alert` and the build-remote streak check; `heartbeat_check` and `check_stall` keep their `KEY_CAP` marker reads (their alerts are one per silence).
  Test: `test_every_alert_reader_sees_an_old_open_alert_past_the_caps`.
  Decisions: bounded journal cache, owner 2026-12-23 (#8550).
- `local.flow.blocked-is-seen-and-holds-what-depends` [GAP] (#7762) — this corrects
  `local.speed.blocked-is-set-aside`, which parks with no word to anyone. A turn is BLOCKED only when the turn's last
  non-empty line starts with `BLOCKED:` (the regex in `run.py` is anchored to the final line, not to any line). The
  queue still parks the step with no question, and: one alert a lane a day lists that lane's BLOCKED steps with what
  each names; later steps of the lane that name the parked step in `depends` are held with it, not started; and when
  the step or issue a BLOCKED line names lands or closes, the step is unparked in that tick. Test: owed, in
  `fichero-builder/tests/test_dry_run.py` and the loop tests (a BLOCKED line in mid-turn is not a block; two BLOCKED
  steps of one lane are one alert; the named step's landing unparks it). Built (#8727): the missing-tool alert's test is in `fichero-builder/tests/test_dry_run.py`; the BLOCKED cases remain owed.

### Phase 5. Issues are filed at the pace they close

Last week 349 issues were opened and 88 closed; of 350 sampled, 187 were filed by the builder into milestones later
than the current phase. The spec is the backlog; an issue is for work that is next.

- `local.issues.filed-for-the-current-phase-only` [GAP] (#7762) — `builder steps` and `builder milestone` file a step
  issue only for a Build order step of the current phase and the one after it (the retired roadmap data names the phase); a
  later step stays a heading in its spec, and its issue is filed when its phase becomes current. Behind
  `[triage].file_ahead` (unset = every step, today; the manager sets 1). Test: owed, in the builder's steps tests (a
  spec with steps in three phases files the first two; moving the phase files the third; nothing is filed twice).
- `local.issues.filing-follows-closing` [GAP] (#7762) — every filer in the builder (`file_tool`, `issue_actions`,
  `review`, `perf_warnings`, `deps_weekly`, `stale`, the known-red filer in `check_tool`, `triage`) asks one function
  before `gh issue create`: over the trailing 7 days, issues the builder opened may exceed issues closed by at most
  `[triage].open_over_closed` (unset = no limit; the manager sets 10). Past it a finding is appended to the state
  dir's `findings-held.jsonl` with its title, body and source, one `issue` row `held`, and is filed oldest first when
  the count allows. A red on the land branch, a security finding and an owner's request are never held. Test: owed,
  in a new builder test file (at the limit the eleventh finding is held and filed after a close; a security finding
  is filed at once).
- `local.issues.findings-stay-out-of-plan-milestones` [GAP] (#7762) — a finding of the sweep, a review or a scanner is
  filed with the one label `finding` and no milestone; only `builder triage` moves one into a plan milestone, and only
  into the current phase. Test: owed, in the same file (a review finding carries the label and no milestone).

### Measuring

- `local.throughput.before-after-report` [OK] (#7762) — `builder throughput --since <date> --until <date>` prints,
  a day and for the window, the fourteen numbers of "Baseline and the numbers to compare" from the journal files and
  `gh` alone, each computed as that table says, then the trains by result and the table of "The arithmetic";
  `--json` gives the same as one object; `--against <since> <until>` prints two windows side by side with the change.
  The loop writes one `throughput` journal row at local midnight with the day's numbers. A fixture journal cut from
  2026-12-10 to 12-14 pins the baseline column. This carries `local.throughput.velocity-is-reported`. Test: owed, in a
  new builder test file (the fixture prints 26.8 landings a day, 44% green, 1.37 steps a train, 3.4 sends). *Tests:* `fichero-builder/tests/test_throughput.py`.
- `local.throughput.daily-speed-row` [OK] (#9179) — the loop's one `throughput` row a local day (`throughput.daily_row`) carries, beside its
  numbers, the five measures that explain a slow day (one path: `throughput.compute`, no second daily row): `loop_gap_h` (the sum of gaps over
  10 minutes between `loop tick` rows, a gap counted on the day its end tick is in), `trains_by_area` and `green_by_area` (a train row with no
  `area` counts in the apps area), `green_min50_by_area` (median green train minutes), `app_busy_h` (the union of the apps track's trains' spans),
  `steps_per_green`, `first_pass` (landed steps with at most one check), `checks` (per landed step), `session_h` (writer-hours, the `cost` seconds)
  and `zero_landing_session_h` (the writer-hours of lanes with no landing that day). The velocity check writes an hourly `speed` row (`kind`
  rolling: the same numbers over the 24 h before). The jailed lanes' `cost` rows come from the worker's shared journal (`[jail].workroot`, its
  `state` folder, read through `journal.worker_journal`); only its `cost` rows are read. Four velocity rules (`watchdog.speed_rules`, merged into
  `watchdog.velocity`) alert: a loop gap over 10 minutes in the last hour; apps-area green under 50% over the last 10 of its trains; first pass
  under 40% over the last 20 landings; zero-landing writer-hours over 30% of the last 24 h. *Tests:* `fichero-builder/tests/test_speed_row.py`
  (the fixture `tests/fixtures/journal-day.jsonl` gives 75 landed and 53 green of 68 trains for 2026-12-26; each rule fires once on rows that cross
  its line; `::test_the_workers_shared_cost_rows_count_and_a_ticks_call_does_not_cut_the_tick_history`). Built (#9315): the row also carries `cache`, the Swift and Python hit rates and median build seconds of that day's `ci` rows (`history.caches`); test `fichero-builder/tests/test_throughput.py::test_the_daily_row_carries_the_swift_and_python_cache_hit_rates`.
- `local.throughput.a-train-row-says-why` [OK] (#7762) — every `train` row with `result` carries `cause`, one of
  `green`, `new-red`, `base-red` (the base could not answer), `flaky`, `infra`, `conflict`, `timeout`, `restart`, set
  where the result is made, so the report counts causes without reading `detail`. Test: owed, in the builder's train
  tests (one train of each cause). *Tests:* `fichero-builder/tests/test_throughput.py`.

- `local.throughput.hosted-swift-beside-the-macs` [PARTIAL] (#7762) — hosted macOS runners are capacity beside the iMac and the Pro, never a
  replacement. `.github/workflows/swift-shards.yml` (dispatch inputs `sha`, the candidate, and `ref`, the train or branch the cache is keyed
  by; its push trigger stays for `trial/**` and now covers `integration`: that push runs only the build and its cache save, not the enumeration, the pack, the uploads or the shards, and its runs queue one behind the running one; it seeds the `integration-` entries for a train's first build when no entry of its own `ref` is warm yet, and a dispatch on `integration` still runs every job, #9184) builds the candidate once (DerivedData cached per `ref`, saved right after the build so a cancel keeps it, unchanged files' mtimes restored,
  compilation cache off, the summary says whether the cache was warm; a warm build under 10 minutes and the green rate over a day are unmeasured, #9184), splits the tests into four shards by suite (the last runs everything not named) and uploads `result-N`. The
  key `[ci].hosted_swift = "off" | "report" | "rung"` (default off, `hosted_swift.py`): `report` runs it beside the swift-tests rung of a
  train and journals one `ci` row `hosted-swift` (the verdict, the Mac's, `agreed`); `rung` makes it the swift-tests rung when no declared
  Mac has a free build slot. The candidate is pushed to `hosted-swift/<id>` (a prefix no workflow listens on, so the push starts no `tests.yml` run) and the branch deleted after; report mode journals its row from its own thread and never holds the rung. The run's failing cases in the train's
  selected suites, minus the known reds of the base (`base-reds.json`, any spelling of a case), are the train's red; a failing case in a
  suite the train did not select is `outside` and not judged, since the base reds cover only the suites the base ran; a run still queued or running at `[ci].wait_min`,
  one that never showed up, a cancelled job, a failed build job or a shard without a result is held (`NOT RUN`), never red.
  Measured (trial runs 49440687182 cold, 49450210117 and 49453197393 warm): a warm run is about 20 minutes, every test ran (9,498) with the
  single job's failure set; expect about 3 hosted macOS slots free, not 5. Test: `fichero-builder/tests/test_hosted_swift.py` (a faked gh:
  the dispatch arguments, the known-red subtraction, a red outside the selected suites is not new, a queued or timed-out run is a wait; an id no built target declares is refused at once, naming it, #8638). Also (#8737): a whole train's rung through the report-yml thread, `test_hosted_swift.py::test_a_whole_train_swift_rung_on_report_yml_decides_on_the_mac_never_waits_for_github_and_journals_one_report_row`. Open: no test drives the train wiring's rung branch or its deciding branch (the report-yml branch is driven by `real_runners`, #8737). Built (#9184) tests: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_hosted_swift_cache_is_saved_right_after_the_build_and_an_integration_push_only_seeds_it` and `::test_the_security_workflow_keeps_no_uv_cache`.

- `local.throughput.python-rungs-on-hosted-linux` [OK] (#7762) — `[ci].hosted_python` = `off` (default) | `report` | `rung`.
  `python-check.yml` (read-only token, no secrets, dispatched from the pinned `builder/guards` ref) takes `sha`, `base`, `paths`
  (the changed tests and the `whole_tests` dirs under `fichero-server/` or `fichero-builder/`, the builder suite among them
  when builder code changed), `owed` (files that must be red on the base) and `key`; job `python (base)` runs each owed file
  from the head over the base tree, job `python (head)` runs the paths. In `rung` the red-on-base rung dispatches it
  (`actions.fetch_python`) and takes a hosted green only (the Mac's red-on-base subtracts no known reds, so neither does this),
  as its own result, so the Mac runs no pytest for it and holds no
  heavy slot while the run waits. Anything else runs the Mac rung, which judges (its exemptions and approvals live there): a
  red on the hosted run, a red owed with no changed test (the Mac's "no test file changed" refusal), an owed file that passed on the base, a run that never started in `[ci].start_min` (journal
  `actions-local`), a queued or timed-out run (journal `actions-wait`), a push blocker, a path outside the two packages, a missing or unreadable pinned `harness.toml` `[ci]`, or a changed or owed
   test file that names `macos_only` at the head (read from the head's blobs; the hosted run deselects it, so the Mac runs the whole Python rung),
   or a changed test that red-on-base runs no base pass for (named by an `Already built:` commit, data-only, a pure move, trim-only or
   timeout-only: `base_skip`, the one predicate both use, since the Mac refuses a source change they alone excuse).
  `report` runs both and journals one `ci` row `python-report` with `agree`. Metric: Mac slot-minutes per check, from the
  `red-on-base` rung's `seconds` before the switch is `rung` and after (`builder throughput`), and the share of `python-report`
  rows with `agree`; `rung` is turned on after seven days of `report` rows agree. Test: fichero-builder/tests/test_ci_hosted_python.py
  (dispatch arguments, no run started, queued run, infrastructure end, a hosted red is the Mac's to judge, no changed test, report agreement).
  Built (#8474): the base job is red only when pytest exits 1 (a failing assertion); exits 2 to 5 (interrupted, collection, internal, usage, no tests) print `NOT RUN` and fail the job without being a red. Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_the_base_leg_is_red_only_on_a_failing_assertion_and_every_other_failure_is_not_run`. Open: a `--timeout-method=thread` timeout can still exit 1.

- `local.throughput.hosted-train-track` [PARTIAL] (#7762) — `[train].hosted_track` = `off` (default) | `report` | `on`, and
  `[train].hosted_min_steps` (default 3, 1 or more). While a local train runs and no hosted train does (a running second train does not shut it out), `on` boards that many waiting steps
  that touch no app file (`touches_app`) as a train of their own, id suffix `-h`, merged onto the local train's candidate so the two never
  conflict on merge order (`_pick_train(..., hosted=True)`; the local train's `train_base` rule makes it land only after the train ahead
  lands, and rebuilds it onto the new base when that one goes red). `hosted_track.run` pushes the candidate to
  `builder/train-hosted-<id>`, dispatches `tests.yml` there (the changes job runs only the tiers the candidate's diff from the land branch
  touches, as on `train/<id>`) and judges the run with `ci.judge`: a case red on the candidate and on the base is not a red. A red goes to
  the local train's step search; a run that never starts, hits the API cap, cannot be dispatched or times out is `infra` or `timeout`,
  never a red, and its steps go back to the local queue. The branches are deleted after. `report` runs the local train's own candidate
  there once per train and journals one `ci` row `hosted-track-report` with `agree` overall and per rung, landing nothing. Metric:
  landings per hour with the track `on` against `off` (`builder throughput`), and the share of `hosted-track-report` rows that agree.
  Test: fichero-builder/tests/test_hosted_track.py (a faked gh: the dispatch and branch order, a run that never starts, an API that is
  down, known-red subtraction, conflicts, report agreement, the queue boarding on the local candidate and landing after it).
  A step whose area an open tip-watch escape holds (`tip_watch.held_areas()`, read once per pick) does not board the hosted track, and
  neither does a step stacked on one that was left out. Test: `fichero-builder/tests/test_train_queue.py::test_the_hosted_pick_leaves_a_tip_held_area_and_a_child_of_its_step`.
  Open: tests.yml's Swift job is report-only and the hosted track runs no Swift build or shards, so steps that touch the app stay on the
  local train; no test drives `real_procs`'s `hosted_report` and `train_run(hosted=True)` wiring.
- `local.throughput.hosted-track-has-its-own-slot` [OK] (#8426, #8425) — the hosted train runs in its own slot (`queue.HOSTED`), beside the
  second train's (`queue.SECOND`): a running second train does not shut the hosted track out, and a running hosted train does not stop the second train on the first one's candidate (`local.train.second-train-on-the-first`). The
  hosted track boards while no hosted train runs. Test: fichero-builder/tests/test_hosted_track.py::test_a_hosted_train_boards_while_a_second_train_runs and, the other way, fichero-builder/tests/test_hosted_track.py::test_a_second_train_boards_while_a_hosted_train_runs.
  Built: the report plans in `fichero-builder/tests/test_hosted_track.py` give a failing check a second failing run, as a real re-run does (#8762).

- `local.throughput.preboard-affected` [OK] (#6589; review 2026-12-19: the builder lands about 2 steps an hour against 5-6, and a
  whole-test red found only on the combined train costs the whole train) — `[check].preboard_affected` (default false). On, the unit
  rung runs at the step's own check with no `[check].always_tests`: the tests `affected.select` picks for the step's diff (the importers
  of every changed source file, through dynamic loaders), minus changed tests that already ran in red-on-base. A change reachability
  cannot place (a conftest, a fixture, a schema, a root file) runs the narrowest area suites instead of every suite
  (`affected.area_suites`): the `[check.whole_tests]` dirs its prefixes map to, else the touched package's `tests` dir; if any changed
  path maps to neither, the whole suite runs. A red that is also red on the base is left out as a known red; any other red fails the
  step before it boards a train. The train's own obligations are unchanged. Off, the rung is skipped without `always_tests`, as before.
  Metric: steps sent back by a train for a whole-test red, per week. Test: fichero-builder/tests/test_preboard_affected.py (the key off
  by default, a shared change fails before boarding and an unrelated area stays unexecuted, an unplaceable change runs only its area,
  a mixed change with an unplaceable path runs the whole suite, a red on base too is left out).

- `local.throughput.hosted-path-equivalence` [GAP] (#6589; review 2026-12-19: `python-check.yml` accepts ASCII paths only,
  `tests.yml` deselects only `macos_only` while the roadmap reserves `requires_apple_intelligence` for Macs too, and no landing test
  covers non-ASCII file names) — before a hosted run may take a rung from the Mac, one check proves the hosted run covers what the
  Mac's rung covers. (1) Shards: the hosted shards together select exactly the tests the Mac's rung selects for the same paths;
  a test in no shard, or in two, fails the check. (2) Markers: every marker that keeps a test off hosted Linux (`macos_only`,
  `requires_apple_intelligence`) is deselected on the hosted run and still run by the Mac's rung; a test with a Mac-only marker
  that no Mac rung runs fails the check. (3) Paths: a changed path that is not plain ASCII (decomposed or precomposed Latin with
  combining marks, MUFI private-use characters, Arabic and Hebrew, Chinese and Thai without spaces, Japanese vertical-writing
  sources, Devanagari and Bengali, names with spaces, and Git's quoted form of each) is classified, guard-selected and
  failing-case-identified identically on both sides and round-trips the journal; where `python-check.yml` cannot take such a path
  the Mac runs that rung and the journal names the path as the reason, so the test is not lost. A result the check cannot
  establish is "no equivalence", never agreement. Vertical layout itself is outside this pipeline. Serves: reliable. Test (to
  write): fichero-builder/tests/test_hosted_track.py (a test in no shard, a test in two shards, a Mac-only marker
  with no Mac run, one specimen per script family through classification and the local fallback).

### Phase 6. Machine speed: hand-offs and waits are seconds (#9110)

Owner 2026-12-28: "we want to move at machine speed. instant messages. instant carry on. delays are seconds not hours.
use github actions, pro, imac for building." Measured 2026-12-28: 0 landings; green wave steps waited hours for a train; one
train at a time ran its rungs in series on the iMac (swift-tests alone 25+ min); questions and alerts waited for the
manager's 15-minute watch; hung trains waited for a person. Depends on #9109 (OS locks, a train per process, SQLite state).
Each behaviour below names its measured target; the metric of `local.speed.waiting-seconds-per-landing` reads them all.

- `local.speed.event-driven-handoffs` [GAP] (#9110) — a worker's DONE, a check result, an alert and a ruling each wake the
  next action through a file-watch or queue event, not on the next loop tick or watch: the event writes one row to the
  queue and the consumer is woken by it. Target: from the event to the next action's start, p95 under 5 seconds, measured
  from the journal row's time to the consumer's first row. The tick stays as the fallback that finds a missed event.
  Test (to write): test_event_handoffs.py (a DONE, a check result, an alert and a ruling each start
  their consumer inside the target with the tick stopped; a lost event is found by the next tick).

- `local.speed.rulings-answer-alert-classes` [GAP] (#9110) — a standing ruling answers a known alert class at once, with no
  manager wait: the alert is matched to a ruling by class, the answer is journalled with the ruling it cites, and only an
  alert no ruling matches reaches the manager, pushed at that moment (not on the 15-minute watch). Target: a known class
  answered in under 5 seconds; a new question pushed in under 5 seconds. Test (to write):
  test_ruling_answers.py (a known class is answered and cites its ruling, an unknown one is pushed
  and not answered, no answer is given without a ruling).

- `local.speed.rungs-run-in-parallel-across-machines` [GAP] (#9110) — a train's rungs run at the same time on different
  machines: unit tests, guards and whole-tests on the iMac; the Swift build and tests on GitHub Actions standard macOS
  runners (free on this public repo, never `-xlarge`) and on the Pro. The train lands when every rung is green; a rung
  that finds no machine waits with a timeout (`local.speed.every-wait-has-a-timeout`), never runs a second time on the
  iMac in series. Target: a train's wall time is its longest rung plus 60 seconds, not the sum. Test (to write):
  test_parallel_rungs.py (the rungs start together, the train waits for all of them, one red rung
  fails it, a `-xlarge` runner label is refused).

- `local.speed.stacked-trains-per-area` [GAP] (#9110) — several trains run at once, one per area, and within an area the
  next train starts on the previous train's candidate instead of waiting for it to land (this extends
  `local.train.second-train-on-the-first`, which stays the rule for its depth and its 4-of-5 gate). A train whose base
  did not land restarts on the new base and is not a red. Target: no train waits for a landing before it starts while its
  area's gate is open. Test (to write): test_stacked_trains.py (two areas run together, a second
  train in one area starts on the first's candidate, a failed base restarts the next one and counts no red).

- `local.speed.every-wait-has-a-timeout` [GAP] (#9110) — every wait the builder makes (for a slot, a lock, a runner, a hosted
  run, a pane, an answer) has a timeout and writes a `wait` journal row with its `kind`, `started`, `ended` and `result`
  (`ok` or `timeout`); a timeout is an alert or a retry by a ruling, never a silent hang, and a hung train is ended by the
  builder, not by a person. Target: no wait without a row; no train alive past its limit. Test (to write):
  test_wait_rows.py (each wait kind writes a row, a wait past its timeout ends and alerts, a hung
  train is ended).

- `local.speed.waiting-seconds-per-landing` [GAP] (#9110) — the dashboard shows `seconds waiting per landing`: the sum of
  the `wait` rows' seconds in a window divided by the landings in it, with a target set in harness.toml (`[speed].
  target_wait_s`), and one hourly report row of it. Zero landings reports the waiting seconds and no division. Test (to
  write): test_wait_metric.py (the ratio from fixed rows, zero landings, the hourly row once an
  hour).

## Later, if the metrics say so

Not built now. Each has the number that would start it, read from `builder throughput` after 48 hours of Phases 0 to 3
running. The first draft of this plan had them as phases; the review moved them here because the pipe is not yet full
and each adds a moving part.

| Idea | Start it when | Why not now |
|---|---|---|
| Trains and checks as detached runs that a re-exec adopts by run id | restart cost stays over 5 cut checks or 60 drain minutes a day with `drain_grace_s = 120` | measured cost today is 9 checks and 130 minutes in 5 days; Phase 0 removes the false blocks, and a train already resumes from its record |
| One train an area at the same time (`local.train.areas-run-at-once`) | a non-Swift step's `train` to `landed` wait is over 30 min at the median behind a Swift train, with green share over 75% | needs the tip watch proven (Phase 2) |
| Hosted Macs run a whole Swift check beside the iMac and the Pro | built: `local.throughput.hosted-swift-beside-the-macs`, behind `[ci].hosted_swift`; read `hosted-swift` rows' `agreed` and `seconds` before `rung` | warm run about 20 min (trial) |
| A second train on GitHub's hosted runners | built for non-app steps: `local.throughput.hosted-train-track`, behind `[train].hosted_track`; compare landings per hour `on` and `off`, and read `hosted-track-report` rows' `agree` | Swift stays on the Macs |
| Swift tests in shards on every Mac (`local.throughput.swift-tests-in-shards`) | the swift-tests rung is over 12 min at the median, or Swift trains wait over 10 min for a build tree, and two more Macs are runners | 4 to 8 min a run today; one build host |
| Train rungs on hosted Linux (`[ci].train = "required"`, `local.ci.train-lands-on-green-checks`) | whole-tests plus security hold a runner over 8 h a day, and seven days of `report` rows agree | the rule that refuses `required` before agreement already exists; the CHECK's Python rungs are built (`local.throughput.python-rungs-on-hosted-linux`, `[ci].hosted_python`) |
| A flakiness run for new and changed tests at the check | more than 5 new `flaky` entries a week come from tests under 7 days old | the list (Phase 1) shows whether new tests are the source |
| A policy table that answers routine alerts on a clock | decision wait (metric 11) stays over 10 a day after Phases 1, 3 and 4 | red-on-base, pinned and review semantics do not change in this plan; 13 auto rules exist |
| Train size by +1 and halving | steps a train stay under 3 with over 6 waiting at the median | `local.train.size-follows-the-last-result` already halves and doubles; `local.train.size-has-a-floor` stops the halving at `[train].size_min` |
| Bisect beside the queue, a second train deep | culprit search holds an area's lane over 60 min a day | `extra_runs` were 42 on 39 red trains |
| One rules source with an override that expires | `rules` rows `live-differs` stand over 24 h after Phase 4 | Phase 4 removes keys; `local.selftest.command` already says when live and pinned differ |
| An inbox and a morning page for the owner | alerts with action `ask-owner` wait over a day | `manager/questions-pending.md` and the BLOCKED alert of Phase 4 carry it for now |

Does not transfer at this size (from the research): a learned speculation tree, Bazel or remote execution, a
without-patch run for every red, fix-forward with minimal gates, Xcode Cloud as a train rung.

## Rollout rule

1. One phase a landing. A phase's code lands with every new behaviour behind its key, off.
2. Code before rules: a key reaches the committed `harness.toml` only in a later commit than the code that reads it,
   and only after the loop runs that code (Phase 0's `follow-before-refuse` is the first thing landed, by hand-follow).
3. A key is flipped by a config commit of its own, at most one flip every 2 hours, never while a train runs, with the
   `builder throughput` numbers of the 2 hours before in the commit message.
4. A flip is reversed by reverting its commit; code is reversed by `builder rollback`.
5. Nothing in this plan changes what a pinned check, a review or a security rung accepts.
6. After Phase 3 has run 48 hours, `builder throughput --against` decides what in "Later" starts, and Phase 4's
   removals.
7. One order for the hosted and overlap work (#6589; review 2026-12-19). Each stage starts only when the one before it has met
   its promotion criterion for the minimum observations and elapsed time below; a train or report with no verdict counts as no
   observation, never as agreement.
   a. Candidate publication guarded and verdicts trustworthy (`local.throughput.hosted-train-track`'s scan gate, genuine executed
      failures, `local.throughput.hosted-path-equivalence`). Promotion: the check passes on the last 20 hosted candidates.
   b. `report` mode: the hosted run of the local candidate, journaled per rung. Promotion: at least 10 reports with a verdict on both
      sides over at least 7 days, every one in agreement, with the same selection, a current base and complete shard artifacts.
   c. `on` for steps that touch no app file, one hosted train beside the local first train. Promotion: 7 days with no hosted train
      landing a step the local rung would have refused.
   d. Overlap (a second train on the first one's candidate): only with restart-safe area memory, parent cancellation and held-area
      exclusion tested, and measured agreement kept apart from train greenness.
   e. Depth three: only after d has held for 7 days, with the limit stated per area, per runner and globally, probe and hosted
      trains counted.
8. Rollback prerequisites, checked before a stage's key is flipped: `builder rollback` restores the last known-good sha; the key's
   flip commit reverts alone; a hosted train in flight is cancelled by the revert, its branch ref is deleted, and its steps return
   to the local queue; a canary after the revert shows the local path as before. A stage with no tested rollback does not start.

## What this changes in other specs

In `building-fichero-locally.md` (notes appended 2026-12-14; each line's status is unchanged until the line here is built):

| Line there | What happens to it |
|---|---|
| `local.train.base-reds-named` | its list becomes the one list (`local.reds.one-list`); its 2-hour alert and brief are replaced by the fix step of `local.reds.each-entry-has-a-fix-step-a-cap-and-an-end` |
| `local.train.flaky-cases` | `flaky.json` becomes entries of state `flaky`; the 3-pass rule is kept |
| `local.train.swift-tests-against-base`, `local.train.whole-tests-against-base` | the base run happens only for cases the list and `_bases` do not answer (`local.reds.only-new-reds-fail-a-train`); a red package never discards the parallel packages already run (`keep_ran`, #9191) |
| `local.loop.follows-landed-code` | gains the rules-newer follow and the pin (`local.safe.follow-before-refuse`, `local.safe.known-good-sha`) |
| `local.tip.watch-runs-everything` | the real-runner proof it still owes is `local.tip.watch-is-on-hourly`; revert-first is new |
| `local.speed.blocked-is-set-aside` | corrected by `local.flow.blocked-is-seen-and-holds-what-depends` |
| `local.flow.check-slots-from-runners`, `local.flow.runner-hours` | `slots_per_runner` and `slots_min` go (`local.lean.one-slot-key`) |
| `local.speed.swift-runs-side-by-side`, `local.train.gathers-what-is-near`, `local.train.green-rungs-are-not-run-twice` | removed unless measured to pay (`local.lean.unused-switches-go`) |
| `local.loop.tick-reads-new-rows-only` | the journal is also rotated daily (`local.lean.journal-is-small`) |
| `local.throughput.velocity-is-reported` | carried by `local.throughput.before-after-report` |
| `local.train.areas-run-at-once`, `local.throughput.swift-tests-in-shards`, `local.train.red-is-proven-off-the-lane` | stay [GAP]; "Later, if the metrics say so" holds the number that starts each |

In `base-reds-log.md`: the log stays the human record of fixes; the tip-watch drill of Phase 2 is recorded there.

## Risks

- **A listed red hides a new break in the same case.** A case red on the base stays out of the verdict, so a step that
  breaks it another way is not seen until the fix rides. Held by: the cap of 25, the fix step at 2 hours, the lane
  hold at 72 hours, `reds_never` for contract, security and migration cases, and the fix step's own train, where the
  case must pass.
- **An automatic revert or rollback acts on a wrong reading.** Held by: revert only on red twice, green at the last
  green sha and one landing named, two a day at most, and refused until the watch has found a seeded break; the
  canary starts as `alert`, reverts at most once in 6 hours, and never touches a session, a check or a train.
- **The plan's own deploys stall the line, as on 2026-12-14.** Held by: Phase 0 first, code before rules, one flip
  every 2 hours, every behaviour behind a key that is off, and `builder rollback`.

## Build order

Each step is one issue under the milestone. Sizes: S under a day, M one to two days.

### Stage 0 — safety

#### Step 0.1 — the loop follows before it refuses, and a drain has a short clock (#7762)
- Behaviours: `local.safe.follow-before-refuse`, `local.safe.drain-has-a-short-clock`
- Tests: fichero-builder/tests/test_follow_landed.py
- Size: S

#### Step 0.2 — a known-good sha, one-command rollback, and the canary (#7762)
- Behaviours: `local.safe.known-good-sha`, `local.safe.canary-reverts`
- Tests: fichero-builder/tests/test_follow_landed.py
- Depends on: 0.1
- Size: M

#### Step 0.3 — the before-and-after report (#7762)
- Behaviours: `local.throughput.before-after-report`, `local.throughput.a-train-row-says-why`
- Tests: fichero-builder/tests/test_rung_stats.py, fichero-builder/tests/test_train.py
- Size: S

#### Step 0.4 — the Python rungs of a check on hosted Linux (#7762)
- Behaviours: `local.throughput.python-rungs-on-hosted-linux`
- Tests: fichero-builder/tests/test_ci_hosted_python.py
- Size: S

#### Step 0.5 — a second train on hosted runners (#7762)
- Behaviours: `local.throughput.hosted-train-track`
- Tests: fichero-builder/tests/test_hosted_track.py
- Size: M

#### Step 0.6 — hosted shards, markers and non-ASCII paths are proven equivalent before a rung moves (#6589)
- Behaviours: `local.throughput.hosted-path-equivalence`
- Tests: fichero-builder/tests/test_hosted_track.py
- Size: M

### Stage 1 — the known reds

#### Step 1.1 — one list, read before any base run (#7762)
- Behaviours: `local.reds.one-list`, `local.reds.only-new-reds-fail-a-train`, `local.reds.case-ids-are-placed`
- Tests: fichero-builder/tests/test_train.py, fichero-builder/tests/test_red_on_base_cases.py
- Depends on: 0.3
- Size: M

#### Step 1.2 — listed cases run, leave, and each has a fix step, a cap and an end (#7762)
- Behaviours: `local.reds.listed-cases-still-run`, `local.reds.each-entry-has-a-fix-step-a-cap-and-an-end`
- Tests: fichero-builder/tests/test_train.py
- Depends on: 1.1
- Size: M

### Stage 2 — the tip

#### Step 2.1 — the watch on hourly and proven; revert first (#7762)
- Behaviours: `local.tip.watch-is-on-hourly`, `local.tip.revert-first`
- Tests: fichero-builder/tests/test_tip_watch.py
- Depends on: 1.2
- Size: M

### Stage 3 — rework

#### Step 3.1 — the mechanical fix first, then two rounds (#7762)
- Behaviours: `local.rework.mechanical-fix-is-not-a-round`, `local.rework.two-rounds-then-set-aside`
- Tests: fichero-builder/tests/test_autofix.py, fichero-builder/tests/test_loop.py
- Size: S

### Stage 4 — deletions

#### Step 4.1 — one slot key, swap by pressure, BLOCKED seen (#7762)
- Behaviours: `local.lean.one-slot-key`, `local.lean.swap-reads-pressure-only`, `local.flow.blocked-is-seen-and-holds-what-depends`
- Tests: fichero-builder/tests/test_route.py, fichero-builder/tests/test_budget.py, fichero-builder/tests/test_dry_run.py
- Depends on: 0.1
- Size: M

#### Step 4.2 — unused switches go, and the journal is small (#7762)
- Behaviours: `local.lean.unused-switches-go`, `local.lean.journal-is-small`
- Tests: fichero-builder/tests/test_train.py, fichero-builder/tests/test_journal_cached.py
- Depends on: 3.1
- Size: M

### Stage 5 — issues

#### Step 5.1 — issues filed for the current phase, at the pace they close (#7762)
- Behaviours: `local.issues.filed-for-the-current-phase-only`, `local.issues.filing-follows-closing`, `local.issues.findings-stay-out-of-plan-milestones`
- Tests: fichero-builder/tests/test_triage_verb.py
- Size: M

### Stage 6 — machine speed

#### Step 6.1 — hand-offs by event, rulings answer alert classes, every wait has a row (#9110)
- Behaviours: `local.speed.event-driven-handoffs`, `local.speed.rulings-answer-alert-classes`, `local.speed.every-wait-has-a-timeout`, `local.speed.waiting-seconds-per-landing`
- Tests: test_event_handoffs.py, test_ruling_answers.py, test_wait_rows.py, test_wait_metric.py
- Files: `fichero-builder/fichero_builder/queue.py`, `fichero-builder/fichero_builder/journal.py`, `harness.toml` (the `[speed]` key, by the manager)
- Done when: a DONE, a check result, an alert and a ruling each start their consumer within 5 seconds with the tick stopped; a known alert class is answered from a ruling and a new one is pushed at once; every wait writes a `wait` row and ends at its timeout; the hourly report row of seconds waiting per landing is written
- Depends on: #9109
- Size: M

#### Step 6.2 — rungs in parallel across machines, trains stacked per area (#9110)
- Behaviours: `local.speed.rungs-run-in-parallel-across-machines`, `local.speed.stacked-trains-per-area`
- Tests: test_parallel_rungs.py, test_stacked_trains.py
- Files: `fichero-builder/fichero_builder/queue.py`, `fichero-builder/fichero_builder/train.py`
- Done when: a train's rungs start together on the iMac, the hosted runners and the Pro and the train lands when all are green; two areas run trains at once and a second train in an area starts on the first's candidate
- Depends on: 6.1
- Size: M

### Stage 7 — wave A: reliability, now (#9318, owner 2026-12-30; order is the manager's priority order)

Steps 7 to 10 put the issues filed 2026-12-30 into this plan so the Project derives Step and Wave from the title. Each step's text is the
issue's title and its line in #9318; a behaviour marked "inferred" is named by the step that builds it, not invented here.

#### Step 7.1 — the red-on-base auto-rule types the permitted cases (#9262)
- Behaviours: `local.queue.auto-rule-at-raise` (its remaining "Not built": approve only typed red-on-base cases)
- Tests: `fichero-builder/tests/test_auto_rule.py`
- Files: `fichero-builder/fichero_builder/`auto_rule.py`
- Done when: the rule approves only a red-on-base refusal whose reds are also red on the base and none new
- Size: M

#### Step 7.2 — empty branches after retries are parked, not relanded (#9314)
- Behaviours: `local.queue.retry-starts-from-recorded-head` (built: a start restores the step's recorded head; see building-fichero-locally.md); the parking is not built yet
- Tests: `fichero-builder/tests/test_work_verb.py::test_restore_head_puts_a_tree_reset_behind_the_steps_head_back_on_it`, `fichero-builder/tests/test_lane_role.py::test_a_start_restores_the_steps_recorded_head_before_the_rebase`
- Files: `fichero-builder/fichero_builder/queue.py`, `fichero-builder/fichero_builder/work.py`
- Done when: a branch that is still empty after its retries is parked with a reason, and no further retry starts
- Size: M

#### Step 7.3 — the guards a worker must pass are in the common prompt (#9252)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: `fichero-builder/tests/`, the prompt's test, named by the step
- Files: `fichero-builder/fichero_builder/``, the worker prompt
- Done when: the common prompt names the guards and the checks a branch must pass before DONE
- Size: M

#### Step 7.4 — worker notes carry what one worker learned to the next (#9248)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: `fichero-builder/tests/`, named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: a note a worker writes is read by the next worker of the same area
- Size: M

#### Step 7.5 — a warm, shared build cache (#9315)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: `fichero-builder/tests/`, named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: a second build of the same tree reuses the first's cache and the run time shows it
- Size: M

### Stage 8 — wave B: quality gates

#### Step 8.1 — the tests-to-spec lens in review (#9253)
- Behaviours: `dev-workflows.review.tests-to-spec` (already a bullet; this step is its remaining work)
- Tests: `fichero-builder/tests/`, named by the bullet
- Files: `fichero-builder/fichero_builder/``
- Done when: the bullet's own done-when
- Size: M

#### Step 8.2 — coverage measured nightly for Python and Swift, baselines set, the ratchet on (#9254)
- Behaviours: `local.behavior-coverage-report` (built); the nightly runs, seeded baselines and the armed ratchet are the rest
- Tests: `fichero-server/tests/unit/scripts/test_report_behavior_coverage_9254.py`
- Files: `scripts/check_coverage_ratchet.py`, `coverage-baseline.json`, `scripts/spec_pipeline.py`
- Done when: engine, FicheroCore and Xcode-target line coverage are measured by a nightly, each with a baseline from a real run, and the ratchet gates
- Size: M

#### Step 8.3 — linters, FicheroCore SwiftLint first (#9255)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: `fichero-builder/tests/`, named by the step
- Files: `.swiftlint.yml`, `scripts/`
- Done when: SwiftLint runs over FicheroCore with a baseline that only shrinks
- Size: M

### Stage 9 — wave C: the nightly

#### Step 9.1 — the nightly runs again (#9256)
- Behaviours: `local.release.hosted-nightly`
- Tests: `fichero-builder/tests/`, named by the bullet
- Files: .github/workflows/nightly-release.yml
- Done when: the nightly starts on its schedule and a missed start alerts
- Size: M

#### Step 9.2 — nightly XCUITests (#9257)
- Behaviours: `local.nightly.ui-runs`
- Tests: the bullet's tests
- Files: `.github/workflows/`
- Done when: the UI tests run in the nightly and a red is reported
- Depends on: 9.1
- Size: M

#### Step 9.3 — nightly performance (#9259)
- Behaviours: `local.nightly.perf-series`
- Tests: the bullet's tests
- Files: `.github/workflows/`
- Done when: the nightly records the performance series
- Depends on: 9.1
- Size: M

#### Step 9.4 — profiling (#9317)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: named by the step
- Files: `scripts/`
- Done when: a profile of the slowest step is kept with the nightly's result
- Depends on: 9.3
- Size: M

#### Step 9.5 — logs to issues (#9260)
- Behaviours: `local.nightly.perf-series`
- Tests: the bullet's tests
- Files: `fichero-builder/fichero_builder/`
- Done when: a red in the nightly's logs files an issue in its milestone
- Depends on: 9.1
- Size: M

#### Step 9.6 — the daily app tester (#9258)
- Behaviours: `ui-testing.app-tester` (in `../testing/ui-testing-strategy.md`)
- Tests: the bullet's tests
- Files: `../testing/ui-testing-strategy.md`
- Done when: the bullet's own done-when
- Depends on: 9.2
- Size: M

#### Step 9.7 — nightly TestFlight (#9261)
- Behaviours: `local.release.hosted-nightly`
- Tests: the bullet's tests
- Files: .github/workflows/nightly-release.yml
- Done when: a nightly build reaches TestFlight
- Depends on: 9.1
- Size: M

### Stage 10 — wave D: the manager's cost

#### Step 10.1 — the attempt and spend ceiling (#9263)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: a step stops at its attempt or spend ceiling and says why
- Size: M

#### Step 10.2 — the escalation queue (#9264)
- Behaviours: `local.manager.escalation-queue`
- Tests: `fichero-builder/tests/test_escalations.py`
- Files: `fichero-builder/fichero_builder/escalations.py`
- Done when: an escalation is one row in one queue the owner reads. Built (#9264): `escalations.raise_item` writes one `escalation` row keyed by alert id, step, head and reason (a repeat raises its `seen` count and adds no inbox line), `ack` acknowledges, an item expires after `TTL_S` and only a successful `alert-answer` closes it, `card` renders alert, actions, diff hunks, latest finding, retries and spend. Not built: the manager's reading of the cards (#9265).
- Depends on: 10.1
- Size: M

#### Step 10.3 — a scripted watch (#9265)
- Behaviours: `local.manager.scripted-watch`
- Tests: `fichero-builder/tests/test_watch_script.py`
- Files: `fichero-builder/fichero_builder/watch.py`
- Done when: the watch runs from a script, not a model session. Built (#9265): `builder watch` logs one `manager-watch` row (the loop's disk flag, open escalations) with no model and exits 10 only for an urgent open alert (`heartbeat`, `builder-suite-base-red`, or `disk-floor` while the loop's `disk-floor.held` marker holds lanes), a batch (default 5) of unacknowledged escalation cards, an owner message, or one daily plan; it acknowledges the cards it hands out, each with the step's diff hunks and the lane's spend. Not built: the stale-lock check and the metrics line (`builder health`) in the script's log line; the manager's prompt change.
- Size: M

#### Step 10.4 — short sessions (#9266)
- Behaviours: `local.manager.scripted-handoff`
- `local.manager.scripted-handoff` **[PARTIAL]** (#9266) — the manager's handoff is written by script, never by a model. `handoff.build` takes two sections: the open steps (every step of every lane whose state is not landed or closed-out, read whole from the queue state) and the open alerts (`console.open_alerts` over `journal.alert_rows`, read by marker with no window). It stops at 6000 characters (about 1.5k tokens). The rulings are not repeated in it: each answer prompt already carries the rulings files whole (`answer_session.prompt_of`). `handoff.gather()` supplies the inputs. Each manager batch is one fresh headless session whose prompt opens with that handoff (`fichero_builder/manager_batch.py` `with_handoff`, sent from `answer_session.ask_role`), and its claude call has a one-turn limit (`manager_batch.TURN_LIMIT`, passed as `--max-turns` by `bulk_triage.ask_model`). Test `fichero-builder/tests/test_handoff.py::test_the_handoff_is_bounded_to_about_two_thousand_tokens`. Built: `fichero_builder/handoff.py` (`build`, `gather`) and the two calls above. Not built: a context-size limit per session (only the handoff is bounded; the turn limit caps a session's length), and the wiring in `queue.py` itself (the queue starts no manager session; the batches are the answer-session asks).
- Tests: named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: a manager session ends at a set size and the next starts from its notes
- Size: M

#### Step 10.5 — small-model triage (#9267)
- Behaviours: `local.manager.small-triage-proposals`
- `local.manager.small-triage-proposals` **[PARTIAL]** (#9267) — a small model's triage is a proposal. `small_triage.decide` checks each one: the fields are present and text, the action is one of retry, send_back, park, dismiss or escalate (never approve), the reference is in the records, the confidence is a number from 0.7 to 1, and the topic is not frontier-only (check, guard, pinned, harness, release, data-risk). Any refusal becomes `escalate` with the reason. `small_triage.triage` asks the `triage` role, and escalates before any call when the model is unmeasured (`granted`: at least 20 past rulings, with 90% or more agreeing as counted by `agreement`) or when no role is configured. Test `fichero-builder/tests/test_small_triage.py::test_approve_is_never_allowed_and_escalates`. Built: `fichero_builder/small_triage.py` (`decide`, `triage`, `agreement`, `granted`). Not built: a caller that sends any alert through `triage` (no builder module calls it yet); a small model under `[models].triage` in `harness.toml` (the file is pinned, so every proposal escalates until one is configured); the measurement itself, since nothing yet builds the (proposed, ruled) pairs `agreement` takes; and the topic taken from the record behind `ref` rather than from the proposal.
- Tests: named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: triage runs on the small model first
- Size: M

#### Step 10.6 — manager token metrics (#9268)
- Behaviours: (inferred from the issue title, to be named when the step is built)
- Tests: named by the step
- Files: `fichero-builder/fichero_builder/``
- Done when: the hourly report carries the manager's tokens per landing
- Size: M

## Decisions

- 2026-11-28 owner: q.18 Six writing lanes and one spec lane, on one phase, until Alpha 1? Answer: 6 writing lanes + 1 spec lane. (moved from the questions list, #8514)
- 2026-11-28 owner: q.19 Pause the knowledge-graph, read-any-hand product steps, canvas organise and the code audit now (section 8)? Answer: keep KG, canvas organize and read-any-hand working forward so they aren't forgotten: give each a phase, and one slot of the 6 rotates through them. The code audit runs behind each phase. (moved from the questions list, #8514)
- undated owner: q.20 Of the six Fable spec lanes: run `spec-seg-metadata` now, let the three already sent finish, hold `spec-research` and `spec-affordances`? Answer: Moot 2026-11-28: all six Fable spec lanes ran and landed or are landing; their build steps follow the roadmap phases. (moved from the questions list, #8514)
- 2026-11-28 owner: q.21 Drop the Pro as a check runner? Answer: yes, drop the Pro as a check runner (the air, the iMac x2 and the M4 Air run checks). (moved from the questions list, #8514)
- 2026-12-01 owner: Builder: slow tests run nightly and each step runs a fast tier; GitHub Actions and Xcode Cloud take checks, within the [ci] caps; runners run flat out, limited by swap. (moved from the master plan of 2026-11-28, §0.1 (Q51), #8514)
- 2026-12-18 owner: Builder capacity: GitHub's free xcode-27 runners take Swift compiles and tests (builder-try --compile); Xcode Cloud is paid overflow and the owner's call; an Ultra Mac is considered for local training on private archives and for Swift builds. (moved from the master plan of 2026-11-28, §0.2 (6), #8514)
- 2026-12-19 owner: Two long-context Opus lanes, one for the source model and one for statements, each step reviewed by Codex. (moved from the master plan of 2026-11-28, §0.3 (7), #8514)
- 2026-12-20 owner (#8274): A disk sweep. (moved from the master plan of 2026-11-28, §0.4 (10), #8514)
- 2026-12-18 owner (#8107): Builder speed is no longer work that runs alongside: it goes first, because every milestone is remaining work divided by the landing rate and the rate is held down by the builder. The way out is a merge queue fed by checks that already ran everything, on many hosted machines; GitHub's hosted runners, free for a public repository, are far cheaper than more Macs. (moved from the master plan of 2026-11-28, §1.0a, #8514)
- 2026-12-18 owner: Each builder-speed item lands by itself and is watched for a train cycle before the next; any lane error, refused slot configuration or loop tick over 60 seconds reverts it. (moved from the master plan of 2026-11-28, §1.0a (rule), #8514)
- 2026-12-19 owner: Overlapping (speculative) trains are stacked three deep, once 4 of an area's last 5 trains are green (it was overlap = 2). (moved from the master plan of 2026-11-28, §1.0a (10), #8514)
- 2026-12-18 owner: More hosted capacity (a larger GitHub plan) only when the free plan's concurrency is the measured limit. (moved from the master plan of 2026-11-28, §1.0a (13), #8514)
- 2026-12-19 owner: Lane count since 2026-12-19: 6 writing lanes, 2 knowledge lanes (owner 2026-12-15: one on Fichero Server, one on the app) and 2 long-context Opus lanes (0.3, row 7: the source model, and statements), each Opus step reviewed by Codex; plus at most 1 spec lane. All land through one pool of trains, so more lanes change the order, not the total. The 2026-11-28 count was 6 writing lanes plus at most 1 spec lane (question 18). (moved from the master plan of 2026-11-28, §8, #8514)
- 2026-11-28 manager: Set feed_milestones false until the roadmap file drives it; cut [loop].only to the phase's lanes; delete stale parked briefs for closed issues (#7079, #7081, #7082, #7083 in seg-finish and seg-hang). The builder lanes builder-plan, builder-fixes, builder-speed, agent-profiles, credit-stop, ci-actions get one lane's worth of work from section 10, nothing else. spec-seg-metadata runs as the one spec lane. (moved from the master plan of 2026-11-28, §8, #8514)
- 2026-12-18 owner: Xcode Cloud as paid overflow for Swift builds and tests, when the free runners' concurrency is the measured limit (1.0a, row 13): not started, the owner's call (question 58). Today Xcode Cloud archives on release tags only. (moved from the master plan of 2026-11-28, §8.1, #8514)
- 2026-11-28 manager: Builder roadmap steps: builder roadmap check refuses a milestone in no phase or two phases, a phase with no exit; the loop takes only and lanes from the current phase when [loop].from_roadmap = true (hand-named lanes and owner-bugs still run); feed_milestones restricted to the current phase, batching 3 to 5 issues a step; each lane and step row carries phase and tier; builder triage in bulk, each change a reason row in the journal. (moved from the master plan of 2026-11-28, §10, #8514)
- undated owner: Standing track builder-speed (milestones Builder, test-environment-contract) has its own lane beside every tier: slow tests nightly, a fast tier per step, hosted checks within the [ci] caps (question 51). (moved from the old build order, §Tiers, #8514)
- 2026-11-28 owner: `rotate:` (owner 2026-11-28): one slot of the current phase goes to the rotating lanes (canvas-organize, read-any-hand) in turn so the paused areas keep moving; a lane keeps the slot until it lands a step, runs out of steps or blocks. (moved from the old roadmap data, §header, #8514)
- 2026-12-15 owner: The two knowledge lanes left `rotate:` on 2026-12-15 (owner ruling R38 of kg/entities-things-and-places.md): they have two lanes of their own. (moved from the old roadmap data, §header, #8514)
- 2026-12-15 owner: The knowledge work has two lanes, one on Fichero Server and one on the app (owner's ruling R1 of kg/entities-things-and-places.md). (moved from the old roadmap data, §header, #8514)
- 2026-12-19 owner: Builder speed comes first (master plan 0.3 and 9.3): the phase `builder` is listed first but stays `beside:`, so the loop still takes its lanes from the current non-beside phase. No release date is worked to; phases 1 to 4 no longer carry `ends:`. (moved from the old roadmap data, §header, #8514)
- 2026-12-19 owner: Phase-5 keeps one `ends:`: the middle of the measured range for when the spec lines end (late January to mid-June 2027, at 30 landings a day measured and 86 a day the target), re-measured weekly in the plan's 9.3. (moved from the old roadmap data, §header, #8514)
- 2026-12-19 owner: Two long-context Opus lanes were added, each step reviewed by Codex: the source model's works phase-1's `source-model`, the statements lane is the third lane of `knowledge`. Their lane ids are the manager's to add. (moved from the old roadmap data, §header, #8514)
- 2026-12-19 owner: Phase `builder` (Builder speed first, and beside every phase; 1 lane) exit: the thirteen items of the master plan's 1.0a have landed, in order: trains split by area, runner trouble never a red train, bigger batches, the build lock kept across a train's Swift rungs, checks judging the tree the train will judge, guards on GitHub Actions, the Python suites on GitHub, a second train on GitHub's runners, flaky cases quarantined, stacked trains three deep, whole tests back in the checks, FicheroCore's fast Swift tests, and more hosted capacity only when concurrency is the measured limit; and 86 landings a day is held for a week. (moved from the old roadmap data, §phase builder, #8514)
- 2026-12-19 owner: Phase `knowledge` has 3 lanes: one on Fichero Server and one on the app (R1, 2026-12-15), plus the long-context Opus lane for statements (2026-12-19), each step reviewed by Codex. (moved from the old roadmap data, §phase knowledge, #8514)
- undated manager: Lane counts per phase: builder 1, phase-1 6, knowledge 3, phase-2 6, phase-3 6, phase-4 6, phase-5 6, after-1.0 6, security-deps 1. Lane ids: phase-1 seg-draw, seg-finish, seg-inspector, runner-reliability, activity, launch; phase-2 and phase-3 sharing-pairing-dead-simple-ux; phase-4 research. A phase's lane ids also name a lane that starts there for a milestone a later phase finishes. (moved from the old roadmap data, §phase lanes, #8514)
- undated manager: Worker model-selection policy (token economy): default workers to the cheap tier (Claude Sonnet for frontend, codex 5.4-mini for backend); escalate to Opus / codex 5.5 only for keystone or cross-cutting work (new stores, the action layer, high-blast-radius). Workers run in external worktrees, never the Agent tool's `.claude/worktrees/` (uvicorn --reload watches the repo). (moved from the June 2026 agents roadmap, Worker model policy, #8514)

## Open questions

- Xcode Cloud as paid overflow for Swift builds and tests: yes, and up to what monthly spend? Recommended: not yet; only when the free GitHub runners' concurrency is the measured limit (1.0a, row 13), then with a monthly cap the owner sets. (asked 2026-12-18 in the master plan of 2026-11-28, §13 q58; moved #8514)
- An Ultra Mac for local training on private archives and for Swift builds: buy it, and when? Recommended: decide when the first MLX student (entities or modernization) has a measured training time on the current Macs; before that the need is not measured. (asked 2026-12-18 in the master plan of 2026-11-28, §13 q59; moved #8514)
