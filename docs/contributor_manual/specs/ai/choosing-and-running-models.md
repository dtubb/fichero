# Choosing and running models — which model, where, tested how, and what happens when it fails — Design Spec (#8278)

> Milestone: ai-settings
> Manual: TBD — a "Which model Fichero chose, and why" section: the ranked list for each step, what the figures beside
> a model mean and where they were measured, how to compare two models on your own pages without spending, what "runs
> later, costs less" means, and what Fichero does when a provider refuses, slows down or goes away.
>
> **Status: DRAFT, 2026-12-21.** Written from the owner's request of 2026-12-20: "Get a proper spec, reviewed, done for
> speed, reliability, bugs, errors, A/B testing, choosing models. On HF Jobs and locally and cloud, use batches etc.
> Right now I just choose a Google cloud model, not sure which is best." Read against the land branch at `2836de41a6`.
> Tags: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete · [GAP] not built. Paths are
> relative to `fichero-server/src/fichero_server/`. Files this spec proposes are named in plain text until they exist.
> Section G and Stage 7 (no silent fallback, #8382) were added on 2026-12-21 from the owner's ruling of that day and are DRAFT for review.
> Section H and Stage 8 (finding readers for any script, #8383) were added on 2026-12-21 and are DRAFT for review.

## Intent

A person setting up a recipe should not have to know which model is best. For each step, and for the material in
front of them, Fichero ranks the models it could use together with the place each would run, shows what each scored,
how fast it is and what 100 pages cost, says in one sentence why the first one is first, and uses it. The person can
pick another. The ranking comes from measurements against checked text, never from a model's reputation.

What the owner observes when this is done:

1. In the recipe designer every step that runs a model shows a ranked list: model and place, quality (CER for reading
   steps, F1 for finding and extraction steps), pages an hour, dollars per 100 pages, the set the quality was measured
   on, and "why this one" in a sentence. The first row is preselected.
2. Comparing two models for a step on a held-out sample costs nothing when both have recorded answers, and a stated,
   capped amount when one needs new answers.
3. A run of 2,000 pages nobody is waiting for is offered "later, for half" (a provider's batch API) or a GPU job on
   Hugging Face, with the price and the wait of each. Pages of a project that keeps its pages on this Mac are never
   offered a place off it.
4. When a provider refuses a page, slows down, returns nonsense or goes away, the run does the sensible thing for that
   kind of failure, keeps what landed, and shows one message with one choice.
5. Before Start each step has an estimate; after the run each step has what it cost beside that estimate.

## What this spec owns, and what it builds on

This is the one spec for choosing a model and its place per step, comparing two of them, and the behaviour of a model
call under failure, load and a budget. The ten specs below keep what they own; each has a pointer to this file in its
header. Nothing below is restated here: where one of them says how a thing is done, this spec names the id.

| Spec | Keeps | This spec builds on |
|---|---|---|
| `ai/where-models-run.md` (#5582) | the model and place as a pair, the list of places, the one egress gate, lanes, fallbacks at Start | `ai.where.offers-every-place`, `ai.where.rank-pairs`, `ai.where.speed-per-pair`, `ai.where.one-egress-gate`, `ai.where.one-retry-policy`, `ai.where.provider-batch-is-an-offer`, `ai.where.prompt-prefix-cached`, `ai.where.result-cache-survives-relaunch`, `ai.where.fallback-across-places` |
| `ai/local-runtimes.md` (#5367) | how Kraken, Apple Vision, MLX and Whisper ship, load and stay resident | the residency and memory rules a local offer is ranked under |
| `ai/ai-settings.md` | provider rows, keys, the one model list | the rows an offer needs an account from |
| `ai/cloud-permission-and-spend.md` | the caps, the typed refusal for money and images, the plan knowing before Start | `ai.cloud.one-typed-refusal`, `ai.cloud.daily-cap`, `ai.cloud.monthly-cap-in-settings` |
| `compute/model-quality-loop.md` (#8125) | the unattended search: experiment record, ratchet, hidden sets, leaderboard, findings train | `mql.ratchet.*` for shipped defaults; the leaderboard is the store section 1 reads |
| `compute/training-and-evaluation.md` (#5440) | the scorers, the A/B table, the evaluation job | the scorers a comparison is judged by |
| `compute/jobs-and-fine-tuning.md` | the training job, the one trainer in three places, a model's card | `compute.tune.one-trainer-three-places`, the card the evidence is written on |
| `compute/recipe-steps-at-scale.md` (#5642, #5940) | a recipe step on a provider's batch API, Hugging Face Jobs and a cluster, batched and resumable | `compute.recipe.cloud-batch-above-threshold` and the adopt-by-id, retry-failed-lines and Stop rules of its cloud-batch section |
| `compute/remote-compute.md` | targets, packages, transfer, Slurm | the remote places an offer names |
| `compute/runner-reliability.md` (#6354, #6675) | the table of failure kinds, pause or fail, Continue | `run.fail.kinds-table`, `runner.kinds.pause-or-fail-is-the-tables` |

Also read: `harness/test-and-benchmark-system.md` (#8272; the replay seam, the scorers and the record command, which
section 2 uses and does not rebuild), `harness/building-fichero-locally.md` (#8216; the "smallest model that does
the job starts" rule, applied here to recipe steps), the engine-benchmark plan (#8263, folded into #8272), the
source-model direction (#8276; steps read the source model, section 1's profile), and the measured-speed note
`docs/contributor_manual/perf/llamacpp-vs-mlx-2026-12.md` (#8275).

## What exists today (read 2026-12-21)

| Thing | State | Where |
|---|---|---|
| Ranked readers for the reading step from the project's answers: measured here first, then period, material, script, language, published CER, installed, local, cheaper, faster | [OK] for `read-a-line` | `recipes/assemble.py:650` (`_rank_key`) |
| A bake-off on the person's own corrected pages: at least 100 lines on 2 pages, two candidates per family (Kraken, TrOCR, Apple, MLX, cloud), CER, cost for the set, pages an hour | [OK] for readers; line finders have their own table | `recipes/bakeoff.py:50` to `:57`, `:179`, `:209`, `:782` |
| A recommendation sentence: best by more than the noise band, or the cheaper or local one inside it | [OK] for readers | `recipes/bakeoff.py:513` (`recommend`) |
| Steps with a scorer | [PARTIAL]: one, `read-a-line` | `recipes/bakeoff.py:567` (`SCORED_STEPS`) |
| A recommender for text models from catalogue metadata (privacy, capability, language coverage, price); it measures nothing | [PARTIAL] | `llm/model_recommendations.py:160` |
| The gate: better, worse, too close, not measured, on CER with a noise band | [OK] for CER | `training/gate.py:19` |
| An A/B of students by CER with a noise band | [OK] for one question (reasons) | `training/reasons_ab.py:162` |
| The experiment record and validator of the quality loop | [PARTIAL]: record only | `training/experiment.py:28` |
| Providers: local (Apple, Kraken, Whisper, YOLO, spaCy, MLX servers), aggregators (OpenRouter, Hugging Face), cloud (OpenAI, Anthropic, Google and others) | [OK] as a catalogue | `llm/providers.py:32` |
| Batch clients for Anthropic, OpenAI and Gemini: cut to the provider's size cap, poll, results by custom id | [OK] | `llm/provider_batch.py:87`, `:151`, `:230` |
| A read of 100 pages or more on a batch-capable provider goes as a batch; "cheaper, later" at any size | [OK] for the two reading jobs and translate | `recipes/start.py:933`; `llm/provider_batch.py:22`, `:50` |
| A batch is priced at half | [OK] | `llm/spend.py:580` (`BATCH_SHARE`) |
| OpenRouter batch, and a batch for any step other than reading and translating | [GAP] | no client in `remote_read/cloud_batch.py` |
| A place is decided by the address calls go to; the project's rule is asked at every call | [OK] | `llm/places.py:131`, `llm/egress.py:19` |
| Hugging Face Jobs as a place to train; a remote reader for Kraken and small vision models | [PARTIAL]: the remote runner assumes a GPU (#8292) | `training/hf_jobs.py:147`; `remote_read/runner.py:218` |
| Where training runs, cheapest first | [OK] for training | `training/tune_places.py:30` |
| A router for a recipe step by size, deadline, cost cap and privacy | [GAP] | none |
| Seventeen failure kinds, each pausing or failing, some retried by the engine first | [OK] | `llm/failure.py:18`, `:25`, `:28` |
| A provider's content filter or refusal as its own kind | [GAP]: read from an attribute, mapped to other kinds | `llm/failure.py:227` |
| One retry layer: 4 retries, 1 s base, 30 s ceiling, Retry-After honoured, breaker opens after 5 failures for 30 s | [OK] | `workflows/circuit_breaker.py:57` to `:62`; `llm/retry.py:171` |
| A provider out of credit or over its limit is remembered until it answers | [PARTIAL]: in memory, lost at relaunch | `llm/provider_status.py:12`, `:22` |
| A model's read is checked before it lands: loops, too long, truncated | [OK] for reads | `llm/read_guard.py:145` |
| Cloud calls in flight: 8 per provider; one heavy local model at a time | [OK] as constants, not measured per provider | `execution/jobs.py:126` |
| A prompt prefix marked for the provider's cache | [PARTIAL]: page reads on providers that take the marker | `llm/cloud_pages.py:22` |
| A result cache keyed by model, prompt and input | [GAP] (`ai.where.result-cache-survives-relaunch`, #5949) | none |
| An estimate from booked usage once pages of the same model and job are booked | [OK] | `recipes/booked_cost.py:14`; `recipes/cloud_cap.py:224` |
| Caps per project, per day and app-wide, reserved before a call and settled after | [OK] | `llm/spend.py:385`, `:401` |
| Actual cost beside the estimate, per step, after a run | [PARTIAL]: booked per call, not shown per step against its estimate | `llm/usage.py:317` |

## 1. Choice

**The profile.** What a step is chosen for is read from the source model, not typed into code: the source's set of
languages (Glottolog languoids), its scripts (ISO 15924, private-use scripts and sign inventories included), the hand
(print, typescript, handwriting), the period and the material. Today the recipe's answers hold languages, scripts,
materials and a period (`recipes/answers.py`); #8276 makes the source model the place they are read from, with several
languages per source. A profile is those five facts; two sources with the same five share measurements.

**The offer.** A row in a step's list is a pair: a model at an exact revision, and a place with its runtime (this Mac
with MLX, Kraken, Apple Vision or Whisper; a provider online; a provider's batch; OpenRouter; Hugging Face Jobs; one of
the person's other Macs; a cluster). The pair is `ai.where.step-names-a-pair`'s.

**The figures.** Each row carries three, each with where it came from:

| Figure | Unit | Source, in order of preference |
|---|---|---|
| Quality | CER for reading and review steps; F1 for finding regions, lines, names, statements and table cells | the project's own bake-off; else the public ground-truth set whose profile matches (the sets of `docs/contributor_manual/testing/ground-truth-catalogue.yaml`, and the gate machine's `kraken-exp/gt/sets`), scored by the bench of #8272; else "not measured" |
| Speed | pages an hour at that place | measured on that place (`ai.where.speed-per-pair`); else the card's published figure, labelled so |
| Cost | US dollars per 100 pages | booked usage for that model and job; else the price list times the token assumption; a local place says "free on this Mac" and its time |

A figure never comes from a neighbouring language, script or hand. A row with no quality figure is listed after every
measured row and says "not measured on material like yours", with the offer to measure it on a sample.

**The order.** Rows are ordered by the fixed order the reading step already uses (`recipes/assemble.py:650`): hard
filters first (the script, the egress rule, memory with 2 GB of headroom); then quality in bands of the noise band
(1 point until the project has measured its own); inside a band, on this Mac before remote, cheaper, faster, smaller.
So a smaller or local model that reads within the band of the best is first, which is the rule of #8216 applied to
recipe steps. The first row is the recommendation.

**Why this one.** One sentence built from the figures, in the shape `recommend` already writes for readers: "Reads
within the noise band of the best for $0.40 per 100 pages, on this Mac." It names the runner-up when the choice was
close and the reason a better-scoring row lost (price, place, memory).

**Override.** The person picks any row with Use This; the step then says "chosen by you" and keeps that choice when
measurements change, with Undo back to the recommendation. A later measurement that puts the person's choice more
than the band behind is said once on the step, never applied.

**Targets.** The list for a step is answered from stored measurements in under 200 ms with no model call and no
network. Every step that runs a model has a scorer and at least one measured row for the nine languages of the bench's
language matrix (`testbench.corpus.language-matrix`) by the end of the model-quality milestone; a step without a
scorer says which piece it lacks.

## 2. A/B testing

**Champion and challenger.** Each step and profile has a champion (the current default) and may have one challenger
at a time. A comparison runs both on the same held-out sample: at least 100 lines on at least 2 pages for a reading
step (the bake-off's floor), at least 50 checked items for a step scored by F1. The sample is drawn once by a hash of
a salt and the item id (`training/held_out.py`) and is never trained on.

**Correction (#9353): disagreement lines are not the test set.** A line where the readers disagree is triage and training
material, never a scored item. The sample is drawn from the user's own pages and every item in it is checked by a person,
unanimous lines included (`ai.choice.ab.sample-is-person-checked`); the rules for that sample are
`source/read-any-hand.md` section P.

**Token-cheap, in three tiers.**

| Tier | What runs | Cost |
|---|---|---|
| Replay | both sides have recorded answers for every item of the sample (the answer books of `llm/provider_batch.py:338` and the replay seam of #8272, Step 6) | $0, no network; under 60 s for 100 lines |
| Budgeted | the side with missing answers asks for them once, in a run with its own cap (US$2 unless changed), and the answers are recorded | at most the cap; the sheet states the estimate before Start |
| Batch | a budgeted run of more than 100 items goes to the provider's batch API | half the online price (`llm/spend.py:580`); results within the provider's stated window |

A comparison never asks for an answer it already holds: the key is the model revision, the prompt's hash, the input's
hash and the settings that change output. A replay with a missing answer fails naming the item
(`testbench.cloud.miss-fails-loudly`); it does not call the provider.

**The significance rule.** One rule, for every step:

1. The difference is the champion's error minus the challenger's on the same items (CER summed over lines; 1 − F1).
2. The challenger **wins on quality** when the difference is more than the noise band (1 point by default) and the 95
   per cent interval of the difference, from 1,000 paired bootstrap resamples of the items, excludes zero.
3. The challenger **wins on cost** when it is inside the band and the interval's worse end is no more than one band
   behind, and it is at least 20 per cent cheaper per 100 pages or runs on this Mac where the champion does not.
4. Otherwise **too close**: the champion stays. Fewer items than the floor is **not measured**, never a verdict.

This extends the one gate (`training/gate.py:19`), which today gives better, worse, too close and not measured from
two CER figures and a band; it gains the paired interval and any step's measure
(`mql.ratchet.kept-only-if-better-on-hidden` asks for the same widening and is built once).

**How a winner becomes the default.** In a library, a winner is an offer on the step ("Reads 2.1 points better on your
120 lines; costs $0.30 more per 100 pages. Use This"), never a silent switch (`distill.offered-not-default`). For the
defaults Fichero ships, a winner is a finding of the quality loop and lands through its findings train and a builder
step (`compute/model-quality-loop.md`, section 4); this spec adds no second path.

**Rollback.** Use This records the champion it replaced. Undo restores it at any time. For the next 200 pages the new
default runs on, its share of flagged reads (`llm/read_guard.py`) and of lines the person corrects is compared with
the old champion's on its last 200; more than 2 points worse raises one offer to go back, with both figures.

## 3. Where it runs

| Place | What it is for | Leaves this Mac | Cost basis | State |
|---|---|---|---|---|
| This Mac: MLX, Kraken, Apple Vision, Whisper | anything that fits in memory; the default when quality is inside the band | no | time only | [OK] |
| A provider, online | a model no local one matches; someone is waiting | yes | per token | [OK] |
| A provider's batch (Anthropic, OpenAI, Google) | 100 pages or more that nobody is waiting for | yes | half the online price | [OK] for reading and translating |
| OpenRouter | a model whose provider the person has no key for; one key for many | yes, to OpenRouter and to the upstream it names | per token, OpenRouter's price | [PARTIAL]: a provider row; the upstream is not named on the offer |
| Hugging Face Jobs | a local-class model too big for this Mac (a GPU job), a fine-tune, a large run on CPU or GPU (#8292) | yes, to the person's own private bucket | per hour of the flavour | [PARTIAL] |
| The person's other Macs (the iMac, the Airs) | the same local runtimes with more memory or an idle machine | to a machine of the person's own | time only | [PARTIAL] (`ai.where.place-is-by-address`) |
| A cluster (Slurm) | thousands of pages; CPU and GPU partitions (#8292) | yes, to the allocation | core-hours and GPU-hours of the allocation | [PARTIAL] |

**The router.** For a step, a number of pages and the person's limits, the router picks one place and can say why.
Four inputs, applied in this order:

1. **Privacy.** A project whose pages may not leave this Mac is offered local places only; a remote place is not
   listed, it is not listed-and-refused. The question is the one egress gate's (`llm/egress.py:19`), asked before any
   ranking. OpenRouter counts as leaving to two parties.
2. **Size.** The model's one memory number against this Mac's memory (`ai.where.one-memory-number`), and the pages
   against the place's measured pages an hour.
3. **Deadline.** "Someone is waiting" (a hand run, the first pages of a project) rules out batch places. A stated
   deadline rules out any place whose estimate passes it.
4. **Cost cap.** Among what remains, the cheapest by estimate that fits the run's cap and the project's and the
   app's caps (`ai.cloud.*`); when two are within 10 per cent, the one on this Mac, then the faster.

The decision is one line on the step and on the Start sheet: "Gemini batch: $1.10 for 2,000 pages, ready by tomorrow
morning; online would be $2.20 now." Change… lists the other places with their figures, and Undo restores the
router's pick. The same rule places a remote CPU or GPU run (#8292) and an experiment of the quality loop
(`mql.route.by-size-and-cost`, which adds its stricter rule for library data); it is built once.

**Batch facts the offer states.** The discount (half), the provider's stated completion window, and that results
arrive in parts: lines that came back land as they come (`ai.where.batch-results-land-once`), failed lines are
retried alone, and Stop reaches the provider (`ai.where.batch-stop-reaches-the-provider`).

## 4. Reliability and errors

Every failure of a model call becomes one of the kinds of `llm/failure.py:18`; what the table does not name is
`unexpected`, a bug in Fichero. Two kinds are missing and are added to that one table, not to a second one:
`content-refused` (a provider's content filter or a model's refusal) and `malformed-answer` (an answer that does not
parse or fails the step's schema after the re-ask).

| What happened | Kind | The engine does, by itself | Then |
|---|---|---|---|
| Content filter or refusal | `content-refused` (new) | nothing on the same model: asking again gives the same answer | the item fails with the kind; the run goes on; at the end one offer: read the refused items with the next ranked model that may see them |
| Rate limit (429) | `rate-limited` | waits the provider's Retry-After, at most 4 retries, and halves that provider's calls in flight | pauses the run after 4; Continue resumes |
| Timeout | `network` | 2 retries with a doubled timeout | pauses; pages landed are kept |
| Malformed or truncated output | `malformed-answer` (new) | 1 re-ask with the error quoted; a truncated read is re-asked with a larger output limit | the item fails; never lands a partial answer as complete |
| A batch that ends with some lines failed or expired | per line, by its own kind | lands every good line; retries failed lines once as a new, smaller batch | the remainder is offered online, with its price |
| Provider outage (5 failures in a row; the breaker opens for 30 s) | `network` or `model-error` | fails fast while the breaker is open | after 3 openings in 10 minutes: pauses, and offers the next ranked place that is free or already accepted (`ai.where.fallback-across-places`) |
| No credit, key refused | `no-credit`, `key-refused` | no retry | pauses at once; the state is remembered across a relaunch |

**No silent wrong answers.** An answer is checked before it lands. Reads already are (`llm/read_guard.py:145`: loops,
too long for the line count, truncated). Every other step's answer is checked against its schema and against one
bound from its input (a name is a span of the text it was found in; a table has no more cells than the region has
lines × columns found). A flagged answer lands marked, counted on the step and never as the page's accepted text.

**Resumable.** A run stopped by any pause, a quit or a crash continues from what has landed: done is what landed
(`compute/recipe-steps-at-scale.md`, "State"), and a batch in flight is adopted by its id, not sent again.

**One message, one choice.** Whatever stopped, the person sees one row and one alert built from the served failure
(`RunFailure`): what happened in a sentence, how many pages landed and how many did not, and one recommended action
with at most two others. The same words reach the CLI and MCP.

**Targets.** Each of the six provider faults of the bench's fault cases (`testbench.cloud.faults-are-cases`: empty,
content filter, timeout, quota, malformed, outage) maps to a kind other than `unexpected`. A resumed run re-sends no
landed page: 0 duplicate calls on resume in the fault cases.

## 5. Speed

- **Concurrency per provider.** 8 calls in flight per provider is today's constant (`execution/jobs.py:126`). It
  becomes a ceiling found by measurement: start at 8, halve on a rate limit, add 1 after 50 clean calls, never above
  the provider's published limit for the key's tier; the figure reached is stored per provider row.
- **Batching.** Above 100 pages with nobody waiting, a provider's batch; local Kraken and MLX reads share one load per
  batch of pages (built: `recipes/start.py:933` and the one-load-per-batch rule of `source/recipes-run.md`).
- **Caching.** The prompt prefix (guide, conventions, examples) is marked for the provider's cache
  (`ai.where.prompt-prefix-cached`, #5947); target: on pages after the first of a run, at least 80 per cent of prefix
  tokens are billed as cached where the provider reports it. Results are cached by model revision, prompt hash, input
  hash and settings (`ai.where.result-cache-survives-relaunch`, #5949); target: a re-run of an unchanged step makes 0
  calls.
- **Streaming.** A call someone is watching (a hand run of one page, chat) streams, so the first words show in under
  2 s; a call nobody watches does not stream, because a streamed answer cannot go to a batch.
- **Measured ceilings (#8275).** Each runtime's pages an hour, time to first token and peak memory are measured on
  the bench's idle leg per Mac and stored; the figures on an offer are those, with the date. The first measurement
  (a 3B vision model, 4-bit, 24 GB Mac): MLX 4.5 s a page and 51 tokens a second, llama.cpp 15.4 s and 34.

## 6. Cost

- **Before Start.** Each step has its own line: pages × the per-page figure (booked usage when the project has it,
  the price list times the token assumption until then; `recipes/booked_cost.py:14`), the place, and whether it is
  the batch price. Target: after 20 booked pages of a model and job, the estimate for the rest is within 25 per cent
  of what is then booked.
- **Caps.** The run's, the project's, the day's and the app's (`ai.cloud.*`, `ai.where.cloud-spend-cap`); the lowest
  wins, a call's worst case is reserved before it is sent, and a refusal is the one typed refusal with its fixes.
- **After.** Each step shows what it booked beside what was estimated, per place, with unpriced calls counted and
  named, never shown as $0.

## What the person sees

- **Where it opens.** The ranked list is in the recipe designer (Set Up, and the step's Inspector in the Recipes
  window), under the step's model: the first row selected, "Why this one" beneath it, Change… for the rest. Compare…
  on a step opens the A/B sheet. The router's line is on the step and on the Start sheet.
- **Empty.** A step with no measured row says "Not measured on material like yours yet" with Measure on a Sample…;
  the list still shows the candidates in the fixed order.
- **Loading.** While a comparison runs, its row in Activity says the step, the two models and the tier ("Read:
  comparing 2 models on 120 lines, replayed"); the list keeps its last figures until the new ones land.
- **Error.** A comparison that cannot run says why in words (too few checked lines, an answer missing in replay, the
  cap would be passed) and changes nothing. A run's failure is the one message of section 4.
- **Acceptance.** On a project of Spanish handwriting with 120 checked lines: the Read step lists at least three
  rows with CER, pages an hour and dollars per 100 pages, each naming its set; the first has a sentence; Compare…
  between the first two finishes with no network when both are recorded; picking the second says "chosen by you" and
  Undo restores the first.

## Behaviours

### A. Choice

- `ai.choice.profile-from-the-source-model` — **[PARTIAL]** (#8278, #8276) the profile a step is chosen for is the
  source's languages, scripts, hand, period and material, read from the source model; no language, script or hand is
  named in code. Acceptance: two sources with the same five facts get the same list; a source with two languages and a
  private-use script gets a list whose rows each say which of them they were measured on. Built: the answers hold
  languages, scripts, materials and a period (`recipes/answers.py`). Not built: the hand as its own fact, and reading
  them from the source model.
- `ai.choice.ranked-per-step-and-profile` — **[PARTIAL]** (#8278) every step that runs a model has a ranked list of
  model-and-place pairs for the source's profile, each with quality (CER or F1), pages an hour and dollars per 100
  pages; within the noise band the local, cheaper, smaller pair is first. Acceptance: with planted measurements for
  three pairs on two steps, each step's list comes back in the fixed order in under 200 ms with no model call.
  Built: the order and the list for `read-a-line` (`recipes/assemble.py:650`, `recipes/bakeoff.py:513`). Not built:
  any other step (`recipes/bakeoff.py:567`).
- `ai.choice.evidence-on-every-figure` — **[GAP]** (#8278) each figure names its source: the set, the number of items,
  the date and the Fichero version for quality; measured or published for speed; booked or assumed for cost. A pair
  with no quality figure for this profile says "not measured" and is listed after every measured pair; a figure is
  never taken from another language, script or hand. Acceptance: a pair measured only on Latin print is "not measured"
  for Spanish handwriting.
- `ai.choice.why-this-one` — **[PARTIAL]** (#8278) the first row has one sentence from its figures, naming the
  runner-up when the choice was close and why a better-scoring pair lost. Acceptance: the sentence for a local pair
  inside the band of a cloud pair names both and the price. Built for readers (`recipes/bakeoff.py:513`). Not built:
  other steps, and the place in the sentence for batch and remote places.
- `ai.choice.shown-in-the-designer` — **[GAP]** (#8278) the app's recipe designer shows the list, the evidence and the
  sentence under each step's model, with the first row selected. Acceptance: the acceptance line of "What the person
  sees".
- `ai.choice.override-is-kept` — **[PARTIAL]** (#8278) a person's pick replaces the recommendation for that step, is
  marked as theirs, survives new measurements and has Undo; a measurement that puts it more than the band behind is
  said once. Acceptance: after Use This on the second row, a new measurement favouring a third changes the
  recommendation line and not the step's model. Built: Use This and kept overrides for readers
  (`recipes/bakeoff.py:651`, `:702`). Not built: the one-time notice, and other steps.

### B. A/B testing

- `ai.choice.ab.champion-and-challenger` — **[GAP]** (#8278) a step and profile has one champion and at most one
  challenger, compared on one held-out sample of at least 100 lines on 2 pages (reading) or 50 checked items (F1
  steps), drawn once and never trained on. Acceptance: a second challenger is refused while one is open; a sample of
  60 lines is "not measured".
- `ai.choice.ab.exactly-two-readers` — **[OK]** (#8278) a comparison of two named readers runs those two and no other:
  no reader is added to the selection, no print baseline, and no granularity trial. Acceptance: with six readers
  eligible, a bake-off started with `exact` and two named readers runs exactly those two; `exact` with none, one or
  three named is refused in words. Built: `exact` on `POST /api/recipes/project/bakeoffs` (`recipes/bakeoff.py`
  `candidates` and `start`); tested by
  `fichero-server/tests/unit/recipes/test_bakeoff_exact_two_8278.py`.
- `ai.choice.ab.replay-costs-nothing` — **[GAP]** (#8278, #8272) when both sides hold recorded answers for every item
  the comparison makes no provider call and opens no connection. Acceptance: a comparison over recorded answers runs
  with the network refused and books $0; one missing answer fails naming the item.
- `ai.choice.ab.new-answers-in-a-budgeted-run` — **[GAP]** (#8278) answers a side lacks are asked for once, under the
  comparison's own cap (US$2 by default), as a provider batch above 100 items, and recorded. Acceptance: a run whose
  estimate passes the cap does not start; a run stopped at the cap keeps the answers it paid for; a second comparison
  of the same pair asks for none.
- `ai.choice.ab.significance-rule` — **[PARTIAL]** (#8278) the verdict is wins on quality, wins on cost, too close or
  not measured, by the four-part rule of section 2 with a paired bootstrap interval, for any step's measure.
  Acceptance: planted pairs of scores give each of the four verdicts; the same items resampled with one seed give the
  same interval. Built: better, worse, too close and not measured from two CER figures and a band
  (`training/gate.py:19`). Not built: the paired interval, measures other than CER, the cost verdict.
- `ai.choice.ab.winner-is-offered` — **[GAP]** (#8278) a winner in a library is an offer on the step with both figures
  and the price difference; nothing switches until Use This. A shipped default changes only through the quality
  loop's findings train. Acceptance: after a winning comparison the step's model is unchanged and one offer is open.
- `ai.choice.ab.rollback` — **[GAP]** (#8278) Use This keeps the champion it replaced; Undo restores it; over the next
  200 pages a share of flagged reads or corrected lines more than 2 points worse than the old champion's last 200
  raises one offer to go back. Acceptance: planted counts 3 points worse raise the offer once; 1 point worse raises
  none.

- `ai.choice.ab.sample-is-person-checked` — **[GAP]** (#9353) a comparison's sample is drawn by hash from the user's own
  pages and every item is checked by a person, unanimous lines included; a line where the readers disagree is triage
  and training material and is never a scored item. *Tests (to write):* test_ab_sample_person_checked.py.
- `ai.choice.ab.evidence-then-confirmation` — **[GAP]** (#9353) a challenger is screened on the fit half of the sample
  and confirmed against the champion on the sealed report half before any default changes; the screening and report
  thresholds are distinct. *Tests (to write):* test_ab_confirmation_half.py.
- `ai.choice.citations-on-each-choice` — **[GAP]** (#9353) each step and model choice records its literature claims and
  the experiments that confirm them, shown as "why this step, why this model", cited through `bibliography/` and
  `citations_extract.py`. *Tests (to write):* test_choice_citations.py.

### C. Where it runs

- `ai.choice.route.privacy-first` — **[PARTIAL]** (#8278) a project whose pages may not leave this Mac is offered
  local places only, decided before any ranking by the one egress gate. Acceptance: with the project's rule set to
  stay, the list and the router name no remote place, and a recipe that names one is refused before a byte is sent.
  Built: the gate at every call (`llm/egress.py:19`). Not built: the filter on the list and the router.
- `ai.choice.route.by-size-deadline-and-cap` — **[GAP]** (#8278, #8292) the router picks a place from the pages, the
  model's memory, whether someone is waiting or a deadline is set, and the caps, in that order; within 10 per cent on
  cost the place on this Mac wins. Acceptance: with planted figures, 2,000 pages and nobody waiting go to batch; the
  same with someone waiting go online; a $0 cap goes local or to a free allocation; a deadline no place meets is said,
  with the fastest place named.
- `ai.choice.route.says-why-with-undo` — **[GAP]** (#8278) the router's pick is one line with the price and the wait of
  the pick and of the next alternative, with Change… and Undo, on the step and on the Start sheet of the app, and the
  same line in the CLI and MCP plan. Acceptance: the plan for the batch case above carries the line with both prices.
- `ai.choice.route.batch-states-discount-and-wait` — **[PARTIAL]** (#8278) a batch offer states the discount, the
  provider's stated window, and that results land in parts. Acceptance: the offer for a 500-page read carries the
  three facts. Built: the threshold, the placement and the half price (`recipes/start.py:933`, `llm/spend.py:580`).
  Not built: the window and the parts on the offer; a batch for steps other than reading and translating.
- `ai.choice.route.openrouter-names-its-upstream` — **[GAP]** (#8278) an OpenRouter offer names the upstream provider
  it will use, is priced at OpenRouter's price for that model, and meets the egress gate as leaving to both.
  Acceptance: an offer through OpenRouter for a model also offered directly shows both rows with their prices; a
  project that allows one provider by name does not thereby allow OpenRouter.
- `ai.choice.route.hf-jobs-for-what-does-not-fit` — **[PARTIAL]** (#8278, #8292) a local-class model that needs more
  memory than this Mac has is offered as a Hugging Face job with the flavour, its price an hour and the estimate for
  the pages. Acceptance: a 24 GB model on a 16 GB Mac is offered on a GPU flavour with a price, not dropped. Built:
  Hugging Face Jobs as a training place (`training/hf_jobs.py:147`). Not built: the offer for a recipe step.

### D. Reliability and errors

- `ai.choice.fail.content-refused-is-a-kind` — **[GAP]** (#8278) a content filter or a refusal is the kind
  `content-refused`: the item fails, the run goes on, the same model is not asked again, and at the end the refused
  items are offered to the next ranked model that may see them. Acceptance: a planted content-filter answer on 3 of 20
  pages leaves 17 landed, 3 failed with the kind, 0 retries, and one offer.
- `ai.choice.fail.malformed-is-a-kind` — **[PARTIAL]** (#8278) an answer that does not parse or fails its schema is
  re-asked once with the error quoted, then fails as `malformed-answer`; a truncated answer is re-asked with a larger
  limit and never lands as complete. Acceptance: a planted bad answer followed by a good one lands with 1 re-ask; two
  bad ones fail with the kind. Built: the truncation re-ask for structured answers and the read guard. Not built: the
  kind, and the one re-ask for every step.
- `ai.choice.fail.retry-fits-the-kind` — **[PARTIAL]** (#8278) retries follow the table of section 4: Retry-After and
  at most 4 for a rate limit, 2 with a doubled timeout for a timeout, 1 re-ask for a malformed answer, none for a
  refusal, no credit or a refused key. Acceptance: each planted fault is retried exactly its number of times. Built:
  the one retry layer with 4 retries and the breaker (`workflows/circuit_breaker.py:57`). Not built: the per-kind
  counts for timeouts and malformed answers.
- `ai.choice.fail.partial-batch-lands-what-came` — **[PARTIAL]** (#8278) a batch that ends with failed or expired
  lines lands every good line, retries the failed ones once as a smaller batch, and offers the remainder online with
  its price. Acceptance: a planted batch of 100 with 7 failed lines lands 93, sends 7, and after a second failure of 2
  offers those 2. Built: results by custom id and retry of failed lines (`llm/provider_batch.py:87`). Not built: the
  offer of the remainder.
- `ai.choice.fail.outage-offers-the-next-place` — **[GAP]** (#8278) three breaker openings for one provider inside 10
  minutes pause the run and offer the next ranked place that is free or already accepted; a provider's no-credit or
  over-limit state survives a relaunch. Acceptance: a planted outage pauses once with the offer; after a relaunch the
  provider's row still says why. Today the state is in memory (`llm/provider_status.py:12`).
- `ai.choice.fail.no-silent-wrong-answer` — **[PARTIAL]** (#8278) every step's answer is checked before it lands, by
  its schema and one bound from its input; a flagged answer lands marked and counted, never as accepted text.
  Acceptance: a planted name that is not a span of its text, and a table with more cells than its region allows, land
  flagged. Built for reads (`llm/read_guard.py:145`). Not built: other steps.
- `ai.choice.fail.one-message-one-choice` — **[PARTIAL]** (#8278) whatever stopped a run, the app shows one row and one
  alert from the served failure: what happened, pages landed and not, one recommended action and at most two others;
  the CLI and MCP say the same. Acceptance: each fault case of the bench yields one alert with one default action.
  Built: the served failure and its actions (`llm/failure.py:278`). Not built: the two new kinds' words and actions,
  and the landed and not-landed counts on every alert.

### E. Speed

- `ai.choice.speed.concurrency-found-per-provider` — **[PARTIAL]** (#8278) calls in flight per provider start at 8,
  halve on a rate limit, rise by 1 after 50 clean calls, stay under the provider's published limit, and the figure
  reached is stored on the provider's row. Acceptance: a stub that rate-limits above 4 settles at 4 and is not
  rate-limited again in the next 200 calls. Built: the constant 8 (`execution/jobs.py:126`).
- `ai.choice.speed.streams-only-when-watched` — **[GAP]** (#8278) a call someone is watching streams and shows its
  first words in under 2 s; a call nobody watches does not stream. Acceptance: a hand run of one page streams; the
  same step in a 200-page run does not.
- `ai.choice.speed.ceilings-are-measured` — **[GAP]** (#8278, #8275) each runtime's pages an hour, time to first token
  and peak memory are measured per Mac on the bench's idle leg and are the figures an offer shows, with their date.
  Acceptance: an offer for a local model on a Mac with a stored measurement shows that figure and date; one without
  shows the published figure, labelled.

### F. Cost

- `ai.choice.cost.estimate-per-step-before-start` — **[PARTIAL]** (#8278) the Start sheet has one line per step:
  pages, per-page figure and its basis, place, batch or online. Acceptance: a two-step recipe on two places shows two
  lines that add up to the total. Built: the estimate from booked usage and the cap line
  (`recipes/booked_cost.py:14`, `recipes/cloud_cap.py:224`). Not built: one line per step with its basis and place.
- `ai.choice.cost.actuals-beside-estimates` — **[PARTIAL]** (#8278) after a run each step shows what it booked beside
  its estimate, per place, with unpriced calls counted and named. Acceptance: a run with one unpriced model shows its
  calls as "price not known: 12 calls", not $0. Built: booking and totals per call (`llm/usage.py:317`). Not built:
  the per-step comparison.

### G. No silent fallback, and an alert instead of a quiet failure (owner 2026-12-21, #8382; DRAFT for review)

The owner's ruling of 2026-12-21, paraphrased: no silent fallbacks, and alert instead of failing quietly. Found on
the test engine that day: Transcribe on a page in traditional Mongolian script ended as done in 2 seconds with one
Cyrillic library label read. The reader the step named, a local model, was not installed; the run used Apple Vision,
which does not read the script, and reported success. Cloud runs failed the other way: a refused key (401) and a
budget guardrail (403) were shown as "paused by user" (#8377). The rule holds everywhere a reader, model, provider,
key or step is chosen.

What the code does today, read on 2026-12-21. `recipes/start.py::local_models_this_mac_cannot_serve` refuses a local
model the Mac cannot serve, and leaves out one that is only not installed: "the plan offers its download and any
installed model instead" (#5583). When a step's provider has no key, `start.plan_start` runs the next local entry of
the step's ranked `chain` on its own and records it in the plan's `fallbacks` with `used: true`
(`source.recipe.candidates-fallback-chain`, `source.recipe.missing-key-never-substitutes`). The call that put Apple
Vision in the Mongolian run was not traced in this pass; Step 7.1 finds it with its failing test first.

Three lines elsewhere say part of this and stand as written: `runner.no-fallback-without-asking` ([OK] in
`compute/runner-reliability.md`), `ai.where.fallback-free-and-asked` and `ai.where.no-first-provider-fallback`
([OK] in `ai/where-models-run.md`). The finding contradicts the first; Step 7.1's test decides whether its tag
holds, and this spec does not retag it. The ranked chain running by itself is narrower under this ruling than under
the one of 2026-10-17 those two `source.recipe.*` lines record; question 5 asks whether a ranked chain counts as
named in advance.

- `ai.choice.nofallback.unrunnable-reader-stops-the-step` — **[BROKEN]** (#8382; Fichero Server; owner 2026-12-21;
  DRAFT) when the reader, model or provider a step names cannot run (not installed, a key missing or refused, a
  budget or cap reached, the page's script not supported), the step stops for the pages it cannot do and no other
  reader is used in its place. Nothing a substitute produced is saved. Today a model that is only not installed is
  not refused and an installed one is used instead, and the test engine saved an Apple Vision reading for a step
  that named another reader. *Test (to write):* test_no_silent_fallback_8382.py,
  test_a_model_not_installed_stops_the_step_and_saves_no_apple_vision_reading.
- `ai.choice.nofallback.stop-raises-an-alert` — **[PARTIAL]** (#8382; Fichero Server and app; owner 2026-12-21;
  DRAFT) a step stopped by the line above raises an alert: a row in Activity with the reason, a notification, and
  from the CLI and MCP a non-zero exit with the reason in words. It is never shown as done, and never as paused by
  the person. *Built:* the served failure with its words and actions (`llm/failure.py`), read by the app's one alert
  and by the CLI and MCP (`ai.choice.fail.one-message-one-choice`, `runner.cli-mcp.same-words`). *Not built:* the
  failure for a reader not installed and for a script not supported; the notification for these. *Test (to write):*
  test_no_silent_fallback_8382.py, test_a_stopped_step_is_a_failure_row_and_a_non_zero_exit; ReaderCannotRunAlertTests,
  theAlertNamesTheReasonAndIsNotShownAsPaused.
- `ai.choice.nofallback.refused-key-and-budget-say-the-providers-words` — **[BROKEN]** (#8382, #8377; Fichero Server;
  owner 2026-12-21; DRAFT) a refused key (401) and a budget or guardrail refusal (403) are failures of their own
  kinds, shown with the provider's own words and the provider's name; neither is shown as "paused by user", which is
  what a person's own Pause is called (`execution/cancellation.py`). The tag rests on the finding of 2026-12-21 on
  the test engine; it was not reproduced in this pass. *Test (to write):* test_no_silent_fallback_8382.py,
  test_a_401_and_a_403_alert_with_the_providers_words_and_are_not_paused_by_user.
- `ai.choice.nofallback.fallback-only-when-named-in-advance` — **[PARTIAL]** (#8382; Fichero Server; owner
  2026-12-21; DRAFT) another reader runs in place of the named one only when the recipe or the person named it as
  the fallback before the run started; with none named, the step stops. *Built:* the plan's `fallbacks` entries
  (`from`, `to`, `why`, `used`), and a place offered at Start and used only on the person's press
  (`ai.where.fallback-free-and-asked`). *Not built:* a fallback a recipe step or a person declares, kept apart from
  the ranked `chain`; today a local entry of the ranked chain runs by itself when a key is missing. *Test (to
  write):* test_no_silent_fallback_8382.py, test_with_no_fallback_named_the_step_stops and
  test_a_named_fallback_runs_in_its_place.
- `ai.choice.nofallback.recorded-on-each-page` — **[GAP]** (#8382; Fichero Server; owner 2026-12-21; DRAFT) a page
  read by a fallback records it on the page's reading: "fell back from X to Y because Z", with the run. Today the
  record is one entry a step in the Start plan, on no page. *Test (to write):* test_no_silent_fallback_8382.py,
  test_a_declared_fallback_is_recorded_on_each_page_it_read.
- `ai.choice.nofallback.undeclared-script-is-flagged-not-done` — **[GAP]** (#8382; Fichero Server; owner 2026-12-21;
  DRAFT; with `ai.choice.fail.no-silent-wrong-answer` and `readers.kinds.apple-vision-says-what-it-reads`) a result
  produced by a reader whose card does not declare the page's script is flagged, and the page is not counted as done
  for that step: the run's summary counts it apart, and the step is offered again with a reader that declares the
  script. *Test (to write):* test_no_silent_fallback_8382.py,
  test_a_reading_by_a_reader_that_does_not_declare_the_script_is_flagged_and_not_done.
- `ai.choice.nofallback.wait-and-run-sheet-show-the-way-out` — **[PARTIAL]** (#8382; app and CLI; owner 2026-12-21;
  DRAFT) the CLI's `--wait` and the app's run sheet show the reason a step stopped and the way out as an action:
  install the model, fix the key, raise the cap, or pick a reader. *Built:* `--wait` prints a run's failure words
  and fix (`runner.cli-mcp.same-words`); the app's alert carries the served actions. *Not built:* these four ways
  out for these reasons, in both. *Test (to write):* test_cli_wait_shows_the_way_out_8382 (fichero-cli/tests);
  RunSheetWayOutTests, eachReasonOffersItsWayOut.

### H. Finding readers for any script (#8383, #8373, #8342; DRAFT for review)

From #8383, with the owner's addition of 2026-12-21 under #8382: improve the search itself (better ranking and
recall), and test readers both locally on MLX and on Hugging Face inference. Tried on 2026-12-21 with
`fichero models search-hf --search`, a keyword search: "burmese ocr" and "syriac htr" each found a useful reader;
"mongolian ocr", "traditional mongolian" and "ethiopic ocr" found nothing; "geez" and "yi ocr" matched names of
unrelated models.

What exists, read on 2026-12-21. `recipes/discovery.py` gathers reader candidates as cards the one set of rules
ranks, from the shipped cards, the MLX models installed here, Kraken's model repository on Zenodo and Hugging Face
(`search_hugging_face`, by language, hand tags and words; only builds this Mac can run).
`search_hugging_face_for_step` lists a step's job runnable first, then by downloads, and lists a build this Mac
cannot run with the reason (`ai.where.never-dropped-silently`). `api/routes/system/recipes.py::htr_united_datasets`
reads HTR-United. `api/routes/ai/models.py::search_hf_models` is the keyword route the command above calls. No
search takes a script. Section A's ranking (`ai.choice.ranked-per-step-and-profile`) orders what a search found; it
does not find.

- `ai.choice.find.by-script-and-language` — **[PARTIAL]** (#8383; Fichero Server; DRAFT) readers are searched by the
  page's script (ISO 15924: Mong, Yiii, Ethi, Mymr, Syrc) and language (ISO 639-3, Glottolog where the language has
  no code), read from the unit's resolved facts (`source.inherit.*` in
  `source/folders-attributes-prototypes-recipes.md`). A match is a model whose tags name the language or script, or
  whose card text does, or a multilingual reader whose card lists the script. *Built:* the search by language.
  *Not built:* the script as a key, the card text, the multilingual readers, and the same search behind
  `models search-hf`. *Test:* `fichero-server/tests/unit/recipes/test_reader_search_wide_5660.py` (by language);
  test_reader_search_by_script_8383.py, test_a_mong_script_search_finds_the_models_that_declare_mong (to write).
- `ai.choice.find.language-aliases-match-in-the-final-filter` — **[OK]** (#8282; step `ms-aliases-final`; Fichero Server)
  a card published under another tag for the project's language (`ott` for `ota`, `zh` for `lzh`, `syr` for `syc`, and
  the reverse) is kept by the final project filters as it is by the search: one alias table (`recipes/names.py`),
  read by the search and by `for_the_project` and `_fits_project`; no language is named in the filter code. *Test:*
  `fichero-server/tests/unit/recipes/test_language_aliases_final_filter_8282.py`.
- `ai.choice.find.every-source` — **[PARTIAL]** (#8383; Fichero Server; DRAFT) one search asks every source and
  answers one list: Hugging Face by language and script tags; Kraken's repository on Zenodo and HTR-United;
  Calamari, PaddleOCR and Tesseract models; MLX builds; and the vision models offered through OpenRouter and Hugging
  Face inference. A source that could not be reached is named in the answer, never left out quietly. *Built:*
  Hugging Face, Kraken's repository, the installed MLX models, HTR-United's datasets. *Not built:* Calamari,
  PaddleOCR and Tesseract (`source.model.tesseract-provider`) as sources, and the hosted vision models as
  candidates for a script. *Test:* `fichero-server/tests/unit/recipes/test_model_discovery.py`;
  test_reader_search_by_script_8383.py, test_every_source_answers_or_is_named_as_unreached (to write).
- `ai.choice.find.ranked-with-format-and-runs-here` — **[PARTIAL]** (#8383; Fichero Server; DRAFT) the list ranks
  readers first: models whose task is image to text or image and text to text, a declared match of script and
  language above a match in the card's text, above a general model. Each row says its format (MLX, GGUF, Kraken,
  Calamari, PaddleOCR, hosted) and whether this Mac can run it, with the reason when it cannot. A model that is not
  a reader (a chat model, a reader for comics) is not in the list for matching a word of its name. *Built:* runnable
  first then downloads for a step's job; a build this Mac cannot run listed with why. *Not built:* the order above,
  the format on every row, and names no longer matching. *Test:*
  `fichero-server/tests/unit/recipes/test_step_search_drops_nothing_silently_5519.py`,
  `fichero-server/tests/unit/recipes/test_hub_discovery_quality_5594.py`; test_reader_search_by_script_8383.py,
  test_declared_matches_rank_first_and_each_row_says_its_format (to write).
- `ai.choice.find.general-model-is-labelled` — **[GAP]** (#8383; Fichero Server; DRAFT) a general multilingual
  vision model that does not declare the script is offered only labelled as such ("general model: does not declare
  Mongolian script"), below every model that declares it. A folder in Mong script is proposed only models that
  declare Mong, or general models with that label. *Test (to write):* test_reader_search_by_script_8383.py,
  test_a_mong_folder_is_proposed_only_declared_or_labelled_general_models.
- `ai.choice.find.recall-is-measured-on-a-fixture` — **[GAP]** (#8383, #8382; Fichero Server; DRAFT) the search is
  tested against a fixture catalogue of tagged models, with a list of queries and the models each must find and must
  not: the probes of 2026-12-21 are its first rows (Burmese and Syriac found; a tagged Mongolian and an Ethiopic
  reader found by script; "geez" and "yi ocr" returning no unrelated model). A change to the search that loses a
  listed model fails. *Test (to write):* test_reader_search_recall_8383.py,
  test_each_listed_query_finds_its_models_and_none_it_must_not.
- `ai.choice.find.tried-on-a-sample-page-before-proposed` — **[PARTIAL]** (#8383, #8382; Fichero Server; DRAFT) a
  found reader is tried on a sample page of the unit before it is proposed: locally for an MLX or Kraken model this
  Mac can run, on Hugging Face inference for one it cannot or one that is hosted, under the egress gate and the
  spend cap (`ai.where.one-egress-gate`). The proposal carries what the try read and how long it took; a reader
  that returned nothing, or text in another script, is listed as tried and not proposed. *Built:* readers compared
  on a project's pages on this Mac (`recipes/bakeoff.py`). *Not built:* the try of a found reader before it is
  proposed, and Hugging Face inference as a place for it. *Test (to write):* test_reader_try_before_proposing_8383.py,
  test_a_found_reader_is_tried_locally_or_on_inference_and_one_that_reads_nothing_is_not_proposed.
- `ai.choice.find.results-feed-candidates-and-cards` — **[PARTIAL]** (#8373, #8342, #8383; Fichero Server; DRAFT)
  what the search found is written once and read twice: as the candidates of the recipe's read step
  (`ai.choice.ranked-per-step-and-profile`), so a folder's script proposes readers that can read it, and on the
  model, script and language cards (`models.cards.script-and-language-cards` in
  `ui/models-and-compute-window.md`: "open models", "gaps"). *Built:* a found model becomes a card the ranking
  reads. *Not built:* the script and language cards, and a folder's own script as the search's key. *Test (to
  write):* test_reader_search_by_script_8383.py, test_a_found_reader_is_a_candidate_and_is_on_its_scripts_card.
- `ai.choice.find.none-found-is-an-explicit-answer` — **[GAP]** (#8383, #8382; Fichero Server and app; DRAFT; with
  `source.onboard.nothing-fits-names-nearest`) when no reader is found for a script, the answer says so: "No known
  reader for <script>. Try a closed model, or train one.", with those two as actions. No reader is substituted
  (`ai.choice.nofallback.unrunnable-reader-stops-the-step`), and the script's card lists it under gaps. *Test (to
  write):* test_reader_search_by_script_8383.py, test_no_reader_found_is_an_explicit_answer_with_two_ways_on;
  NoReaderFoundTests, theAnswerNamesTheScriptAndOffersAClosedModelOrTraining.

## Build order

Fifteen steps, each about one worker-hour, engine before app. Steps other specs already hold are named in the table
after the list and are not repeated here.

### Stage 1 — The list and its evidence

#### Step 1.1 — The profile from the answers and the source model (#8278)
- Behaviours: `ai.choice.profile-from-the-source-model`
- Tests: test_choice_profile.py (to write, in the engine's recipes unit tests)
- Size: S

#### Step 1.2 — A ranked list for every scored step, with the evidence on each figure (#8278)
- Behaviours: `ai.choice.ranked-per-step-and-profile`, `ai.choice.evidence-on-every-figure`
- Tests: test_choice_ranked_list.py (to write, in the engine's recipes unit tests)
- Size: M

#### Step 1.3 — The sentence, and an override that is kept (#8278)
- Behaviours: `ai.choice.why-this-one`, `ai.choice.override-is-kept`
- Tests: test_choice_why_and_override.py (to write, in the engine's recipes unit tests)
- Size: S

### Stage 2 — A/B

#### Step 2.1 — Champion, challenger and the held-out sample (#8278)
- Behaviours: `ai.choice.ab.champion-and-challenger`
- Tests: test_ab_champion_challenger.py (to write, in the engine's training unit tests)
- Size: S

#### Step 2.2 — The significance rule on the one gate (#8278)
- Behaviours: `ai.choice.ab.significance-rule`
- Tests: test_ab_significance_rule.py (to write, in the engine's training unit tests)
- Size: M

#### Step 2.3 — Replay for nothing, new answers under a cap (#8278)
- Behaviours: `ai.choice.ab.replay-costs-nothing`, `ai.choice.ab.new-answers-in-a-budgeted-run`
- Tests: test_ab_replay_and_budget.py (to write, in the engine's training unit tests)
- Depends on: 2.1
- Size: M

#### Step 2.4 — A winner is an offer; rollback (#8278)
- Behaviours: `ai.choice.ab.winner-is-offered`, `ai.choice.ab.rollback`
- Tests: test_ab_offer_and_rollback.py (to write, in the engine's training unit tests)
- Depends on: 2.2
- Size: M

#### Step 2.5 — A person-checked sample, evidence then confirmation, and the citations on each choice (#9353)
- Behaviours: `ai.choice.ab.sample-is-person-checked`, `ai.choice.ab.evidence-then-confirmation`, `ai.choice.citations-on-each-choice`
- Tests: test_ab_sample_person_checked.py, test_ab_confirmation_half.py, test_choice_citations.py
- Files: the comparison sample and the choice card (named by its Tests line); the rule it uses is `training/evaluation.py` (existing)
- Depends on: 2.4
- Size: M
- Done when: a disagreement line is refused as a scored item, a challenger's default change waits for the report half, and each choice shows its citations.

Waits for `source/read-any-hand.md` Steps 0.6 and 0.7, which build the person-checked audit sample and the paired statistics.

### Stage 3 — The router

#### Step 3.1 — Privacy first, then size, deadline and cap (#8278)
- Behaviours: `ai.choice.route.privacy-first`, `ai.choice.route.by-size-deadline-and-cap`
- Tests: test_route_recipe_step.py (to write, in the engine's recipes unit tests)
- Depends on: 1.2
- Size: M

#### Step 3.2 — What a batch, an OpenRouter and a Hugging Face offer state (#8278)
- Behaviours: `ai.choice.route.batch-states-discount-and-wait`, `ai.choice.route.openrouter-names-its-upstream`, `ai.choice.route.hf-jobs-for-what-does-not-fit`
- Tests: test_route_offers_state_their_facts.py (to write, in the engine's recipes unit tests)
- Size: M

### Stage 4 — Failures

#### Step 4.1 — The two new kinds and the retry counts (#8278)
- Behaviours: `ai.choice.fail.content-refused-is-a-kind`, `ai.choice.fail.malformed-is-a-kind`, `ai.choice.fail.retry-fits-the-kind`
- Tests: test_failure_kinds_refused_and_malformed.py (to write, in the engine's llm unit tests)
- Size: M

#### Step 4.2 — Partial batches, outages and the remembered provider state (#8278)
- Behaviours: `ai.choice.fail.partial-batch-lands-what-came`, `ai.choice.fail.outage-offers-the-next-place`
- Tests: test_partial_batch_and_outage.py (to write, in the engine's llm unit tests)
- Size: M

#### Step 4.3 — Every step's answer is checked before it lands (#8278)
- Behaviours: `ai.choice.fail.no-silent-wrong-answer`
- Tests: test_answer_checked_before_it_lands.py (to write, in the engine's workflows unit tests)
- Size: M

### Stage 5 — Speed and cost

#### Step 5.1 — Concurrency found per provider, streaming only when watched, measured ceilings on the offer (#8278)
- Behaviours: `ai.choice.speed.concurrency-found-per-provider`, `ai.choice.speed.streams-only-when-watched`, `ai.choice.speed.ceilings-are-measured`
- Tests: test_provider_concurrency_and_streaming.py (to write, in the engine's jobs unit tests)
- Size: M

#### Step 5.2 — One estimate line per step, and actuals beside it (#8278)
- Behaviours: `ai.choice.cost.estimate-per-step-before-start`, `ai.choice.cost.actuals-beside-estimates`
- Tests: test_cost_per_step_estimate_and_actual.py (to write, in the engine's recipes unit tests)
- Size: M

### Stage 6 — The app

#### Step 6.1 — The list, the sentence, the router's line and the one alert in the app (#8278)
- Behaviours: `ai.choice.shown-in-the-designer`, `ai.choice.route.says-why-with-undo`, `ai.choice.fail.one-message-one-choice`
- Tests: ModelChoiceListTests (to write, in the app's unit tests)
- Size: M

Step 6.1 is built after Steps 1.3, 3.1 and 4.1 have landed.

### Stage 7 — No silent fallback (section G; #8382; DRAFT for review)

Before the other stages: it is a fault that reports wrong work as done. Each step writes its failing test first.

#### Step 7.1 — A reader that cannot run stops the step and alerts; a refused key and a budget say so (#8382, #8377)
- Behaviours: `ai.choice.nofallback.unrunnable-reader-stops-the-step`, `ai.choice.nofallback.stop-raises-an-alert`, `ai.choice.nofallback.refused-key-and-budget-say-the-providers-words`
- Tests: test_no_silent_fallback_8382.py (to write, in the engine's recipes unit tests), ReaderCannotRunAlertTests (to write, in the app's unit tests)
- Size: M

Area: Fichero Server, the Start plan and the read step (`recipes/start.py`, `workflows/tools/transcribe.py`,
`llm/failure.py`, `execution/cancellation.py`). The test plants a step naming a local model that is not installed
and a page in Mong script, runs it, and expects a failure row with the reason and no reading saved by another
reader; it also finds which call used Apple Vision in the run of 2026-12-21. A planted 401 and 403 each end as a
failure of its kind with the provider's words. The result decides the tag of `runner.no-fallback-without-asking`.

#### Step 7.2 — A fallback only when named in advance, recorded on each page (#8382)
- Behaviours: `ai.choice.nofallback.fallback-only-when-named-in-advance`, `ai.choice.nofallback.recorded-on-each-page`
- Tests: test_no_silent_fallback_8382.py (to write)
- Depends on: 7.1
- Size: M

Area: Fichero Server, the recipe's step and the reading's record (`recipes/start.py`, `recipes/recipe.py`,
`models/readings.py`). A recipe step and the Start sheet can name a fallback reader; only that one runs in place of
the named reader, and each page it reads records from, to and why. The ranked chain no longer runs by itself,
subject to question 5.

#### Step 7.3 — A reading by a reader that does not declare the script is flagged, not done (#8382)
- Behaviours: `ai.choice.nofallback.undeclared-script-is-flagged-not-done`
- Tests: test_no_silent_fallback_8382.py (to write)
- Depends on: 7.1
- Size: S

Area: Fichero Server, the read guard and the done count (`llm/read_guard.py`, `recipes/done.py`). The page's
resolved script is checked against the reader's card when the reading lands; a mismatch flags the reading and the
page stays not done for the step.

#### Step 7.4 — `--wait` and the run sheet show the reason and the way out (#8382)
- Behaviours: `ai.choice.nofallback.wait-and-run-sheet-show-the-way-out`
- Tests: test_cli_wait_shows_the_way_out_8382 (to write, fichero-cli/tests), RunSheetWayOutTests (to write)
- Depends on: 7.1
- Size: S

Area: the CLI (`fichero-cli/src/fichero_cli/__main__.py`) and the app's run sheet
(`App/Menus/FocusedCommands/RunSheet/`). Each of the four reasons carries its action from the served failure;
neither surface words a reason of its own.

### Stage 8 — Finding readers for any script (section H; #8383, #8373, #8342; DRAFT for review)

After Step 7.1, so that a search that finds nothing has a stop to rely on.

#### Step 8.1 — One search by script and language over every source (#8383)
- Behaviours: `ai.choice.find.by-script-and-language`, `ai.choice.find.every-source`
- Tests: test_reader_search_by_script_8383.py (to write), fichero-server/tests/unit/recipes/test_reader_search_wide_5660.py, fichero-server/tests/unit/recipes/test_model_discovery.py
- Size: M

Area: Fichero Server, discovery (`recipes/discovery.py`, `api/routes/ai/models.py`). `search_hugging_face` gains the
script as a key and reads tags and card text; Calamari, PaddleOCR and Tesseract models and the hosted vision models
join as sources that answer cards; `models search-hf` calls the same search, and its keyword route is removed with
its callers moved.

#### Step 8.2 — Ranking, the format on every row, general models labelled, recall on a fixture (#8383)
- Behaviours: `ai.choice.find.ranked-with-format-and-runs-here`, `ai.choice.find.general-model-is-labelled`, `ai.choice.find.recall-is-measured-on-a-fixture`
- Tests: test_reader_search_by_script_8383.py (to write), test_reader_search_recall_8383.py (to write)
- Depends on: 8.1
- Size: M

Area: Fichero Server, discovery and the ranking rules (`recipes/discovery.py`, `recipes/assemble.py`). The fixture
catalogue of tagged models and the list of queries are written first; the order and the label follow until the
list passes.

#### Step 8.3 — A found reader is tried on a sample page, locally or on Hugging Face inference (#8383, #8382)
- Behaviours: `ai.choice.find.tried-on-a-sample-page-before-proposed`
- Tests: test_reader_try_before_proposing_8383.py (to write)
- Depends on: 8.2
- Size: M

Area: Fichero Server, the bake-off and the places (`recipes/bakeoff.py`, `recipes/samples.py`,
`recipes/where_it_runs.py`). The try is the bake-off on one sample page, with Hugging Face inference added as a
place for it under the egress gate and the cap; its answers are recorded so the tests replay them.

#### Step 8.4 — What was found feeds the candidates and the cards; none found is an explicit answer (#8383, #8373, #8342)
- Behaviours: `ai.choice.find.results-feed-candidates-and-cards`, `ai.choice.find.none-found-is-an-explicit-answer`
- Tests: test_reader_search_by_script_8383.py (to write), NoReaderFoundTests (to write, in the app's unit tests)
- Depends on: 8.2
- Size: M

Area: Fichero Server, the recipe's candidates and the cards (`recipes/assemble.py`, `recipes/cards.py`); app, the
designer's reader list. With `ui/models-and-compute-window.md` Step 9.3 (the script and language cards) and
`source/folders-attributes-prototypes-recipes.md` Step 2.1 (a folder's script).

### Steps other specs already hold (named, not repeated)

| Needed here for | The step that builds it |
|---|---|
| Recorded answers replayed for every call kind, a miss that fails loudly, no network | `harness/test-and-benchmark-system.md`, Step 6 (#8272) |
| Fault answers as cases (content filter, timeout, quota, malformed) | the same spec, Step 7 |
| Recording new answers only by an explicit, budgeted command | the same spec, Step 8 |
| One scorer per measure (CER, WER, span F1, cell F1) | the same spec, Step 1 |
| Measured per-step speed figures and the idle leg (#8263, #8275) | the same spec, Steps 9 and 14 |
| The gate on any step's measure | `compute/model-quality-loop.md`, Step 2.1 (#8125) |
| Routing by data class for unattended runs | the same spec, Step 3.1 |
| The leaderboard the list reads, and a shipped default landing as an offer | the same spec, Steps 5.1 and 5.4 |
| Offers at every place, and the bake-off at any place | `ai/where-models-run.md`, build order items 5 and 6 (#5582, #5533) |
| Fallback across places during a run | the same spec, item 9 (#5592) |
| Prompt-prefix cache and the result cache | `ai.where.prompt-prefix-cached` (#5947), `ai.where.result-cache-survives-relaunch` (#5949) |
| The cloud batch in the recipe runner; Hugging Face Jobs for a recipe's steps | `compute/recipe-steps-at-scale.md`, Steps 1.2 and 1.3 (#5940, #6233) |
| CPU as well as GPU on Hugging Face Jobs and clusters, and the place chooser's pilot | `source/recipes-run.md`, the remote-CPU section (#8292) |
| The pause-or-fail and retry columns of the kinds table | `compute/runner-reliability.md`, Step 1.1 (#6675) |
| Reading cards: the shipped default chain per language and script, with its measured result | `source/reading-cards.md` (#8293) |
| The step's Inspector in the Recipes window, where the list and Compare… sit | `ui/recipes-window.md`, Stage 1 (#7702 to #7705) and Step 3.1 (#7708) |

## Test matrix

| Area | Engine tests | App tests |
|---|---|---|
| Choice | the profile, the ranked list, evidence, the sentence, the override | the list in the designer |
| A/B | sample floor, four verdicts, replay with the network refused, the cap, offer, rollback | the Compare… sheet |
| Router | privacy filter, the four planted cases, the three offers' facts | the line with Change… and Undo |
| Failures | one test per row of section 4's table, on the bench's fault cases | one alert, one default action |
| Speed and cost | the concurrency stub, streaming on and off, per-step lines | the Start sheet's lines |

## Open questions for the owner

1. The comparison's default cap is US$2. Is that the right order of size, or should it follow the project's cap?
2. "Wins on cost" lets a cheaper or local model replace a champion it does not beat on quality (inside the band).
   Should that always be an offer, as written, or the default for a new project only?
3. OpenRouter is treated as leaving to two parties. Should a project that allows a provider by name also allow that
   provider's models through OpenRouter?
4. The rollback watch is 200 pages and 2 points. Both are proposals with no measurement behind them yet.
5. **A ranked chain and "named in advance" (#8382).** Today a step carries the ranked list of the other readers that
   passed the rules, and a local one runs by itself when the first has no key (ruled 2026-10-17). Under the ruling of
   2026-12-21, does that ranked list count as a fallback the recipe named in advance, or must a fallback be named by
   the recipe's author or the person, one by one? Section G is written for the second.
