# Compute — The model-quality loop: agents propose, the engine runs, the bench decides — Technical Spec (#8125)

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps the unattended search: the experiment record, the ratchet, the hidden sets, the leaderboard and the findings train.

> Milestone: model-quality-loop
> Manual: TBD — part of "Making your own model": how Fichero's defaults for a language and a step were chosen, where
> the scores on a model's card come from, and what an experiment run may and may not send off the Mac.
>
> **Status: DRAFT.** Written 2026-12-19 from the owner's words of that day: "yes, the builder pattern applied to model
> quality, both locally and remotely. We have HF Jobs. But how to orchestrate?" Every behaviour below is design, tagged
> **[GAP]** with #8125. The answer to "how to orchestrate" is section 4; it is a proposal until the owner approves it,
> and the choices that are the owner's are the open questions at the end.

## Intent

The master plan's ruling is that every step that runs a model gets its own specialised small local model, worked
through systematically (section 0.2; the order is 4.7.1's). Done by hand, that is 21 steps times every language and
script, each needing someone to think of a model, a prompt or a training run, start it, score it and compare it. This
spec makes that search a loop that runs without a person in it, the way the builder runs code steps: agents propose
experiments, an orchestrator runs them where they fit, the bench scores them, and a result is kept only when it is
measurably better and makes nothing else worse.

This spec builds on the specs below and repeats none of them. Where one of them already says how something is done,
this spec names it and adds only what an unattended search needs.

| What | Owned by | What this spec does with it |
|---|---|---|
| The loop for one step in one project: teach, correct, train, evaluate, run anywhere, publish; the one gate; the evaluation job; the bake-off | `compute/distillation.md` (`distill.*`) | an experiment is one pass through those stages, started by an agent, not a person |
| The step contract: output unit, ground truth, held-out unit, error measure | `compute/correct-measure-distil.md` | a step with no computed measure cannot have experiments; the lane says which piece it lacks |
| The scorers and the A/B table | `compute/training-and-evaluation.md` (`training.*`) | the only scorers an experiment is judged by |
| The training job, the one trainer in three places, where a trained model lives, its card, publishing | `compute/jobs-and-fine-tuning.md` (`compute.tune.*`, `compute.model.*`, `compute.publish.*`) | a Fine-tune or Distil experiment is that job; a kept model's card gains the fields of section 5 |
| Places: this Mac, Hugging Face Jobs, a cluster | `compute/remote-compute.md`, `compute/targets-and-connection.md`, `compute/hpc-runner-acenet.md` | the places an experiment is routed to |
| The model and the place as a pair; the one egress gate | `ai/where-models-run.md` (`ai.where.*`) | routing asks the same gate; the loop's rule is stricter (section 3) |
| Cloud permission and the spending caps | `ai/cloud-permission-and-spend.md` (`ai.cloud.*`) | an experiment's cost is booked the same way and held to those caps as well as its own |
| The coverage matrix of language × step, the tiers, the language profile, the knowledge bench | `knowledge/kg-all-languages.md` (`kg.lang.*`) | the leaderboard is that matrix with every measured candidate in a cell, not only the best |
| Finding candidate models online | `source/models-chains-and-projects.md` (the finder, `recipes/discovery.py`) | what the proposing agent searches with |
| One job model and Activity | `ui/activity-pane.md` | an experiment is a job row like any other |
| The builder's queue, lanes, caps, model roles and merge train | `harness/dev-workflows.md`, `harness/building-fichero-locally.md` (`local.train.*`), `harness/builder-throughput.md` | the orchestration patterns, and the code named in section 4 |
| The order of steps | the master plan, section 4.7.1 | the order lanes are opened in |

What this spec owns: the experiment record, the two agent roles, the ratchet, the hidden sets' custody, routing an
unattended run by size, cost and privacy, the experiment queue with its budgets and alerts, the leaderboard, and the
findings train that turns kept results into a default.

## 1. The experiment

An **experiment** is one attempt to do one step better for one language and script. It is a record with three parts.

**The cell.** The step (a job id from `recipes/jobs.py`, one of the 21 of the master plan's 4.7.1), the language (the
tag the language profile uses, with a historical variant as its own language) and the script (ISO 15924). A step that
does not depend on language (Find Regions, Find Lines) has the script alone.

**The configuration.** One of three kinds:

| Kind | What it holds |
|---|---|
| Configuration | the model (its id and the exact revision: a Hub commit, a file hash for a local file), the prompt (its text), the settings (temperature, decoding, batch, any runtime option that changes output), the pre-processing and post-processing, each by the id of an existing engine function and its arguments |
| Fine-tune | the base model and revision, the trainer, its settings and seed, and the training data: people's corrections, named by set and content hash |
| Distil | as Fine-tune, plus the teacher (model, revision, prompt, settings) and the teacher's labelled set by content hash |

Fine-tune and Distil are different, as the master plan's 0.2 (direction 2) says: Fine-tune learns from a person's
edits, Distil from a stronger model's output. The record never blurs them.

**The run.** The place it ran, the engine version, the dataset names and versions it was scored on, the seed, the
start and end, the cost booked, the scores on the development split, the verdict, and the two agents that proposed
and reviewed it (model and revision each).

A configuration has a **hash** over its canonical form. Two experiments with one hash on one cell are the same
experiment: the second is refused before it runs, with the first one's result.

Every run is appended to the experiment log whether it was kept, not kept, failed or stopped at a cap, and a log line
is never rewritten. The log is what the proposing agent reads so that it does not propose a thing twice, and what a
person reads to see what was tried.

**Nothing new is run by an experiment.** A Configuration experiment is the evaluation job
(`fichero-server/src/fichero_server/training/evaluation.py`, `distill.eval.job`) with the scorer of the step. A
Fine-tune or Distil experiment is the training job (`fichero-server/src/fichero_server/training/job.py`, the one
trainer of `one_trainer.py`) followed by that evaluation. The experiment job is the row that holds the record and
starts those; it adds no second way to train or score.

## 2. The ratchet, and the hidden sets

Each cell's data is in three splits, drawn once and never redrawn:

| Split | Who sees it | Used for |
|---|---|---|
| Train | the trainers; the agents may see items when the data is public | training and distilling |
| Development | the agents see the scores and, for public data, the items and the error table | deciding whether an experiment is worth a hidden scoring; what the agents learn from |
| Hidden | the orchestrator alone | the verdict |

For a public dataset the splits are the dataset's own where it publishes them (its test split is the hidden one);
otherwise a hash of a salt and the item id, the way `training/held_out.py` draws a project's held-out pages. For a
library, the hidden split is the held-out share that `compute/correct-measure-distil.md` already defines; this spec
draws nothing new there.

**The rule.** An experiment's result is **kept** only when both hold:

1. On the hidden split of its own cell it is better than the cell's current best by more than the noise band: the
   one rule of the gate (`fichero-server/src/fichero_server/training/gate.py`, `distill.gate.one-rule`), which today
   compares character error rates and is to compare any step's measure. `too close` is not kept. `not measured` is
   not kept.
2. No other cell gets worse. Every other cell whose answer would change if this result became the default (every
   language and script the same model, prompt or setting would serve) is scored on its own hidden split, and a
   single `worse` there means not kept, with that cell named. A cell whose answer would not change is not run again
   and is recorded as unchanged.

A cell's best therefore only rises. That is the ratchet: the same idea as the shrink-only baselines of the
repository's guards, applied to scores.

**Custody of the hidden split.** The agents are given no hidden item, no hidden score and no per-item result. From a
hidden scoring they learn one word (kept, or not kept) and, when not kept for rule 2, the cell that got worse. The
hidden split is scored only for an experiment that already beat the cell's best on the development split, and the
number of hidden scorings a cell has had is counted and shown on the leaderboard: a cell scored many times has a
hidden set that has leaked a little with each verdict, and the count is how a person sees that
(`ponytail:` a fresh hidden draw when the count passes a limit is the upgrade; open question 4).

A kept result changes nothing a person uses by itself. It becomes a **finding**, and waits for the findings train
(section 4).

## 3. Where runs go

The places are the ones the engine already has: this Mac and the person's other Macs (MLX, Kraken, spaCy and YOLO,
through `training/local.py`, `yolo_local.py`, `spacy_names_local.py` and the MLX runtime), Hugging Face Jobs
(`training/hf_jobs.py`, target `huggingface-jobs`), and a cluster through remote compute
(`compute/targets-and-connection.md`). The one trainer returns the same files from each
(`compute.tune.one-trainer-three-places`), so a result does not depend on where it ran.

A run is routed by three facts of its record, in this order:

1. **Privacy.** Every dataset an experiment reads has a class: `public` (a named public dataset whose licence
   allows it, as the knowledge bench's datasets are) or `library` (anything that came from a person's library: text,
   pictures, corrections, check sets, a teacher's labels of them). An experiment that reads any `library` data runs on
   local places only, and is refused before a byte is sent if it names a remote place. Public data may go remote.
2. **Size.** The memory the model needs against what the Mac has (the one number per model of
   `ai/where-models-run.md`, 2.5), and the estimated time against the experiment's time cap. What fits runs locally.
3. **Cost.** Among the places that remain, the cheapest by estimate; a remote run's estimated cost is checked against
   the caps of section 4 before it starts.

The record names the place and the reason in words ("Hugging Face Jobs: needs 24 GB, this Mac has 16").

**Stricter than a training started by hand.** A person may send their own training set to a private bucket of their
own account, through the egress gate, because they chose to and saw what was sent
(`compute.tune.training-data-goes-only-to-a-private-dataset`). The loop may not: no person looks at each of its
sends, so for the loop `library` data does not leave the Mac at all. The same holds for the agents: a proposing or
reviewing model that is not local is given no library text, only scores, counts by kind of error, and
configurations. Nothing in this section changes the egress gate; the loop asks it and adds a refusal of its own
before it.

## 4. Orchestration

**The owner's question was how to orchestrate. The proposal: the builder's patterns, run inside the engine's job
model.** An experiment is an engine job with an Activity row, not a git step: it makes no branch, no worktree and no
commit, and it is paused, stopped and resumed the way any job is. What is borrowed from the builder is the shape of
its queue and its rules, and the code that does not depend on git.

| Builder pattern | Where it lives today | In the loop |
|---|---|---|
| A queue of lanes, each fed one step at a time, with no manager in the loop | `fichero-builder/fichero_builder/queue.py` | a lane per step (the 21 of 4.7.1, opened in its order); within a lane one experiment at a time per place; lanes side by side as places allow |
| A step's states (queued, sent, done, checking, landed) | `queue.py` | an experiment's states: proposed, reviewed, queued, running, scored, then kept, not kept, failed or over budget. They are the job row's states and its reason in words, not a second state machine |
| One model per role, from a rules file; a missing role is a question, never a fallback | `fichero-builder/fichero_builder/models.py`, `harness.toml` `[models]` | two roles, `experiment-proposer` and `experiment-reviewer`; they must name different models |
| A builder writes, a reviewer reads the whole diff | the builder's ladder | one model proposes an experiment; a second reviews it and approves, refuses with a reason, or proposes an alternative |
| Checks by code before any model is asked | the guards and the ladder's cheap rungs | the validator: schema, duplicate hash, licence, route, cost estimate |
| Caps per session and per day, enforced by the watcher; over the cap, lanes park | `harness.toml` `[spend]` | a budget per experiment and per day (below) |
| Free memory before a job, one heavy job at a time | `fichero-builder/fichero_builder/budget.py`; the engine's local ML lane (`execution/jobs.py`, `execution/models_held.py`) | the engine's lanes hold this; the loop adds nothing |
| An append-only journal with intent and done around every side effect | `fichero-builder/fichero_builder/journal.py` | the experiment log, written the same way |
| Alerts a manager reads and answers | the watcher's alerts | Activity rows that need a person (below) |
| The merge train: the expensive checks once for many steps; a red one is found and sent back, the rest land | `fichero-builder/fichero_builder/train.py` (`local.train.*`) | the findings train (below) |
| Red on the base, green on the head | the ladder | worse than the best on the development split never reaches the hidden split |

**Shared code, and new code.**

- *Shared as it is:* the engine's job table, lanes, pause and stop (`execution/jobs.py`); the evaluation job and the
  scorers (`training/evaluation.py`, `knowledge/names_scorer.py`, `knowledge/statements_scorer.py`); the gate
  (`training/gate.py`); the training job and the one trainer; Hugging Face Jobs (`training/hf_jobs.py`); the finder
  (`recipes/discovery.py`); the licence list (`OPEN_LICENCES` in `recipes/cards.py`); the egress gate; cost booking
  (`recipes/booked_cost.py`, `recipes/cloud_cap.py`).
- *Shared from the builder:* the role table (`models.py`) and the journal (`journal.py`), both of which import nothing
  from the engine. The proposer and the reviewer are builder sessions started by role, reaching the engine through
  its MCP server, never through a shell on the library.
- *Extended:* the gate, from character error rate to any step's measure; the coverage matrix of
  `knowledge/kg-all-languages.md`, from one score in a cell to every measured candidate; a model's card, with the
  fields of section 5.
- *New:* the experiment record and its hash; the validator; the experiment job kind; the ratchet's second rule and
  the hidden splits' custody; routing by data class; the two budgets; the findings train.

The queue is the one thing not shared outright: `queue.py` moves git heads through a ladder, and an experiment has
no head. The loop's queue is the engine's job queue (`register_queue` in `execution/jobs.py`) with a lane per step;
it follows `queue.py`'s rules and reuses none of its git code (open question 1 asks whether the orchestrator's
outer loop should be a `builder` command or an engine job of its own).

**Budgets.** Two, both set by a person and both in dollars and in hours:

- *Per experiment:* a cap on its wall time and on its cost, fixed in the record before it starts. At the cap it is
  stopped, its state is `over budget`, and what it spent is logged. An experiment whose estimate is over the cap is
  refused by the validator and never starts.
- *Per day:* a cap on what the loop spends remotely and on the hours it holds a local place. At the cap nothing new
  is proposed or started, running experiments finish under their own caps, and the lanes say "today's budget is
  used; resumes tomorrow". The loop's spending also counts against the person's own caps
  (`ai.cloud.daily-cap`, `ai.cloud.monthly-cap-in-settings`); the lower cap wins.

**Alerts.** Each is one Activity row that needs a person, raised once and not repeated while it is open: a daily cap
reached; three experiments in a row failed in one lane; a place that cannot be reached; a refusal by a guardrail
(a route that would send library data out, a hidden item asked for); a findings train waiting to land.

**The findings train.** Kept results are checked one at a time, each against the best of its day. Two findings for
one step can each be better and be worse together (two languages' specialists behind one router; a prompt and a
post-processing change). So findings wait, as the builder's green steps wait for the merge train, and the train:

1. takes the findings waiting for one step;
2. builds the candidate default table for that step with all of them applied (the table of language × step → model
   and configuration of `knowledge/kg-all-languages.md`, section 5);
3. scores that candidate once on the hidden split of every cell it changes, and once on each cell rule 2 names;
4. if no cell is worse, lands the whole table as one change; if one is, finds the finding that causes it (the
   builder's bisect, `local.train.bisect-with-budget`), sends that one back as not kept with the reason, and lands
   the rest.

**What "lands" means** depends on whose default it is:

- *In a library:* the new default is offered, with its score beside the one it replaces, through the same Use This
  and Undo as any trained model (`distill.offered-not-default`). It is never switched silently.
- *In what Fichero ships:* the seed defaults (`recipes/seed/defaults-by-answers.yaml` and the model table) change
  only through a builder step: a commit that edits the seed file and names the experiments, through the builder's
  ladder and reviewer like any other step. This is the one place the loop meets git.

## 5. Outputs

**The leaderboard.** One row per step, language and script: the current best with its configuration, its score on
the hidden split with the dataset and its version, the number of items the score rests on, the date, the number of
hidden scorings the cell has had, and below it the other measured candidates in order. It is the coverage matrix of
`knowledge/kg-all-languages.md` (section 4) read with every candidate, widened from the five knowledge steps to
every step with a computed measure; that spec keeps the tiers and the floors. A step with no computed measure has a
row that says which piece it lacks ("no measure: #5545"), never an empty one. It is shown where that matrix is shown,
in the Models and Cluster window.

**Defaults from measured scores.** For each language and script a library holds (from the language cascade), each
step's default is the leaderboard's best for that cell. A cell with no measurement keeps the multilingual base
(`kg.lang.base-for-every-language`) and says "not measured"; a default is never chosen from a neighbouring
language's score.

**A card for every kept model.** A kept Fine-tune or Distil result is a model, and lands with a card as any trained
model does (`compute.tune.model-comes-back-as-a-card`, `distill.train.card-names-teacher`). The card gains: the
experiment's id and full record; the hidden-split score for its cell and for each cell checked under rule 2, with
dataset and version; the class of every dataset it was trained on (`public` or `library`); its licence, the
strictest of its parts (`distill.licence.inherits-strictest`). A kept Configuration result makes no new model; it is
written as an evaluation on the card of the model it configures (`distill.eval.stored-on-the-model-node`). A model
trained on `library` data is not offered for publishing by the loop; publishing stays a person's act
(`compute.publish.*`).

## 6. Guardrails

Each is a behaviour below with a test that plants the thing forbidden and checks it is refused.

| Guardrail | Where it is enforced |
|---|---|
| The agents never see the hidden split | the orchestrator builds every agent's context; hidden items and scores are not readable through the MCP tools the agent roles are given |
| No cell gets worse | rule 2 of the ratchet, and again on the findings train |
| Cost caps | the validator before a run, the experiment's own cap during it, the day's cap across all |
| No library text outside the person's Mac | routing by data class; non-local agents get no library text |
| Only open licences | the validator, with `OPEN_LICENCES`; a model outside it may be measured as a reference and is never kept |
| Nothing a person uses changes silently | a kept result is a finding; a default lands only by the findings train's offer or a builder step |

## What the person sees

- **Where it opens.** The leaderboard is a table in the Models and Cluster window, beside the Languages table. The
  loop's lanes, running experiments and alerts are Activity rows under one group, "Model experiments".
- **Empty.** Before any experiment: "No experiments yet." with the one line saying what starts them. A step with no
  measure shows its row and the missing piece.
- **Loading.** A running experiment's row says its cell, its kind, its place and its progress in words
  ("Entities, Latin: fine-tuning on this Mac, epoch 3 of 10"); the cell's earlier best stays on the leaderboard
  until a new one lands.
- **Error.** A failed experiment keeps its row with the error in words and its record; it is not retried by itself
  (a retry is a new proposal the reviewer sees). A failure never lowers or removes a cell's best.
- **Acceptance.** With the knowledge bench present and a day's budget set, starting the loop on Entities for Spanish
  leaves, by the end of the day: a log line for every experiment tried, each replayable from its record; a
  leaderboard row for Entities, Spanish whose best is at least the score it started with; and, if anything was kept,
  one finding waiting with nothing in the library changed.

## Behaviours

### A. The experiment

- `mql.exp.record-is-complete` — **[GAP]** (#8125) an experiment is one record of cell, configuration and run, and a
  record missing a field that changes output is refused with the field named. Acceptance: a Configuration record with
  no model revision, and a Fine-tune record with no data hash, are each refused naming that field; a complete one is
  accepted and gets a hash that is the same on a second Mac.
- `mql.exp.is-an-engine-job` — **[GAP]** (#8125) an experiment runs as a row of the one jobs table with its own kind,
  shown in Activity, paused and stopped like any job, and it starts the existing evaluation and training jobs. No
  branch, worktree or commit is made. Acceptance: starting a stub experiment leaves one job row of that kind with its
  record in the row's detail, Stop ends it with state stopped, and the repository's git state is unchanged.
- `mql.exp.every-run-logged` — **[GAP]** (#8125) every run is appended to the experiment log with its full record and
  its outcome, whatever the outcome, and no line is rewritten. Acceptance: a kept, a not kept, a failed and an over
  budget run leave four lines; a second write for the same run is refused.
- `mql.exp.reproducible-from-its-record` — **[GAP]** (#8125) a run can be started again from its log line alone and
  gives the same development score within the noise band. Acceptance: a logged fixture run replayed from its line,
  with nothing else given, yields the same score; replaying with one setting changed yields a different hash and is a
  new experiment.

### B. Proposing and reviewing

- `mql.propose.validated-before-review` — **[GAP]** (#8125) code refuses a proposal before any model reviews it when
  its record is incomplete, its hash was already run on that cell, a model's licence is not open, its estimate is over
  the experiment cap, or its route breaks section 3. Acceptance: one planted proposal for each of the five is refused
  with that reason, and no reviewer call is made for any of them.
- `mql.propose.two-models` — **[GAP]** (#8125) the proposer and the reviewer are two different models named by role,
  and the reviewer answers approve, refuse with a reason, or an alternative record; only an approved or alternative
  record is queued. Acceptance: with both roles set to one model the loop does not start and says why; a refused
  proposal is logged with the reason and is not run.
- `mql.propose.agents-see-no-hidden-and-no-library-text` — **[GAP]** (#8125) the context given to an agent holds no
  hidden item, no hidden score, no per-item hidden result and, for an agent that is not local, no text from a
  library. Acceptance: with a marker string planted in a hidden item and another in a library page, neither marker is
  in any prompt sent to the proposer or the reviewer over a full round, and an agent's request for a hidden item is
  refused and raises an alert.

### C. The ratchet

- `mql.ratchet.kept-only-if-better-on-hidden` — **[GAP]** (#8125) a result is kept only when the gate's one rule says
  `better` for its own cell on the hidden split. Acceptance: fixture scores better by more than the band are kept;
  inside the band, worse, and not measured are each not kept, with that word in the log.
- `mql.ratchet.hidden-scored-only-after-dev` — **[GAP]** (#8125) the hidden split is scored only for an experiment
  that beat the cell's best on the development split, and each cell's count of hidden scorings is recorded.
  Acceptance: an experiment worse on development gets no hidden scoring and the count is unchanged; one better gets
  one and the count rises by one.
- `mql.ratchet.no-cell-gets-worse` — **[GAP]** (#8125) every other cell whose answer the result would change is scored
  on its own hidden split, and one `worse` means not kept with the cell named; an unchanged cell is not run.
  Acceptance: a shared prompt that is better for Spanish and worse for Latin is not kept and the log names Latin; a
  Spanish-only model runs no Latin scoring and records Latin as unchanged.
- `mql.ratchet.best-never-falls` — **[GAP]** (#8125) a cell's best changes only by a kept result, and a failed, stopped
  or not kept run leaves it as it was. Acceptance: after a failed run and a not kept run on a cell, its best and its
  score are the ones from before.

### D. Where runs go

- `mql.route.library-data-stays-local` — **[GAP]** (#8125) an experiment that reads any dataset of class `library` runs
  on local places only and is refused, before anything is sent, if it names a remote one; a dataset with no class is
  treated as `library`. Acceptance: a Fine-tune on a library's corrections routed to Hugging Face Jobs is refused with
  no network call made; the same experiment on a public dataset is accepted.
- `mql.route.by-size-and-cost` — **[GAP]** (#8125) among the places privacy allows, a run goes to this Mac when its
  memory need and estimated time fit, otherwise to the cheapest remote place by estimate, and the record gives the
  place and the reason in words. Acceptance: a model needing more memory than the fixture Mac has is routed remote
  with the two numbers in the reason; one that fits stays local.

### E. Orchestration

- `mql.queue.lanes-per-step` — **[GAP]** (#8125) the queue has one lane per step, opened in the master plan's order; a
  lane runs one experiment at a time on a place, and lanes run side by side as places allow. A step with no computed
  measure has a lane that is closed and names what it lacks. Acceptance: two lanes with one local and one remote
  place run two experiments at once; a lane for a step with no measure starts nothing and shows the reason.
- `mql.budget.per-experiment` — **[GAP]** (#8125) each experiment has a cap on time and on cost fixed before it starts,
  and at the cap it is stopped with state `over budget` and its spending logged. Acceptance: a stub experiment that
  runs past its time cap is stopped and logged as over budget with what it spent.
- `mql.budget.per-day` — **[GAP]** (#8125) the loop has a daily cap on remote cost and on local hours; at the cap
  nothing new is proposed or started and the lanes say so, and it resumes the next day. Its spending also counts
  against the person's own caps. Acceptance: with the day's cap one dollar from full, a two-dollar experiment is not
  started and the lane shows the budget line; on the next day it starts.
- `mql.alert.needs-a-person` — **[GAP]** (#8125) a daily cap reached, three failures in a row in a lane, an unreachable
  place, a guardrail refusal and a waiting findings train each raise one Activity row that needs a person, not
  repeated while open. Acceptance: three planted failures raise one row; a fourth raises no second one.
- `mql.train.findings-land-together` — **[GAP]** (#8125) kept results wait as findings, and the findings train scores
  the step's default table with all waiting findings applied, once, on the hidden split of every cell changed or
  named by the ratchet's second rule; one that makes the combination worse is found, sent back as not kept, and the
  rest land. Acceptance: three findings of which two are worse together leave two landed and one sent back with the
  cell and the pair named.
- `mql.train.default-lands-as-offer-or-step` — **[GAP]** (#8125) a landed table changes a library's default only as an
  offer with Use This and Undo, and changes a shipped default only as a builder step that edits the seed file and
  names its experiments. Acceptance: after a train lands in a fixture library the step still uses the old model until
  Use This is taken, and Undo restores it.

### F. Outputs

- `mql.board.per-step-per-language` — **[GAP]** (#8125) the leaderboard has one row per step, language and script with
  the best, its hidden score, dataset and version, the number of items, the date and the count of hidden scorings,
  and the other measured candidates below it; a step with no measure has a row naming what it lacks. Acceptance:
  after two kept and one not kept experiment on one cell, its row shows the latest kept as best and all three in
  order by development score, with no hidden score shown for the one that never reached the hidden split.
- `mql.defaults.from-measured-scores` — **[GAP]** (#8125) for each language and script a library holds, a step's
  default is the leaderboard's best for that cell, and an unmeasured cell keeps the base and says "not measured".
  Acceptance: a library holding Spanish (measured) and Basque (not measured) is offered the Spanish best for
  Entities and keeps the base for Basque with those words.
- `mql.card.every-kept-model` — **[GAP]** (#8125) a kept Fine-tune or Distil result lands with a card that holds the
  experiment's record, the hidden scores for its cell and each cell checked, the class of its training data and its
  licence; a kept Configuration result is an evaluation on its model's card. Acceptance: a kept fixture fine-tune has
  a card with those four, and a kept prompt change adds an evaluation to the existing card and no new model.

### G. The first cells

- `mql.first.entities-and-statements-es-la` — **[GAP]** (#8125) the loop has run on Entities and on Find Statements
  for Spanish and for Latin against the knowledge bench, and each of the four cells has a leaderboard row with a
  best and a log. Acceptance: the four rows exist, each with a hidden score and at least one logged experiment.
- `mql.first.rtl-and-no-space` — **[GAP]** (#8125) the same for one right-to-left script and one script without
  spaces between words (proposed: Arabic and Chinese), with the no-space cell scored by character span.
  Acceptance: the four rows exist, and the Chinese rows report no word-level score.

### H. The model factory (#9349)

The factory is this loop run for many models at once (a model per language, script and hand), driven end to end from
inside Fichero, with the Builder only scheduling the workers and recording results. It adds no second loop: a
training run is an experiment (section A), promotion is the ratchet (section C), places and caps are section D, and
the cards are section F. Ground truth is `source/ground-truth.md` and `roadmap/read-any-hand-flywheel.md` (#8302);
the model card is `compute/measured-cards.md`; the trainer and publishing are `compute/jobs-and-fine-tuning.md`;
the places are `compute/remote-compute.md` and `compute/hpc-runner-acenet.md`. Nothing here is public yet: the
publishing half is designed and stays off until the owner says so.

- `mql.factory.training-set-from-checked-lines` — **[GAP]** (#9349) a versioned training set is built inside Fichero
  from checked lines only, each line carrying its origin (who or what drafted it, who checked it), its licence and its
  split; a line the owner confirmed counts as ours whatever model drafted it (owner ruling 2, 2026-12-30). Building
  it needs no export step. Acceptance: a set built from a project holds only checked lines, each with origin, licence
  and split, and the same inputs give the same set hash.
- `mql.factory.terms-gate-the-data` — **[GAP]** (#9349) a set may train a model only where the terms of its material
  allow it, and may be released only where they allow release: public-domain and openly licensed sets may do both;
  a private set may train on ACENET (private compute) and its model stays private. Whether material may go to the
  internet, the cloud, Hugging Face or a cluster is the project's own setting (the existing project places and cloud
  permissions), with no global rule (owner ruling 3). Acceptance: a private set sent to Hugging Face is refused with
  the project setting named; the same set on ACENET is accepted and its model is marked not releasable.
- `mql.factory.base-and-teacher-licences` — **[GAP]** (#9349) a base model must allow fine-tuning and redistribution
  of the fine-tune; a distillation teacher must be an open-weight model or our own checked text, never a frontier
  provider whose terms limit training on its outputs. Acceptance: a base or teacher whose recorded licence does not
  allow it is refused with the licence named.
- `mql.factory.third-party-weights-are-fetched` — **[GAP]** (#9349) only our fine-tunes are published; third-party
  weights are fetched from their source and never re-hosted. Acceptance: a bundle that would contain a third-party
  base is refused, and a model card names its base by source and revision.
- `mql.factory.many-models-one-array` — **[GAP]** (#9349) one array job on ACENET or one set of jobs on Hugging Face
  trains many models (per language, script, hand, document kind, recipe step), launched by Fichero itself through its
  training and compute features, under a spend cap per lane. Acceptance: a plan of N cells makes N experiment
  records and one array submission, and a plan over the lane cap is refused before it starts.
- `mql.factory.promote-only-if-better` — **[GAP]** (#9349) a trained model is evaluated on held-out ground truth and
  offered to recipes for its step only when it beats the current model for that set; a regression is never promoted
  (the ratchet of section C). Acceptance: a model that scores below the current one stays a candidate with its report.
- `mql.factory.registry-offers-with-provenance` — **[GAP]** (#9349) promoted models are offered to recipes per step
  with their evaluation, data origin, licence and base model, on the existing measured card. Acceptance: the offer
  for a promoted model shows the four fields, read from its card.
- `mql.factory.mlx-conversion-scores-the-same` — **[GAP]** (#9349) the last step converts the winning small model to
  MLX so it runs locally in Fichero (local-model download and install, measured card, offered in recipes), and the
  converted model scores the same on the audit set as the Hugging Face model, within a stated tolerance. Acceptance:
  a test scores both on one audit set and fails when the gap exceeds the tolerance.
- `mql.factory.recipe-is-itself-measured` — **[GAP]** (#9349) each approach to building a model (data size per
  hand, base model, LoRA or full fine-tune, distillation teacher, augmentation, per-hand adapter or per-script model)
  is recorded with its accuracy per dollar and per hour; the best known recipe is kept and the next language starts
  from it. Acceptance: two recorded approaches for one cell rank by accuracy per dollar, and a new language's plan
  starts from the top one.
- `mql.factory.experiment-log-is-complete` — **[GAP]** (#9349) the log of an experiment records hypothesis, setup,
  models, sample, metric, cost, result and decision; a run missing one is refused. It extends the record of
  `mql.exp.record-is-complete`. Acceptance: a run with no decision is refused naming the field.
- `mql.factory.research-lane-proposes-from-the-kg` — **[GAP]** (#9349) a research lane's agents read new papers and
  models from a Fichero project holding the research literature (HTR, VLM fine-tuning, distillation) as a knowledge
  graph (the works of `../export/citations-and-bibliography.md`), and propose experiments that pass through the
  review of section B, each with a hypothesis and an evaluation; results are recorded on GitHub, public-safe material
  only. Acceptance: a proposal cites the claims and pages it rests on, and one citing none is refused.
- `mql.factory.workers-drive-fichero-not-builder` — **[GAP]** (#9349) a factory lane's workers use Fichero through
  its MCP and CLI on an engine with its own library copy, never the owner's, and the Builder trains nothing itself.
  What a worker cannot do through the MCP is a gap, filed through the bug intake (#9351) into the owning milestone.
  Acceptance: a worker session's engine has its own library path, and the MCP lists the read, review, set, train,
  evaluate and publish tools.
- `mql.factory.publish-only-cleared-and-approved` — **[GAP]** (#9349) publishing is the only export, at the very end:
  the model with its card and the dataset (images where the holder's terms allow, checked lines, origin per line,
  licence, splits) go to the Hugging Face Hub, only from a research project whose images, text and base model are
  cleared, with the owner's approval of each release (owner ruling 1). Each released model ships its training config
  and recipe. Acceptance: a release of an uncleared project, or without the owner's approval, is refused.
- `mql.factory.bundle-per-round` — **[GAP]** (#9349) each round ends in a publishable bundle: the project (cleared
  material only), the improved recipe and its steps, the models and datasets with cards, and a synthesis article; the
  recipe is improved at every step, not only reading. Acceptance: a round's bundle lists the four parts, each with
  its source records.
- `mql.factory.article-is-agent-written-and-checked` — **[GAP]** (#9349) the narrative article ("what we tried and
  why, what the literature said, what the pages showed, what changed") is written by an agent using the app, never by
  the app, whose rendering stays deterministic (`../kg/kg-readable-representation.md`); every statement is linked to
  items, pages or claims and cited, each draft is claim-checked against a quote and a page, and the owner reviews it
  before anything is published (owner ruling 4). Acceptance: a draft statement with no quote and page is flagged, and
  nothing is published without the owner's approval.
- `mql.factory.open-model-work` — **[GAP]** (#9349) the open model work has one project per language and a public
  GitHub Project board; the code is public and each released model ships its recipe; the private work repository for
  recipes is named for recipes (the owner suggests `fichero-recipes`) and models and datasets live on Hugging Face.
  Acceptance: a released model's card links its recipe and its language project.

- `mql.factory.misnomer-scorer` — **[GAP]** (#9349, #9405) Fichero computes the measures of the Haverals and Janco
  2027 benchmark (Misnomer): character and word error rate plus invisible substitutions, the share of a wrong reading
  that moves toward the expected word, clean-but-wrong lines, and coverage failures. Acceptance: a fixed pair of
  readings and truths gives each measure its stated value, and a reading with a clean-but-wrong line is counted in that
  measure and in no other.
- `mql.factory.benchmark-three-arms` — **[GAP]** (#9349) the first benchmark goal is to beat Haverals and Janco 2027 on
  their own measures. Three arms read the same data: their published VLM setups, Kraken, and Fichero recipes
  (cross-family readers, disagreement-driven review by a different model that sees the image, no language-model
  clean-up, at line, paragraph and page level). The data is the IAM test split (non-commercial research use; the owner
  registers it) and then a person-checked Jesuit audit sample. Acceptance: one run scores the three arms on one set
  with the same scorer, and an arm run on a set whose terms are not registered is refused.
- `mql.factory.checks-per-step` — **[GAP]** (#9349) every recipe step has measured checks on held-out, person-checked
  samples, kept in Fichero as the Builder keeps its tests: character and word error rate for reading, line and region
  match for layout, references found against real ones for citation extraction, quote-on-page verification for
  knowledge-graph claims, entity precision, and cost and time per page. A recipe change lands only when its checks hold
  or improve. Acceptance: a change that lowers one step's check is refused naming the check, and one that holds every
  check is accepted.
- `mql.factory.technique-record` — **[GAP]** (#9349) each approach found in the literature or in paleography becomes a
  tool, step or technique in Fichero, written as: name, what it does, the recipe step it belongs to, sources, and the
  test that adopts or drops it; it is tested in the flywheel (benchmark arms, audit sample, Misnomer measures), and
  winners improve read-any-hand. Acceptance: a record missing one of the five fields is refused naming it, and a
  record's adopt-or-drop test names a check of `mql.factory.checks-per-step`.
- `mql.factory.plan-per-language` — **[GAP]** (#9349) the research worker's output is a plan per language (Spanish
  first, then Italian): what the literature says works, which recipe, steps and models to use or train (small,
  distilled from frontier readers), how to measure, and the Builder steps; per-step literature and paleography are
  read for each step of the recipe. The recipes, steps and models are then updated in Fichero, so each language has its
  own factory. Acceptance: a plan lists the five parts, each citing the claims and pages it rests on, and a plan with
  an uncited part is refused.
- `mql.factory.flywheel-inside-fichero` — **[GAP]** (#9349) the whole flywheel runs in Fichero: agents read the
  literature, design and test recipes and steps, train and evaluate through Hugging Face Jobs, and what Fichero cannot
  yet do is filed as a bug and fixed by the Builder, with no side scripts, so that any language can be read by the same
  harness. Acceptance: a round's experiment log lists every run as a Fichero job, and a run with no job record is
  refused.
- `mql.factory.shared-recipe-is-three-parts` — **[GAP]** (#9349) a shared recipe ships three things together: the
  recipe (steps, settings, models with cards), the code it runs (pinned versions of Fichero's tools and step code, so
  others can reproduce it), and the article with its bibliography and measured results. Publishing stays off until the
  owner says so. Acceptance: a shared recipe missing one of the three parts, or with an unpinned tool version, is
  refused naming it.

### I. The research loop as steps the Builder can run (Track R; #9349, #9405, #9409)

Owner direction 2026-12-31, after three independent reviews. A research pass is run as Builder steps like code is, with
the same rules: a test first, a mechanical check, a different reviewer. Generic: no collection, person or library is named.
It uses the experiment (section A), the ratchet (section C), the factory (section H) and the bug intake (#9351).

- `mql.track-r.experiment-step-contract` — **[GAP]** (#9349) an experiment step is one arm on one cell (job, language,
  script, hand) with one data handle and a seed set, run through the existing evaluation job, with no code change. Its
  inputs are hashed as the pre-registration: the spec line, the data handle with the hash of its item ids, the recipe diff
  (model revisions and prompts), the scorer pin, and the caps and seeds. Its output is one result record: coverage, length
  ratio, CER and WER, median and worst line, the invisible-error measures, lines fixed and broken by review, intervals,
  cost, time, the scorer mode and a hash of each line's output. Acceptance: a step missing an input of the hash, or a result
  missing a field, is refused naming it.
- `mql.track-r.mechanical-acceptance` — **[GAP]** (#9349) a result is accepted only when it is complete, the scorer ran in
  full mode at the pinned version, the scored ids equal the handle's, no scored line was in training, the cost is within
  the cap, it is not a duplicate of an accepted run, and a replay reproduces it. Acceptance: each of the six faults, made
  alone, refuses the result naming that fault.
- `mql.track-r.roles` — **[GAP]** (#9349) a strong model designs an experiment, a different strong model reviews it and
  decides, cheap workers execute it, and the owner approves spend, defaults and anything public. A missing capability ends
  the step as Blocked with the gap, filed through the bug intake (#9351). Acceptance: a design and a review by one model are
  refused, and a step that needs a missing tool is Blocked with a filed gap, not worked around.
- `mql.track-r.workers-never-produce-numbers` — **[GAP]** (#9349) measurement, split allocation, spending and the adopt
  decision are engine services; a worker supplies none of them. Acceptance: a result whose numbers were not written by the
  evaluation job is refused.
- `mql.track-r.anti-goodhart-reporting` — **[GAP]** (#9349) every invisible-error measure is reported with coverage, CER
  and review harm beside it; a second auditor from a different model family reads the same lines; differences between arms
  are a paired bootstrap on identical lines. Acceptance: a report of an invisible-error measure without the other three is
  refused, and an interval comes from lines both arms read.
- `mql.track-r.truth-is-adjudicated` — **[GAP]** (#9349) truth is decided by a person, never by a vote of systems: the
  lines where systems agree against the reference go to a person, and results are reported with and without them.
  Acceptance: a line where every system differs from the reference is queued for a person, and the report has both rows.
- `mql.track-r.contamination-control` — **[GAP]** (#9349) a public benchmark is calibration only; every comparison has an
  arm with no image or a perturbed image; the evidence round uses unpublished checked lines on unseen pages. Acceptance: an
  evidence round with a published page or without the no-image arm is refused.
- `mql.track-r.transfer-gate` — **[GAP]** (#9349) a default changes only if it improves or holds across at least two
  language and hand families with no cell worse; otherwise it stays an opt-in recipe. Acceptance: a change that wins on one
  family is opt-in, and one that wins on two with one cell worse is refused as a default.
- `mql.track-r.generic-profiles` — **[GAP]** (#9349) language (ISO 639-3 or Glottolog), script (ISO 15924), hand,
  direction, abbreviation tables and transcription convention are versioned data; a value a model found is a guess with its
  confidence; "not measured" is never zero; the error rate is also given over grapheme clusters. Acceptance: a measure with
  no value reads "not measured", not 0, and a cluster-level rate differs from the character rate on a combining-mark line.
- `mql.track-r.idea-card-needs-claims` — **[GAP]** (#9349) an idea from the literature is a card that names the
  knowledge-graph claim ids it rests on; a card with none is refused. Acceptance: a card with no claim id is refused.
- `mql.track-r.measure-inventory-per-step` — **[GAP]** (#9349) each recipe step lists its measures; an idea for a step with
  no measure first becomes a feature step that adds one. Acceptance: the inventory lists every recipe step, and an idea for
  a step with none is routed to a measure step.
- `mql.track-r.idea-to-feature-path` — **[GAP]** (#9349, #9409) a settings-only idea goes to an experiment; an idea that
  needs code passes a build gate (the literature, a proxy test, an independent review), then a public spec step, and ships
  optional and off by default; the adopt gate then runs on the built feature, the findings train offers it with Undo, and
  the evidence is recorded in the recipe's sources. Acceptance: a code idea with no independent review is refused, and an
  adopted feature is off until the gate passes and carries its evidence record.

### J. Measure first, and promotion by evidence (owner plan 2026-12-30, #9353)

The research loop runs on measured pages only, and what it learns reaches Fichero as a proposal with its evidence.
The measures and the audit are owned by `source/read-any-hand.md` section P; this subsection states only the loop's
record, its projects and its promotion.

- `mql.measure.preregistered-before-run` — **[GAP]** (#9353) each experiment's hypothesis, its literature claim and its
  decision rule are written as a record before the run starts, and the record is not edited after the run. *Tests
  (to write):* test_experiment_preregistered.py.
- `mql.measure.negatives-kept-with-cost` — **[GAP]** (#9353) an experiment with a negative result stays in the log
  with the cost of each run; no negative result is removed from the history. *Tests (to write):*
  test_experiment_negatives_kept.py.
- `mql.measure.per-language-projects-in-models-repo` — **[GAP]** (#9353) model research lives in the private
  fichero-models repository, with one milestone per language and its own project, and the Builder drives it (#9352).
  *Tests (to write):* test_models_repo_per_language.py.
- `mql.measure.promotion-with-evidence` — **[GAP]** (#9353) a proven approach is promoted into Fichero as a proposal
  that carries its evidence; a proposal is reviewed before it lands, and no run lands code by itself. *Tests (to
  write):* test_promotion_proposal.py.
- `mql.measure.open-datasets-licence-recorded` — **[GAP]** (#9353) an open dataset, such as an HTR-United set or
  CHURRO, is a first-class input, and its licence is recorded with it. *Tests (to write):* test_open_dataset_licence.py.

## Build order

Each step is about one day and has a test. Nothing here starts before the knowledge bench exists
(`knowledge/kg-all-languages.md`, Step 1.2, which writes the matrix for Spanish), and Stage 6's second step waits for
that spec's Stages 3 and 4. Until Stage 4, experiments are written by hand as records; the agents come after the
ratchet and the caps, so that nothing proposes before the rules that hold it are tested. Every stage's tests use
Entities in Spanish as their fixture cell, the first row of the master plan's 4.7.1.

### Stage 1 — One experiment, by hand

#### Step 1.1 — The record, its hash and the validator
- Behaviours: `mql.exp.record-is-complete`, `mql.propose.validated-before-review`
- Tests: test_experiment_record.py (to write, in the engine's training unit tests)
- Size: M

#### Step 1.2 — The experiment job and the log
- Behaviours: `mql.exp.is-an-engine-job`, `mql.exp.every-run-logged`
- Tests: test_experiment_job.py (to write, in the engine's training unit tests)
- Size: M

#### Step 1.3 — A run replayed from its log line
- Behaviours: `mql.exp.reproducible-from-its-record`
- Tests: test_experiment_replay.py (to write, in the engine's training unit tests)
- Size: S

### Stage 2 — The ratchet

#### Step 2.1 — The three splits, the gate on any measure, kept only if better
- Behaviours: `mql.ratchet.kept-only-if-better-on-hidden`, `mql.ratchet.hidden-scored-only-after-dev`
- Tests: test_experiment_ratchet.py (to write, in the engine's training unit tests)
- Size: M

#### Step 2.2 — No other cell gets worse; the best never falls
- Behaviours: `mql.ratchet.no-cell-gets-worse`, `mql.ratchet.best-never-falls`
- Tests: test_experiment_cross_cell.py (to write, in the engine's training unit tests)
- Size: M

### Stage 3 — Places, budgets, the queue

#### Step 3.1 — Routing by data class, then size and cost
- Behaviours: `mql.route.library-data-stays-local`, `mql.route.by-size-and-cost`
- Tests: test_experiment_route.py (to write, in the engine's training unit tests)
- Depends on: 1.2
- Size: M

#### Step 3.2 — The two budgets
- Behaviours: `mql.budget.per-experiment`, `mql.budget.per-day`
- Tests: test_experiment_budget.py (to write, in the engine's training unit tests)
- Size: M

#### Step 3.3 — Lanes per step, and the alerts
- Behaviours: `mql.queue.lanes-per-step`, `mql.alert.needs-a-person`
- Tests: test_experiment_queue.py (to write, in the engine's training unit tests)
- Size: M

### Stage 4 — The agents

#### Step 4.1 — Two roles, two models: propose, review, queue
- Behaviours: `mql.propose.two-models`
- Tests: test_experiment_roles.py (to write, in the builder's tests)
- Depends on: 2.2, 3.3
- Size: M

#### Step 4.2 — What an agent is shown
- Behaviours: `mql.propose.agents-see-no-hidden-and-no-library-text`
- Tests: test_experiment_agent_context.py (to write, in the engine's training unit tests)
- Size: M

### Stage 5 — What comes out

#### Step 5.1 — The leaderboard
- Behaviours: `mql.board.per-step-per-language`
- Tests: test_experiment_leaderboard.py (to write, in the engine's training unit tests)
- Depends on: 2.2
- Size: M

#### Step 5.2 — The card of a kept model
- Behaviours: `mql.card.every-kept-model`
- Tests: test_experiment_card.py (to write, in the engine's training unit tests)
- Size: S

#### Step 5.3 — The findings train
- Behaviours: `mql.train.findings-land-together`
- Tests: test_findings_train.py (to write, in the engine's training unit tests)
- Size: M

#### Step 5.4 — A default lands as an offer, from measured scores
- Behaviours: `mql.train.default-lands-as-offer-or-step`, `mql.defaults.from-measured-scores`
- Tests: test_findings_default.py (to write, in the engine's training unit tests)
- Size: M

### Stage 6 — The first cells

#### Step 6.1 — Entities and statements, Spanish and Latin
- Behaviours: `mql.first.entities-and-statements-es-la`
- Tests: test_experiment_first_cells.py (to write, in the engine's training unit tests)
- Depends on: 4.2, 5.4
- Size: M

#### Step 6.2 — One right-to-left script and one without spaces
- Behaviours: `mql.first.rtl-and-no-space`
- Tests: test_experiment_first_cells.py (to write, in the engine's training unit tests)
- Files: the engine's training modules and the knowledge bench's matrix.
- Done when: test_experiment_first_cells.py passes for the right-to-left and no-space cells.
- Size: M

### Stage 7 — The model factory: sets, rules, many models (#9349; later, the owner keeps the order)

#### Step 7.1 — The training set from checked lines, and the rules that gate it
- Behaviours: `mql.factory.training-set-from-checked-lines`, `mql.factory.terms-gate-the-data`, `mql.factory.base-and-teacher-licences`, `mql.factory.third-party-weights-are-fetched`
- Tests: test_factory_training_set.py, test_factory_data_rules.py (to write, in the engine's training unit tests)
- Files: the engine's training modules (set building) and its project-places check.
- Done when: test_factory_training_set.py and test_factory_data_rules.py pass.
- Depends on: 3.1
- Size: M

#### Step 7.2 — Many models from one plan, promoted only if better, offered with provenance
- Behaviours: `mql.factory.many-models-one-array`, `mql.factory.promote-only-if-better`, `mql.factory.registry-offers-with-provenance`, `mql.factory.experiment-log-is-complete`
- Tests: test_factory_plan.py, test_factory_promotion.py (to write, in the engine's training unit tests)
- Files: the engine's experiment job and the measured-card code.
- Done when: test_factory_plan.py and test_factory_promotion.py pass.
- Depends on: 2.2, 3.2, 7.1
- Size: M

#### Step 7.3 — The MLX conversion scores the same
- Behaviours: `mql.factory.mlx-conversion-scores-the-same`
- Tests: test_factory_mlx_parity.py (to write, in the engine's training unit tests)
- Files: the engine's local-model install code.
- Done when: test_factory_mlx_parity.py passes on the audit set.
- Depends on: 7.2
- Size: M

#### Step 7.4 — The recipe is itself measured
- Behaviours: `mql.factory.recipe-is-itself-measured`
- Tests: test_factory_recipe_ranking.py (to write, in the engine's training unit tests)
- Files: the engine's leaderboard code.
- Done when: test_factory_recipe_ranking.py passes.
- Depends on: 5.1, 7.2
- Size: S

#### Step 7.5 — The Misnomer scorer and the three benchmark arms
- Behaviours: `mql.factory.misnomer-scorer`, `mql.factory.benchmark-three-arms`
- Tests: test_factory_misnomer_scorer.py, test_factory_benchmark_arms.py (to write, in the engine's training unit tests)
- Files: the engine's measure code and the knowledge bench's matrix.
- Done when: test_factory_misnomer_scorer.py and test_factory_benchmark_arms.py pass.
- Depends on: 2.2, 7.2
- Size: M

#### Step 7.6 — Measured checks per step gate the recipe
- Behaviours: `mql.factory.checks-per-step`, `mql.factory.technique-record`
- Tests: test_factory_step_checks.py, test_factory_technique_record.py (to write, in the engine's training unit tests)
- Files: the engine's leaderboard code and its recipe-change gate.
- Done when: test_factory_step_checks.py and test_factory_technique_record.py pass.
- Depends on: 7.4, 7.5
- Size: M

### Stage 8 — The factory's lane: workers, research, publishing (#9349)

#### Step 8.1 — Workers drive Fichero, not the Builder
- Behaviours: `mql.factory.workers-drive-fichero-not-builder`
- Tests: test_factory_worker_engine.py (to write, in the engine's unit tests)
- Files: the engine's MCP tool list and the builder's worker setup.
- Done when: test_factory_worker_engine.py passes.
- Depends on: 7.2
- Size: M

#### Step 8.2 — The research lane reads the literature project
- Behaviours: `mql.factory.research-lane-proposes-from-the-kg`
- Tests: test_factory_research_proposals.py (to write, in the engine's training unit tests)
- Files: the engine's proposal validator.
- Done when: test_factory_research_proposals.py passes.
- Depends on: 4.1, 8.1
- Size: S

#### Step 8.3 — Publishing: cleared, approved, a bundle per round
- Behaviours: `mql.factory.publish-only-cleared-and-approved`, `mql.factory.bundle-per-round`, `mql.factory.article-is-agent-written-and-checked`, `mql.factory.open-model-work`
- Tests: test_factory_publish.py, test_factory_article_check.py (to write, in the engine's training unit tests)
- Files: the engine's publish route and its model-card writer.
- Done when: test_factory_publish.py and test_factory_article_check.py pass.
- Depends on: 5.2, 7.3, 8.2
- Size: M

#### Step 8.4 — A plan per language, the flywheel inside Fichero, the shared recipe
- Behaviours: `mql.factory.plan-per-language`, `mql.factory.flywheel-inside-fichero`, `mql.factory.shared-recipe-is-three-parts`
- Tests: test_factory_language_plan.py, test_factory_flywheel_log.py, test_factory_shared_recipe.py (to write, in the engine's training unit tests)
- Files: the engine's proposal validator, experiment log and recipe-sharing code.
- Done when: test_factory_language_plan.py, test_factory_flywheel_log.py and test_factory_shared_recipe.py pass.
- Depends on: 7.6, 8.2
- Size: M

### Stage 9 — The research loop's first steps, no model spend (Track R; #9349)

#### Step 9.1 — The Misnomer scorer is pinned in strict mode as the reading scorer (#9405)
- Behaviours: `mql.track-r.mechanical-acceptance`
- Tests: test_track_r_scorer_pin.py (to write, in the engine's training unit tests)
- Files: the engine's reading scorer and its measure code.
- Done when: test_track_r_scorer_pin.py passes: a result scored in another mode or version is refused.
- Depends on: 7.5
- Size: S

#### Step 9.2 — The result record and its validator carry the contract's fields; a data handle refuses overlap
- Behaviours: `mql.track-r.experiment-step-contract`, `mql.track-r.workers-never-produce-numbers`, `mql.track-r.generic-profiles`
- Tests: test_track_r_result_record.py, test_track_r_data_handle.py (to write, in the engine's training unit tests)
- Files: the engine's experiment record, its validator and the data handle.
- Done when: test_track_r_result_record.py and test_track_r_data_handle.py pass: a missing field is refused, and a handle with a training line is refused.
- Depends on: 9.1
- Size: M

#### Step 9.3 — A paired bootstrap and a noise band for the measures that are not CER
- Behaviours: `mql.track-r.anti-goodhart-reporting`, `mql.track-r.transfer-gate`
- Tests: test_track_r_paired_bootstrap.py (to write, in the engine's training unit tests)
- Files: the engine's leaderboard and measure code.
- Done when: test_track_r_paired_bootstrap.py passes on identical lines of two arms.
- Depends on: 9.1
- Size: S

#### Step 9.4 — Disputed words from word-level agreement, and constrained-choice review with fixed and broken counts
- Behaviours: `mql.track-r.truth-is-adjudicated`, `mql.track-r.contamination-control`, `mql.track-r.idea-to-feature-path`
- Tests: test_track_r_word_agreement.py, test_track_r_choice_review.py (to write, in the engine's training unit tests)
- Files: the engine's reader-agreement step and its review step.
- Done when: test_track_r_word_agreement.py and test_track_r_choice_review.py pass: the disputed words are exposed, and the review reports lines fixed and broken. This is the first feature to walk the whole path.
- Depends on: 9.2, 9.3
- Size: M

#### Step 9.5 — A measure inventory per recipe step, and idea cards that cite claims
- Behaviours: `mql.track-r.measure-inventory-per-step`, `mql.track-r.idea-card-needs-claims`, `mql.track-r.roles`
- Tests: test_track_r_measure_inventory.py, test_track_r_idea_card.py (to write, in the engine's training unit tests)
- Files: the engine's recipe step list and its proposal validator.
- Done when: test_track_r_measure_inventory.py and test_track_r_idea_card.py pass.
- Depends on: 8.2, 9.2
- Size: S

After Stage 6 each further step of the master plan's 4.7.1 is a lane opened, not a build step here: it needs its
measure computed (`compute/correct-measure-distil.md`, Stage 2) and nothing else from this spec.

### Stage 10 — Measure first, then promote by evidence (#9353)

#### Step 10.1 — Pre-registered experiments, negatives kept with their cost (#9353)
- Behaviours: `mql.measure.preregistered-before-run`, `mql.measure.negatives-kept-with-cost`
- Tests: test_experiment_preregistered.py, test_experiment_negatives_kept.py
- Files: the experiment record in the engine's training package (named by its Tests line)
- Done when: a run with no written hypothesis and rule is refused, and a negative run stays in the log with its cost.
- Size: S

#### Step 10.2 — Per-language projects, promotion with evidence, open datasets with their licence (#9353)
- Behaviours: `mql.measure.per-language-projects-in-models-repo`, `mql.measure.promotion-with-evidence`, `mql.measure.open-datasets-licence-recorded`
- Tests: test_models_repo_per_language.py, test_promotion_proposal.py, test_open_dataset_licence.py
- Files: the promotion proposal path and the dataset record (named by its Tests line)
- Done when: a proven approach lands in Fichero only as a reviewed proposal with its evidence, and an open dataset without a recorded licence is refused.
- Depends on: 10.1
- Size: M

Waits for `source/read-any-hand.md` Steps 0.6 to 0.9, which build the audit this stage's evidence is scored on.

## Decisions

- 2026-12-18 owner: The teaching work belongs to Phase 4, 'Teach'. An item may start in an earlier phase for any step whose measure already exists (today Read a Line, Read a Page, Find Regions). (moved from the master plan of 2026-11-28, §4.7, #8514)
- 2026-12-18 owner: Teaching order items 3 and 4: the loop as a recipe step (#5539, #6052: teacher, set, train, measure, gate, Use This with Undo, run and resumed like any step, the trained model landing inside its project), then students step by step in 4.7.1's order (entities first, #5536). (moved from the master plan of 2026-11-28, §4.7, #8514)
- 2026-12-19 owner: Every step's model, in order: 1 entities and statements (measure declared, not computed, #5545; first failing case #8183); 2 the steps whose measure code computes today (Read a Line, Read a Page, Find Regions); 3 every other step by how often it runs (default-recipe steps first: Find Lines, Make a Vector, Correct; then per-line steps before per-page and per-document ones; last the steps only some material needs). To be re-sorted when run counts exist. (moved from the master plan of 2026-11-28, §4.7.1, #8514)
- 2026-10-03 owner: Spec to write 1: the projects harness and the improvement loop, with Fichero as the harness for real projects that train models (frontier model drafts ground truth, a person checks it, small models train, measured by CER and WER against checked pages, winners become recipe steps, good ones released on Hugging Face). Training is proven on Hugging Face Jobs first, then ACENET; as much as possible runs locally (YOLO and Kraken fine-tuning on a 16 GB Mac). Every defect a project hits becomes an issue against the specs. (moved from the master plan of 2026-11-28, §16, #8514)

- 2026-12-30 owner: The factory publishes from cleared research projects only, with the owner's approval per release; read-any-hand stays a feature, no public scores, private sets train and are not released (#9349).
- 2026-12-30 owner: Lines the owner confirmed count as ours as training data, whatever model drafted them (#9349).
- 2026-12-30 owner: Where material may go (internet, cloud, Hugging Face, HPC) is set per project, with no global rule; the existing project places and cloud permissions are reused (#9349).
- 2026-12-30 owner: A narrative article is allowed when written by an agent using the app; the app stays deterministic; drafts are claim-checked against a quote and a page and the owner reviews them (#9349).
- 2026-12-30 owner: Open model work is a project per language, a public GitHub Project board, public code, and each released model ships its training config and recipe (#9349).
- 2026-12-30 owner: The last step converts the winning small model to MLX, and a test covers that it scores the same on the audit set as the Hugging Face model (#9349).
- 2026-12-31 owner: Each round ends in a publishable bundle (cleared project, improved recipe and steps, models and datasets with cards, a cited synthesis article), improving every step of the recipe, first with the Jesuit material; the private work repository is better named for recipes (#9349).
- 2026-12-31 owner (after reviews by three independent readers): the research loop runs as Builder steps with a stated experiment contract, mechanical acceptance, roles, no worker-made numbers, anti-Goodhart reporting, adjudicated truth, contamination control, a transfer gate and generic profiles; an idea reaches a feature only through claim ids, a measure, a build gate and the adopt gate (section I, Stage 9; #9349).
- 2026-12-31 owner: The flywheel is a model factory inside Fichero; agents read the literature, design, test, train and evaluate there, and what Fichero cannot do is filed as a bug and fixed by the Builder, with no side scripts (#9349).
- 2026-12-31 owner: The research worker's output is a plan per language (Spanish first, then Italian), and recipes, steps and models are updated in Fichero from it (#9349).
- 2026-12-31 owner: The flywheel's tests live in Fichero, per step, measured on held-out person-checked samples; a recipe change lands only when its checks hold or improve (#9349).
- 2026-12-31 owner: The first benchmark goal is to beat Haverals and Janco 2027 on their own measures (Misnomer) with three arms (their VLM setups, Kraken, Fichero recipes) on the IAM test split (non-commercial research, the owner registers it) and then a person-checked Jesuit audit sample (#9349, #9405).
- 2026-12-31 owner: Each approach from the literature and from paleography becomes a tool, step or technique in Fichero, written as name, what it does, recipe step, sources and the test that adopts or drops it (#9349).
- 2026-12-31 owner: A shared recipe ships the recipe, the pinned code it runs and the article with bibliography and measured results; publishing stays off until the owner says so (#9349).

## Open questions for the owner

1. **Where the orchestrator's outer loop lives.** Proposed in section 4: experiments, the queue, the ratchet and the
   findings train are engine code and engine jobs; the two agents are builder sessions by role. The alternative is
   an engine job that calls the two models itself, with no builder: simpler to ship to a person, and the builder's
   role table and caps are then copied, not shared. Which?
2. **Who runs the loop.** As written it serves both the maintainer (the public bench, shipped defaults) and a person
   (their library, their Macs, their caps). Is a person's library in the first build, or the public bench only, with
   the library following once the caps and the offer have been used for a while?
3. **The two models.** Which model proposes and which reviews, and may either be a cloud model when the data is
   public? (When any data is `library`, section 3 already gives a non-local agent no text.)
4. **How many hidden scorings a cell may have** before its hidden split is drawn again, and whether a public
   dataset's own test split is enough as the hidden one, given that public models may have been trained on it.
5. **The caps' starting values:** dollars and hours per experiment and per day.
6. **The right-to-left and the no-space language of Stage 6.** Proposed: Arabic and Chinese, the two of their
   families for which `knowledge/kg-all-languages.md` lists a statements dataset (RED-FM). Hebrew and Japanese are the
   alternatives.
7. **The noise band for measures other than character error rate.** The gate has one band per project today; an F1
   on a few hundred mentions needs its own, or a range computed from the items.
8. **Shipped defaults through a builder step.** Is a commit to the seed file, reviewed like code, the way a measured
   default reaches a release, or should releases read the leaderboard directly?

## Open questions

- How to orchestrate the model-quality loop is the owner's question: the spec carries a proposal for the orchestration and its questions for the owner. (#8125) (asked 2026-12-19 in the master plan of 2026-11-28, §0.2 (builder pattern for models); moved #8514)
- Does 'every single step' include the four steps DISTIL says have nothing to distil (Tie Text to Lines, Find Where Readers Disagree, Make a Vector, Check) and the 12 steps that run no model? Recommended: no for those that run no model, for Find Where Readers Disagree and for Check; Make a Vector and Tie Text to Lines only when a project's scores show the chosen model is the limit. (asked 2026-12-18 in the master plan of 2026-11-28, §13 q57; moved #8514)
