# Builder speed review: where the time and the tokens go (2026-11-30)

Asked for by the owner on 2026-11-29: how fast and how cheaply the builder lands work, and what would make it faster and
cheaper without letting a red land. This is a review and a plan. It changes no code and no setting. The spec lines it
adds are in `specs/harness/building-fichero-locally.md` under "Speed and cost (review of 2026-11-30)", all tagged [GAP].

Read at `origin/integration` df572cebbc, on 2026-11-29 between 21:00 and 21:30.

## What was read, and what could not be

| Source | How it was read | What it gives |
|---|---|---|
| The history index | the console's `/api/history?range=90` and `range=all` | landings, checks, cost by model and alerts per day; rungs (runs, mean, p90, red share); per-lane landings, spend and reds |
| The console's other pages | `/api/progress`, `/api/now`, `/api/alerts`, `/api/activity` | fix rounds per step (558 steps), trains by outcome per day, the last ten trains, the last 100 answered alerts, the queue's states, rung medians |
| The worker-side journal | the shared state file, 6,752 rows, parsed with Python | 1,000 `cost` rows (one per session: model, tokens, turns, seconds, how it ended), 1,902 `watch` rows, 812 `reading` rows, 71 WAITING texts |
| Worker session files | 1,249 files changed since 2026-11-15, tool names and usage counts only | tool calls by name; cached and uncached input tokens (905 files since 2026-11-22) |
| The tree | `harness.toml`, `fichero-builder/`, the harness specs, `git log` | what is built, what is switched on, what the specs already ask for |

Three limits, stated once:

- **The index starts on 2026-11-01.** The brief asks for 2026-10-18 onward. For 10-18 to 10-31 only `git log` exists
  (3,240 commits, no journal), so every number below is for 2026-11-01 to 2026-11-29 unless it says otherwise.
- **The owner-side journal was not read.** A worker cannot open it. So there is no queued-to-landed time by phase, no
  time per check runner, and no count of landings made by hand in this review. `builder rung-stats --flow` measures the
  first of these on the owner's side; the history API gives none of the three. That gap is sink 10 and step 12.1.
- **Spend is metered, not billed.** It is what the `cost` rows say under a subscription login. Before 2026-11-21 the
  meter read about 1.9 times high (`local.perf.spend-counts-a-message-once`). Weeks 1 and 2 ran mostly in lanes whose
  sessions were not metered (97 USD for 234 landings), so cost per landing is taken from 2026-11-22 onward.

## The numbers

| Measure | Value | From |
|---|---|---|
| Steps landed | 550 in 29 days, 19.0 a day; best days 64 (11-08), 44 (11-05), 40 (11-24) | history, landings per day |
| Landings by week | 125, 109, 136, 180 | history |
| Lanes | 167 with a row; 135 landed at least one step | history, lanes |
| Checks | 5,972: 4,162 green, 1,810 red (30.3%) | history, checks per day |
| Checks per landing by week | 5.0, 5.5, 12.2, 17.1 | history |
| Check-runner time | 472.5 h over all rungs, 51.5 min per landing | history, rungs (runs times mean) |
| Rung time by rung | guards 179.2 h, build 114.0 h, red-on-base 107.5 h, security 31.0 h, perf 26.9 h, ready 6.4 h, contract-current 4.1 h | history, rungs |
| Red share by rung | guards 18.7% of 2,568, red-on-base 16.9% of 2,960, ready 5.6% of 3,190, build 5.1% of 1,720 | history, rungs |
| Fix rounds | 535 over 558 steps; 396 steps (71%) had none; 53 steps with four or more hold 336 (63%); two steps took 24 and 25 | progress, rounds |
| Fix rounds in week 4 | 471 over 183 steps, 2.57 a step; 26% of steps had none | progress, rounds |
| Sessions | 1,000; 1.8 per landing, 3.3 per landing in week 4 | worker journal, cost rows |
| Spend, metered | 4,630 USD: Opus 1,741 (157 sessions), Fable 1,683 (156), Sonnet 1,161 (608), the rest 45 | worker journal |
| Spend per landing, Sonnet days (11-22 to 11-26) | 488 USD for 138 landings, 3.54 USD each | history, cost and landings |
| Spend per landing, 11-27 and 11-28 | 1,909 USD for 38 landings, 50.2 USD each (1,607 of it Fable, 187 Opus) | history |
| Tokens | 4.51 billion; per session median 2.29 M, 90th percentile 11.97 M, largest 43.8 M | worker journal |
| Tokens before a session's first commit | 35.1% of all tokens (982 sessions with the field) | worker journal |
| Input tokens read from the prompt cache | 97.2% (1.85 of 1.90 billion); 92,400 input tokens per message, 528 output | session files since 11-22, one usage per message id |
| The ten per cent most expensive sessions | 53.3% of the spend | worker journal |
| How sessions ended | gone 550 (1,598 USD), handoff 165 (1,901 USD), parked 158 (979 USD), lane-done 65, done 62 | worker journal |
| Sessions with no commit | 96, 88 USD (1.9% of spend) | worker journal: tokens before first commit equal the session's tokens |
| Lanes with spend and no landing | 33, 389 USD (8.4%) | worker journal against history lanes |
| The twelve most expensive lanes | 2,397 USD (52%) for 92 landings, 26 USD each; the median lane pays 5.06 USD a landing | history, lanes |
| Trains (11-26 to 11-29) | 65: green 25 (38%), unresolved 12, timeout 10, red 7, error 6, conflict 5 | progress, trains |
| The last ten trains | sizes 1, 2, 4, 3, 3, 1, 3, 1 (two rows unreadable); 10 to 78 min each | now, trains |
| Alerts, the five commonest kinds | 580: no loop tick 339, a check runner unreachable 145 (iMac 105, M4 40), parked 59, DONE with no commit 37 | history, alerts |
| The last 100 answered alerts (30 h) | superseded 35, loop-back 34, retry 14, approve 8, runner-back 6, dismiss 3; the 14 retries waited a median 22 min | alerts, resolved |
| WAITING questions | 71 in four weeks | worker journal, step rows |
| The queue now | 559 landed, 154 queued, 95 parked, 11 blocked | now, lanes |
| Tool calls in worker sessions since 11-15 | 51,057: Bash 45,212, Read 3,333, Edit 840, Write 602, the code index 4 | session files |
| Bash calls that search or page | `grep` 26,569, `sed -n` 12,662, `cat` 6,542 | session files |

Against the review of 2026-11-21 (`specs/harness/building-fichero-locally.md`, "Performance and waste"): landings a day
rose from 17.3 to 22.5 in week 4; checks per landing rose from 6.2 to 17.1; the share of tokens spent before the first
commit is unchanged (36% then, 35.1% now); the code index was called once that week and four times in the two weeks
since.

## The ten biggest sinks

Ordered by what they cost in the evidence. Hours are check-runner hours; USD is metered.

### 1. The most expensive model writes ordinary steps

On 11-27 and 11-28 the code lanes ran on Fable and Opus: 1,909 USD for 38 landings, 50.2 USD each. On the five Sonnet
days before, 138 landings cost 488 USD, 3.54 USD each: one fourteenth. Opus and Fable together are 3,424 USD of the
4,630 (74%) in 313 of the 1,000 sessions. The red share of checks was no lower on those two days (250 red of 793, 32%)
than on the Sonnet days (498 of 2,217, 22%).

**Change.** A model per step kind (`local.scale.model-by-step-kind`, [GAP], #6895): Sonnet writes; the expensive role is
given only to a spec or review step and to a step that has been red twice. No new spec line.
**Expected.** On days like 11-27 and 11-28, 85 to 93% less spend (38 landings at 3.5 to 7 USD each is 133 to 266 USD
against 1,909). No effect on a Sonnet day.
**Reliability.** The ladder and the reviewer are unchanged; a cheaper writer changes what is sent to them, not what
they pass.

### 2. Fix rounds have no working ceiling

Week 4: 471 rounds over 183 steps. 53 steps took four or more rounds and hold 63% of all rounds; two took 24 and 25.
The queue's limit is two rounds (`ROUNDS = 2` in `fichero-builder/fichero_builder/queue.py`), and a send-back sets the
step's count back to 0 in the same file, so the limit holds per send, not per step. Each round is
a whole check (median red-on-base 114 s plus guards 178 s on the runners) and a turn of a session carrying 92,400 input
tokens.

**Change.** `local.speed.rounds-are-capped-per-step`: rounds are counted per step across sessions and retries; past the
cap the step is not sent again, and the manager gets one alert with every finding and the choice of split, one tier up,
or park.
**Expected.** With a cap of 3, the 53 steps would have used at most 159 rounds, not 336: 177 fewer rounds, 33% of all
rounds, and about 14 runner-hours in a week like week 4 at 292 s a round. As a range, 25 to 35% fewer fix-round checks.
**Reliability.** A capped step does not land; it stops.

### 3. Six built speed switches are off

Six behaviours tagged [OK] on 2026-11-26 are each behind a setting whose default is off, and none is set in the tracked
`harness.toml`: `[train].security_perf`, `[train].whole_tests`, `[train].side_by_side`, `[check].reuse_fix_verdicts`,
`[check].slots_from_runners`, `[review].beside_ladder`. (`[ci].train` is off too: sink 9.) What they would have cut:

- security and perf ran per step 1,349 and 1,273 times, 57.9 h (12.3% of rung time). Both are report-only
  (`[check.security].enforce = false`, `[check.perf].enforce = false`): they cannot turn a step red today.
- every fix round runs every rung again; 471 rounds in week 4.

**Change.** Turn them on one at a time, a week apart, each with its before and after from `builder rung-stats --flow`.
No code. `harness.toml` is a check file, so it is a manager edit.
**Expected.** `security_perf`: 30 to 45 h per four weeks (one run per train, about 16 a day, in place of about 47 a day).
`reuse_fix_verdicts`: 4 to 10 h a week (20 to 50% of rounds keep one green rung of about 146 s). `side_by_side` and
`beside_ladder`: wall time, not runner time; not estimated here, measured by the flow report's train and last-DONE lines.
**Reliability.** Each was built with its tests and keeps the same rungs; what moves is when a rung runs. The security
and perf findings still reach the journal once per train.

### 4. Every turn re-reads the context, and the search is by hand

97.2% of input tokens are cache reads: the cache works, and the cost is turns times context. A message carries 92,400
input tokens on average and produces 528. Worker sessions made 45,212 Bash calls since 11-15, of which 26,569 ran
`grep` and 12,662 `sed -n`; the code index the prompt requires was called 4 times. In the session that wrote this
review the index's server was still connecting at the first turn and its tools were deferred behind a tool search.

**Change.** `local.speed.worker-starts-with-the-code-index-loaded`: the first turn waits for the index to answer and its
tools are in the tool list, or the brief drops the instruction. Then a measured trial: 20 steps each way.
**Expected.** Not measured. The ceiling is the 35.1% of tokens spent before the first commit; a trial that shows under
5% fewer tokens before the first commit ends with the instruction deleted from the prompt and the brief rules.
**Reliability.** None at stake.

### 5. A new session reads its way back in

35.1% of tokens are spent before a session's first commit, the same share as on 2026-11-21. Week 4 used 3.3 sessions a
landing. 165 sessions ended in a handoff (1,901 USD): 78 on the session spend cap, 77 of them in week 3 and none since
it was retired, and 90 on the context mark, 69 of them in week 4.

**Change.** Already specified and not built: `local.perf.successor-brief-names-its-place` ([GAP], #6883). No new line.
**Expected.** The share before the first commit from 35% to 20 to 25%: 10 to 15% of tokens.
**Reliability.** None at stake.

### 6. A cap parks a session in the middle of a step

158 sessions ended parked: 979 USD, 21% of the spend. The watcher logged 141 day-cap parks and 26 provider refusals or
errors; 90 parks fell in week 4. The step's next session starts cold and pays sink 5 again.

**Change.** `local.speed.cap-parks-at-a-step-boundary`: past 90% of the day cap no new step starts; a session already
writing ends at its DONE or at the cap plus one step's median cost, whichever is first. Needs the owner: it lets a day
end above the cap by a bounded amount.
**Expected.** 200 to 340 USD per four weeks (20 to 35% of the parked sessions' spend is the reading the successor
repeats), and a parked lane restarts at a step, not mid-step.
**Reliability.** None at stake.

### 7. Nearly two trains in three land less than they carry

Of 65 trains in four days, 25 were green. Ten hit the time limit, twelve ended unresolved, six could not run at all.
Five of the six are named in the alerts: three for `harness.toml [check]: unknown keys ['actions', ...]` (read here as
rules newer than the loop's code; the alert does not say), one a permission error, one a missing path. The last ten trains carried one to four steps and ran 10 to 78 min; the flow
target is a 90th percentile of 30 min.

**Change.** `local.speed.train-follows-code-on-a-rules-error`: a train that cannot load its rules follows the landed
builder code at once and starts once more, with one alert, in place of failing each train until the next timed follow.
`[train].side_by_side` (sink 3) for the wall time. `local.train.flaky-cases` and `local.train.fair-boarding` were built
on 11-27 and their effect is not yet separable in this evidence.
**Expected.** Error trains from 6 in 65 (9%) to under 2%; green share from 38% to 50 to 60% with the side-by-side rungs
inside the 30-minute limit. The second range is a guess until a week of trains is measured after the change.
**Reliability.** A train still lands only a green candidate.

### 8. The same question is asked again, and "still running" is asked at all

71 WAITING questions in four weeks. Of the last 25, eleven are four questions asked two or three times for the same
step (a base step not landed, three times; a design call, three times; a rebase conflict, three times; a pinned file,
twice), so seven are repeats: `[loop].blocked_hours = 4` retries a blocked step in a fresh session, which meets the
same wall. Five more say only that a test or a generator is still running.

**Change.** `local.speed.repeat-waiting-is-not-retried` and `local.speed.waiting-on-a-running-command-is-nudged`. The
other classes (a stale base, an approve that does not stick) are `local.scale.builder-answers-what-a-rule-can`
([GAP], #6893).
**Expected.** 12 of 25 questions (48%) need no person and no new session; over four weeks 30 to 35 fewer sessions and as
many fewer alerts.
**Reliability.** A repeat is parked, not answered; a nudge changes no gate.

**Pinned files.** Three of the 25 ask for a pinned-file approval (`scripts/release-all.sh` twice, a known-gaps list
once). `[loop.approved_pinned]` holds one file. This review proposes no new automatic class: adding a known gap weakens
a check, and a release script is the owner's. See the owner's questions.

### 9. Pure-Python rungs wait for a Mac

Guards (179.2 h, mean 251 s, 90th percentile 448 s) and red-on-base (107.5 h) are Python on a checkout: 61% of rung
time. They run on the loop's Mac and the iMac; a runner was reported unreachable 145 times, and the M4 Air has been away
since 11-23. Only the `unit` rung may come from GitHub Actions today (`[check].actions = ["unit"]`), and `[ci].train` is
off though `local.ci.train-lands-on-green-checks` is [OK].

**Change.** `local.speed.guards-may-come-from-actions`: the guards rung may be supplied by a hosted run that executes the
pinned copy's guards against the batch head, with the local run as the fallback, as `unit` does. Then `[ci].train =
"report"` for a week beside the local train rungs, and `"required"` only when the two agree on every candidate. Needs
the owner for the hosted minutes and the repository's secrets.
**Expected.** Guards leave the Macs: up to 179 h per four weeks of runner time freed (38%); the per-step wall time for
guards from a 178 s median to the hosted run's, which this review did not measure.
**Reliability.** The hosted run must use the pinned copy's guard scripts, never the batch's own, or a batch could edit
the guard that judges it. No hosted verdict in `actions_timeout_s` means the local rung runs. Red-on-base stays local:
its red half needs the base tree and the same environment.

### 10. The record cannot answer the owner's first question

Queued-to-landed time by phase, time per check runner and landings made by hand are in the owner-side journal and not in
the history index's views: `/api/history` has `rungs` with no runner and no phase table, though the index's `rows` table
has a `runner` column. The loop itself stopped ticking for over 90 s 339 times (93 on 11-21, 89 on 11-28), and no view
says what it was doing.

**Change.** `local.speed.history-shows-phases-and-runners`: the history views carry, per range, each phase's median and
90th percentile (queued, writing, said-done, checking, fixing, train, landing), each runner's rung count and seconds,
and the count of landings with no `check` row.
**Expected.** No time saved by itself. Every range in this review becomes a number the console shows, and the next
review needs no reader of the owner's files.
**Reliability.** Read-only.

## Ranked by gain for the effort

| # | Change | Effort | Expected gain | Needs the owner |
|---|---|---|---|---|
| 1 | Turn on the six built switches, one a week (sink 3) | settings only | 30 to 45 h per four weeks from `security_perf`; 4 to 10 h a week from `reuse_fix_verdicts` | no (manager) |
| 2 | Sonnet writes, the expensive role by step kind (sink 1) | setting now; M for #6895 | 85 to 93% of spend on days like 11-27 | yes: which roles may use Fable or Opus |
| 3 | Fix rounds capped per step (sink 2) | S | 25 to 35% fewer fix-round checks | no |
| 4 | A repeat WAITING is not retried; "still running" is nudged (sink 8) | S | 30 to 35 sessions and alerts per four weeks | no |
| 5 | History shows phases and runners (sink 10) | S | the yardstick for every other row | no |
| 6 | A train follows code on a rules error (sink 7) | S | error trains from 9% to under 2% | no |
| 7 | The code index loaded at the first turn, then a 20-step trial (sink 4) | S | 0 to 15% of tokens before the first commit; unmeasured | no |
| 8 | The successor brief names its place (sink 5, #6883) | M | 10 to 15% of tokens | no |
| 9 | A cap parks at a step boundary (sink 6) | S | 200 to 340 USD per four weeks | yes: the day cap may be passed by one step |
| 10 | Guards from hosted CI, then the train's rungs (sink 9) | M | up to 179 h per four weeks off the Macs | yes: hosted minutes and secrets |

Bigger batches, considered and not proposed: `[check].max_lines` is 2,500 since 11-28, after a batch of 2,337 lines
stopped on the 1,500-line bound. The evidence here has no measure of rounds against batch size, so no change to the
bound is proposed until the history views can show one.

## Questions for the owner

1. May the code lanes' roles be held to Sonnet by rule, with Fable and Opus for spec steps, review steps and a step red
   twice (sink 1)?
2. May a session in flight pass the day cap by at most one step's median cost, so that a park falls on a step boundary
   (sink 6)?
3. Hosted CI: is there a monthly ceiling for GitHub Actions minutes and Xcode Cloud hours? `[ci]` refuses to run a train
   or a nightly on Xcode Cloud until `xcode_cloud_hours_month` is set (sink 9).
4. Pinned files: should any class beyond the one file in `[loop.approved_pinned]` be approved by rule? This review
   proposes none.

## Issues to file

No GitHub token reaches a worker, so these are for the manager to file under the Builder milestone.

| # | Title | Spec line | Size | Owner |
|---|---|---|---|---|
| 1 | History views show time by phase, time by runner and landings with no check row | `local.speed.history-shows-phases-and-runners` | S | no |
| 2 | Turn on `[train].security_perf`, then `[check].reuse_fix_verdicts`, `[train].side_by_side`, `[review].beside_ladder`, `[train].whole_tests`, `[check].slots_from_runners`, one a week, each with its flow report before and after | the six [OK] lines of 2026-11-26 | settings | no |
| 3 | Fix rounds are counted per step across sessions and capped | `local.speed.rounds-are-capped-per-step` | S | no |
| 4 | A WAITING that repeats an unanswered question is parked, not retried | `local.speed.repeat-waiting-is-not-retried` | S | no |
| 5 | A turn that ends on "still running" is nudged by rule | `local.speed.waiting-on-a-running-command-is-nudged` | S | no |
| 6 | A train that cannot load its rules follows the landed code and starts once more | `local.speed.train-follows-code-on-a-rules-error` | S | no |
| 7 | The worker's first turn has the code index loaded; a 20-step trial decides whether the instruction stays | `local.speed.worker-starts-with-the-code-index-loaded` | S | no |
| 8 | A cap parks at a step boundary | `local.speed.cap-parks-at-a-step-boundary` | S | yes |
| 9 | The guards rung may come from GitHub Actions, run from the pinned copy | `local.speed.guards-may-come-from-actions` | M | yes |
| 10 | Already filed, raise the priority: #6883 (successor brief), #6893 (answers by rule), #6895 (model by step kind) | `local.perf.successor-brief-names-its-place`, `local.scale.builder-answers-what-a-rule-can`, `local.scale.model-by-step-kind` | M | #6895: yes |

## Build order

The same steps are Stage 12 of `specs/harness/building-fichero-locally.md`.

**12.1 The history views show phases, runners and hand landings.**
`history.views` gains a phase table (median and 90th percentile per phase from the `queue` rows), a per-runner table
from the `runner` column, and the count of `landed` rows with no `check` row at that sha. The console's History page
shows the three. Test: `fichero-builder/tests/test_status_page.py`, a fixture journal with two steps and two runners.

**12.2 Fix rounds are capped per step.**
The round count is kept on the step, not on the session, and survives a retry. Past `[loop].max_rounds` the step is
parked with one alert that carries every finding. Test: `fichero-builder/tests/test_loop.py`, a step red four times
over two sessions is sent three times.

**12.3 WAITING by rule.**
A WAITING whose text matches the step's last unanswered one is parked with the first alert, and the blocked-hours retry
skips it. A turn that ends with no DONE and a text saying a command is still running gets one nudge and no alert.
Test: `fichero-builder/tests/test_loop.py`, both cases from the texts quoted in this review.

**12.4 A train follows the landed code on a rules error.**
A train whose rules fail to load triggers one follow of the landed builder code at once and one more start; a second
failure is one alert and the steps wait. Test: `fichero-builder/tests/test_train_queue.py`, an unknown `[check]` key.

**12.5 The code index at the first turn.**
`builder run` sends the brief only when the index server answers, with its tools in the session's tool list; a `reading`
row counts index calls beside tokens before the first commit. Then 20 steps each way, and the instruction stays or goes.
Test: `fichero-builder/tests/test_codemap.py`.

**12.6 A cap parks at a step boundary** (after the owner's answer to question 2).
Past 90% of the day cap no step starts; a writing session ends at DONE or at the cap plus one step's median cost.
Test: `fichero-builder/tests/test_watcher.py`.

**12.7 Guards from hosted CI** (after the owner's answer to question 3).
`[check].actions` accepts `guards`; the workflow checks out the pinned sha's `scripts/` over the batch head and runs the
guards the diff's inputs select; no verdict in `actions_timeout_s` runs the local rung. Test:
`fichero-builder/tests/test_ci_train.py`, a batch that edits a guard is judged by the pinned one.

The settings of issue 2 are no step: a manager edits `harness.toml` once a week and records the flow report.
