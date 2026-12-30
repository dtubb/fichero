(AI generated. Not reviewed.)

# How Fichero Is Built

Fichero's code is written almost entirely by AI coding agents. A person (the owner) decides what the app should do
and tests the result. A manager agent keeps the plan and makes the day-to-day calls. A program called the builder
runs many small worker agents, checks their work and lands what is green.

This page describes that process as it works now. It is for a curious reader and for a new contributor.
[How Fichero Works](./how-fichero-works.md) describes the app itself. The builder's own guide is
[`fichero-builder/README.md`](../../fichero-builder/README.md), and the manager's manual is
[`AGENTS.md`](../../AGENTS.md).

The process changes often. Where a part is still done by a manager script and not yet by the builder's own code,
this page says so.

## The short version

```text
GitHub Project (milestones in Build order, one spec each, issues per spec step)
   -> the spec is reviewed          (spec gate)
   -> the milestone is groomed      (keep / fold / done / obsolete; waves; land order)
   -> wave lanes take issues        (one writer per lane; a feeder hands out the next issue)
   -> a worker writes a test, then the change, in small commits
   -> checks and one review         (the builder's Macs and GitHub's hosted runners)
   -> a merge train                 (green steps merge and are tested together)
   -> landed on `integration`       (the issue closes)
   -> done-check of the milestone   (audit, tests, review)
```

## The plan lives on GitHub

There is one plan: the public GitHub Project "Fichero 1.0". No plan file in the repository competes with it, and
`scripts/check_spec_milestones.py` refuses one.

- **Milestones in a numbered Build order.** Each milestone's description starts "Build order: N of M". The first
  ones are foundations: Builder, then code-organization, observable-data-layer, data-layer,
  libraries-and-registry, transport-http-uds, and so on. The builder's own milestone is first on purpose (see
  [Self-improvement](#self-improvement)).
- **One spec per milestone.** Specs live under `docs/contributor_manual/specs/`. A spec lists behaviours, one line
  each, tagged `[OK]`, `[PARTIAL]`, `[GAP]` or `[BROKEN]`, and a list of steps. The owner's rulings are recorded in
  the spec's Decisions section.
- **Issues per spec step.** A step in a spec is "Step N.M" with the files it touches, what it must come after, and
  the tests that show it is done. The builder files one issue per step, labelled `step:N.M` and `spec:<name>`
  (`fichero-builder/fichero_builder/steps.py`).
- **Project fields.** Each issue carries Spec, Step, Wave, Order, Build order and Status. Order sorts by
  milestone, then spec, then step. These fields are for people's views: the builder writes them
  (`fichero-builder/fichero_builder/project_sync.py`) and never reads them to schedule work.
- **Parent issues and blocked-by.** Each spec has one parent issue with its step issues attached as sub-issues in
  step order. A step's "After:" line becomes a GitHub blocked-by link.

`docs/contributor_manual/specs/milestones.txt` is a snapshot of the milestone order, generated from GitHub so the
guards can run offline. It is never edited by hand.

## The spec gate

A milestone is not built until its spec has been reviewed.

- If the milestone has no spec, one is written from the code first.
- **Before the build:** other frontier models (for example Codex and Antigravity) review the spec, each
  separately. The manager folds in what holds up. A deep engineering spec is approved by the manager after that
  review; anything a user would see goes to the owner.
- **After the build:** a done-check. An audit of each behaviour against the code, the tests the spec names, and
  one bug review of the finished work by another model. The audit also closes issues that are done, with evidence.

## Grooming a milestone

Before lanes are pointed at a milestone, the manager sweeps every open issue in it and gives it one verdict:

- **KEEP**: real work that is still owed.
- **FOLD**: a duplicate, or a small part of another issue. It is folded into that issue.
- **DONE**: already built. The verdict cites evidence from the code (a file, a test) and the issue is closed.
- **OBSOLETE**: no longer planned. The issue is closed as not planned and its spec step is deleted in the same
  move.

The sweep also sets:

- **Waves.** A wave is the open step issues of one spec that share the same first step number. Issues in one wave
  do not depend on each other and touch different files, so they can be written at the same time.
- **A land order**: which issues go first.
- **Flags for the owner.** A change a user would see, or one that puts stored data at risk, is held for the owner.

The builder helps with this. A `groom-<milestone>` step runs one milestone ahead of the build front. It matches
issues to spec steps, proposes duplicates and lists issues whose step the spec already marks done
(`fichero-builder/fichero_builder/groom.py`). It closes and edits nothing. The manager checks each proposal and
applies it.

## Waves and lanes

A lane is a queue of steps with one worker session and one git worktree. Wave lanes run in parallel, with one
writer each.

- **The feeder.** A feeder hands each hungry lane (one with nothing waiting) the next issue in land order.
- **Wave order.** Per spec, only the lowest wave with open issues is handed out. An issue with no step (a bug in
  landed code) may go at any time. An issue with an open blocker waits.
- **File affinity.** An issue that names a file another lane is editing waits for that lane. A lane prefers an
  issue that names files it already holds, then one from its own spec, then the next in order.
- **Bundling.** Small issues of one area may share a step, up to three, so they are checked and landed together.
  An issue with data risk never rides in a bundle.
- **Fall-through.** When a milestone has nothing a lane can safely take (a gate issue holds it, or every free
  issue names a held file), the lane takes work from the next groomed milestone in Build order.

The wave planner and the basic feed are in the builder (`fichero-builder/fichero_builder/waves.py`;
`python -m fichero_builder waves plan --milestone <name>` shows what it would hand out, and changes nothing).
Bundling, the land-order priority and the fall-through are done today by a manager script that sits beside the
builder. Moving them into the builder is part of the Builder milestone.

## Workers

A worker is one agent session that does one step.

- **Cheap models first.** A Sonnet-class model writes. A step that fails moves up to a stronger model. The
  frontier models review, they do not write. The model for each role is set in `harness.toml` under `[models]`.
- **Tests first.** The worker writes the test from the words of the issue, sees it fail, then makes the smallest
  change that turns it green.
- **Small commits that cite the issue**, for example `fix(waves): ... (#8653)`.
- **Never weaken or delete a test, and never raise a baseline.** A worker that thinks a test or a check is wrong
  stops and says `WAITING:`. It does not edit the check.
- **Jailed sessions.** Workers run as a second user on the builder machine. They have no GitHub access and cannot
  read the owner's files. The brief carries the issue text and says where the code is.
- **Narrow test runs.** A worker runs only the test files it touches. The check slots and the trains run the
  whole suites. A worker can ask for a wider run on GitHub's runners with `builder try`.

Workers do not read `AGENTS.md`. Their prompt is assembled from the files under `fichero-builder/agents/` by
`fichero-builder/fichero_builder/profiles.py`.

## Checks and review

When a worker says `DONE <sha>`, the builder checks the commits. The worker's own word is never the verdict.

- **Where checks run.** In check slots on the builder's Macs, and on GitHub's hosted runners. Python tests and
  guards run on Linux (`.github/workflows/python-check.yml`, `.github/workflows/guards.yml`). The Swift build
  and tests run on macOS (`.github/workflows/swift.yml`), with the build products cached so a warm build is
  incremental. The repository is public, so the standard hosted runners cost nothing; the paid larger runners
  are never used.
- **What is checked.** Lint ratchets and the `scripts/check_*.py` guards, the step's tests (red on the base,
  green on the head), and the build.
- **A model review.** A second model reads the whole diff and answers READY or NOT READY with reasons. The
  review is one round: its findings go back to the worker as one fix brief, and the fixed work is checked again.
  After a set number of fix rounds (`[loop].max_rounds`) the step is set aside with an alert.
- **Pinned guard files.** The checks run from a pinned copy of the rules, never from the worker's tree. A change
  to a check script, a test baseline or a test fixture file such as `conftest.py` needs a ruling from the manager.
- **Security scan.** Secret, dependency and static scanners (gitleaks, osv-scanner, bandit, semgrep) run on the
  work, and a boundary check refuses private paths and tokens before anything is pushed.

## Merge trains

Green steps do not land one by one. They wait for a train.

- **A train** merges the waiting green steps of one area (docs, app, other) and runs the whole suites once on
  the merge. If it is green, every step on it lands on `integration` together.
- **Stacks.** A lane does not wait for its step to land. It writes step b on top of step a while a waits for its
  train, up to `[loop].stack_depth` deep (three in the live configuration). A stack a > b > c lands together.
- **Conflicts.** A step that conflicts with the train is left out and rides the next one.
- **Base reds.** A test that is already red on the base is filed as an issue at once and does not fail the
  train. Only a new red does.

When a step lands, the builder closes its issue and marks the spec behaviour.

## The manager

The manager is a Claude session, not a person. It:

- rules on alerts (a changed pinned file, a weakened test, a review that cannot decide);
- feeds the lanes and grooms the next milestone;
- tunes the number of workers to the machine's load;
- keeps the plan on GitHub current.

It asks the owner only about four things: changes a user would see, risk to stored data, releases, and spending.

## Metrics

The process is judged by numbers from the builder's journal and from GitHub, never from a model's own report
(`python -m fichero_builder metrics`):

- landings per hour and issues closed per hour;
- the open issue count and its net change;
- cost per landed step, by model tier (small or frontier);
- the first-time-ready rate (steps whose first check and review passed);
- waits that needed a ruling;
- the time from queued to landed.

A daily spend cap (`[spend].day_usd` in `harness.toml`) stops new sessions when it is reached.

## Self-improvement

The builder's own milestone is first in the Build order, so its speed fixes pay for everything after it. The
current ones:

- use every check slot;
- more reviews at once;
- stacking (above);
- a cheaper reviewer on low-risk paths, the full reviewer on the risky ones; nothing goes unreviewed;
- light worker sessions that start with less context;
- splitting the builder's biggest files (`fichero-builder/fichero_builder/queue.py` and
  `fichero-builder/fichero_builder/check_tool.py`), held by a file-size ratchet
  (`scripts/check_python_file_size_ratchet.py`) and lint ratchets so they do not grow back.

A change to the builder is judged by its measure in the week before and the week after. The spec is
`docs/contributor_manual/specs/harness/builder-throughput.md`.

## Releases

- **Nightly internal builds** are planned and switched on once the release path is ready. Until then they stay
  off.
- **Public releases** are made by hand, with the owner's go. See
  [the release lane](./release/release-lane.md).

## Where to read next

- [`fichero-builder/README.md`](../../fichero-builder/README.md): the builder's commands, config and state.
- [`AGENTS.md`](../../AGENTS.md): the manager's manual and the hard rules.
- [Fichero Builder: a briefing for a peer](./fichero-builder-briefing.md): the builder's design and lessons.
- `docs/contributor_manual/specs/harness/building-fichero-locally.md`: the builder's main spec.
