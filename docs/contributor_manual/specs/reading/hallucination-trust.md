# Text that is not on the page: a trust record on every model-written reading, and a warning wherever it is used — Design Spec (#8305)

> Milestone: source-model
> Manual: TBD — a "When a model writes what is not there" section: what the mark on a line means, how to see the lines
> to check, how to compare a line with its picture and accept or correct it, and what a flag does to names, statements,
> search and exports
> Spec: `source/source-model.md` is the home of the reading and of who made it; `source/readings-and-apparatus.md` owns
> the three kinds of "sure" (the machine's confidence, the scholar's certainty, the state of the page). This file adds
> one record beside a model-written reading and the checks that fill it. It adds no second reading, no second
> confidence and no second review state.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day (#8305), for review before any step is
> built.** Tags: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete · [GAP] not built. Paths of
> files this spec proposes are written as plain text, never as code paths, until they exist.

## Intent

The owner, 2026-12-20: models sometimes write text that is not on the page. Fichero must detect that, record it in the
source model, and warn the user, everywhere a reading is used.

The evidence of that night, on public pages scored against their truth: a small cloud model wrote vocalised Biblical
Hebrew for a page of an Aramaic Targum, and scored between 82% and 123% character error on Arabic, Hebrew, Syriac,
Persian and Malayalam pages. Fichero accepted every line with no warning, and the reading overwrote the ground truth
(#8304).

What the owner observes when this is done:

1. Every line, region or page reading a model wrote carries a trust record: which signals were checked, what each
   found, an overall level, and who cleared it.
2. A line that may not be on the page has a quiet mark in the reader, is counted on its page, document and run, and
   can be listed, compared with its picture, and accepted or corrected in one action.
3. Names, statements and search results drawn from such a line say so, and nothing drawn from it is accepted
   automatically. Exports carry the flag.
4. Every night the flags are scored against truth, so the checks get better and a model's rate of invented text per
   script is on its card.

Four rules every line below serves:

1. **A flag is evidence, never a verdict.** The record says what was checked and what was found. Only a person clears a flag; a model review pass never clears one, reviews disputed lines only by default, and records lines worsened versus improved.
2. **Languages and scripts are data.** No check names a language or script in code. Expected scripts come from the
   cascade; thresholds come from measured figures kept as data per script.
3. **Quiet where it is seen, loud where it matters.** One small mark on a line; a count on the page; a refusal to
   auto-accept downstream.
4. **Nothing is lost.** A flagged reading is kept. A model's reading never replaces a person's or a ground-truth
   reading (#8304).

## What exists (read from the code and the specs)

| Piece | Where | State |
|---|---|---|
| A reading with its maker, model, review state and ground-truth mark | `ContentRepresentation` in `fichero-server/src/fichero_server/models/__init__.py` (`producer_model`, `producer_tool`, `review_state`, `machine_confidence`, `ground_truth_at`, `derived_from_representation_id`) | [OK] |
| The machine's confidence kept apart from the scholar's certainty | `source/readings-and-apparatus.md`, "Three different kinds of sure" | [OK] as a rule; one number, with no reasons |
| The script of a text, from its characters | `script_of` in `fichero-server/src/fichero_server/recipes/language_guess.py`; `script_of_text` in `fichero-server/src/fichero_server/llm/language_policy.py` | [OK] |
| The language and script a region is expected to hold | the cascade of `source/languages-scripts-signs.md` | [PARTIAL] |
| A step that finds where two readers disagree | the job `find-where-readers-disagree` in `fichero-server/src/fichero_server/recipes/jobs.py` | [OK] as a step a recipe may hold; its result is not kept as a property of a reading |
| Ink contrast and shape confidence of a line | `fichero-server/src/fichero_server/recipes/leave_out.py` | [OK] for leaving lines out; not used to judge a reading |
| Failure modes named for evaluation: hallucinated text, repetition loops, truncation, skipped lines | `training.errors.failure-modes` in `compute/training-and-evaluation.md` | [GAP] there; it flags lines in an evaluation against a reference, not readings in a person's project |
| The field's account of invented text in vision-language transcription | `source/recipe-designer.md`, "Hallucination in VLM transcription" | prose |
| Certainty written to TEI | `fichero-server/src/fichero_server/formats/tei.py` (the `cert` attribute) | [OK] for facts with a certainty |
| How sure a statement is, and where it came from | `kg/kg-confidence-and-provenance.md` | owns the statement side |
| A trust record, checks on a person's readings, a mark in the app | none | [GAP] |

## The trust record

One record per model-written reading (a line, a region or a page reading), kept beside the reading and addressed by
the reading's id. A reading a person wrote has none.

| Field | Meaning |
|---|---|
| `reading_id` | the reading it describes |
| `signals` | a list; each entry is `name`, `result` (`pass`, `weak`, `strong`, `not-checked`), `evidence` (the figures and what they were compared with), and the version of the check |
| `level` | `ok`, `check`, or `likely-not-on-the-page` |
| `rule` | which combination rule gave the level, by name and version |
| `cleared_by`, `cleared_at`, `cleared_how` | who cleared it: a person (accepted as it is, or corrected) or a named review step; empty until then |
| `checked_at` | when the signals were last run |

How it lives with the reading:

- A reading is not rewritten. A correction is a new reading derived from the old one; when a person makes it, the old
  reading's record is marked cleared by that person with `corrected`, and the new reading, being a person's, has no
  record.
- A person who accepts a flagged line as it is clears the record with `accepted`; the signals stay, so the history
  shows that a flag was raised and overruled.
- A review step that is a model clears nothing by rewriting. Its output is a new model-written reading with its own
  record, and the cross-pass signal then has two passes to compare.
- A record is recomputed when a check's version changes or a new pass of the same line arrives; a cleared record stays
  cleared, with the new signals added beside the old.
- `not-checked` is a result. A signal that could not run (no second pass, no confidence from the provider) says so, and
  a record whose every strong check was not run is never `ok` by default: its level is `check` when any cheap check
  was weak, else `ok` with the list of what was not checked.

## The signals

Each signal is a named check with a version. The cheap ones run on every model-written reading as it is saved; the
others run when their input exists.

| Signal | When it runs | What it compares | Strong when |
|---|---|---|---|
| `script` | always | the script of the text against the scripts expected for the region by the cascade | most of the text's letters are in a script the region does not expect |
| `ink-extent` | always, where the reading has a line or region crop | the number of grapheme clusters against the width of ink in the crop, as a ratio, against the ratios of the same pass's other lines and the figures kept for that script | the ratio is far outside both, or there is text where the crop has no ink |
| `echo-of-a-line` | always | the reading against the other readings of the same page and pass | the reading repeats another line or loops on a phrase |
| `echo-of-an-edition` | where a list of known texts is set for the project or script | runs of words in the reading against the known texts | a long run matches a known text and the `ink-extent` or cross-pass signal is not `pass` |
| `cross-pass` | whenever two or more passes of the same line exist | the reading against the other passes, as an edit distance under the letters-only policy | it disagrees with every other pass by more than the band while they agree with each other |
| `provider-confidence` | where the provider gave a confidence or token probabilities | the figure against the figures kept for that model and script | the figure is in the range where that model was measured to be wrong |
| `second-reader` | only when the recipe holds a verify step, and only on lines already `check` or worse | a cheap second reader's reading of the same crop | the second reader disagrees past the band |

`cross-pass` and `second-reader` read `hands.calib.agreement-of-two-readers` with no second scorer, and the trust mark shares one margin lane beside the hand bar.

Notes on the two that are new ideas rather than reuse:

- **`ink-extent`** needs no knowledge of a script. A model that recites a text writes a plausible number of characters
  for the text it recites, not for the ink in front of it. The figures per script are measured on the stress corpus
  and kept as data; with none for a script, the comparison is with the same pass's other lines only.
- **`echo-of-an-edition`** is the Targum case: fluent, well-formed text of a famous work in place of what the page
  holds. A match alone is weak, because a page may really hold that text; it is strong only together with another
  signal. The list of known texts is data a project can extend, and the texts are public.

## The level

The level comes from one rule, kept as data with a name and a version:

| Level | When (rule `v1`) |
|---|---|
| `likely-not-on-the-page` | `script` is strong; or text on a crop with no ink; or any two strong signals; or `cross-pass` strong with three or more passes |
| `check` | one strong signal other than those; or two weak signals |
| `ok` | otherwise |

The thresholds behind "weak" and "strong" are figures per signal and script, set from the nightly measurement below
and never by hand without the measurement that justifies them. Where a script has no figures the project-wide ones are
used and the record's evidence says so.

## The verify step

A recipe may hold a verify step. It reads only the lines whose level is `check` or worse, with a second reader the
recipe names (a cheap one by default), and records the `second-reader` signal. It writes no reading of its own into the
page's text and replaces nothing. Its cost is shown before the run as a share of the lines, from the step's last
measured flag rate.

## What the person sees

- **In the reader.** A flagged line has one small mark in the margin, in one colour for `check` and a stronger one for
  `likely-not-on-the-page`; nothing else about the line changes. The mark's help tag gives the reasons in words ("the
  text is in Hebrew script; this region is set to Syriac"). A cleared line has no mark.
- **Counts.** The page, the document and the run each say how many lines are flagged ("12 lines may not be on the
  page"); the count opens the list.
- **The filter.** View ▸ Show Lines to Check, and the same choice in the reader's filter menu, lists the flagged lines
  of the page, document or run, worst first.
- **Compare.** One action on a flagged line opens the line's picture beside its reading, with the other passes of the
  same line under it. Accept clears the record; Correct opens the line for editing and clears it when saved. Both are
  one undo.
- **The Recipes window** shows each step's flag rate from its last run. **The measure view** (#8298) shows the flag
  rate beside the error rate. **A model's card** (#8293) records its rate of invented text per script, with the
  pages it was measured on.
- **Empty.** With no flagged line the filter's list reads "No lines to check" and the counts are not shown.
- **Loading.** Records are read with the page's readings; while checks are still running on a new pass the count reads
  "checking" and marks appear as each record is written.
- **Error.** If the records cannot be read, the page shows its readings without marks and says once that the checks
  could not be read; it never shows a line as cleared that it could not read.
- **Acceptance.** Open a page whose second line was read in the wrong script: that line has the mark, the page says
  "1 line may not be on the page", Show Lines to Check lists it, Compare shows the picture and the reading, and Accept
  removes the mark and the count; one undo brings both back.

## Downstream

- **Names and statements.** A name or statement drawn from a flagged line carries the flag as part of where it came
  from (`kg/kg-confidence-and-provenance.md`), is shown as drawn from an uncertain reading, and is never accepted
  automatically. Clearing the line clears it on what was drawn from it; correcting the line marks what was drawn from
  the old reading as needing to be drawn again.
- **Search.** A result from a flagged line shows the mark. Search can leave flagged lines out, and does so for the
  answers the research agent gives unless asked.
- **Training.** A flagged, uncleared reading is never a training target or a reference for evaluation. Training builders refuse Claude outputs, restrict GPT/Gemini outputs to private non-competing students, and allow released students only from human corrections, openly licensed ground truth, or open-weight teachers.
- **Ground truth.** A model-written reading never replaces or edits a reading marked ground truth or written by a
  person; it is saved beside it as another pass (#8304).

## Export

| Format | How the flag is written |
|---|---|
| PAGE | on the line's `custom` attribute, a `trust` entry with the level and the strong signals' names |
| ALTO | a tag on the line naming the level; the element to use is to be checked against the vendored schemas in `fichero-server/src/fichero_server/formats/schemas/` |
| TEI | `cert="low"` on the line for `check` and `likely-not-on-the-page`, with a note naming the signals and the responsible model |
| Plain text and tables | a column or a sidecar list of flagged lines; never silently dropped |

Import reads the same marks back, so a round trip keeps the level. A cleared record exports as cleared, with who
cleared it.

## Measurement

The usage harness (`harness/usage-harness.md`, watcher `trust.flags-scored`) scores the flags every night on the
stress corpus:

- A line counts as **not on the page** when its reading's letters-only error against the truth is over a set figure
  (open question 1). Flags at `check` or worse are scored against that: precision and recall per signal, per level,
  per script and per model.
- The figures go to the one history file. A signal whose precision falls past its band is reported; thresholds are
  changed only by a commit that carries the measurement.
- A model's **rate of invented text** per script is the share of its lines that count as not on the page, and is an
  evidence row on its card.
- Default v1 figures: "not on the page" is ≥50% letters-only CER, script-strong is >50% unexpected letters, edition-echo is ≥6 words, and nightly checks pass at ≥0.80 precision and ≥0.80 recall on the 82–123% CER regression pages.
- The pages of the owner's evidence are the first regression cells: the checks must flag the wrong-script and
  recited-text lines found that night.

## Behaviours

- `trust.record.on-every-model-reading` — **[GAP]** (#8305) every line, region or page reading a model wrote has one
  trust record with its signals, level, rule and check time; a reading a person wrote has none.
- `trust.record.signals-carry-evidence` — **[GAP]** (#8305) each signal in a record has a name, a result of pass, weak,
  strong or not-checked, the figures it compared, and the check's version; a signal that could not run is not-checked,
  never absent.
- `trust.record.cleared-only-by-a-person-or-a-named-step` — **[GAP]** (#8305) a record is cleared by a person accepting
  or correcting the line, or by a review step the recipe names, and records who, when and how; a model rewriting the
  line clears nothing.
- `trust.record.kept-through-correction` — **[GAP]** (#8305) a correction is a new reading; the old reading keeps its
  record, marked cleared when a person made the correction, and its signals stay readable.
- `trust.check.cheap-ones-always-on` — **[PARTIAL]** (#8305) the script, ink-extent and echo-of-a-line signals run on
  every model-written reading as it is saved. Built: `script_of` in `recipes/language_guess.py`, the ink contrast of
  `recipes/leave_out.py`. Not built: the signals, their figures, the record.
- `trust.check.script-against-the-cascade` — **[GAP]** (#8305) the script signal compares the text's script with the
  scripts the cascade expects for the region and names both in its evidence; no script is named in code.
- `trust.check.echo-of-an-edition` — **[GAP]** (#8305) where known texts are set, a long run matching one is weak alone
  and strong together with a failed ink-extent or cross-pass signal.
- `trust.check.cross-pass-when-two-exist` — **[PARTIAL]** (#8305) whenever two or more passes of a line exist, each
  pass's record holds the cross-pass signal, recomputed when a pass is added. Built: the step
  `find-where-readers-disagree` (`recipes/jobs.py`). Not built: the signal on the record.
- `trust.check.provider-confidence-where-given` — **[PARTIAL]** (#8305) a provider's confidence or token probabilities
  are a signal judged against that model's measured figures. Built: `machine_confidence` on the reading. Not built:
  the measured figures, the signal.
- `trust.check.verify-step-on-flagged-lines-only` — **[GAP]** (#8305) a recipe's verify step reads only lines at check
  or worse with a second reader, records the second-reader signal, writes no reading into the page's text, and shows
  its cost before the run.
- `trust.level.one-rule-as-data` — **[GAP]** (#8305) the level is ok, check or likely-not-on-the-page by one named,
  versioned rule; thresholds are figures per signal and script kept as data.
- `trust.app.quiet-mark-in-the-reader` — **[GAP]** (#8305) in the app a flagged line has one margin mark by level with
  its reasons in words in the help tag; a cleared line has none.
- `trust.app.counts-on-page-document-run` — **[GAP]** (#8305) in the app the page, the document and the run each show
  the number of flagged lines, and the count opens the list.
- `trust.app.filter-and-compare` — **[GAP]** (#8305) in the app Show Lines to Check lists flagged lines worst first,
  and Compare shows the line's picture, its reading and the other passes, with Accept and Correct as one undo each.
- `trust.app.rates-in-recipes-measure-and-cards` — **[GAP]** (#8305, #8298, #8293) the app's Recipes window shows each
  step's flag rate, the measure view shows it beside the error rate, and a model's card records its rate of invented
  text per script.
- `trust.downstream.facts-carry-the-flag` — **[GAP]** (#8305) a name or statement drawn from a flagged line carries the
  flag in where it came from, is never accepted automatically, and follows the line when it is cleared or corrected.
- `trust.downstream.search-marks-and-can-leave-out` — **[GAP]** (#8305) a search result from a flagged line is marked,
  and search can leave flagged lines out.
- `trust.downstream.never-trains-or-overwrites` — **[GAP]** (#8305, #8304) a flagged, uncleared reading is never a
  training target or an evaluation reference, and a model-written reading never replaces a person's or a
  ground-truth reading.
- `trust.export.flag-round-trips` — **[PARTIAL]** (#8305) PAGE, ALTO and TEI exports carry the level and the strong
  signals, plain exports list flagged lines, and import reads them back. Built: the `cert` attribute in
  `formats/tei.py` for facts. Not built: the line's flag in any format.
- `trust.measure.flags-scored-nightly` — **[GAP]** (#8305, #8302) precision and recall of the flags per signal, level,
  script and model are measured nightly against truth and written to the history file; a threshold changes only with
  its measurement.
- `trust.measure.rate-per-model-and-script` — **[GAP]** (#8305, #8293) a model's rate of invented text per script is an
  evidence row on its card with its pages.

### Fit to the page, no leading prompts, a person's spot-check (DRAFT 2026-12-26, #8411)

Found 2026-12-21: a model given a cropped block of a Balinese palm leaf and a prompt naming the work (Kakawin Bhāratayuddha) returned four fluent lines unrelated to the page, and other models returned other-script text and looping output, all saved as done (#8382). These lines add to the signals above; they do not make a second check.

- `trust.check.fit-to-the-image` — **[GAP]** (#8411, #8382) a reading is compared with what the page shows, independently of the model: the number of lines against the segmenter's, each line's length and ink width against its characters (`ink-extent`), and the ratio of characters to ink. A reading that does not fit is flagged "may not be read from this page" at `check` or worse, and is not saved as done. *Test (to write):* test_fluent_reading_with_wrong_line_count_is_flagged_8411, test_wrong_script_reply_is_flagged_8411, test_looping_reply_is_not_saved_as_done_8382.
- `trust.check.unchecked-agreement-is-unverified` — **[GAP]** (#8411, #8387) low agreement between independent readers on a hand nobody has checked marks the reading "unverified", the closed-unchecked label of `source/read-any-hand.md`; such a reading is never used as a reference, a ground truth or a training target. Readers that agree only where one has seen a known text are suspect, not confirmed. *Test (to write):* test_low_agreement_on_unchecked_hand_is_unverified_and_not_a_reference_8411.
- `trust.check.possible-recall` — **[GAP]** (#8411) when a reading matches a known published text (the library's editions, `echo-of-an-edition`) much better than the other readers agree with each other, the reading is flagged "possible recall". The flag is a signal, weak alone, as `echo-of-an-edition` is. *Test (to write):* test_reading_closer_to_an_edition_than_readers_are_to_each_other_is_flagged_8411.
- `trust.prompt.no-leading-text` — **[GAP]** (#8411, #8408) the prompt of a reading step never contains the work's title, an author or any expected text; it may name the script and language the person set. Edition-guided checking is a separate step, labelled as that, whose output is never saved as a plain reading. *Test (to write):* test_reading_prompt_never_carries_the_works_title_8411.
- `trust.app.spot-check-three-lines` — **[GAP]** (#8411) before a new reader's output on a new hand counts (as a reference, in a figure or in a training set), the app asks a person to confirm three lines against the image; the answer, who and when are recorded on those lines, and a "wrong" answer keeps the reader's output at `check`. Confirming clears those lines under `trust.record.cleared-only-by-a-person-or-a-named-step`. *Test (to write):* test_new_reader_on_new_hand_needs_three_lines_confirmed_8411, ReaderSpotCheckTests. Built in part (#9406): `evaluation.audit_sample` draws a seeded sample of three uncorrected read lines, kept in `audit_lines` apart from the reference lines, and the evaluation reports their CER apart from the corrected lines' (`audit` on the page; test_audit_sample.py); the person's confirmation is not built.

## Build order

### Stage 1 — The record and the checks (engine)

#### Step 1.1 — The trust record beside a reading (#8305)
- Behaviours: `trust.record.on-every-model-reading`, `trust.record.signals-carry-evidence`, `trust.record.cleared-only-by-a-person-or-a-named-step`, `trust.record.kept-through-correction`
- Tests: test_model_reading_gets_a_trust_record, test_person_reading_has_none, test_unrun_signal_is_not_checked, test_person_correction_clears_and_keeps_signals, test_model_rewrite_clears_nothing
- Size: M

#### Step 1.2 — The cheap checks and the level (#8305)
- Behaviours: `trust.check.cheap-ones-always-on`, `trust.check.script-against-the-cascade`, `trust.check.echo-of-an-edition`, `trust.level.one-rule-as-data`
- Tests: test_wrong_script_line_is_likely_not_on_the_page, test_text_on_empty_crop_is_flagged, test_repeated_line_is_flagged, test_edition_echo_alone_is_weak, test_no_script_name_in_check_code
- Depends on: 1.1
- Size: M

The hallucination guard already tracked under #8305 is the first half of this step; it is folded in, not kept beside.

#### Step 1.3 — Cross-pass, provider confidence and the verify step (#8305)
- Behaviours: `trust.check.cross-pass-when-two-exist`, `trust.check.provider-confidence-where-given`, `trust.check.verify-step-on-flagged-lines-only`
- Tests: test_second_pass_adds_cross_pass_signal_to_both, test_outlier_among_three_passes_is_strong, test_verify_step_reads_only_flagged_lines, test_verify_step_writes_no_page_text
- Depends on: 1.2
- Size: M

#### Step 1.4 — Never over a person's reading, never into training (#8305)
- Behaviours: `trust.downstream.never-trains-or-overwrites`
- Tests: test_model_reading_saved_beside_ground_truth, test_flagged_reading_is_not_a_training_target
- Depends on: 1.1
- Size: S

### Stage 2 — The app

#### Step 2.1 — The mark, the counts, the filter and Compare (#8305)
- Behaviours: `trust.app.quiet-mark-in-the-reader`, `trust.app.counts-on-page-document-run`, `trust.app.filter-and-compare`
- Tests: test_flagged_line_shows_mark_and_reason, test_counts_on_page_document_run, test_lines_to_check_filter_worst_first, test_accept_and_correct_are_one_undo
- Depends on: 1.2
- Size: M

#### Step 2.2 — Flag rates in the Recipes window, the measure view and the cards (#8305)
- Behaviours: `trust.app.rates-in-recipes-measure-and-cards`
- Tests: test_step_flag_rate_from_last_run, test_flag_rate_beside_error_rate
- Depends on: 2.1
- Size: S

Waits for the measure views of #8298 and the cards of #8293.

### Stage 3 — Downstream, export and measurement

#### Step 3.1 — Flags on names, statements and search (#8305)
- Behaviours: `trust.downstream.facts-carry-the-flag`, `trust.downstream.search-marks-and-can-leave-out`
- Tests: test_statement_from_flagged_line_is_not_auto_accepted, test_clearing_the_line_clears_its_facts, test_search_can_leave_flagged_lines_out
- Depends on: 1.2
- Size: M

#### Step 3.2 — Export and import of the flag (#8305)
- Behaviours: `trust.export.flag-round-trips`
- Tests: test_page_alto_tei_carry_the_level, test_flag_round_trips_through_import, test_exports_validate_against_schemas
- Depends on: 1.2
- Size: M

#### Step 3.3 — The nightly measurement (#8305)
- Behaviours: `trust.measure.flags-scored-nightly`, `trust.measure.rate-per-model-and-script`
- Tests: test_flag_precision_and_recall_per_signal_and_script, test_invented_text_rate_on_the_card
- Depends on: 1.3
- Size: M

Waits for the usage harness's watchers (its step 1.3) and the stress corpus's cells.

### Stage 4 — Fit, leading prompts and the spot-check (DRAFT 2026-12-26, #8411)

#### Step 4.1 — Fit to the image, unverified agreement, possible recall (#8411)
- Behaviours: `trust.check.fit-to-the-image`, `trust.check.unchecked-agreement-is-unverified`, `trust.check.possible-recall`
- Tests: test_fluent_reading_with_wrong_line_count_is_flagged_8411, test_wrong_script_reply_is_flagged_8411, test_low_agreement_on_unchecked_hand_is_unverified_and_not_a_reference_8411, test_reading_closer_to_an_edition_than_readers_are_to_each_other_is_flagged_8411
- Depends on: 1.2, 1.3
- Size: M

#### Step 4.2 — No leading prompts (#8408)
- Behaviours: `trust.prompt.no-leading-text`
- Tests: test_reading_prompt_never_carries_the_works_title_8411
- Size: S

#### Step 4.3 — A person confirms three lines of a new reader on a new hand (#8411)
- Behaviours: `trust.app.spot-check-three-lines`
- Tests: test_new_reader_on_new_hand_needs_three_lines_confirmed_8411, ReaderSpotCheckTests
- Depends on: 1.1, 2.1
- Size: M

## Open questions for the owner and the reviewers

1. At what letters-only error against truth does a line count as "not on the page" for measurement: a fixed figure,
   or one per script?
2. May a review step that is a model ever clear a record, or only a person?
3. Should a run stop, or only warn, when the share of `likely-not-on-the-page` lines on its first pages is high?
4. Which known texts ship for `echo-of-an-edition`, and in which scripts first?
5. Is the mark shown to a person reading a shared or published library, or only to those who can edit it?

## One owner (#8407)

Scoring and evidence (#8298, #8317, #8330, #8342, #8387, #8301): one scoring service for every view. The evidence rulings are in `source/read-any-hand.md`, "One owner and the rulings (#8407)"; link them, do not copy them here.
