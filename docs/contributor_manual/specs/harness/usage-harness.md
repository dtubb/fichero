# Usage harness: simulated users work in a scratch Fichero every night, and what they hit becomes issues — Design Spec (#8302)

> Milestone: Builder
> Manual: TBD — the contributor manual's testing page must explain how a usage night is started, what a goal file is,
> how to read the night's report, and how a finding becomes an issue with its repro
> Spec: stress-corpus.md (#8300) owns the pages, their truth and conventions, and the scratch library's fetch;
> test-and-benchmark-system.md (#8272) owns the scorers, the judge, the history file and the nightly report;
> `compute/model-quality-loop.md` (#8125) owns the search over models and its gate. This file owns the simulated users,
> their goals, the watch list, how a finding becomes an issue, and the request choices handed to that search. It adds no
> second corpus, scorer, judge, experiment loop or report.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day (#8302), for review before any step is
> built.** Tags: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete · [GAP] not built. Paths of
> files this spec proposes are written as plain text, never as code paths, until they exist.

## Intent

The owner, 2026-12-20: build a harness like the builder, but for using Fichero, so it is improved by being used.

What the owner observes when this is done:

1. A scratch Fichero, with its own home folder and its own library on the dev tier, is used every night by several
   simulated users, each an agent with a goal taken from the stress corpus. They work only through Fichero's CLI and
   MCP, as a person's agent would.
2. The harness watches the engine and the result while they work, and every defect it sees is filed as an issue with
   the exact commands that reproduce it. The fix lands through the builder with that repro as its test.
3. For each script and document type, the choices that make a request (the model, the reading guide and prompt, lines
   or pages, the crop, the number of review passes, thinking) are searched against checked truth, and the winners
   become the cards' measured defaults (#8293), with their evidence.
4. Every run has a cloud spending cap, uses public pages only, and uses only keys the owner has given.

Four rules every line below serves:

1. **Only the doors a person has.** A simulated user calls the CLI and MCP and nothing else: no database access, no
   engine import, no private route. What a user cannot do through those doors is itself a finding.
2. **A finding is a repro.** A finding with no command sequence that shows it again is not filed.
3. **Public data, the owner's keys, a cap.** No page from a person's library, no key from any other place, no run
   without a spending cap.
4. **One of each.** The corpus, the scorers, the judge, the history file, the report and the experiment loop are the
   ones their specs define.

## What exists (read from the code and the specs)

| Piece | Where | State |
|---|---|---|
| The CLI, with one generated command per engine route | `fichero-cli/src/fichero_cli/__main__.py`, `fichero-cli/src/fichero_cli/openapi_surface_generated.py` | [OK] as the door a user goes through |
| The MCP surface | `fichero-server/src/fichero_server/mcp/manager.py` | [OK] as the second door |
| Audited actions behind both doors | `fichero-server/src/fichero_server/actions/` | [OK] |
| Silent engine failures: what the logs say and how they are caught | `source/engine-silent-failures.md` | [PARTIAL]: its rules are the first watchers here |
| The evaluation job and a model's card | `fichero-server/src/fichero_server/training/evaluation.py` (`start`, `record_on_card`) | [PARTIAL]: reading only |
| Usage and cost per call | `collect_usage` in `fichero-server/src/fichero_server/llm/__init__.py` | [OK] |
| Statement counter, memory of the engine's process tree | `count_statements` in `fichero-server/src/fichero_server/core/duckdb_session.py`; `tree_rss_mb` in `scripts/soak_run.py` | [OK] as counters; not recorded per step |
| The nightly part runner | `fichero-builder/fichero_builder/nightly.py` | [PARTIAL]: switched off in `harness.toml` |
| Machines for timed and Mac-only work | `[machines]` and `[perf.machines.m4air]` in `harness.toml` | [OK] |
| Training and reading on Hugging Face Jobs | `fichero-server/src/fichero_server/training/hf_jobs.py` | [PARTIAL] |
| The search over models, with its gate on a hidden set | `compute/model-quality-loop.md` | [GAP] there |
| Stress cells, their truth and the scratch library | stress-corpus.md | [GAP] there |
| Scoring strict and letters-only | #8280 | not in this repository on the day this was written |
| A runner that drives goals and watches | none | [GAP] |

## The scratch Fichero and its users

**One Fichero.** The harness starts one engine with its own home folder and one scratch library made by the stress
corpus's fetch, on the dev tier. It never opens a library it did not create, and the home folder is deleted and
rebuilt by one command.

**Several users.** Each user is an agent with a role, a login of its own in the scratch Fichero, and one goal per
session. The roles are data (a file of role descriptions), not code:

| Role | What it knows | What it tends to do |
|---|---|---|
| Archivist | the material, cataloguing practice | imports, describes, splits into documents, exports a finding aid |
| Historian | the period and language, not the software | reads, corrects, asks questions, looks for people and places |
| Student | little of either | follows the app's own guidance, picks defaults |
| Newcomer | nothing; first session | logs in, tries the first thing offered, reads every message literally |

The newcomer matters most for messages: it believes what Fichero says, so a message that misleads it shows up as a
wrong next action.

**Users share the library.** Two users may work on the same pages in one night (one reads, another corrects, a third
compares passes), so that what one does to another's work is exercised.

## Goals

A goal is a record, kept with the stress corpus's catalogue rows it draws on:

| Field | Meaning |
|---|---|
| `id`, `role` | the goal and who attempts it |
| `cells` | the stress cells whose pages it uses |
| `ask` | the goal in a person's words, as the agent is given it |
| `done_when` | what the library must hold for the goal to count as reached, checked by the harness from the CLI's own output |
| `score` | the metric and the truth it is scored against |
| `budget` | the most cloud spending and wall time this goal may use |

First goals, one per area the owner named:

| Goal | Role | Reached when | Scored by |
|---|---|---|---|
| "Read this Syriac register" | historian | every line of the pages has a reading | CER, strict and letters-only (#8280) |
| "Build a recipe for these ledgers" | archivist | a saved recipe runs on the pages and gives a table | cell F1 |
| "Find every person named in these letters" | historian | names are found and tied to their lines | span F1 by type |
| "Train a reader on ten corrected pages" | student | a trained reader exists and has been measured on held-out pages | CER against the reader it started from |
| "Compare two passes and keep the better" | historian | one pass is chosen and the other kept | the chosen pass has the lower CER |
| "Ask what this bundle is about" | newcomer | an answer with its pages cited | cited pages are among the truth's answering pages |
| "Export these pages" | archivist | an export is written and reads back | round trip exact: text, direction, ties |

Every goal covers the same ground a person covers: log in, create or change a recipe, pick models, run, review and
correct, compare passes, ask, export. A goal that cannot be attempted through the CLI and MCP is filed as a finding
against the surface, with the step that had no door.

## The watch list

While users work, watchers read what the engine and the users produce. A watcher is a rule with a name, what it reads
and what counts as a finding. The list is data, so a new rule is a new row.

| Watcher | Reads | A finding when |
|---|---|---|
| `log.warnings-and-errors` | the engine log | an error, or a warning not on the known list |
| `log.retries-and-slow-calls` | the engine log, the jobs' times | a call retried, or slower than the figure its step last had, past the band |
| `log.silent-failure` | the rules of `source/engine-silent-failures.md` | any of them fires |
| `step.memory-and-time` | the per-step recorder of the benchmark spec | peak memory or wall time per page past its band |
| `step.cost-per-page` | `collect_usage` | cost per page over the goal's budget, or a call with no usage recorded |
| `score.every-pass` | each reading pass and its truth | a pass scored worse than the cell's last accepted figure, past the band |
| `ux.false-success` | a step's reported state and what the library holds | a step reported as succeeded whose output is missing, empty or unchanged |
| `ux.wrong-label` | the model recorded on a pass and the model the calls went to | a pass labelled with a model that did not write it |
| `ux.misleading-message` | each message a user was shown and the user's next action | the action the message led to failed, or the message names something that does not exist |
| `ux.no-door` | the user's own report | a step of the goal had no CLI or MCP action |
| `data.truth-untouched` | the truth readings before and after a session | a truth reading was changed by a model's write (#8304) |
| `trust.flags-scored` | flagged lines and their truth | reported nightly as precision and recall of the flags (`reading/hallucination-trust.md`); not a finding by itself |

Default bands (v1): >20% time/memory regression, >2pp CER regression (≤0.5pp counts as equal), 5 USD nightly cap, and a seeded bad-message fixture testing `ux.misleading-message` in Step 1.4.

Three of these judge experience and need an agent's reading (`ux.misleading-message`, `ux.no-door`, and the triage of
unknown warnings). Their output is a proposal: a second agent with a different model confirms it against the transcript
before it is filed, as the model-quality loop does with its two roles.

## How a finding becomes an issue and a step

1. **Record.** Every CLI and MCP call a user makes is written to the session's transcript with its arguments, its
   output and its exit state, in order. The transcript is the repro's raw material.
2. **Reduce.** For a finding, the harness cuts the transcript to the shortest command sequence that still shows it on a
   fresh scratch library, by replaying prefixes. A finding that does not show again is kept in the report as
   "not reproduced" and is not filed.
3. **De-duplicate.** A finding has a key: the watcher, the step, and the error's stable part (the message with ids and
   numbers removed). A key already open is counted on that issue, not filed again.
4. **File.** The issue holds: what was expected, what happened, the repro commands, the cell and its public pages, the
   engine commit, and the log lines. It is labelled as found by the usage harness and placed by the manager.
5. **Fix.** The builder's worker turns the repro into a failing test first (on a generated page, or one committed
   open-licence page, as the stress corpus says), then fixes.
6. **Confirm.** The night after the fix lands, the same goal runs; if the watcher fires again on the same key the issue
   reopens.

## The search: improving the requests

The search over models is the model-quality loop's. This spec adds no loop; it adds what that loop searches for a
reading request, and where the winners go:

| Choice | Values (data, extended by adding rows) |
|---|---|
| Reader | local Kraken; local MLX students; Apple Vision; cloud vision models from each provider the owner has a key for; readers run on Hugging Face Jobs; shared base plus per-hand adapters (Kraken and MLX fine-tunes tested alone and combined) |
| Reading guide and prompt | the shipped guide; a guide with the cell's convention; a guide with sample lines |
| Unit | one line per call; several lines per call; a whole page |
| Crop | the line's box; the box with a margin; the line with its neighbours |
| Review passes | none, one, two, disputed-only |
| Thinking | off, minimal |

- Every evidence row records whether the cell's pages overlap the model's training data, and contaminated cells never set a card's measured default.
- The search runs per script and document type, on the stress cells for that pair, and scores against their truth
  under the cell's convention.
- A winner is kept only by the loop's gate: better on the hidden pages, and no other script worse.
- The winner, with its evidence row (stress-corpus.md, "How a cell enters the cards"), becomes the card's measured
  default (#8293). A default with no evidence row is not written.
- Cost is part of the result: a choice that reads the same within the band at a lower cost per page wins.

## Scoring

Every reading pass reports whole-page end-to-end CER beside recognition-only CER on ground-truth line crops so segmentation and recognition errors stay separate.

Every pass a user's work produces is scored by the one scorer for its metric, under the cell's convention, strict and
letters-only (#8280) side by side. A goal's own score is in its record. Scores go to the history file of the benchmark
spec with the goal, the role and the session, so a regression shows across nights.

## Where and when it runs

| Part | Where | When |
|---|---|---|
| The scratch Fichero, the users, the watchers | the M4 Air (Apple Vision and MLX need a Mac) | nightly, as a part of the nightly run |
| Readers that need a GPU | Hugging Face Jobs | started by the night, collected the same night or the next |
| The search | where the model-quality loop runs its experiments | as that loop schedules |
| The parts that run on Linux (CLI goals with replayed or cloud readers) | a hosted instance, later | open question 3 |

The night keeps its history; nothing is overwritten.

## Budget and safety

- **A cap per run.** A night has a cloud spending cap and each goal a share of it, both in `harness.toml`. The runner
  stops starting cloud calls when the night's cap is reached and marks the remaining goals NOT RUN with the reason; it
  never borrows from the next night.
- **Replay first.** A call whose answer is already recorded is replayed (the strict seam of the benchmark spec) and
  costs nothing.
- **Public data only.** The scratch library holds only pages the stress corpus fetched. The runner refuses to start if
  the library it is pointed at was not made by that fetch.
- **Keys from the owner only.** Provider keys are read from the owner's keychain entry for the harness. A user agent
  never sees a key, and a transcript never holds one.
- **Agents see public pages only**, so a transcript may be attached to an issue as it is.

## What the person sees

The night's report opens in the app from the measure views of #8298, as one more view beside the stress report, and
the same Markdown file is shown on the Builder Console.

- **Rows.** One row per goal: role, reached or not, its score beside the last night's, time, cost, and its findings
  with a link to each issue. Then the watchers' counts, then the search's new defaults with their evidence.
- **Empty.** Before any night has run: "No usage run yet", with the command that starts one.
- **Loading.** While a night runs the window shows goals done out of goals planned and the goal in progress; the last
  complete night stays readable.
- **Error.** A night that could not start (no scratch library, no key, the cap already spent) shows the reason; a goal
  that failed is a row marked failed, never a missing row.
- **Acceptance.** After one night with three goals the window lists three rows with reached or not, score, time and
  cost; a goal made to hit a seeded engine error shows a finding with its repro commands.

## Behaviours

- `usage.scratch.own-home-and-library` — **[GAP]** (#8302) the runner starts one engine with its own home folder and a
  scratch library made by the stress corpus's fetch, on the dev tier, and refuses to start on any other library.
- `usage.users.roles-are-data` — **[GAP]** (#8302) the archivist, historian, student and newcomer are role records;
  each user has its own login; adding a role adds a record and no code.
- `usage.users.cli-and-mcp-only` — **[GAP]** (#8302) a user agent's only tools are the CLI and MCP; a session that
  touched the database, a file of the library or an engine module is void.
- `usage.goals.records-from-the-stress-corpus` — **[GAP]** (#8302, #8300) a goal names its role, cells, ask, done
  condition, score and budget; its pages are stress cells; the harness checks the done condition itself.
- `usage.goals.cover-the-whole-path` — **[GAP]** (#8302) across a night the goals log in, create and change recipes,
  pick models, run, review and correct, compare passes, ask and export; an area with no goal is listed.
- `usage.watch.rules-are-data` — **[GAP]** (#8302) each watcher is a named rule with what it reads and what counts as a
  finding; the night's report lists every rule and its count, including zero.
- `usage.watch.engine-and-steps` — **[PARTIAL]** (#8302) log errors and unknown warnings, retries, slow calls, silent
  failures, memory, time and cost per page are watched per step. Built: the counters (`collect_usage`,
  `count_statements`) and the silent-failure rules' spec. Not built: the watchers.
- `usage.watch.every-pass-scored` — **[GAP]** (#8302, #8280) every reading pass made in a session is scored against
  its truth, strict and letters-only, and written to the history file with goal, role and session.
- `usage.watch.experience` — **[GAP]** (#8302) a step reported as succeeded with missing or unchanged output, a pass
  labelled with a model that did not write it, and a message that led to a failed action are findings; the two that
  need an agent's reading are confirmed by a second model before filing.
- `usage.watch.truth-untouched` — **[GAP]** (#8302, #8304) a truth reading changed by a model's write during a session
  is a finding on the first night it happens.
- `usage.watch.views` — **[PARTIAL]** (#8302, #8316) on a machine with a GUI session, a walk opens one page per script in the app
  and shoots Source with segments, the Reader, Inspector Content and the Segments pane, writes a manifest row per view, and checks
  from the engine's facts that the Reader's direction fits the script, a person's or ground-truth pass is the one shown, the
  uncovered share of the text area is under a limit and no line reads outside the script; each failure is a report row with its
  screenshots. Built: the walker and the four checks (`fichero_server.evaluation.view_harness`), tested on a fake AppleScript
  runner and fixture pages in `tests/unit/evaluation/test_view_harness_8302.py`; the engine-side facts reader and the nightly
  job on the Air are not built.
- `usage.findings.repro-or-not-filed` — **[GAP]** (#8302) a finding is cut to the shortest command sequence that shows
  it on a fresh scratch library; one that does not show again is reported as not reproduced and not filed.
- `usage.findings.one-issue-per-key` — **[GAP]** (#8302) a finding's key is its watcher, step and the error's stable
  part; a key already open is counted on its issue.
- `usage.findings.fix-lands-with-the-repro` — **[GAP]** (#8302) the issue's repro becomes the fix's failing test, and
  the goal run the night after reopens the issue if the watcher fires on the same key.
- `usage.search.request-choices` — **[GAP]** (#8302, #8125) reader, guide and prompt, unit, crop, review passes and
  thinking are dimensions of the model-quality loop's experiments for a reading request, per script and document type.
- `usage.search.winners-become-defaults` — **[GAP]** (#8302, #8293) a choice kept by the loop's gate is written as the
  card's measured default with its evidence row; at equal quality within the band the cheaper per page wins.
- `usage.budget.cap-per-run` — **[GAP]** (#8302) a night and each goal have a cloud spending cap; at the cap the runner
  starts no further cloud call and marks the remaining goals NOT RUN.
- `usage.safety.public-pages-and-owner-keys` — **[GAP]** (#8302) keys come only from the owner's harness entry and
  appear in no transcript, issue or report; no page outside the stress corpus's fetch is read.
- `usage.run.nightly-and-history` — **[GAP]** (#8302) the night runs as a part of the nightly run on a Mac, sends GPU
  readers to Hugging Face Jobs, and appends its figures to the one history file.
- `usage.report.in-the-app` — **[GAP]** (#8302, #8298) the night's report lists goals, watcher counts, findings with
  their issues and new defaults, and is shown in the app and on the Builder Console with the states of "What the
  person sees".

- `usage.exercise.passes-are-scenarios` — **[GAP]** (#8367) the exercise passes (import audit, inheritance, readers, entities, three routes, app smoke) run as scenarios of the one harness, with its records, budget and report. Test: to be written (Step 1.9).

## Build order

### Stage 1 — The runner, the watchers and the loop to issues

#### Step 1.1 — The scratch Fichero, role and goal records (#8302)
- Behaviours: `usage.scratch.own-home-and-library`, `usage.users.roles-are-data`, `usage.goals.records-from-the-stress-corpus`
- Tests: test_runner_refuses_a_library_it_did_not_make, test_role_and_goal_records_load, test_done_condition_checked_from_cli_output
- Size: M

Waits for the stress corpus's fetch (its step 1.3). The runner is a proposed module named usage_harness in the
engine's proposed evaluation package (the one the stress corpus's fetch starts), with one CLI entry.

#### Step 1.2 — A user session through the CLI and MCP, with its transcript (#8302)
- Behaviours: `usage.users.cli-and-mcp-only`, `usage.goals.cover-the-whole-path`
- Tests: test_session_transcript_holds_every_call_in_order, test_session_outside_the_doors_is_void, test_uncovered_area_is_listed
- Depends on: 1.1
- Size: M

Tested with a scripted user (a fixed command list), no model.

#### Step 1.3 — Engine and step watchers, every pass scored (#8302)
- Behaviours: `usage.watch.rules-are-data`, `usage.watch.engine-and-steps`, `usage.watch.every-pass-scored`, `usage.watch.truth-untouched`
- Tests: test_seeded_log_error_is_a_finding, test_known_warning_is_not, test_pass_scored_strict_and_letters_only, test_model_write_over_truth_is_a_finding
- Depends on: 1.2
- Size: M

Waits for the benchmark spec's scorers and per-step recorder (its steps 1 and 9).

#### Step 1.4 — Experience watchers (#8302)
- Behaviours: `usage.watch.experience`
- Tests: test_succeeded_with_no_output_is_a_finding, test_pass_label_differs_from_calling_model, test_unconfirmed_proposal_is_not_filed
- Depends on: 1.3
- Size: M

#### Step 1.5 — From finding to issue: reduce, key, file, confirm (#8302)
- Behaviours: `usage.findings.repro-or-not-filed`, `usage.findings.one-issue-per-key`, `usage.findings.fix-lands-with-the-repro`
- Tests: test_transcript_reduced_to_shortest_repro, test_unreproduced_finding_is_not_filed, test_open_key_is_counted_not_refiled, test_fixed_key_firing_again_reopens
- Depends on: 1.3
- Size: M

#### Step 1.6 — Budget, keys and the nightly part (#8302)
- Behaviours: `usage.budget.cap-per-run`, `usage.safety.public-pages-and-owner-keys`, `usage.run.nightly-and-history`
- Tests: test_night_stops_cloud_calls_at_the_cap, test_no_key_in_transcript_or_issue, test_nightly_usage_part_appends_history
- Depends on: 1.2
- Size: M

#### Step 1.7 — The report in the app (#8302)
- Behaviours: `usage.report.in-the-app`
- Tests: test_usage_report_lists_goals_watchers_and_findings, test_usage_report_window_states
- Depends on: 1.5, 1.6
- Size: M

Waits for the measure views of #8298.

#### Step 1.8 — Request choices in the search, and winners as defaults (#8302)
- Behaviours: `usage.search.request-choices`, `usage.search.winners-become-defaults`
- Tests: test_request_choices_are_experiment_dimensions, test_default_written_only_with_evidence_row, test_cheaper_choice_wins_within_the_band
- Depends on: 1.3
- Size: M

Waits for the model-quality loop's experiment record and gate, and for the cards of #8293.

#### Step 1.9 — Exercise passes as scenarios of the one harness (#8367)
- Behaviours: `usage.exercise.passes-are-scenarios`
- Tests: test_exercise_passes_are_scenarios (new)
- Depends on: 1.8
- Size: M
- Files: the usage harness scenario records, the import-audit, inheritance, readers, entities, three-routes and app-smoke pass scripts
- After: Step 1.8
- Done when: test_each_exercise_pass_runs_as_a_scenario, test_the_three_routes_pass_reports_through_the_one_harness

## Decisions

- 2026-12-21 owner (#8302): Testing happens inside Fichero: the CLI, MCP and the app's own AppleScript (open a node, take a screenshot) on scratch libraries. Every finding is an issue and a builder step with a test. (moved from the master plan of 2026-11-28, §0.5 (5), #8514)
- 2026-12-21 owner (#8302): Read-any-hand item: testing inside Fichero through the CLI, MCP and AppleScript on scratch libraries (the usage harness). Status: spec drafted (harness/usage-harness.md). (moved from the old roadmap data, §phase-3 read_any_hand, #8514)

## Open questions for the owner and the reviewers

1. What is the night's cloud cap, and is it one figure or one per provider?
2. Which model plays the users, and which confirms the experience findings? The two must differ.
3. Which hosted home for the Linux-capable parts, and may it hold a provider key?
4. May the harness file issues by itself, or does it write proposals that the manager files?
5. Is the newcomer given the user manual, or nothing, on its first session?

## See also (#8409)

The campaign queue that runs the language matrix over every test set is owned by `ui/research-operations.md`, "K. Campaigns"; this harness's goals and users are scenarios it runs, not a second queue.
