# Reading cards — a measured default for every language and script — Design Spec (#8293)

> Milestone: recipe-designer
> Manual: TBD — a "Why Fichero chose this way of reading your material" section: what a reading card is, the one line
> under Set Up's choice, where its figures were measured, how your own pages' measurements replace it, and what to do
> when there is no card for your material.
>
> **Status: DRAFT, 2026-12-21.** Written from the owner's direction of 2026-12-20, paraphrased: ship good defaults for
> different languages using a card; when the Mac Studio arrives, work through the languages to find them. Every
> behaviour below is design, tagged **[GAP]** with #8293. Paths are relative to `fichero-server/src/fichero_server/`.
> Files this spec proposes are named in plain text until they exist.

## Intent

A person who opens a folder of seventeenth-century Spanish notarial hands, or of Syriac, or of a script with no
language attached, gets a way of reading it that someone measured, with the figure and the set it was measured on,
without choosing anything. That default is a **reading card**: data shipped with the app, keyed to the source model,
never to a language name in code. When the person's own pages have been measured, those figures win.

A reading card is not a model's card. A model's card (`recipes/cards.py`, `recipes/seed/cards.yaml`) describes one
model. A reading card names a chain of them for one kind of material and says how well the chain read it.

## What this spec builds on

| What | Owned by | What a reading card does with it |
|---|---|---|
| Languages as Glottolog languoids, scripts as ISO 15924, signs without characters, several per source | `source/languages-scripts-signs.md`, `source/source-model.md`; the direction of #8276 | the key a card is found by |
| The defaults table: the answers give a recipe's steps, review and cap, each with a why | `recipes/defaults.py`, `recipes/seed/defaults-by-answers.yaml` (`designer.defaults.table`) | a card fills that table's `model_kind` with a named chain; the table keeps the steps and the cap |
| Reading guides per writing tradition, period, document type and hand, with a citation on every rule, a version and a test | `reading/reading-guides.md` (#9562), from #8276; the review profiles of `recipes/seed/review-profiles/` are the first of them | a card names its guide by id and version; it does not hold a second copy. A card's figures are for a chain of models on a material; a guide's are for the guide against no guide on one chain |
| The line finder's model and network height per script; the layout model per kind of document | `llm/kraken_script_defaults.py`, `llm/layout_defaults.py` | these become the card's line-finding and image-preparation settings, and leave code |
| Reader prompt fragments | `llm/prompt_fragments.py` | a card names fragments by id and version |
| The ranked list of model and place per step, the significance rule, the router | `ai/choosing-and-running-models.md` (#8278) | a card's chain is the first row of that list when the project has measured nothing |
| The evidence row of one measurement | `harness/stress-corpus.md` (`stress.cards.evidence-row`) | the form of every figure on a card |
| The bench, its scorers and its public ground-truth sets | `harness/test-and-benchmark-system.md` (#8272), `docs/contributor_manual/testing/ground-truth-catalogue.yaml` | the card-making run is a run of that bench |
| The ratchet: kept only if better, no other cell worse | `compute/model-quality-loop.md` (#8125) | a card's default changes only through it |
| A project's own bake-off | `recipes/bakeoff.py` | what overrides a card |
| Training on a sample when the default is weak | #8281 (the improve loop); `compute/distillation.md` | what a card's "try next" points to |
| CPU and GPU places for remote runs | `source/recipes-run.md`, section 17 (#8292) | the places a card's fallbacks name |

## 1. The card

A card is one data file. It has an authored part, written and reviewed by people, and a measured part, written only
by the card-making run (section 4) and never edited by hand.

| Part | Field | What it holds |
|---|---|---|
| Authored | `key` | at least one of: a Glottolog languoid id, an ISO 15924 script code (private-use codes included), a sign-inventory id; and optionally a hand (print, typescript, handwriting), a period (two years) and a material. A card may list several languoids when the material mixes them |
| Authored | `guide` | the id of the reading guide for the writing tradition (#8276; `reading/reading-guides.md`), which carries its own cited sources |
| Authored | `conventions` | the transcription convention (diplomatic, expanded or normalised), the Unicode form (NFC or NFD), and how abbreviations, line breaks and unclear text are written |
| Authored | `prompt` | the prompt fragments by id and version, built from the guide and the conventions |
| Authored | `lines` | line-finding and image-preparation settings that suit the script: direction, columns, vertical text, the line finder's base model and network height |
| Authored | `try_next` | what to do when the default reads badly: measure on a sample, train on a sample (#8281), a larger model |
| Measured | `chain` | per step (find lines, read, each review pass): the model at an exact revision and where it runs, with ordered fallbacks (on this Mac; Hugging Face on CPU or GPU; a cloud provider) |
| Measured | `results` | per step and per candidate measured: CER (or the step's measure), the public set and its pin, the number of lines, the date, the Fichero version, and the cost and time per page, each an evidence row |
| Measured | `reason` | the one line Set Up shows, built from the chain and its best result |

A card with no measured part is valid: it is a guide, conventions and settings with "not measured yet", and its chain
is the generic card's.

**The generic card** has no languoid and no script. It is what a source with no matching card gets: the defaults
table's chain for the answers, no figures, and the offer to measure on a sample.

## 2. Finding the card for a source

The source model gives the source's languages, scripts, hand, period and material. Several languages and scripts per
source are the usual case, not the exception.

**For one language and script pair**, the candidates are the cards whose key does not contradict the source. They
are ordered:

1. a card keyed to the languoid and the script;
2. a card keyed to the languoid alone;
3. a card keyed to the languoid's parent in Glottolog, one level at a time, up to the language level for a dialect
   and no further: never a sibling, never the family;
4. a card keyed to the script alone;
5. the generic card.

Within one level, a card whose hand, period and material match the source comes before one that states none, and a
card that states a different hand, period or material is not a candidate. A remaining tie goes to the card whose
chain was measured on more lines, then to the newer measurement.

**For a source with several pairs:**

- Line finding and image preparation follow the **script** of each region where regions carry one (the auto-detect
  of #8276), and the source's main script otherwise.
- Reading follows the pair of each region or page where the source model has one. Where it does not, a card that
  lists all the source's languoids wins; else the card of the pair with the most pages, and the reason line names
  what it does not cover ("also contains Nahuatl: not covered by this card").
- A script with no language (a private-use script, a sign inventory) is found by its script or inventory key alone
  and never borrows a language's card.

The answer is the card, the level it matched at, and what it does not cover. A figure on the card is said to be for
the card's key, not for the source: "measured on Castilian, 1550 to 1650".

## 3. The default, and what overrides it

Set Up picks the card for the source and preselects its chain. Under the choice is the card's reason in one line:
"Latin, medieval: McCATMuS lines + Gemini review, 4% CER on 450 public lines". Change… opens the ranked list of
`ai/choosing-and-running-models.md` with the card's row first; Undo restores the card's chain.

**A project's own measurements override the card.** Once the project has a bake-off on its own corrected pages
(`recipes/bakeoff.py`, at least 100 lines on 2 pages), the recommendation is the project's, by the significance rule
of #8278, and the line says both: "Your pages: 3.1% on 120 lines (the card: 4% on 450 public lines)". The card is
still shown; it is no longer the default.

**No card.** The generic card's chain, the line "No measured default for this material yet", and Measure on a
Sample…, which runs the project's bake-off.

**A weak default.** When the card's best CER is above 10 per cent, or the project's first measured pages are more
than 5 points worse than the card's figure, the step shows the card's `try_next` as one offer.

## 4. Making cards

Cards are made by a batch run of the language bench (#8272): every public ground-truth set of the catalogue ×
every candidate chain (local Kraken readers, MLX vision models, distilled students, and cloud models within a cap).
The run:

1. takes each set's key (languoid, script, hand, period, material) from the catalogue;
2. scores every candidate on the set's held-out lines with the bench's scorers, recording cost and time per page;
3. writes the measured part of the card for that key: the results as evidence rows, and the chain whose result is
   best by the significance rule, a local chain winning inside the noise band;
4. changes an existing card's chain only through the ratchet of `compute/model-quality-loop.md`: better on the
   card's own set, and no other card that shares the model worse;
5. is run again when a candidate model, a prompt fragment or the Fichero version changes, for the cards those touch.

Cloud candidates run under the run's own cap and on public pages only; answers are recorded so a second run asks for
none (`ai.choice.ab.replay-costs-nothing`). The run is a job like any other: it can be stopped and continues from the
sets already written.

**Where it runs.** The Mac Studio, when it arrives, works through every set. Before that, the iMac and Hugging Face
Jobs at small scale: the sets of the nine languages of the bench's matrix first, two candidates per family, under a
cap of US$20 a run.

## What the person sees

- **Where it opens.** In Set Up, under the reading choice: the card's one line, Change… and Undo. In the Recipes
  window's measure view, a step shows the card it started from, the card's results and the project's own beside
  them. In the Models and Providers window, Reading Cards is a list: one row per card with its key in words, its
  chain, its best figure and its date; a card's page shows the guide, the conventions and every result.
- **Empty.** A source with no card: "No measured default for this material yet" and Measure on a Sample…. A card
  with no measurement: its guide and conventions, and "not measured yet".
- **Loading.** While Look at the Material is still detecting languages and scripts, the line says "Looking at the
  material…" and the generic chain is not yet preselected.
- **Error.** A card file that fails its schema is not used and is listed in the Models and Providers window as
  "unreadable: " with the field; the source gets the next card in the order, and the line says which.
- **Acceptance.** A project of medieval Latin opens Set Up with the Latin card's chain preselected and its line; a
  project with Spanish, Nahuatl and a private-use script gets a card per pair, the script's line settings, and a line
  naming what is not covered; after a bake-off on 120 of the project's lines the line gives the project's figure
  first.

## Behaviours

### A. The card

- `reading-card.schema.keyed-to-the-source-model` — **[GAP]** (#8293, #8276) a card's key is a Glottolog languoid id,
  an ISO 15924 script code or a sign-inventory id, at least one of them, with an optional hand, period and material;
  a card with none, or with a name where an id belongs, fails validation with the field named. Acceptance: a card
  keyed to a private-use script alone is valid; a card whose key is the word for a language is refused.
  *Tests (to write):* `test_card_schema_validated` in the engine's recipes unit tests.
- `reading-card.schema.authored-and-measured-parts` — **[GAP]** (#8293) a card has an authored part (key, guide,
  conventions, prompt fragments, line settings, try next) and a measured part (chain, results, reason) that only the
  card-making run writes; every result is an evidence row with its set, pin, lines, date, Fichero version, cost and
  time per page. Acceptance: a result with no set or no date fails validation; a card with no measured part is valid
  and says "not measured yet". *Tests (to write):* `test_card_schema_validated`.
- `reading-card.settings.leave-code` — **[GAP]** (#8293) the line finder's model and network height per script and the
  layout model per kind of document are read from cards, and the tables in code that hold them today
  (`llm/kraken_script_defaults.py`, `llm/layout_defaults.py`) are removed in the same step with their callers moved.
  Acceptance: the line finder for a right-to-left script gets the same model and height as before the move, from the
  card. *Tests (to write):* `test_line_settings_come_from_the_card` in the engine's llm unit tests.
- `reading-card.no-language-names-in-code` — **[GAP]** (#8293, #8276) no engine or app source file chooses a model, a
  prompt or a setting by a language's or a script's name or code: such a choice is card data. A generic guard fails on
  a new comparison of a language or script value against a literal outside the seed data and the tests. Acceptance:
  the guard fails on a planted `if language == "<a code>"` and passes on the tree, with today's offenders in a
  baseline that can only shrink. *Tests (to write):* `test_guard_fails_on_a_planted_language_choice_and_passes_on_the_tree`,
  the guard's own self-test, in the scripts unit tests.

### B. Finding the card

- `reading-card.prompt.one-builder-for-every-reading-path` — **[OK]** (#8408, #8352, #8395) the line, re-ask, checking,
  training and whole-page reading prompts take their source hint from `llm/reading_prompt.py::source_hint`: the
  language, script, direction and hand the source resolves to, plus the reading guide of the script's review profile
  (`reading_guide`). An image goes to openai and openrouter with `detail: "high"` (`llm/vision_call.IMAGE_DETAIL`).
  Every reading run records the prompts it sent as `reading_prompts`. Not yet: `remote_read/job.py` and the
  `training/*` callers pass the language without a resolved script, and no caller passes a hand or period. *Test:*
  `fichero-server/tests/unit/llm/test_reading_prompt_8408.py` (a Balinese page names Balinese script (Bali) and Old
  Javanese; a test fails if a module builds its own hint).

- `reading-card.image.full-resolution-or-bands` — **[PARTIAL]** (#8395, #8382, #8383) a page reaches the model at the
  resolution its text needs, or the run says it did not. A Gemini model (provider `google`, or `openrouter` with a
  `gemini` model) is sent `media_resolution: "high"` on each image part (`llm/vision_call.image_part`); a single image
  taller than `TILE_EDGE` (2048 px) is read in bands, one call each, and the answers joined top to bottom; the answer
  carries the provider's tokens in and the image size sent (`ModelText.input_tokens`, `.image_size`); an answer of at
  most 8 words to a page over 1M px to a Gemini call that took in under 1,120 tokens (the cost of one image at high) raises
  `PageUnreadError` ("saw a thumbnail, the text was too small to read") and saves no reading. Not yet: a per-card
  budget (Anthropic long-edge limits, Gemini `ultra`), and bands by line or region rather than by height. *Test:*
  `fichero-server/tests/unit/llm/test_media_resolution_8395.py`. Built 2026-12-26: the joined answer of a page read in
  bands is cached under the page's key, so a second run of the same page makes no model call
  (`test_a_page_read_in_bands_is_not_read_again_on_a_second_run`).

- `reading-card.resolve.most-specific-first` — **[GAP]** (#8293) for a language and script pair the card is found in
  the order of section 2: languoid and script, languoid, the languoid's parents up to the language level, script,
  generic; a card stating another hand, period or material is not a candidate. Acceptance: a dialect with no card
  gets its language's card and the answer says the level; a language with no card and a sibling that has one gets
  the script's card, never the sibling's. *Tests (to write):* `test_card_resolution_order` in the engine's recipes
  unit tests.
- `reading-card.resolve.several-languages-and-scripts` — **[GAP]** (#8293, #8276) a source with several pairs gets line
  settings by script and a reading chain by pair, per region or page where the source model has one; otherwise a card
  listing all its languoids, else the card of the pair with the most pages, with what is not covered named. A script
  with no language resolves by its own key. Acceptance: a source with two languages and a private-use script resolves
  to three cards, and the private-use script's card is not a language's. *Tests (to write):*
  `test_card_resolves_two_languages_and_a_private_use_script` in the engine's recipes unit tests.

### C. The default and its override

- `reading-card.default.chain-and-reason-from-the-card` — **[GAP]** (#8293) Set Up's preselected chain for each step and
  the one line under it are the card's chain and reason, served by the engine; no client composes the line.
  Acceptance: for a source resolving to a card with a measured chain, the plan carries that chain, its fallbacks and
  the reason word for word. *Tests (to write):* `test_default_chain_and_reason_come_from_the_card` in the engine's
  recipes unit tests.
- `reading-card.default.change-and-undo` — **[GAP]** (#8293) the app shows the card's line under the reading choice in
  Set Up with Change…, which opens the ranked list with the card's row first, and Undo, which restores the card's
  chain. Acceptance: after Change… to another row and Undo, the plan is the card's again. *Test:*
  ReadingCardDefaultTests (to write, in the app's unit tests).
- `reading-card.override.project-measurement-wins` — **[GAP]** (#8293, #8278) a project's own bake-off outranks the
  card by the significance rule; the line gives the project's figure first and the card's after it, and the card stays
  visible. Acceptance: with a planted project measurement 2 points better than the card's on 120 lines, the default is
  the project's and the line names both figures; with 60 lines the card stays the default. *Tests (to write):*
  `test_project_measurement_overrides_the_card` in the engine's recipes unit tests.
- `reading-card.default.no-card-is-generic-with-an-offer` — **[GAP]** (#8293) a source with no card gets the generic
  card: the defaults table's chain, no figures, and the offer to measure on a sample; a weak default (the card's best
  CER above 10 per cent, or the project's first pages more than 5 points worse) shows the card's try-next as one
  offer. Acceptance: an unknown script resolves to the generic card with the offer; a card at 14 per cent CER carries
  its try-next. *Tests (to write):* `test_no_card_gives_the_generic_card_and_an_offer` in the engine's recipes unit
  tests.

### D. Where cards are shown

- `reading-card.shown.recipes-and-models-windows` — **[GAP]** (#8293, #8298) the app lists cards in the Models and
  Providers window (key in words, chain, best figure, date; a page per card with guide, conventions and results) and
  shows, in the Recipes window's measure view, the card a step started from with the card's results beside the
  project's. Acceptance: the list shows a shipped card and an unreadable one with its field; the measure view of a
  step shows both sets of figures. *Test:* ReadingCardsListTests (to write, in the app's unit tests).

### E. Making cards

- `reading-card.make.batch-run-on-the-bench` — **[GAP]** (#8293, #8272) one job scores every candidate chain on every
  public set of the catalogue with the bench's scorers and writes the measured part of each card; it stops and
  continues from the sets already written, runs cloud candidates on public pages under its own cap, and records
  their answers. Acceptance: on two fixture sets and two stub candidates the run writes two cards' measured parts;
  stopped after the first and started again, it scores only the second. *Tests (to write):*
  `test_card_making_run_writes_and_resumes` in the engine's training unit tests.
- `reading-card.make.default-changes-through-the-ratchet` — **[GAP]** (#8293, #8125) a rerun replaces a card's chain
  only when the new one is better on the card's set by the significance rule and no other card sharing the model is
  worse; results are appended either way. Acceptance: a candidate inside the noise band leaves the chain and adds a
  row; one 3 points better replaces it. *Tests (to write):* `test_card_chain_changes_only_when_better` in the
  engine's training unit tests.

## Build order

Nine steps, each about one worker-hour, engine before app. The bench's scorers and replay seam
(`harness/test-and-benchmark-system.md`, Steps 1 and 6), the significance rule (`ai/choosing-and-running-models.md`,
Step 2.2) and the ratchet (`compute/model-quality-loop.md`, Step 2.1) are those specs' steps and are not repeated.

### Stage 1 — The card and its resolution

#### Step 1.1 — The schema and its validator (#8293)
- Behaviours: `reading-card.schema.keyed-to-the-source-model`, `reading-card.schema.authored-and-measured-parts`
- Tests: test_card_schema_validated (to write)
- Size: M

#### Step 1.2 — Resolution: most specific first; several languages and scripts (#8293)
- Behaviours: `reading-card.resolve.most-specific-first`, `reading-card.resolve.several-languages-and-scripts`
- Tests: test_card_resolution_order, test_card_resolves_two_languages_and_a_private_use_script (to write)
- Size: M

#### Step 1.3 — Line and layout settings leave code for cards (#8293)
- Behaviours: `reading-card.settings.leave-code`
- Tests: test_line_settings_come_from_the_card (to write)
- Size: M

#### Step 1.4 — The generic guard: no language names in code (#8293)
- Behaviours: `reading-card.no-language-names-in-code`
- Tests: test_guard_fails_on_a_planted_language_choice_and_passes_on_the_tree (to write)
- Depends on: 1.3
- Size: S

### Stage 2 — The default

#### Step 2.1 — The chain and the reason from the card; no card is generic with an offer (#8293)
- Behaviours: `reading-card.default.chain-and-reason-from-the-card`, `reading-card.default.no-card-is-generic-with-an-offer`
- Tests: test_default_chain_and_reason_come_from_the_card, test_no_card_gives_the_generic_card_and_an_offer (to write)
- Depends on: 1.2
- Size: M

#### Step 2.2 — A project's measurement overrides the card (#8293)
- Behaviours: `reading-card.override.project-measurement-wins`
- Tests: test_project_measurement_overrides_the_card (to write)
- Size: S

### Stage 3 — Making cards

#### Step 3.1 — The card-making run on the bench, resumable (#8293)
- Behaviours: `reading-card.make.batch-run-on-the-bench`
- Tests: test_card_making_run_writes_and_resumes (to write)
- Depends on: 1.1
- Size: M

#### Step 3.2 — A chain changes only through the ratchet (#8293)
- Behaviours: `reading-card.make.default-changes-through-the-ratchet`
- Tests: test_card_chain_changes_only_when_better (to write)
- Size: S

### Stage 4 — The app

#### Step 4.1 — Set Up's line with Change… and Undo; the cards in the two windows (#8293)
- Behaviours: `reading-card.default.change-and-undo`, `reading-card.shown.recipes-and-models-windows`
- Tests: ReadingCardDefaultTests, ReadingCardsListTests (to write)
- Depends on: 2.1
- Size: M

## Test matrix

| Area | Engine tests | App tests |
|---|---|---|
| The card | schema, both parts, settings from the card, the guard | none |
| Finding | the order, two languages and a private-use script | none |
| The default | chain and reason, generic with an offer, the project's override | the line, Change…, Undo |
| Shown | none | the list and the measure view |
| Making | the run writes and resumes; the ratchet | none |

## Open questions for the owner

1. A dialect may take its language's card, and nothing may take a sibling's or a family's. Is one level up the right
   limit, or should a dialect with no card get the generic one?
2. "Weak" is a best CER above 10 per cent, or 5 points worse on the project's first pages. Both are proposals.
3. Before the Mac Studio, the card-making run is capped at US$20 and the nine languages of the bench's matrix. Which
   languages come first after those?
4. Should the authored part of a card (the conventions) be changeable per project, or only by choosing another card?
