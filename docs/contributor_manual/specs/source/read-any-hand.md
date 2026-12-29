# Read any hand — any historian teaches Fichero a hand on their own Mac and sees, measured blind on their own pages, how well it is read — Design Spec (#5441, #5338, #7362)

> Milestone: read-any-hand
> Spec: source/read-any-hand.md (the old `source/readers.md` is its section "Readers: the models"; #8514)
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

## The parts

This is one spec in one file, built from `read-any-hand` and `readers` (#8514); every line id, tag and test is unchanged and
`specs/_moved.yaml` maps the old path of `readers` to this file. **"Readers" in this spec means models** (the readers of a
script: which exist, which one a script starts with, how they are measured), never the reader view; the reader view is
`ui/reader-and-preview.md`. The order of work is the milestone's issue order in the GitHub Project, not this file. A reference
to `source/readers.md` is to the section "Readers: the models" below.

| Section | Was |
|---|---|
| "Intent (the design)" to "Retired ids" | `read-any-hand` |
| "Readers: the models" | `readers` |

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
  `fichero-server/tests/unit/training/test_evaluation_job.py` (the row on the card). The bake-off ranks by the policy that fits the checked text and its rows carry `batch_size` and `line_shapes` (`readers.bakeoff.policy-follows-the-convention`, `source/readers.md`). **Built:**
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

## Readers: the models

> Models, not the reader view. Was `source/readers.md` (#6752).

### Intent (the design)

A person with pages in any script gets, with no choice to make, the reader that was MEASURED best for that script and
material, on a Mac that can hold it; a comparison on their own corrected pages can replace it, and that comparison
measures the same three things for every kind of reader: how wrong it is (CER and WER under a named policy), how long
a page takes, and how much memory it needs. When two readers are as good as each other (inside the project's noise
band), the cheaper one wins, and on a Mac "cheaper" means faster and smaller, not only dollars. The number a person
is shown is the number they will live with: the error of the transcript of a page (lines found by the line finder,
read, and put in order), not only of lines already drawn.

### Prior art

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

### What exists today (read and run 2026-11-20)

| Kind | Runs through | Is asked | In the read step | Scored by the bake-off |
|---|---|---|---|---|
| Kraken recognition, LSTM (`.mlmodel`: CATMuS, McCATMuS, any repository reader) | `llm/kraken_runtime.py` `read_given_lines`, `recognize_to_geometry` | a line on its baseline and outline | yes | yes (`training/evaluation.py` `read_with_kraken`) |
| PP-OCRv6 (tiny, small, medium), through Kraken (`.safetensors`) | the same | the same | yes | yes |
| Apple Vision | `workflows/tools/vision_base.py` `apple_vision_ocr` | each line's picture, or a page | yes | yes, a line at a time (`read_with_vision`, provider `apple`) |
| A vision-language model on this Mac (MLX, `mlx-vlm`) | `llm/line_reader.py` `read_lines`, the in-process MLX server | line pictures cut by `llm/line_cut.py` `crop_line`, 1 to 40 a request | yes | yes, asked by line, by region and by page (`requests_for`) |
| A cloud vision-language model | the same reader, a remote provider | the same | yes, where pages may leave | yes, where pages may leave |
| TrOCR (Hugging Face, safetensors only) | `llm/trocr_runtime.py` `read_lines` | a line's bounding box plus 6 px, 8 lines a batch | yes (`tests/unit/recipes/test_trocr_runs_here_5981.py`) | **no**: its pin has no family (`recipes/bakeoff.py` `_family`, `_reader_of`) |
| A Kraken reader on Hugging Face, a reader Fichero trained | Kraken, as above | a line | yes | **no** for the same reason (their pins `kraken_hf`, `trained` have no family) |
| A page-level OCR model (GLM-OCR, DeepSeek-OCR and the like) | not built | the whole page picture | no | no |
| Tesseract | not bundled (`recipes/seed/cards.yaml`, `runs_here: false`) | a line | no | named, not scored |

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

### Measured (2026-11-20, an M4 with 24 GB; the engine's own calls)

Method. Ten scripts from the test corpus, three pages each (one for the notarial hand), at most 40 ground-truth
lines a page for line readers. Each reader in a fresh process, peak memory from the process's own high-water mark,
time is the reading call (the first page includes loading the model). CER is the engine's `score_page` under the
default policy (`layout-insensitive`), WER its `word_errors`. "On given lines" is what the bake-off measures (the
ground truth's line shapes); "whole page" is what a run produces (`recognize_to_geometry`: bundled line finder at
1800, reader, the engine's reading order) scored against the page's whole text. Kraken at the engine's defaults
(batch 1, CPU). Earlier and wider: the 37-set evaluation of 2026-11-19 behind #6752.

#### On given lines (CER %, seconds a line, peak GB)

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

#### The whole page (what a run produces)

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

#### Vision-language models and TrOCR on this Mac (MLX, `mlx-vlm` 0.6.17)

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

### Behaviours

#### The kinds of reader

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

#### The reader a script starts with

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

#### The readers offered follow the languages and scripts chosen (owner 2026-12-13)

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

#### What a comparison measures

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
  (`fichero-server/tests/unit/training/test_evaluation_job.py::test_checked_text_without_case_or_punctuation_ranks_without_them`).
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

#### The whole page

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

#### Memory and batching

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

#### Vision-language models on a Mac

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

### What the person sees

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

### Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | — (the rows render what the engine serves; the Models and Compute rows are `ui/models-and-compute-window.md`'s) | — |
| Backend (pytest) | y | the reader per script from the cards; memory on the card and in the guard; the recommendation among free readers; every pin has a family; the whole-page figures; the order of columns | the files named in the build order |
| MCP | y | `fichero_models_catalog` carries a card's measurements and memory; `fichero_check_*` carries the three figures | `fichero-mcp/tests/test_mcp_generated.py` |
| Perf (run on purpose) | y | the corpus measure itself: CER on given lines, of the page, order kept, seconds and peak memory per script and reader, kept as a baseline that a model or rule change is compared with | `fichero-server/tests/perf/` (to write; the scripts of 2026-11-19 and 2026-11-20 are the start) |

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

## One owner and the rulings (#8407)

Owner of provenance and the default reading (#8316, #8320, #8336, #8394): shared provenance, with the unknown-provenance ruling in `folders-attributes-prototypes-recipes.md`, "One owner and the rulings (#8407)". Scoring and evidence (#8298, #8317, #8330, #8342, #8387, #8301) are one scoring service for every view, owned by `reading/hallucination-trust.md`.

Ruling (#8317 vs #8311): checked training material respects whole-page holdout and licences (Rulings 3 and 6 above); a score is shown only with the minimum evidence of Ruling 7, and below it the line says "not enough checked yet".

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

From the readers section (#8514):

- 2026-11-28 manager: Deleted overlay_report.py (Kraken lines drawn beside Apple Vision boxes and scored on the same pages): the comparison lives on as Compare Readers, but the scored, drawn overlay as a repeatable check does not; it is the natural test for Find Lines' missing measure (4.7). Put a line in source/readers.md (milestone readers-measured), Phase 3. (moved from the master plan of 2026-11-28, §15.2, #8514)
- 2026-12-13 owner: Stage 0 comes first and makes the comparison of readers work from its button to a changed step, with the measures by name (Steps 0.1 to 0.6); Steps 1.4 and 1.5 make the readers offered follow the chosen languages and scripts by one rule, with no case written for a named language or script. (moved from the old build order, §In order, #8514)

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

### From the readers section: for the owner (#8514)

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

### From the readers section: open (#8514)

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

