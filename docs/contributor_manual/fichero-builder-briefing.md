# Fichero Builder: a briefing for a peer

Paths are relative to the repo root. The live code is `fichero-builder/fichero_builder/` on `origin/integration`. The specs are in `docs/contributor_manual/specs/harness/`, mainly `dev-workflows.md`, `builder-console.md` and `agent-profiles.md`. **Read the specs first: every module docstring cites the spec line it implements.**

## 1. Purpose

Fichero Builder is the development harness that writes, checks, reviews and lands Fichero's code with coding agents and as little human typing as possible. It is plain Python on the standard library (`fichero_builder/__init__.py`), and imports nothing from the product.

- **Who triggers it:**
  - a launchd agent runs `python -m fichero_builder loop` forever;
  - a human manager, or a manager agent, adds work with `builder queue add`;
  - the owner acts through the console's buttons.
- **What goes in:** a *brief* per step. The brief is a text file: usually an issue body, plus where the code is and what "done" means. The work is grouped into *lanes*, roughly one milestone or theme each.
- **What comes out:** commits that passed every check and a review, pushed to the `integration` branch. Each push writes a journal row. It also produces nightly dev builds and releases (`nightly.py`, `release_run.py`, `build.py`) and alerts to a human when something needs judgement.

## 2. Architecture

The CLI entry point is `fichero_builder/__main__.py`, with about 40 subcommands: `loop`, `queue`, `check`, `review`, `land`, `landed`, `alert`, `status` and others. The main modules:

| Module | Role |
|---|---|
| `queue.py` | The conductor. Lanes, steps and a cursor per lane, stored in `queue.json`. Each 30-second tick advances every lane: start a worker, watch it, run the check, review, land, then move on. Holds the worker cap, lane allow-list, pause and hold flags, disk and night holds, and the daily and nightly jobs. |
| `run.py`, `start_tool.py`, `session.py`, `watcher.py` | Start one worker session (in tmux), read its session file to see what it says (DONE, WAITING, a question, spend), and decide whether to hand off, park or alert. |
| `pi_rpc.py`, `adapters.py`, `models.py`, `mcp_servers.py` | Agent kinds behind one adapter interface: Claude Code, and Pi (`pi --mode rpc`). `models.py` picks a provider and model per role from `harness.toml [models]`. `mcp_servers.py` lists the MCP servers each role gets. |
| `brief_tool.py`, `milestone.py`, `steps.py` | Turn issues, milestones and an approved spec's build order into briefs and queued steps. |
| `check_tool.py` | The check ladder: a sequence of rungs, each plain argv commands with a working directory and a timeout, returning typed results. The rungs are ready (lint ratchet, guards), unit tests, red-on-base, build (remote, on another Mac), perf and security. |
| `review.py`, `review_lenses.py` | The review step: a separate model reads the diff against a checklist plus named lenses (performance, security), and answers READY or NOT READY with reasons. |
| `land_tool.py`, `landed.py`, `work.py` | The land gate (below), then the push, the re-pin of check files, and clean-up. |
| `jail.py`, `policy_hook.py`, `agents/adapters/pi/policy.ts` | The wall: workers run as a second macOS user with no GitHub credentials, and a policy hook refuses forbidden actions with a reason. `agents/adapters/pi/policy.ts` is the same policy as a Pi extension. |
| `journal.py` | The append-only JSONL journal. |
| `console.py`, `console.html` | The owner's web console on 127.0.0.1: status, live events, milestones, release, downloads, and allow-listed actions. |
| `autofix.py`, `triage.py`, `issue_reconcile.py`, `order.py` | Housekeeping: mechanical fixes, GitHub label and milestone hygiene, issue-versus-spec reconciliation, the owner's build order as a commit. |
| `perf_*.py`, `security_rung.py`, `measure.py` | Quality rungs and the performance sweep. |

The configuration is one file, `harness.toml` at the checkout root. It sets the check rungs, models per role, the queue and loop settings, policy rules and machines.

## 3. The workflow model

It is a **queue of lanes and steps**, not a DAG and not free-roaming agents. Each step goes through a fixed chain (`work.py` describes the chain):

1. **Queued:** a step is a brief file plus a lane. `queue add`, then `queue move` to order it.
2. **Run:** the lane's worker gets a fresh session in its own git worktree. It writes code and tests, commits, and reports `DONE <sha>`.
3. **Check:** the ladder runs on the commit range (`check_tool.py`). Heavy rungs run on remote Macs over SSH under a lock. A red result sends the worker a *fix brief* built from the failing rung's output.
4. **Review:** a separate model call; NOT READY sends another fix round. Rounds are capped, after which the step raises an alert.
5. **Land:** the gate re-checks that the verdict is keyed on the exact diff hashes and that integration is an ancestor, then pushes. If integration moved, the step rebases and re-checks. A *keep-green* rule skips the re-check when the base delta can't affect the batch.
6. **Next:** the cursor moves on, and `landed` writes a row.

**Resume:** the queue and journal are the truth. A restarted loop re-reads `queue.json`, and each step's state (`queued`, `sent`, `done`, `checking`, `blocked`, `landed`, `parked`) says where to pick up. A session that outlives the loop needs `queue stop` then `alert retry`; that is a known rough edge. Interrupted steps are re-sent, never silently dropped.

## 4. Human in the loop

- **Alerts:** anything that needs judgement becomes an alert row with a fixed set of actions: `approve`, `retry`, `send-back --text`, `park`, `dismiss`, `ask-owner`. Examples:
  - a pinned check file was changed;
  - a test was weakened or deleted;
  - a session the loop can't watch;
  - a review that can't decide.
  
  A human, or the manager agent, answers each one with `builder alert <id> <action>`.
- **The manager role:** in practice an agent session (a "manager") watches every 15 minutes, answers alerts, queues the next steps and texts the owner. The owner rules on scope, priority and UX, and tests builds.
- **Failures are reported, not worked around:** workers may not edit check files, weaken tests or add lint waivers; the guards catch it and raise an alert. A missing tool on a check machine is a builder bug, filed as an issue, never a worker task.

## 5. Tools and integrations

- **Agents:** the Claude Code CLI (stream-json sessions in tmux) and Pi over RPC. The model per role is set in config: big models for review and management, cheaper ones for coding, Haiku for mechanical work.
- **MCP servers:** `jcodemunch` (code navigation) and `jdocmunch` (docs) for every worker, then the role's extras (`mcp_servers.py`).
- **Machines:** SSH to other Macs for builds, tests and perf (`[check] build_remote`, `machines`), each with a free-disk floor and a heavy-work lock. HPC clusters are product work, not the builder's.
- **Other tools:**
  - git (worktrees per lane, a pinned copy of the check files);
  - GitHub through `gh`, held by the manager only, since workers have none;
  - xcodebuild, notarytool and Sparkle for releases;
  - Netlify for the site;
  - macOS Messages, through osascript, for texts.

## 6. State and traceability

The state directory is `~/.local/state/fichero-builder/`:

- `journal.jsonl`: every event: queue moves, checks, alerts, landings and console actions.
- `queue.json`: lanes and steps.
- `ladder-<lane>.json`: the last check's rung-by-rung output.
- `loop.log`.

Each worker leaves its own run log and session file. Git is the other record: one lane branch per worktree, and commit trailers (`Written-By: <model> using <harness> using Fichero Builder`, `Spec-change: …`).

**To inspect a run afterwards:**
- grep the journal by lane and step;
- read the ladder file;
- `git log` the landed sha;
- the console's `/api/status` and `/api/events` show the same data live.

## 7. Tests

`fichero-builder/tests/` has about 70 files, one per module or behaviour: queue ticks with fake processes, check rungs, the land gate, review parsing, the console's HTTP routes, the policy hook, the journal, milestones and triage. They never touch the real git config, the network or a real agent; fakes and `tmp_path` stand in. Run them with:

`cd fichero-builder && PYTHONPATH=. python -m pytest tests -q`

The builder also checks itself: its own changes go through the same ladder.

## 8. What to reuse for a Tinderbox → Markdown → Pandoc/Mellel → publication pipeline

**General, reuse as is or nearly:**
- `journal.py`: append-only rows, locks.
- `queue.py`'s model of lanes, steps and cursor, plus alerts with fixed actions, pause, park, hold and resume. Strip the git and land parts.
- `check_tool.py`'s rung idea: argv commands with timeouts and typed results. For writing, the rungs become:
  - the Markdown lint;
  - citation resolution (Pandoc with citeproc);
  - the cross-reference check;
  - the build of each output (HTML, PDF, DOCX or Mellel);
  - word and figure limits per venue;
  - link checks.
- The review step with lenses: a separate model reads the diff against a checklist, for style, claims needing citations, house rules or a journal's author guidelines.
- `console.py`: a stdlib status page with allow-listed actions and an SSE event tail.
- `jail.py` and `policy_hook.py`, if agents edit files unsupervised.
- `models.py` and `adapters.py`: the model per role, and agent kinds behind one interface.
- Briefs as files, and DONE/WAITING reporting through session files (`session.py`, `watcher.py`).

**Fichero-specific, leave behind:**
- the Xcode, Swift and remote-build rungs;
- perf and security sweeps;
- nightly DMG and TestFlight releases (`nightly.py`, `release_run.py`, `build.py`);
- engine pins (`landed.py`'s pinned check copy);
- issue reconcile against Fichero's spec tags;
- milestone and step generation tied to Fichero's spec format (`milestone.py`, `steps.py`).

**For writing,** "land" is "accept into the manuscript branch", and "release" is "publish to a venue": a docs site deploy, a press PDF, or a journal submission package. Keep a human approve gate before any external submission. Treat Tinderbox as the source of truth, the way issues and specs are here, with an export step per note or container.

## 9. Lessons learned

- **One live config.** The loop reads `builder-live/harness.toml` while the checks read the pinned integration copy, and two copies of one config drift. Keep one config with one reader, re-read on every tick.
- **Sessions must survive a loop restart.** A restart orphans live sessions, and the manager must stop and retry each one by hand. Make session adoption a first-class step from day one.
- **Re-checks cost most.** About 40% of check time went to re-checking after the base moved. Build keep-green (skip re-checks when the delta can't affect the batch) early.
- **Guards that contradict each other deadlock.** For example, one rule demanded a trailer that another refused. Test the guards against each other, not only one at a time.
- **A new rule must not fail old work.** A new "measured nothing = red" rule turned every check red at once. Ship new rungs report-only, and prove they can measure on every check machine first.
- **Hand files to workers, not paths.** Workers run as another user and can't read the manager's files. Embed what they need in the brief.
- **Fewer, steadier lanes.** Many lanes on the same files keep re-checking each other. Split by area, cap the writing lanes, and let finished steps queue for checks.
- **Make every human action a verb.** Anything done by hand twice became a command (`landed`, `build`, `verify-all`). Start that way.
