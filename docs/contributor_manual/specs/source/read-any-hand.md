# Read any hand — any historian teaches Fichero a hand on their own Mac and sees, measured blind on their own pages, how well it is read — Design Spec (#5441, #5338, #7362)

> Milestone: read-any-hand
> Spec: source/read-any-hand.md
> Manual: TBD — a "How well is this hand read" section: what the two figures mean (how many corrected lines a hand needs,
> and what share of lines can be trusted unseen), what the four confidence bands in the Reader are, why some of a person's
> corrected pages are kept aside and never trained on, what the Train offer's curve promises, and what "other pages in
> this hand" and "the hand suggests these years" rest on.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-09** (rewritten in the template's form from the draft of
> 2026-11-21, on the owner's direction and rulings of 2026-12-09; the owner approves). One of two flagship goals that run in
> parallel; the other is `kg/reconstruct-the-record.md`. Code facts read from `origin/integration` 4e3fcbf32f, file and
> function; the field's figures are in "Numbers to beat", each with its source and whether the source page was read.
> A COMPANION of `source/readers.md` (which reader a script starts with, the bake-off's rows, the "Measured" tables),
> `source/ground-truth.md` (what counts as truth), `source/checking.md` (verdicts),
> `compute/training-and-evaluation.md` (the one scorer, held-out pages, the training window),
> `compute/distillation.md` (the loop, the gate, the cascade) and `compute/correct-measure-distil.md` (the contract every
> machine step fills; same milestone, built first) and `source/wide-onboarding.md` (Set Up, where a project's material
> is first described). This file owns SIX things: the person's journey from a first hand to a measured reader; the
> internal bar the builder holds that journey to; the blind-hands benchmark; the figures per hand; calibration; and,
> beside these, what the hand alone says about who wrote a page and when. It does not restate the lines those specs own: it cites them, and "Lines this spec amends"
> says which it changes.
> Tags: **[OK]** built and pinned by a test · **[PARTIAL]** exists in part · **[GAP]** designed, not built ·
> **[BROKEN]** built and contradicting the line · **[PROPOSED]** waits on an owner's answer. Every non-[OK] line cites
> an issue; the Build order's step headings carry the issue each step is worked under.

## Intent (the design)

**What anyone gets.** A historian with no knowledge of machine learning brings pages in a hand no model has seen.
Fichero reads them as well as it can, says in plain words that it does not read this hand well yet, and asks for a few
lines to be corrected. The person corrects them in the Reader. Fichero then teaches itself a reader for that hand on
their Mac, checks it on pages of theirs it never learned from, and tells them, in words, how good it is, which lines
they can trust without looking, and how it compares with the other readers they could use. When the new reader is
better it takes over. A second hand goes faster, because Fichero starts from the nearest hand it already knows. The
person has to choose no model, no split, no threshold and no place to train; nothing on screen uses the vocabulary
of benchmarks. Teaching, measuring and switching are steps of their recipe, which runs them by itself; taken out of the
recipe, they are things the person runs later, on what they select, where they choose. They do not need a perfect transcript. They need to know which seven lines in ten they can cite without
looking, and which three to look at.

**Why it matters.** Until this works, names, statements, links and search are computed on noise:
`source/readers.md` measured 3 to 5% error on given lines becoming 26 to 90% for the page when columns interleave or
lines are found in pieces, and the best local reader on an early-modern notarial hand at 41 to 64%.

**The ambition (owner, 2026-12-09, paraphrased).** The earlier comparison with protein structure prediction was about
the size of the result, not its particulars: a result that people who work on handwritten text recognition, in
archives and in the digital humanities would find astonishing. The result is not a publication. It is a feature: any
person can do this for their own work, on their own material, and Fichero proves it to them on their own archive.
The benchmark of 24 hands below is the builder's internal evidence that the feature works for anyone; it is not the
product, and nothing of it is published.

**The journey (the product).** Four moments, each automatic, each said in plain words (section M). "Automatic" means
the recipe does it: teaching, measuring and switching a hand's reader are recipe steps (Recipe > Step > Tool). A step that is in the
recipe runs by itself, wherever the recipe puts it; a step that is not in the recipe is run later by the person, on
a selection, in the place they pick (section N):

1. **The first hand.** Pages are imported and read with the best reader Fichero has for the script. No setup is asked
   for beyond what Set Up already asks about the material (`source/wide-onboarding.md`). Where the reading is poor the
   hand's page says so and asks for some lines.
2. **The first corrections.** Fichero picks the lines whose correction teaches most and the person confirms or fixes
   them in place (`hands.correct.line-in-place`). Some of the person's pages are set aside silently to measure with
   (`hands.heldout.one-in-ten-silently`).
3. **The first measured reader.** When there are enough lines Fichero teaches a reader on this Mac by itself, measures
   it on the pages set aside, and, if it is better, switches to it and re-reads what nobody corrected. The hand's page
   then says how many words in a hundred are wrong, what share of lines can be trusted unseen, and how the other
   readers the person could use did on the same pages.
4. **The second hand.** A new hand starts from the nearest hand's reader, is asked for fewer lines, and is measured
   the same way.

**The internal bar (what the builder measures against).** The feature is held to a claim that can fail. On a blind
benchmark of historical hands, split by manuscript, spanning at least five centuries, six languages and three scripts,
that no model, prompt or threshold was tuned on, and a third of which has never been on the web:

> a reader that runs entirely on one Mac, taught a hand from at most 400 lines a person corrected, reads whole pages
> of that hand as well as or better than the best public specialist model and the best cloud model read the same
> pages, tells the person which lines it has right with a confidence that is true, and uses what the archive repeats
> (the same hand, the same formulae, the same names) as a constraint, with every figure from pages held out before
> anyone looked.

The bar has five parts. Each is a number with a threshold, each is reported as met or not met by the builder's claim
round (`hands.claim.five-parts-each-met-or-not`), and a part that is not met is reported as not met. The same five
figures, computed on a person's own held-out pages, are what the hand's page tells that person in words.

| Part | What must hold | Threshold (on the report half of blind held-out pages) | What it is set against |
|---|---|---|---|
| 1. Few lines | a hand is learned from few corrected lines | whole-page character error as written at or under 10% with 50 lines on half the hands, and at or under 5% with 400 lines on three hands in four | about 11% on whole pages of unseen sources for the best specialist model with no training on the hand, and 10,000 words of ground truth per hand as the field's guidance ("Numbers to beat", rows G2 and F1) |
| 2. Against the field | the local reader is as good as the best there is | at 400 lines, error at or under that of (a) the best public specialist model for the script and (b) the best cloud model, asked both with no examples and with the same lines as examples, on the same pages by the same scorer, beyond the noise band; and on public benchmarks, by their own protocol, at or under the best published figure | rows B, G and V |
| 3. It knows | the confidence is a probability | expected calibration error of the word probability at or under 0.05 on every hand; trusted coverage (lines accepted unseen at 2% error or less) at or over 70% as the median over hands | no public reader reports this on historical hands (rows C) |
| 4. On a Mac | private and at archive scale | every figure of parts 1 to 3 from a Mac with 24 GB, no page leaving it; at most 7.5 seconds a page (80,000 pages in a week on one Mac) and at most 16 GB at peak | cloud services and GPU clusters (rows V, G) |
| 5. The archive constrains | redundancy is used and measured | with the nearest known hand, the corpus's own names and formulae and a second reader switched on, page error falls by a fifth or more, and errors on names by three in ten or more, against the same reader with them off | no public system reports it |

The unsolved part is not reading as such: frontier cloud models now read many well-represented hands well. What the
field has not put in one person's hands is reading that is few-shot, private, calibrated, honest about what is on the
page (nothing invented, nothing silently modernised), measured on whole pages of their own hand, automatic, and cheap
enough to run over an archive. The journey is that; parts 1 to 5 are how the builder knows it holds.

**Beside these: what the hand says about who and when.** The same vectors that start a new hand from its nearest
known hand also say that two pages years apart were written by one scribe, and bound when an undated page was written.
Each is a result an archivist asks for by name, each has public work to be measured against, and each is cheap once
the hand index exists: the same scribe, proposed with the evidence shown (section K), and the hand's part of a date,
as an interval with reasons (section L). The people and offices part of dating is `kg/reconstruct-the-record.md`'s.

**Where it lives.** The benchmark and the claim round: `scripts/blind_hands/` and its tests under
`fichero-server/tests/unit/scripts/`. The held-out draw and calibration: `training/held_out.py`,
`training/calibration.py`. The scorer: `training/evaluation.py`. The bands in the Reader:
`fichero/fichero/Models/Training/ReaderConfidenceBands.swift`, `ReaderLinesView`. The hand's one answer, the hand
index, the scribe sets and the date interval do not exist yet.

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
5. **The ceiling run** (2026-11-21, 2026-12-09). Open-licensed pages may be read once by frontier cloud models, the
   best Claude model and the best Gemini model, under a cap of 25 USD a week that a script enforces.
6. **What is shared** (2026-11-21, 2026-11-22). Adapters may be reused across projects by consent; lines only from
   openly licensed material; no score board is published.
7. **A figure needs enough behind it** (2026-11-22). A figure is shown only after 100 held-out decisions, or 5
   held-out pages in each half; below that the line says "not enough checked yet" and shows no number.
8. **The ambition** (2026-12-09). A result the field would find astonishing; the same scribe and the hand's part of
   dating sit beside reading, which stays the centre.
9. **A feature, not a publication** (2026-12-09). No preprint, no public report. The proof is what a person sees in
   Fichero about their own hands: a blind measurement on their own held-out pages, with calibration, the trusted
   share and a comparison with the readers they could use. The five parts and their thresholds stay as the internal
   acceptance bar the builder measures against.
10. **Anyone, with everything automatic** (2026-12-09). The capability is for any historian on their own material
    with no knowledge of machine learning: Fichero picks the held-out pages, decides when to teach and when the new
    reader takes over, speaks in plain words, needs no setup, and shows no benchmark vocabulary. The 24-hand
    benchmark is the builder's internal evidence, not the product.
11. **Automatic means recipe steps** (2026-12-09). Teaching, measuring and switching a hand's reader are steps of the
    recipe (Recipe > Step > Tool, ruled 2026-11-28). If a step is in the recipe it runs by itself, wherever the recipe
    puts it: this Mac, a cloud call, or the whole recipe on a cluster or on Hugging Face Jobs, inside the recipe's
    caps and its allow-cloud settings, with the results coming back the same way. If it is not in the recipe it is
    something the person chooses to run later, on a selection, in the place they pick.
12. **Four answers** (2026-12-09). The same scribe is built before dating from the hand. A hand's reader is compared
    only with the cloud readers the person has already set up in the Models window, inside their caps; nothing new is
    signed up for. The three hand steps are in a recipe for handwritten material by default, on this Mac, and can be
    taken out. A person with no cloud reader sees "not compared: your pages stay on this Mac", with no nudge.
13. **Three more answers** (2026-12-09). The five thresholds stay as the internal bar. The owner corrects a few
    held-out pages of each private hand, asked for in batches by the builder. The ceiling and the cloud baseline are
    the best Claude model and the best Gemini model, inside the cap of 25 USD a week.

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
- **What the tools ask of a person.** Training a model in the field's tools means assembling ground truth, choosing
  training and validation pages, choosing a base model and reading an error curve. `source/wide-onboarding.md` already
  shows each step's output on the person's own pages; `compute/correct-measure-distil.md` already rules one gesture,
  one queue and one progress line for every step. We adopt both and remove the remaining choices: the split, the
  moment to train and the switch are Fichero's, and the result is said in sentences.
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
which is small and private), so the builder's benchmark has to be its own.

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
- `source.compare.page-level-score` — **[OK]** (#8594) a page with no checked lines but an imported page transcription
  (one block, not lines aligned to the image) scores each reader against that text: `GET /api/documents/{id}/compare-readers`
  carries `page_score` (`level` "page-level", per reader `cer` and `wer`), after NFC and whitespace normalisation, so
  NFC and NFD forms score the same. Built: `compare_readings.page_level_score`. Test:
  fichero-server/tests/unit/api/test_compare_page_level_score_8594.py.
- **Two readers compared, on request.** `GET /api/documents/{page_id}/disagreement`
  (`api/routes/document/compare_readings.py`); nothing stores or fits the agreement.
- **Hands are records, not vectors.** `models/hands.py` and `api/routes/document/hands.py` keep the hands a person
  names (`source.hand.*`, `source/readings-and-apparatus.md`). There is no line-picture embedding, no hand index, no
  writer retrieval and no date from script; `workflows/tools/classify_script.py` asks a model for a script label.
- **A cloud cap and one egress gate** (`recipes/cloud_cap.py`, `llm/egress.py` `require_project_yes`); neither knows a
  page's licence, which is why the ceiling run has its own refusal.

### Why a person cannot teach Fichero a hand today (read from the code 2026-12-13)

The owner's finding, paraphrased: read-any-hand has specs and no working path to a person reading a hand. The path
has eight links; the table says where each stops, with the file and line, and which step of Stage 5 repairs it. A
person who uses only the app stops first at link 2 (the count they must reach is 2,000 lines and is shown nowhere);
the one break no patience gets past is link 5 (a reader trained on this Mac is never measured, so nothing can switch
to it).

| # | Link | What happens today | Evidence | Fixed by |
|---|---|---|---|---|
| 1 | Correct a line | Works: a correction is kept as a person's reading and counts as truth. It cannot be undone with ⌘Z. | `fichero-server/src/fichero_server/api/routes/document/segment_readings.py:1167`; `fichero/fichero/Views/Segments/CorrectThisLine.swift` | built (`hands.correct.line-in-place`, Step 1.5, owes the rest) |
| 2 | Know how far along they are | Four different counts decide what is offered (100 lines on 2 pages to compare, 2,000 lines to be offered training, 20 lines to fit confidence, 15 held-out pages to switch by itself, which at one page in ten is about 150 corrected pages), and the app shows none of them where the person corrects: one caption in Set Up, no line in the Reader. Below the count the training offer is dropped, with no greyed row and no figure. | `fichero-server/src/fichero_server/recipes/bakeoff.py:52-53`; `fichero-server/src/fichero_server/recipes/assemble.py:120`; `fichero-server/src/fichero_server/recipes/train_offers.py:256`, `:262`; `fichero-server/src/fichero_server/training/calibration.py:21`; `fichero-server/src/fichero_server/training/evaluation.py:583`; `fichero-server/src/fichero_server/training/held_out.py:27`; `fichero/fichero/Views/Onboarding/Stages/SetupStagePage.swift:162` | Steps 5.1, 5.3 |
| 3 | Imported transcriptions count | The engine's sentence tells the person to mark imported pages as ground truth; the app has no control that does it (the verb is reachable by AppleScript only). | `fichero-server/src/fichero_server/recipes/bakeoff.py:366-368`; `fichero/fichero/Services/AppleScript/ActionVerbRows3.swift:23`, `:127` | Step 5.3 |
| 4 | Teach | Training on this Mac runs, but the offer the app posts names no reader to start from, so the trainer starts from nothing and needs thousands of lines where a fine-tune needs hundreds. The only door is Project › Train › Train a Model…, which opens Set Up's last page; the sheet named for starting training starts nothing. | `fichero-server/src/fichero_server/recipes/train_offers.py:121-138`; `fichero-server/src/fichero_server/models/compute_requests.py:75`; `fichero-server/src/fichero_server/training/local.py:193-194`; `fichero/fichero/App/Menus/FocusedCommands/FocusedCommandButtons+Train.swift:47-65`; `fichero/fichero/Views/Inspector/Model/TrainingStartSheet.swift:6` | Steps 5.1, 5.3 |
| 5 | Measure the taught reader | **The break.** Training on this Mac ends by landing the reader and starts no evaluation. Training on Hugging Face Jobs starts one only when held-out pages were sent with the request, and no caller sends them. From the app the evaluation is reachable by AppleScript only. | `fichero-server/src/fichero_server/training/local.py:262-278` (no call to the evaluation); `fichero-server/src/fichero_server/training/job.py:422-429`; `fichero/fichero/Services/AppleScript/ActionVerbRows2.swift:23` | Step 5.2 |
| 6 | Switch to it | The rule that sets a better reader on the step is built and is called only at the end of an evaluation, which link 5 never starts. Once set, a run does read with the trained reader. A trained reader is not a card a comparison can list. | `fichero-server/src/fichero_server/training/evaluation.py:886`, `:973`; `fichero-server/src/fichero_server/training/cycle.py:92`; `fichero-server/src/fichero_server/recipes/cards.py:71` | Step 5.2; `source/readers.md` Step 2.2 |
| 7 | Be told, in plain words | The confidence bands are drawn only when an evaluation fitted them; there is no sentence that says how the hand was read before and is read now, and no place that lists a project's hands with their figures. | `fichero/fichero/Models/Training/ReaderConfidenceBands.swift`; `fichero/fichero/Views/Inspector/Model/ModelCycleSection.swift:33` | Step 5.3 (the sentence); Steps 2.7 and 2.9 (the hand's page) |
| 8 | Proof that it works | One test trains a real reader; none goes from corrections to a measured, switched reader, in the engine or the app. | `fichero-server/tests/unit/jobs/test_training_on_this_mac.py:267` | Step 5.4 |

Not a break, and worth knowing: the hands a person names are records nothing in training reads, so "per hand" is
today "per project" at every link (`hands.adapter.per-hand-on-the-measured-base`, Step 2.1). Stage 5 repairs the
path for the project's one reader; Stage 2 then cuts it by hand.

## The design

### The benchmark: blind hands, in three tracks

A **hand** is a set of pages in one writer's or one workshop's script, from manuscripts that can be told apart. The
benchmark is a versioned manifest of hands. Each hand has an **adaptation pool** (pages whose corrected lines a model
may learn from, up to 400 lines) and **held-out pages** (never seen by a model, a prompt or a threshold), and the two
never share a manuscript. The manifest holds ids, licences and counts, never pixels or text.

| Track | What is in it | Why it is there | May it leave the Mac |
|---|---|---|---|
| Public | hands from public benchmarks, under their published splits | so a figure sits beside the literature's, by the benchmark's own protocol | yes, where the licence is open |
| Open blind | open-licensed hands from HTR-United and library collections that no round has scored | the bar's main evidence; reruns on any build Mac | yes |
| Private | hands that have never been on the web, on the Macs their pages are on | a general model cannot have seen them; the leak-free part | never; listed in a second manifest that is not committed |

The claim round needs at least 24 hands: at least 8 in each track, at least five centuries, six languages and three
scripts between them, with the early-modern notarial hand among them because nothing reads it today. The private
hands' held-out pages are corrected by the owner, a few pages of each hand at a time: the builder asks for them in
batches, naming the pages, and a hand counts once its floor of person-checked pages is met (owner 2026-12-09).

Per hand and per configuration (a base reader, an adaptation method, what of the archive's redundancy is on), a round
reports: the page error at 0, 50, 100, 200 and 400 corrected lines; lines-to-target at 10% and 5%; expected calibration
error; the risk-coverage curve and trusted coverage at 2%; invented and dropped lines; seconds a page and peak memory.
A new hand is added each quarter and scored once before anyone tunes on it.

### What the person is shown, and what the builder checks

The same measurement exists twice. **For the person**, per hand, on their own project: the error on their held-out
pages, the calibration behind the bands, the trusted share, and the other readers they could use on the same pages,
all said in words on the hand's page, in the Reader and in the Train offer (section M). **For the builder**, on the
24 hands: the five parts of the internal bar, by the rules below. Nothing of the second is shown in the product or
published.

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
6. **Rerun on any build Mac.** The open tracks rerun from the manifest by one command, with the model ids and seed.

### Ground truth

The reference for a page is a person's word about it. Who the person is does not matter, and neither does what they
started from: a model's transcription that a person corrected line by line is a person's page once every line was
corrected or confirmed. This is `source/ground-truth.md`'s one rule, with no second rule here. Where no person has
checked a held-out page, a frontier model's reading may be the reference; the figure is then called *agreement*, never
error, and is never averaged with person-checked figures. No part of the internal bar rests on agreement, and no sentence shown to a person calls agreement an error.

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
bases? (b) What is the ceiling: the best Claude model and the best Gemini model on the open pages only, under 25 USD a week? (c) Is what is already stored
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
  on a paid expert, and no part of the internal bar is computed from a model-checked row. *Test (to write):*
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
  way it fell); `fichero-server/tests/unit/knowledge/test_check_set_held_out.py` (the draw per decision). **Built:** the draw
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
  Built (#9405): `metrics.totals` reports pooled, median and worst-page character error, repeated runs and the
  not-read failure rate over a round's pages (test_totals_report_median_and_worst_page).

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
  `fichero-server/tests/unit/training/test_evaluation_job.py` (the row on the card; the job's own model and page rows are `distill.eval.job`). The bake-off ranks by the policy that fits the checked text and its rows carry `batch_size` and `line_shapes` (`readers.bakeoff.policy-follows-the-convention`, `source/readers.md`). **Built:**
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
  Built (#9407): the read step's training is offered from 250 corrected lines when `counts["pretrained_base"]` names a
  pretrained base, from 2,000 otherwise, and the sentence says so (test_train_offered_at_250_lines_with_a_base in
  test_train_offers_5660.py); `counted` sets `pretrained_base` to the reader that read most pages when it is a Kraken or TrOCR reader Fichero knows.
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
  `fichero-server/tests/unit/training/test_vision_student_lands.py` (the line-pair student). The trainer preprocesses each line once and trains in micro-batches of 4 (#8314). **Built:** a
  vision-language LoRA student (Qwen3-VL 8B by default) trained on Hugging Face Jobs from line pairs and landed as an
  MLX model (`training/hf_vision_lora_train.py`, `training/mlx_landing.py`); its pairs are one line picture and the
  line reader's instruction. **Not built:** pairs of a whole page and its reading, training on a large-memory Mac, a
  check that the teacher's terms allow the readings as training data, and a benchmark run of the student. *Test to
  write:* test_vision_student_on_the_benchmark.py.

### G. In the Reader, the Inspector and the Train offer

- `hands.app.train-offer-shows-the-curve` — **[PARTIAL]** (#5440 → #6977) the Train offer says where the hand stands
  on its curve and what more lines should buy, from this hand's measured points or, before it has any, the nearest
  hand's: the count of corrected lines, the page error now, and the expected error after a named number more. An
  estimate is labelled as one. *Test:* `fichero-server/tests/unit/recipes/test_train_offers_5660.py` (the count; the names offer's readiness is covered in `test_names_train_offer.py`, #8125).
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
- `hands.ceiling.cap-is-enforced-by-the-script` — **[PARTIAL]** (#5368, #6978 → #7357) the ceiling run has a cap of 25 USD that
  the script enforces: before each request it prices the request from a committed price table (an unpriced model
  refuses), adds it to a ledger file, and stops before the request that would pass the cap, exiting with "stopped at
  the cap: N of M pages read". The ledger survives a restart and counts every earlier run, so a rerun cannot spend
  the cap twice; a page already read by the same model and prompt is reused, never sent again; the actual cost
  returned by the provider replaces the estimate in the ledger. No flag raises the cap: it is a constant changed by a
  commit. *Test:* `fichero-server/tests/unit/scripts/test_ceiling_cap_stops_the_run.py` (the request that would pass
  the cap is not made; a second start with a full ledger makes none; an unpriced model refuses). **Built:** the cap as
  25 USD in all, with the ledger, the reuse and the refusals (`scripts/blind_hands/ceiling.py`). **Not built:** the cap
  as 25 USD a week (owner 2026-12-09): the ledger counts every earlier run, so a week's spend is not told apart from
  the total; and the committed price table prices no model yet, so no run can start until it names the two.
- `hands.stage0.go-rule-is-in-the-report` — **[GAP]** (#5441 → #6967) the Stage 0 report ends with the two tests and
  their answers: some configuration brings the notarial hand to under 15% page error with 400 lines or fewer; and
  confidence separates right lines from wrong at AUROC 0.85 or better. With both met it says go; otherwise it names
  the one that failed and the figure it reached. *Test (to write):* test_blind_hands_go_rule.py.

### I. The internal bar, and sharing what was learned

The `hands.claim.*` lines are the builder's acceptance bar (owner 2026-12-09). Their reports are read by the builder
and the manager; none is shown in the product and none is published.

- `hands.claim.numbers-to-beat-are-committed` — **[GAP]** (#7357) the figures the claim is set against are one
  committed table beside the manifest: per row the benchmark or collection, the system, the figure, its metric and
  grain (lines or page, which normalisation, seen or unseen hand), the source's address, the date it was read, and
  whether the source page itself was read. A report prints these beside our figures in a column of their own, never
  averages them with ours, and refuses a row with no source. "Numbers to beat" above is that table's first content.
  *Test (to write):* test_numbers_to_beat_table.py (a row with no source refuses; a quoted figure is never in a mean).
- `hands.claim.baselines-run-on-the-same-pages` — **[GAP]** (#7357) for each hand the round runs, on the same held-out
  pages and by the same scorer: the best public specialist models for the script (the catalogue's Kraken and
  transformer readers, `source/readers.md`), a general open vision-language model on this Mac, and, on the open tracks
  only, two frontier cloud models through the ceiling run, the best Claude model and the best Gemini model (owner
  2026-12-09), each named in the price table before the run and each asked once with no examples and once with the
  hand's adaptation lines as examples. Each row says its model id, its prompt's hash and whether it could have seen the page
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

### M. The person's journey (the product)

Everything here is automatic and said in plain words. It is built from lines other specs own, which it cites and does
not restate: one gesture, one queue and one progress line (`correct.ui.one-gesture`, `correct.ui.least-sure-first`,
`correct.ui.progress-line`); the error per hand with its range (`measure.error.per-step-hand-project`,
`measure.error.range-is-stated`); the step's one answer and its Models row (`loopstate.answer-carries-the-measure`,
`loopstate.models-row-shows-four`); the switch rule (`loopstate.switch-only-when-measured-better`); the training offer
(`training.propose.at-threshold`); and Set Up's questions about the material and its compare view
(`wide.suggest.script-steers-reader-segmenter-training`, `wide.compare.one-view-from-the-pager`).

- `hands.journey.one-answer-per-hand` — **[GAP]** (#5941 → #7388) engine. One answer per hand of a project gives what
  every surface says about it: its stage (not read well yet; learning, N more lines asked for; teaching now; measured;
  a better reader is in use), the lines corrected, the error on the report half of the person's held-out pages with
  its range, the trusted share, the calibration error, the readers it was compared with, and for each stage the code
  of one sentence with its figures. It is `loopstate.answer-carries-the-measure` with the hand as the scope; the
  Reader, the Inspector, Models, the Training window and the Train offer read it and compute none of it. Under the
  floor of `hands.truth.every-figure-says-its-reference` the answer carries no figure and the sentence says how many
  more pages need a correction. *Test (to write):* test_hand_answer.py (five planted states give the five stages; a
  hand under the floor has a sentence and no figure).
- `hands.journey.no-setup-first-hand` — **[GAP]** (#5456 → #7388) engine. A project's first pages in a hand are read
  with no question beyond those Set Up already asks about the material: the engine picks the measured-best reader for
  the script (`source/readers.md`), and the person is never asked to choose a model, a split, a threshold, a number of
  lines or a place to train. A hand is the one the person named in Set Up or, once the hand index exists, the group
  the index finds; a page whose hand is not known belongs to the project's default hand, so the journey works before
  any hand is named. Where no reader exists for the script the answer says so and still asks for lines
  (`wide.picker.empty-says-why`). *Test (to write):* test_first_hand_needs_no_setup.py (a new project with imported
  pages reaches the stage "not read well yet" with no request that carries a model, a split or a threshold).
- `hands.journey.plain-words-no-benchmark-vocabulary` — **[GAP]** (#5836 → #7388) engine. Every sentence of the
  hand's answer is written once, in the engine, in plain words: "About 4 words in 100 are wrong", "You can trust 7
  lines in 10 without checking them", "Checked on 12 of your pages that Fichero never learned from", "Better than the
  other readers on your pages". No sentence, label, menu item or tooltip of the journey's surfaces uses a word of a
  committed list (among them CER, WER, calibration, held-out, benchmark, adapter, LoRA, fine-tune, epoch, checkpoint,
  ground truth), and a guard fails on one. The technical figures stay available behind one Details disclosure on the
  hand's page, where the list does not apply; the Reader legend's calibration figure moves there. *Test (to write):*
  test_plain_words_guard.py (a sentence with a listed word fails; every stage's sentence renders with its figures).
- `hands.journey.compared-with-readers-they-could-use` — **[GAP]** (#5440 → #7388) engine. When a hand's reader is
  measured, the readers the person could otherwise use are run on the same held-out pages by the same scorer: the
  specialist readers on this Mac or free to download for the script, and only those cloud readers the person has
  already set up in the Models window, inside their caps and the project's cloud answer (`llm/egress.py`
  `require_project_yes`, `recipes/cloud_cap.py`). Nothing new is signed up for, no key is asked for and no reader is
  suggested for the comparison (owner 2026-12-09). A person who has set up no cloud reader, or whose project keeps
  its pages on this Mac, sees one line, "not compared: your pages stay on this Mac", with no nudge to allow the cloud
  and no figure borrowed from elsewhere; nothing is sent to find out. The sentence says "as good as or better than" only where the difference is beyond the project's
  noise band on the report half; otherwise it says which reader is better and by how much, or "too close to tell". A
  reading made for the comparison is kept as a reading of that page and reused, never run twice
  (`training.ab.same-pages-one-scorer`). *Test (to write):* test_hand_compared_with_other_readers.py (a project that
  said no to the cloud makes no request and shows the one not-compared line; a cloud reader that is not set up in
  Models is never run or named; a difference inside the noise band reads "too close to tell").
- `hands.journey.asks-for-the-lines-that-teach-most` — **[GAP]** (#6280 → #7389) engine. For a hand that is not read
  well the answer carries an ask: a number of lines and the lines themselves, taken from the step's one queue
  (`correct.ui.least-sure-first`) and spread over at least ten pages so that the silent draw has pages to set aside.
  The number is the next point of the hand's curve (50 for a first hand; fewer where the nearest hand's curve says
  fewer will do). The ask is renewed only when the last one was answered and the hand is still short of its target;
  a person who ignores it is not asked again for that hand until they correct a line in it. *Test (to write):*
  test_hand_asks_for_lines.py (the lines come from the queue's order and span ten pages; an unanswered ask is not
  repeated).
- `hands.journey.teaches-by-itself` — **[GAP]** (#5941 → #7389) engine. When a hand has the corrected lines of its
  next curve point and the held-out floor, the recipe's Teach This Hand step runs by itself
  (`hands.recipe.teach-measure-switch-are-steps`, `hands.recipe.runs-by-itself-or-later`): a per-hand reader on the
  measured base (`hands.adapter.per-hand-on-the-measured-base`), on the place the recipe puts the step (this Mac by
  default, gently, `training.place.this-mac-gentle`), as a job the person can see and stop in Activity
  (`loopstate.activity-groups-the-loop`). No sheet opens and no place, base or setting is asked for. Where this Mac
  cannot do it (memory, by `training.fit.by-memory-before-start`) the hand's answer says so and names the places the
  step could be put on. Where the step is not in the recipe, nothing starts: the answer says the hand is ready to be
  taught and the person runs the step when they choose. *Test (to write):* test_hand_teaches_by_itself.py (the
  fiftieth line with the floor met starts one job and no second; a Mac too small starts no job and names the other
  places; a recipe without the step starts nothing).
- `hands.journey.takes-over-by-itself-and-says-so` — **[GAP]** (#4951 → #7389) engine. A reader taught for a hand is
  measured on the report half of the person's held-out pages. The measuring is the recipe's Measure the Reader step and the switch its Use the Better Reader step
  (`hands.recipe.teach-measure-switch-are-steps`); in a recipe that has them, both run by itself. If the reader passes the one gate (`loopstate.switch-only-when-measured-better`,
  `source.train.adopt-only-past-the-noise-band`) it becomes that hand's reader, as one audited, undoable action; pages of the hand that no person corrected are read again as a
  job, a person's corrections are never overwritten, and the earlier readings are kept as versions. The answer's
  sentence says what changed ("Fichero now reads this hand better: about 4 words in 100 wrong, was 31") and offers
  Undo. If it does not pass, nothing changes and the sentence says how many more lines are asked for. *Test (to
  write):* test_hand_takes_over_by_itself.py (a better reader switches that hand only and leaves a corrected line
  alone; a too-close one does not switch; undo restores the earlier reader).
- `hands.journey.second-hand-starts-from-the-nearest` — **[GAP]** (#5341 → #7389) engine. A hand that is new to the
  project starts from the reader of the nearest hand the project knows (`hands.index.nearest-hand-starts-the-new-one`),
  and its answer says so in the person's own name for that hand ("This looks like the hand of the 1740s register;
  starting from what Fichero learned there"). Its first ask is for the number of lines the nearest hand's curve says
  will reach the target from that start, and its hand page says how many lines the first hand needed and how many
  this one did. *Test (to write):* test_second_hand_starts_nearer.py (a second hand near the first is asked for fewer
  lines than a first hand, and its answer names the first).
- `hands.journey.app-the-hands-page` — **[GAP]** (#5161 → #7390) in the Swift client one view, the hand's summary,
  draws the engine's answer and is shown in three places: the Inspector's Hand section for the page in view, the
  hand's row in Models (`loopstate.models-row-shows-four`), and the Training window. It shows the stage's sentence,
  the words-in-a-hundred and trusted-share sentences, the comparison with the other readers as rows, the lines
  corrected, and Details. The Train offer shows the same sentence and what more lines should buy
  (`hands.app.train-offer-shows-the-curve`). What the person sees is in section "What the person sees". *Test (to
  write):* HandSummaryTests.swift (the five stages from stub answers; no figure under the floor; the comparison rows).
- `hands.journey.app-asks-and-tells-in-the-reader` — **[GAP]** (#5499 → #7390) in the Swift client the ask is shown
  once per hand as a sheet on the window ("Fichero does not read this hand well yet. Correct 50 lines and it will
  learn it." with Correct Lines and Not Now), and afterwards as a count in the Reader's status line; Correct Lines
  enters the queue with the first asked line focused (`hands.correct.line-in-place`). When a better reader has taken
  over, the Reader's status line says so with Undo; teaching in progress is a line, never a sheet. *Test (to write):*
  ReaderHandAskTests.swift (the sheet once per hand; Correct Lines focuses the first asked line; the news line carries
  Undo).

### N. Teaching, measuring and switching are recipe steps

Owner 2026-12-09: "automatic" is not a hidden mechanism. It is the project's recipe running three more steps. What a
step is, how it is put on a place, how a recipe is sent whole and how results land are other specs' lines, cited
here: the recipe's steps and places (`source/recipe-designer.md`: `designer.how.teach-as-you-go`,
`designer.place.per-step-place-covers-every-place`, `designer.run.path-moves-are-offers`); the places for training
and their prices (`compute/training-and-evaluation.md`: `training.place.compared`, `training.place.this-mac-gentle`,
`training.place.hf-priced-first`, `training.place.slurm`, `training.place.cost-before-train`,
`training.place.nothing-leaves-until-train`, `training.flow.what-comes-back`); the cluster
(`compute/hpc-runner-acenet.md`: `compute.hpc.training-is-a-place`, `compute.hpc.plan-before-send`); a recipe's steps
at scale (`compute/recipe-steps-at-scale.md`: `compute.recipe.fuse-same-place-steps`, `compute.recipe.done-is-landed`);
and the rulings of `compute/remote-compute.md`.

- `hands.recipe.teach-measure-switch-are-steps` — **[PARTIAL]** (#5941 → #7389) engine. A project's recipe has three
  steps for a hand's reader, each a step like any other (Recipe > Step > Tool), listed in the recipe, declared in the
  step contract (`stepcontract.every-step-declares-six`) and shown in Activity under the run: **Teach This Hand** (the
  job `train-a-model`, scoped to one hand; its tool is the trainer for the base), **Measure the Reader** (the
  evaluation job, `distill.eval.job`, on the report half of the person's held-out pages, with the comparison of
  `hands.journey.compared-with-readers-they-could-use`), and **Use the Better Reader** (the gate and the switch,
  `loopstate.switch-only-when-measured-better`). The journey of section M is these three steps run in order per
  hand; no code path teaches, measures or switches a hand's reader except through them. *Test:*
  `fichero-server/tests/unit/recipes/test_assemble_by_rule.py` (a recipe carries the train step). **Built:** the job
  `train-a-model` in the job registry and in an assembled recipe (`recipes/jobs.py`, `recipes/assemble.py`), for the
  project. **Not built:** the step scoped to a hand, Measure the Reader and Use the Better Reader as recipe steps,
  and the rule that nothing else teaches or switches. *Test to write:* test_hand_recipe_steps.py.
- `hands.recipe.runs-by-itself-or-later` — **[GAP]** (#5941 → #7389) engine. The rule is one (owner 2026-12-09). A
  step that is in the recipe runs by itself when its condition is met, on the place the recipe puts it (this Mac, a
  cloud call, or with the whole recipe on a cluster or on Hugging Face Jobs), inside the recipe's caps and its
  allow-cloud settings; what it will cost was shown and agreed when the recipe was set up or sent, so nothing is
  asked again. Only a cap or the allow-cloud answer can hold it, and the hold says which and how to change it
  (`source.train.caps-apply-to-training`, `llm/egress.py`). A step that is not in the recipe never runs by itself:
  the person runs it later, on a selection (pages, a folder, a hand), in the place they pick, with its plan and price
  shown before it starts (`training.place.cost-before-train`), as one audited action. A recipe assembled for
  handwritten material has the three steps by default, on this Mac (owner 2026-12-09), and the person can take any of
  them out or put it back as with any step (`wide.ready.adding-a-step-is-on-its-stage-page`). *Test (to write):*
  test_hand_step_by_itself_or_later.py (a step in the recipe on a priced place runs by itself inside the cap and is
  held in words past it; a step not in the recipe starts only by the person's action on a selection, with a place).
- `hands.recipe.each-step-on-the-place-they-choose` — **[GAP]** (#5238 → #7394) engine. Each of the three steps can
  be put on any place the person has allowed (`designer.place.per-step-place-covers-every-place`): this Mac, another
  Mac of theirs, Hugging Face Jobs, or the cluster (`compute.hpc.training-is-a-place`), each row with whether it fits,
  its time, its price or allocation and what leaves this Mac (`training.place.compared`). The plan is shown and
  agreed before anything is sent (`training.place.cost-before-train`, `compute.hpc.plan-before-send`,
  `training.place.nothing-leaves-until-train`). The held-out draw is made on this Mac before anything is sent and
  travels with the step, so no place trains on a held-out page (`hands.heldout.every-builder-refuses`); Measure the
  Reader sends held-out pages to another place only as that step's own package and only where the project allowed
  the pages to leave. *Test (to write):* test_hand_steps_on_a_place.py (Teach This Hand set to a remote place builds
  a package with no held-out page; a project whose pages may not leave measures on this Mac).
- `hands.recipe.whole-recipe-elsewhere-comes-back-the-same` — **[GAP]** (#5642 → #7394) engine. The whole recipe, the
  three steps included, can be sent to a cluster or to Hugging Face Jobs as one run
  (`compute/recipe-steps-at-scale.md`, the one sheet before anything is sent). What comes back lands as a local run's
  results do: the readings as readings of their pages, the taught reader as a model node with its card
  (`training.flow.what-comes-back`), the measurement on the card (`distill.eval.stored-on-the-model-node`), and a
  step is done only when its result has landed (`compute.recipe.done-is-landed`). The hand's answer and its sentences
  are the same whichever place ran the steps, and say where each ran. Use the Better Reader is applied on this Mac
  when the results land, by the same gate, and is undoable the same way. *Test (to write):*
  test_hand_recipe_elsewhere_lands_the_same.py (the same fake run landed from a remote place and run locally give the
  same hand answer apart from the place named).
- `hands.recipe.app-steps-in-the-recipe-or-on-a-selection` — **[GAP]** (#6052 → #7395) in the Swift client the three
  steps are listed in the recipe with every other step, each with Add or Take Out and a Where menu of the places the
  person allowed, with the price beside a priced place. A step that is not in the recipe is run from a selection, by
  the same commands every step has on a selection: Teach This Hand…, Measure the Reader… and Use the Better Reader…,
  each opening one sheet with the place and the price before it starts. The hand's page says which of the three the
  recipe runs by itself and which wait for the person. Nothing here uses the plain-words list's words. *Test (to
  write):* HandRecipeStepsTests.swift (the three rows with Where; a step taken out shows no automatic start and is
  offered on a selection; the sheet shows the place and the price).

### O. The working path, repaired first (owner 2026-12-13)

The lines that close the breaks of "Why a person cannot teach Fichero a hand today". They change built code and
wait on no measurement: Stage 5 runs before Stage 0's report. Each works for the project's one reader, and
Stage 2's lines then make it true per hand. A train step, a measure step and a switch step are steps of the recipe
(section N; `source/processing-model.md` for Recipe, Step and Tool).

- `hands.path.one-readiness-answer` — **[BROKEN]** (#5441, #7051) engine. One answer per project says where
  teaching stands, from one table of counts read by every caller: the corrected lines and pages now; and for each
  next thing (compare readers, teach a reader, measure it, switch by itself) whether it is ready, and if not how
  many more lines or pages it needs, as a sentence. The training offer is in the answer from the first corrected
  line, not ready, with its count; it is never dropped. *Today:* link 2 of the table. Acceptance: a project with
  40 corrected lines on 2 pages answers four rows, each with "needs N more"; at each threshold the row turns
  ready; the comparison, the train offer and the adoption rule read their counts from this table and no other
  constant. *Tests (to write):* `test_one_readiness_answer.py`.
- `hands.path.teach-starts-from-the-current-reader` — **[BROKEN]** (#6974, #7389) engine. The train offer for a
  reading step names the reader the step reads with as the one to start from, whenever that reader can be taught
  further (a Kraken reader today), and the trainer fine-tunes it; only a step whose reader cannot be taught trains
  from nothing, and the offer says which of the two it is. A fine-tune is offered from the smaller count of the
  readiness table (open question 1). *Today:* link 4. Acceptance: with a Kraken reader on the step, the offer's
  parameters carry it as `base` and the trainer's command loads it; with Apple Vision on the step the offer says
  it trains from nothing and needs the larger count. *Tests (to write):*
  `test_train_offer_starts_from_the_steps_reader.py`.
- `hands.path.measured-when-training-ends` — **[BROKEN]** (#7389, #7052) engine. Every training, on this Mac or
  elsewhere, ends by starting the evaluation on the project's held-out pages, which the engine draws itself
  (`hands.heldout.*`); no caller sends them. The taught reader and the reader it started from are both measured,
  the figures land on the taught reader's card, and the one rule for switching runs
  (`source.train.adopt-only-past-the-noise-band`). With too few held-out pages for the rule, the reader is still
  measured, the figure carries its range and the count of pages, and the switch is offered to the person, never
  made by itself (open question 2). Nothing to measure is said in words. *Today:* links 5 and 6. Acceptance:
  training on this Mac over a seeded project ends with an evaluation job whose result names both readers; past
  the band with enough pages the step's reader changes, with its audit row; with 3 held-out pages the step keeps
  its reader and the answer carries the offer. *Tests (to write):*
  `test_training_ends_with_a_measurement.py`.
- `hands.path.app-shows-the-count-and-the-doors` — **[GAP]** (#7051, #7390) app. Where a person corrects (the
  Reader) and on the reading step (the Inspector), one line says the readiness answer's next sentence ("212
  corrected lines; 88 more and Fichero can teach a reader from them"), and when a thing is ready the line carries
  its button: Compare Readers…, Teach a Reader…. Teach a Reader… opens the one sheet that says what will be
  taught from what, where, and starts it; the menu command opens the same sheet. An imported transcription has
  Mark as Ground Truth (and its undo) on the page's and the selection's context menu and in the Edit menu.
  *Today:* links 2, 3 and 4. Acceptance: correcting a line changes the count in the Reader's line without a
  reload; at the threshold the button appears; the sheet's Start posts the engine's offer unchanged; Mark as
  Ground Truth on an imported page raises the count. *Tests (to write):* `TeachingReadinessLineTests`,
  `TeachReaderSheetTests`, `MarkGroundTruthCommandTests` in fichero/Tests/Unit/general/Models/.
- `hands.path.app-says-what-changed-and-offers-the-switch` — **[GAP]** (#7390, #7052) app. When a taught reader
  has been measured, the project says so in one sentence in the plain words of the measures (it read 18 of 100
  characters wrong before and 6 now, on 4 of your pages it never saw), in Activity's row for the training, on the
  reading step and in the Reader's line; with Use This Reader when the engine offers the switch, and "Fichero now
  reads with it" with Undo when the engine made it. The confidence bands follow the fit that evaluation wrote.
  *Today:* link 7. Acceptance: a finished evaluation with an offer shows the sentence and the button in the three
  places; pressing it changes the step's reader and the sentence; Undo restores it. *Tests (to write):*
  `TaughtReaderNewsTests` in fichero/Tests/Unit/general/Models/.
- `hands.path.works-end-to-end` — **[GAP]** (#5441) the acceptance of the working path, run as a person runs it,
  on the seeded synthetic hand of the test fixtures (generated lines in a font no shipped reader reads well, with
  their true text), nightly on a runner Mac with a screen; the real trainer and the real readers, nothing stubbed.
  **Engine:** read the pages; apply the true text as a person's corrections to enough lines; the readiness answer
  turns ready; the offer fine-tunes from the step's reader on this Mac; the evaluation starts by itself; the
  taught reader's error on the held-out pages is lower than the starting reader's by more than the band; the
  switch is made or offered as the rule says; a new run reads a page with the taught reader. **App (UI test):**
  open the seeded project part-corrected; see the count in the Reader; correct lines to the threshold; Teach a
  Reader…, Start; see Activity's row to its end; see the sentence of what changed; Use This Reader; re-read a page
  and see its text change. *Tests (to write):*
  `test_teach_a_hand_e2e.py`; `TeachAHandUITests` in fichero/Tests/UI/mac/.

### P. Measure before optimise (owner plan 2026-12-30, #9353)

The first slice is measurement only: nothing is tuned, promoted or published until a measured table exists. The
rules below are the reviewed decisions on that table; `compute/model-quality-loop.md` owns the experiments and
`roadmap/read-any-hand-flywheel.md` owns the loop.

- `hands.measure.first-slice-one-project` — **[GAP]** (#9353) the first slice is one Spanish project: about 300
  random, person-checked lines across at least three hands, 4 to 5 readers run by replay on the same lines, one
  fine-tune on the existing Hugging Face Jobs trainer, and one table with intervals, substitution counts, cost per
  run and the agreement-versus-error curve. *Tests (to write):* `test_measure_first_slice.py`.
- `hands.measure.audit-sample-hash-drawn` — **[GAP]** (#9353) scoring uses only a random, hash-drawn, fully
  person-checked audit sample, split into the fit and report halves of the existing `hands.heldout.*` split.
  Lines where readers disagree are for triage and training, never the test set; unanimous lines are included.
  *Tests (to write):* `test_measure_audit_sample.py`.
- `hands.measure.agreement-is-not-accuracy` — **[GAP]** (#9353) agreement between readers is calibrated against the
  audit error of each hand, and the agreement-versus-error curve is reported; agreement alone is never reported as
  accuracy. *Tests (to write):* `test_measure_agreement_curve.py`.
- `hands.measure.blind-check-part-of-audit` — **[GAP]** (#9353) part of the audit is transcribed blind from the
  image; the confirm queue hides which reader drafted a line and rotates the drafts; an illegible or uncertain mark
  may be recorded as such; the transcription convention is written down. *Tests (to write):*
  `test_measure_blind_check.py`.
- `hands.measure.paired-same-lines` — **[GAP]** (#9353) readers are compared on the same lines, with intervals
  clustered by page; many candidates are screened on the fit half, and one challenger is confirmed against the
  incumbent on the sealed report half; exploring, reporting and promotion each have their own threshold.
  *Tests (to write):* `test_measure_paired_stats.py`.
- `hands.measure.no-train-on-scored-lines` — **[GAP]** (#9353) no line is both scored and trained on; duplicates and
  adjacent crops are grouped so they fall on one side; cross-hand claims use held-out hands or manuscripts.
  *Tests (to write):* `test_measure_leakage_groups.py`.
- `hands.measure.substitution-defined` — **[GAP]** (#9353) the report gives character and word error rates and a
  defined real-word-substitution count: plausible substitutions, names, dates, invented or omitted lines, and
  confident readings of illegible text, each with its rule written beside it. *Tests (to write):*
  `test_measure_substitution_measure.py`.
- `hands.measure.same-evidence-same-decision` — **[GAP]** (#9353) the same recorded evidence gives the same decision;
  cloud generations and GPU training are recorded, not assumed repeatable, and run-to-run instability is measured.
  *Tests (to write):* `test_measure_determinism_record.py`.
- `hands.measure.common-pages-only` — **[GAP]** (#9353) readers are ranked only on pages every candidate has read;
  a coverage below the full set is refused rather than accepted at 80%, and the noise band comes from the winner's
  pages only. *Tests (to write):* `test_evaluation_common_pages.py`.
- `hands.measure.experiment-written-before-run` — **[GAP]** (#9353) each hypothesis and its decision rule is written
  before its run; negative results are kept; the cost of each run is recorded. *Tests (to write):*
  `test_measure_experiment_log.py`.
- `hands.measure.publish-only-cleared-projects` — **[GAP]** (#9353) a model or dataset is published only from a
  project cleared for it; read-any-hand stays a feature and not a publication by default; each release needs the
  owner's approval. *Tests (to write):* `test_export_release_dry_run.py`.
- `hands.measure.confirmed-lines-are-ours` — **[GAP]** (#9353) a line the owner has confirmed counts as the owner's
  for training, whatever model drafted it. *Tests (to write):* `test_confirmed_lines_train.py`.
- `hands.measure.project-places-per-project` — **[GAP]** (#9353) where a project's material may go (cloud, Hugging
  Face, ACENET) is a per-project setting in the existing places and cloud permissions; remote training stages a
  private package behind the existing egress gate. *Tests (to write):* `test_project_places.py`.
- `hands.measure.release-dry-run-cleared-only` — **[GAP]** (#9353) the release dry run for a model and a dataset
  runs on cleared projects only and writes what would be published, without publishing it. *Tests (to write):*
  `test_export_release_dry_run.py`.
- `hands.measure.searchable-pdf-in-scripts` — **[GAP]** (#9353, #9350) a script that writes a PDF writes a
  searchable one. *Tests (to write):* `test_export_searchable_pdf.py`.

## What the person sees

- **How far along teaching is** (`hands.path.app-shows-the-count-and-the-doors`,
  `hands.path.app-says-what-changed-and-offers-the-switch`). *Opener:* one line under the Reader's text and on the
  reading step in the Inspector; Project › Train › Teach a Reader… opens the same sheet as the line's button.
  *Empty:* nothing corrected yet: "Correct a line and Fichero starts counting", no figure. *Loading:* the line is
  blank until the readiness answer arrives, never a count from another project. *Error:* one line saying the count
  could not be read; the buttons stay off. *Acceptance:* the count changes as a line is corrected; at each threshold
  the line carries that thing's button; after a taught reader is measured the line is the sentence of what changed,
  with Use This Reader or Undo.
- **Word confidence in the Reader.** *Opener:* the legend appears under the line with the first calibrated reading the
  person opens in the Reader's Lines mode; View > Show Word Confidence turns the layer off. *Empty:* no calibrated
  reading (the reader has no fit): no tint, and the line says "not calibrated yet". *Loading:* the words show untinted
  until the bands arrive with the readings. *Error:* the bands cannot be fetched: the words show as plain text and one
  line says the confidence could not be loaded. *Acceptance:* a calibrated reading shows every word in one of the four
  bands with its mark and the legend (bounds, the fit's date and error); an uncalibrated one shows no tint and says
  why; a failed fetch shows plain words and one line saying so, never a tint from an earlier reading.
- **The hand's page.** *Opener:* the Inspector's Hand section for the page in view, the hand's row in the Models
  window, and the Training window; all three show the one summary. *Empty:* a hand with nothing corrected: "Fichero
  has not learned this hand yet", the ask, and no figure. *Loading:* the hand's name and stage first, the figures when
  the answer arrives. *Error:* one line saying the hand's figures could not be read; no stale figure. *Acceptance:*
  for a measured hand, the stage's sentence, the words-in-a-hundred sentence with its range, the trusted share, the
  other readers as rows (each with its sentence or "not compared: your pages stay on this Mac"), the lines corrected,
  and Details; no word of the plain-words list anywhere outside Details.
- **The ask and the news.** *Opener:* a sheet on the window, once per hand, the first time a page of a poorly read
  hand is opened in the Reader; afterwards the Reader's status line. *Empty:* a hand that is read well: no ask.
  *Loading:* none; the ask is shown only when the answer has it. *Error:* teaching that failed says so in the status
  line in words and offers Try Again. *Acceptance:* Correct Lines enters the queue at the first asked line; Not Now is
  kept for that hand; a reader that took over is announced in the status line with Undo.
- **The three steps.** *Opener:* the recipe's step list (Set Up and the recipe's page); for a step that is not in
  the recipe, the selection's menu and the hand's page. *Empty:* a hand with too few corrected lines: the steps are
  listed as "not ready: N more lines". *Loading:* the step's name first, its place and price when the plan arrives.
  *Error:* a step that failed says why in words on its row and offers Run Again; a held step names the cap or the
  allow-cloud answer that holds it. *Acceptance:* a step in the recipe runs by itself on the place the recipe puts
  it; a step taken out runs only when the person runs it on a selection, after a sheet with its place and price; a
  run sent elsewhere shows the same sentences when it lands.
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
| `training.propose.at-threshold` (#5440, #5941) | `compute/training-and-evaluation.md` | for the read step, teaching is the recipe's Teach This Hand step: in the recipe it runs by itself on the place the recipe puts it, inside the caps and allow-cloud settings; not in the recipe, the person runs it later on a selection (`hands.recipe.runs-by-itself-or-later`, owner 2026-12-09) |
| `loopstate.switch-only-when-measured-better` (#4951, #5337) | `compute/correct-measure-distil.md` | the gate is unchanged; for a hand's reader the switch is the recipe's Use the Better Reader step: by itself where the step is in the recipe, undoable; by the person where it is not (`hands.recipe.teach-measure-switch-are-steps`, owner 2026-12-09) |
| `correct.ui.progress-line` (#6283), `hands.calib.four-bands-in-the-reader` | `compute/correct-measure-distil.md`, this spec | their wordings follow `hands.journey.plain-words-no-benchmark-vocabulary`; technical figures sit behind Details |
| `xcorpus.link.same-hand` (#5341), `canvas-organize.hand.same-hand-sets` (#5550) | `explore/connections-across-corpora.md`, `ui/canvas-organize.md` | unchanged; both read section K's proposals and the one hand index, and compute no vectors of their own |

## Retired ids

| Id | Was | Now |
|---|---|---|
| `hands.share.open-benchmark-and-board` | the open part of the benchmark and its board are published | retired: superseded on 2026-11-22 by `hands.share.open-manifest-is-a-fixture-no-board` (no board) |
| `hands.claim.published-report` | proposed: the claim round's report published once as a paper or preprint | retired by the owner's ruling of 2026-12-09: this is a feature of the app, not a publication; no preprint and no public report. The proof is what the person sees about their own hands, `hands.journey.*` (section M); the claim round stays the builder's internal bar |

## Build order

Measurement first: Stage 0 is scripts and a report, and is the only stage that runs while the roadmap holds this
spec at "measurement only". Stages 1 and 2 are product code, each step 25 files or fewer; Steps 2.7 to 2.11 are the
person's journey, which is the product. Stage 3 sits beside it. Stage 4 is the builder's internal bar. A step that names a line of another spec waits for that spec's step; it does not rebuild
it. **Stage 5 is built first** (owner 2026-12-13): it repairs the built path from a correction to a measured, switched
reader, changes no figure the measurement reports, and is not held by "measurement only". `compute/correct-measure-distil.md` Steps 1.1 to 4.2 (#7043 to #7050, this milestone) are built before Steps 1.5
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

#### Step 0.4 — The ceiling: two frontier models on open pages, stopped at 25 USD a week (#6978)
- Behaviours: `hands.ceiling.open-pages-only`, `hands.ceiling.cap-is-enforced-by-the-script`
- Tests: fichero-server/tests/unit/scripts/test_ceiling_open_pages_only.py, fichero-server/tests/unit/scripts/test_ceiling_cap_stops_the_run.py
- Depends on: 0.1
- Size: S

Server. Built and closed as a cap of 25 USD in all. Left, under #7357: the cap counted by the week, and the price
table naming the best Claude model and the best Gemini model; the run itself is made in Step 0.5.

#### Step 0.5 — The field's baselines on the same pages, and what counts as an error (#7357)
- Behaviours: `hands.claim.numbers-to-beat-are-committed`, `hands.claim.baselines-run-on-the-same-pages`, `hands.claim.public-protocol-beside-the-whole-page`, `hands.metric.as-written-is-the-headline`, `hands.metric.invented-and-dropped-lines-counted`
- Tests: test_numbers_to_beat_table.py, test_baselines_same_pages.py, test_public_protocol_row.py, test_as_written_headline.py, test_invented_and_dropped_lines.py
- Depends on: 0.1, 0.2, 0.4
- Size: M

Server. The committed table of the field's figures; the specialist, open and cloud baselines on each hand's held-out
pages; the public protocol beside the whole page; the as-written headline and the normalisation rate; invented and
dropped lines. The Stage 0 report then says where the field stands on these pages, which is what parts 1 and 2 of the
claim are set against.

#### Step 0.6 — The first slice: one Spanish project, about 300 person-checked lines, the audit sample and the blind check (#9353)
- Behaviours: `hands.measure.first-slice-one-project`, `hands.measure.audit-sample-hash-drawn`, `hands.measure.blind-check-part-of-audit`
- Tests: test_measure_first_slice.py, test_measure_audit_sample.py, test_measure_blind_check.py
- Depends on: 0.5
- Size: M
- Files: new scripts under fichero-server/scripts/ for the slice (named by its Tests line)
- Done when: the table for one Spanish project exists with the audit, the blind check and the convention written down.

Server. The slice is measurement on one project only. The audit is drawn by hash, fully checked by a person, and part of
it is transcribed blind from the image. Nothing is tuned or published by this step.

#### Step 0.7 — Statistics, leakage and the measures the table reports (#9353)
- Behaviours: `hands.measure.agreement-is-not-accuracy`, `hands.measure.paired-same-lines`, `hands.measure.no-train-on-scored-lines`, `hands.measure.substitution-defined`, `hands.measure.same-evidence-same-decision`
- Tests: test_measure_agreement_curve.py, test_measure_paired_stats.py, test_measure_leakage_groups.py, test_measure_substitution_measure.py, test_measure_determinism_record.py
- Depends on: 0.6
- Size: M
- Files: new scripts under fichero-server/scripts/ (named by its Tests line)
- Done when: the table of Step 0.6 reports each of these measures with its interval.

Server. The agreement-versus-error curve, paired intervals clustered by page, the leakage groups, the defined
real-word-substitution count and the determinism record are the measures that the table in Step 0.6 reports.

#### Step 0.8 — Pages every candidate reads, and the experiment written before its run (#9353)
- Behaviours: `hands.measure.common-pages-only`, `hands.measure.experiment-written-before-run`
- Tests: test_evaluation_common_pages.py, test_measure_experiment_log.py
- Depends on: 0.7
- Size: S
- Files: `training/evaluation.py` (existing); new experiment-log script under fichero-server/scripts/
- Done when: a comparison that includes a page one candidate did not read is refused, and the experiment log holds a run's hypothesis before its result.

Server. `training/evaluation.py` refuses a coverage below every candidate's full page set and takes its noise band from
the winner's pages only. The experiment log is written before each run and keeps the negative results. Owned by
`compute/model-quality-loop.md`; this step builds the rule it cites.

#### Step 0.9 — Who may publish, what a confirmed line is, where material may go, and the release dry run (#9353)
- Behaviours: `hands.measure.publish-only-cleared-projects`, `hands.measure.confirmed-lines-are-ours`, `hands.measure.project-places-per-project`, `hands.measure.release-dry-run-cleared-only`, `hands.measure.searchable-pdf-in-scripts`
- Tests: test_export_release_dry_run.py, test_confirmed_lines_train.py, test_project_places.py, test_export_searchable_pdf.py
- Depends on: 0.8
- Size: M
- Files: new release and export scripts under fichero-server/scripts/ (named by its Tests line)
- Done when: a release dry run on a cleared project writes what would be published, and refuses an uncleared one.

Server and scripts. The owner's publishing, training-ownership and per-project place rules, and the release dry run
on cleared projects only. The searchable PDF is #9350's requirement for any script that writes one; the
owner's approval is still needed for each release.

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

#### Step 2.7 — A hand's one answer in plain words, with no setup, compared with the readers the person could use (#7388)
- Behaviours: `hands.journey.one-answer-per-hand`, `hands.journey.no-setup-first-hand`, `hands.journey.plain-words-no-benchmark-vocabulary`, `hands.journey.compared-with-readers-they-could-use`
- Tests: test_hand_answer.py, test_first_hand_needs_no_setup.py, test_plain_words_guard.py, test_hand_compared_with_other_readers.py
- Depends on: 1.2, 2.1
- Size: M

Server. The answer and its sentences come first, so every later surface only draws them. Needs
`compute/correct-measure-distil.md` Steps 2.1 and 4.1 (the error per hand, the step's one answer).

#### Step 2.8 — Everything automatic, as recipe steps: the lines asked for, teach, measure, switch, by itself or later (#7389)
- Behaviours: `hands.journey.asks-for-the-lines-that-teach-most`, `hands.recipe.teach-measure-switch-are-steps`, `hands.recipe.runs-by-itself-or-later`, `hands.journey.teaches-by-itself`, `hands.journey.takes-over-by-itself-and-says-so`
- Tests: test_hand_asks_for_lines.py, test_hand_recipe_steps.py, test_hand_step_by_itself_or_later.py, test_hand_teaches_by_itself.py, test_hand_takes_over_by_itself.py, fichero-server/tests/unit/recipes/test_assemble_by_rule.py
- Depends on: 2.6, 2.7
- Size: M

Server. The steps and the one rule (in the recipe: by itself; not in it: the person, later, on a selection), with
this Mac as the place; the other places are Step 2.10.

#### Step 2.9 — The hand's page, the ask and the news (#7390)
- Behaviours: `hands.journey.app-the-hands-page`, `hands.journey.app-asks-and-tells-in-the-reader`
- Tests: HandSummaryTests.swift, ReaderHandAskTests.swift
- Depends on: 2.7, 2.8
- Size: M

App.

#### Step 2.10 — Each step where the person chooses; the whole recipe elsewhere, coming back the same; the second hand faster (#7394)
- Behaviours: `hands.recipe.each-step-on-the-place-they-choose`, `hands.recipe.whole-recipe-elsewhere-comes-back-the-same`, `hands.journey.second-hand-starts-from-the-nearest`
- Tests: test_hand_steps_on_a_place.py, test_hand_recipe_elsewhere_lands_the_same.py, test_second_hand_starts_nearer.py
- Depends on: 2.2, 2.8
- Size: M

Server. Needs the places of `compute/training-and-evaluation.md` and `compute/hpc-runner-acenet.md` for each place it
offers; a place that is not built yet is not offered.

#### Step 2.11 — The three steps in the recipe with their place, and run on a selection when they are not in it (#7395)
- Behaviours: `hands.recipe.app-steps-in-the-recipe-or-on-a-selection`
- Tests: HandRecipeStepsTests.swift
- Depends on: 2.9, 2.10
- Size: S

App.

### Stage 3 — The same scribe, and the hand's part of a date (beside the journey)

Ruled by the owner on 2026-12-09: the same scribe (Step 3.1) is built before dating from the hand (Step 3.2).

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

### Stage 4 — The builder's internal bar

#### Step 4.1 — The claim round: registered first, five parts each met or not, the redundancy ablated (#7362)
- Behaviours: `hands.claim.registered-before-the-round`, `hands.claim.five-parts-each-met-or-not`, `hands.claim.archive-redundancy-ablated`, `hands.claim.rerun-from-the-open-part`
- Tests: test_claim_round_registered.py, test_claim_report.py, test_redundancy_ablation.py, test_open_track_reruns.py
- Depends on: 0.5, 1.4, 2.4, 2.8
- Size: M

Server; internal, nothing published. The round runs the journey's own automatic path on each hand. It needs the 24 hands of the three tracks, the standing job, and whichever of Stage 2's readers Stage
0's report kept. A part that is not met is reported as not met; the round is not rerun on the same hands to change it.

#### Step 4.2 — Adapters reused across projects by consent; the open manifest stays a fixture (#7363)
- Behaviours: `hands.share.adapters-by-consent`, `hands.share.open-manifest-is-a-fixture-no-board`
- Tests: test_adapter_sharing.py, test_open_manifest_publishes_no_board.py
- Depends on: 2.5
- Size: M

Server. Adapters pool across projects; lines only from openly licensed material, and a corpus ruled local is refused
by the publish step.

### Issues of the milestone, by step (2026-12-09)

| Step | Issue | Where | State |
|---|---|---|---|
| 0.1 | #7356 (residue of #6966, closed: loader and guards) | server | open |
| 0.2 | #6967 | server | open; subsets built |
| 0.3 | #6970 | server | open; the maths built |
| 0.4 | #6978 (the weekly cap and the two models' prices: #7357) | server | closed; the cap in all is built |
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
| 2.7 | #7388 | server | open |
| 2.8 | #7389 | server | open |
| 2.9 | #7390 | app | open |
| 2.10 | #7394 | server | open |
| 2.11 | #7395 | app | open |
| 3.1 | #7359 | server | open |
| 3.2 | #7360 | server | open |
| 3.3 | #7361 | app | open |
| 4.1 | #7362 | server | open |
| 4.2 | #7363 | server | open |
| shared contract | #7043 to #7050 | `compute/correct-measure-distil.md` Steps 1.1 to 4.2 | open |

### Stage 5 — The working path, repaired (owner 2026-12-13; built first, before Stage 0's report)

The lines are section O; the breaks are the table "Why a person cannot teach Fichero a hand today". Engine first.
`source/readers.md` Stage 0 (the comparison works) is built beside it, and its Step 2.2 makes a taught reader a
candidate of a comparison.

#### Step 5.1 — Engine: one readiness answer from one table of counts; the offer starts from the step's reader (#7051)
- Behaviours: `hands.path.one-readiness-answer`, `hands.path.teach-starts-from-the-current-reader`
- Tests: test_one_readiness_answer.py, test_train_offer_starts_from_the_steps_reader.py (to write)
- Size: M

#### Step 5.2 — Engine: every training ends with a measurement, and the switch is made or offered (#7389)
- Behaviours: `hands.path.measured-when-training-ends`
- Tests: test_training_ends_with_a_measurement.py (to write); fichero-server/tests/unit/jobs/test_training_on_this_mac.py (changed)
- Depends on: 5.1
- Size: M

#### Step 5.3 — App: the count and its doors where a person corrects; Mark as Ground Truth; what changed, and Use This Reader (#7390)
- Behaviours: `hands.path.app-shows-the-count-and-the-doors`, `hands.path.app-says-what-changed-and-offers-the-switch`
- Tests: TeachingReadinessLineTests, TeachReaderSheetTests, MarkGroundTruthCommandTests, TaughtReaderNewsTests (fichero/Tests/Unit/general/Models/, to write)
- Depends on: 5.2
- Size: M

#### Step 5.4 — Acceptance: a person teaches a hand, end to end, in the engine and the app (#5441)
- Behaviours: `hands.path.works-end-to-end`
- Tests: test_teach_a_hand_e2e.py, TeachAHandUITests (fichero/Tests/UI/mac/) (to write)
- Depends on: 5.3
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Scripts (pytest, no engine) | y | the manifest guard and tracks, the curve maths, the figures, the cap ledger, the licence refusal, the go rule, the registered protocol, the claim report | `fichero-server/tests/unit/scripts/` (Stages 0 and 4) |
| Backend (pytest) | y | the one-in-ten draw, the two halves, every builder's refusal, the fit, the round as a job, the scribe proposals, the date interval | `fichero-server/tests/unit/training/`, `fichero-server/tests/unit/api/` |
| Pure rule (Swift) | y | band from probability; the next-unsure order; no fit, no tint; the hand's summary in its five stages; a proposed set drawn apart from an accepted one | `fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift`; HandSummaryTests.swift, ReaderHandAskTests.swift, SameScribeInspectorTests.swift, HandDateIntervalTests.swift (to write) |
| Availability (Swift) | y | Show Word Confidence in the View menu; the Inspector's Hand section | with the Reader's and the Inspector's availability suites |
| MCP / CLI | y | the hand's one answer reads the same through the generated tool and command as in the Swift client; a round is a job and is read as one | generated; `fichero-mcp/tests/test_mcp_generated.py` |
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

`HandSummaryPreview` (Step 2.9) renders the hand's summary in each of its five stages from fixed answers.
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
| `hand.step.<step>.where`, `hand.step.<step>.run` | a hand step's Where menu, and its command on a selection |
| `hand.summary`, `hand.summary.details`, `hand.summary.compared.<reader>` | the hand's summary, its Details disclosure, a compared reader's row |
| `reader.hand.ask`, `reader.hand.ask.correct-lines`, `reader.hand.ask.not-now`, `reader.hand.news.undo` | the ask's sheet and its two buttons; Undo on the news line |
| `inspector.hand.set.<id>` | a hand set's row |
| `inspector.hand.accept`, `inspector.hand.split`, `inspector.hand.reject` | the three verbs on a proposed set |
| `inspector.hand.date-interval` | the hand's interval row |
| `inspector.hand.date-reason.<page>` | a page the interval rests on |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| View > Show Word Confidence | Show Word Confidence | Tint each word by how sure the reader is | String Catalog | scan; the pure rule in `ReaderConfidenceBandsTests.swift` |
| `reader.confidence.next-unsure` | Next Unsure Word | Move to the next word the reader is unsure of | String Catalog | [MISSING] |
| `reader.hand.ask.correct-lines` | Correct Lines | Go to the lines Fichero most needs you to check | String Catalog | [MISSING] |
| `reader.hand.news.undo` | Undo | Go back to the reader this hand had before | String Catalog | [MISSING] |
| `hand.step.<step>.run` | Teach This Hand… (and the other two) | Run this step on what is selected, on the place you pick | String Catalog | [MISSING] |
| `hand.summary.details` | Details | The figures behind these sentences | String Catalog | [MISSING] |
| `inspector.hand.accept` | Accept | These pages are in one hand | String Catalog | [MISSING] |
| `inspector.hand.split` | Split | Take this page out of the hand set | String Catalog | [MISSING] |
| `inspector.hand.reject` | Not the Same Hand | These pages are not in one hand | String Catalog | [MISSING] |
| `inspector.hand.date-interval` | The hand suggests | The years the script points to, and the pages that say so | String Catalog | [MISSING] |

The ask to correct lines asks the person to act, so it is a sheet on the window, shown once per hand (#7077); every
other notice here is a status line in its pane.

## Decisions

- 2026-12-20 owner: The order: Latin first, private Jesuit material included and kept private; then under-resourced languages and scripts, Chinese in vertical lines among them. (moved from the master plan of 2026-11-28, §0.5 (2), #8514)
- 2026-12-21 owner: For testing, an unchecked reading by a closed model may be the reference where no ground truth exists. Such a score is labelled 'against closed, unchecked', and the reading is never trained on until a person has checked it. (moved from the master plan of 2026-11-28, §0.5 (4), #8514)
- 2026-12-21 manager (#8290): Remote reading uses the page's existing lines; proposed target: Hebrew end to end falls from about 57 per cent to under 10 on the same pages. (moved from the master plan of 2026-11-28, §0.5 (#8290), #8514)
- 2026-12-21 owner: Teaching order item 5, Beat Kraken: a scoreboard of every reader on the project's corrected pages; vision-language readers as students; a fine-tune per collection; an ensemble whose low-confidence lines go to a person. Exit: on a collection's held-out corrected lines the best local reader's error is below the stock Kraken reader's by more than the gate's noise band. Widened 2026-12-21 (0.5, #8317): students are Kraken and an open vision-model adapter for each script and hand; the scoreboard is the reader bake-off; a student replaces a reader only when it wins on held-out pages. (moved from the master plan of 2026-11-28, §4.7, #8514)
- 2026-12-21 owner: Owner 2026-12-20/21 (master plan 0.5): read any hand in any language and script, as data; Latin first, then under-resourced scripts. Engine and CLI first, each item's app half queued behind it. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8317): Read-any-hand item: Reader bake-off: engine (sample, candidates, agreement, check queue, scores to cards). Status 2026-12-21: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8317): Read-any-hand item: Reader bake-off: teach (Kraken and a vision-model LoRA, held-out pages, switch with Undo). Status: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8317): Read-any-hand item: Reader bake-off: the screen. Status: later. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8318): Read-any-hand item: Source model: script, language, direction and line progression stored; origin of each line; one reading order; audit command. Status: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8318): Read-any-hand item: Lossless PAGE, ALTO, hOCR and TEI round trips; import of tagged names as entities. Status: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8316): Read-any-hand item: Views: direction per line, wrong-script flag, ground-truth pass first, uncovered-lines warning; the nightly view harness. Status: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8290): Read-any-hand item: Remote reading uses the page's existing lines. Status: filed. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8314): Read-any-hand item: Reading-path speed. Status: filed; target set from the first measured baseline. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)
- 2026-12-21 owner (#8315): Read-any-hand item: Priority lanes. Status: filed; target set from the first measured baseline. (moved from the old roadmap data, §phase-3 read_any_hand, #8514)

## Open questions for the owner

None open. All were ruled or answered:

1. **Ruled** (owner 2026-12-09): the five thresholds of the Intent's table stay as the internal bar; they are fixed
   in the registered protocol before the claim round and are not loosened after a blind row exists.
2. **Ruled** (owner 2026-12-09): the owner corrects a few held-out pages of each private hand, asked for in batches
   by the builder; until a hand's floor is met its figures read "not enough checked yet", and no model-checked page
   stands in.
3. **Ruled** (owner 2026-12-09): the ceiling and the builder's cloud baseline are the best Claude model and the best
   Gemini model, inside the cap of 25 USD a week, each named in the price table before the run.
4. **Ruled** (owner 2026-12-09): the claim round's report is not published. This is a feature of the app, not a
   publication: no preprint, no public report, no board; `hands.claim.published-report` is retired, and the proof is
   what a person sees about their own hands (section M).
5. **Ruled** (owner 2026-12-09): how far "automatic" goes. Teaching, measuring and switching are recipe steps. If a
   step is in the recipe it runs by itself, wherever the recipe puts it (this Mac, a cloud call, or the recipe on a
   cluster or on Hugging Face Jobs), inside the recipe's caps and allow-cloud settings. If it is not in the recipe it
   is something the person chooses to run later, on a selection, in the place they pick (section N).
6. **Ruled** (owner 2026-12-09): the same scribe (section K, Step 3.1) is built before dating from the hand (section
   L, Step 3.2); both come after the journey.
7. **Ruled** (owner 2026-12-09): a hand's reader is compared only with the cloud readers the person has already set
   up in the Models window, inside their caps; nothing new is signed up for
   (`hands.journey.compared-with-readers-they-could-use`).
8. **Ruled** (owner 2026-12-09): the three hand steps are in a recipe for handwritten material by default, on this
   Mac, and can be taken out (`hands.recipe.runs-by-itself-or-later`).
9. **Ruled** (owner 2026-12-09): a person with no cloud reader sees "not compared: your pages stay on this Mac", with
   no nudge and no figure borrowed from another collection.
10. **Answered** (owner 2026-11-21): the unit of "one in ten" is the page for readings, the decision for names, pairs
   and claims.
11. **Answered** (owner 2026-11-21): adapters are pooled across consenting projects; lines only from openly licensed
   material; a corpus ruled local stays local.

**Added 2026-12-13, for Stage 5 (each has a default the steps build unless the owner says otherwise):**

1. **From how many corrected lines is a fine-tune offered?** Today one count, 2,000 lines, for training from
   nothing. Recommended: 200 lines when the step's reader can be taught further, 2,000 from nothing, both in the
   one table of counts; Stage 0's curve (Step 0.2) then replaces 200 with what it measures.
2. **A taught reader measured on too few held-out pages to switch by itself (fewer than 15).** Recommended: it is
   never switched to by itself; the figure is shown with its range and page count, and the person is offered Use
   This Reader. The alternative, lowering 15, weakens the noise band's rule for everyone.

## Open questions

- Publishing Fichero's comparison by script, which would fill the gap of public leaderboards for handwritten historical text, is the owner's call. (asked 2026-12-21 in the master plan of 2026-11-28, §0.5 (evidence); moved #8514)

## One owner and the rulings (#8407)

Owner of provenance and the default reading (#8316, #8320, #8336, #8394): shared provenance, with the unknown-provenance ruling in `folders-attributes-prototypes-recipes.md`, "One owner and the rulings (#8407)". Scoring and evidence (#8298, #8317, #8330, #8342, #8387, #8301) are one scoring service for every view, owned by `reading/hallucination-trust.md`.

Ruling (#8317 vs #8311): checked training material respects whole-page holdout and licences (Rulings 3 and 6 above); a score is shown only with the minimum evidence of Ruling 7, and below it the line says "not enough checked yet".

## Family

The milestone `read-any-hand` holds these specs; its index is this file.

- `source/read-any-hand.md`
- `source-model/hands.md`
- `reading/reading-guides.md`
- `recipes/agent-setup.md`
- `compute/correct-measure-distil.md`
- `roadmap/read-any-hand-flywheel.md`
- `source/audio-and-video-sources.md`
