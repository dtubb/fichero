# Measured cards: model, script and language cards that every measured run updates — Design Spec (#8342)

> Milestone: ai-settings (the window that shows the cards is `ui/models-and-compute-window.md`; its issues are filed there)
> Manual: TBD — a "What Fichero has measured" section: the Measured here table on a model, what a script card and a
> language card say, what a gap means, and why no figure can be typed in.
> Spec: this file owns the data shape, the store, the writers and the reads of the three cards. It adds no second
> evaluation, scorer, catalogue or corpus index. `models.cards.every-measured-run-updates-the-card`,
> `models.cards.script-and-language-cards` and `models.cards.figures-are-written-by-runs` in
> `ui/models-and-compute-window.md` (section J) stay the window's lines; the `cards.*` lines below are the engine's side
> of the same three and name the data those lines show. The model card's catalogue half is `source.model.*`
> (#4948) in `source/models-chains-and-projects.md`.

> **Status: DRAFT — written 2026-12-23 from the owner's direction of 2026-12-21, for independent review before any
> build step is filed.** Tags: [OK] built and tested by name · [PARTIAL] exists, not complete · [GAP] not built.
> Paths this spec proposes are plain text, not code paths, until they exist.

## Intent

The owner, 2026-12-21: "the goal is to update cards, and make cards for scripts and languages."

Every reading Fichero measures lands on cards by itself: a test-corpus run, a closed reader against an open one, the
three-reader disagreement run, a trained model's held-out score. Nobody types a figure. A person opening a model sees a
"Measured here" table by language, script and material. A person opening a script (Ethiopic) or a language (Amharic) sees
what is known and what is missing: which readers do best, which open models exist, which corpus sets cover it, how many
checked lines are ready to train on, which models were trained, and the gaps in plain words. A page whose script has a
card says so in Source settings ("this page is Ge'ez: see the Ethiopic card").

## Prior art

- **Hugging Face model cards** (`model-index` results: task, dataset, metric, value) and **Model Cards for Model Reporting**
  (Mitchell et al.): a card states what was measured, on what, with what metric. We adopt the result row (task, dataset,
  metric, value) and add what HTR needs: script, language, material, transcription level of the truth, cost and speed.
- **ISO 639-3** (language), **ISO 15924** (script), **Unicode** blocks and bidi class: the keys and the script facts.
  The engine already holds these codes (the test corpus validates them in `set.schema.json`); the cards reuse that list.
- **HTR-United / CATMuS** describe a dataset by script, language and period; the corpus set's `set.yaml`
  (`testing/test-corpus.md`) already does, and is the source for "which sets cover it".

What exists and is reused, not rebuilt:

- A model's card file and its `evaluations` list: `training/evaluation.py` `card_path`, `record_on_card`,
  `model_evaluations`, `measured_here`. Each evaluation entry already carries `scores`, `per_page`, `speed`, `lines`,
  `pages`, `cost_usd`, `scope` (scripts, languages, hands), `leakage`, `trust`, `checked`, `measured_at`, `job_id`.
  Older entries are kept: "old figures kept as history" is already how the file works.
- The catalogue entry: `llm/local_model_facts.py` `LocalModelCatalogEntry` and the candidates route
  (`GET /api/recipes/candidates`) that serve the finder's cards.
- The test corpus: `testing/test-corpus.md` (#8327), its `set.yaml` and generated index.
- Loove coverage: `source/loove-coverage.md` (#8329) for tokenizer coverage per script.

## Data

### Measurement row (the one unit; stored, never edited)

One row per (run, model, language, script, material) the run measured. Fields:

| Field | Meaning |
|-------|---------|
| `model`, `reader` | The card's key, as `card_path` takes them (the pinned id for a cloud model). |
| `language` | ISO 639-3, or `und` when the pages are not tagged. |
| `script` | ISO 15924. |
| `material` | Print, typescript, manuscript, or a period tag from the set (`early-print`, `19c-hand`); the words the corpus `set.yaml` uses. |
| `cer`, `wer` | Under the default policy, with `definition` naming the rule (the existing `CER_DEFINITION`). |
| `lines`, `pages` | What the figures rest on. |
| `cost_per_page_usd`, `seconds_per_page` | Null when unpriced or untimed; 0 cost for a reader on this Mac. |
| `set` | The corpus set id, or the project's own pages. |
| `truth_level` | The transcription level of the truth the reader was scored against (#8336: diplomatic, normalised, and so on). |
| `measured_at`, `run` | Date and the writer's id (a `job_id`, a harness run id, or a disagreement run id). |
| `source` | `evaluation`, `corpus`, `disagreement` or `training`. |
| `leakage` | The existing warning, kept with the row. |

A measurement row is derived from an evaluation entry plus its page scopes; a run that measured nothing (`measured`
false) writes no row. A row from the disagreement run carries `truth_level: "peer-readers"` and no `cer` against a person:
its figure is the disagreement rate, and the table says so in that column's header, never in the CER column.

### Where it is stored

The model's own card file keeps `evaluations` (the full run entry, the history). The measurement rows are written in the
same lock and the same atomic replace as that entry (`record_on_card`), under a new `measurements` list on the card, so
a card is never half-updated. Script and language cards are not stored: they are computed on read from the model cards'
`measurements`, the corpus index, the Loove coverage table and the project's checked-line counts, so no second copy of a
figure exists to drift. The one stored extra is a small `cards/index` file written beside the model cards that lists, per
(language, script), the models that have a row, so a script card is not built by opening every model card. It is rebuilt
whole from the cards when it is missing or older than a card; deleting it loses nothing.

### Script card and language card (computed)

Both share one shape; a script card is keyed by ISO 15924, a language card by ISO 639-3, and each lists the other
dimension underneath it (the Ethiopic card lists its languages; the Amharic card lists its scripts).

- **Facts:** name, Unicode block(s), direction (from bidi class), code points (from the Unicode database the engine
  already ships; none added).
- **Tokenizer coverage:** the Loove coverage row (#8329) for this script or language, with its date.
- **Best readers measured here:** the readers with a measurement row for this key, ranked by CER on the newest row each,
  with the figure, the lines it rests on, the set and the date. Rows scored against a different `truth_level` are not
  ranked against each other; they are shown in separate groups.
- **Open models:** catalogue cards whose `suits` (`source.model.suits`) name the script or language and whose licence
  class is open, with whether each is measured here.
- **Corpus sets:** the sets whose `set.yaml` names it, with lines and material (#8327).
- **Checked lines for training:** the count of checked lines in the open project and in the corpus, by truth level.
- **Trained models:** models trained for it, each with its held-out score and the project it was made in.
- **Gaps:** generated from the above by fixed rules, each a short sentence and each linking to what would close it:
  `no checked lines`, `only print`, `no manuscript set`, `no reader measured`, `no open reader below 10% CER`,
  `tokenizer does not cover N% of the script`. A gap rule is code; its threshold (10%) is a named constant.

## Who writes

Only runs write. Each writer calls one function, `write_measurements(card_key, run, rows)`, which is the only code that
appends to `measurements`:

1. The evaluation job (`POST /api/evaluation/runs`): rows from its per-page results, grouped by the page's language,
   script and material (the project's `scope` already holds them).
2. The corpus harness (#8335): rows per set, using the set's `set.yaml` language, script, material and truth level.
3. The three-reader disagreement step: rows with `source: disagreement`.
4. A training job's held-out score: a row on the trained model's card with `source: training`.

No route, CLI command, MCP tool or form takes a figure; the generated reference shows no write route for a card. The
read routes are `GET /api/cards/models/{id}`, `GET /api/cards/scripts/{iso15924}`, `GET /api/cards/languages/{iso639_3}`
and a list for each; CLI and MCP are generated from them, so the three surfaces cannot disagree.

## How it is shown

- The Models window: a model's card shows the Measured here table (rows newest first, one group per language and
  script; older figures under "History"). A script card and a language card open from a model row's script chip, from
  a search for the script or language, and from the other card's links.
- Source settings: a page whose recorded script has a card shows "this page is <script>: see the <script> card".
  A page with no recorded script shows nothing.
- Wording of a figure keeps rules 2 and 4 of "How a score is shown" (`models.row.shows-what-was-measured`).

## What the person sees

- **Opener:** a model's row in the Models window opens its card; a script chip on the row opens the script card; the
  search field finds a script or language by name or ISO code; Source settings links a page to its script's card.
- **Empty:** a model with no measurement shows "Not measured yet" in place of the table; a script or language with no
  measurement shows its facts and the gap "no reader measured".
- **Loading:** a card shows its facts first and a "Reading measurements" line until the computed sections arrive.
- **Error:** if the engine cannot read a card, the card says so in words and keeps what it has; it never shows a blank table.
- **Acceptance:** after an evaluation run on Amharic pages, the Measured here table of each model compared shows a row for
  Amharic, Ethiopic, its material and set, and the Ethiopic card lists that model among its readers with the date.

## Behaviours

- `cards.measurement-row.is-the-unit` — **[GAP]** (#8342) every measured run writes one row per language, script and
  material it measured, with every field in "Measurement row"; a run that measured nothing writes none. *Test (to write):*
  test_measurement_rows_8342.py (fichero-server/tests/unit/evaluation/).
- `cards.history-is-kept` — **[GAP]** (#8342) a new run adds a row; the earlier rows stay and the card's headline figure is
  the newest row for that key. *Test (to write):* same file, `test_a_second_run_keeps_the_first_row`.
- `cards.written-with-the-evaluation` — **[GAP]** (#8342) rows and the evaluation entry are written in one locked, atomic
  replace; a crash between them leaves neither. *Test (to write):* same file.
- `cards.only-runs-write` — **[GAP]** (#8342) no route, CLI command or MCP tool accepts a figure; every row names its
  `run`. *Test (to write):* test_no_route_writes_a_card_figure_8342.py (fichero-server/tests/unit/api/), scanning the
  OpenAPI file for any write on `/api/cards`.
- `cards.corpus-and-disagreement-write` — **[GAP]** (#8342, #8335) the corpus harness and the disagreement step write rows
  through `write_measurements`; a run of each on a seeded set adds its rows. *Test (to write):*
  test_harness_writes_cards_8342.py (fichero-server/tests/unit/evaluation/).
- `cards.script-and-language-computed` — **[GAP]** (#8342) a script card and a language card are built on read from the
  model cards, corpus index, Loove coverage and checked-line counts, and carry the sections in "Script card and
  language card"; the `cards/index` file is rebuilt when missing. *Test (to write):*
  test_script_and_language_cards_8342.py (fichero-server/tests/unit/evaluation/).
- `cards.truth-levels-not-mixed` — **[GAP]** (#8342, #8336) readers measured against different truth levels are never
  ranked in one list. *Test (to write):* same file.
- `cards.gaps-are-rules` — **[GAP]** (#8342) each gap sentence comes from a named rule over the card's own data, and a
  fixture with no checked lines, only print and no open reader below 10% CER shows exactly those three. *Test (to
  write):* same file.
- `cards.one-read-for-all-surfaces` — **[GAP]** (#8342) CLI, MCP and app read the same routes; the generated reference
  lists them. *Test (to write):* the generated-tool test for the card routes, and a CLI test for the card commands.
- `cards.shown-in-models-and-source-settings` — **[GAP]** (#8342) the Models window shows the Measured here table and the
  script and language cards; Source settings names the card of a page's script. *Test (to write):*
  MeasuredCardsTests.swift (fichero/Tests/Unit/general/Views/ModelsWindow/).
- `cards.evidence-class-is-recorded` — **[GAP]** (#9353) every row states its evidence class: measured, from a scored run
  on a person-checked sample, or consensus, from the agreement of readers as `recipes/material_test.py` reports it. The
  two classes are never ranked against each other in one figure, and a consensus row keeps its history as a measured
  row does. *Tests (to write):* test_card_evidence_class.py.
- `cards.confirmed-and-cited` — **[GAP]** (#9353) a figure on a card shows whether a person confirmed the lines it was
  scored on, and the citations of the step or model it describes, taken from `bibliography/` and `citations_extract.py`.
  *Tests (to write):* test_card_confirmation_and_citations.py.

## Build order

### Stage 1 — The engine writes and reads the cards

#### Step 1.1 — Measurement rows are written with every evaluation (#8342)
- Behaviours: `cards.measurement-row.is-the-unit`, `cards.history-is-kept`, `cards.written-with-the-evaluation`
- Tests: test_measurement_rows_8342.py (fichero-server/tests/unit/evaluation/) (to write)
- Size: M

#### Step 1.2 — The corpus harness and the disagreement step write rows; no route takes a figure (#8342, #8335)
- Behaviours: `cards.corpus-and-disagreement-write`, `cards.only-runs-write`
- Tests: test_harness_writes_cards_8342.py (fichero-server/tests/unit/evaluation/) (to write), test_no_route_writes_a_card_figure_8342.py (fichero-server/tests/unit/api/) (to write)
- Depends on: 1.1
- Size: M

#### Step 1.3 — Script cards and language cards, computed on read, with their gaps (#8342)
- Behaviours: `cards.script-and-language-computed`, `cards.truth-levels-not-mixed`, `cards.gaps-are-rules`
- Tests: test_script_and_language_cards_8342.py (fichero-server/tests/unit/evaluation/) (to write)
- Depends on: 1.1
- Size: M

#### Step 1.4 — The routes, then CLI and MCP by generation (#8342)
- Behaviours: `cards.one-read-for-all-surfaces`
- Tests: the generated-tool test for the card routes, a CLI test for the card commands (to write)
- Depends on: 1.3
- Size: S

#### Step 1.5 — Evidence class on every row, confirmation and citations on a figure (#9353)
- Behaviours: `cards.evidence-class-is-recorded`, `cards.confirmed-and-cited`
- Tests: test_card_evidence_class.py, test_card_confirmation_and_citations.py (to write)
- Files: the card's row writer in the engine's evaluation package (named by its Tests line)
- Depends on: 1.1
- Size: S
- Done when: a consensus row and a measured row for the same key are both kept and never ranked together, and a figure shows its confirmation and citations.

### Stage 2 — The app shows them

#### Step 2.1 — The Measured here table, the script and language cards, the Source settings line (#8342)
- Behaviours: `cards.shown-in-models-and-source-settings`
- Tests: MeasuredCardsTests.swift (fichero/Tests/Unit/general/Views/ModelsWindow/) (to write)
- Depends on: 1.4
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the table and gap wording | MeasuredCardsTests (to write) |
| Backend (pytest) | y | rows, history, computed cards, no write route | the evaluation unit tests |
| MCP | y | tools generated from the card routes | the generated-tool test |
| CLI | y | commands generated from the card routes | `fichero-cli/tests/` |
| Click-around, iPhone, iPad, Load | n | read-only lists; no new interaction | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y | TBD (maintainer's own) |
| Contributor | this spec | y | `docs/contributor_manual/specs/compute/measured-cards.md` |
| AI / agent | MCP description | y | generated from the routes |
| Scripter | CLI help | y | generated from the routes |
| Reference | capability / endpoint reference | y | generated |

## Open questions for the reviewer

1. Is `material` a closed list or the free words of `set.yaml`? This spec uses the set's words so the corpus index and
   the cards cannot disagree; a closed list would need the corpus schema to carry it too.
2. The disagreement run's figure is a rate between readers, not an error against a person. It sits in the same table
   under its own column header; the alternative is a separate table.
3. Existing evaluation entries have no per-language rows. Rebuild rows from old entries' `scope` and `per_page` on first
   read, or start from the first new run? This spec proposes rebuilding, once, marked `source: evaluation` with the old
   entry's `job_id`.
