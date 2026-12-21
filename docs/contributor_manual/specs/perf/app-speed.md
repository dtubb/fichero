# App speed: launch, frames, setup and the activity list — Design Spec (#8272)

> Milestone: Builder
> Manual: TBD — the contributor manual's testing page must explain the launch and stall measurements and their budgets
> Spec: building-fichero-locally.md (the one harness spec). Its twenty `perf-sweep.*` lines (moved there from
> `harness/performance-sweep.md`) stay there under their ids, near lines 3658-4066, and are cited here, not copied.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day ("get the specs consolidated and updated",
> #8272).** Tags as in the harness spec: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete ·
> [GAP] not built. Read against the land branch at `b2c60c7e09`.

Siblings: `harness/builder-throughput.md`, `engine-and-runner-speed.md`, `multi-machine-reliability.md`. Kept apart and linked, not
folded: `testing/ui-test-harness.md` (APPROVED; owns the stall ratchet's gate line `perf.stall-ratchet-in-the-gate`),
`harness/engine-startup-lifecycle.md` (APPROVED; owns the instant window and the live-data times).

## What is true today

- **Launch phases.** The app logs its launch phases (`LaunchProfile.swift:31-151`). [OK]
- **Launch test.** LaunchPerformanceUITests runs but has no baseline and is left out of the main test plans (its line in
  `harness.toml:474` is commented out); `perf_launch_check.py` reads it. [PARTIAL]
- **Main-thread stalls.** `MainThreadStallSampler.swift:85` writes stalls when FICHERO_STALL_LOG is set; the hang ratchet
  check exists but is not in the gate (`perf.stall-ratchet-in-the-gate`, GAP, #4550). [PARTIAL]
- **Interaction phases.** Six phases are timed (`InteractionProfile.swift:38-82`). [PARTIAL]
- **Workloads.** `PerfWorkload.swift` names scenarios w6-w10 and runs none of them. [PARTIAL]
- **Field data.** MetricKit is not read (`perf-sweep.source.metrickit-and-field`). [GAP]
- **Engine calls.** The local transport gives a request 60 s (`LocalTransportPool`, line 100); a recipe's Start goes
  through the short-call client, not the long-running one (`RecipeSetupStore.swift:388`, `:811`). [GAP]
- **Setup beachball.** `RecipeSetupStore` loads saved recipes on the main actor (`:230-262`); the first-run window loads
  one thing after another (`FirstRunWindow.swift:104-138`); the ready fields recompute in the view
  (`RecipeReadyFields.swift:56-68`). [GAP]

The latest measurements:

| When | What | Number | Source |
|---|---|---|---|
| 2026-08-08 | stall baseline | 106 stalls, worst 1,860 ms | stall_baseline.json |
| 2026-12-20 | interaction trial baseline | none recorded (`{}`) | perf_trial_baseline.json |
| 2026-12-20 | Start plan on the Pro | 59.6-459 s | the overnight profiling notes of that day |
| 2026-12-20 | activity jobs list | 2-3 s, spikes to 31.9 s | the same |
| 2026-12-20 | poller | runs for libraries already closed | the same |

## Targets

- A frame: 16.67 ms; edit to undo: 100 ms (`GATES_MS`, `perf_trial.py:72-78`).
- First frame 1,500 ms and the other launch phases as `LaunchSummary.swift:19-27` gives them.
- The window at once: 300 ms; live data 1.5 s warm, 4 s cold (`harness/engine-startup-lifecycle.md`, lines 42 and 90).
- Sidebar commit 16 ms; lists 200 ms; the Reader 300 ms; the editor 500 ms at 5,000 shapes (#6908-#6911).
- Start plan: under the instant-window and live-data budgets above, with nothing on the main actor that waits for the
  engine.

## How it is measured

Measured on a running app, not by reading code: the launch log and LaunchPerformanceUITests for launch; the stall
sampler under FICHERO_STALL_LOG and the hang ratchet for stalls; `perf_trial.py` for frames and edits; the workloads of
`PerfWorkload.swift` once they run. The engine behind the app is the token-free fake cloud of
`engine-and-runner-speed.md`, so an app timing never waits on a model or spends a token. The rows, table, budgets,
baselines from several runs and noise band are the `perf-sweep.output.*` and `perf-sweep.ratchet.*` lines of
building-fichero-locally.md.

## Order of work

Named steps that are already queued, in order; none is restated here.

1. The setup beachball and the Start call: #8267 steps 4 and 5.
2. The speed log: #8127.
3. Launch: #7262, #7249.
4. The segmentation trial: #7793.
5. The budgets of #6905-#6914 and #6917, then #6612-#6617, #7329 and #6732.
6. The stall ratchet into the gate: `perf.stall-ratchet-in-the-gate` (#4550), owned by `testing/ui-test-harness.md`.
