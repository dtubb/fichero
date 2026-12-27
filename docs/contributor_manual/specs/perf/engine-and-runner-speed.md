# Engine and runner speed: pages a minute, model loads, the queries a page costs, and the token-free bench — Design Spec (#8272)

> Milestone: Builder
> Manual: TBD — the contributor manual's testing page must explain the one bench command, the two legs, and how to record new answers
> Spec: building-fichero-locally.md (the one harness spec). This file is the one current spec for how fast the engine
> and the runner read a page, and for the token-free test and benchmark system that measures every recipe and step. It
> folds in `harness/test-and-benchmark-system.md` (below, with the review of 2026-12-20 applied) and keeps its ids. The runner's own speed lines
> (`runner.speed.*`, `runner.mac.stays-usable-while-fast`) stay in `compute/runner-reliability.md` and are cited here.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day ("get the specs consolidated and updated",
> #8272).** Tags as in the harness spec: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete ·
> [GAP] not built. Read against the land branch at `b2c60c7e09`.

Siblings: `harness/builder-throughput.md`, `app-speed.md`, `multi-machine-reliability.md`. The bench below is the measurement method
all four use: its corpus, its stub cloud and its joint quality-and-speed ratchet.

## What is true today

- **Cold start.** A test holds the engine's cold start to 20 s; its baseline is 2,500.9 ms
  (`test_engine_cold_start_perf.py:55`). [OK]
- **Launch.** A launch budget of 8 s (`test_engine_launch_budget_perf.py:43`). [OK]
- **Pages a minute.** No gate: the 100-page leg skips (`test_recipe_run_100_pages.py:43`). [GAP]
- **Model loads.** Each load is timed and recorded per step, one load per model (`core/perf.py:52-83`,
  `step_memory.py:43`, `test_memory_recorded_per_step_6673.py`). [OK]
- **Queries a page costs.** Ten hot paths hold their statement counts flat as pages grow
  (`test_statement_budgets_do_not_grow_with_pages.py:107`); writing readings still creates one row a line. [OK] / [GAP]
- **PDF pages.** Every page is rendered at 300 dpi and four documents are cached (`vision_base.py:2216-2280`). [GAP]
- **Where a page ran.** Writing `ran_on` grows with the square of the pages (`runner.py:1967-1975`). [GAP]
- **Perf rung.** The rung is void on a loaded machine: it needs a load under 2.0 (`perf_engine_run.py:90`,
  `perf_rung.py:143`) and the iMac runs at 40-110. [PARTIAL]
- **Runner speed lines.** `runner.speed.kraken-cpu`, `runner.speed.gpu-use`, `runner.speed.calibration-per-place`,
  `runner.speed.stage-gap`, `runner.speed.load-vs-work`, `runner.speed.cloud-pages-a-minute`, `runner.speed.perf-log`
  and `runner.mac.stays-usable-while-fast` are all GAP in `compute/runner-reliability.md` (lines 459-487). [GAP]

The latest measurements:

| When | What | Number | Source |
|---|---|---|---|
| 2026-11-18 | iMac, 110 pages, Kraken | 1,904 s; 12.2 s a page wall; peak 7.93 GB | the runner review of that day |
| 2026-11-19 | Kraken segmentation a page | 7.05 s iMac, 7.35 s M4 Air; one load per model | the runner measurement of that day |
| 2026-12-18 | blla on CPU (#8128), under load | median 23.6 s, p95 42.6 s; import 125 s | the engine speed notes of that day |

## Targets

- Cold start under 20 s and launch under 8 s, kept (the tests above).
- One model load per model per run, kept.
- Statements per page flat as pages grow, for every hot path, including writing readings.
- Pages a minute: a number per reader and machine, set from the first 100-page and 5,000-page runs (build-order step
  1.12) and then held by the ratchet below; a page rendered only when it is asked for.

## How it is measured

By the bench below: recorded answers through one seam, no network, no token; a joint ratchet that fails a change that
makes a step slower or worse; a GitHub leg and an idle leg. A timing taken on a machine whose load is over the rung's
limit is void, never a pass.

## Order of work

Named steps that are already queued, in order; none is restated here.

1. The bench's own steps 1-17 and the case groups after them, below.
2. The 100-page and 5,000-page runs: build-order part 1, step 1.12.
3. The step audit's ten speed wins (the step audit of 2026-12-20, section 3).
4. The PDF fix: render only the requested page.
5. #7335, #7329, #7336, #8127, #8128, #8112, #8214, #8258.
6. The runner speed lines in `compute/runner-reliability.md`.

## The test and benchmark system (folded from harness/test-and-benchmark-system.md)

Moved from `harness/test-and-benchmark-system.md` (written 2026-12-20, #8272) and then corrected by the review of that
night (the test system review of 2026-12-20: twelve ranked fixes, the tier table and a build order of one-worker-hour
steps, applied below). "This spec" in it means this section. The owner's mantra orders what the bench measures:
reliability, efficiency, performance, cost, memory, speed, accuracy.

## Intent

The owner, 2026-12-20: "design a proper testing / performance system for multiple languages, recipes and file types that
we can test for speed but also quality, and that doesn't require tokens."

What the owner observes when this is done:

1. One command, run by a worker on any Mac or on a GitHub runner, runs every recipe step over a fixed set of pages in nine
   languages, three hands and seven file types, and prints one table: for each step, its quality against checked truth
   next to its speed, each against the last accepted figure.
2. That run costs no tokens and opens no network connection. Cloud answers are replayed from recordings kept in the
   repository; local models run offline; everything else is a deterministic stub.
3. A change that makes a step faster but reads, names, dates, splits or finds worse fails. Speed can never hide a loss of
   quality, because quality is judged first and in the same run.
4. Counted figures (SQL statements, cloud calls, tokens, model loads, quality scores on deterministic paths) are judged on
   every machine, loaded or not. Clock and memory figures are judged only on an idle Mac and only against figures from the
   same model of Mac.
5. Every night a report lists what got better, what got worse and what could not be measured, per step and per language.

Four rules every line below serves:

1. **No tokens in a normal run.** Recording new cloud answers is a separate, explicit, budgeted run, never a side effect.
2. **Truth is checked, never guessed.** Every page carries truth made by construction (a generated page) or taken from a
   public ground-truth set under its licence (a real page). Nothing private, nothing copyrighted.
3. **One of each.** One scorer per metric, one stub cloud seam, one corpus manifest, one ratchet judge, one ledger (the
   step-outcome ledger of `compute/correct-measure-distil.md` section F, `stepcontract.errors.ledger`).
   The existing pieces are extended, not copied (section "What exists").
4. **A figure that cannot be measured says so.** A busy machine gives VOID for its timings, never a pass and never a red;
   a missing recording fails loudly; a step with no case fails the coverage guard.

## What exists (read from the code)

| Piece | Where | State |
|---|---|---|
| Cloud capture and replay of vision calls, keyed by the call's cache key | `fichero-server/src/fichero_server/llm/provider_batch.py` (`capturing`, `answering`, `through_the_seam`, `AnswerBook`); used by `fichero-server/src/fichero_server/remote_read/capture.py` and `remote_read/cloud_batch.py` | [PARTIAL]: hooked into `llm.vision` only (the one caller of `through_the_seam` in `llm/__init__.py`); `chat`, `chat_structured` and `audio_transcription` go to the network; a key with no line "goes as a plain call", so a miss is silent spend, not a failure |
| Mock provider | `fichero-server/src/fichero_server/llm/mock.py` (`mock_chat_response`, `mock_vision_response`, `mock_structured_response`), chosen by `provider == "mock"` | [PARTIAL]: answers from a prompt prefix; no fault answers (empty, content filter, timeout, quota) |
| Token and cost accounting | `collect_usage` in `llm/__init__.py`, `aggregate_usage` in `llm/usage.py` | [OK] |
| SQL statement counter | `count_statements` in `fichero-server/src/fichero_server/core/duckdb_session.py` | [OK]; not recorded per step |
| Reading error rate | `character_error_rate` in `fichero-server/src/fichero_server/workflows/transcription_accuracy.py` | [PARTIAL]: copies in `training/one_trainer.py`, `training/evaluation.py` (`word_errors`, `wer_over`), `training/reasons_ab.py`; the retired build order step 0.10 already orders them folded into one, on grapheme clusters |
| Names F1 with a noise band | `score_names`, `noise_band` in `fichero-server/src/fichero_server/knowledge/names_scorer.py` | [OK] |
| Statements and dates scoring | `score_statements` in `knowledge/statements_scorer.py`; `score_date_and_place` in `knowledge/date_and_place.py` | [PARTIAL]: shaped for the knowledge graph's own review rows, not for truth files |
| Table cell F1, search recall@k, split and region overlap | none for truth files; an `_iou` helper in `recipes/samples.py` | [GAP] |
| Sample files of each type | `test-fixtures/files/` (PDF, JPG, TIFF, PNG, DOCX, WAV, MP3, HEIC, JP2 and others) via `fichero-server/tests/fixture_paths.py` (`sample_file`) | [PARTIAL]: one of each, no truth, no spread, no EXIF rotation, no multi-frame TIFF, no mixed-size PDF |
| Public PAGE and ALTO pages with provenance | `fichero-server/tests/unit/formats/fixtures/` and its `PROVENANCE.md` (Arabic, Cree syllabics, tables, multilingual ALTO); the vendored corpus `fichero-server/tests/unit/formats/fixtures/corpus/CORPUS.md` adds vertical Chinese and Japanese, Syriac, Greek and Ajami | [OK] as reader fixtures. XML only, no images: they serve the import and export round-trip case, never reading or layout. Two rows are CC-BY-SA-4.0 |
| Ground-truth catalogue | `docs/contributor_manual/testing/ground-truth-catalogue.yaml` and its `.md` (#8277: 45 sets covered, 38 candidates, 30 of the candidates' licences UNVERIFIED) | [PARTIAL]: not read by any code; it becomes the manifest's candidate list |
| Evaluation route and CLI | `fichero-server/src/fichero_server/api/routes/evaluation.py`; the generated `evaluation` group in `fichero-cli/src/fichero_cli/openapi_surface_generated.py` | [PARTIAL]: no bench job behind them; the module `fichero_server/evaluation/language_bench.py` exists, the bench route, the CLI command and the MCP tool do not |
| Who made a reading | `made_by_a_person` in `fichero-server/src/fichero_server/models/segments.py`; `unmarked_import_pages` in `fichero-server/src/fichero_server/recipes/bakeoff.py` | [OK] as the one rule; no bench case imports truth and trains on it, or checks a remote reading's provenance |
| A rung on a machine without its tool | `PERF_MISSING` in `fichero-builder/fichero_builder/check_tool.py` | [PARTIAL]: "not run" only for a perf crash that matches the pattern; any other missing interpreter is judged red (#8288) |
| Language fixtures, one folder per script family | ordered in `compute/correct-measure-distil.md` section F and the retired build order step 0.1 | [GAP] |
| Bundled OFL fonts | `fichero-server/src/fichero_server/resources/fonts/` (Junicode, Noto Syriac, Coptic, Mongolian, Cherokee) | [PARTIAL]: no Arabic-script, handwriting or typewriter face |
| Corpus manifest with SHA-256 | `scripts/perf_corpus.json`, generator `scripts/perf_fixture.py` | [PARTIAL]: two corpora, one page each, no truth, no language or hand fields |
| Ratchet judge with noise band, cold and warm runs, thermal VOID | `scripts/perf_trial.py` (`judge`, `measure_key`, `compare`, `judge_measure`, `NOISE = 0.10`, `MEASURES`) | [PARTIAL]: every measure is lower-is-better; no quality measure; no deterministic/hardware split |
| Engine perf rung | `scripts/perf_engine_run.py` into `fichero-builder/fichero_builder/perf_rung.py` (`judge`, `raised_baselines`), `[check.perf]` in `harness.toml` | [PARTIAL]: idle gate makes it VOID on a loaded runner; `scripts/perf_baseline.json` has `"figures": {}`; runs all of the perf tests as one timing |
| Per-test time and memory ratchet that tightens | `fichero-server/tests/perf_ratchet.py`, `fichero-server/tests/perf_baseline.json` | [OK] for its routes and query counts; its per-test milliseconds are noisy on a loaded Mac |
| Fixed workloads w1 to w10 | `[perf.workloads]` in `harness.toml` | [OK] as drivers; none scores quality, none covers a recipe step by step |
| Test machines | `[machines]` (`imac`, `m1air`) and `[perf.machines.m4air]` in `harness.toml`; `builder measure` (`fichero-builder/fichero_builder/measure.py`) | [OK] |
| Worker runs on GitHub | `builder try` (`fichero-builder/fichero_builder/try_run.py`), `.github/workflows/tests.yml` (`engine` on ubuntu, `engine-macos`, a `schedule:` trigger) | [OK] |
| Nightly part runner | `fichero-builder/fichero_builder/nightly.py` (`run_night`, `_run_parts`, `keep_log`) | [PARTIAL]: the `[nightly]` table in `harness.toml` is switched off |
| Long-run engine driver | `scripts/soak_run.py` (`tree_rss_mb`, `leak_slope_mb_per_hour`, `judge`); `fichero-server/scripts/bench_reading.py`, `bench_runner_kraken.py`, `bench_same_model_pages.py`, `bench_spacy_pipe.py`, `e2e_recipe_run.py`; `scripts/spacy_pipe_bench.py`, `scripts/runtime_matrix.py`; `fichero-server/tests/perf/test_recipe_run_100_pages.py` | [PARTIAL]: seven drivers, none scores against truth; retired as listed under "What this replaces" |
| Models never fetched in tests | `HF_HUB_OFFLINE` set in `fichero-server/tests/conftest.py` | [OK] |
| Network denied in tests | no socket guard in any conftest | [GAP] |

## The corpus: languages, scripts, hands and file types

One corpus, one manifest, in two sizes: **smoke** (one page per cell, about 60 pages, minutes on a GitHub runner) and
**full** (about 300 pages, including the 100-page engine set of #8263, for the idle leg). The smoke set is a strict subset
of the full set, so a smoke figure and a full figure for the same page are the same measurement.

### The matrix

| Axis | Values |
|---|---|
| Language | Spanish, Latin, French, English, Portuguese, Italian, German, Arabic (Arabic script), Ottoman Turkish (Arabic script) |
| Hand | print (book type), typescript, handwriting |
| Layout | one column, two columns, a table, a two-page spread, a page with marginal notes |
| Runner | this Mac (MLX, CPU), HF Jobs CPU and GPU flavours, the cluster; remote places run through a stub launcher that replays a recorded job |
| File type | PDF with a text layer, scanned PDF (mixed page sizes, one rotated, one with an offset crop box), JPG (one with EXIF orientation 6, one spread with a dark gutter, one with a bright gutter), multi-frame TIFF, PNG (clean, faded, blank), DOCX, WAV and MP3 (speech) |

Not every cell is filled: the full set holds every language in print and handwriting, typescript in the six Latin-script
languages where typewriters were common (Spanish, French, English, Portuguese, Italian, German), every layout in at least
two languages including one in Arabic script, and every file type in at least two languages. The five script families of
`compute/correct-measure-distil.md` section F (right to left, no spaces, vertical, abugida, Latin) keep their own folder
and their 17 step-kind tests; this corpus carries the right-to-left and Latin families at benchmark scale and links their
folder rather than copying it.

### Sources and licences

- **Generated pages** (most of the set): public-domain text rendered by a script kept beside the corpus, with a seed, so
  two generations are byte-identical. Text: Project Gutenberg and Wikisource texts whose authors died before 1926, the
  Universal Declaration of Human Rights in each language (as section F already uses), and for Ottoman Turkish printed texts
  from before 1928. Faces: SIL OFL 1.1 or Apache 2.0 only (a book face, a typewriter face, two handwriting faces, an Arabic
  naskh face), each vendored with its licence as `source/languages-scripts-signs.md` requires. Ageing (skew, noise, faded
  ink, paper grain, a curved baseline for handwriting) is applied by the same seeded script.
- **Real pages**: real pages with images come through the catalogue (`docs/contributor_manual/testing/ground-truth-catalogue.yaml`),
  which is the manifest's candidate list: a set enters the corpus only when its row is VERIFIED with a licence read at
  source. The vendored PAGE and ALTO files in `fichero-server/tests/unit/formats/fixtures/` have no images and serve only
  the import and export round-trip case.
- **Licences.** Vendored files: CC0, CC BY, CC BY-SA, OFL, Apache-2.0, public domain, or the repository's own licence for
  generated files. NonCommercial, NoDerivatives and UNVERIFIED are never vendored and never fetched by CI. The sets that
  hold NonCommercial pages stay with the by-hand fetchers (`scripts/fetch_sample_corpus.py`, `make_test_corpus_folder.py`).
  The catalogue merges into the corpus manifest: one file, one licence guard, one status field.
- **Speech**: a seeded synthetic voice from the Mac's own `say` is not reproducible across macOS versions, so the audio is
  rendered once and committed with its text, under the corpus licence.

Every file has a provenance row: source, licence, the generator and seed or the upstream id, and its SHA-256. A file with
no row, or a row naming a person's private archive, fails the corpus guard.

### Truth format

One folder per page: the image or document, a PAGE XML file (the format the engine already reads and writes), and one
`truth.json` holding only what PAGE cannot: the language and script, the hand, the expected split (cut positions, or
"single page"), the regions with their kinds, names as spans with types, dates (as written and as ISO), statements as
subject, predicate and object pointing at name spans, table cells by row and column, catalogue fields, and for the search
step a list of queries with the pages that answer each. Line text and line boxes live in the PAGE file only. Generated
pages get their truth from the generator (truth by construction); real pages from their upstream ground truth, converted
once by a script and committed. Bench truth lives in `truth.json` and is never written to a library as a person's pass:
an import is not truth (`source/ground-truth.md`).

## The stub cloud: replay, faults and recording

### One seam for every call kind

The provider-batch seam already answers vision calls from an `AnswerBook`. It is widened to the other three call kinds
(`chat`, `chat_structured`, `audio_transcription`), keyed by the call kind plus the call's existing cache key
(`_vision_cache_key` and its equivalents: provider, model, prompt, content digests, `max_tokens`, `temperature`; the
sampling fields stay so a retry gets a different answer), and given a strict mode: inside a bench run, a call whose key has
no recorded line raises `ReplayMiss` naming the step, the page and the key. Replay and strict mode are an engine setting
read at start (`FICHERO_LLM_REPLAY=<books dir>`), since the seam is a ContextVar (`_SEAM` in `llm/provider_batch.py`) and
does not cross into the engine's process; a context manager in the bench command would reach nothing. A changed prompt therefore fails the run instead of spending.
Prompt assembly, image cropping and encoding, answer parsing, token pricing, egress checks and database writes all run as
they do for real; only the network round trip is replaced. Replayed lines carry the recorded usage, so tokens and cost
per page are real figures at zero cost.

### Faults

A recorded book may also hold fault lines: an empty answer, a `content_filter` finish, a timeout, a 429 quota answer and a
malformed JSON answer. Each step's case runs once with its fault line and asserts the step's documented failure (the
runner's failure kind, the page row, no artifact saved, completed pages kept), which is how the incident in the PDF review
of 2026-12-20 (a refusal treated as an unexpected bug) becomes a test. A run in which every page failed ends failed, never
done (#8290, #8294); the CPU flavour failing on HF Jobs (#8290) is a case through the stub launcher. The mock provider stays for unit tests; its
structured answers become schema-generic so every step's schema gets a valid answer.

### No network

A bench run installs a socket guard before the engine starts: any connect outside the engine's own Unix socket raises.
Local models load from the local cache only (`HF_HUB_OFFLINE`, as the test conftest already sets).

### Recording new answers

Recording is its own command and its own run: it is started by a person, never by the ladder or the nightly; it names the
steps and the budget in dollars, capped in `harness.toml [spend]`; it runs the same cases in record mode, which is new
(send, then append: today's `capturing` sends nothing), stops when the budget is
spent, and writes one JSONL book per step and model under the corpus folder (key, text, usage, finish reason, model id,
date). Books are text only (no images), so they are small and reviewable in a diff. A book is re-recorded only when a key
changes, and the commit that changes a prompt carries the re-recorded lines.

## Every recipe and every step: what is scored against what

Every runnable job (`WORKFLOW_FOR_JOB` in `fichero-server/src/fichero_server/recipes/start.py` and the card kinds run by
`_run_card` in `recipes/runner.py`) has one case. A case runs the step through the real runner on its fixtures, with the
stub cloud and local models, and records its quality and speed. The shipped recipes are then run end to end on the smoke
set, each scored by the metrics of its steps.

| Step (job id) | Fixtures | Truth | Quality metric |
|---|---|---|---|
| Prepare images (`prepare-the-image`) | faded, rotated, EXIF-rotated, blank pages | expected orientation and size; blank flagged | orientation and size exact; blank recall |
| Split pages (`split-pages`) | spreads in JPG, PDF and TIFF, dark and bright gutters, one rotated | cut positions | cut IoU at 0.9; split precision and recall |
| Find regions (`find-regions`) | one and two columns, marginalia, tables | regions with kinds | precision and recall at IoU 0.5, per kind |
| Find lines (`find-lines`) | every hand and script | line boxes and reading order | line IoU at 0.5; reading order exact |
| Leave out (`leave-out`) | pages with decorations and blank backs | which regions are left | precision and recall |
| Find the script (`find-the-script`) | every script | script code | accuracy |
| Read a line, read a page (`read-a-line`, `read-a-page`; Kraken, local and replayed cloud readers) | every language and hand | line text | CER on grapheme clusters after aligning each predicted line to the truth line with the greatest polygon overlap, reading order scored apart; order-based CER only for single-column pages; WER where the script has spaces |
| Import ground truth, then train and score (the ground-truth import) | a PAGE truth set marked ground truth | it counts for training and scoring (#8289) | the set's pages are trainable and scored |
| A remote reading (`read-a-page` on a remote place) | a job replayed by the stub launcher | model provenance | the reading keeps model provenance and is never `made_by_a_person` |
| Transcribe speech (`transcribe-speech`) | WAV, MP3 | the spoken text | WER |
| Review (`correct`) | a reading with seeded errors | the corrected text | CER after review against CER before |
| Check, tie text to lines (`check`, `tie-text-to-lines`) | page text with lines | line ties | tie accuracy |
| Where readers disagree (`find-where-readers-disagree`) | two readings with seeded differences | the differing spans | span F1 |
| Normalise, transliterate, translate (`translate-transliterate-normalise`) | three-sentence parallel texts | reference output | character F-score against the reference; anchors kept |
| Names (`find-names-tag-words`) | every language | typed name spans | span F1 by type (`score_names`) |
| Statements (`find-statements`) | pages with seeded statements | subject, predicate, object | triple F1 |
| Dates (`work-out-dates`) | dates in each language's words and digits | ISO dates | F1; unparsed dates must warn, never vanish |
| Extract to a table (`extract-to-a-table`) | ledgers and censuses | cells by row and column | cell F1 |
| Find documents, split into entries, describe for the catalogue (`find-documents-in-a-folder`, `split-into-entries`, `describe-for-the-catalogue`) | loose pages, a diary, short documents | document bounds, entry bounds, catalogue fields | boundary F1; field exact match |
| Make a vector, search (`make-a-vector`) | the corpus text | query to answering pages | recall@5 and recall@10 |
| Export, publish (`export`, `publish`) | a finished project | the corpus truth itself | round trip exact: text, direction, ties |

The jobs that are by hand, offered only or not built (the eleven listed in the Antigravity review of 2026-12-20) get a case
when they become runnable; the coverage guard names them as exempt, by job id, with the reason, and an exempt job that
becomes runnable fails the guard until its case exists.

## Speed: what is measured per step

| Figure | Kind | Source |
|---|---|---|
| SQL statements per page | counted | `count_statements` |
| Cloud calls and tokens in and out per page, cost per page | counted | `collect_usage` over replayed lines |
| Model loads and unloads per run | counted | the runner's step memory; must be one load per model per run |
| Disk left behind | counted | `perf_rung.disk_delta` |
| Wall time per page (p50, p95) and pages per minute | timed | the jobs' start and finish times, cold load reported apart |
| CPU time | timed | `resource.getrusage` of the engine and its children |
| Peak resident memory of the engine's process tree, and leak slope over a long run | timed | `soak_run.tree_rss_mb`, `soak_run.leak_slope_mb_per_hour` |

## The ratchet: one judge, two legs

One baseline file holds every figure, keyed by metric, step, language or slice, and for timed figures the Mac model. Its
noise bands live in the file, never in code. One judge (`perf_trial.judge_measure`, extended with a direction per metric:
lower is better for errors, time, memory and counts; higher is better for F1, recall, accuracy and pages per minute) reads
it for both legs.

- **The deterministic leg** runs on any machine, loaded or not: GitHub's ubuntu and macOS runners, a worker's Mac, the
  ladder. It judges counted figures (zero tolerance unless the file says otherwise) and quality on deterministic paths
  (replayed cloud, stubs, spaCy, the embedder, Kraken on CPU). Each metric's band is named in the baseline file, citing
  the constants that exist: `names_scorer.noise_band` for F1; for CER `compute/training-and-evaluation.md` records two (the
  bake-off's one point, the reasons A/B 0.005), and the file names which a figure uses. It is never VOID for load; timed
  figures are not judged on this leg. The deterministic leg is not the perf rung: `[check.perf]` keeps the hardware leg on
  `build_remote`, and the perf rung never comes from Actions.
- **The hardware leg** runs only on an idle Mac (load under 2, thermal nominal, as `perf_engine_run.py` checks today): one
  cold and three warm runs, judged per Mac model with the 10% noise band of `perf_trial.NOISE`; a spread wider than the band
  is INCONCLUSIVE, never FAIL; a busy Mac is VOID. Local MLX reading quality is judged here too, per Mac model, because its
  output can differ between chips.
- **Quality first.** Within a run, every quality figure is judged before any speed figure; a quality loss past its band is
  FAIL whatever the speed did, and the report puts the two side by side.
- **The same rule as the model loop.** The ratchet rule is `mql.ratchet.*`'s gate in `compute/model-quality-loop.md`;
  the report is that leaderboard's row (`mql.board.per-step-per-language`). This spec owns the public corpus and replay;
  the model loop owns experiments and hidden splits.
- **Tightening.** A better figure tightens the baseline only in a run that asks to (as `perf_ratchet.py` does with
  `FICHERO_PERF_TIGHTEN=1`); loosening is a hand edit refused by `raised_baselines` unless the commit carries a reason.

## Where it runs, the one command and the nightly report

| Tier | Where | Trigger | Budget | Cost |
|---|---|---|---|---|
| Scorer and seam unit tests | unit rung, Actions ubuntu | every batch | 60 s | free |
| Deterministic smoke, touched steps | worker's Mac | before DONE | 3 min | no tokens |
| Deterministic smoke, all steps | train's unit tier, Actions ubuntu | each train | 8 min | free |
| Mac-only deterministic | `engine-macos` | train and 06:00 schedule | 15 min | free |
| Hardware, full | iMac when idle | nightly | 90 min | no tokens |
| Hardware, named steps | Airs via `builder measure` | manual | 30 min | no tokens |
| Recording | a person | manual | until budget | capped in `harness.toml [spend]` |

The deterministic leg is not the perf rung; `[check.perf]` keeps the hardware leg on `build_remote`. The ubuntu `engine`
job's 15-minute limit holds the 8-minute smoke budget with room for its other tests.

**The bench is an engine job.** It is an engine module, `fichero_server/evaluation/` (`language_bench.py` its language
harness, #8293), started by `POST /api/evaluation/bench`, the generated CLI command and the MCP tool, with a
`python -m fichero_server.evaluation.language_bench` entry for a worker. It takes the leg (`deterministic|hardware`), the
set (`smoke|full`) and the steps (job ids, repeatable), writes one row per case to the step-outcome ledger
(`stepcontract.errors.ledger`: commit, Mac model, thermal, load, corpus hash, every figure; no second history file) and
prints one `PERF-RESULT` JSON line, last, as the perf rung reads today. `scripts/` holds no bench: it is pinned for guards,
and any script there only starts a scratch engine and calls the job. A worker runs the deterministic leg on the smoke set
for the steps it touched before DONE.

**What the app shows.** Every bench row is in the ledger, and the app reads it there, never from a second store: the
Recipes window's measure view shows each step's quality and speed per language against baseline; a model's row and its
reading card in the Models window show its bench score, the corpus version and the date (#8293).

**The nightly report** is a Markdown file kept with the nightly logs (`nightly.keep_log`) and shown on the Builder
Console: one row per step and slice, quality and speed against baseline, the figures that moved past their band first,
then the VOID and INCONCLUSIVE ones with the reason, then the coverage line (steps with a case, steps exempt). It also
carries the builder's own figures: rung reliability, minutes and dollars per landed step.

## What the person sees

- **Where it opens.** The Recipes window's measure view (per step and language) and the Models window's model row and
  reading card; the maintainer also sees the nightly report on the Builder Console.
- **Empty.** A step or model with no bench row says "Not measured" with the corpus version it would use, never a zero.
- **Loading.** While a bench job runs, the measure view shows it as running with the step it is on; the old row stays
  until the new one is written.
- **Error.** A replay miss, a failed run or a VOID timing shows its reason on the row (the key that missed, the failure
  kind, the load), never a score.
- **Acceptance.** After one bench job on the smoke set, every touched step shows a quality and a speed figure against its
  baseline in the measure view, and the model's reading card shows the same score, corpus version and date.

## Behaviours

- `testbench.corpus.manifest-and-provenance` — **[PARTIAL]** (#8272) every corpus file is listed in one manifest with its
  language, script, hand, layout, file type, licence, source and SHA-256; a file with no row, a licence outside CC0, CC BY,
  CC BY-SA, OFL, Apache-2.0, public domain or the repository's own licence for generated files, a NonCommercial,
  NoDerivatives or UNVERIFIED row, or a hash that does not match fails the corpus guard, and the existing vendored rows
  pass it. The catalogue's rows are the candidates; a set enters only when its row is VERIFIED. Built:
  `scripts/perf_corpus.json` holds two corpora with licence and hash. Not built: the matrix fields, the per-file rows, the
  catalogue link, the guard.
- `testbench.corpus.generated-is-reproducible` — **[GAP]** (#8272) two runs of the corpus generator with the same seed write
  byte-identical files and truth.
- `testbench.corpus.language-matrix` — **[GAP]** (#8272, #8125) the full set holds print and handwriting pages in Spanish,
  Latin, French, English, Portuguese, Italian, German, Arabic and Ottoman Turkish, typescript in the six modern Latin-script
  languages, every layout in at least two languages, and every file type in at least two languages.
- `testbench.corpus.truth-per-page` — **[GAP]** (#8272) every page has a PAGE file and a `truth.json`; every step's metric
  finds the truth it needs for every fixture the step's case uses.
- `testbench.cloud.every-call-kind-replays` — **[PARTIAL]** (#8272, #8263, #8267) vision, chat, structured chat and audio
  transcription calls inside a bench run are answered from the recorded book, keyed by the call kind plus the call's
  existing cache key (provider, model, prompt, content digests, `max_tokens`, `temperature`), switched on for the engine
  process by `FICHERO_LLM_REPLAY`. Built: (#8267) chat, structured chat and audio transcription are answered from the same
  book through `provider_batch.replayed_answer` (called from `llm/__init__.py`, before any egress check or client), under the key
  `<kind>|<_vision_cache_key>` (vision keeps its bare key); the book is the seam's ContextVar book or the strict book named by
  `FICHERO_BENCH_REPLAY_BOOK`. Not built: the `FICHERO_LLM_REPLAY` name and the books directory. Test:
  `fichero-server/tests/unit/llm/test_replay_every_call_kind.py`. A vision call under the strict book is answered
  (or refused with `ReplayMiss`) before the in-memory result cache (#8278), pinned by
  `fichero-server/tests/unit/llm/test_bench_cloud_replay.py::test_a_warm_result_cache_never_answers_a_call_the_book_lacks`.
- `testbench.cloud.miss-fails-loudly` — **[GAP]** (#8272) in a bench run, a call whose key has no recorded line raises a
  replay miss naming the step, the page and the key, and no request leaves the engine.
- `testbench.cloud.faults-are-cases` — **[PARTIAL]** (#8272, #8267) empty, content filter, timeout, quota and malformed answers
  are recorded lines; each model-calling step has a case per fault asserting its failure kind, its page row, no saved
  artifact and the completed pages kept. Built: (#8267) a book line fails the call as the provider does (`why` `timeout` raises
  `asyncio.TimeoutError`, `429` raises `ProviderQuotaError`; a `content_filter` finish, an empty text and a malformed JSON text
  for chat, structured chat, vision and audio), tested in `test_replay_every_call_kind.py`; not built: the case per model-calling
  step.
- `testbench.cloud.no-network` — **[GAP]** (#8272) a bench run refuses every socket connect other than the engine's own Unix
  socket.
- `testbench.cloud.recording-is-explicit-and-budgeted` — **[GAP]** (#8272) new answers are recorded only by the record
  command, started by a person with a step list and a dollar budget capped in `harness.toml [spend]`; it sends, then
  appends; it stops at the budget and writes text-only JSONL books
  with usage, finish reason, model id and date.
- `testbench.steps.every-runnable-job-has-a-case` — **[PARTIAL]** (#8272, #8267) every job the runner can run has a case scored
  by the metric in this spec's step table; a runnable job with no case, or an exempt job that became runnable, fails the
  coverage guard.
  Built (#8267): `fichero-server/tests/perf/test_recipe_job_harness_coverage.py::test_every_runnable_recipe_job_has_harness_coverage`
  fails when a job in `recipes.start.START_JOBS` is neither mapped to a per-step harness test file nor in its
  `NOT_YET_COVERED` list, or a listed job is no longer runnable. Not built: a case scored by the step table's metric, a check
  that the mapped test runs the job, and a check that `NOT_YET_COVERED` only shrinks (twelve jobs are in it).
- `testbench.steps.one-scorer-per-metric` — **[PARTIAL]** (#8272, #8125) CER and WER on grapheme clusters, span F1, triple
  F1, cell F1, recall@k and box IoU each exist once and are used by the bench, the model bake-off and training evaluation.
  Reading CER aligns each predicted line to the truth line with the greatest polygon overlap and scores reading order
  apart, so a two-column page is not misreported; order-based CER is reported only for single-column pages.
  Built: `character_error_rate` in `workflows/transcription_accuracy.py`, `score_names`. Not built: the rest, and the copies
  are not yet removed.
- `testbench.steps.recipes-end-to-end` — **[GAP]** (#8272) each shipped recipe runs end to end on the smoke set with the
  stub cloud and is scored by the metrics of its steps.
- `testbench.speed.per-step-figures` — **[PARTIAL]** (#8272, #8263) every case records SQL statements, cloud calls, tokens,
  cost, model loads, disk left, wall time, CPU time and peak tree memory. Built: the counters exist (`count_statements`,
  `collect_usage`, `soak_run.tree_rss_mb`); (#8267) `count_statements_everywhere` in `core/duckdb_session.py` counts the
  statements of every connection and thread without swapping `db.conn` (armed by `FICHERO_STEP_COUNTING=1`), and
  `perf_ratchet.step_metrics()` with `tests/perf/recipe_step_harness.py::record_steps` leave one row of SQL, cloud calls,
  tokens, CPU, peak memory and wall time per recipe step (`test_recipe_step_harness.py`,
  `test_recipe_steps_extraction_and_output.py`). Not built: cost, model loads and disk left per step, and the nightly record.
- `testbench.ratchet.quality-first` — **[GAP]** (#8272) a run whose quality falls past its band fails even when every speed
  figure improved; the report shows both.
- `testbench.ratchet.deterministic-on-any-machine` — **[GAP]** (#8272, #8263) counted figures and deterministic quality are
  judged on a loaded machine and on GitHub's runners and are never VOID for load; timed figures are not judged on this leg,
  and each metric's band is named in the baseline file.
- `testbench.ratchet.hardware-only-when-idle` — **[PARTIAL]** (#8272) timed figures are judged only on an idle Mac, per Mac
  model, cold and warm, with an INCONCLUSIVE verdict for a wide spread. Built: `perf_trial.judge_measure` and the idle and
  thermal checks of `perf_engine_run.py`. Not built: per-step figures, higher-is-better metrics, the split from the
  deterministic leg.
- `testbench.run.one-command` — **[GAP]** (#8272) one bench job runs either leg on either set, for all steps or named
  ones, writes its rows to the step-outcome ledger and prints one `PERF-RESULT` line; the perf rung and the GitHub job call
  it.
- `testbench.run.is-an-engine-job` — **[PARTIAL]** (#8272, #8293) the bench is an engine module, `fichero_server/evaluation/`
  (`language_bench.py` its language harness), started by `POST /api/evaluation/bench`, the generated CLI command and the
  MCP tool, with a `python -m` entry; a command in `scripts/` only starts a scratch engine and calls it. Built: the module
  `evaluation/language_bench.py` and its `python -m` entry; not built: the route, the generated CLI command and the MCP tool.
- `testbench.run.language-bench-guard` — **[OK]** (#8272) `scripts/check_language_bench.py` runs the language bench
  (`python -m fichero_server.evaluation.language_bench --mode fake-cloud --stand-in`) over two fixture sets under
  `fichero-server/tests/fixtures/language_bench` and fails when a set has no row, a pass (first-read, review) is missing from
  the export, or a pass scores other than the error rate its canned reading was built with. It answers the CLI in process, not
  through an engine: an engine start and each CLI call took minutes on a loaded Mac, past the guards' 60 s. Test:
  `tests/unit/evaluation/test_check_language_bench.py` (a pass dropped from the export fails it).
- `testbench.run.language-bench-nightly` — **[PARTIAL]** (#8272) `fichero-server/scripts/language_bench_nightly.sh` runs
  `--mode local` over every ground-truth set through a scratch engine and Fichero's CLI and appends one row per set to the
  history file beside the sets; a set whose error rate rose past the threshold exits 1. Not a train rung. Built: the script;
  not built: the nightly scheduler entry that calls it (harness.toml is a pinned file).
- `testbench.run.engine-benchmark-driver` — **[PARTIAL]** (#8263 folded into #8272) `fichero_server/evaluation/engine_bench.py`
  (`python -m fichero_server.evaluation.engine_bench --corpus DIR --baseline FILE --history FILE`) runs the five workloads
  (kraken, mlx, cloud-replay, entities, embed) over the 100-page corpus of `fichero-server/scripts/bench_corpus.py`, puts
  speed, SQL, memory, tokens, cost and CER, entity F1 or recall@5 in each row, appends one record to the history file (newest
  1000 kept) and prints one `PERF-RESULT` line last with `ok`, `reds` and `void`. It judges with `perf_trial`'s thermal sets and
  `compare`, the tolerances of the baseline file (`fichero-server/scripts/bench_baseline.json` is the template) and
  `{"median": x}` entries keyed `metric|workload|model`: counted figures and quality on any machine, timed figures only when
  idle and not throttled (else VOID), a first figure recorded, no model, no thermal reading or no tolerance REFUSED; the
  thermal reading is the engine's own (`throttle.thermal_state_level`). Given an engine that returns readings. Test:
  `tests/unit/evaluation/test_engine_bench.py`.
- `testbench.run.engine-benchmark-readings` — **[GAP]** (#8263 folded into #8272) the real engine returns the text, entities
  and ranked pages per page to the driver (the engine CLI has no command for it: every real run is REFUSED, never red), and the
  bench is started by `POST /api/evaluation/bench`, the generated CLI command and the MCP tool.
- `testbench.run.engine-benchmark-nightly` — **[PARTIAL]** (#8263 folded into #8272) the nightly's `bench` part runs after
  perf on the check runner: it makes the corpus in a clean clone, runs the driver once (it discards a cold run, runs 3 warm ones and judges and records each figure's median), keeps the baseline and history in `$HOME/fichero-bench` beside the clones, and journals `bench-green`, `bench-void`
  (busy: no alert), `bench-refused` (not exactly one result line, or no readings source) or `bench-red`; only a result that is red against
  the baseline sends one alert. Not built: the `[nightly]` table is off in harness.toml (a pinned file), and the one-line
  `builder measure --machine m4` profile for the Air (`measure` ships only `fichero-server/src` and reads only a `{` line, so it needs `scripts/`, the corpus, `--corpus`/`--baseline` and the `PERF-RESULT` prefix first). Test: `fichero-builder/tests/test_nightly_bench.py`.
- `testbench.app.results-are-visible` — **[GAP]** (#8272, #8293) every bench row is written to the step-outcome ledger; the
  app's Recipes window measure view shows each step's quality and speed per language against baseline, and a model's row
  and reading card in the Models window show its bench score, corpus version and date. No second store.
- `testbench.run.all-failed-is-failed` — **[GAP]** (#8290, #8294) a run whose every page failed ends failed, never done,
  on every runner (this Mac, HF Jobs CPU and GPU flavours, the cluster, through the stub launcher).
- `testbench.truth.imported-is-trainable-remote-is-not-a-persons` — **[GAP]** (#8289) an imported PAGE truth set marked
  ground truth counts for training and scoring; a reading returned by a remote job keeps model provenance and is never
  `made_by_a_person`; bench truth is never written to a library as a person's pass.
- `testbench.builder.missing-tool-is-not-run` — **[GAP]** (#8288) a rung sent to a machine with no interpreter or tool is
  `not-run` with the machine named, and retried elsewhere, never red; the nightly report carries rung reliability, minutes
  and dollars per landed step.
- `testbench.run.nightly-report` — **[GAP]** (#8272, #8263) the nightly writes one Markdown report of every step and slice
  against baseline, moved figures first, VOID and INCONCLUSIVE with their reason, and the coverage line.
- `perf.entity-writers.run-index` — **[OK]** (#8220) during a workflow run the entity and claim writers read the entity
  table and the resolution rules once, not once a mention, and no claim write reads the whole claim table; 2,000 mentions
  and 1,000 claims take under 2 s. The index lasts one run and a child run puts back its parent's; a merge, unmerge, split
  or curation change made through `entity_curation` inside a run updates it, so a merged-away entity is not matched by name
  again. Tests: `fichero-server/tests/unit/workflows/test_entity_writer_run_index_8220.py`.
- `perf.failed-reads.two-reads` — **[OK]** (#8220) `failed_reads` takes the lines of all its pages in two reads (`lines_by_page`),
  and sorting keeps a blank page set under the current rule (`material_rule` = `ink-1`) without opening its image again.
  Test: `fichero-server/tests/unit/recipes/test_sorting_and_failed_reads_scale_8220.py`.
- `perf.runner.parallel-announced-once` — **[OK]** (#8220) a parallel node is announced once, and the checkpointer's
  connection closes with the run. Test: `fichero-server/tests/unit/api/test_runner_non_dict_output.py`.
- `perf.vision.empty-retry-cap` — **[OK]** (#8218) an empty answer that stopped on its own is retried at the same output
  cap; one that ran out of room (or gave no reason) gets the raised ceiling (`empty_retry_cap`). Test:
  `fichero-server/tests/unit/workflows/test_reasoning_only_retry.py`.

## What this replaces, keeps and merges

- **#8263, the engine benchmark (seven steps):** its corpus step merges into steps 4 to 6 below and the language and
  file-type groups after them; its replay step into steps 7 and 8; its instrumentation into the per-step recorder group; its
  driver into step 11; its ratchet into step 13; its rung and GitHub leg into step 11 and the idle-leg group; its nightly
  into the idle-leg group. Its 100-page set is kept as the core of the full set. Nothing of it is built separately.
- **#8267, the per-step recipe harness (ten steps):** its fixture step becomes the file-type group; its fake cloud step
  steps 7, 8 and 10; its harness core step 11; its two coverage steps step 15 and the case groups; its wiring step steps 11
  and 12, with workload `w11` replaced by the bench job. Its four product fixes (the table step's model choice, the triple
  start plan and timeout, the setup beachball, the page splitter) are not test-system work: they stay queued under #8267 as
  their own steps, and each uses this corpus for its regression test once the file-type group lands.
- **#8125, part 0 of the recipes consolidation:** step 0.1 (language fixtures) merges into step 6 and the languages group
  for the two families this corpus carries, and stays its own step for the other three; step 0.2 (the 17 step-kind tests)
  is kept as written in `compute/correct-measure-distil.md`; step 0.3 (the ratchet and coverage table) merges into steps 13
  and 15; step 0.10 (one error rate) merges into step 1.
- **The PDF review of 2026-12-20:** its ten fixes stay their own steps; the file-type group and step 10 give them their
  generated PDFs and their content-filter fault line.
- **The model-quality loop (`compute/model-quality-loop.md`):** the ratchet rule is `mql.ratchet.*`'s gate, the report is
  `mql.board.per-step-per-language`'s row. This spec owns the public corpus and replay; that spec owns experiments and
  hidden splits. Nothing is restated in either.
- **Section F of `compute/correct-measure-distil.md`:** the per-step history file is dropped; every row goes to
  `stepcontract.errors.ledger`. Its 17 family tests and their languages test folder are unbuilt; this
  corpus carries the right-to-left and Latin families at benchmark scale and links section F for the rest.
- **The knowledge bench:** kg-bench-1 and kg-bench-2 (`knowledge/kg-all-languages.md`) exist nowhere else; they are this
  bench's names, statements and dates slices.
- **One baseline file:** `scripts/perf_baseline.json` (`"figures": {}`) folds into the bench's one baseline file.
- **Retired once their workloads are cases:** `fichero-server/scripts/bench_reading.py`, `bench_runner_kraken.py`,
  `bench_same_model_pages.py`, `bench_spacy_pipe.py` and its duplicate `scripts/spacy_pipe_bench.py`,
  `fichero-server/scripts/e2e_recipe_run.py`, `scripts/runtime_matrix.py`.
- **Kept, by hand only:** `scripts/fetch_sample_corpus.py` and `make_test_corpus_folder.py` (they hold NonCommercial
  sets); `compute_bench.py`.
- **Kept as they are:** `perf_ratchet.py` for route timings and query counts; workloads w1 to w10 for the perf sweep; the
  app-side trial of `perf_trial.py`.

## Build order

Each step is about one worker-hour, from the review's list.

#### Step 1 — Grapheme-cluster CER and WER, copies repointed (#8272)
- Behaviours: `testbench.steps.one-scorer-per-metric`
- Tests: test_one_error_rate_on_grapheme_clusters
- Depends on: none
- Size: S

CER and WER on grapheme clusters in `workflows/transcription_accuracy.py`; the copies in `training/` repointed and deleted in the same commit.

#### Step 2 — Polygon-aligned CER (#8272)
- Behaviours: `testbench.steps.one-scorer-per-metric`
- Tests: test_two_column_page_scores_by_overlap_not_order
- Depends on: 1
- Size: S

Each predicted line aligned to the truth line of greatest polygon overlap; reading order scored apart.

#### Step 3 — Cell F1, triple F1, recall@k, box IoU (#8272)
- Behaviours: `testbench.steps.one-scorer-per-metric`
- Tests: test_cell_triple_recall_iou
- Depends on: none
- Size: S

Beside `score_names`, reusing `recipes/samples.py`'s overlap helper.

#### Step 4 — Manifest rows, catalogue link, licence guard (#8272)
- Behaviours: `testbench.corpus.manifest-and-provenance`
- Tests: test_guard_refuses_nc_and_unverified, test_existing_vendored_rows_pass
- Depends on: none
- Size: S

Per-file rows and the matrix fields in the manifest; the catalogue as its candidate list; one guard.

#### Step 5 — `truth.json` schema and validator (#8272)
- Behaviours: `testbench.corpus.truth-per-page`
- Tests: test_every_page_has_truth
- Depends on: 4
- Size: S

#### Step 6 — Seeded generator, print, three languages (#8272)
- Behaviours: `testbench.corpus.generated-is-reproducible`, `testbench.corpus.language-matrix`
- Tests: test_generated_corpus_is_byte_identical
- Depends on: 5
- Size: S

Extends `scripts/perf_fixture.py`'s generator into the engine's evaluation module.

#### Step 7 — Replay for `chat` and `chat_structured` under the existing key (#8272)
- Behaviours: `testbench.cloud.every-call-kind-replays`
- Tests: test_chat_replays_and_retry_key_differs
- Depends on: none
- Size: S

#### Step 8 — Engine-level strict replay and `ReplayMiss` (#8272)
- Behaviours: `testbench.cloud.every-call-kind-replays`, `testbench.cloud.miss-fails-loudly`
- Tests: test_replay_miss_names_step_page_key
- Depends on: 7
- Size: S

`FICHERO_LLM_REPLAY` read at engine start.

#### Step 9 — Socket guard (#8272)
- Behaviours: `testbench.cloud.no-network`
- Tests: test_bench_run_refuses_outside_connect
- Depends on: none
- Size: S

#### Step 10 — Fault lines and all-failed (#8272)
- Behaviours: `testbench.cloud.faults-are-cases`, `testbench.run.all-failed-is-failed`
- Tests: test_fault_lines_replay_as_failures, test_all_failed_run_is_failed
- Depends on: 8
- Size: S

#### Step 11 — The language bench module and its route: one step, one language, ledger row (#8272)
- Behaviours: `testbench.run.is-an-engine-job`, `testbench.run.one-command`
- Tests: test_bench_job_writes_one_ledger_row
- Depends on: 1, 5, 8
- Size: S

#### Step 12 — CLI and MCP surface regenerated (#8272)
- Behaviours: `testbench.run.is-an-engine-job`
- Tests: test_bench_command_is_generated
- Depends on: 11
- Size: S

Regenerated with the project's generators, never hand-edited.

#### Step 13 — Direction per metric, quality first (#8272)
- Behaviours: `testbench.ratchet.quality-first`, `testbench.ratchet.deterministic-on-any-machine`
- Tests: test_quality_loss_fails_a_faster_run
- Depends on: 11
- Size: S

#### Step 14 — Imported-truth and remote-provenance cases (#8272)
- Behaviours: `testbench.truth.imported-is-trainable-remote-is-not-a-persons`
- Tests: test_imported_truth_is_trainable, test_remote_reading_is_not_a_persons
- Depends on: 11
- Size: S

#### Step 15 — Coverage guard with exemptions (#8272)
- Behaviours: `testbench.steps.every-runnable-job-has-a-case`
- Tests: test_every_runnable_job_has_a_case_or_exemption
- Depends on: 11
- Size: S

#### Step 16 — Builder not-run for a missing interpreter (#8272)
- Behaviours: `testbench.builder.missing-tool-is-not-run`
- Tests: test_missing_interpreter_is_not_run
- Depends on: none
- Size: S

#### Step 17 — Recipes-window measure row from the ledger (app) (#8272)
- Behaviours: `testbench.app.results-are-visible`
- Tests: test_measure_view_shows_bench_row
- Depends on: 11
- Size: S

Then, one step per case group, each in this shape when it is queued: the remaining languages and hands, the file
types, the image and reading cases, the text, extraction and output cases with the recipes end to end
(`testbench.steps.recipes-end-to-end`), the per-step recorder (`testbench.speed.per-step-figures`), the stub remote
launcher, the idle leg and the nightly report (`testbench.ratchet.hardware-only-when-idle`,
`testbench.run.nightly-report`), and the record command (`testbench.cloud.recording-is-explicit-and-budgeted`).

## Decisions

- 2026-12-21 manager (#8315): Priority lanes; no baseline yet: the first step measures how long a hand run waits behind a batch run and the target is set from it. (moved from the master plan of 2026-11-28, §0.5 (#8315), #8514)
- 2026-12-01 owner: q.51 How are the builder's tests and checks run? Answer: Slow tests run nightly; each step runs a fast tier. GitHub Actions and Xcode Cloud take checks, within the [ci] caps. Runners run flat out, limited by swap. (moved from the questions list, #8514)

## Open questions for the reviewers

1. Is about 300 pages the right full set for one idle night on the iMac, or should the full set rotate languages by night?
2. Should Kraken's reading quality be in the deterministic leg (CPU inference is stable on one platform) or the hardware
   leg (it may differ between Intel-built and Apple-built wheels)?
3. The record command's dollar budget is capped in `harness.toml [spend]`; should the books' total size be capped there or
   in the manifest?
