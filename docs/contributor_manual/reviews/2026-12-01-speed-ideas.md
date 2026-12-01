# Builder speed: further ideas to land more code a day at the same check rigour (2026-12-01)

Asked for by the owner on 2026-12-01, beside steps 12.2, 12.3 and 12.8 of `specs/harness/building-fichero-locally.md`.
The goal is more code landed each day after the full check process. No idea here lets a red land or weakens a check:
each one either runs the same check sooner or cheaper, or stops spending on work that cannot land. This is a list for
the manager to turn into steps. It changes no code and no setting.

## What it rests on

- **The 2026-11-30 review** (`reviews/2026-11-30-builder-speed.md`): 550 landings in 29 days; 5,972 checks, 30.3% red;
  472.5 runner-hours, 51.5 min a landing; guards 179.2 h (mean 251 s), build 114.0 h, red-on-base 107.5 h; red share
  guards 18.7%, red-on-base 16.9%, ready 5.6%, build 5.1%; 92,400 input tokens and 528 output tokens a message; 45,212
  Bash calls since 11-15, 26,569 of them `grep`; 65 trains, 25 green, ten timed out; checks per landing rose from 5.0 to
  17.1 over four weeks.
- **The worker journal, read 2026-12-01 07:50** (7,684 rows from 2026-11-01): 1,096 `cost` rows, 5,019 USD metered,
  4.93 billion tokens; 34.8% of tokens before a session's first commit (32.2% since 11-30). Since 11-22: 685 sessions,
  median 1.62 M tokens, 90th percentile 9.72 M; the most expensive tenth of sessions are 62.6% of spend; median 28
  turns before the first commit (90th percentile 87); context at DONE median 71,400 tokens. Since 2026-11-30 12:00, 47
  `reading` rows, every one with 0 code-index calls before its first commit. 101 WAITING texts, 47 of them since 11-29;
  30 mention a base, 18 a rebase, 10 a command still running, 8 a pinned file.
- **The tree at be7c3136af**: `harness.toml` has `[loop].lanes = 2`, `[queue].workers = 4`, `[train].min_steps = 4`,
  `max_wait_min = 45`, `[check].actions = ["unit"]`, `max_lines = 2500`; `whole_tests`, `side_by_side`,
  `security_perf`, `reuse_fix_verdicts` and `[review].beside_ladder` are on since 2026-12-01 07:35. 131 `check_*.py`
  scripts, 108 test files in `fichero-builder/tests`; `tests/test_loop.py` alone takes 95 s on this Mac.
- **The in-flight cap incident** of 2026-12-01 01:21-06:35 (from the brief): 16 `done` steps that could never be
  checked held `[loop].max_in_flight` for 5 h 14 min; no new step started. Step 12.8 fixes it.

Not read: the owner-side journal (queued-to-landed by phase, time per runner). `builder rung-stats --flow` run as the
worker reports "no data" for every flow line, so each range below is from the numbers above, not from a flow report.
Each step this list becomes should record its flow report before and after on the owner's side.

## Ranked

Ranked by expected landings a day gained for the cost. "Owner" marks an idea that needs the owner's answer before it
is built.

| Rank | Idea | Expected gain | Cost | Risk | Owner |
|---|---|---|---|---|---|
| 1 | Predict red in the worker's own loop | 30-50% fewer red checks | S | low | no |
| 2 | Test impact selection from a coverage map | 40-70% less red-on-base and unit time a step | M | medium | no |
| 3 | Cache rung verdicts by input hash across steps | 15-30% of rung runs skipped | M | medium | no |
| 4 | Speculative trains | trains a day up 30-60% | M | medium | no |
| 5 | Guards selected by inputs, overlapping guards merged | 25-45% of guard time | M | low | no |
| 6 | More writers: `[loop].lanes` from the in-flight count | 20-40% more DONEs a day | S | low | yes |
| 7 | Split big steps before they are sent | 20-35% fewer fix rounds on big steps | S | low | no |
| 8 | Smaller briefs and a smaller standing prompt | 10-25% of tokens; faster first commit | S | none | no |
| 9 | Warm session per lane between steps | 10-20% of tokens; 5-15 min a step | M | low | no |
| 10 | Checks on idle Macs and hosted runners by queue depth | queue wait down 30-60% at peaks | M | medium | yes |
| 11 | Nightly-only slow tests, a fast tier per step | 10-25% of unit time | S | medium | yes |
| 12 | Train size and wait from the green share | 10-20% more steps per train | S | low | no |

## The ideas

### 1. Predict red in the worker's own loop

**Evidence.** 1,810 of 5,972 checks were red (30.3%). The cheap reds dominate: `ready` 5.6% of 3,190, guards 18.7% of
2,568, red-on-base 16.9% of 2,960. A red costs a whole check (median red-on-base 114 s plus guards 178 s) and a fix
turn at 92,400 input tokens. The worker prompt already asks for lint on changed files; nothing checks that it ran.

**Change.** `builder done` runs, inside the worker's own tree and before it accepts the DONE, the rungs that need no
other machine and that the diff selects: ruff on the changed Python files, the guards whose inputs the diff touches
(`[check.guard_inputs]` already maps them), and the `ready` trailer check. A red there is returned to the session as
the DONE's answer, not as a check. The ladder still runs every rung afterwards; this only moves the first red earlier.

**Expected.** If half of the guard and ready reds are found in the worker's loop, 30-50% fewer red checks, and the same
share fewer fix rounds (each 292 s of runner time and one turn).
**Cost.** S: `builder done` calls the existing rung functions on the worker's tree. **Risk.** Low: the ladder is
unchanged, so a pre-check that is wrong costs time, never a red landing. It must run the pinned copy of each guard, as
the ladder does, so a step cannot weaken the guard that pre-checks it.

### 2. Test impact selection from a coverage map

**Evidence.** red-on-base is 107.5 h and the unit rung runs on every check; `[train].whole_tests` (on since
2026-12-01) already runs only changed tests per step and the whole suite once per train. `tests/test_loop.py` alone
takes 95 s. A step's changed tests are not the tests its change can break.

**Change.** A nightly job records, per test, the source files it executes (`coverage` contexts per test). A step runs
the tests whose recorded files its diff touches, plus its changed tests; the train still runs the whole suite. A file
with no map entry, or a map older than its file's last change, selects the whole suite.

**Expected.** 40-70% less per-step unit and red-on-base time; more reds caught at the step rather than the train,
which cuts sent-back trains. **Cost.** M: the nightly map, the selection, a fallback. **Risk.** Medium: dynamic imports
and data files escape coverage, so the train's whole run stays the backstop and the map must fail to "everything".

### 3. Cache rung verdicts by input hash across steps

**Evidence.** `[check].reuse_fix_verdicts` keeps green rungs within one step's fix rounds; across steps nothing is
reused. 1,720 build runs (114 h) and 2,568 guard runs; many steps leave the inputs of most guards and of the build
unchanged (a docs or builder-only step does not change the Swift tree).

**Change.** A rung's verdict is stored under the hash of its inputs (the tree hashes of the paths the rung reads, the
pinned check sha, the toolchain version). A later check whose inputs hash the same reuses the green verdict with a row
naming the earlier run. A red is never reused as green; a missing or unreadable input map means the rung runs.

**Expected.** 15-30% of rung runs skipped, most of them the build for non-Swift steps and guards for paths not
touched. **Cost.** M. **Risk.** Medium: a wrong input map lets a stale green through, so the cache key must include the
pinned check sha and the train must not reuse verdicts.

### 4. Speculative trains

**Evidence.** 65 trains in four days, 25 green, ten timeouts, twelve unresolved; trains ran 10-78 min; trains carried
one to four steps. A red train today bisects or sends back, and the steps behind it wait for the next train.

**Change.** While train A runs, train A+B starts on the next free runner with A's candidate as its base. If A lands,
A+B is already part-way through; if A is red, A+B is cancelled and B starts alone. Only a green train lands, as now.

**Expected.** 30-60% more trains a day when steps are waiting, and the wait behind a slow train halves.
**Cost.** M: a second train slot and the cancel path. **Risk.** Medium: runner contention; it needs a free runner,
so it pairs with idea 10, and must never land A+B before A.

### 5. Guards selected by inputs, overlapping guards merged

**Evidence.** Guards are the biggest rung: 179.2 h, mean 251 s, 90th percentile 448 s, 18.7% red. There are 131
`check_*.py` scripts; 10 of them are `check_spec_*` scripts, each run as its own process over the specs.

**Change.** Every guard declares its inputs in `[check.guard_inputs]` (some already do); a guard with no declared
input runs always. Guards that walk the same tree share one parse (one spec index read by all the `check_spec_*`
scripts) without merging their verdicts.

**Expected.** 25-45% of guard time. **Cost.** M: declare the inputs, a shared index. **Risk.** Low when an undeclared
guard runs always and the train runs every guard.

### 6. More writers, from the in-flight count (owner)

**Evidence.** `[loop].lanes = 2` writers against `[queue].workers = 4`; since step 12.8 the in-flight cap counts only
work that will be checked. On 2026-12-01 the cap, not the writers, held work for 5 h.

**Change.** `[loop].lanes` rises while the in-flight count stays under half of `[loop].max_in_flight` and falls when it
reaches the cap. The checks still gate every landing; only the queue in front of them grows.

**Expected.** 20-40% more DONEs a day while the checks have headroom. **Cost.** S. **Risk.** Low for checks; spend
rises with writers. **Owner:** more sessions at once means a higher day spend.

### 7. Split big steps before they are sent

**Evidence.** 53 steps took four or more fix rounds and hold 63% of all rounds; `[check].max_lines` was raised to 2,500
for a 2,337-line batch. The round cap of step 12.2 now offers "split" as an answer, after the rounds are spent.

**Change.** A step whose brief lists more than N issues, or whose last attempt passed half of `max_lines`, is split by
issue before it is sent, each part its own step in the same lane.

**Expected.** 20-35% fewer rounds on big steps. **Cost.** S. **Risk.** Low: more, smaller checks; trains carry them.

### 8. Smaller briefs and a smaller standing prompt

**Evidence.** 92,400 input tokens a message against 528 output; 97.2% of input is cache reads, so the cost is turns
times context. Context at DONE median 71,400 tokens. Median 28 turns before the first commit.

**Change.** The brief carries the step's text, the files it touches and the spec lines it moves, and links to the rest;
the worker system prompt drops rules that a guard already enforces (a refused write already explains itself).

**Expected.** 10-25% of tokens; faster first commit. **Cost.** S. **Risk.** None to checks.

### 9. Warm session per lane between steps

**Evidence.** 34.8% of tokens are spent before a session's first commit; sessions ended "lane-done" 102 times and
"gone" 594 times; each new step pays the reading again.

**Change.** A lane's next step goes to its live session when that session's context is under half its window, keeping
what it has read; otherwise a fresh session with the successor brief of
`local.perf.successor-brief-names-its-place`.

**Expected.** 10-20% of tokens and 5-15 min a step. **Cost.** M. **Risk.** Low: a long context drifts, so the
half-window bound stays.

### 10. Checks on idle Macs and hosted runners by queue depth (owner)

**Evidence.** A runner was unreachable 145 times; the M4 Air has been away since 11-23; guards and red-on-base, 61% of
rung time, are pure Python. Step 12.7 waits for the owner's answer on hosted minutes.

**Change.** When more than K checks wait, the Python rungs go to a hosted runner from the pinned copy, as 12.7
specifies for guards; below K they stay local.

**Expected.** At peaks, queue wait down 30-60%. **Cost.** M. **Risk.** Medium: the pinned-copy rule must hold.
**Owner:** hosted minutes.

### 11. Nightly-only slow tests, a fast tier per step (owner)

**Evidence.** One test file, `tests/test_loop.py`, takes 95 s; the train runs the whole suite.

**Change.** Tests marked slow run in the train and nightly, not per step; a slow test still blocks a train.

**Expected.** 10-25% of per-step unit time. **Cost.** S. **Risk.** Medium: a step can pass that its train then fails.
**Owner:** it moves a check from the step to the train.

### 12. Train size and wait from the green share

**Evidence.** `min_steps = 4`, `max_wait_min = 45`; the last ten trains carried one to four steps; 38% of trains were
green.

**Change.** The train starts at `min_steps` lowered when the recent green share is high, and raised when trains go red,
inside fixed bounds.

**Expected.** 10-20% more steps per train. **Cost.** S. **Risk.** Low: only the batching moves.

## Not proposed

- Raising `max_lines` again: the evidence still has no measure of rounds against batch size (review of 2026-11-30).
- Reusing a red verdict, or skipping the train's whole suite: both would let a red land.
