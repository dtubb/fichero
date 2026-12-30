# Fichero Builder

The builder is the program that writes, checks, reviews and lands Fichero's code with AI coding agents. A person or
a manager agent queues work; the builder starts worker sessions, checks what they commit, has a second model review
it, merges the green work and pushes it to the `integration` branch. Then it closes the issue.

It is plain Python 3.12 on the standard library and imports nothing from the product
(`tests/test_no_engine_import.py` holds that). New here? Read
[How Fichero Is Built](../docs/contributor_manual/how-fichero-is-built.md) first for the whole process; this page
is the builder itself.

## The loop

```text
queue -> lanes -> worker sessions -> checks -> review -> merge trains -> landed on integration -> issue closes
```

1. **Queue.** Work is a queue of *lanes*. A lane is an ordered list of *steps*, with one worker session and one
   git worktree. A step is a *brief*: a text file with the issue's text, where the code is and what "done" means.
2. **Lanes.** The loop ticks every lane. `[loop].lanes` and `[queue].workers` in `harness.toml` cap how many write
   at once, and `[loop].max_in_flight` caps the steps that are finished but not yet landed. Wave lanes are fed the
   next issue of the current milestone by the feeder (`waves.py`).
3. **Worker sessions.** A worker runs as a second, jailed macOS user with no GitHub credentials. Its prompt is
   assembled by `profiles.py` from `agents/` (common, role, stack, project). It writes a test, then the change,
   commits, and prints `DONE <sha>`. A policy hook refuses forbidden actions and says why.
4. **Checks.** The *ladder* runs on the commit range from a pinned copy of the rules: lint ratchets and guards,
   the step's tests red on the base and green on the head, and the build. Rungs run in check slots on the
   builder's Macs and on GitHub's hosted runners. A red result goes back to the worker as a fix brief.
5. **Review.** A separate model reads the diff against a checklist and answers READY or NOT READY. Fix rounds are
   capped (`[loop].max_rounds`); past the cap the step is set aside with an alert.
6. **Merge trains.** Green steps of one area (docs, app, other) are merged together and the whole suites run once
   on the merge. A lane may stack its next step on one that is waiting for a train (`[loop].stack_depth`); a stack
   lands together. A step that conflicts rides the next train.
7. **Landed.** A green train is pushed to `integration`. `landed` re-pins the rules, cleans up, closes the step's
   issues and marks the spec behaviours. It is the only closer of issues.

Anything that needs judgement (a changed pinned file, a weakened test, a review that cannot decide) becomes an
*alert* with a fixed set of answers. The manager answers it; the loop never guesses.

## Main commands

Run from this folder as `PYTHONPATH=. python -m fichero_builder <verb>` (`--help` on any verb). The ones you meet
first:

| Verb | What it does |
|---|---|
| `loop` | The continuous loop: ticks every lane, runs checks, reviews, trains and landings. Normally run by launchd (`launchd` writes the agents). |
| `queue` | With no action, prints the lanes and steps. `add` queues a brief on a lane; `pause`, `resume`, `stop`, `move`, `park`, `unpark`, `drop`, `send-back` manage them; `hold-trains` / `release-trains` hold landings. |
| `alert` | Answer one alert: `retry`, `park`, `ask-owner`, or `approve` / `send-back`. |
| `status` | The console on 127.0.0.1: lanes, alerts with their actions, events. `mcp` serves the same reads and controls as MCP tools. |
| `waves` | `plan --milestone <name>`: what would be handed out now, wave by wave. Read-only. |
| `steps`, `milestone` | File one issue per step of an approved spec; turn a milestone's issues into briefs. |
| `project-sync` | Keep the GitHub Project's fields (Order, Build order, Spec, Step, Wave, Status) in step with milestones, labels and the queue. |
| `check`, `review`, `land`, `landed` | The single stages of the chain, for one range by hand. `work` runs them as one process. |
| `try` | A worker's own request for a wider test or guard run on GitHub's runners. It never lands anything. |
| `metrics`, `health`, `throughput`, `rung-stats` | The numbers: landings and closes per hour, cost per landing by model tier, waits, rung times. |
| `rollback` | Pin the loop to the known-good builder commit when a change to the builder breaks the line. |
| `selftest` | The builder's self-tests and a dry pass over the live journal. |

Nothing pushes except the loop's own landing and `builder landed --push`.

## Configuration

All of it is one file, [`harness.toml`](../harness.toml) at the repository root. The main tables:

| Table | Sets |
|---|---|
| `[check]` | the ladder's rungs, guards, test directories and machines |
| `[jail]`, `[policy]` | the worker user, its work folder, what it may not read or run |
| `[land]` | the land branch, the pinned copy's folder, the public/private boundary patterns |
| `[ci]` | the share of GitHub's hosted runners the builder uses, and which rungs run there |
| `[loop]`, `[queue]` | lanes, workers, work in progress, stacking, fix rounds, which lanes run |
| `[train]` | merge trains: sizes, waits, per-area settings |
| `[models]`, `[review]` | the model for each role (writer, reviewer, helper, manager) |
| `[spend]` | per-session and per-day caps, prices, the context size at which a session hands off |
| `[auto_rule.*]` | alert classes the loop may answer by itself |

**Live and pinned copies.** Two copies of this file are read, and they can differ:

- The **pinned copy** is a snapshot of the landed tree (`pinned-<sha7>`, made by `landed`). Every check is judged
  by it, never by the worker's tree, so a worker cannot loosen its own checks.
- The **live copy** is the `harness.toml` of the checkout the loop runs from. The loop re-reads its `[loop]`,
  `[queue]` and `[train]` tables on every tick, so the manager can change a worker count or a train size without
  a restart.

A hot change to the live copy must also be landed in the repository, or the two drift. The comments in
`harness.toml` record who changed each value, when and why.

## Where state lives

The state directory is `$FICHERO_BUILDER_STATE`, else `$XDG_STATE_HOME/fichero-builder`, else
`~/.local/state/fichero-builder`.

- `journal.jsonl`: the append-only event log. Every queue move, check, review, alert, train and landing is a row.
  The measures are computed from it, never from a model's own report.
- `queue.json`: lanes, steps and each step's state (`queued`, `sent`, `done`, `checking`, `reviewing`, `train`,
  `landed`, `blocked`, `parked`). A restarted loop re-reads it and picks up where each step stopped.
- `harness.sqlite`: one SQLite database rebuilt from the journal (`store.py`). Moving the remaining state into it
  is in progress.
- `ladder-<lane>.json`, `loop.log` and the briefs under `manager/`.

Git is the other record: one branch per lane worktree, and each commit's trailer
(`Written-By: <model> using <harness> using Fichero Builder`) names what wrote it.

## Module map

About 150 modules in `fichero_builder/`. The ones to know:

| Module | Owns |
|---|---|
| `queue.py` | the conductor: lanes, steps, the tick, caps, holds |
| `waves.py`, `groom.py` | the wave planner and feeder; grooming one milestone ahead |
| `steps.py`, `milestone.py`, `brief_tool.py`, `project_sync.py` | spec steps as issues, issues as briefs, the GitHub Project's fields |
| `run.py`, `start_tool.py`, `session.py`, `watcher.py`, `budget.py` | one worker session: start, watch, nudge, hand off, spend |
| `profiles.py`, `models.py`, `adapters.py`, `mcp_servers.py` | the worker's prompt, the model per role, agent kinds, MCP servers |
| `jail.py`, `policy_hook.py` | the second user and the refused-actions hook |
| `check_tool.py`, `pinned_check.py`, `security_rung.py`, `perf_rung.py` | the ladder and its rungs |
| `try_run.py`, `ci.py`, `hosted_*.py` | runs on GitHub's hosted runners |
| `review.py`, `review_lenses.py` | the review step |
| `train.py`, `train_*.py`, `area_trains.py` | merge trains |
| `land_tool.py`, `landed.py`, `work.py` | the land gate, the push, the clean-up, the chain as one process |
| `journal.py`, `store.py`, `efficiency.py`, `throughput.py` | the journal, the database, the measures |
| `console.py`, `mcp_server.py` | the console and the builder's own MCP server |
| `nightly.py`, `release_run.py`, `build.py` | dev builds, the nightly, release stages |

`queue.py` and `check_tool.py` are too big and are being split; a file-size ratchet keeps them from growing.

## What reviewers hold the builder to

- A refusal is a `QUESTION:` line or a `REFUSED` row, never a traceback.
- No worker-chosen name reaches git as the owner (branches are `work-<name>`, `pinned-<sha7>`, `step-N.M`).
- Every `gh` call in a test goes to a fake; a real write to GitHub is never a test's.
- A reverted or weakened test goes red on the base; a pinned file (`conftest.py`, `ruff.toml`, `check_*.py`)
  needs a manager ruling.

## Running the tests

From this folder, one pytest at a time, each with its own `--basetemp` and a scratch `GIT_CONFIG_GLOBAL`:

```bash
PYTHONPATH=. GIT_CONFIG_GLOBAL=/path/scratch/gitconfig-none python -m pytest tests -q -p no:cacheprovider --basetemp=/path/scratch/bt-1
```

The tests never touch the real git config, the network or a real agent: fakes and `tmp_path` stand in. Some
older builder tests live in `fichero-server/tests/unit/workflows/`; run those from `fichero-server` with
`PYTHONPATH=src:../fichero-builder`. The builder's own changes go through the same ladder as everything else.

## Links

- [How Fichero Is Built](../docs/contributor_manual/how-fichero-is-built.md): the process around the builder.
- [A briefing for a peer](../docs/contributor_manual/fichero-builder-briefing.md): the design, and lessons learned.
- Specs, under `docs/contributor_manual/specs/harness/`: `building-fichero-locally.md` (the main one),
  `builder-throughput.md` (speed), `github-ci.md` (hosted runners), `agent-profiles.md` (worker prompts),
  `builder-console.md` (the console and the database).
- [`AGENTS.md`](../AGENTS.md): the manager's manual. Worker prompts: [`agents/`](agents/).
