# Stress corpus: small public sets for every script, hand, document type and source-model case, run nightly — Design Spec (#8300)

> Milestone: Builder
> Manual: TBD — the contributor manual's testing page must explain what a cell is, how a set is added to the catalogue,
> how the fetch and the nightly run are started, and how a finding becomes a bug with a repro test
> Spec: test-and-benchmark-system.md (#8272) owns the scorers, the truth format, the stub cloud, the judge, the history
> file and the nightly report. This file owns the stress axes, the cells, the convention record, the catalogue's stress
> fields, the fetch into a scratch library, and the pass, fail and trend rules of a cell. It adds no second scorer, judge,
> manifest shape or report.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day (#8300), for review before any step is
> built.** Tags: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete · [GAP] not built. Paths of
> files this spec proposes are written as plain text, never as code paths, until they exist. Every source below is a
> candidate: a source whose status is UNVERIFIED has no confirmed address or licence, and nothing is fetched from it
> until its catalogue row is VERIFIED.

## Intent

The owner, 2026-12-20: build a stress corpus that tests everything Fichero claims to do: the source model, recipes,
readers, review steps, statements and the knowledge graph, speed and memory, so that the app is improved by using it.

What the owner observes when this is done:

1. A catalogue lists, for each case Fichero claims to handle, a small public set (3 to 5 pages at the smallest) with
   checked truth, its licence, and a record of the transcription convention its truth follows.
2. One Fichero command fetches the sets into a scratch library, never into a person's library, and one command runs every
   cell through the same actions a person or an agent uses (the CLI and MCP).
3. Every night the manager and the reviewers read one report: per cell, what was scored, what moved, what broke and what
   could not be measured. A break becomes a bug that lands through the builder with a repro test.
4. A cell's score is evidence: it is shown on the reading card (#8293) and in the app's measure views (#8298), with the
   set, the convention and the date it was measured.

Five rules every line below serves:

1. **Public only.** Every set is public, with a named licence. No private archive, no page from a person's library.
2. **Languages are data, never code paths.** A cell is a catalogue row. Adding a script, a hand or a document type adds
   rows and files; a cell that needs an `if` on a language or script name in engine code is a bug in the engine.
3. **Small before wide.** The smallest useful cell is 3 to 5 pages. A cell grows only when its band is too wide to tell a
   change from noise.
4. **A convention is recorded, never assumed.** A score against truth whose convention is not recorded is not a score.
5. **One of each**, as in the test and benchmark system: its scorers, its truth format, its judge, its history file and
   its nightly report are used as they are.

## How this differs from the test and benchmark corpus

| | Test and benchmark corpus (#8272) | Stress corpus (this file) |
|---|---|---|
| Pages | mostly generated, committed to the repository | real public pages, fetched, kept out of the repository |
| Languages | nine, three hands | every script and hand the catalogue has a public set for |
| Purpose | a ratchet: a change that reads worse or runs slower fails | a search: find what Fichero cannot do, or does wrongly |
| Runs | on every engine change and nightly, with no network | nightly; the fetch is the only step that opens a connection |
| A low score | a red when it falls past its band | a finding on the first night, a red only when it later falls |

A defect the stress corpus finds is fixed with a test that runs in the ordinary suite. Its repro page is a generated
page from the benchmark corpus's generator where the defect can be generated, else one committed public page whose
licence the benchmark corpus's guard accepts (CC0, CC BY, OFL, Apache or public domain).

## What exists (read from the code and the manual)

| Piece | Where | State |
|---|---|---|
| A catalogue of public ground-truth sets with licence, address, format and a VERIFIED or UNVERIFIED status | `docs/contributor_manual/testing/ground-truth-catalogue.yaml` and its prose twin `ground-truth-catalogue.md` (#8277) | [PARTIAL]: 38 rows; no stress fields, no pinned revision, no page list, no convention; most rows UNVERIFIED |
| 45 sets named by that catalogue as already held | named in `ground-truth-catalogue.md` ("Already covered"); the sets and their list are not in this repository | [GAP] here: their upstream addresses and licences must become catalogue rows before any is a cell |
| Readers for PAGE and ALTO truth | `read` in `fichero-server/src/fichero_server/formats/pagexml.py` and `formats/alto.py`; also `formats/tesseract_box.py`, `formats/tei.py`, `formats/hocr.py` | [OK] as importers |
| Vendored public PAGE and ALTO pages with provenance | `fichero-server/tests/unit/formats/fixtures/` and its `PROVENANCE.md` | [OK] as reader fixtures |
| Error rate under named normalisation policies | `POLICIES` and `character_error_rate` in `fichero-server/src/fichero_server/workflows/transcription_accuracy.py` | [OK]; a policy is chosen by the caller, not by a record kept with the truth |
| The evaluation job, started as an audited action from the app, the CLI and MCP; scores appended to a model's card | `fichero-server/src/fichero_server/training/evaluation.py` (`start`, `record_on_card`, `noise_band`), `fichero-server/src/fichero_server/api/routes/evaluation.py` | [PARTIAL]: reading only, on a project's own held-out pages, for this Mac's models |
| Scorers, truth format, stub cloud, judge, history file, nightly report | test-and-benchmark-system.md | [GAP] or [PARTIAL] there; this spec's steps name which of its steps they wait for |
| A fetcher of public sets into a library | none | [GAP] |

## The axes

A **cell** is one value of one axis, filled by one small public set. A set may fill several cells (a page of Hebrew in
German print fills a script cell and a combination cell); the catalogue row lists every cell it fills, and a page is
scored once per cell it is listed for.

Cell ids are `<axis>.<value>`; the axis prefixes are `script`, `mix`, `hand`, `doc` and `model`.

### Scripts and direction

Script codes are ISO 15924, as the catalogue already writes them. "Held" means the catalogue's prose twin names a set
for it among the 45 already held; its upstream row is still to be written.

| Cell | Script and direction | Candidate source | What it checks beyond reading |
|---|---|---|---|
| `script.latn` | Latin, left to right | HTR-United sets (catalogue `htr-united`, VERIFIED); vendored OCR-D pages | the reference cell every other is compared with |
| `script.grek` | Greek, polytonic | held (polytonic Greek, Greek papyri) | stacked diacritics as one grapheme cluster |
| `script.cyrl` | Cyrillic, with pre-reform letters | UNVERIFIED | letters outside the modern alphabet |
| `script.armn` | Armenian | held (Classical Armenian) | ligatures and abbreviation marks |
| `script.geor` | Georgian | UNVERIFIED | a script with no case in most hands |
| `script.hebr` | Hebrew, right to left | held (Hebrew) | pointing kept or dropped as the convention says |
| `script.arab-naskh`, `script.arab-maghrebi`, `script.arab-nastaliq` | Arabic script in three styles | held (Maghrebi Arabic; Persian, Urdu and Ottoman Turkish for nastaliq and naskh) | logical order stored; sloping baselines in nastaliq; dotting differences in maghrebi |
| `script.syrc` | Syriac | held (three sets) | three script styles under one code |
| `script.ethi` | Ge'ez (Ethiopic) | catalogue `gez-ethiopic`, UNVERIFIED | word dividers instead of spaces |
| `script.deva` and other Indic (`script.beng`, `script.newa`) | Devanagari and other northern abugidas | held (Hindi, Newa) | conjuncts and reordered vowel signs |
| `script.taml`, `script.mlym` | Tamil, Malayalam | held (Malayalam); Tamil UNVERIFIED | vowel signs before and around the consonant |
| `script.thai` | Thai | catalogue `lao-tham-thai`, UNVERIFIED | no spaces between words; WER not reported |
| `script.tibt` | Tibetan | held (layout only); text truth UNVERIFIED | syllable dots; stacked letters |
| `script.hani-vertical`, `script.jpan-vertical` | Chinese and Japanese, vertical | held (Chinese classical vertical, Japanese vertical print) | top to bottom, columns right to left; ruby text |
| `script.kore` | Korean | UNVERIFIED | syllable blocks; mixed Hangul and Han |
| `script.cans` | Canadian syllabics | held (Cree, handwritten); print in catalogue `oji-syll`, UNVERIFIED | finals and rotation-distinguished signs |
| `script.mong-vertical` | Mongolian, vertical | catalogue `mong-manchu`, UNVERIFIED | top to bottom, columns left to right |
| `script.cher` | Cherokee | held (Cherokee) | a syllabary with case |
| `script.ipa` | IPA in a Latin-script text | UNVERIFIED | letters and modifiers outside any language's alphabet |
| `script.pua-mufi` | private-use and MUFI glyphs | HTR-United medieval sets (catalogue `htr-united`), per set | private-use code points kept or mapped as the convention says, never dropped |

### Combinations

| Cell | Case | Candidate source | What it checks |
|---|---|---|---|
| `mix.arab-on-latn` | Arabic glosses on a Latin-script page | held (Aljamiado) or UNVERIFIED | two scripts and two directions in one page; script per region |
| `mix.hebr-in-german` | Hebrew words in German print | UNVERIFIED | a right-to-left run inside a left-to-right line |
| `mix.hani-with-romanisation` | Chinese with Latin romanisation | UNVERIFIED | two scripts tied to the same words |
| `mix.bidi-line` | right-to-left and left-to-right in one line | any of the three above | stored order is logical; export round trip keeps direction |
| `mix.marginalia` | main text with marginal notes | vendored PAGE pages; HTR-United | regions kept apart; reading order |
| `mix.interlinear` | interlinear translation or gloss | held (Old Irish glosses) | a line tied to the line it glosses |
| `mix.code-switch` | two languages within a sentence | UNVERIFIED | language per span; names found across the switch |

### Hands and production

| Cell | Case | Candidate source | What it checks |
|---|---|---|---|
| `hand.print-incunable`, `hand.print-early-modern`, `hand.print-modern` | print across five centuries | UNVERIFIED (historical print sets); Wikisource (catalogue `wikisource-proofread`, VERIFIED, page text only) | long s, ligatures, blackletter |
| `hand.book-hand` | manuscript book hands | HTR-United medieval sets | abbreviations: diplomatic against expanded |
| `hand.cursive-letter` | cursive letters | HTR-United | connected strokes; line finding |
| `hand.notarial` | notarial hands | HTR-United; held (medieval Spanish) | heavy abbreviation; formulae |
| `hand.shorthand` | shorthand | UNVERIFIED | a hand no reader is expected to read: the run must say "not read", not invent text |
| `hand.typewriter` | typescript | UNVERIFIED | overstrikes and corrections |
| `hand.form-filled` | printed forms filled by hand | UNVERIFIED | print and handwriting in one region; field to value |
| `hand.damaged` | faded, stained or torn pages | UNVERIFIED | gaps marked as gaps; no invented text |
| `hand.palimpsest` | palimpsest | UNVERIFIED | two layers of text on one surface, each its own reading |
| `hand.object-photo` | photographs of objects: inscriptions, labels | catalogue `runes`, `cuneiform-sign`, `linear-ab` (sign level) | text on a surface that is not a page; perspective |

### Document types

| Cell | Case | Candidate source | What it checks |
|---|---|---|---|
| `doc.letter` | letters | HTR-United | sender, recipient, date and place for the catalogue step |
| `doc.ledger` | ledgers and accounts | UNVERIFIED | cells by row and column; sums |
| `doc.register` | baptism and census registers | HTR-United (a census set, per set) | one entry per row; split into entries |
| `doc.newspaper` | newspapers in columns | catalogue `haw-mri-pap`, `cym-welsh` (page text) | column order; article bounds |
| `doc.map` | maps with labels | UNVERIFIED | short text at any angle; place names |
| `doc.deed` | legal deeds | HTR-United | parties, dates, places as statements |
| `doc.diary` | diaries | UNVERIFIED | entry bounds by date |
| `doc.field-notebook` | field notebooks | UNVERIFIED | sketches left out; mixed layout |
| `doc.poster` | posters | UNVERIFIED | large display type; few lines |
| `doc.audio-interview` | recorded interviews | UNVERIFIED (public-domain or CC0 speech with transcripts) | WER; speaker turns |
| `doc.pdf-text-layer`, `doc.pdf-no-text-layer`, `doc.pdf-mixed` | born-digital PDFs | generated, and public-domain documents | the text layer is used where it exists and only there |
| `doc.huge-scan` | scans over 100 megapixels | UNVERIFIED (a public map or newspaper sheet) | memory ceiling; tiling; time |
| `doc.rotated-skewed` | rotated and skewed pages | any cell's pages, turned by the fetch with a seed | orientation found; truth boxes turned with the page |

### Source-model stress

These cells score no reader. Each drives a sequence of audited actions on pages taken from the cells above and checks
what the library then holds.

| Cell | Sequence | What it checks |
|---|---|---|
| `model.many-readings` | one page read by three readers, each reviewed, one review superseded | every reading and review is kept and tied to its maker; the current one is the one the page shows; none is lost by the next |
| `model.many-segmenters` | regions and lines from two segmenters on one page, a reading on each | a reading stays tied to the lines it was made on; export picks one set of lines and says which |
| `model.conventions` | one page with diplomatic, expanded and normalised text | each text carries its convention; a score compares like with like or is refused |
| `model.language-per-region` | a page with two scripts and three languages | language and script are per region and per line, and survive export and import |
| `model.entities-across-scripts` | one person, one place and one date written in two scripts across pages | statements point at the spans in each script; the knowledge graph joins them only where the truth says they are the same |

## The convention record

Every set has one convention record, kept in its catalogue row and copied into each fetched page's `truth.json` (the
truth format of the test and benchmark system). The fields:

| Field | Values |
|---|---|
| `level` | `diplomatic` (what is on the page), `expanded` (abbreviations resolved), `normalised` (spelling regularised) |
| `abbreviations` | `kept`, `expanded-marked` (the supplied letters are marked), `expanded-silent` |
| `unicode_form` | `NFC`, `NFD` or `as-published` |
| `private_use` | `kept` (with the named standard, for example MUFI), `mapped` (to what), `none` |
| `line_breaks` | `kept`, `joined`; and whether a word broken across lines is rejoined |
| `deletions_additions` | how struck-through and inserted text is written, or `not-recorded` |
| `illegible` | the mark used for an unreadable stretch, or `not-recorded` |
| `case_punctuation` | `as-written` or `modernised` |
| `order` | `logical` or `visual`, for right-to-left and mixed lines |
| `truth_level` | `lines-with-boxes`, `lines`, `page-text`, `signs-only` |
| `source` | where the set's own guidelines are published, or `inferred` with the pages the record was inferred from |

How it is used:

- The record chooses the normalisation policy a cell is judged under: one of the names in `POLICIES`. The other
  policies are reported beside it and never judged.
- A reader's output is compared at the truth's `level`. A reading that declares a different level from the truth is
  scored only when the engine can bring one to the other (expanded to diplomatic is not possible; it is reported as
  "not comparable"), never silently.
- `truth_level` decides which metrics a cell has: `page-text` gives CER and WER on the page and no line or region
  score; `signs-only` gives sign accuracy and no CER.
- A set with no record fails the catalogue guard.

## The catalogue: stress fields

`ground-truth-catalogue.yaml` is extended; no second catalogue is started. Each entry that fills a cell gains a
`stress` block, and the prose twin gains the same columns:

| Field | Meaning |
|---|---|
| `cells` | the cell ids the set fills |
| `pin` | the upstream revision fetched: a commit, a DOI version or a dated record id |
| `pages` | the 3 to 5 (or more) upstream page ids chosen, in a fixed order |
| `files` | per chosen page, the relative address under the pin and its SHA-256 |
| `licence_id` | the licence as an SPDX id, or `public-domain` |
| `convention` | the convention record |
| `language`, `script`, `direction`, `hand`, `doc_type` | the page's values on each axis, as data |
| `max_mb` | the most the fetch may download for this set |

An index row (HTR-United, Zenodo, Hugging Face) fills no cell: a set found through it gets its own row.

## The fetch

A fetcher inside Fichero, in a proposed engine package fichero-server/src/fichero_server/evaluation (not under
`scripts/`), started from the CLI and as an audited action:

- reads the catalogue, takes the rows asked for (by cell, by axis or all) and refuses a row whose status is not
  VERIFIED, whose licence is not on the allowed list, or that has no pin, page list or convention;
- downloads only the files the row lists, into a cache keyed by SHA-256, stops at `max_mb`, and fails on a hash that
  does not match (an upstream that changed under its pin is a finding about the row, reported, never papered over);
- converts the upstream truth with the engine's own importers (`formats/pagexml.py`, `formats/alto.py`,
  `formats/tesseract_box.py`, `formats/tei.py`) into the truth format, and writes the convention record beside it;
- imports the pages into a **scratch library** it creates for the purpose, through the same import action a person
  uses, with the provenance of each page (set, pin, licence, hash) on the page; it never opens or writes a person's
  library, and the scratch library is deleted and rebuilt from the cache by one command;
- commits nothing. The repository holds the catalogue rows; the pages stay in the cache and the scratch library.

Licences allowed for a fetched set: CC0, CC BY, CC BY-SA, public domain and the open government licences the
catalogue names, because nothing is redistributed. Whether a non-commercial licence may be fetched is open question 1;
until it is answered such a row is refused.

## The run

One run command, in the same package, drives every cell through Fichero's CLI and MCP surface, so the run uses the
actions a person and an agent use:

1. For each cell, the steps its truth supports are run on its pages in the scratch library: the image and reading steps
   for script, combination and hand cells; the extraction, catalogue, statements and export steps for document-type
   cells; the action sequence for a source-model cell.
2. Each step is scored by the one scorer for its metric (test-and-benchmark-system.md, step table), under the cell's
   convention.
3. Counted and timed figures are recorded per cell by the per-step recorder of that spec: SQL statements, model loads,
   wall time per page, peak memory of the engine's process tree.
4. No tokens by default: local readers and the strict replay seam. A cell that needs a cloud reader is scored only
   where a recorded book holds its answers; otherwise it is NOT MEASURED with the reason "no recording". Recording is
   the budgeted record command of that spec, started by a person.
5. After the fetch, the run is under that spec's socket guard.

The run is a part of the nightly run (`fichero-builder/fichero_builder/nightly.py`), on the idle iMac for timed
figures; its counted and quality figures are valid on any machine.

## What each cell checks, and its verdicts

Every cell checks two things: **invariants**, which hold whatever the quality, and **scores**.

Invariants (any one broken is BROKEN, on the first night as on any other):

- no step crashes, hangs past its time limit or leaves a job that never ends;
- every page fetched is a page in the library with its provenance, and none is lost or duplicated by a step;
- a reading is saved with its reader, its lines and its convention; a failed read is recorded as failed, with no text;
- text is stored in logical order with its direction, script and language; export then import gives the same text,
  direction and ties;
- code points outside the Basic Multilingual Plane and private-use code points survive every step unchanged;
- peak memory stays under the ceiling the cell's row sets, and a huge page does not load whole where tiling is claimed;
- no engine code path is chosen by a language or script name that is not read from data (checked by the guard of
  step 1.6, not by the run).

Verdicts per cell and metric:

| Verdict | When |
|---|---|
| BROKEN | an invariant failed |
| FINDING | first accepted measurement of the cell, or a score under the floor its row sets; reported, not a red |
| STEADY | within the band of the last accepted figure |
| BETTER / WORSE | past the band in either direction, judged by the one judge with the metric's direction |
| NOT MEASURED | no recording, no local model for the script, a truth level that gives no such metric, or a busy Mac for a timed figure; always with its reason |
| NOT COMPARABLE | the reading's convention cannot be brought to the truth's |

Bands: a cell of 3 to 5 pages has a wide band. Each cell's band is the spread of its first five nights for readers
that are not deterministic, and zero for counted figures and deterministic readers, never under the 0.005 CER the test
and benchmark system sets. A cell whose band is wider than a tenth of its score is listed as "too small to judge" and
is the next to grow.

## Trend rules

- The history file of the test and benchmark system holds one row per cell, metric, reader and night.
- A cell's trend is read over its last seven measured nights: **improving** (the last accepted figure is BETTER than
  the one seven nights before), **steady**, or **worsening**.
- One WORSE night is reported. Two WORSE nights in a row on the same commit range file a regression bug naming the
  cell, the metric and the first night. A BROKEN night files a bug at once.
- NOT MEASURED for three nights in a row files a bug against the corpus or the harness, not the engine.
- A baseline tightens only in a run that asks to, and is never loosened without a reason in the commit, as that
  spec's ratchet says.
- A bug found here is closed by a change that lands through the builder with a repro test (section "How this
  differs"); the night after it lands, the cell must be STEADY or BETTER, or the bug reopens.

## How a cell enters the cards

Each accepted measurement is one evidence row: the reader or model, the step, the cell, its script, language, hand and
document type, the convention, the metric with its definition and policy, the value and band, the number of pages, the
set with its pin and licence, the engine commit, the machine and the date.

- For a reader, the row is appended to the model's card by the evaluation job's own `record_on_card`; there is no
  second card store.
- The reading card of #8293 and the measure views of #8298 read these rows. This spec fixes the row; those issues own
  where and how it is shown.
- A row is evidence for its cell only: "reads maghrebi Arabic at this error rate on these five public pages under this
  convention", never a claim about a language as a whole. The card says the page count.

## What the person sees

The nightly report opens in the app from the measure views of #8298 (a window listing cells by axis), and the same
Markdown report is shown on the Builder Console, as the nightly report of the test and benchmark system is.

- **Rows.** One row per cell: its verdict, its score beside the last accepted one, its trend, the set and its licence.
  BROKEN and WORSE rows come first, then FINDING, then NOT MEASURED with the reason.
- **Empty.** Before any night has run: "No stress run yet", with the command that fetches and the command that runs.
- **Loading.** While a run is in progress the window shows the cells done out of the cells planned and the cell being
  run, from the job's progress; earlier results stay readable.
- **Error.** A run that failed as a whole (the fetch refused, the scratch library could not be made) shows the reason
  and the last complete night; a cell that failed is a BROKEN row, never a missing one.
- **Acceptance.** With a scratch library fetched for three cells and one night run, the window lists three rows with a
  verdict each; a cell made to fail an invariant shows BROKEN first; with no run it shows the empty state.

## Behaviours

- `stress.catalogue.stress-fields` — **[OK]** (#8300) every catalogue entry that fills a cell carries its cells, a pin,
  the chosen page ids with a SHA-256 each, a licence id, the axis values as data, a size cap and a convention record;
  the YAML and its prose twin agree; an entry lacking one of these fails the catalogue guard. Tests: `tests/unit/evaluation/test_check_stress_catalogue.py` (test_stress_rows_carry_pin_pages_hashes_and_convention, test_yaml_and_prose_twin_agree).
- `stress.catalogue.public-and-licensed` — **[OK]** (#8300) a cell is filled only by a row whose status is VERIFIED
  and whose licence is on the allowed list; a row naming a private archive or a person's library fails the guard. Test: `tests/unit/evaluation/test_check_stress_catalogue.py` (test_unverified_or_unlicensed_row_fills_no_cell).
- `stress.catalogue.every-cell-has-a-set-or-a-reason` — **[GAP]** (#8300) every cell id in this spec's axis tables is
  either filled by a VERIFIED row of at least three pages or listed as unfilled with the reason; the report counts both.
- `stress.catalogue.axes-filled` — **[GAP]** (#8300) every cell of the script, combination, hand and document-type
  tables for which a VERIFIED public set was found is filled, and each cell left unfilled names what was searched.
- `stress.convention.recorded-per-set` — **[PARTIAL]** (#8300) a set's convention record names its level, abbreviations,
  Unicode form, private-use handling, line breaks, deletions and additions, illegible mark, case and punctuation,
  order, truth level and source, and is copied into each fetched page's truth. Built: the record's fields are required and checked by the guard. Built: the copy into each fetched page's `<page>.truth.json` (`fichero-server/tests/unit/evaluation/test_stress_corpus.py`).
- `stress.convention.chooses-the-policy` — **[PARTIAL]** (#8300) a cell is judged under the one normalisation policy
  its convention names, and a reading whose convention cannot be brought to the truth's is NOT COMPARABLE, never
  scored. Built: the named policies (`POLICIES` in `workflows/transcription_accuracy.py`). Not built: the choice from
  a record, the refusal.
- `stress.fetch.into-a-scratch-library` — **[PARTIAL]** (#8300) the fetch command downloads only the files a row lists,
  checks each hash, stops at the row's size cap, converts the truth with the engine's importers and imports the pages
  into a scratch library with their provenance; it writes to no other library and commits nothing. Built: `evaluation/stress_corpus.py` and `fichero evaluation stress-fetch`, tested in `fichero-server/tests/unit/evaluation/test_stress_corpus.py`.
- `stress.fetch.refuses-loudly` — **[PARTIAL]** (#8300) an UNVERIFIED row, a licence off the list, a missing pin or
  convention, or a hash that does not match stops that row's fetch with the row and the reason; the other rows go on. Built: `judge_entry` and the hash and size checks in `evaluation/stress_corpus.py`, tested in `fichero-server/tests/unit/evaluation/test_stress_corpus.py`. Built: `download` calls `check_egress` before it opens a connection, so local-only mode or places without the cloud refuse the row in words (test_fetch_passes_the_egress_gate_before_any_connection).
- `stress.run.cells-through-the-audited-actions` — **[GAP]** (#8300) the run command runs each cell's steps through the
  CLI and MCP actions, scores them with the one scorer per metric and records counted and timed figures per cell.
- `stress.run.no-tokens-by-default` — **[GAP]** (#8300) a stress run makes no cloud call that is not replayed; a cell
  with no recording and no local reader is NOT MEASURED with its reason.
- `stress.cells.invariants` — **[GAP]** (#8300) a crash, a hang, a lost or duplicated page, a reading saved without its
  reader, lines or convention, text whose direction or code points change in an export and import round trip, or
  memory over the cell's ceiling gives BROKEN for the cell.
- `stress.cells.source-model-sequences` — **[GAP]** (#8300) the five source-model cells run their action sequences and
  check that every reading and review is kept and tied to its maker and its lines, that each text carries its
  convention, that language and script are per region, and that statements across scripts point at their spans.
- `stress.cells.languages-are-data` — **[GAP]** (#8300) adding a cell changes the catalogue and no engine code; a guard
  fails on an engine branch that compares against a language or script name outside the data files.
- `stress.judge.verdicts-and-bands` — **[GAP]** (#8300) each cell and metric gets one of BROKEN, FINDING, STEADY,
  BETTER, WORSE, NOT MEASURED or NOT COMPARABLE from the one judge; a first measurement is a FINDING, never a red.
- `stress.trend.rules` — **[GAP]** (#8300) a trend is read over seven measured nights; two WORSE nights in a row or one
  BROKEN night name a bug to file, and three NOT MEASURED nights name one against the corpus.
- `stress.cards.evidence-row` — **[PARTIAL]** (#8300, #8293) each accepted measurement is one evidence row with its
  cell, convention, metric, value, band, page count, set, pin, licence, commit and date, appended to the model's card.
  Built: `record_on_card` in `training/evaluation.py` appends an evaluation to a card. Not built: the row's fields.
- `stress.report.nightly-in-the-app` — **[GAP]** (#8300, #8298) the nightly report lists every cell with its verdict,
  score, trend, set and licence, BROKEN and WORSE first, and is shown in the app and on the Builder Console, with
  the empty, loading and error states of "What the person sees".
- `stress.bugs.land-with-a-repro` — **[GAP]** (#8300) a bug filed from a stress run is closed only by a change that
  carries a test failing before it, on a generated or committed open-licence page; the next night's cell is STEADY
  or BETTER, or the bug reopens.

## Build order

Steps of test-and-benchmark-system.md are cited as "bench step N".

### Stage 1 — The catalogue, the fetch, the run and the report

#### Step 1.1 — The catalogue's stress fields, the convention record and the guard (#8300)
- Behaviours: `stress.catalogue.stress-fields`, `stress.catalogue.public-and-licensed`, `stress.convention.recorded-per-set`
- Tests: test_stress_rows_carry_pin_pages_hashes_and_convention, test_unverified_or_unlicensed_row_fills_no_cell, test_yaml_and_prose_twin_agree
- Size: M

Depends on no other step. Extend the YAML and its twin; one guard. No row is filled yet.

#### Step 1.2 — The first three cells, verified (#8300)
- Behaviours: `stress.catalogue.every-cell-has-a-set-or-a-reason`
- Tests: test_every_cell_is_filled_or_listed_unfilled, test_first_cells_have_three_pages
- Depends on: 1.1
- Size: S

`script.latn`, one right-to-left script cell and `mix.marginalia`, each 3 to 5 pages from a VERIFIED row, with the
address and licence confirmed by a person or a reviewer with network access; every other cell listed as unfilled.

#### Step 1.3 — The fetch into a scratch library (#8300)
- Behaviours: `stress.fetch.into-a-scratch-library`, `stress.fetch.refuses-loudly`
- Tests: test_fetch_downloads_only_listed_files_and_checks_hashes, test_fetch_refuses_unverified_row_and_goes_on, test_fetch_writes_only_the_scratch_library
- Depends on: 1.1
- Size: M

Waits for bench step 2 (the truth format). Tested against a local file server, with no outside connection.

#### Step 1.4 — The run, the invariants and the convention's policy (#8300)
- Behaviours: `stress.run.cells-through-the-audited-actions`, `stress.run.no-tokens-by-default`, `stress.cells.invariants`, `stress.convention.chooses-the-policy`
- Tests: test_run_scores_a_cell_through_the_actions, test_cell_without_recording_is_not_measured, test_broken_invariant_gives_broken, test_expanded_reading_against_diplomatic_truth_is_not_comparable
- Depends on: 1.3
- Size: M

Waits for bench steps 1, 6 and 9 (the scorers, the strict seam, the per-step recorder).

#### Step 1.5 — Verdicts, bands, trends and the evidence row (#8300)
- Behaviours: `stress.judge.verdicts-and-bands`, `stress.trend.rules`, `stress.cards.evidence-row`
- Tests: test_first_measurement_is_a_finding, test_two_worse_nights_name_a_bug, test_three_unmeasured_nights_name_a_corpus_bug, test_evidence_row_on_the_card
- Depends on: 1.4
- Size: M

Waits for bench step 12 (the judge with a direction per metric).

#### Step 1.6 — The source-model cells and the languages-are-data guard (#8300)
- Behaviours: `stress.cells.source-model-sequences`, `stress.cells.languages-are-data`
- Tests: test_many_readings_and_reviews_are_kept, test_reading_stays_on_its_segmenter_lines, test_language_per_region_round_trip, test_no_engine_branch_on_a_language_name
- Depends on: 1.4
- Size: M

#### Step 1.7 — The nightly part, the report in the app and the bug loop (#8300)
- Behaviours: `stress.report.nightly-in-the-app`, `stress.bugs.land-with-a-repro`
- Tests: test_nightly_stress_part_writes_the_report, test_report_orders_broken_and_worse_first, test_stress_report_window_states
- Depends on: 1.5
- Size: M

Waits for bench step 14 (the nightly report) and for the measure views of #8298.

#### Step 1.8 — Filling the cells, an axis at a time (#8300)
- Behaviours: `stress.catalogue.axes-filled`
- Tests: test_unfilled_cells_name_what_was_searched
- Depends on: 1.2, 1.4
- Size: M

Rows only, one batch per axis, each row verified before it lands: scripts first, then combinations, hands, document
types. A batch that needs engine code is a finding, filed as a bug, never patched in the batch.

## Open questions for the owner and the reviewers

1. May a set under a non-commercial licence be fetched for measurement when nothing is redistributed, or are such sets
   refused as the benchmark corpus refuses them?
2. The 45 sets the catalogue names as already held are outside this repository. Are their upstream addresses and
   licences to be written into the catalogue as they are, or is each re-verified first?
3. Should the nightly stress run spend a token budget on cloud readers for cells no local reader covers, or stay at
   replay only until the owner sets a budget?
4. Does the stress report get its own window, or is it a view inside the measure views of #8298?
5. Where no public set exists for a cell (shorthand, palimpsest), is a generated page accepted, or does the cell stay
   listed as unfilled?
