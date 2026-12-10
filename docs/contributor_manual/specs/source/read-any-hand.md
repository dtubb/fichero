# Read any hand — a blind, held-out proof that a reader on a Mac reads historical hands as well as the best of the field, and knows when it is wrong — Design Spec (#5441, #5338, #7362)

> Milestone: read-any-hand
> Spec: source/read-any-hand.md
> Manual: TBD — a "How well is this hand read" section: what the two figures mean (how many corrected lines a hand needs,
> and what share of lines can be trusted unseen), what the four confidence bands in the Reader are, why some of a person's
> corrected pages are kept aside and never trained on, what the Train offer's curve promises, and what "other pages in
> this hand" and "the hand suggests these years" rest on.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-09** (rewritten in the template's form from the draft of
> 2026-11-21, on the owner's direction of 2026-12-09; the owner approves). One of two flagship goals that run in
> parallel; the other is `kg/reconstruct-the-record.md`. Code facts read from `origin/integration` 4e3fcbf32f, file and
> function; the field's figures are in "Numbers to beat", each with its source and whether the source page was read.
> A COMPANION of `source/readers.md` (which reader a script starts with, the bake-off's rows, the "Measured" tables),
> `source/ground-truth.md` (what counts as truth), `source/checking.md` (verdicts),
> `compute/training-and-evaluation.md` (the one scorer, held-out pages, the training window),
> `compute/distillation.md` (the loop, the gate, the cascade) and `compute/correct-measure-distil.md` (the contract every
> machine step fills; same milestone, built first). This file owns FIVE things: the headline claim and how it is proven;
> the blind-hands benchmark; the two figures per hand; calibration; and, beside the claim, what the hand alone says about
> who wrote a page and when. It does not restate the lines those specs own: it cites them, and "Lines this spec amends"
> says which it changes.
> Tags: **[OK]** built and pinned by a test · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
> **[BROKEN]** built and contradicting the line · **[PROPOSED]** waits on an owner's answer. Every non-[OK] line cites
> an issue; the Build order's step headings carry the issue each step is worked under.

## Intent (the design)

**What a historian gets.** A historian with pages in a hand no model has seen corrects about fifty lines and gets a
reader that is useful on that hand, on their own Mac, and that says word by word how far to trust it. They do not need
a perfect transcript. They need to know which seven lines in ten they can cite without looking, and which three to look
at. Until this works, names, statements, links and search are computed on noise: `source/readers.md` measured 3 to 5%
error on given lines becoming 26 to 90% for the page when columns interleave or lines are found in pieces, and the best
local reader on an early-modern notarial hand at 41 to 64%.

**The ambition (owner, 2026-12-09, paraphrased).** The earlier comparison with protein structure prediction was about
the size of the result, not its particulars. The aim is a result that people who work on handwritten text recognition,
in archives and in the digital humanities would find astonishing: top of the field, measured against the best public
work, and proven in a way that field accepts. This spec says what that result is, how it is proven, and the small steps
that get there.

**The headline claim.** On a blind benchmark of historical hands, split by manuscript, spanning at least five
centuries, six languages and three scripts, that no model, prompt or threshold was tuned on, and a third of which has
never been on the web:

> a reader that runs entirely on one Mac, taught a hand from at most 400 lines a person corrected, reads whole pages
> of that hand as well as or better than the best public specialist model and the best cloud model read the same
> pages, tells the person which lines it has right with a confidence that is true, and uses what the archive repeats
> (the same hand, the same formulae, the same names) as a constraint, with every figure from pages held out before
> anyone looked.

The claim has five parts. Each is a number with a threshold, each is reported as met or not met by the claim round
(`hands.claim.five-parts-each-met-or-not`), and a part that is not met is published as not met.

| Part | What is claimed | Threshold (on the report half of blind held-out pages) | What it is set against |
|---|---|---|---|
| 1. Few lines | a hand is learned from few corrected lines | whole-page character error as written at or under 10% with 50 lines on half the hands, and at or under 5% with 400 lines on three hands in four | about 11% on whole pages of unseen sources for the best specialist model with no training on the hand, and 10,000 words of ground truth per hand as the field's guidance ("Numbers to beat", rows G2 and F1) |
| 2. Against the field | the local reader is as good as the best there is | at 400 lines, error at or under that of (a) the best public specialist model for the script and (b) the best cloud model, asked both with no examples and with the same lines as examples, on the same pages by the same scorer, beyond the noise band; and on public benchmarks, by their own protocol, at or under the best published figure | rows B, G and V |
| 3. It knows | the confidence is a probability | expected calibration error of the word probability at or under 0.05 on every hand; trusted coverage (lines accepted unseen at 2% error or less) at or over 70% as the median over hands | no public reader reports this on historical hands (rows C) |
| 4. On a Mac | private and at archive scale | every figure of parts 1 to 3 from a Mac with 24 GB, no page leaving it; at most 7.5 seconds a page (80,000 pages in a week on one Mac) and at most 16 GB at peak | cloud services and GPU clusters (rows V, G) |
| 5. The archive constrains | redundancy is used and measured | with the nearest known hand, the corpus's own names and formulae and a second reader switched on, page error falls by a fifth or more, and errors on names by three in ten or more, against the same reader with them off | no public system reports it |

The unsolved part is not reading as such: frontier cloud models now read many well-represented hands well. What the
field has not shown together is reading that is few-shot, private, calibrated, honest about what is on the page
(nothing invented, nothing silently modernised), measured on whole pages of hands nobody trained on, and cheap enough
to run over an archive. Parts 1 to 5 are that, stated so they can fail.

**Beside the claim: what the hand says about who and when.** The same vectors that start a new hand from its nearest
known hand also say that two pages years apart were written by one scribe, and bound when an undated page was written.
These are not the headline (the headline is reading), but each is a result an archivist asks for by name, each has
public work to be measured against, and each is cheap once the hand index exists: the same scribe, proposed with the
evidence shown (section K), and the hand's part of a date, as an interval with reasons (section L). The people and
offices part of dating is `kg/reconstruct-the-record.md`'s.

**Where it lives.** The benchmark and the claim round: `scripts/blind_hands/` and its tests under
`fichero-server/tests/unit/scripts/`. The held-out draw and calibration: `training/held_out.py`,
`training/calibration.py`. The scorer: `training/evaluation.py`. The bands in the Reader:
`fichero/fichero/Models/Training/ReaderConfidenceBands.swift`, `ReaderLinesView`. The hand index, the scribe sets and
the date interval do not exist yet.

### Rulings this spec rests on (owner; paraphrased)

1. **Two flagship goals, in parallel** (2026-11-21). Read any hand and Reconstruct the record. Neither waits for the
   other; each has its own check set and its own Stage 0.
2. **Ground truth is what people correct as they work** (2026-11-21). No paid palaeographer. A page a model
   transcribed and a person then corrected by hand is ground truth. Where no person has checked a page, a frontier
   model's reading may stand in, and is labelled as that.
3. **The held-out split stays honest** (2026-11-21). One in ten of a person's decisions is set aside, silently, and
   never trained on; per page for readings, per decision for names, pairs and claims.
4. **Measurement first** (2026-11-21, 2026-11-28). The benchmark and calibration are a standing lane; in the roadmap's
   Phase 3 only the measurement steps of this spec run, and its product steps wait for the reader's basics.
5. **The ceiling run** (2026-11-21). Open-licensed pages may be read once by a frontier cloud model, under a cap of
   25 USD that a script enforces.
6. **What is shared** (2026-11-21, 2026-11-22). Adapters may be reused across projects by consent; lines only from
   openly licensed material; no score board is published. Open question 1 asks whether the claim round's report is a
   different thing from a board.
7. **A figure needs enough behind it** (2026-11-22). A figure is shown only after 100 held-out decisions, or 5
   held-out pages in each half; below that the line says "not enough checked yet" and shows no number.
8. **The ambition** (2026-12-09). A field-changing result, measured against the best public work; the same scribe and
   the hand's part of dating sit beside the headline, which stays on reading.

## Prior art / best practices (what the field has, and what it has not)

- **Blind, community-scored rounds.** Structure prediction changed when a fixed blind test, scored by one method and
  rerun each round, stood beside a growing public set of solved cases. HTR has competitions (the ICDAR and ICFHR
  series) and shared ground truth (HTR-United, CATMuS), and no standing blind test of unseen hands. We adopt the
  blind round: a hand is scored once, before anyone tunes on it, and the protocol is committed before the round.
- **A model that reports its own reliability.** Per-unit confidence changed daily practice more than mean accuracy
  did. Calibration here is the standard kind: temperature scaling (Guo et al. 2017) or isotonic regression on held-out
  data, reported as expected calibration error with a reliability table, and used as a risk-coverage curve (selective
  prediction, El-Yaniv and Wiener 2010). HTR tools show a confidence; none we found publishes its calibration on
  historical hands.
- **HTR practice.** Transkribus and eScriptorium train a model per hand or per collection from thousands of words of
  ground truth; Kraken fine-tunes a base model; CATMuS and HTR-United publish hands with their licences and
  transcription guidelines. We adopt per-hand adaptation on a strong base, the ALTO and PAGE formats and the
  HTR-United catalogue (`recipes/htr_united.py`), and we measure adaptation as a curve against lines corrected, which
  those tools do not report.
- **Large vision-language models.** Since 2024 general models read many historical hands without training, and the
  published comparisons report the same faults: invented text, modernised spelling, expanded abbreviations, dropped
  lines, and no usable confidence. We adopt them as teacher and as the baseline to beat, and we count those faults
  apart from character error (`hands.metric.invented-and-dropped-lines-counted`,
  `hands.metric.as-written-is-the-headline`).
- **Splits by manuscript.** Lines of one page, and pages of one manuscript, share a hand, ink and scanner; a split by
  line flatters every model. HTR-United's guidance and `kg.teach.one-set-three-writers`
  (`kg/kg-confidence-and-provenance.md`) split by volume; so does this benchmark.
- **Writer retrieval and dating from script.** Writer identification is an established task with public benchmarks
  (the ICDAR 2017 Historical-WI set) and so is dating from letterforms (the Medieval Paleographical Scale; work on
  papyri and on the Dead Sea Scrolls). Both report retrieval scores or an error in years; the dating literature's own
  warning is that a single mean error hides how wide the honest interval is. We adopt the descriptors, report an
  interval with its measured coverage, and always show the pages the answer rests on.
- **What we do differently, and why.** The whole page, not given lines, is the headline grain, because a person reads
  pages. The error is on the text as written. Every figure names its reference kind and its count. A third of the
  blind hands has never been public, because a general model may have seen any page that is on the web. And the
  archive's own redundancy is an input, measured by switching it off.

### Numbers to beat

Read on the web on 2026-12-09. "Read" means the source page itself was read; "snippet" means the figure comes from a
search result or a secondary table and must be checked on the source before it goes in the committed table
(`hands.claim.numbers-to-beat-are-committed`). Figures on given lines, on whole pages, on seen and on unseen hands are
different things and are never compared across those lines. CER is character error, WER word error.

| Row | What | Figure | Grain | Source | Read? |
|---|---|---|---|---|---|
| B1 | IAM (modern English), TrOCR-Large | 2.89% CER | given lines, writers' split | codesota.com/benchmark/iam | read |
| B2 | IAM, DTrOCR | 2.4% CER | given lines | survey, arXiv 2502.08417 | snippet |
| B3 | READ 2016 (early-modern German council minutes), HTR-VT | 3.9% CER, 16.5% WER | given lines | arXiv 2409.08573 | read |
| B4 | READ 2016, DAN | 3.43% CER | whole page, reading order included | arXiv 2203.12273 | read |
| B5 | RIMES 2009 (modern French), DAN | 4.54% CER | whole page | arXiv 2203.12273 | read |
| B6 | ICFHR 2014 Bentham (18th-century English), competition winners | 5.0% CER restricted track, 2.9% unrestricted | given lines | ICFHR2014-HTRtS competition report | snippet |
| B7 | Rodrigo (Spanish, 1545), best listed | 1.3% CER, 7.0% WER | given lines, one writer | a secondary leaderboard | snippet |
| B8 | CATMuS Medieval (about 160,000 lines, 200 manuscripts, 10 languages, 8th to 16th century), fine-tuned TrOCR and Kraken baselines | about 3.5 to 3.7% CER | given lines, in-domain validation | zenodo.org/records/10066219; arXiv 2503.22513 | snippet |
| G1 | Transkribus Text Titan I, the vendor's own validation data | 2.95% CER | given lines, hands like the training data | transkribus.org/models/the-text-titan-i-super-model | read |
| G2 | Transkribus Text Titan I ter, 2,000 pages from about 9,000 archival sources held out of training, 13 languages | 10.8% CER handwritten (Dutch 7.2, German 8.6, French 9.1, English 11.5); 3.9% print | whole page, unseen sources, no training on the hand | transkribus.org/blog/new-text-titan-i-ter-and-how-it-compares-to-chatgpt-gemini-and-other-llms | read |
| G3 | The same benchmark, Gemini 2.5 Flash | 35.0% CER handwritten | whole page, no examples | the same page | read |
| G4 | This project, `source/readers.md` "Measured" (2026-11-20): the best local reader on ten scripts | 1.5 to 12.7% on eight scripts; 41 to 64% on the notarial hand; 57% on Greek minuscule | given lines (41% is the whole page) | `source/readers.md` | ours |
| V1 | 50 pages of English hands, 1761 to 1827, 33 hands, not public (Humphries et al. 2024): Claude 3.5 Sonnet; Transkribus; Gemini 1.5 Pro; GPT-4o | 7.3%; 8.0%; 8.5%; 11.0% strict CER (5.7; 6.6; 6.7; 9.0 ignoring case and punctuation) | whole page, no examples | arXiv 2411.03340 | read |
| V2 | The same 50 pages, 2026: Gemini 3 Pro; Claude Opus 4.5 | 1.67%; 4.28% strict CER (0.69; 2.53 ignoring case and punctuation); 4.42%; 9.03% strict WER | whole page, no examples; one language, a test set its author holds, not peer reviewed | generativehistory.substack.com/p/gemini-3-solves-handwriting-recognition | read |
| V3 | CHURRO-DS (99,491 pages, 155 corpora, 46 language clusters, 22 centuries): Churro, a 3B open model fine-tuned; Gemini 2.5 Pro; Gemini 3 Flash; Qwen3-VL 8B; olmOCR | 75.7; 71.6; 73.9; 61.5; 54.6 (handwritten alone: Churro 70.1) | whole page, normalised Levenshtein similarity, higher is better, not 1 minus CER | arXiv 2509.19768; history.genie.stanford.edu | read |
| V4 | Faults of general models on historical hands: modernised spelling, expanded abbreviations, plausible words for illegible ones, dropped lines; most of Gemini 3's remaining errors are of the first two kinds | reported, not scored by CER | — | arXiv 2411.03340; the V2 page; arXiv 2502.01205 | read |
| F1 | Ground truth the field asks for per hand | about 5,000 words for print, 10,000 words or more for a hand | vendor guidance | transkribus.org/blog/how-to-train-a-text-recognition-model-in-transkribus | read |
| F2 | Fine-tuning a line reader on N lines of a new hand | about a quarter less error at 16 lines, about half at 256 | given lines, relative to the base | arXiv 2302.06308 | snippet |
| C1 | Calibration of OCR confidence (print; commercial better than open) | expected calibration error reported; none found for historical hands | — | arXiv 2409.04117 | snippet |
| H1 | Two expert transcribers on the same medieval pages | 1.6 to 4.5% CER between them (2.6% pooled) | given lines | arXiv 2611.08091 | snippet |
| W1 | Writer retrieval, ICDAR 2017 Historical-WI (3,600 pages, 720 writers) | 82.6% mean average precision, 91.9% nearest-page accuracy (83.1% with reranking) | page retrieval | arXiv 2409.00751 | snippet |
| D1 | Dating from script, Medieval Paleographical Scale (Dutch charters, 1300 to 1550) | mean error 7.9 years with writers seen, 14.9 years with writers unseen | per page | He et al., Pattern Recognition (ai.rug.nl/~sheng/PRdating.pdf) | snippet |
| D2 | Dating from script elsewhere: Greek papyri; Dead Sea Scrolls against radiocarbon | about 55 years; 27.9 to 30.7 years | per manuscript | arXiv 2408.07779; PubMed 40465545 | snippet |

What the rows say. On hands like its training data the field reads given lines at 2 to 5% (B, G1). On sources nobody
trained on, the best published specialist figure for whole handwritten pages is about 11% (G2), and that is the figure
part 1's "5% at 400 lines" and "10% at 50" are set against, with F1's 10,000 words as the field's price for doing
better. The best cloud figure is 1.7% on English hands of 1761 to 1827 (V2), a language and period those models have
read a great deal of; on a wide historical set the best systems are far from solved (V3), and no source found reports a
general model on an early-modern Spanish notarial hand. Part 2 is therefore hardest on well-represented hands and most
open on the rest, and the claim report gives it per hand. Two experts differ by 1.6 to 4.5% (H1): a figure at or under
5% is at the edge of what two people agree on, and where two people have transcribed the same held-out pages the
report gives their disagreement beside the reader's error. No blind, leak-free, many-century benchmark with a public
protocol exists (the nearest are V3's set, whose authors say they cannot rule out exposure to closed models, and V1's,
which is small and private); building one is itself part of the result.

## What exists today (read 2026-12-09)

- **One rule for truth.** `models/segments.py` `made_by_a_person`, read by the bake-off, the evaluation and the person
  training set (`truth.rule.one-function`). The line-grain mark is not built (`truth.mark.on-a-reading`, #4947).
- **One scorer.** `training/evaluation.py` `score_page` and `judge_page` under four named policies (`diplomatic`,
  `layout-insensitive`, `lenient`, `accent-blind`); `training.eval.one-scorer` [OK]. It scores given lines; the whole
  page is `readers.bakeoff.the-whole-page-is-measured` (#6822).
- **The benchmark's parts, and no benchmark.** `scripts/blind_hands/` holds the manifest loader and its guards, the
  nested seeded subsets of the learning curve, trusted coverage, the blind ledger and the ceiling run with its cap,
  each with tests. The committed manifest lists no hand, the price table prices no model, and nothing runs a round.
  The "Measured" tables of `source/readers.md` are one review, three pages a script, run once.
- **The held-out draw.** `training/held_out.py`: a person's first reading on a page draws it, one page in ten, by a
  hash and a per-project salt; `is_held_out` is asked by the Kraken, vision and region sets and the reasons job;
  `decision_draw` does the same per decision for the knowledge graph's check set; `half_of` cuts held-out pages in two.
- **Calibration.** `training/calibration.py` pools a Kraken reader's character confidences to the word and the line,
  fits temperature scaling or isotonic regression on the fit half and measures on the report half; the evaluation job
  writes the row on the reader's card; `GET /api/segments/{id}/readings` gives each word its probability and band; the
  Reader's Lines mode tints the words. Vision readers have no confidence fitted.
- **Training.** Kraken readers train on this Mac (`training/local.py`) and on Hugging Face Jobs
  (`training/hf_kraken_train.py`); a vision-language LoRA student trains from line pairs and lands as an MLX model
  (`training/hf_vision_lora_train.py`, `training/mlx_landing.py`); `training/gate.py` and `training/cycle.py` adopt a
  trained reader only past the project's noise band. The trained reader is per project, not per hand.
- **Two readers compared, on request.** `GET /api/documents/{page_id}/disagreement`
  (`api/routes/document/compare_readings.py`); nothing stores or fits the agreement.
- **Hands are records, not vectors.** `models/hands.py` and `api/routes/document/hands.py` keep the hands a person
  names (`source.hand.*`, `source/readings-and-apparatus.md`). There is no line-picture embedding, no hand index, no
  writer retrieval and no date from script; `workflows/tools/classify_script.py` asks a model for a script label.
- **A cloud cap and one egress gate** (`recipes/cloud_cap.py`, `llm/egress.py` `require_project_yes`); neither knows a
  page's licence, which is why the ceiling run has its own refusal.

## The design

### The benchmark: blind hands, in three tracks

A **hand** is a set of pages in one writer's or one workshop's script, from manuscripts that can be told apart. The
benchmark is a versioned manifest of hands. Each hand has an **adaptation pool** (pages whose corrected lines a model
may learn from, up to 400 lines) and **held-out pages** (never seen by a model, a prompt or a threshold), and the two
never share a manuscript. The manifest holds ids, licences and counts, never pixels or text.

| Track | What is in it | Why it is there | May it leave the Mac |
|---|---|---|---|
| Public | hands from public benchmarks, under their published splits | so a figure sits beside the literature's, by the benchmark's own protocol | yes, where the licence is open |
| Open blind | open-licensed hands from HTR-United and library collections that no round has scored | the claim's main evidence; anyone can rerun it | yes |
| Private | hands that have never been on the web, on the Macs their pages are on | a general model cannot have seen them; the leak-free part | never; listed in a second manifest that is not committed |

The claim round needs at least 24 hands: at least 8 in each track, at least five centuries, six languages and three
scripts between them, with the early-modern notarial hand among them because nothing reads it today.

Per hand and per configuration (a base reader, an adaptation method, what of the archive's redundancy is on), a round
reports: the page error at 0, 50, 100, 200 and 400 corrected lines; lines-to-target at 10% and 5%; expected calibration
error; the risk-coverage curve and trusted coverage at 2%; invented and dropped lines; seconds a page and peak memory.
A new hand is added each quarter and scored once before anyone tunes on it.

### How the claim is proven

1. **Registered first.** The hands, the tracks, the configurations, the five thresholds, the scorer's policy and the
   seed are one committed file before the claim round runs; the round refuses a protocol changed after its first row.
2. **The field on the same pages.** The public specialist models and the cloud model are run on the same held-out
   pages and scored by the same scorer; the cloud model reads only the open tracks. The numbers quoted from papers are
   a committed table with sources, shown beside ours and never mixed with them.
3. **Both grains.** A public benchmark is scored by its own protocol (given lines, its normalisation) so the figure
   compares, and as a whole page beside it.
4. **As written.** The headline error is on the text as the page has it; a reading that expands an abbreviation or
   modernises a spelling is wrong at this grain, and the normalised figure is shown beside it.
5. **Ablated.** Each use of the archive's redundancy is switched off in turn, on the same pages.
6. **Rerun by anyone.** The open tracks rerun from the manifest by one command on a Mac, with the model ids and seed.

### Ground truth

The reference for a page is a person's word about it. Who the person is does not matter, and neither does what they
started from: a model's transcription that a person corrected line by line is a person's page once every line was
corrected or confirmed. This is `source/ground-truth.md`'s one rule, with no second rule here. Where no person has
checked a held-out page, a frontier model's reading may be the reference; the figure is then called *agreement*, never
error, and is never averaged with person-checked figures. No part of the headline claim rests on agreement.

### The held-out split

- **In the benchmark**, by manuscript, fixed in the manifest.
- **In a working project**, one in ten of a person's decisions is set aside as they work, silently. For readings the
  draw is per page, the first time a correction lands on it; every line of a held-out page is held out. The draw is a
  hash of the page's id and a per-project salt, so it is stable, repeatable and cannot be steered.

Held-out pages are cut in two by the same hash: a **fit half**, on which calibration and thresholds are fitted, and a
**report half**, which nothing is fitted on and every published figure comes from.

### Calibration

A reader gives a confidence per character. It is pooled to the word and the line, mapped to a probability by a fit on
the fit half, and shown as four bands. "90%" must be right nine times in ten on this hand; the calibration error is
shown beside the fit, and a model whose error is over the project's limit is not routed on
(`distill.cascade.calibrated`). Agreement between two independent readers (a line reader and a page-level vision
model) is a second signal, fitted the same way. The figure then travels: it is question 2 of
`kg/kg-confidence-and-provenance.md` ("is the page read right?") and caps what rests on the line
(`record.confidence.capped-by-the-reading`).

### The model, on our hardware

What structure prediction exploited was that other sequences constrain this one. The archive's equivalent is
redundancy: the same scribe, the same legal formulae and the same few hundred names recur thousands of times. In
order of cost: per-hand adapters on the measured-best base; a hand index that starts a new hand from its nearest known
hand rather than from a script label; the corpus as context (rescoring a reader's candidates with the project's own
accepted formulae and names); two independent readers compared; and, on a large-memory Mac, a page-level vision
student taught by a frontier teacher's checked output. Which of these earns its place is what Stage 0 measures and
part 5 of the claim reports.

### The measurement lane

Stage 0 is measurement and no product code: scripts that call the engine's own functions on a scratch library, and a
report. It answers four questions. (a) What do the learning curves look like at 0, 50, 100, 200 and 400 lines, for two
bases? (b) What is the ceiling: one frontier model on the open pages only, under 25 USD? (c) Is what is already stored
reliable: Kraken's line confidence against line error, and two-reader agreement against error? (d) Where does the
field stand on these same pages? **Go** if some configuration brings the notarial hand under 15% page error with 400
lines or fewer, and confidence separates right lines from wrong (AUROC 0.85 or better). If not, the report says which
failed, and Stage 2's order changes accordingly. After Stage 0 the lane stands: the benchmark reruns on every adopted
reader and every new base, as a job.

## Behaviours

"Engine" is the server and the scripts; a line that names the Reader, the Inspector, Models or the Train offer is
built in the Swift client after its engine part.

### A. The benchmark

- `hands.bench.manifest-is-fixed-and-versioned` — **[PARTIAL]** (#6966 → #7356) the benchmark is one manifest file
  with a version: per hand its script, period, licence, whether its pages may leave this Mac, the page ids of its
  adaptation pool and of its held-out pages, and the manuscript each page belongs to. A script refuses a manifest in
  which a manuscript has pages on both sides, a hand has no held-out page, or a page has no licence. The committed
  manifest lists open-licensed and non-commercial hands only; private hands are in a second manifest, read from
  outside the repository, and a guard refuses a commit that names one. A changed page list is a new version; figures
  of two versions are never shown in one column. *Test:* `fichero-server/tests/unit/scripts/test_blind_hands_manifest.py`
  (a manuscript on both sides refuses; a missing licence refuses; a private id in the committed file refuses).
  **Built:** `scripts/blind_hands/manifest.py` (`validate`, `load`, `check_committed`, `one_column`) with its guard.
  **Not built:** the hands. The committed `scripts/blind_hands/manifest.json` is version 0 with an empty list.
- `hands.bench.three-tracks-one-manifest` — **[GAP]** (#7356) every hand in the manifest is in exactly one of three
  tracks (public, open blind, private), and a public-track hand names the benchmark it comes from and that benchmark's
  split. The loader refuses a hand with no track, a public-track hand whose held-out pages are not the benchmark's test
  pages, and a claim-round manifest with fewer than 8 hands in a track or fewer than five centuries, six languages or
  three scripts in all, saying which count is short. *Test (to write):* test_blind_hands_tracks.py.
- `hands.bench.learning-curve-at-five-points` — **[PARTIAL]** (#5441 → #6967) per hand and configuration the round
  measures the page error with 0, 50, 100, 200 and 400 corrected lines from the adaptation pool. The subsets are
  nested (the 50 are among the 100, and so on) and drawn by a seed kept in the report, so two configurations learn
  from the same lines. A hand whose pool holds fewer lines than a point reports that point as "not measured: N lines
  in the pool", never as a number. The error is the whole page as a run produces it, scored by the one scorer
  (`training.eval.one-scorer`); the figure on given lines is kept beside it, as
  `readers.bakeoff.the-whole-page-is-measured` rules for the bake-off. *Test:*
  `fichero-server/tests/unit/scripts/test_blind_hands_curve.py` (nested subsets from one seed; a short pool gives
  "not measured"; a fake reader's known errors give the known curve). **Built:** `scripts/blind_hands/curve.py`
  (`nested_subsets`, `curve`). **Not built:** the caller that trains at each point and scores whole pages with the one
  scorer.
- `hands.bench.round-report-is-one-table` — **[GAP]** (#5441 → #6967) a round writes one machine-readable file and
  one page a person reads: per hand and configuration the five points, lines-to-target, trusted coverage, calibration
  error, seconds a page, peak memory, the reference kind and the manifest version, with the commit and the seed. It
  holds no page text and no line picture of a hand that may not leave this Mac. *Test (to write):*
  test_blind_hands_report.py (the table's columns; a private hand's row carries figures and no text).
- `hands.bench.blind-round-is-scored-once` — **[PARTIAL]** (#6968 → #7358) each quarter a hand is added whose held-out
  pages no configuration has been run on. Its first scoring is stamped blind with the commit it ran at; any later
  scoring of that hand is stamped "not blind", and only blind rows count in a published comparison. *Test:*
  `fichero-server/tests/unit/scripts/test_blind_round_once.py` (a second scoring of the same hand and version is
  stamped not blind). **Built:** `scripts/blind_hands/blind_round.py` keeps a ledger of scoring rows, stamps each by
  hand and manifest version, and `published` keeps the blind rows. **Not built:** a round writing its rows to the
  ledger (it waits on the round runner, `hands.bench.runs-as-a-standing-job`).
- `hands.bench.runs-as-a-standing-job` — **[GAP]** (#5441 → #7358) after Stage 0 a round is a job in the one job model
  (`ui/activity-pane.md`), started on purpose or when a reader is adopted or a base is added, resumable, with its
  report kept on the model's node beside its evaluations (`distill.eval.stored-on-the-model-node`). It never runs in a
  gate: it needs the corpus on the machine. *Test (to write):* test_blind_round_is_a_job.py.

### B. Ground truth for the benchmark

- `hands.truth.reference-is-a-persons-or-says-so` — **[GAP]** (#4947 → #7356) a held-out page's reference is the
  reading a person made or confirmed, by `made_by_a_person` and no other rule, whoever the person is and whatever
  text they started from: a model's transcription corrected by hand counts once every line of the page was corrected
  or confirmed (`truth.mark.on-a-reading`, `truth.mark.on-a-page`). Where no person checked the page, a frontier
  model's reading may be the reference; the row is labelled model-checked, its figure is called agreement
  (`distill.measure.against-people`), and it is never summed or averaged with person-checked rows. No figure depends
  on a paid expert, and no part of the headline claim is computed from a model-checked row. *Test (to write):*
  test_blind_hands_reference_kind.py (a model-checked page is never in a person-checked mean; a half-corrected page is
  not person-checked; the claim report refuses a model-checked row).
- `hands.truth.every-figure-says-its-reference` — **[GAP]** (#4947 → #7356) every figure this spec defines carries
  the count of person-checked and of model-checked lines behind it. A figure is shown only after 100 held-out
  decisions, or 5 held-out pages in each half (owner 2026-11-22); below that the line says "not enough checked yet" and
  shows no number. *Test (to write):* test_blind_hands_reference_kind.py.

### C. The held-out split in a working project

- `hands.heldout.one-in-ten-silently` — **[PARTIAL]** (#5441 → #6969) one in ten of a person's decisions is held out as
  they work (owner 2026-11-21: one in ten is chosen per page for readings, so a page's lines are never in both
  training and test; per decision for names, pairs and claims). For readings the unit is the page: the first time a
  correction lands on a page the engine draws from a hash of the page id and a per-project salt, and a page drawn
  held-out has every line held out, then and later. Nothing in the Reader marks it, asks about it or changes what the
  person can do with it. A page a person names as held out (`distill.eval.held-out-checked-pages`) stays so; a page any
  adopted model was already trained on is never drawn. This is the automatic picker
  `training.set.held-out-picked-across-folder` asks for, with the share ruled. *Test:*
  `fichero-server/tests/unit/training/test_held_out_one_in_ten.py` (1,000 pages give 100 within the binomial band; the
  same page draws the same way twice; a trained-on page is never drawn; no response of a correction route says which
  way it fell); `fichero-server/tests/unit/kg/test_check_set_held_out.py` (the draw per decision). **Built:** the draw
  on a person's first reading of a page and the draw per decision (`training/held_out.py` `draw_on_correction`,
  `decision_draw`). **Not built:** a check on the client that no view shows which way a page fell.
- `hands.heldout.fit-half-and-report-half` — **[PARTIAL]** (#5441 → #6969) held-out pages are cut in two by the same
  hash. Calibration, thresholds and the noise band are fitted on the fit half only; every figure shown or published
  comes from the report half only. With fewer than 5 pages in either half the figure is "not enough checked yet", with
  no number (owner 2026-11-22). *Test:* `fichero-server/tests/unit/training/test_calibration_fit.py` (a page is in one
  half, the same one every time; the fit never reads the report half). **Built:** `held_out.half_of`, used by the
  calibration fit. **Not built:** the report-half-only rule for every other figure (the evaluation's error, the
  noise band, the progress line) and the five-page floor. *Test to write:* test_held_out_two_halves.py.
- `hands.heldout.every-builder-refuses` — **[PARTIAL]** (#5441 → #6969) every builder of something a model learns from
  refuses a held-out page: the Kraken and vision training sets (built, `training.set.held-out-never-trained`), the
  YOLO set, the rescoring tables of section F, the hand index of section F, prompt examples, and a set packed for
  another place. One function answers "is this page held out" and a guard finds no builder that does not call it.
  *Test:* `fichero-server/tests/unit/training/test_every_set_builder_refuses_held_out.py`. **Built:**
  `training/held_out.py` `is_held_out`, asked by the Kraken and vision sets, the YOLO set and the reasons job, with a
  guard over `training/`. **Not built:** the rescoring tables and the hand index of section F, prompt examples (no
  builder in the engine), and a set packed for another place.

### D. The figures

- `hands.metric.lines-to-target` — **[GAP]** (#5441 → #6967) lines-to-target is the smallest number of corrected
  lines at which the page error on the report half is at or under 10%, and the same for 5%, interpolated between the
  measured points; where 400 lines do not reach it the figure is "not reached at 400 (N%)". *Test (to write):*
  test_lines_to_target.py (a known curve gives the known figure; a flat curve gives "not reached").
- `hands.metric.trusted-coverage` — **[PARTIAL]** (#5338 → #6970) trusted coverage is the largest share of the report
  half's lines, taken in order of confidence, whose pooled character error is 2% or less; the whole risk-coverage
  curve is kept beside it. A reader with no confidence has no trusted coverage, said as that. *Test:*
  `fichero-server/tests/unit/scripts/test_trusted_coverage.py` (a confidence that ranks perfectly gives the share of
  lines under 2%; a random one gives nearly none). **Built:** `scripts/blind_hands/trusted_coverage.py`. **Not
  built:** the caller that turns the scorer's output into per-line edits and characters, and the figure in a report.
- `hands.metric.as-written-is-the-headline` — **[GAP]** (#7357) the headline error of every figure in this spec is the
  scorer's `diplomatic` policy on the whole page: the text as the page has it, abbreviations unexpanded, spelling,
  accents, case and punctuation as written, under the transcription guideline the hand's ground truth names. The
  `layout-insensitive` and `lenient` figures are kept beside it and labelled (`training.eval.policies-named`); the gap
  between the as-written and the lenient figure is reported per reader as its normalisation rate, because a reader
  that silently modernises looks better under a lenient policy than it is. A hand whose ground truth expands
  abbreviations says so in its manifest row and is compared only with readers asked for the same. *Test (to write):*
  test_as_written_headline.py (a reader that expands every abbreviation scores worse as written than leniently, and
  the report shows both and the difference).
- `hands.metric.invented-and-dropped-lines-counted` — **[GAP]** (#7357) beside character error a round counts, per
  page and reader, the lines of the reading that match no line of the reference (invented), the reference lines that
  no line of the reading matches (dropped), and repeated runs, using the one scorer's line alignment; a looping, an
  unreadable and a too-short answer are failures, not readings (`readers.vlm.answer-that-runs-on-is-not-read`,
  `readers.vlm.unreadable-answers-are-counted`, `training.eval.not-read-is-not-100`). The claim's part 2 is met only
  where the local reader's invented and dropped lines are no more than the compared reader's. *Test (to write):*
  test_invented_and_dropped_lines.py (a reading with one made-up line and one missing line counts one of each and the
  character error is reported apart).

Reading order is scored by `readers.page.order-is-scored`; time and memory beside error by
`readers.bakeoff.time-and-memory-beside-error`. Those lines are theirs and are built in their steps.

### E. Calibration

- `hands.calib.stored-confidence-is-measured` — **[GAP]** (#5894 → #6970) Stage 0 measures what is already stored,
  with no fit: for each hand, the line confidence a Kraken reader wrote against that line's error, and the agreement
  of two readers against error, each as AUROC (right against wrong lines at 10% line error), a ten-bin reliability
  table and a risk-coverage curve. This is the measurement `source.recipe.certainty-is-calibrated` asks for. *Test (to
  write):* test_stored_confidence_reliability.py (the maths on made-up lines).
- `hands.calib.fitted-per-hand-and-shown` — **[PARTIAL]** (#5338 → #6971) a reader's character confidences are pooled
  to the word and the line and mapped to a probability by a fit on the fit half, per hand and reader (temperature
  scaling; isotonic from 500 lines up). The fit, its expected calibration error on the report half and its ten-bin
  table are kept with the reader's evaluation and shown on its card. A reading written after the fit carries the
  probability beside the raw figure, and a refit never rewrites a reading: it is a new mapping with its date. This is
  the fit `distill.cascade.calibrated` routes on. *Test:* `fichero-server/tests/unit/training/test_calibration_fit.py`
  (an over-confident fake reader is brought within 0.03; the fit never reads the report half);
  `fichero-server/tests/unit/training/test_evaluation_job.py` (the row on the card). **Built:**
  `training/calibration.py` pools a Kraken reader's character confidences (word: mean log-probability of its
  characters; line: mean of its words), fits temperature scaling below 500 fit lines and isotonic from 500, and
  measures the error and ten-bin table on the report half; below 20 fit lines no fit is made and the row says how many
  more lines are needed, and from 20 to 99 it is marked a small sample with its fitted range. The evaluation job
  writes the row on the reader's evaluation entry. **Not built:** the fit per hand (it is per reader), the card
  showing the row, and the vision readers' confidences.
- `hands.calib.four-bands-in-the-reader` — **[PARTIAL]** (#5338 → #6972) the Reader tints each word by one of four
  bands of calibrated probability (trusted, likely, unsure, not read), with the bands' bounds and this hand's
  calibration error in the legend; one key moves to the next unsure word and one to the previous; the tint is a layer
  that can be turned off and is never the only signal (a mark as well as a colour). A reader with no fit shows no
  bands and says why. *Test:* `fichero-server/tests/unit/api/test_reading_carries_its_probability.py`;
  `fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift` (band from probability; no fit, no tint).
  **Built:** `GET /api/segments/{id}/readings` gives a reading with character confidences `bands`: each word with its
  raw figure, its probability through the newest fitted word mapping on the reader's card and its band (trusted from
  0.95, likely from 0.80, else unsure; one table in `training/calibration.py`), with the fit's date, its error and the
  bounds; no fit gives `calibrated: false` and "not calibrated yet". The Reader's Lines mode tints each word, marks it
  with an underline, shows the legend, and View > Show Word Confidence turns the layer off. **Not built:** the
  next-unsure and previous-unsure keys, the tint on the Reader's page text, the card showing the fit row, and the one
  line that says the confidence could not be loaded. What the person sees is in section "What the person sees".
- `hands.calib.agreement-of-two-readers` — **[GAP]** (#5894 → #6973) where a line reader and a page-level vision
  model both read a page, their agreement per line (aligned by the one scorer) is stored as a second signal and
  fitted as the first is; the two are combined only by a fit on the fit half, never by a constant. A reading for the
  same page, model and prompt is reused, never run again. *Test (to write):* test_two_reader_agreement.py.
  **Not built:** the agreement is computed on request by `GET /api/documents/{page_id}/disagreement` and not stored; no
  fit takes it as a signal, none combines it with the first signal, and no reading is reused by page, model and prompt.

### F. The reader that learns a hand

- `hands.adapter.per-hand-on-the-measured-base` — **[PARTIAL]** (#5337 → #6974) a hand gets an adapter: the
  measured-best base for its script fine-tuned on the hand's corrected lines, trained on this Mac or another place
  (`compute.job.*`), measured on the report half and adopted only past the noise band
  (`source.train.adopt-only-past-the-noise-band`). Its card carries the base, the line count, the curve point it
  stands at and the calibration fit. *Test:*
  `fichero-server/tests/unit/training/test_adopt_past_the_noise_band_5700.py` (the adoption rule). **Built:** the
  adoption rule only: a trained reader is set on the read step when its CER on the held-out pages beats the
  downloadable reader's by more than the project's noise band (`training/gate.py` `verdict`, `training/cycle.py`).
  **Not built:** the adapter card (base, line count, curve point, calibration fit), choosing the measured-best base
  for a hand's script, and a per-hand adapter; the trained reader is per project. *Test to write:*
  test_hand_adapter_card.py.
- `hands.index.nearest-hand-starts-the-new-one` — **[GAP]** (#5341 → #6975) line pictures are embedded and a new
  hand starts from the adapter of the nearest known hand in the project (and, where shared, beyond it), not from its
  script label; the choice and its distance are on the reading's maker. The same vectors are
  `xcorpus.link.same-hand`'s and sections K and L's. No vector of a held-out page is in the index a reader is chosen
  from. *Test (to write):* test_hand_index_start.py (two fake hands; a page nearer the second starts from the second's
  adapter). **Not built:** line-picture embeddings, a per-project hand index, the nearest-hand choice and its distance
  on the reading's maker; a new hand is chosen by its script label.
- `hands.context.the-corpus-rescoring` — **[GAP]** (#5337 → #6975) a line reader's candidate readings are rescored
  with the project's own formulae and name list (`kg/project-gazetteer-and-names.md`), built only from text a person
  accepted and never from a held-out page; the rescored reading names the table's version, and the raw reading is
  kept. *Test (to write):* test_corpus_rescoring.py (a name on the list wins a tie; a held-out page adds nothing to
  the table).
- `hands.student.page-vision-on-a-large-mac` — **[PARTIAL]** (#5337 → #6976) a page-level vision student (a 7B-class
  model with a low-rank adapter) is trained on a large-memory Mac from a frontier teacher's readings that a person
  or a check passed (`distill.licence.teacher-terms`), asked by the page, and measured on the benchmark as any
  configuration is. *Test:* `fichero-server/tests/unit/training/test_vision_lora_trainer.py`,
  `fichero-server/tests/unit/training/test_vision_student_lands.py` (the line-pair student). **Built:** a
  vision-language LoRA student (Qwen3-VL 8B by default) trained on Hugging Face Jobs from line pairs and landed as an
  MLX model (`training/hf_vision_lora_train.py`, `training/mlx_landing.py`); its pairs are one line picture and the
  line reader's instruction. **Not built:** pairs of a whole page and its reading, training on a large-memory Mac, a
  check that the teacher's terms allow the readings as training data, and a benchmark run of the student. *Test to
  write:* test_vision_student_on_the_benchmark.py.

### G. In the Reader, the Inspector and the Train offer

- `hands.app.train-offer-shows-the-curve` — **[PARTIAL]** (#5440 → #6977) the Train offer says where the hand stands
  on its curve and what more lines should buy, from this hand's measured points or, before it has any, the nearest
  hand's: the count of corrected lines, the page error now, and the expected error after a named number more. An
  estimate is labelled as one. *Test:* `fichero-server/tests/unit/recipes/test_train_offers_5660.py` (the count).
  **Built:** a Train offer says how many more corrected lines or pages it needs before it is offered
  (`recipes/train_offers.py`). **Not built:** the offer's page error now, the expected error after a named number
  more lines, the nearest hand's points before a hand has its own, and the "estimate" label; no code reads a measured
  curve into the offer. *Test to write:* test_train_offer_curve.py.
- `hands.app.folder-says-its-trusted-share` — **[GAP]** (#5338 → #6977) a folder's Inspector says what share of its
  lines are in the trusted band at 2%, by reader; search matches an unsure word through its stored alternatives and
  marks the hit as resting on an unsure reading. *Test (to write):* test_trusted_share_of_a_folder.py.

The review queue ordered by what a correction would teach is `distill.queue.uncertainty-first` and is built in
`compute/distillation.md`'s order once `hands.calib.fitted-per-hand-and-shown` exists.

### H. Stage 0's fences

- `hands.stage0.no-product-code-scratch-only` — **[GAP]** (#5441 → #7356) Stage 0 adds scripts under
  `scripts/blind_hands/`, their tests and a report, and nothing else: no route, model, migration, recipe step or
  Swift file. Every script refuses to start unless the engine's base path is a fresh scratch directory it was given,
  so it can never open a person's library, and it calls the engine's own functions (the line finder, the readers, the
  one scorer), never a copy of them. *Test (to write):* test_blind_hands_refuses_a_real_library.py (no scratch path
  refuses; a path holding a library the script did not make refuses).
- `hands.ceiling.open-pages-only` — **[OK]** (#5368, #6978) the ceiling run sends a page to a cloud model only when
  its manifest row has an open licence and says the page may leave this Mac; a non-commercial or private hand refuses
  before any request is built, and the private manifest is never loaded by this script. The run goes through the one
  egress gate under a scratch project that said yes to the cloud. *Test:*
  `fichero-server/tests/unit/scripts/test_ceiling_open_pages_only.py` (a private row and a non-commercial row each
  refuse with no request made).
- `hands.ceiling.cap-is-enforced-by-the-script` — **[OK]** (#5368, #6978) the ceiling run has a cap of 25 USD that
  the script enforces: before each request it prices the request from a committed price table (an unpriced model
  refuses), adds it to a ledger file, and stops before the request that would pass the cap, exiting with "stopped at
  the cap: N of M pages read". The ledger survives a restart and counts every earlier run, so a rerun cannot spend
  the cap twice; a page already read by the same model and prompt is reused, never sent again; the actual cost
  returned by the provider replaces the estimate in the ledger. No flag raises the cap: it is a constant changed by a
  commit. *Test:* `fichero-server/tests/unit/scripts/test_ceiling_cap_stops_the_run.py` (the request that would pass
  the cap is not made; a second start with a full ledger makes none; an unpriced model refuses). The committed price
  table prices no model yet, so no run can start until Step 0.5 names one.
- `hands.stage0.go-rule-is-in-the-report` — **[GAP]** (#5441 → #6967) the Stage 0 report ends with the two tests and
  their answers: some configuration brings the notarial hand to under 15% page error with 400 lines or fewer; and
  confidence separates right lines from wrong at AUROC 0.85 or better. With both met it says go; otherwise it names
  the one that failed and the figure it reached. *Test (to write):* test_blind_hands_go_rule.py.

### I. The claim, and sharing what was learned

- `hands.claim.numbers-to-beat-are-committed` — **[GAP]** (#7357) the figures the claim is set against are one
  committed table beside the manifest: per row the benchmark or collection, the system, the figure, its metric and
  grain (lines or page, which normalisation, seen or unseen hand), the source's address, the date it was read, and
  whether the source page itself was read. A report prints these beside our figures in a column of their own, never
  averages them with ours, and refuses a row with no source. "Numbers to beat" above is that table's first content.
  *Test (to write):* test_numbers_to_beat_table.py (a row with no source refuses; a quoted figure is never in a mean).
- `hands.claim.baselines-run-on-the-same-pages` — **[GAP]** (#7357) for each hand the round runs, on the same held-out
  pages and by the same scorer: the best public specialist models for the script (the catalogue's Kraken and
  transformer readers, `source/readers.md`), a general open vision-language model on this Mac, and, on the open tracks
  only, one frontier cloud model through the ceiling run, asked once with no examples and once with the hand's
  adaptation lines as examples. Each row says its model id, its prompt's hash and whether it could have seen the page
  (public, open blind or private track). A baseline that cannot run on a private hand says "not run: the pages do not
  leave this Mac". *Test (to write):* test_baselines_same_pages.py (a cloud baseline on a private hand makes no request
  and reports not run; two baselines on one hand score the same page list).
- `hands.claim.public-protocol-beside-the-whole-page` — **[GAP]** (#7357) a public-track hand is scored twice: by its
  benchmark's own protocol (its test split, given lines where the benchmark gives them, its normalisation), so the
  figure can stand beside the published ones, and as a whole page as a run produces it. The two are in separate
  columns and the report never compares a whole-page figure with a published given-lines figure. *Test (to write):*
  test_public_protocol_row.py.
- `hands.claim.registered-before-the-round` — **[GAP]** (#7362) the claim round's protocol is one committed file: the
  manifest version, the hands and their tracks, the configurations, the five thresholds of the Intent's table, the
  scorer's policy, the noise band's method and the seed. The round records the commit of that file in its first row
  and refuses to continue if the file's hash differs later; a changed protocol is a new round, and the old rows stay.
  *Test (to write):* test_claim_round_registered.py (a protocol edited after the first row refuses; a threshold that is
  not in the file cannot be reported as met).
- `hands.claim.five-parts-each-met-or-not` — **[GAP]** (#7362) the claim round's report states each of the five
  parts as met or not met, with its figure, its range over hands, the count of hands and lines behind it, the track
  split, and the number it is set against with that number's source. Only blind rows count
  (`hands.bench.blind-round-is-scored-once`), only person-checked references, only the report half. A part with too
  few hands says "not enough hands", never met. The private track's rows are in the report as figures with no text.
  *Test (to write):* test_claim_report.py (a part met on the open track and not on the private one is reported as both;
  a not-blind row changes nothing).
- `hands.claim.archive-redundancy-ablated` — **[GAP]** (#7362) part 5 is measured by ablation on the same pages and
  the same adapter: the nearest-hand start, the corpus rescoring and the second reader are each switched off alone and
  all together, and the report gives the page error and the error on names (words on the project's accepted name
  list) for each arm with its range. A use of redundancy whose gain is inside the noise band is reported as not
  helping. *Test (to write):* test_redundancy_ablation.py.
- `hands.claim.rerun-from-the-open-part` — **[GAP]** (#7362) the public and open blind tracks rerun from the
  committed manifest and protocol by one command on a Mac: it fetches the pages by their public ids, names every model
  by id and revision, uses the committed seed and writes the same report; a figure that differs from the committed
  report by more than the noise band is flagged. *Test (to write):* test_open_track_reruns.py.
- `hands.share.adapters-by-consent` — **[GAP]** (#5343 → #7363; owner 2026-11-21) trained per-hand adapters may be
  reused across projects: a project may publish a hand's adapter with its card, licence and curve, so a later project
  with a near hand starts further along its curve. Actual lines are shared only from openly licensed material; a
  corpus ruled local stays local. *Test (to write):* test_adapter_sharing.py.
- `hands.share.open-manifest-is-a-fixture-no-board` — **[GAP]** (#5343 → #7363) the open part of the benchmark stays
  as a test fixture with its manifest version, the scorer and the blind stamps; no score board is published and no
  route or view serves one, because scores are not made public (owner 2026-11-22). *Test (to write):*
  test_open_manifest_publishes_no_board.py.
- `hands.claim.published-report` — **[PROPOSED]** (#7363; open question 1) the claim round's report for the public
  and open blind tracks is published once, as a paper or preprint with the manifest, the protocol and the rerun
  command, and the private track's figures with no text. It is a dated report of one round, not a board: nothing
  serves or updates it. A person's own project figures are never in it.

### J. Correct, measure, distil (the step contract)

Reading a hand is one machine step among several. The contract every step fills, the correction rules and the loop's
display are `compute/correct-measure-distil.md`'s; these lines are this step's part of it.

- `hands.contract.reading-fills-it` — **[GAP]** (#5441, #5941 → #7051) the read step declares its contract
  (`stepcontract.every-step-declares-six`): the unit is a line's reading; the gestures are confirm, fix in place and
  mark not readable, in the Reader and the segment editor; ground truth is a person's reading naming the one it
  corrects; the held-out unit is the page; the measure is CER and WER per hand and per project; and it can be both
  trained (a per-hand adapter) and distilled (a student of a hosted reader). *Test (to write):* test_step_contract.py.
- `hands.correct.line-in-place` — **[GAP]** (#5499, #5338 → #7051) in the Reader, with a line focused: Return
  confirms the line as read, which marks its reading ground truth; typing replaces the text in place and Return saves
  it; one key marks the line not readable. Each is one audited action with undo, and the focus then moves to the next
  line of the queue. The queue is the least sure first (`correct.ui.least-sure-first`): by calibrated probability
  where the hand has a fit, by the stored confidence, labelled, where it has none. *Test (to write):*
  ReaderCorrectInPlaceTests.swift (confirm, fix and not-readable each call one action; the focus follows the queue's
  order).
- `hands.correct.progress-per-hand` — **[GAP]** (#6283, #5441 → #7051) the Reader shows, for the hand of the page in
  view, "N lines corrected in this hand, error now X% (a to b)": N from the hand's ground truth, X the CER on the
  report half of its held-out pages, with its range; with fewer than 5 held-out pages in either half it reads "N lines
  corrected, not enough checked yet" (`correct.ui.progress-line`). *Test (to write):*
  test_progress_line_per_hand.py.
- `hands.loop.better-reader-takes-over` — **[GAP]** (#5337, #4951 → #7052) a hand's adapter or student replaces that
  hand's reader only by the switch rule (`loopstate.switch-only-when-measured-better`), for that hand as the scope;
  the hand's row in Models says its lines so far, its last CER with the range, and whether a better reader is ready
  (`loopstate.models-row-shows-four`). *Test (to write):* test_switch_rule_per_hand.py (a better adapter for one hand
  switches that hand only).

### K. The same scribe (beside the claim)

One notary's hand wrote documents years apart, in different bundles, sometimes unsigned. An archivist recognises it;
the hand index can propose it. A hand set here is a claim about script, never about a person: who the scribe was is a
statement in the knowledge graph that a person makes (`kg/reconstruct-the-record.md`, `source.hand.*` in
`source/readings-and-apparatus.md`). Fragments are `canvas-organize.hand.same-hand-sets`'s and links across
collections are `xcorpus.link.same-hand`'s; both read the proposals this section defines and neither computes its own.

- `hands.scribe.same-hand-proposed-with-evidence` — **[GAP]** (#5341 → #7359) the engine proposes, across the whole
  library and whatever the pages' dates, sets of pages written by one hand, from the hand index's line-picture vectors
  (`hands.index.nearest-hand-starts-the-new-one`). Each proposal carries its evidence: the same letters and
  abbreviation signs from several members as pictures side by side, the distance and what share of known same-writer
  pairs lie at that distance or nearer, the member that fits least, and the earliest and latest dated member. A
  proposal names no person and writes nothing to a page until a person accepts it; accepting, splitting or rejecting
  is one audited action each and is kept as a decision the next proposals learn from, one in ten held out
  (`hands.heldout.one-in-ten-silently`). Pages on film or photographed with another camera are not grouped by the
  picture's own properties: a proposal whose members share one scan batch and nothing else says so. *Test (to write):*
  test_same_scribe_proposals.py (two made-up hands years apart give two sets; a proposal has its letter pictures, its
  least-fitting member and its date span; nothing is written before acceptance).
- `hands.scribe.measured-on-known-writers` — **[GAP]** (#5341 → #7359) the proposals are measured where the writer is
  known: on a public writer-retrieval set (rows W of "Numbers to beat"), by that set's protocol, and on the library's
  own pages whose writer a person recorded, held out by the same draw. The figures are the mean average precision and
  the share of pages whose nearest page is by the same writer, with their range, and the precision of proposals at the
  shown threshold. A proposal is shown only at or above a precision of 0.9 measured on the report half; below the
  floor of `hands.truth.every-figure-says-its-reference` the section says "not enough known writers yet" and proposes
  sets labelled unmeasured. *Test (to write):* test_same_scribe_measured.py.
- `hands.scribe.years-apart-reported` — **[GAP]** (#5341 → #7359) the measure is also reported for pairs of pages by
  one writer dated five years or more apart, in its own row, because a hand drifts with age, pen and haste and a
  figure over pages of one sitting says nothing about it. Where the library has too few such pairs the row says so.
  *Test (to write):* test_same_scribe_measured.py (pairs under five years apart are not in the years-apart row).
- `hands.scribe.app-shows-the-evidence` — **[GAP]** (#5161 → #7361) in the Swift client the Inspector's Hand section
  shows, for the page in view, the other pages in this hand with their years, a proposed set's letters side by side,
  its least-fitting member and its measured precision; Accept, Split and Not the Same Hand are the three verbs; a
  proposed set is drawn apart from an accepted one. What the person sees is in section "What the person sees".
  *Test (to write):* SameScribeInspectorTests.swift.

### L. The hand's part of a date (beside the claim)

An undated page has several kinds of evidence for when it was written. The people it names and the offices they held
are the knowledge graph's (`kg/reconstruct-the-record.md`; dates as values with their source,
`kg.qualifier.where-a-date-comes-from`). This section owns only what the script says.

- `hands.date.interval-from-the-hand-with-reasons` — **[GAP]** (#5341 → #7360) for a page with no date the engine
  gives an interval of years from the hand alone, with the coverage it was measured at (eight in ten by default), and
  its reasons in order of weight: the dated pages of the accepted hand set the page belongs to (the years that scribe
  is seen writing), then the dated pages of a proposed set, then the nearest dated hands by letterform. Each reason
  lists the pages it rests on. It is never a single year. With no dated neighbour inside the measured distance it says
  "the hand cannot say", and an interval wider than a century is shown as that, not narrowed. *Test (to write):*
  test_date_from_the_hand.py (a page in a set dated 1701 to 1712 gets an interval that holds those years and lists
  those pages; a page with no neighbour gets no interval).
- `hands.date.interval-is-measured` — **[GAP]** (#5341 → #7360) on dated pages held out by the draw, by manuscript,
  the round reports how often the interval holds the true year (it must be within five points of the stated
  coverage), the interval's median width, and the mean absolute error of its midpoint in years, with writers seen and
  not seen in the index reported apart; and the same on a public dated set (rows D of "Numbers to beat") by its
  protocol. An interval is shown to a person only where the coverage was measured on this library or on a hand set
  the page belongs to; otherwise it is labelled "measured on other collections". *Test (to write):*
  test_date_interval_measured.py.
- `hands.date.hands-part-only` — **[GAP]** (#5341 → #7360) the interval is stored as one piece of evidence about the
  page, with the method "from the hand", its coverage and its reasons, and is never written as the page's date. What
  combines it with the people and offices named on the page, and what a person then decides, is
  `kg/reconstruct-the-record.md`'s; this spec exposes the interval through one route and no other part of the engine
  derives a date from script. *Test (to write):* test_date_from_the_hand.py (the interval never appears as the page's
  date value).
- `hands.date.app-shows-interval-and-reasons` — **[GAP]** (#5161 → #7361) in the Swift client the Inspector shows,
  for an undated page, "The hand suggests 1701 to 1712 (8 in 10)" with the pages it rests on as thumbnails that open,
  labelled as evidence and apart from any date a person recorded. *Test (to write):* HandDateIntervalTests.swift.

## What the person sees

- **Word confidence in the Reader.** *Opener:* the legend appears under the line with the first calibrated reading the
  person opens in the Reader's Lines mode; View > Show Word Confidence turns the layer off. *Empty:* no calibrated
  reading (the reader has no fit): no tint, and the line says "not calibrated yet". *Loading:* the words show untinted
  until the bands arrive with the readings. *Error:* the bands cannot be fetched: the words show as plain text and one
  line says the confidence could not be loaded. *Acceptance:* a calibrated reading shows every word in one of the four
  bands with its mark and the legend (bounds, the fit's date and error); an uncalibrated one shows no tint and says
  why; a failed fetch shows plain words and one line saying so, never a tint from an earlier reading.
- **The progress line.** *Opener:* the Reader's status line for the page in view. *Empty:* no corrected line in this
  hand: no line. *Loading:* the count shows first, the error when it arrives. *Error:* the count alone, with "error
  not available". *Acceptance:* "N lines corrected in this hand, error now X% (a to b)", or "not enough checked yet"
  under the floor.
- **Other pages in this hand.** *Opener:* the Inspector's Hand section for the page in view. *Empty:* no proposal and
  no accepted set: "No other page in this hand found yet". *Loading:* the section's title with a progress mark while
  the index is read. *Error:* one line saying the hand index could not be read; no stale set. *Acceptance:* a
  proposed set shows its member pages with years, the letters side by side, the least-fitting member and the measured
  precision, and the three verbs; an accepted set shows its members with no verbs but Split.
- **The hand's interval.** *Opener:* the Inspector's date row of an undated page. *Empty:* "the hand cannot say".
  *Loading:* the row's label with a progress mark. *Error:* the row says the interval could not be computed.
  *Acceptance:* the interval, its coverage and the pages it rests on, labelled as evidence from the hand, never in
  the field that holds a recorded date.

## Lines this spec amends (cited, not copied)

| Line | Spec | What changes |
|---|---|---|
| `truth.mark.on-a-reading` (#4947) | `source/ground-truth.md` | who may make truth is ruled: any person correcting as they work, over any starting text; the benchmark reads it (section B) |
| `training.set.held-out-picked-across-folder` (#5441) | `compute/training-and-evaluation.md` | the picker is ruled: one in ten, silently, by a hash; built as `hands.heldout.one-in-ten-silently` |
| `distill.cascade.calibrated` (#5338) | `compute/distillation.md` | keeps the routing rule; the fit, its error and the bands are `hands.calib.*` here |
| `source.recipe.certainty-is-calibrated` (#5894) | `source/models-chains-and-projects.md` | its measurement is `hands.calib.stored-confidence-is-measured`, Stage 0 |
| `readers.bakeoff.the-whole-page-is-measured` (#6822), `readers.page.order-is-scored` (#6865) | `source/readers.md` | unchanged; the benchmark's headline grain, built in that spec's Steps 2.3 and 3.3, which this lane needs by Stage 1 |
| `distill.measure.against-people` (#5337) | `compute/distillation.md` | unchanged; "agreement" where no person checked is the word used here |
| `training.eval.policies-named` | `compute/training-and-evaluation.md` | unchanged; this spec's headline policy is `diplomatic` (`hands.metric.as-written-is-the-headline`) |
| `xcorpus.link.same-hand` (#5341), `canvas-organize.hand.same-hand-sets` (#5550) | `explore/connections-across-corpora.md`, `ui/canvas-organize.md` | unchanged; both read section K's proposals and the one hand index, and compute no vectors of their own |

## Retired ids

| Id | Was | Now |
|---|---|---|
| `hands.share.open-benchmark-and-board` | the open part of the benchmark and its board are published | retired: superseded on 2026-11-22 by `hands.share.open-manifest-is-a-fixture-no-board` (no board); what may be published of the claim round is `hands.claim.published-report`, open question 1 |

## Build order

Measurement first: Stage 0 is scripts and a report, and is the only stage that runs while the roadmap holds this
spec at "measurement only". Stages 1 and 2 are product code, each step 25 files or fewer. Stage 3 sits beside the
claim. Stage 4 is the proof. A step that names a line of another spec waits for that spec's step; it does not rebuild
it. `compute/correct-measure-distil.md` Steps 1.1 to 4.2 (#7043 to #7050, this milestone) are built before Steps 1.5
and 2.6 here. "Server" is the engine and the scripts; "App" is the Swift client.

### Stage 0 — The measurement (server; scripts only, no product code)

#### Step 0.1 — The manifest filled in three tracks, the reference rule and the scratch fence (#7356)
- Behaviours: `hands.bench.manifest-is-fixed-and-versioned`, `hands.bench.three-tracks-one-manifest`, `hands.truth.reference-is-a-persons-or-says-so`, `hands.truth.every-figure-says-its-reference`, `hands.stage0.no-product-code-scratch-only`
- Tests: fichero-server/tests/unit/scripts/test_blind_hands_manifest.py, test_blind_hands_tracks.py, test_blind_hands_reference_kind.py, test_blind_hands_refuses_a_real_library.py
- Size: M

Server. The loader and its guards are built (#6966). Left: version 1 of the manifest with hands in the three tracks
(the private ones in the uncommitted file), the loader that makes a scratch library from a hand's pages, the reference
kind on every figure, and the refusal to run anywhere else.

#### Step 0.2 — Learning curves at 0, 50, 100, 200 and 400 lines, on whole pages; the report and the go rule (#6967)
- Behaviours: `hands.bench.learning-curve-at-five-points`, `hands.bench.round-report-is-one-table`, `hands.metric.lines-to-target`, `hands.stage0.go-rule-is-in-the-report`
- Tests: fichero-server/tests/unit/scripts/test_blind_hands_curve.py, test_blind_hands_report.py, test_lines_to_target.py, test_blind_hands_go_rule.py
- Depends on: 0.1
- Size: M

Server. Two bases (the measured-best line reader and a second), fine-tuned by the engine's own training calls at each
point, each scored on the hand's held-out pages as a run produces them. The whole-page figure is computed by the
script from the one scorer until `source/readers.md` Step 2.3 lands. Runs on the build Macs, not on a laptop.

#### Step 0.3 — How reliable the stored confidences are (#6970)
- Behaviours: `hands.calib.stored-confidence-is-measured`, `hands.metric.trusted-coverage`
- Tests: test_stored_confidence_reliability.py, fichero-server/tests/unit/scripts/test_trusted_coverage.py
- Depends on: 0.1
- Size: S

Server. One reliability table, one AUROC and one risk-coverage curve per hand, for Kraken's line confidence and for
two-reader agreement, from the readings Step 0.2 already made.

#### Step 0.4 — The ceiling: one frontier model on open pages, stopped at 25 USD (#6978)
- Behaviours: `hands.ceiling.open-pages-only`, `hands.ceiling.cap-is-enforced-by-the-script`
- Tests: fichero-server/tests/unit/scripts/test_ceiling_open_pages_only.py, fichero-server/tests/unit/scripts/test_ceiling_cap_stops_the_run.py
- Depends on: 0.1
- Size: S

Server. Built and closed. The run itself is made in Step 0.5, once the price table names a model.

#### Step 0.5 — The field's baselines on the same pages, and what counts as an error (#7357)
- Behaviours: `hands.claim.numbers-to-beat-are-committed`, `hands.claim.baselines-run-on-the-same-pages`, `hands.claim.public-protocol-beside-the-whole-page`, `hands.metric.as-written-is-the-headline`, `hands.metric.invented-and-dropped-lines-counted`
- Tests: test_numbers_to_beat_table.py, test_baselines_same_pages.py, test_public_protocol_row.py, test_as_written_headline.py, test_invented_and_dropped_lines.py
- Depends on: 0.1, 0.2, 0.4
- Size: M

Server. The committed table of the field's figures; the specialist, open and cloud baselines on each hand's held-out
pages; the public protocol beside the whole page; the as-written headline and the normalisation rate; invented and
dropped lines. The Stage 0 report then says where the field stands on these pages, which is what parts 1 and 2 of the
claim are set against.

### Stage 1 — Calibration, fitted and shown

#### Step 1.1 — One in ten held out, silently; two halves; every builder refuses (#6969)
- Behaviours: `hands.heldout.one-in-ten-silently`, `hands.heldout.fit-half-and-report-half`, `hands.heldout.every-builder-refuses`
- Tests: fichero-server/tests/unit/training/test_held_out_one_in_ten.py, test_held_out_two_halves.py, fichero-server/tests/unit/training/test_every_set_builder_refuses_held_out.py, fichero-server/tests/unit/training/test_kraken_training_set.py
- Size: M

Server. The draw is built. Left: the report-half-only rule for every figure, the five-page floor, and the builders
that do not exist yet refusing when they are written.

#### Step 1.2 — The fit per hand and reader, kept with the evaluation (#6971)
- Behaviours: `hands.calib.fitted-per-hand-and-shown`
- Tests: fichero-server/tests/unit/training/test_calibration_fit.py, fichero-server/tests/unit/training/test_evaluation_job.py
- Depends on: 1.1
- Size: M

Server, then App for the card's row. The fit per reader is built. Left: per hand, the vision readers, the card.

#### Step 1.3 — Four bands in the Reader, and the next unsure word (#6972)
- Behaviours: `hands.calib.four-bands-in-the-reader`
- Tests: fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift, fichero-server/tests/unit/api/test_reading_carries_its_probability.py
- Depends on: 1.2
- Size: M

App. The tint, the mark, the legend and the menu item are built. Left: the two keys, the page text, the error line.

#### Step 1.4 — The round as a standing job that writes the blind ledger (#7358)
- Behaviours: `hands.bench.runs-as-a-standing-job`, `hands.bench.blind-round-is-scored-once`
- Tests: test_blind_round_is_a_job.py, fichero-server/tests/unit/scripts/test_blind_round_once.py
- Depends on: 1.2
- Size: M

Server. The stamp and the ledger are built (#6968). Left: the job, and its rows written to the ledger.

#### Step 1.5 — Correct a line in place; the unsure queue; the progress line per hand (#7051)
- Behaviours: `hands.contract.reading-fills-it`, `hands.correct.line-in-place`, `hands.correct.progress-per-hand`
- Tests: test_step_contract.py, ReaderCorrectInPlaceTests.swift, test_progress_line_per_hand.py
- Depends on: 1.3
- Size: M

Server, then App. Needs `compute/correct-measure-distil.md` Steps 1.1 and 3.1 (the contract, the queue and the line in
the engine).

### Stage 2 — The reader that learns a hand (order set by Stage 0's report)

#### Step 2.1 — Per-hand adapters on the measured base (#6974)
- Behaviours: `hands.adapter.per-hand-on-the-measured-base`
- Tests: test_hand_adapter_card.py, fichero-server/tests/unit/training/test_adopt_past_the_noise_band_5700.py
- Depends on: 1.2
- Size: M

Server.

#### Step 2.2 — The hand index, and the corpus as context (#6975)
- Behaviours: `hands.index.nearest-hand-starts-the-new-one`, `hands.context.the-corpus-rescoring`
- Tests: test_hand_index_start.py, test_corpus_rescoring.py
- Depends on: 2.1
- Size: M

Server. The line-picture vectors made here are the ones Stage 3 reads.

#### Step 2.3 — Two readers compared (#6973)
- Behaviours: `hands.calib.agreement-of-two-readers`
- Tests: test_two_reader_agreement.py
- Depends on: 1.2
- Size: M

Server.

#### Step 2.4 — The page-level vision student (#6976)
- Behaviours: `hands.student.page-vision-on-a-large-mac`
- Tests: test_vision_student_on_the_benchmark.py, fichero-server/tests/unit/training/test_vision_lora_trainer.py
- Depends on: 2.3
- Size: M

Server.

#### Step 2.5 — The curve in the Train offer; a folder's trusted share (#6977)
- Behaviours: `hands.app.train-offer-shows-the-curve`, `hands.app.folder-says-its-trusted-share`
- Tests: test_train_offer_curve.py, test_trusted_share_of_a_folder.py, fichero-server/tests/unit/recipes/test_train_offers_5660.py
- Depends on: 2.1
- Size: M

Server, then App.

#### Step 2.6 — The better reader takes over a hand only when it measures better (#7052)
- Behaviours: `hands.loop.better-reader-takes-over`
- Tests: test_switch_rule_per_hand.py
- Depends on: 2.1
- Size: S

Server, then App for the Models row. Needs `compute/correct-measure-distil.md` Step 4.1 (the switch rule).

### Stage 3 — The same scribe, and the hand's part of a date (beside the claim)

#### Step 3.1 — The same scribe: hand sets proposed across the archive, with evidence, measured (#7359)
- Behaviours: `hands.scribe.same-hand-proposed-with-evidence`, `hands.scribe.measured-on-known-writers`, `hands.scribe.years-apart-reported`
- Tests: test_same_scribe_proposals.py, test_same_scribe_measured.py
- Depends on: 2.2
- Size: M

Server. The measure on the public writer-retrieval set comes first, before any proposal is shown.

#### Step 3.2 — The hand's part of a date: an interval with reasons (#7360)
- Behaviours: `hands.date.interval-from-the-hand-with-reasons`, `hands.date.interval-is-measured`, `hands.date.hands-part-only`
- Tests: test_date_from_the_hand.py, test_date_interval_measured.py
- Depends on: 3.1
- Size: M

Server.

#### Step 3.3 — The same scribe and the hand's date in the Inspector (#7361)
- Behaviours: `hands.scribe.app-shows-the-evidence`, `hands.date.app-shows-interval-and-reasons`
- Tests: SameScribeInspectorTests.swift, HandDateIntervalTests.swift
- Depends on: 3.1, 3.2
- Size: M

App.

### Stage 4 — The proof

#### Step 4.1 — The claim round: registered first, five parts each met or not, the redundancy ablated (#7362)
- Behaviours: `hands.claim.registered-before-the-round`, `hands.claim.five-parts-each-met-or-not`, `hands.claim.archive-redundancy-ablated`, `hands.claim.rerun-from-the-open-part`
- Tests: test_claim_round_registered.py, test_claim_report.py, test_redundancy_ablation.py, test_open_track_reruns.py
- Depends on: 0.5, 1.4, 2.4
- Size: M

Server. The round needs the 24 hands of the three tracks, the standing job, and whichever of Stage 2's readers Stage
0's report kept. A part that is not met is reported as not met; the round is not rerun on the same hands to change it.

#### Step 4.2 — Adapters reused across projects by consent; the open manifest stays a fixture (#7363)
- Behaviours: `hands.share.adapters-by-consent`, `hands.share.open-manifest-is-a-fixture-no-board`
- Tests: test_adapter_sharing.py, test_open_manifest_publishes_no_board.py
- Depends on: 2.5
- Size: M

Server. Adapters pool across projects; lines only from openly licensed material, and a corpus ruled local is refused
by the publish step. `hands.claim.published-report` joins this step if the owner answers open question 1 with yes.

### Issues of the milestone, by step (2026-12-09)

| Step | Issue | Where | State |
|---|---|---|---|
| 0.1 | #7356 (residue of #6966, closed: loader and guards) | server | open |
| 0.2 | #6967 | server | open; subsets built |
| 0.3 | #6970 | server | open; the maths built |
| 0.4 | #6978 | server | closed, built |
| 0.5 | #7357 | server | open |
| 1.1 | #6969 | server | open; the draw built |
| 1.2 | #6971 | server, app | open; the fit per reader built |
| 1.3 | #6972 | app | open; tint and legend built |
| 1.4 | #7358 (residue of #6968, closed: stamp and ledger) | server | open |
| 1.5 | #7051 | server, app | open |
| 2.1 | #6974 | server | open |
| 2.2 | #6975 | server | open |
| 2.3 | #6973 | server | open |
| 2.4 | #6976 | server | open |
| 2.5 | #6977 | server, app | open |
| 2.6 | #7052 | server, app | open |
| 3.1 | #7359 | server | open |
| 3.2 | #7360 | server | open |
| 3.3 | #7361 | app | open |
| 4.1 | #7362 | server | open |
| 4.2 | #7363 | server | open |
| shared contract | #7043 to #7050 | `compute/correct-measure-distil.md` Steps 1.1 to 4.2 | open |

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Scripts (pytest, no engine) | y | the manifest guard and tracks, the curve maths, the figures, the cap ledger, the licence refusal, the go rule, the registered protocol, the claim report | `fichero-server/tests/unit/scripts/` (Stages 0 and 4) |
| Backend (pytest) | y | the one-in-ten draw, the two halves, every builder's refusal, the fit, the round as a job, the scribe proposals, the date interval | `fichero-server/tests/unit/training/`, `fichero-server/tests/unit/api/` |
| Pure rule (Swift) | y | band from probability; the next-unsure order; no fit, no tint; a proposed set drawn apart from an accepted one | `fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift`; SameScribeInspectorTests.swift, HandDateIntervalTests.swift (to write) |
| Availability (Swift) | y | Show Word Confidence in the View menu; the Inspector's Hand section | with the Reader's and the Inspector's availability suites |
| MCP / CLI | n | no new tool; a round is a job and is read as one; the hand's interval and the scribe sets are read through the generated routes | — |
| Click-around (XCUITest, Mac) | y, Stage 3 | accept a proposed hand set; open a page from the interval's reasons | to write with Step 3.3 |
| iPhone / iPad | n | the bands follow the Reader's own tests there | — |
| Perf (run on purpose) | y | a round on the corpus on a build Mac; part 4's seconds a page and peak memory | with `readers.page.order-is-scored`'s corpus measure |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual; the facts are the "Manual: TBD" lines at the head of this file |
| Contributor | developer docs | y | this spec; the round's report format with `scripts/blind_hands/` |
| AI / agent | MCP tool description | n | no new tool |
| Scripter | CLI `--help` | y | the round's and the rerun's one command (Step 4.1) |
| Reference | capability/endpoint reference | y | generated, when the scribe and interval routes land |

## Preview harness

`ReaderConfidenceBandsPreview` (to write with Step 1.3's residue) renders one line in each band, with and without a
fit, from fixed data. `SameScribeEvidencePreview` and `HandDateIntervalPreview` (Step 3.3) render a proposed set with
its letters side by side and an interval with its reasons, from fixed data, and are the source of the manual's
pictures.

## Accessibility identifiers

| Identifier | What it is |
|---|---|
| `reader.confidence.legend` | the bands' legend under a line |
| `reader.confidence.next-unsure`, `reader.confidence.previous-unsure` | the two commands |
| `reader.progress.hand` | the progress line per hand |
| `inspector.hand.set.<id>` | a hand set's row |
| `inspector.hand.accept`, `inspector.hand.split`, `inspector.hand.reject` | the three verbs on a proposed set |
| `inspector.hand.date-interval` | the hand's interval row |
| `inspector.hand.date-reason.<page>` | a page the interval rests on |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| View > Show Word Confidence | Show Word Confidence | Tint each word by how sure the reader is | String Catalog | scan; the pure rule in `ReaderConfidenceBandsTests.swift` |
| `reader.confidence.next-unsure` | Next Unsure Word | Move to the next word the reader is unsure of | String Catalog | [MISSING] |
| `inspector.hand.accept` | Accept | These pages are in one hand | String Catalog | [MISSING] |
| `inspector.hand.split` | Split | Take this page out of the hand set | String Catalog | [MISSING] |
| `inspector.hand.reject` | Not the Same Hand | These pages are not in one hand | String Catalog | [MISSING] |
| `inspector.hand.date-interval` | The hand suggests | The years the script points to, and the pages that say so | String Catalog | [MISSING] |

Every notice here is a status line in its pane; none asks the person to act, so none is an alert.

## Open questions for the owner

1. **May the claim round's report be published?** The ruling of 2026-11-22 is that no score board is published. A
   field-changing result has to be shown to the field. (a) Nothing is published; the claim is known only inside the
   project. (b) One dated report of the claim round, for the public and open blind tracks, as a preprint with the
   manifest, the protocol and the rerun command; private-track figures with no text; no board, nothing served or
   updated, no person's project figures (`hands.claim.published-report`). (c) A standing public board. Recommended:
   (b). It is the proof the direction of 2026-12-09 asks for and is not what the ruling refused.
2. **Rank the two results that sit beside the claim.** (a) The same scribe (section K) and (b) the hand's part of a
   date (section L) share the hand index of Step 2.2. Recommended order: (a) then (b), because (b)'s strongest reason
   is (a)'s accepted sets, and (a) has the clearer public measure; both after Stage 2 and before the claim round, or
   after it if Stage 2 runs long. The owner may rank either above Stage 2's later steps.
3. **Are the five thresholds the right ones?** The table in the Intent sets them (10% at 50 lines on half the hands,
   5% at 400 on three in four; at or under the best specialist and cloud readers; calibration error 0.05 and trusted
   coverage 70%; 7.5 seconds a page in 24 GB; a fifth less error from redundancy). Recommended: keep them until Stage
   0's report, then fix them in the registered protocol before the claim round; they may be tightened then, never
   loosened after a blind row exists.
4. **Who corrects the private hands' held-out pages?** The claim needs 8 private hands with person-checked held-out
   pages (about 400 pool lines and 5 held-out pages in each half per hand). Ruled by the manager on 2026-11-30: the
   benchmark takes what exists and says "not enough checked yet" until then. Recommended: keep that, and count the
   private track as short in the claim report rather than fill it with model-checked pages.
5. **Which frontier model for the ceiling and the cloud baseline?** Ruled by the manager on 2026-11-30: the one the
   cloud bake-off ranks first on print, named in the price table before the run; the run is paid and starts only when
   a person starts it. The claim's part 2 is stronger against two cloud models from two providers. Recommended: two,
   inside the same 25 USD cap for Stage 0, and a separate cap the owner sets for the claim round.
6. **Answered** (owner 2026-11-21): the unit of "one in ten" is the page for readings, the decision for names, pairs
   and claims.
7. **Answered** (owner 2026-11-21): adapters are pooled across consenting projects; lines only from openly licensed
   material; a corpus ruled local stays local.
