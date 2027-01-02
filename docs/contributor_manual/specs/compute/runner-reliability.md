# Runner reliability — one contract for every place work runs — Design Spec (#6354, #6675)

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps the table of failure kinds, pause or fail, and Continue.

> Milestone: recipes-run (the open issues sit there, in `activity` and in `ai-settings` until the milestone hygiene in
> "Issue triage" below is done; this spec names no milestone of its own on purpose)
> Manual: TBD — a "When a run stops" section: what a paused run looks like, what Continue does, which problems Fichero
> fixes by itself and which it asks about, and why automatic work goes slower while you use the Mac.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-18** (the reviewer, from the owner's concern of 2026-11-18;
> the owner approves). Written from the review `docs/contributor_manual/reviews/2026-11-18-runner-reliability.md`, whose
> findings cite the code; nothing here was run.
> Tags: **[OK]** built and pinned by a test that ran · **[PARTIAL]** exists in part or not wired · **[GAP]** designed, not
> built · **[BROKEN]** built and contradicting the line. Every non-[OK] line cites an issue.
>
> **What this spec is.** The ONE contract the runners agree to, wherever work runs: on this Mac (Kraken, spaCy, the
> search embedder, OpenCV, YOLO, MLX and oMLX models, Apple Intelligence and Foundation Models, Whisper), at a cloud
> provider (OpenRouter, OpenAI, Anthropic, Google, Hugging Face's router), at another Mac, on a cluster (Slurm, ACENET), or
> as a Hugging Face Job. It does not replace the specs that own each runner; it names what each must do when work goes
> wrong, and points at the one table, the one pause path and the one place it is shown. Where an owning spec says
> otherwise, THIS file wins and the other's line is marked superseded in the same commit (the integration of 2026-11-18 did
> that for the lines listed under "Changes to existing behaviours").
>
> **What it builds on, by name.** The failure kinds table is `run.fail.kinds-table` (section F below; carried from
> the former failure-alerts spec, merged into this file on 2026-11-18), built as
> `fichero-server/src/fichero_server/llm/failure.py` (`RunFailure`, `classify`, `row_words`). The pause path is the one
> `execution/cancellation.request_pause` → `_finish_as_paused` path that a person's Pause, the spend cap
> (`llm/spend._ask_run_to_pause`) and a rate limit (`llm/retry._pause_the_run_for`) already take. The surface is the
> Activity pane (`ui/activity-pane.md`: the states table, `activity.pane.failure-with-its-fix-in-the-row`,
> `activity.pane.blocked-under-its-blocker`) and the alert of `run.fail.alert-on-a-failed-run`. The recipe's own rules are
> `source/recipes-run.md` section 13 (a page waits for its inputs; models fetched first; no empty done).
>
> **Owns / Does not own.** This spec OWNS how work fails, pauses and goes on, wherever it runs: the one table of failure
> kinds with their words, fixes and actions, which kinds pause and which fail, the one pause path and Continue, the one alert
> and the bug report, memory holds, and what every runner (local, cloud, remote) must do when work goes wrong. It does NOT
> own: the Activity window, pane and its rows, lanes and throttle (`ui/activity-pane.md`); a recipe run's journey from Start
> to the summary (`source/recipes-run.md`); designing a recipe and the Set Up screens (`source/recipe-designer.md`); the
> Models and Cluster window, every model and place and its account (`ui/models-and-compute-window.md`); which model and
> place a step chooses, egress and the spend caps (`ai/where-models-run.md`, `ai/cloud-permission-and-spend.md`).

## Intent (the design)

A person starts work and can leave. Anything that goes wrong is one of a fixed set of kinds; each kind has words a
person can read, a fix they can do, and a rule: the engine fixes it by itself (retry, back off, wait for a download,
free a model), or it PAUSES the work and asks, or, for a thing that cannot mend (a bug, a bad request), it FAILS that
item and goes on with the others. Nothing is ever silent: no page is counted done that holds nothing, no step runs on a
page whose inputs are missing, no line found is dropped without a word, no model is swapped for another without asking.
A paused run keeps what it did, says why it waits in one place (its Activity row, and one alert per cause), and goes
on from the first item not done when the person presses Continue. The same words reach the app, the CLI and MCP from the
engine; no client classifies. And automatic work never makes the Mac unusable: one heavy model at a time, pages held
while the Mac pages, half the cores while the person works.

## Prior art / best practices (don't invent from scratch)

- **Job queues that survive their workers** (Sidekiq, Celery acks-late, Postgres `SKIP LOCKED`): a failure is a typed
  reason on the row, a retry is bounded, a dead lease returns the row to waiting. The former Activity spec
  adopts this; this spec adds the rule that a failure the person can mend pauses rather than fails.
- **Circuit breakers and retry budgets** (Hystrix, Google SRE's "retry budgets"): classify by status, honour
  `Retry-After`, bound the sends per item. Built in `workflows/circuit_breaker.py` and `llm/retry.py`; this spec makes the
  classification the one table's and the budget's end a pause, not a failed page.
- **Spotlight and Photos**: background work that holds back while the Mac is in use and never dies of memory
  (`activity.throttle.*`). We add no setting; the engine measures and says why in one grey line.
- **Slurm's own states** (`sacct`: TIMEOUT, OUT_OF_MEMORY, NODE_FAIL, PREEMPTED): the cluster's failure words map onto the
  one table (`compute.hpc.failure-states-in-words`), never a second vocabulary.
- **What we do differently.** No fallback ladder: a different model is never substituted mid-run (owner ruling
  2026-09-07, `ai.where.fallback-free-and-asked`); the only fallback is the same model at a place the person accepted at
  Start, and a failure otherwise pauses and asks.

## The contract

### 1. One table of failure kinds, with three more columns

The kinds are those `llm/failure.py` serves today (the seventeen below); the section "The words, fixes and actions of each
kind" below keeps the words and the fixes. This spec adds, per kind, **pause-or-fail**, **retryable by the engine**, and **which runners can raise it**. The
engine owns all three; the app shows only what the row says.

| kind | pause-or-fail | engine retries first | raised by |
|---|---|---|---|
| `no-credit` | **pauses the run**, asks (one dialogue per provider per run, #6675) | no (fatal at the provider) | cloud providers, HF router |
| `key-refused` | **pauses**, asks | no | cloud providers, HF Jobs (token), a cluster (key, second factor) |
| `rate-limited` (a 429, or OpenRouter's in-flight budget #6671) | backs off (Retry-After, jitter, capped) then **pauses**, Continue when the wait is up; no dialogue | yes, bounded | cloud providers, HF router |
| `cap-refused` | **pauses**, the refusal's fixes | no | any cloud step (Fichero's own cap) |
| `images-refused` | refused before Start, or **pauses** mid-run | no | any cloud or remote step (the egress gate) |
| `network` | backs off then **pauses** ("Could not reach …"), Continue | yes, bounded | cloud, another Mac, a cluster, HF Jobs, a model download |
| `model-missing` | the page is **blocked** under the download; the run goes on with other steps | the download is retried on Retry | Kraken, spaCy, embedder, MLX, Whisper, YOLO |
| `model-broken` | **blocked** under its blocker, fix "Download again" | no | embedder (bge-m3 #6591), Kraken, MLX |
| `runtime-unavailable` | **fails the step** before it runs, fix "Choose a model that runs another way" | no | MLX/Whisper in a sandboxed build, Apple on an unsupported Mac, Kraken without its runtime |
| `memory` | **holds** (the throttle), then **pauses** if the hold gives up; never kills the engine | yes (the hold) | Kraken, MLX, embedder, YOLO, a thumbnail |
| `gpu-memory` | **fails the job** with "Too big for this GPU (<hardware>) at batch N" (`compute.tune.kraken-batch-fits-the-gpu`); a far GPU is not this Mac's memory to wait for (#8121, manager ruling 2026-12-18) | no | a Hugging Face training Job |
| `model-error` | **fails the page**, the run goes on; the step's summary names it | one page retry (`page_retry`), except a page the provider declined (`[refusal]`, `finish reason: content_filter`), which is not retried (#8268) | cloud, MLX, Apple (a refused page, an empty answer) |
| `files-unavailable` | **fails the page**, the run goes on; "Reconnect" when a volume or grant is the cause (#6306) | no | every runner that reads an original |
| `library-closed` | **pauses** ("the project closed") | no | every job of that project |
| `export-folder-gone` | **pauses** the export, "Choose a folder" | no | the exporter's kept export |
| `interrupted` | **is held at open** and offered in the launch alert (owner 2026-11-13, #6584; ruled again 2026-11-21); Continue there resumes it, gently (`recipes-run.restart.resumes-at-once-gently`); never counted as an attempt | yes | every job (the engine stopped) |
| `unexpected` | **fails the item**; the run goes on with the others; a bug report is offered | no | anything (a slip in Fichero) |

A remote runner's own states map onto these and add no kind but `gpu-memory` (a training Job's GPU ran out): Slurm `TIMEOUT`/`OUT_OF_MEMORY` → `memory` with a
smaller slice on Retry, `NODE_FAIL`/`PREEMPTED` → `interrupted`, `CANCELLED` → stopped; a Hugging Face Job that cannot
start for want of a token → `key-refused`; a Job the account cannot pay for → `no-credit`; a provider batch line
`errored`/`expired` → `model-error` for that page.

### 2. One pause path, one Continue

A pause for a cause is the same state as a person's Pause: the run settles `paused` at its next boundary with
`failure` set (`RunFailure`, the kind above), its done items kept and counted, its row reading "Paused: <row words>" with
the fix button, and nothing of it sent anywhere until Continue. Continue re-checks the cause (a dead provider mark, a cap,
a download) and takes up the first item not done; it never redoes a done item and never re-reads a done page. A pause
survives a relaunch as paused (`activity.relaunch.only-running-work-resumes`); the open never continues it. One pause
per cause per run: a second page meeting the same cause joins the pause, it does not fail.

A run the engine's death or stop cut off takes the same path (owner 2026-11-21, #6732, #6863 item 3): the next open holds
it `paused`, never failed and never "stalled"; the launch alert lists it, one item per run, with Continue, which takes up
the first item not done, and Leave Paused. Only a Continue whose resume cannot proceed fails the run, with the reason. A
run with no checkpoint has nothing to resume from and is failed at the open, as `compute.run.interrupted-on-start` says.

### 3. One place it is shown

The Activity row (the states table of `ui/activity-pane.md`: paused with its cause as its line, blocked under its
blocker, failed with its ≤ 8 row words and the fix button) and, for a pause or failure of the whole run, ONE alert per
attempt (`run.fail.alert-on-a-failed-run`), coalesced by cause and provider. The CLI and MCP read the same `failure`
(`run.fail.cli-says-the-fix`, `run.fail.mcp-says-the-fix`). No client classifies; no raw exception text reaches a row.

## The words, fixes and actions of each kind (carried from the former failure-alerts spec, merged 2026-11-18)

The former failure-alerts spec (#6354, DRAFT 2026-11-05) was the spec of the failure kinds table, the bug report and the one
alert. On 2026-11-18 (owner: one owning spec per area) its decisions, its table and its eighteen `run.fail.*` behaviours
moved here unchanged (ids, tags, citations and issue numbers intact); the old path is a pointer. Its "What exists today"
survey of 2026-11-05 was not carried (a code survey, nothing normative; the review of 2026-11-18 supersedes it).

### Decisions (overrule any in one line)

1. **One mapping, in the engine, on the run.** `_classify_provider_error` moves to `llm/failure` and answers a
   served model, `RunFailure`; the runner stores it on the run row when the run ends failed (or pauses for a cause), and
   every client reads it. The per-page classification keeps using the same function, so a page's reason and the run's
   reason never disagree.
2. **A failed run is one that ends `failed`, or pauses for a cause the person must act on (a cap, the images rule, and,
   amended 2026-11-18 per the owner's rulings of 2026-11-13 and 2026-11-18, #6675: no credit, a refused key, the network
   and memory).** Which kinds pause and which fail is the contract's column (`compute/runner-reliability.md` §1,
   `runner.kinds.pause-or-fail-is-the-tables`); a pausing kind settles the run `paused` with its `failure` and raises the
   alert, and its words say "paused", never "stopped" (the `no-credit` and `key-refused` rows below were amended to match;
   the acceptance text of those two rows changed). A run that ends partial ("Done with failures: 3 of 203 pages")
   FINISHED: Activity's Partial line and Retry cover it, no alert (question 1). A run paused by a person or by the
   engine's own stop raises nothing. A page's failure is not the run's.
3. **Unknown falls to `unexpected`, never to silence.** There is no `unknown` kind. What the table does not name is a
   bug in Fichero, said so, with the exception's type and an offer to report it.
4. **One alert per failed run attempt.** The key is the run's id and its `failed_at` (the key `ActivityErrorLedger`
   already uses): a retry that fails again is a new attempt and alerts again; a relaunch never alerts again for a
   failure already seen; a failure older than an hour at launch is in Activity, not an alert.
5. **The cap and images kinds ARE the existing refusal alert.** `RunFailure.refusal` carries the typed `CloudRefusal`;
   the app hands those kinds to `CloudRefusalAlert`, whose buttons resume the paused run with the once flags (the half
   of `ai.cloud.alert-on-hand-run-paths` that is not built). Nothing is respecified.
6. **The bug report is built by the engine** (`POST /api/activity/jobs/{id}/bug-report`), so the app, the CLI and an
   agent send the same report and the redaction is tested once. Where it goes is question 2; until ruled, the route
   answers the report and the app offers to save it (the Send Logs path can attach it the day the address exists).
7. **Actions are typed, in one vocabulary with `CloudRefusalFix`** (`retry`, `resume`, `open-settings` with a control id,
   `choose-model`, `report-bug`, `reconnect`, plus the refusal's own), so the app's one switch grows by cases, not
   by alerts.
8. **A pause for a cause survives a relaunch, and a failed run is never re-run by itself** (owner 2026-11-13, night;
   #6584). Decision 2 pauses the run; the relaunch must not undo it: the recipe run's pause is stored on its row at the
   open (`activity.relaunch.only-running-work-resumes` in the former Activity spec), so the run still reads
   paused with its alert's cause, and only Resume (the alert's or Activity's) carries it on. A run that ended failed
   stays failed with its reason and its Retry.
9. **A rate limit backs off, then pauses; every failure carries its solution; no codes** (owner 2026-11-13, 22:25–23:15;
   #6584, #6354). The `rate-limited` kind is a pause kind like `no-credit` and `cap-refused`: after the bounded back-off
   (Retry-After honoured, jitter, capped) the run PAUSES with "<Provider> is limiting how fast you can send" and the fix
   "Wait N minutes, then Continue" (no automatic Continue: the back-off is the automatic retrying; the review 2026-11-13 night),
   never a tight loop, never a failed page per 429 (`ui/activity-pane.md` `activity.limits.rate-limit-backs-off-then-pauses`). Every kind in the table has a
   non-empty sentence AND a fix (a typed action with a label, or an exact instruction); a kind with neither is a spec gap listed
   under Open questions, never shown bare. The sentence names no HTTP status, error code, exception type, traceback or the
   provider's raw reason text; those are the bug report's and Copy Details' (`activity.pane.failure-with-its-fix-in-the-row`);
   `unexpected` says "Something went wrong in Fichero, not in your files." Every kind also has ROW WORDS of at most eight
   whitespace tokens for the table (the "row words" column below), never a sentence cut at a word boundary. Test:
   `fichero-server/tests/unit/llm/test_every_failure_kind_has_a_fix_6354.py` (built, with the row-words column: `RunFailure.row_words`,
   `failure.row_words(kind)`, ≤ 8 tokens per kind; the no-raw-text rule for the provider's reason is still to add).

### The table (`run.fail.kinds-table`)

The engine's one mapping. "Judged by" is the exception's type first, its status code or words only when it has no type
of its own (today's `_typed_failure` rule). `<Provider>` and `<Model>` are display names (`circuit_breaker.provider_display`),
never ids or internals; `N`/`M` are the run's pages done and total.

Row words (≤ 8 tokens, for the table; the review's column): `no-credit` "Out of credit at <Provider>" · `key-refused` "<Provider>
refused the key" · `rate-limited` "<Provider> is limiting how fast you send" (the run PAUSES) · `cap-refused` "Paused at the
spend cap" · `images-refused` "Pages stay on this Mac" · `model-error` "<Model> could not do this step" · `model-missing`
"<Model> is not downloaded" · `runtime-unavailable` "No runtime for this step" · `memory` "Not enough memory for <Model>" · `gpu-memory` "Too big for this GPU" ·
`network` "Could not reach <Provider>" · `files-unavailable` "Some pages' files could not be opened" · `unexpected`
"Something went wrong in Fichero".

| kind | judged by | words (what happened) | fix (what to do) | actions |
|---|---|---|---|---|
| `no-credit` | `ProviderQuotaExhaustedError`; `fatal_cause == "quota"`; 402, `insufficient_quota`, a key limit | "<Provider> has no credit left, or this key's limit is reached, so the run is paused at page N of M. The N pages done are kept." (PAUSES, #6675; was "stopped") | "Add credit at <Provider>, or give Fichero a different key or provider, then continue the run." | `open-provider-page`, `open-settings` (`settings.ai.providers`), `choose-model`, `resume` |
| `key-refused` | `ProviderKeyRefusedError`; `fatal_cause == "key"`; 401, `KEY_REFUSED_WORDS`; today's `auth` | "<Provider> refused the key Fichero has for it, so the run is paused at page N of M." (PAUSES, #6675; was "stopped") | "Check the key in Settings › AI › Providers (paste it again, or make a new one), or switch this step to another provider, then continue the run." | `open-settings` (`settings.ai.providers`), `choose-model`, `resume` |
| `rate-limited` | `ProviderRateLimitedError` with the retries spent; 429 past the retry policy | "<Provider> asked Fichero to slow down more often than the run could wait, so it stopped at page N of M." | "Wait a few minutes and run it again. A higher plan at <Provider>, or another provider, avoids it." | `retry` (with `retry_after_seconds` when the provider gave one), `choose-model` |
| `cap-refused` | `CloudSpendRefusedError` (the run PAUSES at the cap; `refusal` carried) | the refusal's own `words` | the refusal's own `fixes` | the refusal's `fixes[]`, then `resume` |
| `images-refused` | `EgressRefusedError` (the run is refused or paused; `refusal` carried) | the refusal's own `words` | the refusal's own `fixes` | the refusal's `fixes[]`, then `resume` |
| `model-error` | 404 / `model_not_found`; a 400 the provider blames on the request; `StructuredDecodeError`, `StructuredCallEmptyError`, a capability miss; a page whose text says the provider declined it (`[refusal]`, `finish reason: content_filter`, #8268) | "<Model> at <Provider> could not do this step: <the provider's one-line reason>." For a declined page: "<Provider> declined to read a page with <Model> while it ran <step>. The text already on the page is unchanged." | "Choose another model for this step, then run it again." | `choose-model`, `retry` |
| `model-missing` | `LocalModelNotInstalledError` | "<Model> is not downloaded to this Mac." | "Download it in Settings › AI › Local models, or choose another model." | `open-settings` (`settings.ai.localModels`), `choose-model` |
| `runtime-unavailable` | `LocalInferenceRuntimeMissingError`, `AppleUnavailableError`, `KrakenRuntimeMissingError` | "<the runtime> is not available in this build or on this Mac." | "Choose a model that runs another way." | `choose-model` |
| `memory` | `MemoryShortError`, `LocalModelMemoryUnavailableError` | "This Mac did not have the memory for <Model> while this ran, so it stopped at page N of M." | "Close other work, or choose a smaller model, then run it again." | `choose-model`, `retry` |
| `gpu-memory` | a far training Job that failed with an out-of-memory line in its log (`training/job.py`, `ran_out_of_gpu_memory`) | "The GPU this training ran on did not have the memory for it." (the job's reason keeps "Too big for this GPU (<hardware>) at batch N") | "Try a smaller batch or a larger GPU, then train it again." | `retry` |
| `network` | `transient` after the retries; DNS, connection, timeout words; 5xx (today's `network` and `server`) | "Fichero could not reach <Provider> (<the one-line cause>), so the run stopped at page N of M." | "Check the connection and <Provider>'s status, then run it again." | `retry` |
| `files-unavailable` | today's `file_unavailable` (iCloud eviction, a missing original) | "N pages' files could not be opened (<the one-line cause>)." | "Reconnect the folder, or download the pages from iCloud, then run it again." | `reconnect`, `retry` |
| `unexpected` | everything else (a provider-declined page is `model-error`), including today's `unknown` | "Something went wrong inside Fichero while it ran <step> (<ExceptionType>), so the run stopped at page N of M." | "This is a bug in Fichero, not something you did. Send a bug report so it can be fixed; you can also try the run again." | `report-bug`, `retry` |

A run paused by a person, or by the engine's own stop, has no kind and no alert (`activity.durable.paused-stays-paused`).

## Behaviours

### A. The table and the path (shared by every runner)

- `runner.kinds.one-table` — **[OK]** (#6354, #6597) every runner's failure is classified by `llm/failure.classify`
  and nothing else: the recipe runner, the workflow runner, the lane (`execution/jobs.failed_reason`), the remote-read loop
  (`remote_read/job.py`), the cloud-batch loop, the training job and the download job. Built: `failure.py` with seventeen
  kinds; `jobs.failed_reason` writes the kind's row words; the workflow run row carries `failure`. the per-page `error_category`, hint and action are
  its kind's row (`llm/failure.page_reason`). The remote-read, cloud-batch, training and download paths classify through `failure.classify`. *Test:* `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py`, `fichero-server/tests/unit/llm/test_runner_failure_paths_6354.py`
  (extend: each runner's failure path through a stub yields a `RunFailure`, never a bare string).
- `runner.kinds.pause-or-fail-is-the-tables` — **[OK]** (#6675, #6569, #6354) each kind's pause-or-fail rule (section 1)
  is a column of the table (`pauses: bool`, `engine_retries: bool`) served on `RunFailure`, and the runner acts on it: a
  pausing kind settles the run `paused` with its `failure`; a failing kind fails the item and goes on. Built: `llm/failure.PAUSES`
  and `ENGINE_RETRIES` served as `RunFailure.pauses`/`engine_retries`; `no-credit` and `key-refused` pause through
  `llm/retry._pause_the_run_for_credit` and settle with `failure.credit_pause_failure` in `execution/runner.py`. *Test:*
  `fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py` (`::test_a_402_with_no_credit_pauses_the_run_with_no_credit_and_sends_nothing_more`,
  `::test_a_401_pauses_the_run_with_key_refused`, `::test_a_bug_fails_that_page_and_the_run_ends_partial`,
  `::test_continue_after_the_provider_recovers_reads_the_missing_pages_only_and_ends_done`): a 402 with no in-flight reason on page 4 of 10
  leaves the run paused with `failure.kind == "no-credit"`, three pages kept, nothing sent to that provider; Continue after
  the stub recovers reads pages 4 to 10 only; a bare `RuntimeError` fails that page and the run ends partial.
- `runner.pause.one-path` — **[PARTIAL]** (#6675, #5933) every pause for a cause goes through
  `execution/cancellation.request_pause` and settles in `_finish_as_paused` with `failure` set; no runner keeps a second
  paused state. Built: a person's Pause, the cap (`spend._ask_run_to_pause`), a rate limit (`retry._pause_the_run_for`), a dropped
  connection (`retry._pause_the_run_for_network`, `failure.network_pause_failure`; manager ruling 2026-11-30, the owner may change it:
  network is a pausing kind, never a failed run; *test:* `fichero-server/tests/unit/llm/test_a_dropped_connection_pauses_the_run_6354.py`),
  `no-credit` and `key-refused` (`retry._pause_the_run_for_credit`, `failure.credit_pause_failure`), `memory` after the hold gives up
  (`retry.pause_the_run_for_memory`, `failure.memory_pause_failure`; *test:* `test_pause_or_fail_is_the_tables_6675.py::test_a_run_paused_for_memory_settles_paused_with_a_memory_failure_and_continue_first`),
  the recipe run parking on the paused step (`recipes/runner.py::_park`; *test:* `fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`).
  Not built: `library-closed` and `export-folder-gone` pause job rows outside `request_pause` (`execution/jobs.py::_pause_for_close`,
  `_PAUSED_NOT_FAILED`), a second paused state. *Test:* `fichero-server/tests/unit/llm/test_rate_limit_backs_off_then_pauses_6584.py`
  (extend to each pausing kind).
- `runner.pause.continue-from-first-not-done` — **[PARTIAL]** (#6569, #6331, #6332) Continue on a paused run re-checks the
  cause, forgets the pause (`forget_provider_pause`: `forget_rate_limit_pause`, `forget_cap_stop`, `forget_credit_pause`), and takes up the first item not done; done pages
  are never re-read; Retry inside a run redoes only the failed pages and the step list updates. Built for the rate limit, the
  cap, no credit or a refused key, memory and network (`llm/retry.forget_provider_pause`; a plain run's Continue, `resume_workflow`, and the recipe row's,
  `recipes/runner.py`, both call the helper; *test:* `test_recipe_pause_5933.py::test_resume_on_a_recipe_parked_for_no_credit_forgets_the_pause_so_the_first_call_is_a_probe_6569`,
  `test_pause_or_fail_is_the_tables_6675.py::test_continue_after_the_provider_recovers_reads_the_missing_pages_only_and_ends_done`); owed for
  `library-closed` and `export-folder-gone` (job rows, not the run's pause); Retry inside a run redoing only the failed pages is cited by no test here
  (a batch's `execution/batch.py::retry_failed_items` exists). *Test:* `fichero-server/tests/unit/recipes/test_recipe_pause_5933.py`,
  `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py` (extend: a continued run makes only the missing calls).
- `runner.pause.survives-relaunch` — **[OK]** (#6584) a run paused for a cause is still paused after a relaunch, with its
  cause; the open continues only work that was running when the app quit. *Test:*
  `fichero-server/tests/unit/jobs/test_durable_5357.py`, the tests cited by `activity.relaunch.only-running-work-resumes`.
- `runner.ask.one-dialogue-per-cause` — **[PARTIAL]** (#6675, #6354) a pausing kind that needs the person (`no-credit`,
  `key-refused`, `cap-refused`, `images-refused`, `export-folder-gone`) raises ONE dialogue per cause and provider, whatever number of runs it pauses (Continue and Stop run act on all of them), from
  the one alert (`run.fail.alert-on-a-failed-run`): the provider, the key or account, the kind, the provider's own words
  (redacted), what is paused (run, step, pages done of total), and the buttons the table names (Open provider page,
  Continue, Stop run). A `rate-limited`, `network`, `memory` or `interrupted` pause raises no dialogue: the row says it and
  Continue enables when the wait is up. *Test:* `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (extend: a `no-credit`
  pause builds one prompt with those buttons; two pages meeting it build one prompt), `fichero/Tests/Unit/general/Models/CreditPausePromptTests.swift`
  (`oneDialoguePerCause`, `dialogueHoldsEveryRun`). Built for `no-credit` (`CreditPausePrompt.isCreditPause` reads `kind == "no-credit"` only); the other pausing kinds raise no dialogue yet.
- `runner.surface.page-failure-keeps-provider-diagnostics` — **[OK]** (#8268) a page that fails empty or declined keeps the facts that tell a provider's
  refusal from a fault of Fichero's own page rendering, in the failure's detail: OpenRouter's native finish reason, the upstream provider, the page
  (file and number) and the sent image's size and byte count. Only those named facts, each cut to one short line; never the image's data nor the
  model's text. *Test:* `fichero-server/tests/unit/workflows/test_pdf_provider_diagnostics_8268.py` (mocked OpenRouter metadata).
- `runner.surface.one-row-one-alert` — **[PARTIAL]** (#6354, #6597, #6599) the failure is shown in the Activity row (the
  kind's ≤ 8 row words and its fix button; `activity.pane.failure-with-its-fix-in-the-row`), in the opened run, and as the
  one alert; a job row never carries exception text (`activity.failure.no-raw-text-ever`). Built: `failed_reason` writes row
  words; the row's fix button has words; `failure` on every failed single job row, downloads and remote rows included
  (`GET /api/activity/jobs`). Not built: the generic prompt for a pausing kind other than `no-credit`.
  *Test:* `fichero-server/tests/unit/execution/test_failure_in_words_6212.py` (`test_the_jobs_list_serves_a_failed_row_with_its_failure`), `ActivityErrorRow` tests.
- `runner.no-fallback-without-asking` — **[OK]** (#5592, #6269) no runner substitutes a different model or reader for the
  one the step names: a step whose model cannot run says so and is skipped or blocked; the only fallback is the same card at
  a place the person accepted at Start (`ai.where.fallback-free-and-asked`). Built: the plan's `use-instead`; the read-a-page
  override honoured (#6269's model-choice half). *Test:* `fichero-server/tests/unit/recipes/test_fallback_free_and_asked.py::test_ai_where_fallback_free_and_asked_offers_a_free_place_and_applies_it_only_on_the_press`, `::test_a_paid_or_unpriced_place_is_never_offered`.
- `runner.cli-mcp.same-words` — **[OK]** (#6354, #6350) the CLI and MCP print the run's `failure` words, fix and
  actions; a refusal or a pause carries its typed shape intact. Built for a failed workflow run and a cloud refusal. *Test:* `fichero-cli/tests/test_cli_run_failure_words_6354.py`,
  `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`.
  Built: a job row paused for a cause (its way on is Continue) and a failed remote job, in `fichero activity jobs` and the MCP
  jobs answer.
  Built: a paused recipe run's cause. A recipe run parked on a step paused for a cause names it in its reason and carries the
  step run's `failure` on its live block (`LiveBlock.failure`); `fichero activity jobs` prints it with the command that
  continues it. *Test:* `fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`,
  `fichero-cli/tests/test_cli_run_failure_words_6354.py::test_a_parked_recipe_runs_cause_is_said_with_continue_as_its_command`,
  `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py::test_a_parked_recipe_runs_block_reaches_the_caller_with_its_failure_intact`.

### B. Inputs, models and empty results (the recipe's half, owned by `recipes-run.md` §13)

- `runner.inputs.page-waits` — **[OK]** (#6673; `recipes-run.steps.a-page-waits-for-its-inputs` owns it) a step runs on a
  page only when every step it needs finished on that page; a later step never "completes" on nothing. *Test:*
  `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `runner.models.fetched-first` — **[OK]** (#6673; `recipes-run.steps.models-fetched-before-the-step` owns it) every model a
  run's steps name is on this Mac before its step starts; a failed fetch blocks that step's pages under the download, the
  other steps run. *Test:* `fichero-server/tests/unit/recipes/test_models_fetched_before_the_step_6673.py`.
- `runner.models.blocked-never-polled` — **[OK]** (#6593; `activity.pane.blocked-under-its-blocker` owns it) work that needs
  a missing or broken model is `blocked` under the blocker's row and never picked and re-deferred. *Test:*
  `fichero-server/tests/unit/jobs/test_blocked_work_waits_on_its_blocker_6593.py::test_a_missing_model_blocks_the_embeds_on_one_download_and_the_lane_picks_none`, `::test_a_failed_download_keeps_them_blocked_and_a_finished_one_lets_them_run`.
- `runner.results.no-silent-loss` — **[OK]** (#6673, #6271, #4420) no runner drops an item it found without a word: Kraken's
  line without an outline is boxed and counted (`recipes-run.kraken.no-silent-line-loss`, built); a page a step skipped is
  counted and named with its reason on the step (#6271: 545 pages never segmented and counted done, built); a names run
  counts its "left out: no text" pages on its row (`engine.silent.pages-left-out-of-a-names-run`, built). *Test:*
  `fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py`, `fichero-server/tests/unit/recipes/test_left_out_is_not_done_6271.py`.
  Built: #6271's skipped pages are counted and named on the step (`left_out`), never "already done".
  Built: a finished names run's row says the count and the reason ("Partial: 997 pages left out: no text", `run_account.done_row_words`); *test:* `fichero-server/tests/unit/workflows/test_entities_only_left_out_is_counted.py`. Both parts the text calls owed are built.
- `runner.results.a-vision-call-fails-with-its-cause` — **[OK]** (#8113) a reading or review step's vision call gets an answer or
  an error that names the cause: an empty image is refused before the model is called ("the image is empty (0 bytes)"), a
  401/403 says the provider refused the API key, and an empty answer carries the model, the provider and the raw finish reason; one
  log line per call records the model, the provider, whether a key was found and the image bytes. A failed step never takes the
  reading before it away: the page's text and its earlier transcription stay as they were. *Test:*
  `fichero-server/tests/unit/workflows/test_review_step_precise_errors_8113.py`.
- `runner.results.counted-done-only-with-a-result` — **[OK]** (#6271, #6673; `fichero-server/tests/unit/recipes/test_left_out_is_not_done_6271.py::test_a_page_with_no_lines_and_no_judgement_is_not_done_for_read_a_line_and_is_not_dropped`, `::test_find_lines_is_done_only_on_a_page_that_has_lines_and_a_page_without_them_stays_to_do`, `::test_every_page_left_out_as_blank_is_not_said_to_be_already_done`, `fichero-server/tests/unit/recipes/test_unread_lines_not_read_5758.py`) a page is done for a step only when the
  step's result is there (lines on the working pass, a reading on each line, a judgement "blank"); a page with no result and
  no judgement is neither done nor silent. Built for the steps §13 covers and for `read-a-line`'s done check against pages
  Kraken never saw (#6271).
  Built: `read-a-line`'s done check for a page with no lines (`test_left_out_is_not_done_6271.py`).

### C. Each runner (what each must do; the owning spec is named)

- `runner.local.kraken` — **[PARTIAL]** (#6673, #6587, #6351; `ai/local-runtimes.md`, `recipes-run.md` §7 and §13 own the
  details) Kraken's segmenter and reader: a missing model is `model-missing` (blocked under the download), a model that
  will not load `model-broken`, a page that does not fit `memory` (shrunk and said, #6351), a line without an outline boxed
  and counted, an empty read named ("most lines came back empty"), an exception on a page `unexpected` for that page only;
  resident models are released only when idle or before another heavy model, never under a run's own stage. Built: the
  outline fix, the empty-lines words, the fetch before the step, one heavy model in sequence. Owed: Kraken's own
  reliability measured (`recipes-run.kraken.reliability-measured`); the unit tests that need a downloaded model (#6587).
- `runner.local.spacy` — **[PARTIAL]** (#5359, #6236; `runtime.spacy.*` in `ai/local-runtimes.md`) a pipeline not on this
  Mac is `model-missing` (blocked, downloaded as data), a pinned pipeline is never swapped, a page past its time limit is
  left out with its reason and the step goes on (`recipes-run.reliability.a-page-never-spins-silently`). Owed: the names
  step's spaCy call as a row of its own, so a waiting page says what for (#5359).
- `runner.local.embedder` — **[PARTIAL]** (#4395, #6591, #6593; `engine.silent.embedding-fails-every-write`,
  `recipes-run.engine.embedder-child-*` own it) the search model that cannot load is said ONCE (`model-broken`, health
  `degraded`, the embed job blocked with "Download again"), never a warning per write; a model not downloaded is fetched by
  the app's download job while the embed waits; the embed lane waits while a run's Kraken stage has pages. Built: the ledger
  entry, the blocked state, the lane wait; no embedding while a recipe run is going (owner ruling 2026-11-30, #7187): the reader stays
  loaded between pages and the one bulk embed follows the run (`fichero-server/tests/unit/llm/test_kraken_and_embedder_never_resident_together_perf1.py::test_a_recipe_run_between_pages_keeps_kraken_and_the_embedder_waits_7187`).
  Owed: the Activity row's "waits for" reason for the held embed; the Swift rows for `degraded`; `installed` only after a load check in
  Settings (#6591).
- `runner.local.embedder-yields-to-the-run` — **[PARTIAL]** (#7187, #7208; extends `runner.local.embedder`; answers the
  question of 2026-12-14 from the runner-solid step) "embedding in the background, at a lower priority" while a recipe
  reads means the embed YIELDS to the run, never that it runs beside it: the owner ruling of 2026-11-30 (#7187, above),
  Ruling 5 of `recipes-run.order.search-entities-once-at-the-end` and `runner.memory.one-heavy-model` all keep the search
  model from loading while a recipe run is going, on every Mac. The lowest priority is the embed lane waiting for the run
  and its one bulk embed after it. Kraken and the embedder never take turns: the reader is never released for an embed
  while a run is going, and an embed in flight when a run's page wants Kraken (a hand-started embed with no run going, which
  runs at once) holds that page for at most 5 s, after which the page is deferred as before. A page waits on the embedder
  only in that case. Built: the run predicate on the release (`jobs.py` `_kraken_pages_in_flight`) and the 5 s wait in the
  Kraken load (`kraken_runtime.py`). Owed: the #7208 speed figure for real Kraken, `fichero-server/scripts/bench_runner_kraken.py`
  over a 100-image fixture before and after, on the real Mac (the figure of 2026-12-05 used a stub reader). *Tests:*
  `fichero-server/tests/unit/llm/test_kraken_and_embedder_never_resident_together_perf1.py::test_a_recipe_run_between_pages_keeps_kraken_and_the_embedder_waits_7187`,
  `::test_a_hand_started_embed_with_no_run_going_runs_at_once_7187`, `::test_kraken_loads_the_moment_an_embed_lets_go_of_the_embedder_7208`,
  `fichero-server/tests/unit/scripts/test_bench_runner_kraken_7208.py`.
- `runner.local.embed-once-the-run-settles` — **[OK]** (#8112; owner rulings 2026-12-18; extends `runner.local.embedder-yields-to-the-run`) the unit that triggers an embed is the whole recipe or workflow run, never a step. While a run is writing text, the embeds of the documents it covers are collected, not queued. They are queued once, one per document, on its final text, when the run's LAST step has finished, or when the run stops without completing (it fails, is cancelled or is paused), for each document that has settled text by then. A step's output is never embedded: Read is several steps (find regions, find lines, recognise with Kraken, correct), and none of them queues an embed. This holds for every run, a hand-started Kraken workflow as much as a recipe with a Search stage. *Tests:* `fichero-server/tests/unit/execution/test_embed_once_the_run_settles_8112.py`: `test_a_multi_step_reading_run_over_n_documents_queues_n_embeds_after_its_last_step_and_none_during`, `test_a_twenty_page_run_queues_one_embed_per_document_after_it_ends_not_twenty`, `test_a_run_that_fails_at_step_3_of_5_queues_one_embed_per_settled_document_after_it_stops`, `test_a_cancelled_or_paused_run_queues_the_embeds_of_its_settled_documents`. Built: a workflow save passes its run id to `derivatives.queue_embedding`; a page saved by a recipe step is held under the recipe's run (`recipe_run` on the step's state) and queued when `end_search_watch` ends the recipe, a hand-started workflow's under its own run, queued by the run's `finally`; a failing release is logged and never skips the run's cleanup. A recipe with a Search stage still leaves its covered pages to Search (`runner.leave_embed_to_search`, #6126). Recipe-level case: `test_a_recipe_without_a_search_stage_holds_its_steps_pages_until_its_last_step`. **Built (#8220):** a line a step writes (`representation.create` under the run's id) holds its page's re-embed AND its names re-read the same way, both queued once as background work when the run ends, not as a person's `correction` 5 s after each write; a person's edit with no run queues at once (`fichero-server/tests/unit/execution/test_a_recipe_line_write_queues_no_reembed_until_the_run_ends_8220.py`: 3 writes of 5 pages queue 0 jobs while live, 5 embeds and 5 names re-reads after; before, 15 re-embeds and 15 names re-reads were queued during the run). **Not built (needs the owner's change to the 2026-11-19 rule and its tests):** Kraken and the embedder evicting each other only under memory pressure.
- `runner.local.mlx` — **[PARTIAL]** (#5267, #4973, #5221; `ai/local-runtimes.md` §C, `settings.local-model-refused-before-it-loads`)
  a served MLX or oMLX model is refused BEFORE it loads when this Mac cannot hold it (`memory`, with smaller models that fit
  named), is `runtime-unavailable` in a build that cannot install it, is loaded once per engine and released before Kraken;
  a page the model answers empty or malformed is `model-error` for that page. Owed: the end-to-end smoke that proves each
  runtime works (#5267); the honest runtime status the app reads (`runtime.status-from-the-endpoint`, BROKEN).
- `runner.local.apple` — **[PARTIAL]** (#6288, #5859, #4629; `ai/local-runtimes.md`, `source/models-chains-and-projects.md`)
  Apple Vision, Apple Intelligence and Foundation Models: an unsupported Mac or a model not ready is `runtime-unavailable`
  before the step; a worker that stops on a page is `model-error` for that page and is said ONCE per run, never 13 times;
  the plan never routes handwriting to a print reader (#5451). Owed: the root cause of the stopped worker (#6288).
  Built: a stopped worker's failure names the signal or exit code when the engine forked the worker itself; a seed-forked
  worker's end is not visible to the engine, so it names none.
- `runner.local.whisper-yolo-opencv` — **[PARTIAL]** (#4628, #5525, #6592; `ai/local-runtimes.md`) Whisper, YOLO and the
  OpenCV steps (image preparation) raise the same kinds: a missing model `model-missing` with a download that reports its
  bytes (#6592), a build that cannot install it `runtime-unavailable`, a page that fails `model-error` for that page. Today
  their failures reach the row as text. Built: their downloads report bytes as they come (`llm/local_models.py::_run_download`,
  `_watching_growth`; *test:* `fichero-server/tests/unit/llm/test_every_download_reports_bytes_6592.py::test_a_stub_download_writing_ten_chunks_reports_rising_bytes`).
- `runner.cloud.provider` — **[PARTIAL]** (#6675, #6671, #5944, #6569; `ai/where-models-run.md` `ai.where.one-retry-policy`,
  `ui/activity-pane.md` `activity.limits.*` own the numbers) one retry layer (`llm/retry.resilient` over
  `circuit_breaker.call_with_breaker`): a 429 or in-flight budget backs off honouring Retry-After and pauses after
  `RATE_LIMIT_PAUSE_AFTER` spent calls; a 402 with no credit, a 401 and a key limit PAUSE and ask (the pause built, the ask for `no-credit` only, #6675); a 5xx or a
  dropped connection backs off then pauses as `network` (built for a dropped connection; a 5xx is not a network pause); a 404 or a refused request fails the page as `model-error`;
  one cap of calls in flight per provider across every run; LangChain's own retries off behind the breaker (built, #5944).
  Built: LangChain's own retries off (`max_retries=0`) with a call sent at most 5 times by the breaker, the classification, the in-flight budget as a slow-down, the per-provider cap, the rate-limit pause,
  the credit and key pause (`llm/retry._pause_the_run_for_credit`), the dropped-connection pause (`llm/retry._pause_the_run_for_network`). *Test:*
  `fichero-server/tests/unit/workflows/test_in_flight_budget_6671.py`, `test_rate_limit_backs_off_then_pauses_6584.py`, `test_pause_or_fail_is_the_tables_6675.py`,
  `test_a_dropped_connection_pauses_the_run_6354.py` (`::test_a_server_error_is_not_a_network_pause` pins that a 5xx does not pause).
- `runner.cloud.batch` — **[PARTIAL]** (#5940, #6251; `compute/recipe-steps-at-scale.md` owns it) a provider batch's
  errored or expired lines fail only their pages (`model-error`), a batch the account cannot pay for pauses as `no-credit`,
  a batch id the provider forgot replans its pages; Stop cancels at the provider and keeps what came back. Built against
  fakes; no real run yet.
- `runner.remote.mac` — **[GAP]** (#5951, #5592; `ai/where-models-run.md` §2.2, `compute/targets-and-connection.md`) another
  Mac is an endpoint place with an account state from a real probe; a Mac that stops answering mid-run is `network` for the
  pages it held (they pause, not fail), and the row names the Mac. Nothing today pauses for it.
- `runner.remote.cluster` — **[PARTIAL]** (#5457, #5740; `compute/hpc-runner-acenet.md` `compute.hpc.failure-states-in-words`
  owns it) a Slurm task's `sacct` state is said in words and mapped onto the table; a failed task fails only its pages;
  NODE_FAIL/PREEMPTED retry once, OUT_OF_MEMORY and TIMEOUT retry with a smaller slice, a task that fails twice is set aside
  and offered as "Read these pages again"; a login that lapses (MFA) pauses the watch and says so. Built: the words from
  `sacct`; owed: the retries, the pause on a lapsed session, the row under its recipe step (#5740).
- `runner.remote.hf-jobs` — **[PARTIAL]** (#5398, #5412, #5740; `training/hf_jobs.py`, `remote_read/job.py`) a Job that
  cannot start for want of a token is `key-refused`, one the account cannot pay for `no-credit`, a Job killed mid-way
  `interrupted` with its shard resent once; a cancel before submit sends nothing (#5412, owed); the row sits under its
  recipe step with far-side state, shards and cost (#5740, owed).
- `runner.download` — **[PARTIAL]** (#6592, #5649, #6591) every model download is a `download-model` job that reports its
  bytes and time left, resumes at launch whichever project started it (#5649, owner's ruling owed), and marks a model
  `installed` only after a load check; a failed download is `network` (Retry) or `model-broken` (Download again), never
  silent. Built: bytes on every download (`llm/local_models.py::_run_download`; *test:* `test_every_download_reports_bytes_6592.py`), a download that
  gave up is `network` (`KindedFailure`; *test:* `test_runner_failure_paths_6354.py::test_a_download_that_gave_up_classifies_as_network`).
  Owed: the resume at launch whichever project started it (#5649), `installed` after a load check (#6591).
- `runner.security.yolo-weights-pinned` — **[OK]** (#6697; `fichero-server/tests/unit/llm/test_yolo_pinned_and_hashed_6697.py::test_a_file_whose_hash_differs_is_refused_and_never_reaches_yolo`, `::test_the_download_names_a_commit_revision`) the YOLO
  layout weights are a pickle: the download names a commit revision, and a file whose sha256 differs from the pinned one is
  refused as `model-broken` and never reaches `YOLO()`.
- `runner.security.socket-and-keychain` — **[OK]** (#6704, #4818; `fichero-server/tests/unit/security/test_keychain_write_and_socket_mode_6704.py::test_the_uds_socket_is_0600_after_bind`, `::test_the_secret_goes_on_stdin_never_argv`, `::test_security_is_called_by_absolute_path`, `::test_httpx_and_httpcore_do_not_log_request_urls_at_info`)
  the engine's Unix socket is mode 0600 right after bind; the keychain write passes the key on stdin (`security -i`), never
  argv, and `security` is run as `/usr/bin/security`; the engine's `httpx` and `httpcore` loggers sit at WARNING so no request
  URL is logged at INFO.

### D. Memory, and the Mac staying usable

- `runner.memory.one-heavy-model` — **[OK]** (#6000, #6673; `recipes-run.memory.one-heavy-model`,
  `recipes-run.memory.one-heavy-model-in-sequence` own it) one heavy model resident at a time on a Mac of 16 GB or less;
  the embed lane waits while a run's Kraken stage has pages; Kraken's models are never released for an embed or a thumbnail
  while its stage has pages left. *Tests:* `fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py`,
  `fichero-server/tests/unit/execution/test_one_heavy_model_in_sequence_6673.py`.
- `runner.memory.background-embed-never-unloads-a-user-run` — **[OK]** (#8112; owner 2026-12-18, build 2026.12.17.2) background embedding never runs while a run a person started with a heavy model (Kraken, a local reader) is going, and never makes that run's model unload: the run's model is loaded once for the whole run, and the embed jobs wait, are shown waiting with the reason (`activity.lane.held-embed-says-why`), and run after it (`runner.local.embed-once-the-run-settles`). This holds whatever the memory budget: an embed never takes a running run's memory, even on a Mac where both would fit. Built: the embed lane is held while a page is in Kraken's gate or a recipe run is running (`jobs._kraken_pages_in_flight`, `runner.local.embedder-yields-to-the-run`). Cause found: a hand-started Kraken workflow is not a recipe run, so between two of its pages the gate was empty and the embed queued by each page's save took the gap. *Test:* `fichero-server/tests/unit/execution/test_background_embed_never_unloads_a_user_run_8112.py`, `test_with_a_fake_kraken_and_a_fake_embedder_under_a_small_budget_kraken_loads_once_and_the_embeds_run_after`. The test drives the real scheduler with a fake Kraken runtime whose resident model is evicted by the lane's release path and by the fake embedder's load, and asserts one load, no eviction while the run's pages go, and the embeds after the last page. Built: each page's embed is collected until the run settles, so none is queued in the gap between two pages.
- `runner.memory.vision-renders-one-page` — **[OK]** (#8268) a cloud vision read of one page of a PDF draws only that page (Quartz, 300 dpi) and keeps no
  other: a 153-page A4 manuscript used to hold every page's bitmap at once (about 5 GB) before the model saw one. *Test:*
  `fichero-server/tests/unit/workflows/test_vision_data_uri_off_the_loop.py::test_a_requested_page_is_the_only_page_rasterized` (a generated 153-page
  PDF, page 117 asked, one page drawn, the page 117 marker comes back).
- `runner.memory.region-of-a-pdf-page-is-drawn-from-its-book` — **[OK]** (#8268) a region (band) of a PDF page child, which has no picture file, is cut from the page drawn out of its book, and only the band is drawn (200 dpi), never the whole page. *Test:* `fichero-server/tests/unit/media/test_region_crops.py::TestAPdfPageParent::test_a_band_of_page_two_carries_only_its_own_marker`.
- `runner.surface.a-declined-pdf-page-keeps-the-others` — **[OK]** (#8268) a whole-PDF vision read keeps the pages that were read when one is declined: the result carries `page_failures` naming the failed page, with a note and a warning, so two successes and one actionable failure come back. *Test:* `fichero-server/tests/unit/workflows/test_review_step_precise_errors_8113.py::test_a_declined_middle_page_keeps_two_successes_and_one_actionable_failure`.
- `runner.import.a-pdf-is-every-one-of-its-pages` — **[OK]** (#8268) importing a PDF makes one page child for every page pdfium counts, whether or not text
  extraction worked: a scan with no text layer used to stay one document and setup counted "Pages 1" for 153. An extractor that returns fewer pages than
  pdfium is filled with blank children, and the pages created announce a library change so the cached Start plan counts them. *Test:*
  `fichero-server/tests/unit/importers/test_pdf_import_page_count.py` (image-only PDF with failed extraction, a short split, the generation moving).
  *Built (#9508):* the children commit in batches of `_PDF_PAGE_BATCH` (`fichero-server/src/fichero_server/importers/ingest.py`), so one long book does not
  hold the whole import in the database; a PDF that fails mid-import has its committed pages, row and library copy removed.
- `runner.import.a-failed-pdf-leaves-nothing` — **[OK]** (#9508) a PDF whose import fails at any point (a page batch, the PDF's own
  artifacts, an embedding, `on_saved`, the MOVE source) leaves one failed row and no page, artifact, embedding or library copy; a MOVE source
  stays where it was, and the next file in the folder imports. *Test:*
  `fichero-server/tests/unit/importers/test_pdf_failure_does_not_poison_next_file_9508.py` (a fault on the second page; a fault after every page).
- `runner.import.a-crashed-pdf-is-replaced` — **[PARTIAL]** (#9508) a PDF whose import is interrupted between page batches (a crash, not a handled failure) stays marked `pages_incomplete` until its last batch commits; the next import of the same source removes that row with its pages and its library copy. *Built:* the replacement and the copy removal. *Not tested here:* the unchanged-file (stamp) skip that ignores a marked row. *Test:* `fichero-server/tests/unit/importers/test_pdf_stale_copy_9508.py`, and `fichero-server/tests/unit/importers/test_pdf_failure_does_not_poison_next_file_9508.py::test_a_crash_between_page_batches_does_not_poison_the_reimport` (the dedup skip and the replacement).
- `runner.memory.hold-not-kill` — **[PARTIAL]** (#6075, #4987; `activity.throttle.hold-when-swapping`,
  `recipes-run.memory.hold-when-paging` own it) new heavy work is held while the Mac pages; a hold that outlasts its
  patience becomes a `memory` pause with the row saying so, never a killed engine. Built: the hold; a page of a run held
  for memory for `throttle.MEMORY_HOLD_PATIENCE_SECONDS` (ten minutes) asks its run to pause, and the paused run records a
  `memory` failure with Continue first (`retry.pause_the_run_for_memory`, `failure.memory_pause_failure`; *tests:*
  `fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py` for the pause at patience,
  `fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py` for the paused run's `memory` failure with Continue
  first and for Continue forgetting the pause). Owed: the first paging reading
  reading the previous sample from the run's record, the popover's paging line beside the pause, the measured ceilings
  (`recipes-run.memory.peak-ceiling-per-model-kind`).
- `runner.memory.recorded` — **[OK]** (#6673; `recipes-run.memory.recorded-per-step` owns it) each step records the Mac's
  RAM, the engine's peak, swap, pressure and model loads and unloads, in the run's record and in Save Logs for Support.
  *Test:* `fichero-server/tests/unit/recipes/test_memory_recorded_per_step_6673.py`.
- `runner.measured.runtime-matrix` — **[PARTIAL]** (#6675) every runtime the engine has is measured on the real Mac, not stubbed:
  `scripts/runtime_matrix.py` runs a fixed sample of 5 public test-fixture page images through each runtime's own entry
  point (Kraken segment, Kraken read, MLX vision read, the embedder, spaCy names, YOLO, OpenCV preprocessing, Whisper,
  Apple on macOS 27+), twice in a row, on a scratch state dir and library (never the app's). Per runtime it records: ran
  ok or failed (the failure kind and words from the kinds table), seconds per page with the first page (cold load)
  separate, peak RSS, and how many times the model was loaded across the two passes (1 is right; 2 or more means it
  unloads between pages), plus the Mac's chip, RAM, macOS and free memory at the start. `--remote hf-jobs|cluster` is a
  dry-run only, never a paid job. Output: one JSON file and a Markdown table on stdout; exit 0 even when runtimes fail.
  *Acceptance:* with every runtime stubbed (one ok, one failing, one loading twice) the table and JSON name each result.
  Built: the script, with every runtime stubbed in its test; the MLX model is loaded once per process, and the embedder row runs with `FICHERO_EMBED_IN_PROCESS=1` so its peak RSS includes the model. Owed: Apple (no Python entry in the engine), and counted loads for MLX (read through `mlx_vlm` directly) and Whisper.
  *Test:* `fichero-server/tests/unit/scripts/test_runtime_matrix.py`. `Spec-change: owner, the runtime matrix`.
- `runner.soak.drives-the-real-engine` — **[PARTIAL]** (#6732) a run of 5000 pages finishes overnight, whichever place does each step.
  `scripts/soak_run.py FOLDER [--limit N] [--steps segment|regions|read] [--place local|mlx|google-dry] [--kill-at N]` starts the
  real engine on a socket with a scratch state dir and library (never the app's), imports the images, starts the recipe and polls
  the run, recording per minute pages done, pages/hour, the RSS of the engine and its children, swap, failures by kind and model
  loads, into one JSON and a Markdown summary. `--kill-at N` kills the engine once N pages are done, starts it again and checks no
  page fewer is done. `--place google-dry` never starts the run: it prints the plan's cost per 1000 pages. Files with the same
  name from different folders are uploaded under unique names, so none is dropped. Exit 1 when a page is
  lost or done twice (counted from the run's per-step account, as the API names no page ids), the run ends failed or cancelled,
  no page is done for 5 minutes (the report is written first, the soak never polls on), memory grows past 100 MB/hour after
  warm-up or the peak passes 5500 MB, or 5000 pages would take over 10 hours. Owed: the manager's run on the iMac and the 8 GB M1
  over 5000 real pages; a per-page ledger. *Test:* `fichero-server/tests/unit/scripts/test_soak_run_6732.py`.
- `runner.soak.google-reading-efficiency` — **[OK]** (#6732) the cloud line reader, with a fake Gemini client and no spend, sends
  16 lines a request, never a line picture twice, at most four requests at once for a page and no more at once than the provider's
  slot cap across the engine, retries a 429 after at least its wait (the Retry-After header, or Gemini's `retryDelay` in the error body) and a 5xx with a growing back-off, and does not retry a
  400; a page already read is not sent again (`source.recipe.done-is-not-redone`). *Tests:*
  `fichero-server/tests/unit/llm/test_google_reading_efficiency_soak.py`,
  `fichero-server/tests/unit/recipes/test_start_stop_restart_resumes.py`.
- `runner.soak.mlx-reading` — **[OK]** (#6732) the local MLX reader's model server is started once for a run of many pages (and once
  more after a crash), pages stream through the read slots one at a time on an 8 GB Mac, and the weights plus the reads in flight
  stay inside half the Mac's memory. *Test:* `fichero-server/tests/unit/llm/test_mlx_reading_loads_once_and_streams.py`.
- `runner.mac.stays-usable` — **[PARTIAL]** (#5819, #6230, #6263; `activity.throttle.use-means-slower`,
  `activity.throttle.in-use-slows-to-half` own it) automatic work goes on while the person uses the Mac, at half the
  performance cores and background QoS; a run the person started begins at once, throttled, never waits for Run now
  (#6263). Built: the one in-use rule; a started run's step is never held for use or battery, only for memory or heat (*test:*
  `fichero-server/tests/unit/execution/test_started_run_begins_at_once_6263.py`); an import's automatic Kraken reads on half the
  performance cores at utility QoS. Owed: other automatic work in use still drops to the lowest QoS class (#6230), and the
  Air's step hold of #6263, not reproduced.

- `runner.speed.kraken-cpu` — **[GAP]** (#7335, #7329; `recipes-run.speed.kraken-pages-at-once` owns it) on an 8-core Mac a Kraken step
  holds the engine tree at 500% CPU or more and does at least 4 times the baseline's pages a minute, in one model load.
  Baseline: 110% CPU, about 1 page a minute (the owner's M1 Pro). *Test (to write):* the soak (`runner.soak.drives-the-real-engine`)
  records the engine tree's CPU % per minute and fails below 500% on 8 cores; test_soak_run_cpu_7329
  for the recording.
- `runner.speed.gpu-use` — **[GAP]** (#7335; `recipes-run.speed.gpu-first` owns it) the soak records, per torch step, the device used, the
  reason when it is the CPU, and the GPU and CPU use of the engine tree over time, in the real app as well as the dev engine; a step
  that runs on the CPU with no reason recorded fails the soak. Baseline: MPS 11 s against CPU 13 s a page at batch 1. *Test (to
  write):* test_soak_run_device_columns_7335.
- `runner.speed.calibration-per-place` — **[GAP]** (#7335; `recipes-run.speed.calibrated-per-place` owns it) a Mac, Hugging Face Jobs and a
  cluster each run the model's calibration on first use and keep the choice per machine, model and Kraken version; the run's
  record carries the device, batch size, pages a minute and the reason, and a run on a place with no saved choice calibrates before
  its first page. *Test (to write):* test_run_record_names_the_calibrated_setting_7335.
- `runner.speed.stage-gap` — **[GAP]** (#7329; `recipes-run.speed.pages-flow-between-stages` owns it) the soak records, per step,
  the seconds with no page of the run working between one step and the next, and the report names a gap over 5 seconds while a page was
  ready. Baseline: not measured. *Test (to write):* test_soak_run_stage_gap_7329.
- `runner.speed.load-vs-work` — **[GAP]** (#7329; `recipes-run.speed.model-loaded-once-per-run` owns it) the soak and
  `scripts/runtime_matrix.py` record, per step, the seconds of model load against the seconds of work, and the model loads of the
  run; more than one load of a heavy model in a run fails the soak. Baseline: 65 s of wall time for 8.7 s of work. *Test (to write):*
  test_soak_run_load_vs_work_7329.
- `runner.speed.cloud-pages-a-minute` — **[GAP]** (#7336; `recipes-run.speed.cloud-in-flight` owns it) the soak records, per cloud
  step, requests in flight, tokens a page and cached tokens, and a cloud review runs at least 5 times the baseline's pages a minute
  at the same or lower cost. Baseline: 19.7 s a page, about 12.8k tokens a page, none cached. *Test (to write):*
  test_soak_run_cloud_columns_7336.
- `runner.speed.perf-log` — **[GAP]** (#7329; `recipes-run.speed.perf-record` owns it) the soak reads the run's perf record (per step and
  per page: seconds, CPU and GPU %, memory and swap, model loads, device and batch with the reason, tokens in, out and cached, USD, waits
  and their cause) and fails a run whose record lacks a column or has a wait with no cause; the same record is in Save Logs for Support
  and over MCP. Baseline: no per-page record. *Test (to write):* test_soak_run_reads_the_perf_record_7329.
- `runner.mac.stays-usable-while-fast` — **[GAP]** (#7329; extends `runner.mac.stays-usable`) while the cores are in use by a run the app
  takes under 2% of a core for its Activity window (`recipes-run.speed.activity-window-cheap` owns it) and the person's own throttle
  (half the performance cores, background QoS) still applies when the Mac is in use. Swap is allowed; lag is not: the soak's main-thread hitch probe reads under 100 ms while the run uses the machine flat out (`recipes-run.speed.mac-stays-responsive`). *Test (to write):* the soak's
  `runner.speed.activity-cpu` row.

### E. The hand-run paths (the context menus, the workflow bar, the recipe runner)

- `runner.hand-run.same-contract` — **[PARTIAL]** (#6349, #6354, #4961, #4963) a run started from a context menu
  ("Run the Recipe on This Folder…", Read, Find Lines, Read Again, Retry, Describe, Translate), from the workflow bar or
  from the selection runner goes through the same lane, the same table and the same pause path as a recipe's step; a
  refusal before Start is the typed refusal alert; a failure mid-run is the one alert; a start that resolves to nothing says
  so in words (never "resolved to 0 processable files" from the workflow row itself, #4961); the bar sends no model override
  a workflow cannot take (#4963). Built (uncompiled): the typed refusal on the hand-run paths; Start and the folder's run show
  the engine's refusal where pressed; a workflow that cannot start is titled for a run, never "Import Error"; a chain the app
  cannot follow says so; a batch run with an empty scope, no project or a workflow not in the library says so; a Stop or a
  Continue the engine refuses is shown; the workflow row is no scope (#4961); the bar sends no model override to a workflow
  that takes none (#4963); the bar says when a pinned model is not sent to a workflow that takes none (#4963). Owed:
  the mid-run alert, the bar's model control disabled with its reason.
- `runner.hand-run.redo-selection` — **[PARTIAL]** (#6744, #6602) "Run a Step Again on the Selection" in a library row's
  context menu (`RunStepAgainOnSelectionMenu`) runs the chosen step on the selected folders and items as one run: the pages
  are the selection with each folder expanded to its files (`RecipeFolderScope.redoPages`, once, no duplicates). The menu
  shows when more than one row is selected or the clicked row is not a folder. A redo start sends its chosen steps as
  `steps` (`RecipeSetupStore.start`), so the engine runs those steps alone; `save` reloads `redoSteps` after a successful
  save. A refused Start, or a refused folder run, shows the engine's words in `RunRefusalAlert`. Tests:
  `RedoScopeTests`, `RunRefusalAlertTests` (the words), the `steps` expectation in `RecipeSetupStoreTests`
  (uncompiled); owed: a test of the menu's visibility rule and of `RunRefusalAlert.show` (a platform alert, no seam).
- `runner.hand-run.run-on-pages-from-three-places` — **[PARTIAL]** (#7112, owner 2026-11-28) a recipe or one step can be run on the current page, on the selected pages, and on the selected documents or items of the Items pane, the sidebar and the page strip, from the Page and Item menus (with a shortcut), from the context menu on pages and items, and from a labelled Run… button in the Source and Reader panes' bar. All open the same sheet as the segment outline's (`segment-actions.run-sheet-from-the-outline`): recipe or step, model, input reading, and the cost of a cloud model. It sends `POST /api/recipes/project/start` with `documents` (and `steps`, `model`) through the existing recipe runner, as an Activity job; a refusal or failure shows the alert. *Tests:* `test_run_step_input_reading_7112.py::test_a_run_on_pages_is_scoped_to_them_and_uses_the_chosen_model` (a run scoped to pages with the chosen model), `RunSheetScopeTests` (each entry point opens the sheet with its scope). *Built:* the sheet from Run Step… in the library, sidebar and page right-click menus and Page › Run Step… (on the key window's selected pages); pages send `redo` and `documents` with `model`. *Not built:* the current-page entry, the Source and Reader panes' Run… button and the page strip menu.
- `runner.hand-run.never-swallowed` — **[PARTIAL]** (#3931, #6602) no hand-run path drops the engine's error body: every
  `.undocumented(statusCode, _)` site that starts work reads the engine's `detail` and shows its words (182 sites drop it,
  #3931); a refused grant shows the engine's reason (#6602). Built (uncompiled): Start, the folder's run, the batch service
  (`BatchServiceError.engineRefused`), a provider that fails to add and a model that fails to delete. Owed: the remaining
  run-starting `.undocumented` sites.

**What makes each hand-run path unreliable, and the fix** (folded from the 2026-11-18 plan; the line numbers are
those of 2026-11-18, and the behaviours above say what has been built since):

**The context menus that run things.** "Run the Recipe on This Folder…" and "Run a Step Again on This Folder"
(`FocusedCommandButtons+Recipe.swift:190-232`) open Set Up when the start is refused and say nothing at the menu; Project
› Start's refusal is a silent `guard` (`:145`); Find the Documents writes the error to a store nobody traced to a view
(`:304-305`); Run Workflow on Selection labels a start failure "Import Error" (`ContentViewModifiers.swift:135-141`); a batch
run with an empty scope logs and returns (`LibraryView+BatchWorkflow.swift:76-80`); Duplicate and Make Alias log only
(`LibraryView+ContextMenu.swift:183, 206`); Translate shows no progress (`isTranslating` never read). What is right: Run
Workflow's submenu says "Models unavailable" and "needs API key" in place (`RunWorkflowSubmenuItems.swift:46-74`); Stop and
Read Again report the engine's words (`FocusedCommandButtons+Activity.swift:38-52`); a cloud refusal before Start is the
typed alert. Fix: Step 3.2 (every start path shows the engine's refusal; every failure mid-run is the one alert of Step 1.3).

**The workflow bar.** The chain's start says the right things (`Models/ChainRunWords.swift`), but a step that cannot be
realised just turns its chip red (`ContentView+WorkflowChainEngine.swift:299`), the poll swallows errors and ends silently
at four hours (`:389-425`), Stop's failures are logged (`:277`), auto-save failures are logged (`ContentView+WorkflowActions.swift:155`),
and a model pin the tool cannot take is dropped so the sentence shows a different model (`:27-97`). A run started while a
workflow row is selected takes the workflow as its scope (#4961); the bar sends an override to workflows with no
language or vision node (#4963). What is right: the step chip's "This step failed — double-click to see why" and its
popover (`WorkflowBar+ChainRail.swift:374`, `WorkflowStepInspectPopover.swift:184-208`); Compare's failed capsules with their
reasons (`WorkflowBar+Compare.swift:159-182`). Fix: Step 3.2 for the scope and override bugs and the silent paths; Step
1.3 for the alert.

**The recipe runner.** The engine's half is the most solid: batches, checkpoints, resume, pause, a page waits for its
inputs, models fetched first, memory recorded (all §13 [OK]). What breaks it is the failure kinds that still fail the run
(no credit, a key), the zero-output page (#6271), the vision path's own breaker, and the app: the summary's words exist but
the alert is unwired, the Start guard is silent, "Done with failures" is a `Partial` glyph with no words in the table when
the reason runs past eight words. Fix: Steps 1.1 to 1.3 and 2.2; the load leg (`recipes-run.reliability.hundred-pages-finish`)
run on the M4 with a provider stub that runs out of credit at page 40.

### F. The engine: one failure, on the run (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.kinds-table` [OK] (#6354; `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py`; the page's category is its kind's row in `llm/failure.page_reason`, `::test_a_pages_category_is_its_kinds`, `::test_the_typed_reading_is_the_tables_and_none_without_a_type`) — `llm/failure` holds `RunFailure` (`kind`, `words`, `fix`, `actions[]`
  of `{kind, control?, usd?, retry_after_seconds?}`, `provider`, `model`, `step`, `pages_done`, `pages_total`,
  `exception_type`, `detail` (the error's first line, redacted as in C), `refusal: CloudRefusal | None`) and one function
  `classify(exc, text, *, step, provider, model, done, total) -> RunFailure` that is the table above. `_typed_failure` and
  `_classify_provider_error` call it (the per-page `error_category`/`error_hint`/`error_action` stay as they are, now
  from the same table, so a page's reason and the run's agree). Tests:
  `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py` (each row of the table from its exception; a 401
  under `httpx` words is `key-refused`; a bare `RuntimeError("boom")` is `unexpected` with `exception_type` `RuntimeError`;
  no answer is ever `unknown`; the words name the provider's display name, never the breaker's internals).
- `run.fail.run-carries-its-failure` [OK] (#6354; `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py::test_a_stub_provider_raising_each_kind_leaves_the_row_the_status_route_and_the_jobs_list_agreeing`, `::test_a_run_that_was_paused_by_a_person_has_no_failure`, `fichero-server/tests/unit/recipes/test_recipe_run_carries_step_failure_6354.py`) — when a run ends `failed` the runner stores `failure` (the
  `RunFailure`, JSON) on the run row beside `error` (the words stay `error`, so nothing that reads `reason` changes);
  `GET /api/workflow-execution/threads/{id}/status` serves `failure`; `GET /api/activity/jobs` serves it on the failed
  `BackgroundJob` (`failure: RunFailure | None`); a recipe run whose step's run failed carries that run's `failure`
  with `step` filled, its `reason` stays `outcome_why`'s words. A run paused at a cap or by the images rule carries the
  `cap-refused`/`images-refused` failure with its `refusal`, state `paused`. A run paused by a person or by shutdown
  carries none. An OpenAPI regen. Tests:
  `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py` (a stub provider that raises each kind;
  the row, the status route and the jobs list agree; a paused-by-person run has `failure: null`),
  `fichero-server/tests/unit/recipes/test_recipe_run_carries_step_failure_6354.py`.
- `run.fail.one-failure-per-attempt` [OK] (#6354; `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py::test_three_failing_calls_leave_one_failure`, `::test_a_retried_run_is_not_failed_and_a_second_failure_is_a_new_one`) — the retry layer's own retries (`llm/retry.py`, `page_retry`) and a
  page's failure write no `failure`; only the run's end does, once; a run retried through Retry / Read them again that
  fails again gets a new `failure` and a new `failed_at`, so the attempt is told apart by `id@failed_at`
  (`activity.jobs.failed-at`). Tests: `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py`
  (three calls fail, one `failure`; a retried run has two attempts, each with its own `failed_at`).
- `run.fail.failed-stream-event` [OK] (#6354; `fichero-server/tests/unit/workflows/test_failed_event_carries_failure_6354.py`; `workflow_failed` is the activity stream's event, its `failure` JSON text in `metadata.failure`; the `error` and `systemic_error` events and the `complete` event of a run whose every file failed carry it too) — the execution stream's `workflow_failed` event (and `systemic_error`)
  carries `failure`, so a client on the stream need not poll; the `refused` event stays for the cap pause as built.
  Tests: `fichero-server/tests/unit/workflows/test_failed_event_carries_failure_6354.py`.
- `run.fail.unexpected-is-logged-whole` [OK] (#6354) — an
  `unexpected` failure writes the full traceback to the engine log at ERROR, once, with the run id, so the bug report
  can quote it; the served `detail` is the exception's first line only. Tests:
  `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py` (`caplog`: one ERROR with the run id).

### G. The bug report (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.bug-report-route` [OK] (#6354; owner 2026-11-08: the route builds the report, the app saves it on this Mac and the owner sends it, nothing leaves the Mac automatically, `run.fail.bug-report-destination`) — `POST /api/activity/jobs/{id}/bug-report` builds and answers the report
  for a failed run: `{title, body, attachments: [{name, text}]}` where `title` is "<kind>: <words' first sentence>",
  `body` is plain text and `attachments` are `run.json` (the fields in C) and `log.txt` (the run's Problems log lines,
  `activity.log.problems-first`, redacted). A run that is not failed answers 409 in words. Tests:
  `fichero-server/tests/unit/api/test_bug_report_route_6354.py`.
- `run.fail.bug-report-contents` [PARTIAL] (#6354; built, engine: every field the line names, the place the run ran and the app's version and build when the caller names them in the route's optional body, `fichero-server/tests/unit/api/test_bug_report_route_6354.py`; not built: the app sending its version and build, with `run.fail.report-shows-then-sends`, and its Swift test) — the report carries: the app version, build and tier, the engine version,
  macOS and the Mac model, the failure (kind, words, `exception_type`, `detail`), the redacted traceback of an
  `unexpected` failure (from the engine log, by run id), the workflow's name and the step's, the provider's and model's
  display names, where it ran (`activity.summary.where-and-model`'s words), pages done and total, the run's start and
  end, its duration, and the run's Problems lines. Tests: `fichero-server/tests/unit/api/test_bug_report_route_6354.py`
  (every named field present for a stubbed `unexpected` run).
- `run.fail.bug-report-excludes-the-private` [PARTIAL] (#6354; built: paths, keys, bearer headers, key-shaped values, document and page ids by their names, and a long quoted string in an error message, through `llm/failure.redact`; a person's name, from the project's knowledge-graph person entities and the macOS account's full name only, never a network lookup (manager ruling 2026-11-30, the owner may change it; `fichero-server/tests/unit/api/test_bug_report_is_redacted_6354.py`); not built: a page's text that an error message carries unquoted, and the real engine-log fixtures held to more than their timestamps surviving) — the report never carries: a file path (every `/…/` run is
  replaced by `<path>`, the home folder by `~`, before anything else), a library or project path, a page's text or a
  model's answer, a prompt, a key, token or bearer header (anything matching a key shape or the words `key`, `token`,
  `secret`, `password`, `authorization` with a value), a person's name from the account chain, or a document id. The
  redaction is one function (`llm/failure.redact`) used by `detail`, the traceback and the log lines, and it is tested
  against the real log fixtures in `tests/fixtures/engine_logs/`. Tests:
  `fichero-server/tests/unit/api/test_bug_report_is_redacted_6354.py` (a traceback with a home path, an API key in a
  URL, a bearer header and a page's text in an exception message: none of them in the report; the fixtures' lines).
- `run.fail.bug-report-destination` [GAP] (#6354; question 2 RULED by the owner 2026-11-08) — the report is SAVED on this Mac and the owner sends it: Save Bug Report… writes the `.zip` of the three parts through the Save panel (default name `fichero-bug-<date>-<kind>.zip`, in the folder the person chooses), and the alert then offers Reveal in Finder and the maintainer's address to attach it to; nothing leaves the Mac automatically, no upload, no mail composed without the person, no telemetry; the engine route stays the one source of the report. Tests: `RunBugReportTests` (the zip is written where chosen and nothing is sent; the reveal shows the file; a run with no network behaves the same).

### H. The app: an alert that says what happened and what to do (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.alert-on-a-failed-run` [GAP] (#6354) — when a run the app shows ends with a `failure`, the app raises ONE
  alert, `RunFailureAlert` (the `CloudRefusalAlert` pattern: a `.alert` on `ContentView` from an observable prompt):
  the title "Fichero stopped this run" (the cap alert's title) or "<Workflow> stopped", the message `words` then `fix`,
  and a button per action in the engine's order, titled: `retry` "Run It Again", `resume` "Resume", `open-settings`
  "Open Settings…", `choose-model` "Choose a Model…", `report-bug` "Send a Bug Report…", `reconnect` "Reconnect…", then
  "Show in Activity" and "Not Now". No raw string, no "Server error". `cap-refused` and `images-refused` are handed to
  `CloudRefusalAlert` with the run to resume (decision 5). Tests:
  `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (buttons from each served kind in the engine's order;
  a cap kind builds a `CloudRefusalPrompt` whose resend resumes the run; an `unexpected` failure offers the report first;
  no kind ever shows the raw `detail` in the message).
- `run.fail.one-alert-per-attempt` [GAP] (#6354) — the app alerts once per `id@failed_at` (`ActivityErrorWindow.seenKey`),
  records the key as seen when the alert is dismissed or acted on, keeps the seen set across launches with the ledger's,
  and never alerts for a failure older than an hour at launch or already seen; a retry that fails again alerts again.
  Tests: `fichero/Tests/Unit/general/Models/RunFailureLedgerTests` (the same failure listed by two polls alerts
  once; a relaunch with the key seen alerts nothing; a new `failed_at` alerts).
- `run.fail.alerts-coalesce-by-cause` [GAP] (#6354) — several runs failing within a minute for one cause and provider
  (`no-credit`, `key-refused`, `rate-limited`, `network`) raise one alert naming them ("3 runs stopped: <Provider> has no
  credit left…") with the same buttons; `retry` retries them all. Tests:
  `fichero/Tests/Unit/general/Models/RunFailureLedgerTests` (three `no-credit` failures, one alert, three ids).
- `run.fail.alert-reaches-a-background-app` [GAP] (#6354; question 3) — when the app is not active the same words go
  out as a user notification (`UNUserNotificationCenter`, asked for once, the first time a run fails); pressing it
  opens the Activity window on the run and raises the alert. With permission refused, the alert waits for the app to
  come to the front. Tests: `fichero/Tests/Unit/general/Models/RunFailureNotificationTests` (the notification's
  text is the alert's; one per attempt; pure content, no `UNUserNotificationCenter` in the test).
- `run.fail.actions-act` [GAP] (#6354) — `retry` calls the run's Retry (`activity.window.one-button`'s), `resume` its
  Resume with the once flags when the refusal asked for them, `open-settings` opens the control the action names
  (`settings.ai.providers` is new: the provider's row, its key field focused), `choose-model` opens the step's model
  choice (Set Up's step for a recipe run, the workflow's model for a hand run), `reconnect` runs
  `engine.silent.originals-one-press-reconnect`'s picker, `report-bug` the flow in D. Tests:
  `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (each action calls its one route on a stub client).
- `run.fail.activity-says-the-kind` [PARTIAL] (#6354; built: `ActivityJob.failureLine` in the popover's error line and tooltip, `ActivityRowFailureWordsTests`; not built: the DONE TODAY line, the opened run's heading and its action buttons) — a failed row in Activity (DONE TODAY's line, the popover's error
  line, the opened run's heading) says the failure's `words` first and its `fix` under them, from `failure`, falling back
  to `reason` for a row with none (an engine from before this); the opened run has the same action buttons as the
  alert. Tests: `fichero/Tests/Unit/general/Models/ActivityRowFailureWordsTests`.

### I. Sending the bug report (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.report-shows-then-sends` [GAP] (#6354) — "Send a Bug Report…" asks the engine for the report, shows its
  title, body and the names of its attachments, says in one line what is left out (paths, keys, your pages' text), and
  only then saves it (owner 2026-11-08: Save Bug Report…, a `.zip` of the three parts, through the Save panel; the
  owner sends it, nothing leaves the Mac by itself). Tests: `fichero/Tests/Unit/general/App/RunBugReportTests` (the preview text is the engine's;
  nothing is sent before Continue; the zip holds exactly the three parts).

### J. CLI and MCP (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.cli-says-the-fix` [OK] (#6354, #8377; `fichero-cli/tests/test_cli_run_failure_words_6354.py`; the retry and key commands are the generated ones, `fichero activity-api retry-job` and `fichero providers set-api-key`) — `fichero workflow run --wait`, `fichero workflow status` and
  `fichero activity jobs` print a failed run's `words`, then `Fix: <fix>`, then each action as the command that does it
  (`fichero workflow retry <id>`, `fichero ai providers set-key <provider>` or the regen's name, `fichero activity
  bug-report <id> --out <file>`); exit 1 for a failure, 3 for a cloud refusal as built; an `unexpected` failure says
  "a bug in Fichero" and the bug-report command first; never a traceback. Tests:
  `fichero-cli/tests/test_cli_run_failure_words_6354.py`.
- `run.fail.paused-says-who` [OK] (#8377; `fichero-server/tests/unit/workflows/test_a_pause_says_who_paused_8377.py`, `fichero-cli/tests/test_cli_run_failure_words_6354.py`) — a paused run's log line and
  activity row say who or what paused it: "waiting: all runs paused (Continue All lets them go)" while Pause All or the global
  pause holds, "paused: <the failure's words>" when a failure kind paused it, "paused for a person's answer" at a review or
  breakpoint, and "paused by user" only when a person paused it. A `--wait` that times out on a paused run adds
  "Paused: `fichero workflow threads resume <thread>` resumes it, `fichero activity-api continue-all` lets every held run go"
  (both are the generated commands).
- `run.fail.mcp-says-the-fix` [OK] (#6354; `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`; the regen's tools are `fichero_activity_retry_job` and `fichero_activity_post_job_bug_report`) — `fichero_workflow_status` and `fichero_activity_jobs` return `failure`
  intact; `fichero_workflow_run` with `wait` returns it on a failed run as `EngineError` with `detail.failure`, the
  message naming the tool for each action (`fichero_workflow_retry`, `fichero_activity_bug_report` from the regen).
  Tests: `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`.

### K. The failure on a run, carried from the former Activity spec section J (2026-11-18)

Section J (owner 2026-11-13, #6354) owned the alert before this contract existed. Its table of thirteen kinds was superseded by
section 1 above (`runner.kinds.one-table`, `run.fail.kinds-table`) and is gone. Its three behaviours that still stand are below,
unchanged. Nine were deleted as superseded, each by the id that now says it: `activity.failure.never-silent` by
`run.fail.alert-on-a-failed-run` and `runner.ask.one-dialogue-per-cause`; `activity.failure.kind-is-typed-in-the-engine` by
`run.fail.run-carries-its-failure`; `activity.failure.fixed-table` by `run.fail.kinds-table` and `runner.kinds.one-table`;
`activity.failure.app-only-displays` and `activity.failure.row-says-the-same` by `run.fail.activity-says-the-kind` and
`runner.surface.one-row-one-alert`; `activity.failure.one-alert-per-run` by `run.fail.one-alert-per-attempt` and
`run.fail.alerts-coalesce-by-cause`; `activity.failure.alert-names-the-fix` by `run.fail.actions-act`;
`activity.failure.reaches-the-person-off-window` by `run.fail.alert-reaches-a-background-app`;
`activity.failure.unknown-offers-a-report` by `run.fail.bug-report-route`, `run.fail.bug-report-contents` and
`run.fail.report-shows-then-sends`. Where the carried words below name the old kinds (`out-of-credit`, `cap-reached`,
`provider-down`, `disk-full`, `unknown`), read the contract's (`no-credit`, `cap-refused`, `network`, `unexpected`; `disk-full` is
open question 3). No test cited any of the twelve ids.

- `activity.failure.cancelled-is-not-a-failure` — **[PARTIAL]** (#6354; #6005, #4402; engine +
  app) a run, step or page the person stopped ends `cancelled` with "Stopped by you"
  (`activity.run.stop-reaches-in-flight-calls`), carries no `failure`, lights no glyph, raises no
  alert and no notification; so does a run paused by the person or by the engine's own shutdown
  (`activity.run.quit-pauses`). A page a Stop skipped is not counted as failed. *Built:* the
  `cancelled` state and its words. *Not built:* the rule that an alert never fires for it (there is
  no alert yet). *Tests (to write):* in `test_failure_kind_is_typed_6354.py`, a stopped run has
  `failure` null; in `ActivityFailureAlertTests.swift`, it raises nothing.
- `activity.failure.credit-exhausted-pauses` — **[PARTIAL]** (#6354, the pause half needs an issue of
  its own under #6354; #5933, `recipes-run.control.pause-and-resume`; engine; owner 2026-11-13) a
  failure the person can mend, or that mends itself, without losing the run (`out-of-credit`,
  `cap-reached`, `rate-limited`, `key-refused`, `provider-down`, `network`, `disk-full`, `memory`)
  PAUSES the run instead of failing it, and the alert is raised for the pause: the step's run settles `paused` at its
  checkpoint with `failure` set (the same path a review step takes, `activity.run.review-step-pauses`,
  and the one the engine's shutdown takes), the pages already read are kept and counted
  (`activity.failure.partial-results-kept`), the recipe run parks on the paused step
  (`recipes/runner.py` `ParkedOnStepRun`, #5933) and its row reads "Paused: <words>" with Resume,
  and Resume carries on from the failed step over the pages that were not done, never re-reading a
  done page (`activity.retry.one-row`, `activity.durable.idempotent`). The breaker stays open for
  its 30 s, so a Resume pressed before credit is added fails fast again and the alert updates
  rather than repeats. A failure of the other kinds ends the run `failed` as today, with the
  partial results kept. The engine, not the app, decides which kinds pause: `pauses: true` on the
  table's row. *Built:* a quota error is not page-retried (`builder.py:2192-2196`), pause at a
  checkpoint (#5933), park on a paused step. *Not built:* settling `paused` on a fatal provider
  error (today `SystemicErrorDetected` → `failed`, `runner.py:2710`), the recipe parking on it,
  the `failure` on a paused row. *Tests (to write):*
  `test_out_of_credit_pauses_the_run_6354.py` (a 402 on page 4 of
  10 leaves the run `paused` with `failure.kind == "out-of-credit"`, three pages done and kept,
  and Resume after the stub recovers reads pages 4 to 10 only and ends `done`);
  `test_recipe_parks_on_a_paused_step_6354.py` (the recipe row
  reads paused with the step's words and takes the step up again on Resume).
  *Built:* a 402 or a 401 settles the run `paused` with its `failure`, the done pages kept, and Continue reads the rest
  (`fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py`,
  `fichero-server/tests/unit/llm/test_out_of_credit_pauses_the_run_6354.py`); the recipe run parked on that step says the
  cause and carries the failure (`fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`), and its
  Continue forgets the pause (`fichero-server/tests/unit/recipes/test_recipe_pause_5933.py`). *Not built:* the pause
  for `network` (a provider that is down) and `disk-full`, which is not a kind of the table (open question 3).
- `activity.failure.partial-results-kept` — **[OK]** (#6354; #5937, #5758, #4315) whatever a
  run finished before it failed or paused is kept and shown: the pages read stay read, their
  entities and claims stay, the run's account counts them, and the row says how many ("The run is
  paused; the 212 pages it finished are kept"). A failed run reverts only the pages it was in the
  middle of to pending (`runner.py:2773`, `_finalize_documents("failed")`), never the done ones.
  *Built:* the account's done count on a failed run (`activity.run.partial-said-on-a-done-row`,
  `activity.run.step-honest-about-lost-pages`); the revert of in-flight pages (#4315); the count in a paused run's
  words and on its `failure` (`failure.with_pages_kept`). *Tests:*
  `fichero-server/tests/unit/jobs/test_partial_is_said_on_a_done_row_5937.py`,
  `fichero-server/tests/unit/llm/test_out_of_credit_pauses_the_run_6354.py` (a 402 on page 4 of 10: the three done pages
  are still read, the account counts them and the words say so),
  `fichero-server/tests/unit/workflows/test_finalize_run_documents.py` (the revert).

## Changes to existing behaviours (made in the integration of 2026-11-18)

1. The former Activity spec §J's table of thirteen kinds (`out-of-credit`, `cap-reached`, `provider-down`,
   `model-not-found`, `disk-full`, `engine-crashed`, `input-unreadable`, `refused-by-a-rule`, `unknown`, …) is superseded by
   the seventeen kinds of section F (`run.fail.kinds-table`, carried from the former failure-alerts spec) and `llm/failure.py`; §J's three
   live behaviours (`activity.failure.credit-exhausted-pauses`, `activity.failure.partial-results-kept`,
   `activity.failure.cancelled-is-not-a-failure`) are section K here since 2026-11-18, the rest deleted as superseded (section K says
   by which id). `disk-full` is a wanted kind the code lacks (listed under "New issues to file" in "Issue triage").
2. The former failure-alerts spec decision 2 ("a failed run is one that ends `failed` … the run stopped at page N of M") is
   amended: `no-credit`, `key-refused`, `network` and `memory` PAUSE and ask (owner 2026-11-13 and 2026-11-18, #6675); the
   words of those rows say "paused", not "stopped". Decision 9 and the `rate-limited` row already pause.
3. `source/recipes-run.md` section 13's last line ("a provider's in-flight or rate limit pauses the run") grows to every
   pausing kind, by pointer to section 1 here.
4. `ai/where-models-run.md` `ai.where.fallback-across-places` stays [GAP] and now says the fallback is never silent and
   never a different model (it already did); it points here for what happens instead (a pause that asks).
5. `source/engine-silent-failures.md`'s "needs attention" row and `compute/hpc-runner-acenet.md`
   `compute.hpc.failure-states-in-words` point at the one table for their kinds.

Not changed: the lanes, the throttle rule, the batch loop, the alert's shape, the bug report.

## Issue triage (folded from the 2026-11-18 plan)

What the 2026-11-18 plan said should change on GitHub. Nothing here was filed, closed or moved: each line is a
proposal for the maintainer, with its evidence as of 2026-11-18.

#### Milestones to merge or retire (no new milestone)

| Milestone | Open | Do | Why |
|---|---|---|---|
| `engine-memory-at-scale` (#349) | 1 (#6076) | fold into `recipes-run` | one issue; `recipes-run.md` Step 2.3 owns it |
| `workflows-scope-and-empty-states` (#350) | 2 (#4397, #4387) | fold into `workflows` | its spec steps are `workflows.md` 4.1 and 3.5 |
| `compute-linux-image` (#353) | 1 (#5642) | fold into `remote-compute` | `linux-server-image.md` is a slice of the compute set |
| `provider-keys` (#305) | 2 (#4632, #4631) | fold into `ai-settings` | `ai/provider-keys.md` was folded into `ai-settings.md` on 2026-10-04 |
| `ACENet` (#335), `HF` (#334) | 4, 19 | fold into `remote-compute` with `phase:` labels | parked buckets; `recipe-steps-at-scale.md` orders HF before ACENET; the window spec lists both as places |
| `cloud-permission-and-spend` (#348) | 9 | keep | its spec is live and its steps are being built |
| `Next release` (#333) | 92 | file each reliability issue into its spec's milestone (list below) | a grab-bag, per the retired build order Parked |
| (none) `run-failure-alerts` | — | do NOT create; the spec's `Milestone:` line now reads `activity` | #6354 already sits in `activity`; one window, one milestone |

#### Issues with no milestone that belong to this work

#6675 → `recipes-run` · #6569 → `recipes-run` (closes with Step 1.2) · #6587 → `Bugs - Tests - Engine` (Step 2.2) · #6602 →
`activity` (Step 3.2) · #6671 is closed; leave it.

#### From `Next release` into a spec's milestone

`recipes-run`: #5944, #5943 (dup of #5987's cap: close one), #5987, #6000, #6001, #5935, #5936, #5937, #5938, #5920,
#5919, #5874, #5877, #5881, #5863, #5862, #5861, #5859, #5872, #5865, #5870, #5939, #5963, #5952, #5953, #5954, #5955,
#5956, #6351, #6352. `activity`: #5878, #5868, #5866, #5958, #5957, #5959, #6023 (see below). `ai-settings`: #5922, #5964
(iPhone, no), #6033 … the Set Up review items stay with `recipe-designer`.

#### Duplicates, stale, or done (with the evidence)

| Issue | Verdict | Evidence |
|---|---|---|
| #5853 Stop on a page / Retry within run | fold into #6331 + #6332 (the concrete cases); close #5853 as the umbrella | `recipes-run.steps.retry-flows-through` [OK] with `test_a_page_waits_for_its_inputs_6673.py`; #6331/#6332 report a build where it did not hold: verify on a build first |
| #5355 global Pause Background Work survives relaunch | likely done: `needs-your-test` | `activity.window.run-controls` built 2026-11-15 (`jobs.pause_all`, `PUT /jobs/paused`); `test_pause_all_continue_all_6588.py` |
| #5356 pause/resume/cancel/retry on every job | mostly done: re-scope to the remainder (jobs of their own have no `failure`, Step 1.3) | `ActivityPaneVerbs.allows`; the states table in `activity-pane.md` |
| #5357 durable work | close as done, residue to Step 1.2 | `recipes-run.journey.resume-after-quit` [OK], `activity.relaunch.only-running-work-resumes` [OK] |
| #5352, #5353, #5354, #5116, #5117 SPEC umbrellas | close: the specs are APPROVED (`activity-and-automatic-work.md`) and superseded by `activity-pane.md` | the spec headers |
| #5415, #4960, #1559, #1264, #493 Activity window designs | close as superseded by #6441 (built: the pane, the window, the sidebar) | `activity.window.sidebar` built 2026-11-15 |
| #5622 two heavy jobs under memory pressure | duplicate of #6000 (close one) | `recipes-run.memory.one-heavy-model` [OK], `test_one_heavy_when_memory_tight.py` |
| #5920, #5939, #5963 model juggling / order | `needs-your-test`: built | `MODEL_ORDER` (`execution/jobs.py`), `activity.lane.one-model-at-a-time` [PARTIAL: test unrun], `test_a_run_does_not_juggle_models_5939.py` |
| #5592 fallback across places needs a ruling | close the ruling half (given: `ai.where.fallback-free-and-asked` [OK]); re-title the rest "mid-run: a failed place pauses and asks" (Step 1.1) | `where-models-run.md` §F |
| #4987 memory budget (needs-spec, in recipe-designer) | move to `recipes-run`; §1-2 and §5 done (`settings.local-model-refused-before-it-loads`, one heavy model, idle unload); §3-4 to Step 3.1 and the window | the cited ids |
| #5267 runtimes work end to end, #4620, #4621, #4626, #4628, #4629 capability audits | merge into #5267 ("each runtime proves it runs on a real page, weekly, on the owner's Mac") | five issues, one job |
| #4307, #4302, #4304, #4665, #4883, #1059, #1200 one models list / pickers / browser | re-home under the window spec; #4304 and #4302 likely done (`test_search_model_downloads_in_the_app.py`) | `models-and-compute-window.md` |
| #5649 download resumes only in its project | needs the owner's ruling (A recommended); Step 2.3 | the issue's three options |
| #6023 speed controls in Settings | close or rule: the contract and `recipes-run.md` add no setting ("the engine measures and decides") | `recipes-run.md` Prior art |
| #5370 runtimes reload per call | partly done (Kraken resident cache, `_resident`; spaCy loaded once) → `needs-your-test`, the rest to #5267 | `activity.limits.load-a-model-once` verified 2026-11-14 |
| #6354 | keep open as the alert's umbrella; its engine half is built (`run.fail.*` PARTIAL/OK) | `run-failure-alerts.md` |
| #3931 182 sites drop the error body | re-scope: the run-starting subset first (Step 3.2) | the review's silent list |

#### New issues to file (title, then one paragraph)

1. **Out of credit or a refused key pauses the run through the one pause path** — exists as #6675; add to it the
   `pauses`/`engine_retries` columns on `RunFailure` and the `_PAUSED_NOT_FAILED` set reading them, so `execution/jobs.py`,
   `llm/retry.py` and `execution/runner.py` agree on which kinds pause. No new issue; a comment.
2. **The vision tool bypasses the one retry layer, so a 429 fails the page instead of pausing** — `workflows/tools/vision_base.py:4383`
   builds a per-call `ProviderCircuitBreaker` and calls `call_with_breaker` directly; `llm/retry.resilient`, where the
   rate-limit pause and the dead marks live, never sees it. Route the vision call through `resilient`; pin with a stub
   provider answering 429 five times (the run pauses, no page fails). Spec: `runner.cloud.provider`.
3. **Kraken's "reader is not on this Mac yet" is a plain RuntimeError and reads as a bug in Fichero** —
   `llm/kraken_runtime.py:432-456` raises `RuntimeError`; `llm/failure.kind_of` types it `unexpected` and the row says
   "Something went wrong in Fichero". Raise `LocalModelNotInstalledError` (typed `model-missing`); the same for
   `llm/mlx_runtime.py:253, 277` (`runtime-unavailable`). Spec: `runner.local.kraken`, `runner.local.mlx`.
4. **A page Kraken found no lines on is read anyway and the read ends done with no text** — `recipes/done.py:705-737`
   says not done (`found > 0`), the read runs, `failed_reads` (`:446-466`) counts only pages with reasons, so the step
   ends done. Sibling of #6271. A zero-line page with no blank judgement is "no result": not done, counted and named on
   the step ("N pages had no lines to read"). Spec: `runner.results.counted-done-only-with-a-result`.
5. **Kraken's three geometry drop sites log nothing** — `kraken_runtime.py:1764, 1851, 1942` skip a polygon under three
   points and `_usable` (`:1544-1545`) drops short baselines, with no count and no line; verify whether the boxing of
   31f94d0dda runs before them, and either way count what is dropped on the page's call log beside `lines_without_outline`.
   Spec: `runner.results.no-silent-loss`.
6. **spaCy absent on the default path makes a names step "done" with no names** — `knowledge/spacy_ner.py:326-363` returns
   `None` with a warning and `extract_entities` returns `[]`; only a pinned pipeline raises `PipelineMissing`. Raise it on the
   default path too, so the step blocks under the pipeline's download (`runtime.spacy.pipelines-download-as-data`). Spec:
   `runner.local.spacy`.
7. **A 5xx is typed `network` and reads "Could not reach <Provider>"** — `llm/failure.py:197`; a provider that answered
   with an error is reachable. Add the words "<Provider> answered with an error" for 5xx under the same `network` kind (or a
   `provider-error` row words), keep "could not reach" for DNS and connection errors. Spec: `runner.cloud.provider`.
8. **`EmbedderUnavailable` while the model is being fetched is typed `model-broken`** — `llm/failure.py:177-178`; the
   words say "could not be loaded" when the model is merely not here yet. Type the fetch case `model-missing`, the load
   failure `model-broken`. Spec: `runner.local.embedder`.
9. **An MLX model that waits for memory past its deadline fails the page; it should pause** —
   `llm/local_inference.py:371-372` raises `LocalModelMemoryUnavailableError` after the wait; the contract's `memory` kind
   pauses with Continue and "Choose a smaller model". Spec: `runner.memory.hold-not-kill`.
10. **`_await_downloads` counts a download row that vanished as landed** — `recipes/runner.py:1040-1078`: `if row is None
    or row["state"] == "done": entry["landed"] = True`. A `None` row is a download that was deleted or never queued; treat it
    as failed so the step blocks, never runs without its model. Spec: `runner.download`.
11. **A dropped Slurm login fails the run with shards still out** — `remote_read/slurm_target.py:182-190` raises
    `SlurmError`, which `training/hf_jobs.cannot_reach` does not know, so `remote_read/job.py:408-428` re-raises and the row
    fails; the shards keep running. Treat it as out of reach (the row waits and says "sign in again"), and keep `send_ahead`'s
    refusal (`remote_read/pipeline.py:31-54`) on the batch's row. Spec: `runner.remote.cluster`.
12. **Activity shows neither the failure's words nor its fix, and the pane's verbs swallow their errors** —
    `failure.words`/`fix` are rendered nowhere; `ActivityPaneView+Actions.swift:118-148` turns every verb's error into
    "Retried 0 · 1 skipped"; `ActivityRunControlsBar.swift:67` shows Pause All's failure as a tooltip; the table says
    "Continue" and the Inspector "Resume"; a reason over eight words with no row words leaves the State cell blank
    (`ActivityPane+Row.swift:156-175`). One item, Step 1.3. Spec: `runner.surface.one-row-one-alert`.
13. **`RunFailurePrompt` is built and called only from tests** — `Models/RunFailurePrompt.swift:8-40` has no caller
    outside `RunFailureAlertTests`. Wire it from `ActivityStore` for a run that gains a `failure` the person must act on,
    keyed `id@failed_at`. Part of #6354 Step 2.1; file as its own step issue.
14. **Start, the folder's "Run the Recipe on This Folder…" and a workflow start fail silently or under the wrong title** —
    `FocusedCommandButtons+Recipe.swift:145` (`guard await store.start() else { return }`), `:216-232` (opens Set Up with no
    word), `ContentViewModifiers.swift:135-141` ("Import Error" for a workflow start). Show the engine's refusal in words at
    the place the person pressed. Spec: `runner.hand-run.same-contract`.
15. **The workflow bar drops a model pin the tool cannot take and swallows its poll's errors** —
    `ContentView+WorkflowActions.swift:27-97` sends the tier default with no notice; `ContentView+WorkflowChainEngine.swift:389-425`
    `try?`s the status poll and exits at four hours with no word; `:299` a step that cannot be realised turns red with no
    message. Spec: `runner.hand-run.same-contract`.
16. **Settings' Add Provider, Test Connection and delete-model errors are log-only or a tooltip** —
    `AddProviderSheet+Helpers.swift:84-86`, `ProvidersView+ProviderDetailView.swift:183-185, 497-526`. They move to the
    window (`models-and-compute-window.md`), where every verb reports; until then show the words. Spec:
    `runner.hand-run.never-swallowed`.
17. **A `disk-full` failure kind** — `activity-and-automatic-work.md` §J named it; `llm/failure.py` has none; `ENOSPC` and
    DuckDB's out-of-space land as `unexpected`. Add the kind (pauses; fix "Free disk space"; the volume named, no path).
    Spec: `runner.kinds.one-table`.
18. **A memory hold that lasts past its patience becomes a pause that says so** — `execution/throttle.py` holds for ever
    while memory is short; nothing tells the person why nothing moves except the grey line. After ten minutes (owner to
    confirm) the run pauses as `memory` with Continue and "Choose a smaller model". Spec: `runner.memory.hold-not-kill`.
19. **Spec task: the runner-reliability contract** (`specs/compute/runner-reliability.md`, DRAFT) — the owner's approval,
    then the harness files its eight steps; the open questions (network's scope, the memory patience, `disk-full`) ruled.
20. **Spec task: the Models and Compute window** (`specs/ui/models-and-compute-window.md`, DRAFT) — approval, the
    milestone question (ai-settings or activity), the four stages filed; Settings › AI slimmed in its Step 4.1.

#### Issues to close with the evidence above

#5622 (dup of #6000), #5943 (dup of #5987), #5853 (umbrella; #6331/#6332 carry it), #5352/#5353/#5354/#5116/#5117
(spec umbrellas, specs approved), #5415/#4960/#1559/#1264/#493 (superseded by #6441), #5357 (done; residue in Step 1.2),
the ruling half of #5592; `needs-your-test` on #5355, #5920, #5939, #5963, #5370, #4302, #4304.

## Build order

### The fastest path to a solid runner (ranked 2026-12-04, runner-audit-1)

The open steps of this spec (rr) and of `../source/recipes-run.md` (rec) and the runner steps of `../ui/activity-pane.md`
(act), ranked by the five goals: **W** never loses work, **H** never hangs silently, **R** resumes after a quit or a
crash, **P** pauses on network or credit and says why, **A** every run shows in Activity. Each is one builder step.
A step whose behaviours are all [OK] is done and listed last.

| Rank | Step | Goals | Why this place |
|---|---|---|---|
| 1 | rr 1.1 | P, W | The pause-or-fail column every other pause reads; no-credit and key-refused pause, not fail. |
| 2 | rr 1.2 | P, R, W | Continue from the first item not done, for every pausing kind. |
| 3 | rec 1.1 | R, W | Dead claims requeue and release their lanes after a crash. |
| 4 | rec 1.2 | R, H | Resume at once after a restart, and the gate is shown. |
| 5 | rec 4.2, rec 5.1 | R, W, A | Resume in place after a crash; Continue after a quit adopts the step and the row keeps its count. |
| 6 | rec 2.3 | H | A page never spins silently; the ceiling is measured. |
| 7 | rr 3.1 | H, P | A memory hold past its patience becomes a said pause, never a kill. |
| 8 | rr 1.3 | P, A | One dialogue per cause; the row and the alert say why. |
| 9 | rr 2.1 | P, W | Cloud: a network failure pauses, the batch's kinds are typed. |
| 10 | rr 2.2, rec 5.8 | W, H | Local runtimes raise typed kinds, never a silent empty page; the summary counts boxed lines. |
| 11 | rr 2.3 | W, H | Apple, Whisper, YOLO, OpenCV and the downloads say their kind once. |
| 12 | rec 1.3, rec 5.6 | H | The engine answers while a run goes. |
| 13 | act 11.4, act 11.5 | W, R | The durable queue: rows, leases, a paused job stays paused, nothing twice. |
| 14 | act 8.4, act 9.1 | A | Imports, conversions and the Mac's own work are job rows. |
| 15 | rr 3.2 | A, H | The hand-run paths on the same contract; no error body dropped. |
| 16 | rr 2.4 | P, A | Remote places: a lost login waits and says so; the remote row under its step. |
| 17 | rr 5.1, rr 5.2, rr 5.3 | A | The app's alert, its actions, the bug report. |
| 18 | rr 4.3 | A | The bug report's contents and redaction. |
| 19 | rr 3.3 with rec 6.1 | W, H | The soak and the runtime matrix on the real Macs. |
| 20 | the rest of rec 2.2, 2.4, 3.1, 3.2, 4.1, 5.4, 5.7, 6.2 to 6.4 | (speed, words) | Speed, memory and words once the five goals hold. |
| done | rr 2.5, rr 4.1, rr 4.2, rr 4.4, rec 2.1, rec 5.2, rec 5.3, rec 5.5 | | Every behaviour [OK]. |

Each step of Stages 1 to 3 names the files it changes (`- Files:`) and the issues it closes (`- Issues:`), folded from
the 2026-11-18 plan.

### Stage 1 — The shared foundation

#### Step 1.1 — The table's pause-or-fail and retry columns; no-credit and key-refused pause (#6675)
- Behaviours: `runner.kinds.pause-or-fail-is-the-tables`, `runner.pause.one-path`, `runner.kinds.one-table`, `activity.failure.credit-exhausted-pauses`, `activity.failure.partial-results-kept`
- Tests: fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py, fichero-server/tests/unit/llm/test_rate_limit_backs_off_then_pauses_6584.py (plus the new pause-or-fail file described under `runner.kinds.pause-or-fail-is-the-tables`)
- Size: M
- Files: `llm/failure.py` (two columns on `RunFailure` and a `PAUSES` set), `llm/retry.resilient` (a fatal answer asks the run to pause through `spend._ask_run_to_pause` as a rate limit does, and records the cause), `execution/runner.py` (`_finish_as_paused` with `failure` set for every pausing kind; `SystemicErrorDetected` for a pausing kind settles paused), `workflows/builder.py:2374-2392` (the quota wrap becomes `WorkflowPaused`), `execution/jobs.py` `_PAUSED_NOT_FAILED` reads the table's column instead of its own two names.
- Issues: #6675; the pause half of #6569; `activity.failure.credit-exhausted-pauses` to [OK].

#### Step 1.2 — Continue from the first item not done, for every pausing kind; the recipe parks on it (#6569)
- Behaviours: `runner.pause.continue-from-first-not-done`, `runner.pause.survives-relaunch`
- Tests: fichero-server/tests/unit/recipes/test_recipe_pause_5933.py, fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py
- Depends on: 1.1
- Size: M
- Files: `recipes/runner.py` (`ParkedOnStepRun` for a step paused for a cause; Continue clears the cause with `forget_rate_limit_pause` / `forget_cap_stop` and a new `forget_provider_pause`, then takes the step up over the pages not done), `api/routes/system/activity.py` (Continue on the recipe row reaches it), `llm/retry._DEAD` (Continue clears the dead mark for that provider so the first call is a real probe).
- Issues: #6569; verifies #6331 and #6332 on a build (Retry inside a run) or re-files them with the failing case.

#### Step 1.3 — One dialogue per cause; the row and the alert (#6354, #6597)
- Behaviours: `runner.ask.one-dialogue-per-cause`, `runner.surface.one-row-one-alert`, `runner.cli-mcp.same-words`, `activity.failure.cancelled-is-not-a-failure`
- Tests: fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift, fichero-server/tests/unit/execution/test_failure_in_words_6212.py
- Depends on: 1.1
- Size: M
- Files: wire `RunFailurePrompt` (`Models/RunFailurePrompt.swift`) from `ActivityStore` when a run gains a `failure` with a pausing kind that needs the person, keyed `id@failed_at`, coalesced by cause and provider; render `failure.words` and `failure.fix` in the Inspector heading and under the table's row words (`Views/Activity/Pane/ActivityPane+Row.swift`, `ActivityDetailsSections.swift`); make every pane verb report the engine's words in the status line and the Inspector (`ActivityPaneView+Actions.swift:118-148`), not a count; `ActivityRunControlsBar` shows its notice, not a tooltip; "Resume" becomes "Continue" in `ActivityMonitorModel.Control.label`; `open-settings` lands on the control named (`settings.ai.providers`). Where (engine): `failure` on every job row (`BackgroundJob.failure` for jobs of their own, downloads, remote shards), from `failed_reason`'s classification.
- Issues: #6597, #6599 (the fix-button and needs-you parts), the alert half of #6354 (Stage 2 of `run-failure-alerts.md`).

### Stage 2 — Each runner on the contract

#### Step 2.1 — Cloud providers: network pauses, LangChain retries off, the batch's kinds (#5944)
- Behaviours: `runner.cloud.provider`, `runner.cloud.batch`
- Tests: fichero-server/tests/unit/workflows/test_in_flight_budget_6671.py, fichero-server/tests/unit/llm/test_rate_limit_backs_off_then_pauses_6584.py
- Depends on: 1.1
- Size: M
- Files: `workflows/tools/vision_base.py:4383` (the per-call breaker goes; the vision call runs through `retry.resilient` so the 429 pause and the per-provider cap apply), LangChain `max_retries=0` behind the breaker, `transient` after the retries → `network` pause (not a failed page), the `network` words for a 5xx ("<Provider> answered with an error" vs "Could not reach <Provider>"), `provider_batch` lines `errored`/`expired` → `model-error` per page, a batch the account cannot pay for → `no-credit` pause.
- Issues: #5944; the 5xx-words finding; the vision bypass finding.

#### Step 2.2 — Local runtimes: Kraken, spaCy, the embedder, MLX (#5267, #6271)
- Behaviours: `runner.local.kraken`, `runner.local.spacy`, `runner.local.embedder`, `runner.local.mlx`
- Tests: fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py, fichero-server/tests/unit/db/test_embedder_model_missing_says_so.py
- Depends on: 1.1
- Size: M
- Files: `llm/kraken_runtime.py:432-456` raises `LocalModelNotInstalledError` (typed `model-missing`); the three geometry drop sites (`:1764, 1851, 1942`, `_usable`) count and log what they drop onto the page's call log beside `lines_without_outline`; `recipes/done.py` a page with zero lines and no blank judgement is "not done, no result" and the read step reports it ("N pages had no lines to read"), `failed_reads` counts it; `knowledge/spacy_ner.py:326-363` raises `PipelineMissing` on the default path too (the names step blocks under the download, `runtime.spacy.pipelines-download-as-data` fetches it); `llm/failure.py:177-178` `EmbedderUnavailable` while fetching → `model-missing`, broken → `model-broken`; `llm/mlx_runtime.py:253, 277` typed `runtime-unavailable`; `llm/local_inference.py:371-372` a memory deadline → pause, not a failed page; the Kraken unit tests stub the layout model (#6587).
- Issues: #6271, #6587, the typed-kind findings; part of #5267 (the per-runtime smoke stays with it).

#### Step 2.3 — Apple, Whisper, YOLO, OpenCV and the downloads (#6288, #6592)
- Behaviours: `runner.local.apple`, `runner.local.whisper-yolo-opencv`, `runner.download`
- Tests: fichero-server/tests/unit/llm/test_spacy_pipelines_as_files_to_spec.py, fichero-server/tests/unit/llm/test_every_download_reports_bytes_6592.py
- Depends on: 2.2
- Size: M
- Files: `workflows/tools/apple_vision_worker.py` (a stopped worker said once per run, `model-error` per page; the plan never routes handwriting to Apple Vision, #5451); `llm/whisper_runtime.py`, `llm/yolo_runtime.py`, `recipes/prepare_suggest.py` (`cv2` import failure typed `runtime-unavailable`); `llm/local_models.py` `_run_download` reports bytes for every runtime (the typed fields on the row, #6592); `installed` after a load check in the local-models list (#6591); downloads recorded in the global project and resumed at launch (#5649 option A, the owner to confirm); `recipes/runner._await_downloads` treats a `None` row as failed, never landed.
- Issues: #6592, #6591, #5649 (with the ruling), part of #6288 (the saying-once half; the root cause stays open).

#### Step 2.4 — Remote places: another Mac, the cluster, HF Jobs under their step (#5740)
- Behaviours: `runner.remote.mac`, `runner.remote.cluster`, `runner.remote.hf-jobs`
- Tests: fichero-server/tests/unit/remote_read/test_slurm_target.py, fichero-server/tests/unit/remote_read/test_read_at_scale_job.py
- Depends on: 1.1
- Size: M
- Files: `remote_read/slurm_target.py` `SlurmError` for a lost login joins `cannot_reach` so the row waits out of reach and says so (`compute.hpc.mfa-modes`), `remote_read/pipeline.send_ahead` keeps `_why` on the batch's row; `training/job.py` a cancel before submit sends nothing (#5412); `sacct` states mapped onto the table (TIMEOUT/OOM → `memory` with a smaller slice on Retry, NODE_FAIL/PREEMPTED → `interrupted`, resent once); the remote row under its recipe step with far-side state, shards and cost (`activity.remote-under-its-step`, #5740); the app's `RemoteRunInspector` reports each button's result; another Mac as an endpoint place whose loss pauses its pages.
- Issues: #5412, #5740; part of #5457 and #5951.

#### Step 2.5 — No result is lost or counted done without a result (#6271, #6673)
- Behaviours: `runner.results.no-silent-loss`, `runner.results.counted-done-only-with-a-result`
- Tests: fichero-server/tests/unit/recipes/test_left_out_is_not_done_6271.py, fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py, fichero-server/tests/unit/workflows/test_entities_only_left_out_is_counted.py, fichero-server/tests/unit/recipes/test_unread_lines_not_read_5758.py
- Depends on: 2.2
- Size: S
- Files: none; both behaviours are [OK]. Split from Step 2.2 (2026-12-04), which listed six behaviours at Size L.

### Stage 3 — Memory and the hand-run paths

#### Step 3.1 — Hold, then pause, never kill; the Mac stays usable (#6075, #6230, #6263)
- Behaviours: `runner.memory.hold-not-kill`, `runner.mac.stays-usable`
- Tests: fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py, fichero-server/tests/unit/jobs/test_throttle.py
- Depends on: 1.1
- Size: M
- Files: `execution/throttle.py` (a hold that lasts past its patience, default ten minutes, becomes a `memory` pause on the run with Continue; the first paging reading reads the previous sample from the run's record so it can hold; warn-level pressure with swap growing holds), `execution/jobs.py` (a started run begins at once, throttled, never waits for Run now; in-use slows to half the performance cores, `activity.throttle.in-use-slows-to-half`), the popover's paging line.
- Issues: #6263, #6230, the pause half of #6075 and #4987 §3.

#### Step 3.2 — Context menus, the workflow bar and the selection runner on the contract (#4961, #4963, #3931)
- Behaviours: `runner.hand-run.same-contract`, `runner.hand-run.never-swallowed`, `runner.hand-run.redo-selection`, `runner.hand-run.run-on-pages-from-three-places`
- Tests: fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift, fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py (plus a new Swift test of the workflow bar's scope and override, #4961, #4963, to write)
- Depends on: 1.3
- Size: M
- Files: `App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift:137-151` (Start's `guard … else { return }` shows the engine's refusal; the folder's "Run the Recipe on This Folder…" shows why before opening Set Up), `ContentView+WorkflowActions.swift` (the start-failure alert is titled for a workflow, never "Import Error"; a dropped model pin is said; `try?` on stop reports), `ContentView+WorkflowChainEngine.swift:389-425` (poll errors and the deadline say so), `LibraryView+BatchWorkflow.swift:76-80, 200-214` (an empty scope and a workflow not runnable here say so), `ContentView+WorkflowScope.swift` (a selected workflow row is never the scope, #4961; no override a workflow cannot take, #4963), `AddProviderSheet+Helpers.swift:84-86` and `ProvidersView+ProviderDetailView.swift` (errors shown, not logged), the 182 `.undocumented` sites that start work read `detail` (#3931, the run-starting subset first).
- Issues: #4961, #4963, #6602, part of #3931; #6744 (the redo menu's visibility test), #7112 (the current-page entry, the Source and Reader panes' Run… button, the page strip menu).

#### Step 3.3 — The soak and the runtime matrix on the real Macs (#6732, #6860)
- Behaviours: `runner.soak.drives-the-real-engine`, `runner.measured.runtime-matrix`
- Tests: fichero-server/tests/unit/scripts/test_soak_run_6732.py, fichero-server/tests/unit/scripts/test_runtime_matrix.py
- Depends on: 3.1
- Size: S
- Files: `scripts/soak_run.py` (a per-page ledger beside the per-step account); the manager's runs on the iMac and the 8 GB M1 over 5000 real pages are the acceptance. `recipes-run.md` Step 6.1 (#6860) builds the matrix's code half under this behaviour; the measured runs on each Mac are owed here.

The two stages below are the former failure-alerts spec's build order, carried here on 2026-11-18 with its steps renumbered (its 1.x became 4.x, its 2.x became 5.x); every step keeps #6354. Stage 1 above (the pause-or-fail columns) and Stage 4 (the kinds table and the served model) describe the same table from two sides and are built together.

### Stage 4 — The engine: one failure, on the run

#### Step 4.1 — The kinds table and the served model (#6354)
- Behaviours: `run.fail.kinds-table`, `run.fail.unexpected-is-logged-whole`
- Files: a new `llm/failure` (`RunFailure`, `classify`, `redact`), `execution/runner.py` (`_typed_failure` and `_classify_provider_error` call it), `workflows/circuit_breaker.py` (export `provider_display`)
- Tests: fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py
- Size: M

#### Step 4.2 — The run carries its failure; the stream says it (#6354)
- Behaviours: `run.fail.run-carries-its-failure`, `run.fail.one-failure-per-attempt`, `run.fail.failed-stream-event`
- Files: `execution/runner.py` (the three failure ends and the cap pause), `workflows/activity_store.py` (a `failure` column), `api/routes/workflow_execution/schemas.py` and `core.py` (status), `api/routes/system/activity.py` (`BackgroundJob.failure`), `recipes/runner.py` (the step's failure on the recipe run), the OpenAPI regen
- Tests: fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354, fichero-server/tests/unit/recipes/test_recipe_run_carries_step_failure_6354, fichero-server/tests/unit/workflows/test_failed_event_carries_failure_6354
- Depends on: 4.1
- Size: M

#### Step 4.3 — The bug report, built and redacted (#6354)
- Behaviours: `run.fail.bug-report-route`, `run.fail.bug-report-contents`, `run.fail.bug-report-excludes-the-private`
- Files: a new `api/routes/system/bug_report`, `llm/failure` (`redact`), `core/engine_log.py` (read a run's traceback by id), the regen
- Tests: fichero-server/tests/unit/api/test_bug_report_route_6354, fichero-server/tests/unit/api/test_bug_report_is_redacted_6354
- Depends on: 4.2
- Size: M

#### Step 4.4 — The CLI and MCP say the fix (#6354)
- Behaviours: `run.fail.cli-says-the-fix`, `run.fail.mcp-says-the-fix`
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`workflow_run`, `workflow_status`, the activity commands, a `bug-report` command), `fichero-mcp/src/fichero_mcp/openapi_runtime.py` (`_with_ways_through` grows a `failure` case), the regen outputs
- Tests: fichero-cli/tests/test_cli_run_failure_words_6354, fichero-server/tests/unit/mcp/test_mcp_run_failure_6354
- Depends on: 4.3
- Size: S

### Stage 5 — The app: the alert, once, with its buttons

#### Step 5.1 — The alert and its ledger (#6354)
- Behaviours: `run.fail.alert-on-a-failed-run`, `run.fail.one-alert-per-attempt`, `run.fail.alerts-coalesce-by-cause`
- Files: a new `Views/Shell/RunFailureAlert` and `Models/RunFailurePrompt`, `Models/ActivityErrorLedger.swift` (the alert's seen set beside the popover's), `ActivityStore` (a failed job's `failure`), `ContentView.swift` (the modifier), `CloudRefusalPrompt.swift` (a resume resend)
- Tests: fichero/Tests/Unit/general/Views/RunFailureAlertTests, fichero/Tests/Unit/general/Models/RunFailureLedgerTests
- Depends on: 4.2
- Size: M

#### Step 5.2 — The actions act; Activity says the kind (#6354)
- Behaviours: `run.fail.actions-act`, `run.fail.activity-says-the-kind`
- Files: `RunFailureAlert.swift`, `AISettingsView+Tabs.swift` (`settings.ai.providers` deep link), `ActivityWindowGroups`/`ActivityMonitorRow` (the words and fix), `ActivityPopoverSummary.swift`, the opened run's details
- Tests: fichero/Tests/Unit/general/Views/RunFailureAlertTests, fichero/Tests/Unit/general/Models/ActivityRowFailureWordsTests
- Depends on: 5.1
- Size: M

#### Step 5.3 — Send a Bug Report, and the background app (#6354)
- Behaviours: `run.fail.report-shows-then-sends`, `run.fail.bug-report-destination`, `run.fail.alert-reaches-a-background-app`
- Files: a new `App/Menus/Help/RunBugReport` (beside `SaveLogsForSupport.swift`, sharing its confirm-then-act shape), a new `Models/RunFailureNotification`
- Tests: fichero/Tests/Unit/general/App/RunBugReportTests, fichero/Tests/Unit/general/Models/RunFailureNotificationTests
- Depends on: 4.3, 5.2
- Size: M

After Stage 5: the Models and Compute window. Its own spec and build order (`../ui/models-and-compute-window.md`, five stages). It depends on Stage 1 here (the window's "Last failed" column reads `failure`) and on Activity's Models tree (built, `activity.window.models-tree`).

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | one alert per cause; the row's words and fix from `failure`; no raw text | `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` |
| Availability (Swift) | y | the alert modifier mounted; the hand-run paths reach it | the same |
| Backend (pytest) | y | every kind's pause-or-fail; Continue from the first item not done; each runner's failure a `RunFailure` | `fichero-server/tests/unit/llm/`, `fichero-server/tests/unit/recipes/`, `fichero-server/tests/unit/remote_read/` |
| MCP | y | `failure` intact on a paused recipe run | `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py` |
| CLI | y | words, fix and the Continue command | `fichero-cli/tests/test_cli_run_failure_words_6354.py` |
| Click-around (XCUITest, Mac) | later | a stub provider's 402 pauses a run; the dialogue's buttons | — |
| Load (#4634) | y | the 100-page run with a provider that runs out of credit at page 40 pauses once and finishes after Continue | `fichero-server/tests/perf/test_recipe_run_100_pages.py` (extend) |

## Accessibility identifiers (carried from the former failure-alerts spec)

`runFailure.alert` · `runFailure.alert.action.<kind>` (`retry`, `resume`, `openSettings`, `chooseModel`, `reportBug`,
`reconnect`) · `runFailure.alert.showInActivity` · `runFailure.alert.notNow` · `runFailure.report.preview` ·
`runFailure.report.continue` · `activity.row.<jobId>.failure` (the words and fix on the row) · `settings.ai.providers`.

## UX completeness (carried from the former failure-alerts spec)

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `runFailure.alert.action.retry` | Run It Again | Starts the same run again from where it stopped | `runFailure.action.retry` | test |
| `runFailure.alert.action.reportBug` | Send a Bug Report… | Shows what the report holds before anything is sent | `runFailure.action.reportBug` | test |
| `runFailure.alert.action.openSettings` | Open Settings… | Opens the setting the failure names | `runFailure.action.openSettings` | test |
| `runFailure.alert.action.chooseModel` | Choose a Model… | Opens this step's model choice | `runFailure.action.chooseModel` | test |
| `runFailure.alert.showInActivity` | Show in Activity | Opens the run in the Activity window | `runFailure.showInActivity` | test |

## Open questions for the owner

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the run pauses; local steps on pages already read go on. **Does `network` pause the whole run, or only the pages of the provider that is unreachable?** Recommended: the
   run pauses (the next pages would fail the same way); local steps on pages already read go on.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: ten minutes with no page admitted, then a pause that asks. **How long does a `memory` hold wait before it becomes a pause that asks?** Recommended: ten minutes of holding with no
   page admitted, then "Paused: not enough memory for <model>" with Continue and "Choose a smaller model".
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: add it, as its own issue. **A `disk-full` kind.** The §J table named it; the code has none. Recommended: add it (pauses, fix "Free disk space",
   the volume named), filed as its own issue (the plan lists it).

Carried from the former failure-alerts spec (its questions 1 to 6, unanswered when it merged here):

4. **Ruled** (manager 2026-11-30; the owner may change it): no, as Decision 2 says. No share-of-pages threshold is added; `SystemicErrorDetected` already ends a run that fails throughout. **Is a partial run a failed run?** Decision 2 says no: "Done with failures: 3 of 203 pages" finished, and Activity's
   Partial line with Retry is the surface; only a run that ENDS failed, or pauses at a cap or the images rule, alerts. If
   the owner wants an alert when more than some share of pages fail (say a quarter), that is one threshold in the
   runner's `SystemicErrorDetected`, which already ends such a run failed.
5. **Where does the bug report go?** (a) a GitHub issue on the public repo, opened from the app by the person's own
   account (the app has no token; it would open a prefilled new-issue page in the browser, body length capped); (b) a
   mail to the maintainer through the Send Logs path (needs the address that `help.send-logs-to-the-maintainer` still
   lacks); (c) a local file the person attaches by hand (what the spec does until ruled); (d) a maintainer-run endpoint.
   The route builds the same report whichever is chosen.
6. **Ruled** (manager 2026-11-30; the owner may change it): as the spec line has it: `run.fail.alert-reaches-a-background-app` asks for notification permission the first time a run fails; a person who refuses gets the red Activity pill and the alert on return. **A notification when the app is in the background?** `run.fail.alert-reaches-a-background-app` asks for
   notification permission the first time a run fails. The alternative is no system notification: the alert waits for the
   app to come to the front, and the Activity pill shows red meanwhile.
7. **Ruled** (manager 2026-11-30; the owner may change it): it stops the later cloud steps, which would fail the same way, and alerts once at that step; local steps on pages already read go on, as question 1 has it. `source/recipes-run.md` carries the recipe line. **Does a recipe stop at a step whose failure will fail every later cloud step** (`no-credit`, `key-refused`,
   `cap-refused`, `network`), or carry on to the next step as it does today and alert once at the end? The spec alerts at
   the step's failure and leaves the recipe's own behaviour to `source/recipes-run.md`.
8. **Ruled** (manager 2026-11-30; the owner may change it): yes: the project's and the library's names stay out of the report, the default written here. **Is the project's name private?** The bug report leaves out every path and document id; it keeps the workflow's and
   step's names. Whether the project's name and the library's name are in it is the owner's call (default here: out).
9. **Ruled** (manager 2026-11-30; the owner may change it): as the table has it: it alerts with "wait a few minutes", and only when the run still ends failed after the retry layer's waits. **Does `rate-limited` alert at all?** The retry layer already waits; a run that still fails is rare. The table alerts
   with "wait a few minutes"; the owner may prefer it silent in Activity with Retry.
