# Dev Orchestration Harness — how we work — Design Spec (#TBD)

> **Status: SUPERSEDED 2026-11-18 (Phase 0 of `building-fichero-locally.md`).** Nothing is brought in: its four [PROPOSED] behaviours about roles and routing are superseded by `dev-workflows.models.by-config`, now in that spec. The text stays here as history, under its ids and tags; read `building-fichero-locally.md`.

> Milestone: Builder
> Manual: TBD — the contributor manual has no "how the agent team works" page. It needs one:
> the manager/worker split, how a lane is dispatched, which model each role runs, and how work
> is claimed so two lanes never take the same issue. `AGENTS.md` holds the rules today.
>
> Design-led. **Status: DRAFT — model RATIFIED by the design lead 2026-09-12** (Fabel manager, sonnet/opus
> workers). Stays DRAFT until its enforcement lands — a guardrail asserting the routing policy is
> in `AGENTS.md` — because a governance spec has no code surface to bind a test to. How the agent
> team is structured to get work done without wasting tokens. Grounded in what this session showed.

> **2026-11-01:** the manager and worker model of this page is how the work was done by hand through October 2026. The
> Builder that replaces it (one watcher process, a journal, a sandboxed worker, review with a shell, land per cluster) is
> `dev-workflows.md` rewrite 6; the roles table below stays as the record of the hand-run method and its model costs.

## The model — roles, and a swappable model list

Work is **one layer deep**: a MANAGER dispatches WORKERS. Roles are stable; the model bound to each
role is config — **swap a model by editing its row; add/remove a model without touching the prose.**

| Role | Current model | Purpose |
|------|---------------|---------|
| **manager** | `fabel` | always-on driver: coordinate, fast design/routing/review, own the verify gate. Does not grind implementation when a worker can. |
| **worker — default** | `sonnet` | implement a specced feature + its tests, bulk/mechanical edits, doc sweeps. Most writing. |
| **worker — deep** | `opus` | escalation only: hard root-cause debugging, tricky design, deep review. One or two at a time. |

This inverts the usual tree — the manager is *cheaper* than the deep worker, which is correct:
spend the expensive model only on hard reasoning, keep the always-on coordinator fast and cheap.
The `Current model` column is the only thing that changes when the model roster changes.

## The question

Proposal: the design lead → several **opus area-managers** (KG, testing, backend, frontend), each in its
own tmux window, each managing **sonnet workers** that implement+test a feature; everyone uses
jCodemunch. Is a two-layer (opus-manager → sonnet-worker) tree the right shape, and how do we do
it token-efficiently with fabel/opus?

## What this session taught us (the evidence to design from)

1. **The expensive work was THINKING, not writing.** The KG-readable pipeline (writing) was cheap
   and fast. The costly parts were **root-causing the UI harness** (4 hidden layers) and
   **reviewing drifted tests vs code** — judgement, not typing. → Spend opus on reasoning
   (design, debug, review); spend cheap models on mechanical implementation.
2. **Verification is the bottleneck.** Once the CLI build path was unblocked, a full unit run is
   ~2 min and a UI run ~2.5 min, serialized. More *writers* don't help if every change waits on
   one slow verify. → Optimize the verify loop (targeted `-only-testing`, the isolated
   `-derivedDataPath`, headless pytest) before adding parallel writers.
3. **A layer that only coordinates is the waste.** An opus manager whose job is dispatch reads
   context and hands off — high token cost, low reasoning value.

## Ruling proposal (the design)

- **Keep it FLAT by default.** the design lead → **me (Fabel)** → **sonnet workers** for implementation
  (**opus workers** only for hard reasoning). Me = fast design + routing + review + the verify
  gate. Workers = write to a spec, run their own area tests, report. No standing middle layer.
- **Add a dedicated opus "area lead" ONLY for a large, long-running milestone** whose context is
  too big to hold alongside everything else (e.g. a whole KG or testing milestone). It owns that
  milestone, dispatches its own sonnet workers, and reports up. One or two at a time — not one per
  area on principle. This is the existing `session-start-milestone-worker` pattern; reuse it.
- **Routing (the token policy):** the manager does design/review/routing + the verify gate;
  the **default worker** does the writing (features, tests, bulk edits, doc sweeps); the **deep
  worker** is escalation-only (hard debugging, tricky design, deep review). Route DOWN for writing,
  escalate UP only for hard reasoning, and never spend any model on what a guardrail/script already
  does. (Which model fills each role: the table above.)
- **tmux windows vs subagents:** subagents (the `Agent` tool) for **bounded parallel tasks** that
  report back within a turn (context-isolated, no plumbing). Persistent **tmux lanes** only for
  **long-lived autonomous work that must survive across turns** (an overnight milestone). Don't
  spin tmux windows for tasks a subagent finishes in one pass.
- **jCodemunch for all navigation** (already the rule) — it's the shared, token-cheap index.
- **The verify gate is mine, non-negotiable.** Workers write + run their area tests; I run the
  cross-cutting build/test before anything lands (this session's `-testPlan fichero` +
  isolated-DD CLI path is the recipe). Unverified worker output does not merge.

## Behaviors

- `orch.flat-default` [PROPOSED] — routine work is design lead → manager → default worker, no middle layer.
- `orch.area-lead-on-demand` [PROPOSED] — an opus area-lead only for a large milestone; ≤2 at once.
- `orch.model-routing` [PROPOSED] — the routing table above; route down.
- `orch.verify-gate` — **[CONVENTION]** (retagged 2026-09-18 — previously tagged OK-and-keep) I
  own the cross-cutting verify; unverified worker output blocks. This is a manager discipline about
  WHO runs the gate and WHEN a merge is allowed — the same `verify_all.sh` runs identically no
  matter who invokes it, so there is no code path that could regress independently of a human/
  agent choosing to skip this step. Challenged (2026-09-18, per creative-director instruction —
  is it really untestable?): close to testable in ONE narrow sense — proposed, not built: a
  guardrail could grep every merge/release/land script (`scripts/*merge*.sh`, `release-all.sh`)
  for a `verify_all.sh` invocation appearing before any `git push origin main`, catching a NEW
  script that lands code without gating. That would pin "no script bypasses the gate", not "I
  personally ran it" (still a human/agent choice this repo can't observe). Stays CONVENTION.
  See `git-worktree-workflow.md`'s "Marking a convention" section for the tag's real,
  rule-h-guarded semantics in `spec_pipeline.py`.
- `orch.subagent-vs-tmux` [PROPOSED] — subagents for bounded tasks, tmux only for cross-turn lanes.
- `orch.small-guardrails-stay-green-after-landing` — **[BROKEN]** (#4871, #4902) a commit that lands
  should not leave a small, mechanical guardrail red — a missing tooltip, a missing `#Preview`,
  an un-declared scene environment contract, and the like are cheap to catch and cheap to fix at
  landing time, and expensive to notice later once nine of them have accumulated. Verified live,
  2026-09-19: nine `scripts/check_*.py` guardrails are red from this week's own commits, each
  traced to the specific commit that introduced it (`check_capability_scrapes`,
  `check_comment_hygiene`, `check_dead_files`, `check_mainactor_view_statics`,
  `check_native_controls`, `check_preview_coverage`, `check_scene_environment_injection`,
  `check_tooltips`, `check_test_assertions`) — filed as one issue, #4902, since the pattern (not
  the specific rule) is the shared root cause: `gate unit`/targeted pytest runs don't include
  the full `--fast` guardrail sweep, so a small violation ships unnoticed until a release-
  readiness pass finds it. *Test:* the guardrails themselves; the real fix is including the
  full `--fast` sweep (or the specific guardrails a change's file paths touch) in whatever gate
  actually runs before a commit lands, not only at release time.
- `orch.docs-paths-stay-accurate` — **[BROKEN]** (#5101, #4908) a doc that names a file path should
  name one that exists. `scripts/check_docs_paths.py` is currently RED: 5 of 14 named absent
  paths are unaccounted (9 already allowlisted). This class has been repeatedly flagged this
  session as pre-existing, unrelated baseline noise, never independently root-caused before now
  — filed so it has a real owner. *Test:* the guardrail itself.
- `orch.swiftlint-item-adds-no-warnings` — **[OK]** (#5995) `check_swiftlint_warning_ratchet.py --since <base>` fails an item whose changed Swift files gain warnings of any rule or inline `swiftlint:disable` comments, judged under the merge-base's configs, while the total is over its best; `gate part` and `verify_all.sh --fast` run it against `origin/integration`. Counted per rule across the changed files, so a move passes and removals can net off an addition. It reads a timeout or a tool failure as BLIND, never as fired. *Test:* `test_check_swiftlint_warning_ratchet.py`.

- `runner-failover.runners-in-order` — **[OK]** the Swift tests and the build rung try `[check].build_remotes` in order (`host:dir`, or `local`
  for this Mac, which runs only with `[check].local_fallback`, under the build lock and a disk floor, and only when the list names no
  other runner: owner 2026-12-03, the Swift build and its tests never run on this Mac while a runner is named; a `localhost:` entry is
  this Mac too and is dropped likewise); the first runner that answers builds and runs the tests.
  *Test:* `fichero-builder/tests/test_runner_failover_swift.py`, `fichero-builder/tests/test_selftest.py`. (#8607 added a `train-stalled` case to the selftest only.)
- `runner-failover.down-host-is-skipped` — **[OK]** a host that fails to connect is marked down on disk and skipped for ten minutes.
  Built: (#8558) a name the calling account cannot resolve never reached a host, so it marks nothing (the marks sit in the state dir
  every account shares; a writer account with no gate alias marked the loop's gates down and its try scans said unreachable).
  *Test:* `fichero-builder/tests/test_runner_failover.py`,
  `fichero-builder/tests/test_runner_failover.py::test_a_name_this_account_cannot_resolve_marks_nothing_so_the_loops_try_scan_still_reaches_the_gate`.
  Built: (#8558 part 2) the try scans' real fault was the push scan's `security-tree` on the iMac gate, gone from disk but still
  locked in its `security.git`: the checkout unlocks it before `worktree prune`, and a checkout that fails once ssh connected
  passes the runner over with its own error, never "unreachable". Tests
  `fichero-builder/tests/test_security_rung.py::test_a_missing_but_locked_security_tree_is_cleared_and_checked_out_again`,
  `fichero-builder/tests/test_security_rung.py::test_a_security_checkout_that_fails_names_its_error_never_unreachable`.
  With every runner's checkout failed, the security rung's not-run reason and its alert say so and name the git error, never
  missing scanners (#8558 review). Test
  `fichero-builder/tests/test_security_runners.py::test_a_security_tree_checkout_that_fails_everywhere_is_its_own_reason_and_alert_never_missing_scanners`.
- `runner-failover.all-down-holds-the-train` — **[OK]** with every runner unreachable the Swift rung is a not-run row, one alert (not one per
  tick), and the train ends cancelled with every step waiting again, never red. *Test:* `fichero-builder/tests/test_runner_failover_swift.py`.
- `runner-failover.night-order` — **[OK]** between `[check].night_hours` the runners are `[check].night_build_remotes`. A busy runner is not
  detected. *Test:* `fichero-builder/tests/test_runner_failover_swift.py`.
- `runner-failover.smoke-falls-back` — **[OK]** a down `[nightly].smoke_machine` falls to the first reachable of `[nightly].smoke_fallbacks`,
  else `local`, and the preflight names no problem for it; with no list nothing moves. *Test:* `fichero-builder/tests/test_runner_failover_swift.py`.
- `runner-failover.stale-done-holds-no-slot` — **[OK]** a step done or said-done for over `[loop].done_stale_hours` (default 6) is not counted
  against `[loop].max_in_flight`; one alert names such steps. *Test:* `fichero-builder/tests/test_loop_lane_set.py`. *Built (#8700):* the cap counts per milestone rank: a step counts the steps of its own milestone and of the milestones before it in build order, so later milestones' WIP never holds a front milestone's step.
  #9188: `follow_capacity` also reads free memory (the writers' own bullet, building-fichero-locally.md `local.flow.writers-follow-the-checks`); the in-flight count above is unchanged.
  #8698: a blocked step also holds no writer slot (ruled 2026-12-28); the count this test asserts is 3, not 4.

## Rulings

- **Ruled 2026-10-04 (design lead, applying the spec's own lean):** area leads are on demand, an
  opus area-lead only for a large milestone (`orch.area-lead-on-demand`), not a standing one per
  area. fabel is reserved for visible Xcode UI iteration.

## Open questions for the design lead

1. ~~Is a standing opus area-lead per area worth its coordination cost, or is on-demand (per big
   milestone) enough?~~ **Answered 2026-10-04:** on demand (see Rulings).
2. ~~fabel's role: reserve it for visible Xcode UI iteration, or also for cheap bulk writing?~~
   **Answered 2026-10-04:** visible UI iteration (see Rulings).
3. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, as a separate short task. **Agents/skills audit:** there are ~31 agents and ~138 skills loaded. Many overlap
   (multiple code-reviewers, multiple session-start variants, several planning skills). Worth a
   pass to cut the ones we never invoke — separate short task, listed as a follow-up below.
4. **Answered** (the tree at 2026-11-30: `scripts/check_docs_publication.py` passes, so each of those pages is linked or allowlisted) **For the maintainer (#4911):** `check_docs_publication` finds new pages under
   `docs/user_manual/` (a "Getting Started"/"About this Manual"/"About this Book" cluster) not
   linked from the nav and not allowlisted — his own in-progress writing, not a defect. Should
   these be linked into the nav now even in draft form, moved out of the published `docs/` tree
   while still being drafted, or explicitly allowlisted as in-progress? Not decided here.

## Follow-ups (do when the token budget resets — not now)

- Audit agents + skills; propose a trimmed set (the overlapping reviewers/planners especially).
- Create the `dev-orchestration-harness` GitHub milestone + issues for the routing policy.
- Fold the routing table into `AGENTS.md` (the operational manual) so every lane obeys it.
- User manual: the design lead documents "how we work" for the guide once the policy is settled.

## Triaged from the backlog (2026-10-04)
- `harness.cli-mcp-live-verified` — **[GAP]** (#4465) the CLI and the MCP server are each exercised end to end against a live engine by a gate-run test, not only unit tests.
- `harness.no-compat-facades` — **[GAP]** (#4085) a check fails if a re-export shim module returns (folders.py still is one), and contributors have a Python import map.
- `harness.no-dead-types` — **[OK]** (#3961) DocumentHierarchy in Models/DocumentStoreTypes.swift (used only by DocumentStoreAndSidebarTypesTests) is deleted with its tests and its check_dead_files baseline entry.
- `orch.gate-unit-runs-lint` — **[GAP]** (#4861) `gate unit` runs the SwiftLint ratchet and selects Swift Testing by suite name, so an error-level lint violation or a mis-selected filter cannot ride through.
- `harness.native-controls-first` — **[GAP]** (#4259) use the platform control or standard behaviour; custom chrome only where the platform has no answer, each exception named.
- `harness.swiftui-first-platform-layers-marked` — **[GAP]** (#4367) AppKit/UIKit only where SwiftUI cannot, isolated in a file named for the platform with a comment saying why.
- `harness.ratchet-peak-memory` — **[GAP]** (#4440) the gate records peak memory per leg and fails on growth past the best seen.
- `harness.ratchet-launch-time` — **[GAP]** (#4441) app pre-main/launch and engine cold start (import to serving) are measured every run and held to their best.
- `harness.ratchet-swift-side` — **[GAP]** (#4442) canvas frame time at scale, view body type-check time and other app-half numbers are measured and held.
- `harness.ratchets-run-automatically` — **[GAP]** (#4445) every ratchet attaches to test runs or release artifacts without any opt-in or flag.
- `harness.ratchet-ios-ipad` — **[GAP]** (#4466) iOS and iPad compile time, app size and test duration are ratcheted separately.
- `orch.verify-python-does-not-deadlock` — **[BROKEN]** (#5071) `verify_python` completes: two derivative threads no longer contend on the db manager lock while one migrates inside it. The gates' pytest timeout method is `thread` (#6007, superseding #5071's "signal, NOT thread"): #5071 chose signal so a lock deadlock became one failing test and the run went on, but signal is a one-shot SIGALRM that cannot run while another thread holds the GIL, and the api part hung twice at ~41% with `--timeout=300` never firing; thread fires and prints every thread's stack, and ends the run, which for a gate is a failure anyway. A person's own run keeps signal (`fichero-server/pyproject.toml`). *Test:* `fichero-server/tests/unit/scripts/test_gate_pytest_uses_the_thread_timeout_6007.py` (scripts/gate, verify_python.sh, verify_all.sh, build-and-validate.sh).
- `orch.guardrail-suite-green-and-pinned` — **[GAP]** (#5106) every `check_*.py` guard is green or baselined with a reason, and each is pinned by a test (21 red, 26 unpinned on 2026-09-27).
- `orch.swiftlint-ratchet-only-tightens` — **[BROKEN]** (#5111) the SwiftLint warning baseline only goes down; it was loosened six times (68 to 123) while actual is 185.
- `orch.swiftlint-warnings-drained` — **[GAP]** (#5113, #5995) the SwiftLint warnings (230 on 2026-10-31, 88 of them file_length) are drained to the best of 123 and the ratchet baseline only tightens.

## Future (ideas, not scheduled)
- (#2561) Separate bot GitHub identity for agent issues/comments; commits already carry Claude authorship by convention; process decision.
- (#4082) Readability split of vision_base/extractors/extract_all hotspots; no behaviour change, not scheduled work.
- (#4350) SwiftLint mechanical sweep (136 line_length left of 166) is hygiene for the open-source readability pass after the DMG and TestFlight.
- (#4352) SwiftLint structural decomposition (file_length 34 and growing) is hygiene for the open-source readability pass, not current work.
- (#3871) Performance-regression gate (Safari-style) is a vision; tripwires and scripts/verify_perf.sh already exist as the base
- (#3873) Static check_swiftui_perf.py anti-pattern guardrail with shrinking baseline; script does not exist, nice-to-have
