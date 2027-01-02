# Readers — which exist, which one a script gets, and how they are measured — Design Spec (#6752)

> Milestone: readers-measured (the 2026-11-20 review's fixes, #6817-#6826 and #6865, in this spec's Build order); the catalogue and the measured defaults, #6752, sit in `recipes-run`; the bake-off's lines also sit in `recipe-designer` and `remote-compute`
> Manual: TBD — a "Which reader reads my pages" section: the kinds of reader, the reader a script starts with and why,
> what the bake-off measures (error, time, memory) and what "as good as the best, and cheapest" means on a Mac.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-20** (a review of the readers end to end; the owner approves).
> Facts read from `origin/integration` 6192c54e5e, file and function, and RUN: the unit tests named below, and the
> engine's own calls on ground-truth pages on an M4 with 24 GB (section "Measured"). A COMPANION of
> `source/models-chains-and-projects.md` (the cards, the rules' order, the bake-off's screens), `compute/training-and-evaluation.md`
> (the one scorer, the policies, the table's order: `training.eval.*`, `training.ab.*`), `ai/local-runtimes.md` (the runtimes),
> `source/ground-truth.md` (what counts as truth) and `source/segments-and-geometry.md` (reading order). This file owns
> THREE things: the list of reader kinds and what each can be asked; the reader a script starts with, from measurement;
> and what a comparison of readers must measure beside the error rate (time, memory, the whole page).
> Added 2026-12-13 (owner): a fourth, the rule that the readers offered follow the languages and scripts the person
> chose, with no case written for one language or script ("The readers offered follow the languages and scripts chosen").
> The comparison's one flow, its measures and why it does not work today are `compute/training-and-evaluation.md`'s ("The
> bake-off, end to end", "Evaluation: one scorer"); this file's Build order holds the steps that repair it (Stage 0),
> because this milestone is where tier 4 of the retired build order builds the readers. Recipe, Step and Tool are the words of
> `source/processing-model.md`.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and
> contradicting the line. Every non-[OK] line cites an issue; "→ #N" names the issue filed for the line.

## Intent (the design)

A person with pages in any script gets, with no choice to make, the reader that was MEASURED best for that script and
material, on a Mac that can hold it; a comparison on their own corrected pages can replace it, and that comparison
measures the same three things for every kind of reader: how wrong it is (CER and WER under a named policy), how long
a page takes, and how much memory it needs. When two readers are as good as each other (inside the project's noise
band), the cheaper one wins, and on a Mac "cheaper" means faster and smaller, not only dollars. The number a person
is shown is the number they will live with: the error of the transcript of a page (lines found by the line finder,
read, and put in order), not only of lines already drawn.

## Prior art

- **Kraken's model repository (HTRMoPo on Zenodo)** and **HTR-United**: readers and ground truth carry script, licence
  and a card; we adopt the DOI as the pin and the card's script list as a filter, and add what they lack: a measurement
  per script on pages the model did not train on.
- **eScriptorium, Transkribus**: a model is chosen from a list by the person; a "CER on validation" is the model's
  own. We keep the person's choice and add a default by measurement.
- **CATMuS guidelines**: a reader trained to a transcription convention is scored against text in that convention
  (`training.eval.policies-named`, the `catmus-as-written` policy).
- **OCR-D and the ICDAR reading-order evaluations**: recognition error on given lines and error of the page text are
  two measures; a page's order is scored apart from its lines. We adopt both measures (section "The whole page").
- **LM Studio / mlx-vlm**: a model's fit is weights plus context against the machine's memory
  (`ai.where.one-memory-number`); we adopt the estimate and replace it with the measured peak once a model has run.

## What exists today (read and run 2026-11-20)

| Kind | Runs through | Is asked | In the read step | Scored by the bake-off |
|---|---|---|---|---|
| Kraken recognition, LSTM (`.mlmodel`: CATMuS, McCATMuS, any repository reader) | `llm/kraken_runtime.py` `read_given_lines`, `recognize_to_geometry` | a line on its baseline and outline | yes | yes (`training/evaluation.py` `read_with_kraken`) |
| PP-OCRv6 (tiny, small, medium), through Kraken (`.safetensors`) | the same | the same | yes | yes |
| Apple Vision | `workflows/tools/vision_base.py` `apple_vision_ocr` | each line's picture, or a page | yes | yes, a line at a time (`read_with_vision`, provider `apple`) |
| A vision-language model on this Mac (MLX, `mlx-vlm`) | `llm/line_reader.py` `read_lines`, the in-process MLX server | line pictures cut by `llm/line_cut.py` `crop_line`, 1 to 40 a request | yes | yes, asked by line, by region and by page (`requests_for`) |
| A cloud vision-language model | the same reader, a remote provider | the same | yes, where pages may leave | yes, where pages may leave |
| TrOCR (Hugging Face, safetensors only) | `llm/trocr_runtime.py` `read_lines` | a line's bounding box plus 6 px, 8 lines a batch | yes (`tests/unit/recipes/test_trocr_runs_here_5981.py`) | yes since #6821, as its own kind (`recipes/bakeoff.py:76` `_reader_of`, `training/evaluation.py:411` `read_with_trocr`); was no on 2026-11-20 |
| A Kraken reader on Hugging Face, a reader Fichero trained | Kraken, as above | a line | yes | yes since #6821, as Kraken readers; was no on 2026-11-20 |
| A page-level OCR model (GLM-OCR, DeepSeek-OCR and the like) | not built | the whole page picture | no | no |
| Tesseract | not bundled (`recipes/seed/cards.yaml`, `runs_here: false`) | a line | no | named, not scored |
| PyLaia (Hugging Face) | not built: found and listed as unable to run (`recipes/discovery.py:1268` `PYLAIA_WHY`) | would be: a line's picture | no | no |
| A reader off this Mac (Hugging Face Jobs; a cluster, once a run reaches one) | `remote_read/runner.py:208`: a Kraken reader or a vision model, nothing else (`remote_read/package.py:177`) | the PAGE: the job finds its own lines (`remote_read/runner.py:116`, `remote_read/runner.py:137`) | yes on Hugging Face Jobs (`recipes/runner.py:918`) | no: the comparison reads on this Mac or at a provider only |

- **The catalogue** is `recipes/seed/cards.yaml`: three Kraken readers (McCATMuS, CATMuS Medieval, PP-OCRv6 medium),
  Apple Vision, one small historical vision model for medieval Latin, and two general MLX vision models. Kraken's
  repository and the Hub are searched live by the finder (`recipes/discovery.py`) when the Mac is online.
- **The rules** choose by fit, in a fixed order (`recipes/assemble.py` `_rank_key`): a measurement on the project's own
  pages, then period, material, a reader made for the script, languages, the card's PUBLISHED error rate, then
  installed, local, cheaper, faster, smaller.
- **The bake-off** (`recipes/bakeoff.py`, `training/evaluation.py`) reads the checked lines of the sample pages on
  their OWN geometry with at most two readers of each kind (Kraken, Apple Vision, MLX, cloud), scores each page by
  the one scorer under every policy, records CER, WER and the seconds spent, and ranks in one-point bands.
- **Batching.** The Kraken reader sends one line at a time (`kraken_runtime.reader_batch_size`, `source.read.batch-of-one`);
  the person can set 1 to 64 in Models and Compute (`llm/model_run_settings.py`). TrOCR's batch is a fixed 8
  (`workflows/tools/economy_htr.py` `trocr_transcribe_lines`).
- **The line finder's measured defaults per script** exist as a table with a test and no caller
  (`llm/kraken_script_defaults.py`, `tests/unit/llm/test_kraken_script_defaults_6752.py`).

### Read again 2027-01-02 (origin/integration f977a53340), for the line readers and their fine-tuning (#9668)

- **How a kind is picked is written six times.** The read step asks whether the reader's id is a TrOCR id and else
  calls Kraken (`workflows/tools/vision_base.py:4872`). The comparison has its own three-way choice
  (`training/evaluation.py:1011`) and its own "is it on this Mac" (`training/evaluation.py:190`). The bake-off maps a
  pin to a kind (`recipes/bakeoff.py:76`), the places list maps a card to a kind (`recipes/where_it_runs.py:28`), a
  TrOCR id is answered from inside Kraken's own lookup (`llm/kraken_runtime.py:414`), and the remote runner has its
  own table (`remote_read/runner.py:208`). A new kind is a new branch in each.
- **A reader off this Mac reads pages, not lines.** The package carries page images and no lines
  (`remote_read/package.py:165`). The job finds the lines itself and its text lands as a new pass of new lines. So a
  remote reader cannot be scored on the lines a person checked.
- **No reader decodes with a language model.** Kraken's and TrOCR's own decoding is used as it comes; nothing builds
  or loads an n-gram model.
- **Fine-tuning a line reader** is Kraken's trainer only, PP-OCRv6 bases included: on Hugging Face Jobs
  (`training/hf_kraken_train.py`, `training/job.py`), on this Mac (`training/local.py`), and on a cluster in tests
  only (`compute/hpc-runner-acenet.md`, Stage 0). The two places build `ketos`' arguments apart
  (`training/hf_kraken_train.py:54`, `training/local.py:226`). A reader trained on this Mac is not scored on its
  held-out pages when it lands; one trained on Hugging Face Jobs is (`training/job.py:419`).
- **A step's `thinking_mode` never reaches the provider** (#9665; the line is in "The kinds of reader").

## Measured (2026-11-20, an M4 with 24 GB; the engine's own calls)

Method. Ten scripts from the test corpus, three pages each (one for the notarial hand), at most 40 ground-truth
lines a page for line readers. Each reader in a fresh process, peak memory from the process's own high-water mark,
time is the reading call (the first page includes loading the model). CER is the engine's `score_page` under the
default policy (`layout-insensitive`), WER its `word_errors`. "On given lines" is what the bake-off measures (the
ground truth's line shapes); "whole page" is what a run produces (`recognize_to_geometry`: bundled line finder at
1800, reader, the engine's reading order) scored against the page's whole text. Kraken at the engine's defaults
(batch 1, CPU). Earlier and wider: the 37-set evaluation of 2026-11-19 behind #6752.

### On given lines (CER %, seconds a line, peak GB)

| Script and material | PP-OCRv6 medium | PP-OCRv6 small | The specialist | Apple Vision (line pictures) |
|---|---|---|---|---|
| Old French, Gothic bookhand | 4.6 · 0.15 · 1.6 | 5.9 · 0.07 · 1.3 | CATMuS Medieval 4.2 · 0.06 · 2.7; CREMMA 4.3 · 0.06 · 1.4 | 58 |
| Medieval Spanish bookhand | **3.0** · 0.12 · 1.3 | 5.7 · 0.06 · 1.0 | CATMuS Medieval 7.5 · 0.05 · 2.3 | 65 |
| Spanish early-modern notarial hand | 64 · 0.38 · 2.1 | 49 · 0.19 · 1.6 | McCATMuS 86 · 0.17 · 5.7; CATMuS 76 · 5.7; Tridis (documentary cursive) 72 · 0.24 · **10.7** | 76 |
| French 19th-century register, a printed form filled by hand | 25 (7 without case and punctuation) · 0.09 · 2.0 | 23 · 0.05 · 1.6 | LECTAUREP **2.0** · 0.07 · 3.6; McCATMuS 2.9 · 0.07 · 3.6 | 24 |
| German Fraktur newspaper | **1.6** · 0.18 · 1.4 | 3.0 · 0.08 · 1.1 | german_print 6.6 · 0.07 · 3.5; McCATMuS 24 · 3.5 | 33 |
| Arabic, Maghrebi manuscript | **9.6** · 0.15 · 1.2 | 19 · 0.10 · 0.9 | the printed Arabic-script reader 62 · 0.13 · 1.8 | refused: no Arabic on this Mac |
| Urdu, nastaliq print | **6.3** · 0.16 · 1.5 | 13 · 0.10 · 1.2 | the printed-Urdu reader 24 · 0.17 · 3.2 | refused |
| Syriac, estrangela manuscript | **12.7** · 0.19 · 1.9 | 17 · 0.11 · 1.6 | the printed-Syriac reader 71 · 0.11 · 4.3 | refused |
| Hebrew, medieval Bibles | 4.0 · 0.10 · 1.5 | 5.2 · 0.06 · 1.1 | BiblIA **1.5** · 0.10 · 2.8 | refused |
| Greek, polytonic minuscule manuscript | 57 · 0.31 · 2.2 | 62 · 0.15 · 1.7 | the polytonic-Greek print reader 85 · 0.32 · 6.6 | refused |

- PP-OCRv6 medium is best or within a point of the best on six of ten; a specialist wins on modern French hands (2.0
  against 25) and medieval Hebrew (1.5 against 4.0); nothing reads the notarial hand or the Greek minuscule (the train path).
- The rules today pick McCATMuS first for Fraktur (24%) where PP-OCRv6 reads 1.6%, and offer NO reader for nastaliq
  (`Aran`) where PP-OCRv6 reads 6.3%.
- **Memory is the batch AND the reader.** The same lines, batch 8 against batch 1: CATMuS 10.7 GB against 2.7,
  PP-OCRv6 4.0 against 1.6, with no gain in speed or accuracy. At batch 1 PP-OCRv6 medium peaks at 1.2 to 2.2 GB, the 16 MB LSTM
  readers at 1.4 to 5.7 GB and Tridis (25 MB) at 4.1 to 10.7 GB, the most on the page with the widest line shapes.
  Every Kraken card says 1.0.
- Apple Vision on a hand or on Fraktur is 24 to 76% wrong and refuses five of the ten languages; it is a print and
  modern-typescript reader.

### The whole page (what a run produces)

| Script and material | CER % on given lines | CER % of the page text | With lines matched (order set aside) | What happened |
|---|---|---|---|---|
| Medieval Spanish, two columns | 3.0 | 26 (pages: 3, 2, **69**) | 4.5 | one page of three read across the columns, line by line |
| Old French, two columns | 4.6 | 31 (40, 50, 5) | 5.0 | two pages of three read half a column at a time |
| Fraktur newspaper, two columns | 1.6 | 26 (**72**, 6, 6) | 10 | one page of three read across the columns |
| Urdu, nastaliq print | 6.3 | 11 | 12 | order kept; a heading missed |
| Arabic, Maghrebi manuscript | 9.6 | 49 | 21 | 60 lines found for 40: margins and fragments |
| Syriac, estrangela | 12.7 | 38 | 39 | 14 of 51 lines not found |
| Hebrew, medieval Bibles | 4.0 | 90 | 52 | 293 lines found for 143: lines found in pieces at 1800 with the bundled base (the ground truth leaves out the marginal notes, so part of the excess is real text) |
| Spanish notarial hand | 64 | 41 | 42 | Kraken's own line shapes read BETTER than the ground truth's wide ones |

- A reader measured at 3 to 5% on given lines gives a page that is 26 to 32% wrong when the columns interleave; the
  bake-off cannot see it. The line finder's measured defaults (the 2026 base at 1200 for Hebrew and Arabic) are not
  applied by any run, which is most of the Hebrew and Arabic gap.

### Vision-language models and TrOCR on this Mac (MLX, `mlx-vlm` 0.6.17)

Each in a fresh process on the GPU; memory is the process's peak footprint (a GPU reader's resident size
understates it); "a line" and "a page" are reading time with the model loaded. The line requests use the engine's own
cut (`crop_line`) and instruction; the page requests send the page reduced to 1,600 px on its long side.

| Reader | Asked | Material | CER % | Time | Peak GB |
|---|---|---|---|---|---|
| A 0.9B page-level OCR model (GLM-OCR, 8-bit) | the page picture | Fraktur newspaper | **4.6** for the page, in order | 24 s a page | 5.0 |
| | | Old French bookhand | 28 | 22 s | 5.0 |
| | | medieval Spanish bookhand | 60 | 11 s | 4.7 |
| | | Spanish notarial hand | 53 | 14 s | 4.5 |
| | | French register, form filled by hand | 99 | 42 s | 5.4 |
| | | Arabic manuscript | ran on: an answer 25 times the page's length | 66 s | 5.2 |
| Qwen2.5-VL 3B, 4-bit (a seed card) | the page picture | Fraktur newspaper | **4.0** for the page, in order | 33 s a page | 6.3 |
| | the page picture | Spanish notarial hand | ran on: 6 times the page's length | 96 s | 5.3 |
| | 4 line pictures a request (its card's way) | Fraktur newspaper | 55: 61 of 120 lines lost, 14 of 30 answers were not the list asked for | 0.7 s a line | 5.1 |
| | | Old French bookhand | 28 | 1.6 s a line | 6.2 |
| | | Spanish notarial hand | 69 | 1.5 s a line | 5.7 |
| | | Arabic manuscript | 81 | 3.4 s a line | 6.1 |
| Qwen2.5-VL 7B, 4-bit (a seed card) | 4 line pictures a request | Fraktur newspaper | 6.5 (every answer readable) | 1.3 s a line | 7.6 |
| | | Spanish notarial hand | 66 | 3.2 s a line | 8.4 |
| The medieval-Latin vision model of the seed catalogue (0.8B) | the page picture | Old French bookhand | **12.4** for the page, in order (its card's published figure) | 25 s a page | 6.0 |
| | one line picture a request, the engine's instruction | Old French bookhand | not read: 0 of 120 answers were the list asked for | 2.4 s a line | 4.5 |
| TrOCR (the documentary-hands model the engine defaults to) | a line's box, 8 a batch | Spanish notarial hand | **44** (the best reader measured on this hand) | 0.9 s a line | 3.9 |
| | | Old French bookhand | 8.5 | 0.85 s a line | 4.1 |
| | | medieval Spanish bookhand | 24 | 0.76 s a line | 3.9 |
| | | French register | 41 | 1.1 s a line | 5.5 |

- **Line or page.** The same 3B model reads a printed page at 4.0% when given the page and at 55% when given four
  line pictures a request, the only way the engine asks it; its page comes out in the right order where the line
  reader's page is 26% wrong from the columns. On a hand the general model is poor either way (by line 28 to 81%, by
  page it runs on). The seed catalogue's own medieval-Latin model reads a page at 12.4% when given the page and
  NOTHING when asked the engine's way: its card names reading jobs the engine cannot ask it.
  For comparison PP-OCRv6 medium reads a line in 0.1 to 0.2 s on the CPU in 1.2 to 2.2 GB.
- The 7B model asked by lines reads Fraktur at 6.5% where the 3B loses half its lines; neither reads the notarial hand.
- TrOCR's batch (8 or 1) changed neither its text nor its memory here; it is 5 to 10 times slower a line than Kraken.
- An answer that runs on (a loop) is scored today as a reading: 620% and 2,400% CER.

## Behaviours

### The kinds of reader

- `readers.kinds.one-table` — **[OK]** (#5533, #5981 → #6821) every kind of reader the engine can run is one row of one
  list with what it is asked (a line on its baseline, a line's picture, a region's lines, a page), and every row can
  be read with in a recipe AND measured by the bake-off. Built: Kraken (LSTM and PP-OCRv6), Apple Vision, MLX and cloud
  vision models, in both (`tests/unit/recipes/test_bakeoff_readers.py`, `tests/unit/recipes/test_bakeoff_granularity_5722.py`).
  Not built: the bake-off gives no place to a TrOCR pin, a Kraken reader on the Hub or a reader Fichero trained
  (`bakeoff._family` and `_reader_of` answer nothing for `trocr`, `kraken_hf` and `trained` pins, checked 2026-11-20),
  so a reader the recipe can run cannot be compared.
  Built since: a TrOCR pin is the `trocr` kind (read through `trocr_runtime.read_lines`), and a Kraken reader on the Hub
  and a reader Fichero trained are Kraken readers, each a row of the bake-off (`tests/unit/recipes/test_bakeoff_contenders_5660.py`).
- `readers.kinds.trocr-is-measured-and-bounded` — **[OK]** (#5981 → #6821) TrOCR takes part in the bake-off as its own
  kind, reads through `trocr_runtime.read_lines` there as in a run, and its batch is a run setting with the Kraken
  default of one (today a fixed 8 in `economy_htr.trocr_transcribe_lines`, with no knob in `model_run_settings.KNOBS`).
  Built: the batch is the `trocr` `batch_size` run setting (`model_run_settings.KNOBS`), one line by default; the workflow
  tool `economy_htr` still passes its own `batch_size` input (`tests/unit/recipes/test_trocr_runs_here_5981.py`). Built: a TrOCR pin is the `trocr` family of the bake-off (`tests/unit/recipes/test_bakeoff_contenders_5660.py::test_a_trocr_a_hub_kraken_and_a_trained_pin_each_have_a_family_and_a_reader`).
- `readers.kinds.page-reader-reads-the-page` — **[GAP]** (#5980) a page-level OCR model is given the page's picture
  (reduced to the model's own limit) and answers the page's text; its lines are tied to the found lines by the tie
  step. Today "asked by page" is every line's picture in one request (`evaluation.requests_for`), which such a model
  was not made for. Measured (the table above): a 0.9B page reader reads Fraktur print at 4.6% for the whole page,
  in order, where the line reader's page comes out 26% wrong; on a hand it reads 28 to 99%, so it is a print reader.
- `readers.kinds.prompt-names-the-material` — **[PARTIAL]** (#5533 → #6826) the instruction to a vision model says what the
  page is from the project's answers (print, typescript or a hand; the script; the direction). Today it always says
  "a photographed handwritten page" (`line_reader.PROMPT`), for a newspaper too. Built: the line and re-ask prompts say
  "printed page", "typewritten page" or "handwritten page" from the project's saved material, "page" when it ticked
  several, and "handwritten page" when it saved none (`reading_prompt.page_words`, `page_source.page_reading_source`;
  `tests/unit/llm/test_line_reader_refusal.py::test_the_line_prompt_names_the_material`). Not built: the whole-page prompt.
- `readers.kinds.apple-vision-says-what-it-reads` — **[PARTIAL]** (#5715) Apple Vision is offered for the languages
  this Mac's Vision lists and refused in words for the rest (built: `VisionLocaleRefused`, "Apple Vision can't read
  Arabic on this Mac"; `tests/unit/workflows/test_refusal_for_every_page_fails_the_node_at_once_2026_10_19.py`). Not built: its card still lists
  Arabic, Thai, Han and Hangul for every Mac, and its measured error on a hand (24 to 76%) and on Fraktur (33%) is on
  no card, so it is still a contender there.
- `readers.kinds.reading-asks-the-least-reasoning` — **[OK]** (#8297) a call that reads a picture asks the model for the
  least reasoning it allows and still gets an answer. Acceptance: (1) a model whose OpenRouter catalogue row says
  reasoning is optional is asked with reasoning off, and one that says it is mandatory with its lowest effort and a
  raised output ceiling; the catalogue is one bodyless GET, read at most once in six hours and again no sooner than five
  minutes after a failure, and a catalogue that cannot be read leaves the model's facts `unknown` (never a failed read);
  (2) a 400 that says reasoning is mandatory is retried once with the least effort, and the lesson is kept for that
  model; a second such 400 raises `ReasoningMandatoryError`; (3) an empty answer that stopped at the ceiling is retried
  once with a larger ceiling; (4) a provider's refusal raises `ModelRefusedError` with the provider's words and is a
  model error, as is the mandatory-reasoning 400; (5) a 404 names the model; (6) an Anthropic model is not sent the
  thinking preamble; (7) `reasoning_effort` and `seed` are part of the vision cache key; (8) a line read that answers for
  some lines reports "model read N of M lines", and a reader that answers for no line fails the page. Built: all eight,
  by `llm/reasoning_policy.py` and `llm/vision_call.py`; tests `tests/unit/llm/test_reading_reasoning_8297.py` and
  `tests/unit/workflows/test_line_read_reports_partial_8297.py`. Not built: the policy's catalogue and learned facts are
  module state, not the runtime's holder.

### Readers off this Mac, PyLaia and its language model (owner 2027-01-02, #9668; PLANNED, nothing here is built)

A line reader reads LINES: the lines the project already has, each on its own outline, and it answers text for those
lines. That holds on this Mac today. It must hold where a job runs too. PyLaia is the first reader that runs ONLY off
this Mac. The order of work: the cluster first (`compute/hpc-runner-acenet.md`, Stage 0), then this file's Stage 4.

- `readers.kinds.one-place-says-how-a-kind-reads` — **[GAP]** (#9668) one table says, for each kind of line reader: how its model is named, whether it is on this Mac, how it reads given lines here, and how it reads them where a job runs. The read step, the comparison, the bake-off, the places list and the remote package all ask that table, and no other module compares a reader's kind to a name. Today the kind is worked out in six places (the list under "Read again 2027-01-02"). *Test to add:* `test_one_reader_table_9668.py` in fichero-server/tests/unit/llm/ (Kraken and TrOCR read the same fixture lines through the table as they do today; the read step and the comparison call the table; a kind that lacks a column fails by name).
- `readers.remote.reads-the-lines-it-is-given` — **[GAP]** (#9668) a reader that runs off this Mac reads the project's own lines. The package carries each page's lines (id, baseline, outline, and the frame they were measured on); the job reads those and answers text by line id; no line is found again; the text lands on the same lines as a reading, as a read on this Mac does. Today the job finds its own lines (`remote_read/runner.py:116`, `remote_read/runner.py:137`) and the package's stages are the read alone or lines then read (`remote_read/package.py:40`). *Test to add:* `test_remote_reads_given_lines_9668.py` in fichero-server/tests/unit/remote_read/ (a package made with the new stage holds the lines; a fake reader is called with exactly those ids; no line finder is loaded; the landed text is on the same line ids; a second landing changes nothing).
- `readers.remote.comparison-scores-a-remote-reader` — **[GAP]** (#9668) the one comparison can take a candidate that reads off this Mac: the held-out checked lines go out as a given-lines package, the texts come home, and the one scorer scores them here beside the other rows, with the place and the cost on the row. Today a candidate reads on this Mac or at a provider (`training/evaluation.py:998`). *Test to add:* `test_comparison_scores_a_remote_reader_9668.py` in fichero-server/tests/unit/training/ (a fake target answers the held-out lines; the row has CER, WER, seconds and the place; pages that may not leave are refused before anything is sent).
- `readers.pylaia.reads-remotely-only` — **[GAP]** (#5985, #9668) a PyLaia reader from the Hub reads the given lines on Hugging Face Jobs or on a cluster, and never on this Mac. PyLaia pins an old torch and an old Python, so the job brings its own environment: the job script's own Python and packages on Hugging Face Jobs, an image of its own on a cluster (compute nodes are offline). Each line is cut by its outline and scaled to the height the model was trained at, read from the model's own files. The card says where it runs; this Mac says why not. Weights come from the source at a pinned commit, safetensors or the files PyLaia itself names, never a re-hosted copy. Today the card is listed as unable to run anywhere (`recipes/discovery.py:1268`); the test that pins that wording changes with this line, by the manager's ruling. *Test to add:* `test_pylaia_reads_given_lines_remotely_9668.py` in fichero-server/tests/unit/remote_read/ (a PyLaia step is sendable to Hugging Face Jobs and to a cluster and refused for this Mac in words; the runner's PyLaia reader, with a fake `laia`, is given line pictures at the model's height and answers by line id).
- `readers.pylaia.decodes-with-a-language-model` — **[GAP]** (#9668) a PyLaia reader can decode with an n-gram language model (KenLM). The model is built from the project's checked text only, at the character level, and never from a held-out page. It is built where the job runs (KenLM is not bundled) and kept in the project with a card of its own: the order, how many lines and characters it was built from, which pages, the tokens, the date. A step names the reader, the language model and its weight; with none named the reader decodes as it does alone. *Test to add:* `test_pylaia_language_model_9668.py` in fichero-server/tests/unit/training/ (the text exported for the model holds no line of a held-out page; the model's card has the five facts; a step with the model passes its files and weight to the decoder, and a step without passes none).
- `readers.pylaia.language-model-is-compared-on-held-out-lines` — **[GAP]** (#9668) whether the language model helps is measured, never assumed: the same reader reads the same held-out checked lines twice, with the model and without, as two rows of the one comparison. The step uses the language model only when its row is better by more than the project's noise band; a tie keeps the reader alone, which is cheaper. *Test to add:* in `test_pylaia_language_model_9668.py` (two rows for one reader; a gain inside the band keeps "without"; a gain outside it sets the step to "with"; the held-out pages are the ones the reader's training kept apart).
- `readers.pylaia.is-fine-tuned-remotely` — **[GAP]** (#9668) a PyLaia reader is fine-tuned from its Hub base on the project's checked lines, on Hugging Face Jobs or on a cluster, never on this Mac: the one training job with a card of its own, the set as line pictures with their text, the held-out pages kept home, the reader home with its score at landing, and its language model rebuilt from the same checked text. A start that names this Mac is refused in words. Today the training job knows two cards, Kraken and the vision LoRA (`training/job.py:48`). *Test to add:* `test_pylaia_fine_tune_is_remote_9668.py` in fichero-server/tests/unit/training/ (the card is refused for this Mac; on a fake Hub and on a fake login the set goes out as line pictures, the job's script is the PyLaia trainer with its own Python, and the reader lands with its held-out score).
- `readers.ppocr.is-fine-tuned-remotely` — **[GAP]** (#9668) a fine-tune from a PP-OCRv6 base is offered on Hugging Face Jobs or on a cluster, with a batch that fits the GPU it gets. Built: the Kraken trainer fine-tunes a PP-OCRv6 base on Hugging Face Jobs at a measured batch for a T4 (`training/hf_jobs.py:40`), with one schedule (`compute.tune.kraken-schedule-is-fixed`). Not built: the same on a cluster (`compute/hpc-runner-acenet.md`, Stage 0), where the batch falls back to Kraken's own 16 whatever the GPU; and the owner's "never on this Mac": today the start on this Mac does not ask what kind of base it is given (`training/local.py:63`), which the owner is asked about below. *Test to add:* `test_ppocr_fine_tune_place_9668.py` in fichero-server/tests/unit/training/ (a PP-OCRv6 base on a cluster trains at the batch the cluster's GPU is known to hold; the ruling on this Mac, once given, as one case).
- `readers.discovery.pylaia-and-trocr-are-sources` — **[PARTIAL]** (#6398) PyLaia and TrOCR models on the Hub are found as their own kinds, each with where it runs. Built: a TrOCR model is found, downloads and reads on this Mac (`recipes/discovery.py:1249`, `llm/trocr_runtime.py:39`; `fichero-server/tests/unit/recipes/test_trocr_runs_here_5981.py`); a PyLaia model is found by its library name or tag and listed (`recipes/discovery.py:1272`). Not built: PyLaia's card says where it runs (it says nowhere), reads the model's line height and tokens from its files, and says whether the repository ships a language model; the search does not ask for PyLaia by name. *Test to add:* `test_pylaia_is_a_discovery_source_6398.py` in fichero-server/tests/unit/recipes/ (a recorded PyLaia listing gives a card that runs on Hugging Face Jobs and the cluster, with its height, and "ships a language model" when the files say so).
- `readers.kinds.thinking-mode-reaches-the-provider` — **[BROKEN]** (#9665) a step's `thinking_mode` (off, short, medium, long) is what the provider is asked for. Today it does two things only: it raises the output ceiling and adds a written preamble to the prompt (`workflows/tools/vision_base.py:4071`, `workflows/tools/vision_base.py:4240`; the same in `workflows/tools/llm_base.py:1357`). The provider's own switch is `reasoning_effort` (`llm/__init__.py:4775`), which `thinking_mode` never sets, so a step that asks for long thinking is sent with reasoning at its least (`readers.kinds.reading-asks-the-least-reasoning`). *Test to add:* `test_thinking_mode_reaches_the_provider_9665.py` in fichero-server/tests/unit/llm/ (medium sends the provider's medium effort where the model lists it; off sends the least; a model with no reasoning to switch gets the preamble only; the vision cache key differs between off and medium).

### The reader a script starts with

- `readers.catalogue.measured-per-script` — **[OK]** (#6752 → #6817) a card carries, per script and material, the error
  measured on the test corpus (pages the model did not train on where that is known), with the date and the pages; the
  rules read THAT before the card's published average (`assemble._rank_key` reads `cer_published` only), and Set Up
  says "measured 3.0% on medieval Spanish bookhand" as the reason. Built: a card's `measured` rows (script, material, CER, date, pages) are read by `assemble.measured_on` (the worst row over the project's scripts and material), `assemble._rank_key` uses it in place of `cer_published`, and the reason reads "measured 1.6% on Latin (Fraktur variant) print (3 pages, 2026-11-19)"; only the PP-OCRv6 seed card carries rows (`fichero-server/tests/unit/recipes/test_reader_cards_carry_measurements_6817.py`).
- `readers.catalogue.ppocr-first-then-the-specialist` — **[GAP]** (#6752) the seed catalogue holds, beside PP-OCRv6
  medium, the specialists that won a script or a hand, each pinned by DOI with its licence: BiblIA for medieval Hebrew
  (10.5281/zenodo.5468286, CC-BY-SA-4.0), LECTAUREP for modern French hands (10.5281/zenodo.6542744, CC-BY-4.0),
  Tridis for late-medieval documentary cursive (10.5281/zenodo.10788591, MIT), CREMMA beside CATMuS for medieval
  French and Latin (10.5281/zenodo.7631619, CC-BY-4.0), and PP-OCRv6 small as the fast choice
  (10.5281/zenodo.21788405, Apache-2.0; half the time a line, 1 to 9 points worse). The printed Arabic-script, printed Syriac and printed Greek
  readers are not seeded: they read manuscripts at 60 to 85%. Today: three Kraken readers
  (`recipes/seed/cards.yaml`); the rest are found only online.
- `readers.catalogue.fraktur-and-nastaliq-get-ppocr` — **[OK]** (#5516, #6752 → #6818; two instances of the general rule,
  `readers.offered.a-card-for-each-script-with-its-figures`, which holds for every script) Fraktur print starts with the reader
  measured best on it and a nastaliq page is offered a reader. Today (rules run on the seed cards 2026-11-20): Fraktur
  gets McCATMuS first (measured 24% against 1.6% for PP-OCRv6, whose card does not list `Latf`), and `Aran` gets "no
  model fits" (`assemble._OTHER_STYLES` refuses an `Arab` card) though PP-OCRv6 reads nastaliq print at 6.3% and a
  nastaliq hand at 18%. The fix is on the card (it lists `Latf` and `Aran`, each with its measurement), not a new rule. Built: the PP-OCRv6 seed card lists `Latf` and `Aran` with their measurements (`fichero-server/tests/unit/recipes/test_fraktur_gets_a_reader_5516.py`).
- `readers.catalogue.not-usable-is-said` — **[OK]** (#6752 → #6817) where the best measured reader for a script is
  worse than a bar (30% CER), the plan says so before anything runs ("no reader reads this hand yet: 57% on Greek
  minuscule; correct some pages and train") and offers the train path first. Today PP-OCRv6 is proposed for Armenian
  (82% on the 2026-11-19 corpus), Greek minuscule (57%) and the notarial hand (64%) with its 3.9% published average
  as the reason. Built: a chosen reader measured over 30% gets "no reader reads this yet: 82% on Armenian; correct some pages and train" as its first reason and as `train_first` on the step (`fichero-server/tests/unit/recipes/test_reader_cards_carry_measurements_6817.py`).
- `readers.catalogue.card-memory-is-measured` — **[OK]** (#6752, #6212 → #6819) a reader's card states the peak
  memory measured reading a page at the engine's batch, and the rule that keeps a reader off a small Mac
  (`assemble._refusal`, `memory_gb` against the Mac's memory less 2 GB) reads it. Today every Kraken reader's card
  says 1.0 GB; measured at batch 1: PP-OCRv6 medium 1.2 to 2.2, the LSTM readers 1.4 to 5.7, Tridis 4.1 to
  10.7. An 8 GB Mac is offered all of them. Built: the PP-OCRv6 card says 2.2 GB and the McCATMuS and CATMuS Medieval cards 5.7 GB (the top of each measured range); a 6 GB Mac is offered PP-OCRv6 where a 16 GB Mac gets McCATMuS (`fichero-server/tests/unit/recipes/test_reader_fit_5516.py`). Tridis has no card yet.
- `readers.catalogue.segmenter-defaults-are-applied` — **[PARTIAL]** (#6752, #6751) the line finder's base and height
  follow the page's script (the 2026 base at 1200 for Hebrew, Arabic and Devanagari; the bundled base at 1200 for
  Syriac and nastaliq; 1800 for Latin book pages). Built: the table and its test
  (`tests/unit/llm/test_kraken_script_defaults_6752.py`). Not built: nothing calls `segmenter_defaults`, so every run
  uses the bundled base at 1800; measured cost, Hebrew: 4% on given lines, 90% for the page.

### The readers offered follow the languages and scripts chosen (owner 2026-12-13)

The owner's direction, paraphrased: the readers and models a person is offered must follow from the languages
(Glottolog) and the scripts (ISO 15924) they chose in Set Up, by one general rule, with no case written for a named
language or script. His earlier ruling for one hand (a nastaliq hand is shown a card that lists the reader for `Aran`
with its measured figures, and a bake-off on the person's pages decides) is this rule's first instance, built as data
on a card (`readers.catalogue.fraktur-and-nastaliq-get-ppocr`), and the rule makes it true of every language and
script. This section is the rule's one home; `source/models-chains-and-projects.md` (`source.recipe.script-reader-first`,
`source.recipe.no-other-style-substitute`, `source.recipe.no-cross-script-reader`), `source/wide-onboarding.md`
(`wide.suggest.script-steers-reader-segmenter-training`) and `source/recipe-designer.md` point here.

**The rule.** For every script the person chose, and for the material and period they said:

1. The readers offered are the cards that say they read that script (the card's own list, from its maker or from
   Fichero's measurement), and, for a step that works on language, that say they cover the chosen languages. What
   relates one script to another (a variant and its parent, a whole and its parts, a style that its parent's readers
   do not read) is data: one table of script relations in the seed files, in ISO 15924's own terms, read by every
   caller. No branch of code names a script, a language or a hand.
2. The person is shown a card for each script chosen: the readers for it, best measured first, each with its figures
   (errors per 100 characters on which pages, how many, when; seconds a page; memory), or Not Measured. A script no
   reader is measured on says so, lists the readers whose cards claim it, and offers to compare them on the person's
   pages; a script no card claims says so, names the nearest reader as not a substitute, and offers the path of
   correcting and teaching (`source/read-any-hand.md`).
3. The default is the best measured reader that fits this Mac; nothing else about the language or script picks it.
   A comparison on the person's own pages decides (`training.ab.*`), and its winner replaces the default.
4. The same answers drive everything asked of a reader: the hands offered, the words of the online search, the
   language and script a vision reader is told, the line finder's settings. Each is read from the chosen codes and
   from data keyed by those codes.

**Today (read from the code 2026-12-13).** The filter is general: one function refuses or admits a card on its
stated scripts and languages for the recipe, the finder, the stage comparison and the bake-off
(`fichero-server/src/fichero_server/recipes/assemble.py:372-397`). Around it sit cases written by name:

| Case written in code | Evidence |
|---|---|
| A style its parent's readers do not read is a set with one member, `Aran` | `fichero-server/src/fichero_server/recipes/assemble.py:353`, used at `:367` |
| Latin accepts a Fraktur-only card by a branch on `Latn` and `Latf` | `fichero-server/src/fichero_server/recipes/assemble.py:365-366` |
| Simplified and Traditional Han refuse a Japanese or Korean reader by a branch on those codes | `fichero-server/src/fichero_server/recipes/assemble.py:357`, `:369` |
| The parents and parts of scripts are a table in the rules' code, and a second, different table in the finder's | `fichero-server/src/fichero_server/recipes/assemble.py:462-467`; `fichero-server/src/fichero_server/recipes/discovery.py:77-82`, `:101` |
| A Latin record whose text says "fraktur" gains `Latf` | `fichero-server/src/fichero_server/recipes/discovery.py:882-883` |
| The online search's words for nine languages and a handful of scripts are tables in code | `fichero-server/src/fichero_server/recipes/discovery.py:967-993` |
| The online search is asked by language only; a script reaches it only as a language's usual script | `fichero-server/src/fichero_server/recipes/discovery.py:2225`, `:2299` |
| The hands are a table in code filed under the parent script, matched by equality: a project that chose `Aran` is offered no hand, and the nastaliq hand is offered only under `Arab` | `fichero-server/src/fichero_server/recipes/hands.py:55-58`, `:96` |
| The hands route and the app fall back to Latin when no script is given | `fichero-server/src/fichero_server/api/routes/system/recipes.py:819`; `fichero/fichero/Models/RecipeSetupStore+Hands.swift:12` |
| A chosen hand never filters or ranks a reader; it only adds a tag to the online search | `fichero-server/src/fichero_server/recipes/discovery.py:2264-2275` |
| A table of default readers per script exists in code and nothing but its test calls it | `fichero-server/src/fichero_server/llm/kraken_script_defaults.py:45-57` |
| A comparison tells a vision reader one language: the first of the chosen ones in alphabetical order | `fichero-server/src/fichero_server/recipes/bakeoff.py:407` |
| One seed card carries measured figures per script; every other reader is offered on its makers' average | `fichero-server/src/fichero_server/recipes/seed/cards.yaml:107-111` |

- `readers.offered.from-the-languages-and-scripts-chosen` — **[PARTIAL]** (#6120; owner 2026-12-13; engine) every
  place a reader or model is offered (the recipe Set Up assembles, the finder, a step's candidates, the comparison's
  candidates, the Models window's list for a project) asks one function with the chosen scripts (ISO 15924 codes) and
  languages (the Glottolog languoid, kept as its tag), and offers exactly what it admits. The online search is asked
  with the scripts as well as the languages, so a project that knows its script and not its language still finds
  readers. Built: the one filter and its four callers (`assemble._refusal`;
  `fichero-server/tests/unit/recipes/test_script_variants_match_their_parent_6733.py`). Not built: the search by
  script. Acceptance: a project with script `Geor` and language Not Sure is offered every card that lists `Geor`, and
  its online search asks for Georgian-script readers. *Tests (to write):*
  `test_offered_readers_follow_the_chosen_codes.py`.
- `readers.offered.no-case-by-name` — **[BROKEN]** (#6120; owner 2026-12-13; engine) no branch of the engine or the
  app names a script, a language or a hand to decide what is offered. The relations between scripts are one seed
  table (`script-relations`: parent, parts, and styles not read by the parent's readers), the hands are seed rows
  each under the script code it is written in, and the search words are seed rows keyed by code; the rules, the
  finder and the hands read those and nothing else. Adding a script or a hand is a row of data and no change of
  code. *Today:* rows 1 to 6, 8, 9 and 11 of the table above. Acceptance: a test that reads the source of
  `recipes/assemble.py`, `recipes/discovery.py`, `recipes/hands.py` and the app's Set Up stores finds no ISO 15924
  code and no language tag as a string outside the loader of the seed tables; a made-up script code added to the
  seed table with one card that lists it is offered that card, its hands and its search with no code changed; every
  case the tests named in this section pin today (Fraktur under Latin, nastaliq apart from naskh, Chinese apart from
  Japanese) still holds, now from the table. *Tests (to write):*
  `test_no_script_or_language_named_in_code.py`,
  `test_a_new_script_is_a_row_of_data.py`.
- `readers.offered.a-card-for-each-script-with-its-figures` — **[PARTIAL]** (#6752, #6120; owner 2026-12-13; engine +
  app) for each script chosen the person sees one card: the readers for that script and material, best measured
  first, each with its measured figures and where they were measured, or Not Measured; the sentence for a script
  with no measured reader and for a script no card claims; and Compare on My Pages, which opens the comparison with
  those readers. The default is the first measured reader that fits this Mac. Built: the measured rows on one seed
  card, read first by the rules and said in the reason (`readers.catalogue.measured-per-script`), and "no reader
  reads this yet" over 30% (`readers.catalogue.not-usable-is-said`). Not built: the card per script as an answer of
  the engine and a view of Set Up and of the Recipes window; measured rows on every seeded reader
  (`readers.catalogue.ppocr-first-then-the-specialist`). Acceptance: a project that chose `Aran` handwriting gets a
  card that lists the reader whose card states `Aran`, with its figure on nastaliq handwriting and its pages and
  date, and the button; a project that chose `Latn` and `Hebr` gets two cards; a script with only unmeasured readers
  says Not Measured on each and still offers the comparison. *Tests (to write):*
  `test_a_card_for_each_script_chosen.py`; `ScriptReaderCardTests` in
  fichero/Tests/Unit/general/Models/.
- `readers.offered.every-chosen-language-reaches-the-reader` — **[BROKEN]** (#5533; engine) what a vision reader is
  told about a page (its language, script and direction) is the page's own, resolved by the one cascade
  (`source/languages-scripts-signs.md`, "It cascades"), in a run and in a comparison alike; a project with several
  languages never has one picked for all its pages. *Today:* the last but one row of the table above. Acceptance:
  in a project that chose two languages, a comparison's request for a page set to the second names the second.
  *Tests (to write):* a case in `test_offered_readers_follow_the_chosen_codes.py`.
  What the instruction says about the material is `readers.kinds.prompt-names-the-material`.

### What a comparison measures

- `readers.bakeoff.time-and-memory-beside-error` — **[PARTIAL]** (#6710, #6212 → #6820) each candidate's row carries
  seconds a page (the model's load apart from the reading), and the peak memory of the reading, measured in the run,
  beside CER and WER. Built: the seconds, load included (`evaluation.speed`, `tests/unit/training/test_evaluation_job.py`).
  Built: the engine's highest sampled resident size while a candidate's pages are read is kept as `peak_memory_gb`
  on the speed entry and the row (`evaluation.read_peak`, `tests/unit/training/test_evaluation_memory.py`). Not built:
  the model's load is still inside the seconds.
- `readers.bakeoff.cheapest-among-equals-on-a-mac` — **[BROKEN]** (#5582 → #6820) among readers within the noise band
  of the best, the recommendation is the cheapest, and for readers that cost nothing "cheapest" is the faster, then
  the one needing less memory, and never one whose measured peak does not fit this Mac. Today `bakeoff.recommend`
  compares price, then local, then CER: of two free readers inside the band it names the lower CER even when the
  other is fifty times faster (checked 2026-11-20). The table's order (`_rank`, `training.ab.fixed-order`) already
  breaks ties by speed and size; the recommendation does not follow it.
  Built: `bakeoff.recommend` orders price, local, pages an hour, `peak_memory_gb`, then CER, and does not weigh a local
  reader whose peak leaves less than `MEMORY_HEADROOM_GB` free on this Mac
  (`tests/unit/recipes/test_reader_tiers_recommendation_5922.py`).
- `readers.bakeoff.every-measured-specialist-takes-part` — **[OK]** (#5533 → #6821) every seeded reader measured for the
  project's script and material takes part (they read a page in seconds); the limit of two a kind stays for the slow
  kinds (MLX, cloud). Today `PER_KIND = 2` for Kraken too, so of five Latin-script readers the rules' order admits
  two, and the reader that would have won (LECTAUREP at 2.0% on the register) may not be one of them.
  Built: every Kraken reader that runs here and fits the project's script and material takes part; the cap of two
  stays for Apple Vision, MLX and cloud readers (`tests/unit/recipes/test_bakeoff_contenders_5660.py`).
- `readers.bakeoff.the-whole-page-is-measured` — **[OK]** (#5441, #6080 → #6822) beside the error on given lines, the
  bake-off measures the page as a run would make it (the project's line finder, the reader, the reading order)
  against the page's checked text, and shows three figures: on given lines, the page text, and the page with its
  lines matched (so a bad order is told from bad reading). `training.eval.lines-found` scores the finder alone; this
  line scores the chain. Today only given lines are read (`evaluation.read_with_kraken`).
  Built: each read page also gets `page_cer` (the lines Kraken's finder finds, read, in `layout_order.reading_order`
  order) and `matched_cer` (each checked line matched to the found line over it); a page whose lines could not be found
  keeps `whole_page_why` instead (`tests/unit/recipes/test_bakeoff_readers.py`).
- `readers.bakeoff.policy-follows-the-convention` — **[OK]** (#5441 → #6825) the ranking uses the policy that matches
  how the project's checked text is written, and the row shows every policy. A reader trained to a convention is not
  ranked down for it: the same reading scores 25% under the default policy and 7% without case and punctuation
  (PP-OCRv6 on the hand-filled register). Today the rank is always `layout-insensitive` (`evaluation.evaluate`,
  `ranked_by`); the per-policy figures are kept (`training.eval.policies-named`).
  Built: `evaluation.ranking_policy` ranks by `lenient` when the checked text holds letters and no capital and no
  punctuation mark, else by `layout-insensitive`; `ranked_by` and the trained-reader gate use it
  (`fichero-server/tests/unit/training/test_evaluation_job.py::test_checked_text_without_case_or_punctuation_ranks_without_them`; the job's own model and page rows are `distill.eval.job`).
- `readers.bakeoff.batch-does-not-change-the-answer` — **[OK]** (#6752 → #6825) a reader's text for a line is the same
  at any batch size, or the bake-off and the run use the same one and say which. Measured through the engine: PP-OCRv6
  on one page, 63.7% at batch 1 and 67.2% at batch 8 (padding to the widest line changes the reading). The engine's
  default is one in both places; a person's batch setting changes a run and not the stored measurement.
  Built: a Kraken row names the batch it was read at (`batch_size`, from `kraken_runtime.reader_batch_size`); the
  bake-off reads at the run's setting, so the row says which
  (`fichero-server/tests/unit/training/test_evaluation_job.py::test_the_row_names_the_batch_and_where_the_line_shapes_came_from`).
- `readers.bakeoff.imported-line-shapes-are-said` — **[OK]** (#5441 → #6825) when the checked lines' shapes were
  imported (drawn by another tool) the row says so, because the reading and the memory follow the shape: on the
  notarial page the imported shapes read at 64% and peaked at 2.1 to 10.7 GB; Kraken's own lines on the same page read
  at 41% in 2.2 GB.
  Built: a row carries `line_shapes`, the count of its pages by `imported` (the checked pass came from a file) or
  `drawn here`
  (`fichero-server/tests/unit/training/test_evaluation_job.py::test_the_row_names_the_batch_and_where_the_line_shapes_came_from`).

### The whole page

- `readers.page.columns-are-read-one-after-the-other` — **[PARTIAL]** (#6080, #6823) a two-column page's transcript reads the
  first column to its foot, then the second (right to left: the right column first). Built: an XY-cut order
  (`media/layout_order.py` `order_payload`) that takes the columns first when every run cut off sideways spans at
  least half the group's height, so a paragraph break level in both columns no longer wins over the gutter; lines
  in no region go through the same cut. Tests: the three layouts measured on the corpus as boxes
  (`fichero-server/tests/unit/media/test_layout_order.py::test_lines_level_across_the_gutter_are_read_one_column_then_the_other`,
  `fichero-server/tests/unit/media/test_layout_order.py::test_blocks_broken_at_the_same_height_are_read_a_whole_column_at_a_time`,
  `fichero-server/tests/unit/media/test_layout_order.py::test_right_to_left_columns_broken_at_the_same_height_take_the_right_column_whole_first`,
  `fichero-server/tests/unit/media/test_layout_order.py::test_right_to_left_lines_level_across_the_gutter_are_read_the_right_column_then_the_left`),
  a payload of lines in no region
  (`fichero-server/tests/unit/media/test_layout_order.py::test_a_payload_of_lines_in_no_region_comes_out_column_by_column`)
  and a page number beside one column that stays where it sits
  (`fichero-server/tests/unit/media/test_layout_order.py::test_a_short_line_beside_a_column_does_not_make_the_page_two_columns`).
  Was (2026-11-20, before the rule above): on nine two-column pages of three sets four came out across the columns
  (line by line, or half a column at a time), so the page text was 40 to 72% wrong while every line was read at 2 to
  10%. Not built: the nine pages re-measured under the new rule; a learned order (the 2026 segmentation base carries
  one) where the cut finds no gutter.
- `readers.page.order-is-scored` — **[OK]** (#6080 → #6823, #6865) the test corpus scores reading order as a figure (the share
  of ground-truth neighbours kept in order) per set, in the perf baseline, so a change to the order rule is measured.
  Built: `evaluation.read_whole_page` returns `order_kept` (kept, pairs, share: of each two checked lines that follow each other, whether the found line over the first comes first in the engine's reading order; `fichero-server/tests/unit/training/test_reading_order_is_scored_6865.py`). `fichero-server/tests/perf/test_readers_corpus_measure_perf.py` writes, per script and reader of the corpus named by `READERS_CORPUS`, CER on lines, page CER, order kept, seconds a page and peak engine bytes to `READERS_BASELINE_OUT` (run on purpose as a command, not collected as a test; the row builder is tested with a fake reader, the command exits with an error without a corpus).

### Memory and batching

- `readers.memory.one-line-at-a-time-everywhere` — **[PARTIAL]** (#5854, #6752) every line reader's default batch is
  one and is a setting. Built for Kraken (`source.read.batch-of-one`,
  `tests/unit/llm/test_kraken_batch_bounded_5758.py`); re-measured 2026-11-20: batch 8 is four times the memory for the
  LSTM readers and no faster. TrOCR's batch is still the fixed 8 (`readers.kinds.trocr-is-measured-and-bounded`, [GAP]).
  Built: TrOCR's batch is the `trocr` run setting, one by default.
- `readers.memory.guard-knows-the-reader` — **[OK]** (#6212 → #6819) the memory a Kraken page asks for before it starts
  counts the reader, from its measured peak (`readers.catalogue.card-memory-is-measured`); today the guard is sized for the
  line finder (`kraken_runtime.kraken_need_bytes`: 0.5 GB plus 0.6 GB a megapixel of the network's input) and a
  reading of given lines asks 2.5 GB cold, 0.8 GB with the models loaded, whatever the reader: a reader that peaks at
  10.7 GB is let in on 2.5. Built: when the reader is a seed card's, the page asks the larger of the line finder's figure and the card's peak, loaded or not; a reader no card names (a trained one) is asked as before (`fichero-server/tests/unit/llm/test_kraken_guard_sized_by_the_page_perf1.py`).
- `readers.memory.wide-line-shapes-are-bounded` — **[GAP]** (#6212 → #6819) a line whose outline is far taller than its
  writing (an imported shape, a merged line) is read from a bounded cut, so one page cannot take ten times the
  memory of its neighbours. Cause to confirm in the build: the LSTM readers' line extractor on the notarial page's
  shapes.

### Vision-language models on a Mac

- `readers.vlm.asked-the-way-it-reads-best` — **[GAP]** (#5722, #5980 → #6824) a vision-language model is measured asked by the
  page PICTURE as well as by line pictures, and the recipe keeps the way that measured best per material; a card's
  `lines_per_request` limits the line requests, never the page picture. Today a card that states `lines_per_request`
  is never tried by page (`evaluation.granularities_for`), and "by page" is line pictures in one request. The cost,
  measured: the catalogue's medieval-Latin model answers no line request in the form asked (0 of 120) and reads the
  page picture at 12.4%; a 3B general model reads print at 4.0% by page and 55% by lines.
- `readers.vlm.answer-that-runs-on-is-not-read` — **[GAP]** (#5441 → #6824) a page whose answer is many times longer than
  its reference (three times) is "not read: the answer ran on (N characters against M)", as a too-short one is
  (`training.eval.not-read-is-not-100`); it is never summed. Today `evaluation.judge_page` judges only too little text
  (`READ_SHARE`), so one looping page puts a reader at 600% or more.
  Built: `evaluation.judge_page` calls a page more than three times its reference's characters not read, with why "the answer ran on (N characters against M)", and it carries no CER (`fichero-server/tests/unit/recipes/test_bakeoff_not_read.py`).
- `readers.vlm.unreadable-answers-are-counted` — **[GAP]** (#5722 → #6824) a row says how many requests came back as
  something other than the list asked for ("14 of 30 answers not readable"), beside its CER. Today those lines are
  empty readings inside the CER (`evaluation.read_with_vision` says why only when EVERY answer failed).
  Built: `read_with_vision` counts the requests asked and the ones not answered as the list asked for; a row carries `answers_asked`, `answers_unreadable` and `answers_note` (`fichero-server/tests/unit/recipes/test_bakeoff_granularity_5722.py`).
- `readers.vlm.memory-is-the-measured-peak` — **[PARTIAL]** (#5641) a local model's memory on its card is the peak
  measured reading on this Mac once it has read, the estimate before (`ai.where.one-memory-number`). Built: the
  estimate (`llm/local_inference.py` `fit_estimate`, `fichero-server/tests/unit/llm/test_mlx_fit_estimate_5641.py`).
  Measured 2026-11-20 against the seed cards: Qwen2.5-VL 3B 4-bit, card 3.5 GB, the model's own peak 3.8 to 4.3 GB
  reading (5.1 to 6.3 for a whole process); Qwen2.5-VL 7B 4-bit, card 24 GB "until measured"
  (`runtime.mlx.seven-b-reader-needs-24gb`), the model's own peak 6.3 to 6.7 GB reading four line pictures a request
  on a 24 GB M4 (7.6 to 8.4 for a whole process), not measured by page or on a 16 GB Mac. Not built: no measured peak is kept.
- `readers.vlm.speed-on-this-mac-is-on-the-card` — **[PARTIAL]** (#5582, #6710) seconds a page (or a line) measured on
  this Mac is kept on the card and shown before a run is started, so "read 10,000 pages with this" is a time, not a
  guess. Built: pages an hour from a bake-off (`evaluation.speed`,
  `fichero-server/tests/unit/training/test_evaluation_job.py`). Not built: nothing is kept from an ordinary run, and
  the load time is inside the figure.

## What the person sees

- **The readers for each script chosen** (`readers.offered.a-card-for-each-script-with-its-figures`). *Opener:* Set
  Up's reading stage, and the reading step in the Recipes window and the project's Inspector; one card for each
  script the project chose. *Empty:* a script no card claims: the card says no reader reads this script yet, names
  the nearest as not a substitute, and offers correcting and teaching. *Loading:* the script's name first, its
  readers when the engine's answer arrives. *Error:* one line saying the readers could not be listed, with Try Again;
  no stale list. *Acceptance:* each reader is a row with its measured figure, where it was measured, its seconds a
  page and memory, or Not Measured; the first measured reader that fits this Mac is marked as the default; Compare
  on My Pages opens the comparison with the card's readers.
- **The comparison** is `compute/training-and-evaluation.md`'s ("The bake-off, end to end"): its sheet, its table
  and Use This are described there once.
- **A score, wherever this file shows one** (a reader's row on a script's card, the comparison's table), is drawn by
  `compute/training-and-evaluation.md`'s "How a score is shown" (#8124; DRAFT 2026-12-18, awaits the owner): the
  result in one sentence, the figure in words ("about 4 wrong characters in 100") with CER as its detail, the worst
  lines beside the corrected text, the lines it rests on and whether they are enough, time and cost a page, Use
  This, a wait that says why, and a sentence where there is no corrected text ("No corrected lines yet. Correct 20
  lines to score."). This file restates none of it. Not Measured on a card means no one has measured that reader for the script; "Not
  scored" is the comparison's word for pages with too few corrected lines.

## Build order

### Stage 0 — The comparison works, from the button to a changed step (owner 2026-12-13; before Stages 1 to 3)

The lines are `compute/training-and-evaluation.md`'s ("The bake-off, end to end": the flow and the table of why it
does not work today, whose rows each step names). Engine first (0.1 to 0.3), then the app (0.4 and 0.5), then the
acceptance (0.6). Step 2.2 of this file (every kind of reader takes part, a trained one too) closes row 10 and comes
before `source/read-any-hand.md` Step 2.12.

**Scoring a historian can read (#8124; DRAFT 2026-12-18, awaits the owner).** How a score is shown is that file's
eight rules ("How a score is shown"), with what a historian meets today beside them. No step is added for them:
the engine's halves are built in Steps 0.1 (the five sentences of the result, the worst lines kept, the reason a
comparison waits, and no figure under 20 corrected lines, whose sentence the app draws from the same step) and 0.3 (the lines and pages a figure rests on, and whether
they are enough), the app's in Step 0.5.

#### Step 0.1 — One comparison: one start, one record, with and without truth; one figure, and none under 20 corrected lines (#5727, #8124)
- Behaviours: `training.ab.one-compare`, `training.eval.no-figure-without-truth`
- Tests: test_one_compare_with_and_without_truth.py (to write), fichero-server/tests/unit/recipes/test_compare_in_setup_works_5727.py, fichero-server/tests/unit/recipes/test_stage_compares_candidates_5668.py
- Lines in: `compute/training-and-evaluation.md` (rows 1, 3, 6 and 12 of its table; the engine's halves of rules 1, 3, 7 and 8 of "How a score is shown", #8124)
- Size: M

#### Step 0.2 — Who takes part and what it costs, before the start; the routes leave the event loop (#5718, #5779)
- Behaviours: `training.ab.says-who-and-the-cost-first`, `training.ab.engine-stays-answering`
- Tests: test_bakeoff_asks_before_a_paid_reader.py, test_bakeoff_routes_leave_the_loop.py (to write)
- Lines in: `compute/training-and-evaluation.md` (rows 7, 11 and 13)
- Size: M

#### Step 0.3 — One distance, chrF, a range on every figure; each page's own language told to the reader (#5441, #5545, #5533)
- Behaviours: `training.eval.one-distance`, `training.eval.chrf`, `training.eval.every-figure-has-its-range`, `readers.offered.every-chosen-language-reaches-the-reader`
- Tests: test_one_distance_everywhere.py, test_chrf.py, test_error_figures_carry_a_range.py (to write)
- Lines in: `compute/training-and-evaluation.md` (row 14 and the two faults of measurement under its table; rule 4 of "How a score is shown", #8124)
- Size: M

#### Step 0.4 — App: the comparison offered on the step, with its sheet of who, which pages and the cost (#6048, #6051)
- Behaviours: `training.ab.offered-on-the-step`
- Tests: CompareOfferedOnTheStepTests, CompareSheetTests (fichero/Tests/Unit/general/Models/, to write); fichero/Tests/Unit/general/Models/BakeoffStoreTests.swift (changed)
- Lines in: `compute/training-and-evaluation.md` (rows 2, 4, 5 and 8)
- Depends on: 0.1, 0.2
- Size: M

#### Step 0.5 — App: the result in one plain sentence; every figure in words, the one way; the worst lines beside the truth; Use This where the engine takes it; a wait that says why (#5922, #5900, #8124)
- Behaviours: `training.ab.result-names-the-winner`, `training.eval.figures-in-plain-words`, `training.eval.compare-views-show-the-figures`, `training.errors.worst-lines`, `training.ab.waiting-says-why`
- Tests: CompareResultTests, MeasureWordsTests, CompareViewFiguresTests, WorstLinesTests, CompareWaitingTests (fichero/Tests/Unit/general/Models/, to write)
- Lines in: `compute/training-and-evaluation.md` (rows 9 and 15; "How a score is shown", rules 1 to 8, and the thirteen rows of "What a historian meets on the scoring screens today")
- Depends on: 0.1, 0.3, 0.4
- Size: M

#### Step 0.6 — Acceptance: the comparison end to end, with real readers and in the app (#5727)
- Behaviours: `training.ab.works-end-to-end`
- Tests: test_bakeoff_real_readers_e2e.py, CompareReadersUITests (fichero/Tests/UI/mac/) (to write)
- Lines in: `compute/training-and-evaluation.md` (row 16)
- Depends on: 0.5
- Size: M

### Stage 1 — The catalogue says what was measured

#### Step 1.1 — Cards carry the corpus measurement; Fraktur and nastaliq get PP-OCRv6; the specialists are seeded (#6817, #6818, #6752)
- Behaviours: `readers.catalogue.measured-per-script`, `readers.catalogue.ppocr-first-then-the-specialist`, `readers.catalogue.fraktur-and-nastaliq-get-ppocr`, `readers.catalogue.not-usable-is-said`
- Tests: fichero-server/tests/unit/recipes/test_reader_choice_for_scripts_to_spec.py (extended: the ten measured scripts each get the reader measured best; `Aran` and `Latf` get PP-OCRv6; Armenian and Greek minuscule say "train"), fichero-server/tests/unit/recipes/test_fraktur_gets_a_reader_5516.py (extended), fichero-server/tests/unit/recipes/test_recipe_cards_to_spec.py
- Size: M

#### Step 1.2 — Measured memory on every reader card, read by the small-Mac rule and the page guard (#6819, #6752)
- Behaviours: `readers.catalogue.card-memory-is-measured`, `readers.memory.guard-knows-the-reader`, `readers.memory.wide-line-shapes-are-bounded`
- Tests: fichero-server/tests/unit/recipes/test_reader_fit_5516.py (extended: an 8 GB Mac is not offered a reader measured over 6 GB), fichero-server/tests/unit/llm/test_kraken_guard_sized_by_the_page_perf1.py (extended: the reader's peak is counted)
- Depends on: 1.1
- Size: M

#### Step 1.3 — The line finder's measured defaults reach every run (#6751, #6752)
- Behaviours: `readers.catalogue.segmenter-defaults-are-applied`
- Tests: fichero-server/tests/unit/llm/test_kraken_script_defaults_6752.py (extended: a Hebrew page's run loads the 2026 base at 1200)
- Size: S

#### Step 1.4 — Script relations, hands and search words as seed data; no branch names a script or a language; the search asks by script (#6120)
- Behaviours: `readers.offered.no-case-by-name`, `readers.offered.from-the-languages-and-scripts-chosen`
- Tests: test_no_script_or_language_named_in_code.py, test_a_new_script_is_a_row_of_data.py, test_offered_readers_follow_the_chosen_codes.py (to write); fichero-server/tests/unit/recipes/test_script_variants_match_their_parent_6733.py, fichero-server/tests/unit/recipes/test_no_other_style_substitute_4951.py (unchanged, now passing from the table)
- Size: M

#### Step 1.5 — A card for each script chosen, with its measured figures and Compare on My Pages (#6120, #6752)
- Behaviours: `readers.offered.a-card-for-each-script-with-its-figures`
- Tests: test_a_card_for_each_script_chosen.py, ScriptReaderCardTests (fichero/Tests/Unit/general/Models/) (to write)
- Depends on: 1.4, 0.4
- Size: M

### Stage 2 — The comparison measures what a Mac pays

#### Step 2.1 — Seconds and peak memory per candidate; the cheapest among equals is the faster and smaller (#6820, #5582)
- Behaviours: `readers.bakeoff.time-and-memory-beside-error`, `readers.bakeoff.cheapest-among-equals-on-a-mac`
- Tests: fichero-server/tests/unit/training/test_evaluation_job.py (extended: a row keeps load seconds, read seconds and peak bytes), fichero-server/tests/unit/recipes/test_reader_tiers_recommendation_5922.py (extended: two free readers in the band, the faster is named and the sentence says why)
- Size: M

#### Step 2.2 — Every kind takes part: TrOCR, a Kraken reader on the Hub, a trained reader; every measured specialist (#6821, #5533)
- Behaviours: `readers.kinds.one-table`, `readers.kinds.trocr-is-measured-and-bounded`, `readers.bakeoff.every-measured-specialist-takes-part`, `readers.memory.one-line-at-a-time-everywhere`
- Tests: fichero-server/tests/unit/recipes/test_bakeoff_readers.py (extended: a `trocr`, a `kraken_hf` and a `trained` pin each get a family and are scored), fichero-server/tests/unit/recipes/test_trocr_runs_here_5981.py (extended: the batch is the run setting)
- Size: M

#### Step 2.3 — The whole page beside the given lines (#6822, #5441)
- Behaviours: `readers.bakeoff.the-whole-page-is-measured`
- Tests: fichero-server/tests/unit/recipes/test_bakeoff_readers.py (extended: three figures a row; interleaved columns show as a page figure far from the matched one)
- Depends on: 2.1
- Size: M

#### Step 2.4 — The policy that fits the project; the batch and the line shapes said on the row (#6825, #5441)
- Behaviours: `readers.bakeoff.policy-follows-the-convention`, `readers.bakeoff.batch-does-not-change-the-answer`, `readers.bakeoff.imported-line-shapes-are-said`
- Tests: fichero-server/tests/unit/workflows/test_transcription_accuracy.py (extended), fichero-server/tests/unit/training/test_evaluation_job.py (extended: the row names the batch and where the line shapes came from)
- Depends on: 2.3
- Size: M

#### Step 2.5 — A vision model's row: answers that ran on, answers not readable, measured memory and speed kept on the card (#6824, #5722)
- Behaviours: `readers.vlm.answer-that-runs-on-is-not-read`, `readers.vlm.unreadable-answers-are-counted`, `readers.vlm.memory-is-the-measured-peak`, `readers.vlm.speed-on-this-mac-is-on-the-card`
- Tests: fichero-server/tests/unit/recipes/test_bakeoff_not_read.py (extended: an answer three times the reference is not read, with why), fichero-server/tests/unit/recipes/test_bakeoff_granularity_5722.py (extended: the count of unreadable answers), fichero-server/tests/unit/llm/test_mlx_fit_estimate_5641.py (extended: a measured peak replaces the estimate)
- Depends on: 2.1
- Size: M

### Stage 3 — The page a person reads

#### Step 3.1 — Columns read one after the other (#6823, #6080)
- Behaviours: `readers.page.columns-are-read-one-after-the-other`
- Tests: fichero-server/tests/unit/media/test_layout_order.py (extended with the three measured page layouts as box fixtures: line-by-line across two columns, half a column at a time, right-to-left columns)
- Size: M

#### Step 3.2 — Page-level OCR models read the page; the prompt names the material; Apple's card says what it reads (#6826, #6824, #5980)
- Behaviours: `readers.kinds.page-reader-reads-the-page`, `readers.kinds.prompt-names-the-material`, `readers.kinds.apple-vision-says-what-it-reads`, `readers.vlm.asked-the-way-it-reads-best`
- Tests: fichero-server/tests/unit/recipes/test_bakeoff_granularity_5722.py (extended: a page reader's request is one page picture), fichero-server/tests/unit/llm/test_line_reader_refusal.py (extended: the prompt for print says print)
- Depends on: 2.2
- Size: M

#### Step 3.3 — The corpus measure in the perf suite: CER on lines and page, order kept, seconds a page, peak memory per script and reader (#6865, #6823)
- Behaviours: `readers.page.order-is-scored`
- Tests: `test_readers_corpus_measure_perf.py` in fichero-server/tests/perf/ (to write) (run on purpose, not in a gate: needs the corpus on the test machine; writes the baseline the steps above are judged against)
- Depends on: 3.1
- Size: M

### Stage 4 — Line readers off this Mac: given lines, PyLaia, its language model, fine-tuning (owner 2027-01-02, #9668; AFTER Stage 0 of `compute/hpc-runner-acenet.md`)

Small steps, tests first, in this order. Steps 4.1 to 4.3 need no PyLaia. Every step runs against fakes; the real
runs are one Hugging Face Job and one attended cluster run at the end of 4.5 and 4.7.

#### Step 4.1 — The setting reaches the provider (#9665)
- Behaviours: `readers.kinds.thinking-mode-reaches-the-provider`
- Tests: test_thinking_mode_reaches_the_provider_9665.py (to write), fichero-server/tests/unit/llm/test_reading_reasoning_8297.py
- Size: S
- Files: `workflows/tools/vision_base.py`, `workflows/tools/llm_base.py`, `llm/reasoning_policy.py`
- Done when: a step set to medium sends the provider's medium effort, off sends the least, and a model with no reasoning switch gets the written preamble only.

#### Step 4.2 — One table of reader kinds, with no change in what is read (#9668)
- Behaviours: `readers.kinds.one-place-says-how-a-kind-reads`
- Tests: test_one_reader_table_9668.py (to write), fichero-server/tests/unit/recipes/test_trocr_runs_here_5981.py, fichero-server/tests/unit/recipes/test_bakeoff_contenders_5660.py
- Size: M
- Files: a new table module beside `llm/trocr_runtime.py`; its callers `workflows/tools/vision_base.py`, `training/evaluation.py`, `recipes/bakeoff.py`, `recipes/where_it_runs.py`, `llm/kraken_runtime.py` (`recognition_spec`)
- Done when: Kraken and TrOCR read the same fixture lines as before, through the table, and no other module compares a reader's kind to a name.

#### Step 4.3 — A reader off this Mac reads the given lines; the comparison takes a remote candidate (#9668)
- Behaviours: `readers.remote.reads-the-lines-it-is-given`, `readers.remote.comparison-scores-a-remote-reader`
- Tests: test_remote_reads_given_lines_9668.py (to write), test_comparison_scores_a_remote_reader_9668.py (to write), fichero-server/tests/unit/remote_read/test_read_at_scale_job.py
- Depends on: 4.2
- Size: M
- Files: `remote_read/package.py`, `remote_read/runner.py`, `remote_read/job.py` (`land_shard`), `training/evaluation.py`, `models/compute_requests.py`
- Done when: a package carries the project's lines, the job reads exactly those, the text lands on the same line ids, and the comparison shows a row for a candidate read as a remote job.

#### Step 4.4 — PyLaia is found with where it runs (#6398)
- Behaviours: `readers.discovery.pylaia-and-trocr-are-sources`
- Tests: test_pylaia_is_a_discovery_source_6398.py (to write), fichero-server/tests/unit/recipes/test_pylaia_is_listed_as_unrunnable.py (its wording changes by ruling)
- Depends on: 4.2
- Size: S
- Files: `recipes/discovery.py`, `recipes/where_it_runs.py`
- Done when: a PyLaia model found on the Hub has a card that runs on Hugging Face Jobs and a bound cluster, with its line height and whether it ships a language model, and says why not on this Mac.

#### Step 4.5 — PyLaia reads the given lines on Hugging Face Jobs and on the cluster (#5985, #9668)
- Behaviours: `readers.pylaia.reads-remotely-only`
- Tests: test_pylaia_reads_given_lines_remotely_9668.py (to write)
- Depends on: 4.3, 4.4
- Size: M
- Files: `remote_read/runner.py` (a PyLaia reader), a job script with its own Python for Hugging Face Jobs, a second image recipe under `fichero-server/docker/` for the cluster, `remote_read/package.py`
- Done when: a PyLaia step reads given lines through a fake `laia` in tests, then once for real on Hugging Face Jobs on public test pages; this Mac refuses it in words.

#### Step 4.6 — The language model: built from checked text, on the step, compared with and without (#9668)
- Behaviours: `readers.pylaia.decodes-with-a-language-model`, `readers.pylaia.language-model-is-compared-on-held-out-lines`
- Tests: test_pylaia_language_model_9668.py (to write)
- Depends on: 4.5
- Size: M
- Files: `training/line_pairs.py` (the text export, held-out pages left out), `remote_read/runner.py` (build and decode), `training/landing.py` (the language model's card), `training/evaluation.py` (two rows)
- Done when: the exported text holds no held-out line, the model's card has its five facts, and the comparison's two rows decide whether the step uses it.

#### Step 4.7 — Fine-tuning off this Mac: PyLaia and its language model, PP-OCRv6 (#9668)
- Behaviours: `readers.pylaia.is-fine-tuned-remotely`, `readers.ppocr.is-fine-tuned-remotely`
- Tests: test_pylaia_fine_tune_is_remote_9668.py (to write), test_ppocr_fine_tune_place_9668.py (to write), fichero-server/tests/unit/training/test_training_job.py
- Depends on: 4.6
- Size: M
- Files: `training/job.py` (a PyLaia card), a PyLaia trainer script beside `training/hf_kraken_train.py`, `training/hf_jobs.py`, `remote_read/slurm_target.py`, `models/compute_requests.py`
- Done when: a PyLaia fine-tune is refused for this Mac and lands from a fake Hub and a fake login with its held-out score; a PP-OCRv6 base on a cluster trains at a batch its GPU holds.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | — (the rows render what the engine serves; the Models and Compute rows are `ui/models-and-compute-window.md`'s) | — |
| Backend (pytest) | y | the reader per script from the cards; memory on the card and in the guard; the recommendation among free readers; every pin has a family; the whole-page figures; the order of columns | the files named in the build order |
| MCP | y | `fichero_models_catalog` carries a card's measurements and memory; `fichero_check_*` carries the three figures | `fichero-mcp/tests/test_mcp_generated.py` |
| Perf (run on purpose) | y | the corpus measure itself: CER on given lines, of the page, order kept, seconds and peak memory per script and reader, kept as a baseline that a model or rule change is compared with | `fichero-server/tests/perf/` (to write; the scripts of 2026-11-19 and 2026-11-20 are the start) |

## Decisions

- 2026-11-28 manager: Deleted overlay_report.py (Kraken lines drawn beside Apple Vision boxes and scored on the same pages): the comparison lives on as Compare Readers, but the scored, drawn overlay as a repeatable check does not; it is the natural test for Find Lines' missing measure (4.7). Put a line in source/readers.md (milestone readers-measured), Phase 3. (moved from the master plan of 2026-11-28, §15.2, #8514)
- 2026-12-13 owner: Stage 0 comes first and makes the comparison of readers work from its button to a changed step, with the measures by name (Steps 0.1 to 0.6); Steps 1.4 and 1.5 make the readers offered follow the chosen languages and scripts by one rule, with no case written for a named language or script. (moved from the old build order, §In order, #8514)

## Open questions for the owner

1. **Nastaliq.** The ruling of `models-chains-and-projects.md` section 8b says a nastaliq hand gets "needs a model" and
   no naskh reader in its place. PP-OCRv6 is not a naskh reader and measures 6.3% on nastaliq print and 18% on a
   nastaliq hand. Recommended: its card lists `Aran` with those figures, the row in 8b is amended, and the bake-off
   decides.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: 30% CER on the corpus for the script and material, shown with the figure. **The bar for "no reader reads this yet".** Recommended: 30% CER on the corpus for the script and material, shown
   with the figure; under it the reader is proposed, over it the train path is proposed first and the reader is
   offered as a draft to correct.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Which policy ranks.** Recommended: `layout-insensitive` stays the default; a project whose checked text is in
   the CATMuS convention ranks by `catmus-as-written`; the row always shows both.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the winner and the runner-up only. **The whole page in the bake-off** costs a line-finder pass per page per finder (seconds each). Recommended: on by
   default for the winner and the runner-up only.

5. **PP-OCRv6 on this Mac** (asked 2027-01-02, #9668). The issue says fine-tuning for PP-OCRv6 runs on Hugging Face
   Jobs or ACENET, "never on this Mac". Training a Kraken reader on this Mac is built and takes a PP-OCRv6 base
   (`training/local.py`). Recommended: PyLaia is refused on this Mac (it cannot run here at all); a PP-OCRv6 base stays
   allowed here but is never the default place, as `compute.tune.local-mlx-shown-never-default` already rules.
6. **Where the language model is built** (asked 2027-01-02, #9668). Recommended: in the same job that reads or
   trains, from a text file the Mac exports, because KenLM is not bundled and the file is small; the Mac keeps the
   model and its card.

## Open questions

- Deleted bbox-lab/lab2.py: the enlarged-crop second pass and the overlapping strips have no spec line; their measured results went with the file. One GAP line each in source/readers.md if the numbers still matter, otherwise record that they were tried. (asked 2026-11-28 in the master plan of 2026-11-28, §15.2; moved #8514)
