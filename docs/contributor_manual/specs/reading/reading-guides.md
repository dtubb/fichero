# Reading guides — the conventions of a language, script, period or hand as cited, versioned, tested data — Design Spec (#9562)

> Milestone: read-any-hand
> Manual: TBD — a "Reading guides" section: what a guide is, how Fichero picks the guide for a page, what the score
> under it means and where it was measured, how to read a rule's source, how to change or switch off a rule for one
> project, how to research, review, test, export and import a guide of your own, and what "made with an older version
> of this guide" means on a reading.
> Spec: `source/languages-scripts-signs.md` owns how language, script and signs are recorded, and the four
> `source.paleography.*` lines (a guide is chosen, filled, shown and edited, measured); `source/reading-cards.md` owns
> the measured chain of models per material and names a guide by id; `source-model/hands.md` owns finding hands;
> `source/read-any-hand.md` owns teaching a reader for a hand; `source/ground-truth.md` owns what counts as a checked
> page; `ui/recipes-window.md` section I owns sources on recipes and steps. This file owns the guide itself: its
> schema, its layers, its versions, what a reading records of it, its test, how it is researched, published and
> shared, and how today's presets become the first guides. It cites those specs' lines and does not restate them.
>
> **Status: DRAFT, 2027-01-01.** Written from the owner's question of that day, paraphrased: the best readings so far
> came from one shipped preset with a period-specific palaeography prompt; should there be more like it, one per
> language, script and period, researched from the literature and published, or should reading be generic? Every
> behaviour below is design, tagged **[GAP]** with its issue. Code read on this branch at ddc2ca4dc9, read-only;
> nothing here was run against a model. Paths are relative to `fichero-server/src/fichero_server/` unless they start
> with `docs/` or `scripts/`. Files this spec proposes are named in plain words until they exist.

## Intent (the design)

A person who opens a page of eighteenth-century Spanish, of Syriac, or of one clerk's account book gets a reading made
with what is known about that writing: its abbreviations, its letter forms, its spelling, its formulas, how it writes
numbers and money, how its pages are laid out, how it is to be transcribed, and what models get wrong on it. That
knowledge is a **reading guide**. A guide is data, not code and not a workflow. Every rule in it says where it comes
from. It has a version, and every reading says which version made it. It was tested on checked pages before it became
a default, and its score is shown wherever it is named. A person can read it, change it for a project, research a new
one, and give it to someone else.

The person picks a step (Read the whole page, Review the reading, Expand, Modernise). Fichero picks the guide, from
what the source model says about that page: its language, script, date, place, kind of document and hand. Nobody picks
a workflow named after a language.

## Specific or generic: the answer, with the evidence

**Both, in different places. The machinery is generic; the knowledge is specific; and the two are kept apart.** Do not
write more presets like the Spanish one. Write more guides, and measure each.

What the shipped presets show, read from the files:

- Six shipped reading presets (`resources/default_workflows/`: the generic palaeography one, Spanish 1500s to 1600s,
  Spanish 1700s to 1800s, Latin, English secretary, and the default whole-page handwriting preset) share four of their
  six prompt blocks **word for word**, the transcription discipline among them (whole page, as written, brackets only
  around supplied letters, uncertain and illegible marks, layout marks). They differ in one opening sentence and one
  block of four to six period bullets. So the "period-specific step" is a generic frame plus about 600 characters of
  specific data, stored six times as prose inside workflows.
- The same period advice is written three times: in the preset, in a review profile (`recipes/seed/review-profiles/`,
  whose Spanish file says it was reused from the preset), and in a palaeography guide (`resources/paleography/`,
  fifteen files with cited sources that no code loads). The three copies already differ.
- The default whole-page preset tells every model, for every script, to expect Spanish abbreviations (#8276). That is
  what one more preset per language leads to: each new copy is another place for a rule meant for one tradition to
  reach another.

What the first real runs show (the research programme's method notes of 2026-12-31 and 2027-01-01, private; the
figures are a model's reading scored against a model's key, on one eighteenth-century Spanish account book and one
set of photographed pages, and nothing in them was checked by a person):

| Observation | What it says about specific and generic |
|---|---|
| One call on a clean picture of the whole page, with the Spanish 1700 to 1900 preset, gave good wording: five readers of two families between 80 and 90 per cent of characters agreeing with the key | The method works. It does not show what the period block bought: **no run compared the period preset with the generic one on the same pages** |
| The best reader had 12 of 18 amounts right at 90 per cent of characters; ten amounts carried a false leading digit, a flourish the clerk writes before every amount | No period rule fixes figures. A **generic check in code** (the line's product, the page total, the total carried to the next page) settled every doubtful digit on the two pages it was tried on, and caught the one wrong figure of a second reader that read one of them blind |
| Spellings were regularised to modern forms, surnames among them; one year word misread by one letter moved a sale by ten years | A guide's **pitfalls** section is worth having: these are model habits, and they are the same on every page of this tradition |
| The clerk's own habits (the flourish, his signs for the units of money, his mark for an empty column, two digits of his that look alike) were learnt once and applied; this was one of three causes of the best reading | The most specific layer, **the hand**, is where the largest gain was seen, and no handbook contains it: it comes from the hand's own checked lines |
| A review step that rewrote the page kept invented persons and was rejected; two readers agreed on wrong figures | What is generic about review (ask about named lines, propose, never rewrite; agreement is not proof) matters more than any lens text |
| Enlarged and halved pictures of the photographed pages changed the count of right items by a few in 146 either way | Picture preparation is not where a guide should spend words |

What the literature says (each item as quoted and page-checked in the research programme's review of 2027-01-01,
unless marked; none is on eighteenth-century Spanish account books):

- A frontier model reading a whole page with no examples and no tuning beat a trained line reader on English pages of
  1761 to 1827 (Humphries et al. 2025). On a well-resourced language and a regular later hand, generic is already
  strong, and a guide may add nothing.
- The same class of model is weaker outside English and does not correct itself reliably (Crosilla, Klic and Colavizza
  2025). Help that is specific to a language is worth most where the model knows the language least.
- Models regularise historical spelling unasked, and the errors are real words a dictionary does not catch (Vesalainen
  et al. 2027). Transcription rules and pitfalls have to be stated, per tradition.
- Most of the gain from examples came by two to four lines of the same collection (Ayllon, Gandia and Calvo-Zaragoza
  2026). Specific to the hand beats specific to the period.
- Models invent text where the image is poor and swap names where it is clear; a low character error rate can hide
  both (Gardella et al. 2026). A guide's formulas are therefore written as things to read by, never to write from, and
  a guide's test measures invented text, not only characters wrong.
- Agreement between two models proves little when both learnt from similar text, and only the image or an outside
  source settles a string of digits (Haverals and Janco 2027). What settles a reading is a check, and checks are
  generic.
- A vision-language reader's editorial output (abbreviations left or silently expanded) could be steered by a
  convention given as a parameter of the prompt, without retraining (Moins et al. 2026; abstract read only). The
  transcription rules can be data.
- Corpora differ in their transcription regime, and a reader trained or scored under one is wrongly scored under
  another (Torres Aguilar 2025; Clérice et al. 2024 for one multilingual guideline across centuries; the second not
  re-read for this spec). A score means nothing without the convention it was scored under.

So:

| Generic, built once, naming no language | Specific, as guide data |
|---|---|
| The transcription discipline of each kind of step (one frame per kind) | Abbreviations, letter forms, orthography, formulas of a tradition and period |
| How a guide is chosen, composed, budgeted and recorded | How a tradition writes numerals and money, and the units the sums check needs |
| The checks in code: sums, loops and empty answers, a statement's quoted words found on its lines | Layout habits of a kind of document (an account's columns, a notary's closing note) |
| Review that asks about named lines and proposes | What models get wrong on this material |
| The test, its measures and the rule for shipping | One hand's habits and example lines, from its own checked pages |
| A reading's record of what made it | Which of several transcription conventions a project follows |

**Where generic wins:** on material no guide fits (a wrong guide primes a model for abbreviations and formulas that are
not there, which the frame alone never does); on later, regular hands in well-resourced languages; for figures, where
arithmetic beats advice; and for everything a person must be able to trust across projects (records, checks, the
test). **Where specific wins:** outside English; on abbreviated and formulaic hands; on a document type with its own
signs; and most of all at the level of one hand. **What is not known** is how much each layer is worth. That is
measured first (`guides.evidence.specific-against-generic-measured`, #9563), and a layer that does not pay for itself
on checked pages is not made a default.

## Prior art / best practices (don't invent from scratch)

- **Edition criteria and handbooks.** The rules of a guide are what palaeographers already publish: for Spanish, the
  CHARTA network's criteria for editing Hispanic documents and the standard treatise and album of Spanish and Hispanic
  American palaeography (all three already cited by `resources/paleography/spanish.yaml`); for Latin, the standard
  dictionary of abbreviations. Adopted: a guide cites them rule by rule with a locator. Done differently: a guide
  holds only what changes a reading, in sentences short enough to send.
- **TEI.** `<choice>` with `<abbr>` and `<expan>`, `<ex>` for supplied letters, `<unclear>`, `<gap>`, `<del>`, `<add>`.
  Adopted: the transcription rules of a guide name the TEI element each mark means, so a reading made under a guide
  exports without guessing (`source/readings-and-apparatus.md` owns the export).
- **CATMuS and HTR-United.** One written guideline applied across many hands and centuries, and a catalogue in which
  every set states its convention. Adopted: a guide states its convention by id (`recipes/seed/conventions.txt`), and a
  test scores under that convention.
- **The Leiden conventions and EpiDoc** for inscriptions and papyri: already the default of the inscriptions guide.
- **Archetype (DigiPal).** A hand described by its allographs and their components. Adopted in part: a hand's guide
  lists signs and the letter forms that distinguish it, each tied to example lines. Not adopted: a full component
  model.
- **In this repository.** The review profiles and their one chooser (`recipes/review_profiles.py`); the one reading
  prompt builder (`llm/reading_prompt.py`, which already appends a "Reading guide" sentence); versioned prompt
  fragments (`llm/prompt_fragments.py`, "a registered id@version is never edited"); the preset version manifest
  (`workflows/preset_manifest.py`); the palaeography guides' sixteen keys and their test; reading cards; sources on
  recipes and steps (#9409). Reused, not rebuilt: the guide is what these become when there is one store.

## What exists today (read 2027-01-01)

| Piece | Where | State |
|---|---|---|
| Six whole-page reading presets with a prompt each; a three-pass review preset; modernise, abstract and translate presets with fixed prompts | `resources/default_workflows/` | shipped; language and period written into workflow nodes; no temperature set (the engine's default is sent and not recorded) |
| Eight review profiles (two Spanish, Latin, Secretary, Kurrent, Aramaic, Chinese, generic), a shared frame, one chooser by language, script, material and period | `recipes/seed/review-profiles/`, `recipes/review_profiles.py` | shipped; chosen from the project's setup answers, not from the page |
| Fifteen palaeography guides with sources, and a .md beside each | `resources/paleography/` | data and a test only (`source.paleography.guides-are-data` [OK]); nothing loads them; sources cited per guide, no locators; thirteen unmeasured |
| One prompt builder for every reading path, with language, script, direction and a guide sentence | `llm/reading_prompt.py` (`reading-card.prompt.one-builder-for-every-reading-path` [OK]) | the guide sentence is a review profile's `context`; no caller passes a period or a hand |
| A curated list of hands per script and century | `recipes/hands.py` | feeds the reader search; carries no reading advice |
| Transcription conventions and the marks each allows | `recipes/seed/conventions.txt`, `mark-sets.txt` | used by the script-sanity check |
| What a model-made reading keeps | text, model, provider, workflow, run; the prompts sent on the run (`reading_prompts`) | no guide, no version, no temperature, no image hash (#9561) |
| An expert read with checks in code and input hashes | `step.read-a-page.expert-read-*` [PARTIAL] (#9538) | checks built; the pass row not stored |

## The design

### 1. A guide

One data file per guide, with a page for a person generated from it.

| Part | Field | What it holds |
|---|---|---|
| Identity | `id`, `version`, `title`, `licence`, `authors` | an id that never changes; a version that rises with every change of content; shipped guides are CC BY 4.0 |
| State | `status` | `draft`, `researched` (every rule has a source), `reviewed` (a person accepted each rule), `tested` (a test record exists), `shipped` (tested and better: a default), `retired` |
| Layer | `layer` | one of `tradition`, `period`, `region`, `document-type`, `hand`, `project` |
| Fit | `suits` | Glottolog languoid ids, ISO 15924 script codes, two years, a place, material, kinds of document, a hand id: the keys review profiles and reading cards use; a name where an id belongs is refused |
| Conventions | `abbreviations`, `letter_forms`, `orthography`, `formulas`, `numerals_and_money`, `layout` | rules: what the writing does |
| Transcription | `transcription` | rules: the convention's id, what is kept as written, what is expanded and how it is marked, brackets, uncertainty, and the TEI element each mark means |
| Pitfalls | `pitfalls` | rules: what models get wrong on this material, each with how to tell |
| Checks | `checks` | data for generic checks, never code: the units of money and how they convert, which column holds amounts |
| Examples | `examples` | for `hand` and `project` layers only: references to checked lines of the library (the picture and its text), never copies |
| Sources | `sources` | each: the full reference, an identifier (DOI, ISBN or URL), and how far it was read (`pages`, `abstract`, `not-read`) |
| Tests | `tests` | written only by the test job (section 5) |
| History | `research`, `review` | who or what researched it, with which model and at what cost; who reviewed it and when (a role, never a personal name in a shipped guide) |

**A rule** has an id, the text that is sent, the kinds of step it applies to (`read`, `review`, `expand`,
`modernise`), a priority, and at least one citation. A citation is one of:

- `literature`: a source of the guide with a locator (page, plate, section) and the passage it rests on;
- `observed`: checked lines of the library on which the habit is seen (the only kind a hand's guide needs);
- `measured`: a test result showing the rule changes a measure.

A rule with no citation is refused. A rule resting only on a source marked `not-read` is `unverified`: it is shown,
and a shipped guide does not send it.

### 2. Layers, and the guide for a page

Guides stack, least specific first: **tradition** (a language and script), **period**, **region**, **document type**,
**hand**, then the **project**'s own edits. A more specific layer adds rules, replaces a rule by id, or switches one
off. The result is the **resolved guide** for a page, a region or a line. It lists, for each rule, the layer and
version it came from, and it has one hash: the layers' ids and versions in order, plus the project's edits.

The guide is resolved from the source model's cascade for that page: languoid, script, period, place, kind of
document and hand. The order within a layer is the reading cards' (`reading-card.resolve.most-specific-first`): the
exact key, then the language's parent up to the language level, never a sibling. A page whose lines state different
scripts or hands gets each line's guide. Where nothing fits, the page is read with the frame alone, and the run says
so in words.

A resolved guide has a size budget. When it is over, the lowest-priority rules of the least specific layers are left
out, and the record names them. Nothing is dropped silently.

### 3. What each step takes

One **frame** per kind of step, as versioned data that names no language: the page-read frame is what the six presets
share today. A step's prompt is its frame, the page's facts, and the rules of the resolved guide that apply to it:

| Step | Takes from the guide |
|---|---|
| Read (page, line, re-ask) | conventions, transcription rules, pitfalls; for a hand, its signs and up to four example lines |
| Review | one pass per group of sections that has rules (abbreviations and formulas; orthography and letter forms; names, dates and figures), asked about named lines and failed checks, proposing and never rewriting the page |
| Expand | the abbreviation rules and how an expansion is marked |
| Modernise | the orthography rules read in the other direction, and what is never modernised (names, figures) |

The checks in code (sums, loops, quoted words) take only the guide's `checks` data.

### 4. What a reading records

Every reading, review, expansion and modernisation made by a model stores the frame's id and version, each layer's id
and version, the resolved guide's hash and the prompt sent, beside what #9561 stores (model and the version the
provider reports, temperature, output ceiling, reasoning setting, seed, the size and hash of each image, tokens and
cost). Reading steps send temperature 0 where the provider takes one; where it does not, the record says so. Two
readings of a page can answer "same inputs" or what differs. A reading made with an older version of a guide says
so, and nothing is read again by itself.

### 5. The test, and the score

A guide is tested by one job before it becomes a default:

- the same chain reads the same checked pages with the frame alone, with the guide, and with the guide's previous
  version; each layer can be left out in turn;
- the pages are checked by a person (`source/ground-truth.md`) and held out by whole page; a key made by correcting a
  machine draft is recorded as that, and the score says so; pages a hand's guide learnt from are never its test pages;
- it measures characters wrong as written, abbreviations expanded rightly, amounts right where the pages have sums,
  text written that is not on the page, and the spread between repeated runs;
- answers are recorded, so scoring again costs nothing; cloud runs use public or permitted pages under the run's cap;
- a guide becomes `shipped` only when it is better than the frame alone on at least one measure by the significance
  rule of `ai/choosing-and-running-models.md` and worse on none. Otherwise it stays usable by choice and says
  "not tested" or "no better than the generic reading".

The score is one line wherever the guide is named: "Spanish, 1700 to 1900: 3.2% of characters wrong with the guide,
4.1% without, on 12 checked pages of a public set; tested 2027-01-20". A reading card's figures are for a chain of
models on a material (`reading-card.schema.authored-and-measured-parts`); a guide's are for the guide against no
guide on one chain. Neither holds a copy of the other's.

### 6. How a guide is researched

Two routes, by layer.

**From the literature** (tradition, period, region, document type). A step, Research a Guide, that a person starts
for a language, script and period. A frontier model, under the project's cloud permission and a cap shown first,
searches the handbooks, edition criteria, abbreviation dictionaries and the HTR literature, reads what it can obtain,
and writes a draft in the schema. Every rule carries its source, a locator and the passage it rests on. A check in
code, not a model, then confirms that each identifier resolves and each passage is found in the text that was
obtained; a source that could not be read is marked `not-read`, and the draft lists what was looked for and not found.
The draft is `researched`. A person reviews it rule by rule (accept, edit, reject); only that makes it `reviewed`, and
an agent session cannot set it. The shipped guides are researched this way in the builder, by its research role, and
reviewed before they ship.

**From the pages** (hand, project). From a hand's checked sample (`hands.evidence.sample-per-hand`), a step proposes
habit rules, each citing the checked lines it was seen on, and a person accepts, edits or rejects each. The reader
aids of #8599 (glyph chart, example lines) take their content from the hand's guide.

### 7. How guides are published and shared

- **In the repository**, as data with citations, under the engine's resources.
- **In the documentation**, as one generated reference page per shipped guide: what it covers, its rules with their
  citations, its bibliography, its test record and its versions. A guard fails when a page is not current.
- **In the app**, in the Guides list and on every step and reading that used one.
- **A person's own guides** live in the library: new, a copy of a shipped one, a draft from research, or a hand's.
  Editing makes a new version. Export writes one file with the guide, its sources and its test record; example line
  pictures and checked text stay out unless the person chooses to include them. Import validates the file, keeps its
  author and licence, and marks it "from elsewhere: not tested on your pages". An exported recipe carries the ids and
  versions of its guides, and the files of those that do not ship (`designer.share.export-carries-bibliography`).
  Publishing is the same offer as for a recipe (`designer.share.publish-is-an-offer`), never automatic.

### 8. How today's presets become the first guides

1. The four blocks the six presets share become the page-read frame, version 1.
2. Each preset's period block, its review profile and its palaeography guide become guides: a Spanish tradition guide
   with two period guides (1500 to 1700, 1700 to 1900), Latin, English secretary; Kurrent, Aramaic and Chinese from
   their review profiles; the other palaeography guides as tradition guides. A migrated rule keeps the source its old
   file cited and is `unverified` until research gives it a locator.
3. On the day of the move the frame plus the guide renders, byte for byte, the prompt each preset sent. No reading
   changes because of the move; every later change is a new version with a test.
4. The old copies are deleted in the same change: the prompt text in the preset workflows, the review profiles'
   context and lens text, the palaeography folder. There is one store. Retired preset names follow the name ledger
   (`source/processing-model.md`, "Prompts: twelve places become three frames").

## What the person sees

- **Where it opens.** In the Recipes window, Guides: one row per guide with what it covers in words, its layer, its
  status, its score line and its version; shipped, mine and imported are told apart. A guide's page shows its rules by
  section, each with its citation, which opens the source; its test record; its versions. On the read, review, expand
  and modernise steps (Recipes window and Set Up), one line: the guide in words, why it was chosen, its score, with
  Change… and Reset. In a reading's details: the guide and versions that made it.
- **Empty.** A page no guide fits: "Generic rules: no guide for this material yet", with Research a Guide… and, where
  the project has a checked sample of the hand, Learn This Hand…. A library with no guides of its own lists the
  shipped ones.
- **Loading.** While Look at the Material is still finding languages, scripts and hands, the step's line says "Looking
  at the material…" and no guide is preselected. While research or a test runs, the guide's row shows the stage, the
  cost so far and Stop.
- **Error.** A guide file that fails validation is not used and is listed as "unreadable: " with the field; the step
  takes the next guide that fits and its line says which. A rule whose source could not be read is marked "source not
  read" and is not sent by a shipped guide. A test with too few checked pages says how many it needs.
- **Acceptance.** A project with two hands of eighteenth-century Spanish, one of them an account book, opens Set Up
  with a resolved guide per hand (tradition, period, the accounts guide for one, each hand's own where it has a
  sample) and each line's score; switching off one rule shows it as the project's edit and Reset brings it back; a
  page read before and after the edit shows two readings whose details name two guide hashes; a Syriac page in the
  same library is read with the Syriac guide and carries no Latin-letter rule.

## Behaviours

### A. The guide is data

- `guides.data.one-schema` — **[GAP]** (#9564) a guide is one file with the fields of section 1; it is validated on
  load, and a missing field, an unknown key, or a name where a languoid, script or hand id belongs is refused with the
  field named. Acceptance: a guide keyed to a private-use script alone loads; one whose fit is the word for a language
  is refused. *Tests (to write):* `test_guide_schema` in the engine's recipes unit tests.
- `guides.data.every-rule-cites` — **[GAP]** (#9564) every rule carries at least one citation (literature with a
  locator, observed on checked lines, or measured by a test); a rule with none is refused with the rule named; a rule
  resting only on a source marked not read is `unverified` and a shipped guide does not send it. Acceptance: a guide
  with one uncited rule fails to load; a shipped guide with an unverified rule renders without that rule and says so.
  *Tests (to write):* `test_guide_schema`.
- `guides.data.versions-never-edited` — **[GAP]** (#9564) the content of a shipped id and version never changes: a
  guard compares a ledger of hashes and fails on a changed guide with an unchanged version, and on a ledger entry
  whose guide is gone. Acceptance: the guard fails on a planted edit and passes on the tree; its self-test plants the
  defect. *Tests (to write):* `test_guide_version_is_never_edited` in the scripts unit tests.

### B. Layers and the guide for a page

- `guides.compose.layers-most-specific-wins` — **[GAP]** (#9566) guides stack as tradition, period, region, document
  type, hand, project; a more specific layer adds, replaces by id or switches off a rule; the resolved guide lists each
  rule's layer and version and has one hash. Acceptance: a hand's rule replacing a period rule of the same id is the
  one sent, and the list names the hand's layer for it. *Tests (to write):*
  `test_guide_layers_compose_most_specific_wins` in the engine's recipes unit tests.
- `guides.compose.resolved-per-page-from-the-source-model` — **[GAP]** (#9566, #8276) the guide is resolved for a page,
  a region or a line from the source model's languoid, script, period, place, kind of document and hand, in the
  reading cards' order (`reading-card.resolve.most-specific-first`), by the one chooser; where nothing fits the frame
  alone is used and the answer says so. Acceptance: two hands in one project resolve to two guides; a page of a
  language with no guide and a sibling that has one gets the frame alone, never the sibling's. *Tests (to write):*
  `test_guide_resolves_from_the_page_not_the_project`, `test_no_fit_is_the_frame_alone_and_says_so`.
- `guides.compose.budget-names-what-is-left-out` — **[GAP]** (#9566) a resolved guide over its size budget leaves out
  the lowest-priority rules of the least specific layers first, and the answer and the reading's record name each rule
  left out. Acceptance: with a budget two rules short, two tradition rules are named as left out and every hand rule
  is sent. *Tests (to write):* `test_guide_budget_names_what_it_left_out`.

### C. The steps take the guide

- `guides.steps.one-frame-per-step-kind` — **[GAP]** (#9565) the transcription discipline of each kind of step is one
  versioned frame that names no language, script or period; no second copy of it exists in a workflow, a profile or
  code. Acceptance: the page-read frame is the text the six presets share today, once. *Tests (to write):*
  `test_no_second_copy_of_guide_text` in the engine's workflows unit tests.
- `guides.steps.take-the-resolved-guide` — **[GAP]** (#9567, #8276) the read, review, expand and modernise steps each
  build their prompt from their frame, the page's facts and the resolved guide's rules for that kind of step (section
  3); no shipped workflow node carries a prompt that names a language, a script or a period. Acceptance: for a Spanish
  page of 1750 each step's prompt holds that guide's rules for the step and no other step's; for a Syriac page no
  prompt holds a Latin-letter rule. *Tests (to write):* `test_each_step_kind_sends_its_part_of_the_guide`,
  `test_no_other_traditions_rule_is_sent`, through the route that starts each step.
- `guides.steps.say-which-guide-and-why` — **[GAP]** (#9567) a run says, per step, which layers at which versions it
  used and the sentence saying why they were chosen, or that it used the frame alone. Acceptance: the run's account of
  a page names the resolved guide's hash and its layers. *Tests (to write):*
  `test_each_step_kind_sends_its_part_of_the_guide`.

### D. What a reading records

- `guides.record.reading-stores-its-guide` — **[GAP]** (#9568, #9561) every reading, review, expansion and
  modernisation made by a model stores the frame's id and version, each layer's id and version, the resolved guide's
  hash and the prompt sent, with what #9561 stores; the CLI and MCP return them; two readings of a page answer "same
  inputs" or what differs. Acceptance: two reads of one page with one guide report equal hashes; after one rule is
  edited the third reports another hash and the project's layer. *Tests (to write):*
  `test_a_reading_names_its_guide_and_prompt` in the engine's recipes unit tests.
- `guides.record.temperature-stated` — **[GAP]** (#9568) a reading step sends temperature 0 where the provider takes
  one; where it does not, the record says the provider's default was used and could not be set; the value is never
  unrecorded. Acceptance: a read through a stub provider records 0; through one that refuses a temperature it records
  the sentence. *Tests (to write):* `test_reading_steps_state_their_temperature`.
- `guides.record.old-version-said-never-reread` — **[GAP]** (#9568) a reading made with an older version of a guide
  says so and which version is current; no page is read again because a guide changed. Acceptance: after a guide's
  version rises, the page's reading reports "made with version 1; version 2 is current" and no run starts. *Tests (to
  write):* `test_an_old_guide_version_is_said_not_reread`.

### E. The test and the score

- `guides.evidence.specific-against-generic-measured` — **[GAP]** (#9563) before any guide is built, the shipped period
  preset is measured against the generic one on the same checked public pages: the generic preset, the period preset,
  the period preset without its period block, and the preset of the wrong period; two model families; three runs an
  arm; the measures of section 5. Acceptance: a table of arms by measures with the run-to-run spread is on the issue,
  and this spec's "Specific or generic" section is amended with the figures. *Tests (to write):* the scorer's replay
  test on the recorded answers.
- `guides.test.with-and-without-on-checked-pages` — **[GAP]** (#9569) one job reads the same checked pages with the
  frame alone, with the guide, and with its previous version, leaving each layer out in turn; it records answers so a
  second scoring makes no model call, and only it writes a guide's test record. Acceptance: on fixture pages and two
  stub readers the job writes the three arms' figures; run again, it calls no reader. *Tests (to write):*
  `test_guide_test_runs_with_and_without_and_replays` in the engine's training unit tests.
- `guides.test.ships-only-if-better` — **[GAP]** (#9569) a guide's status becomes `shipped`, and it becomes a default,
  only when its test shows it better than the frame alone on at least one measure by the significance rule and worse
  on none; otherwise it is usable by choice and says "not tested" or "no better than the generic reading".
  Acceptance: a guide inside the noise band stays `reviewed` with its figures; one better on abbreviations and no
  worse elsewhere ships. *Tests (to write):* `test_a_guide_ships_only_if_better`.
- `guides.test.key-is-a-persons` — **[GAP]** (#9569) the test's pages are checked by a person and held out by whole
  page; a key made by correcting a machine draft is recorded as that and the score line says so; pages a hand's guide
  took rules or examples from are refused as its test pages. Acceptance: a test given a page the hand's guide cites is
  refused with the page named. *Tests (to write):* `test_learnt_pages_are_never_test_pages`.
- `guides.test.score-shown-with-its-limits` — **[GAP]** (#9574) wherever the app names a guide it shows the score line
  the engine serves: the figure with and without the guide, the number of checked pages, the set, the date, and "key
  from a machine draft" where that is so; an untested guide says "not tested". Acceptance: the Guides list shows a
  tested guide's line word for word and an untested one's "not tested". *Test:* ReadingGuidesListTests (to write, in
  the app's unit tests).

### F. Research

- `guides.research.draft-from-sources-only` — **[GAP]** (#9570) Research a Guide writes a draft in the schema in which
  every rule carries a source, a locator and the passage it rests on; it shows its cost before it starts and keeps its
  record (queries, sources read, model, cost) with the guide. Acceptance: a stub model's draft with one unsourced rule
  is returned with that rule refused. *Tests (to write):* `test_research_draft_has_a_source_on_every_rule`,
  `test_research_shows_its_cost_first` in the engine's recipes unit tests.
- `guides.research.sources-checked-by-code` — **[GAP]** (#9570) a check that calls no model confirms each source's
  identifier resolves and each quoted passage is found in the text obtained; a source that could not be read is marked
  not read; the draft lists what was looked for and not found. Acceptance: a planted false quotation is caught and its
  rule marked unverified. *Tests (to write):* `test_research_draft_has_a_source_on_every_rule`.
- `guides.research.a-person-reviews-each-rule` — **[GAP]** (#9570, #9577) a draft becomes `reviewed` only when a person
  has accepted, edited or rejected each rule; the reviewer and the date are kept; an agent session is refused that
  change. Acceptance: the status change made by an agent identity is refused with the reason. *Tests (to write):*
  `test_an_agent_cannot_mark_a_guide_reviewed`.
- `guides.hand.rules-from-checked-lines` — **[GAP]** (#9571, #8599) from a hand's checked sample a step proposes habit
  rules (a sign and what it is, a letter form, how amounts are written), each citing the checked lines it was seen on;
  a person accepts, edits or rejects each; the hand's guide applies only to lines attributed to that hand.
  Acceptance: a proposed rule with no checked line is refused; a line of another hand does not get the rule. *Tests
  (to write):* `test_a_hands_rule_cites_checked_lines`, `test_hand_layer_applies_only_to_that_hands_lines`.
- `guides.hand.examples-by-reference` — **[GAP]** (#9571) a hand's example lines are references to the library's own
  lines (picture and checked text), never copies; at most four are sent with a read. Acceptance: deleting the line
  removes the example, and the guide says one is missing. *Tests (to write):*
  `test_hand_examples_are_references_not_copies`.

### G. Published and shared

- `guides.migrate.presets-become-guides-byte-for-byte` — **[GAP]** (#9565) the first guides are made from the six
  reading presets, the review profiles and the palaeography guides (section 8); on the day of the move the frame plus
  the guide renders, byte for byte, the prompt each preset sent. Acceptance: six golden prompts match. *Tests (to
  write):* `test_first_guides_render_the_preset_prompts` in the engine's workflows unit tests.
- `guides.migrate.one-store` — **[GAP]** (#9565) after the move there is one store of guide text: the prompt text in
  the preset workflows, the review profiles' context and lens text and the palaeography folder are deleted in the same
  change, with their callers moved. Acceptance: the review of a Spanish project of 1750 sends the same lens text as
  before, from the guide. *Tests (to write):* `test_no_second_copy_of_guide_text`.
- `guides.publish.generated-reference-page` — **[GAP]** (#9573) each shipped guide has a generated reference page (what
  it covers, rules with citations, bibliography, test record, versions); a guard fails when a page is not current
  with its guide. Acceptance: editing a guide without regenerating fails the guard. *Tests (to write):* the
  generator's test in the scripts unit tests.
- `guides.share.make-copy-edit` — **[GAP]** (#9572) a person's guides live in the library: new, a copy of a shipped
  one, a research draft or a hand's; an edit makes a new version; a shipped guide is never edited in place. Each is an
  audited action with undo. Acceptance: editing a copy leaves the shipped guide and its hash unchanged. *Tests (to
  write):* `test_guide_export_import_round_trip` in the engine's recipes unit tests.
- `guides.share.export-import` — **[GAP]** (#9572) export writes one file holding the guide, its sources and its test
  record; import validates it, keeps its author and licence, and marks it "from elsewhere: not tested on your pages".
  Acceptance: export then import into another library gives a guide with the same hash and that mark. *Tests (to
  write):* `test_guide_export_import_round_trip`.
- `guides.share.examples-stay-home` — **[GAP]** (#9572) an export leaves out example line pictures and checked text
  unless the person chooses to include them, and says what it left out; publishing is an offer, never automatic.
  Acceptance: a hand's guide exported by default holds its rules and no line text. *Tests (to write):*
  `test_export_leaves_examples_out_unless_chosen`.
- `guides.share.recipe-carries-its-guides` — **[GAP]** (#9572, #9409) an exported recipe carries the ids and versions
  of its guides and the files of those that do not ship with Fichero, with its bibliography. Acceptance: a recipe
  using one shipped and one own guide exports one guide file and two ids. *Tests (to write):*
  `test_exported_recipe_carries_its_guides`.
- `guides.cli.commands` — **[GAP]** (#9572) `guides list`, `show`, `resolve` (for a page), `new`, `copy`, `edit`,
  `test`, `export` and `import` exist in the CLI and by the same names over MCP, each an audited action. Acceptance:
  each command calls its action. *Tests (to write):* `test_guides_cli_commands`.

### H. In the app

- `guides.app.list-and-page` — **[GAP]** (#9574) the app has a Guides list in the Recipes window (what each covers in
  words, layer, status, score line, version; shipped, mine and imported told apart) and a page per guide with its
  rules by section, each rule's citation opening its source, its test record and its versions; an unreadable guide is
  listed with its field. *Test:* ReadingGuidesListTests, ReadingGuidePageTests (to write, in the app's unit tests).
- `guides.app.step-names-its-guide` — **[GAP]** (#9575) on the read, review, expand and modernise steps the app shows
  one line served by the engine (the guide in words, why it was chosen, its score, or "Generic rules: no guide for
  this material yet"), with Change… (the guides that fit, most specific first), a rule switched off or edited for this
  project, and Reset. *Test:* ReadingGuideStepLineTests (to write, in the app's unit tests).
- `guides.app.reading-names-its-guide` — **[GAP]** (#9576, #9539) a reading's details in the app show the guide and
  versions that made it, the model, the temperature and the image size sent, "same inputs as" another reading or what
  differs, and for an older guide version a note with an offer to read again that starts nothing by itself. *Test:*
  ReadingMadeWithTests (to write, in the app's unit tests).
- `guides.app.review-test-share` — **[GAP]** (#9577) in the app a researched draft opens as a review (each rule beside
  its source passage; Accept, Edit, Reject; what research did not find), Test on Checked Pages… shows the pages that
  fit and the cost and then the figures with and without the guide, and Export… and Import… say what stays out and
  where a guide came from. *Test:* ReadingGuideReviewTests, ReadingGuideTestAndShareTests (to write, in the app's unit
  tests).

## Lines this spec builds on or amends (cited, not copied)

| Line | Owner | What changes |
|---|---|---|
| `source.paleography.guides-are-data` [OK] | `source/languages-scripts-signs.md` | stays true until #9565 moves the fifteen files into the one store; its test then pins the new schema |
| `source.paleography.chosen-from-script-and-language`, `.filled-from-the-resolved-context` | same | built as part of `guides.compose.*`: the same chooser, with period, place, kind and hand added |
| `source.paleography.shown-and-edited-in-the-recipe` | same | its app half is `guides.app.step-names-its-guide`; a person's edit is the `project` layer |
| `source.paleography.measured` | same | the replay baseline it asks for is one arm of `guides.test.with-and-without-on-checked-pages` |
| `reading-card.schema.*` (`guide` field) | `source/reading-cards.md` | a card names a guide by id and version; it holds no rule text |
| `reading-card.prompt.one-builder-for-every-reading-path` [OK] | same | the builder's "Reading guide" sentence becomes the resolved guide's rules for the step |
| `source.job.review-is-built-from-the-project-and-a-profile` | `source/models-chains-and-projects.md` | a profile's context and lenses become a guide's sections; the chooser stays |
| `processing.normalise.profile-per-language-and-script` | `source/processing-model.md` | the profile it proposes is the guide's orthography rules for `modernise` |
| `step.read-a-page.expert-read-*` | `source/steps/read-a-page.md` | the sums check takes its units from the guide's `checks`; its input hashes include the guide's |
| `hands.records.*`, `hands.evidence.sample-per-hand` | `source-model/hands.md` | a hand may have a guide; the checked sample is where its rules come from |
| `recipes-window.sources.*` | `ui/recipes-window.md` | a step's sources include its guide's, rule by rule |

## Decisions

None yet. The owner's question of 2027-01-01 is answered in "Specific or generic" as a proposal.

## Test matrix (paste from `../TEST-TEMPLATE.md`, tick the legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the step line, the score line, the review states | the app's unit tests (to write) |
| Availability (Swift) | y | Guides reachable from the Recipes window | same |
| Backend (pytest) | y | schema, composition, steps, record, test, research, sharing | the engine's recipes, workflows and training unit tests (to write) |
| MCP | y | the guides tools map to their actions | the generated MCP test |
| CLI | y | the guides commands | the CLI's tests (to write) |
| Click-around (XCUITest, Mac) | y | open Guides, open a guide, switch a rule off and reset | to write |
| iPhone (iOS) | n | | |
| iPad | n | | |
| Load (#4634) | y | resolving a guide per line on a 500-line page stays bounded | the engine's perf tests (to write) |

## Documentation matrix (paste from `../DOC-TEMPLATE.md`, tick the audiences this reaches)

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual (see `Manual:` above) |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | the guides tools |
| Scripter | CLI `--help` | y | the guides commands |
| Reference | capability/endpoint reference | y | generated; and one generated page per shipped guide |

## Preview harness

`ReadingGuidePreview` renders a sample guide (two sections, one rule with a literature citation, one observed on
lines, one unverified; a score line and an untested state) without the engine, beside the page's pure model. It is the
source of the manual's screenshots of the Guides list, a guide's page and the step line.

## Accessibility identifiers

| Identifier | What it is |
|---|---|
| `guides.entry` | Guides in the Recipes window's sidebar |
| `guides.row.<id>` | a guide's row |
| `guides.page.rule.<id>` | a rule on a guide's page; `guides.page.rule.<id>.source` opens its citation |
| `guides.step.line`, `guides.step.change`, `guides.step.reset` | the guide's line on a step, and its two buttons |
| `guides.menu.research`, `guides.menu.learn-hand`, `guides.menu.test`, `guides.menu.export`, `guides.menu.import` | the Guides menu's verbs |
| `guides.review.accept`, `guides.review.edit`, `guides.review.reject` | the three buttons of a rule under review |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `guides.entry` | Guides | The reading guides Fichero has for your material | `guides.entry` | [MISSING] |
| `guides.step.change` | Change… | Choose another guide that fits this material | `guides.step.change` | [MISSING] |
| `guides.step.reset` | Reset | Return to the guide Fichero chose | `guides.step.reset` | [MISSING] |
| `guides.menu.research` | Research a Guide… | Draft a guide from published sources; you review every rule | `guides.menu.research` | [MISSING] |
| `guides.menu.test` | Test on Checked Pages… | Read your checked pages with and without this guide | `guides.menu.test` | [MISSING] |
| `guides.page.rule.<id>.source` | the source's short reference | Open the source of this rule | `guides.rule.source` | [MISSING] |

## Sources

Literature cited in "Specific or generic". Quotations and page numbers are in the research programme's review; the
first six and the eighth were page-checked there, the seventh and ninth are from their abstracts only.

1. Mark Humphries et al., "Unlocking the Archives: Using Large Language Models to Transcribe Handwritten Historical
   Documents," *Historical Methods* (2025). doi:10.1080/01615440.2025.2500309.
2. Giorgia Crosilla, Lukas Klic and Giovanni Colavizza, "Benchmarking Large Language Models for Handwritten Text
   Recognition," *Journal of Documentation* (2025). doi:10.1108/jd-03-2025-0082.
3. Ari Vesalainen et al., "Error Patterns in Historical OCR: A Comparative Analysis of TrOCR and a Vision–Language
   Model" (2027). doi:10.1007/978-3-032-36042-7_15.
4. Eric Ayllon, Abel Gandia and Jorge Calvo-Zaragoza, "Exploring In-Context Learning for Handwritten Text
   Recognition," arXiv (2026). doi:10.48550/arXiv.2609.37195.
5. Marina Gardella et al., "When Low CER Is Not Enough: An Analysis of Hallucinations in Vision-Language OCR Systems
   on Historical Uruguayan Documents," arXiv (2026). doi:10.48550/arXiv.2607.24077.
6. Wouter Haverals and Andrew Janco, "Not Flawless, but Good Enough: Vision-Language Models and the Invisible Errors
   of Machine Transcription," *Computational Humanities Research 2027*. doi:10.63744/o8DwLMWnlzot.
7. Théo Moins et al., "MEDUSA: A Curriculum-Based Vision-Language Framework for Multilingual Medieval Handwritten Text
   Recognition" (2026), HAL hal-05744493. Abstract only.
8. S. Torres Aguilar, "TRIDIS: A Comprehensive Medieval and Early Modern Corpus for HTR and NER," arXiv (2025).
   doi:10.48550/arXiv.2503.22714.
9. Thibault Clérice et al., "CATMuS Medieval: A Multilingual Large-Scale Cross-Century Dataset in Latin Script for
   Handwritten Text Recognition and Beyond," ICDAR 2024. doi:10.1007/978-3-031-70543-4_11. Not re-read for this spec.

## Open questions

For the owner:

1. **Order.** The test of #9563 (the period preset against the generic one, on public checked pages) comes before any
   guide code, under a proposed cap of US$15. Is that the right first spend?
2. **Who reviews a shipped guide.** A researched guide needs a person who knows the writing. For the Spanish guides
   that can be the owner or a collaborator; for the Eastern Algonquian guide (#9585) it should be a speaker or a
   scholar of the language. Who, and does an unreviewed guide ship as "researched, not reviewed" or not at all?
3. **Licence.** Shipped guides as CC BY 4.0, the licence the flagship recipe already states. Agreed?
4. **A hand's example lines in an export.** Left out unless chosen, as written here. Should they ever be allowed into
   a published guide, given they are pictures of a person's sources?
5. **Old preset names.** `source/processing-model.md` retires them through the name ledger; #9410 asked that saved
   projects and scripts keep working. Should a run naming a retired preset be refused with the new step named, or run
   the new step with that preset's guide pinned?

For the manager:

6. **The milestone.** This spec sits in `read-any-hand` beside hands and reading cards' issue. If guides should be
   their own milestone, the issues move by number.
7. **The research role.** Shipped guides are researched in the builder by its research role. In the app the step takes
   whatever frontier model the person has allowed, and #9544 would let it run through an installed agent CLI. Is a
   minimum model stated, or only the source check?

## Plan steps

#### Step 1.1 — Measure the period preset against the generic one, with and without (#9563)
- Behaviours: `guides.evidence.specific-against-generic-measured`
- Files: none in the product; the scorer and the recorded answers under the engine's tests fixtures
- Done when: the table of arms by measures is on #9563, the scorer's replay test passes, and "Specific or generic" carries the figures

#### Step 2.1 — The guide's schema, a citation on every rule, versions never edited (#9564)
- Behaviours: `guides.data.one-schema`, `guides.data.every-rule-cites`, `guides.data.versions-never-edited`
- Files: a new guides module in `fichero-server/src/fichero_server/recipes/`; a new guard in `scripts/`
- Done when: test_guide_schema, test_guide_version_is_never_edited

#### Step 2.2 — One frame and the first guides from the presets, the review profiles and the palaeography data (#9565)
- Behaviours: `guides.steps.one-frame-per-step-kind`, `guides.migrate.presets-become-guides-byte-for-byte`, `guides.migrate.one-store`
- Files: `fichero-server/src/fichero_server/resources/default_workflows/`, `fichero-server/src/fichero_server/recipes/seed/review-profiles/`, `fichero-server/src/fichero_server/resources/paleography/`, `fichero-server/src/fichero_server/recipes/review_profiles.py`, `fichero-server/src/fichero_server/llm/reading_prompt.py`
- After: Step 2.1
- Done when: test_first_guides_render_the_preset_prompts, test_no_second_copy_of_guide_text

#### Step 3.1 — Compose the layers; resolve per page from the source model (#9566)
- Behaviours: `guides.compose.layers-most-specific-wins`, `guides.compose.resolved-per-page-from-the-source-model`, `guides.compose.budget-names-what-is-left-out`
- Files: the guides module; `fichero-server/src/fichero_server/recipes/review_profiles.py`; `fichero-server/src/fichero_server/llm/reading_prompt.py`
- After: Step 2.2
- Done when: test_guide_layers_compose_most_specific_wins, test_guide_resolves_from_the_page_not_the_project, test_no_fit_is_the_frame_alone_and_says_so, test_guide_budget_names_what_it_left_out

#### Step 3.2 — Read, review, expand and modernise take the resolved guide (#9567)
- Behaviours: `guides.steps.take-the-resolved-guide`, `guides.steps.say-which-guide-and-why`
- Files: `fichero-server/src/fichero_server/workflows/tools/vision_base.py`, `fichero-server/src/fichero_server/workflows/tools/transcribe_review.py`, `fichero-server/src/fichero_server/llm/line_reader.py`, `fichero-server/src/fichero_server/recipes/start.py`
- After: Step 3.1
- Done when: test_each_step_kind_sends_its_part_of_the_guide, test_no_other_traditions_rule_is_sent

#### Step 3.3 — A reading stores its guide; reading steps state their temperature (#9568)
- Behaviours: `guides.record.reading-stores-its-guide`, `guides.record.temperature-stated`, `guides.record.old-version-said-never-reread`
- Files: the reading's record in the engine's models and `fichero-server/src/fichero_server/workflows/tools/vision_base.py`
- After: Step 3.1, #9561
- Done when: test_a_reading_names_its_guide_and_prompt, test_reading_steps_state_their_temperature, test_an_old_guide_version_is_said_not_reread

#### Step 4.1 — The guide's test on checked pages; ship only if better (#9569)
- Behaviours: `guides.test.with-and-without-on-checked-pages`, `guides.test.ships-only-if-better`, `guides.test.key-is-a-persons`
- Files: a new test job in the engine's training package; the guides module
- After: Step 3.1, Step 1.1
- Done when: test_guide_test_runs_with_and_without_and_replays, test_a_guide_ships_only_if_better, test_learnt_pages_are_never_test_pages

#### Step 4.2 — Research a Guide: a draft from the literature with checked sources (#9570)
- Behaviours: `guides.research.draft-from-sources-only`, `guides.research.sources-checked-by-code`, `guides.research.a-person-reviews-each-rule`
- Files: a new research step in the engine's recipes package; the guides module
- After: Step 2.1
- Done when: test_research_draft_has_a_source_on_every_rule, test_an_agent_cannot_mark_a_guide_reviewed, test_research_shows_its_cost_first

#### Step 4.3 — A hand's guide from its checked lines (#9571)
- Behaviours: `guides.hand.rules-from-checked-lines`, `guides.hand.examples-by-reference`
- Files: `fichero-server/src/fichero_server/models/hands.py`, `fichero-server/src/fichero_server/api/routes/document/hands.py`, the guides module
- After: Step 3.1
- Done when: test_a_hands_rule_cites_checked_lines, test_hand_examples_are_references_not_copies, test_hand_layer_applies_only_to_that_hands_lines

#### Step 4.4 — Make, edit, export and import a guide; a recipe carries its guides; CLI and MCP (#9572)
- Behaviours: `guides.share.make-copy-edit`, `guides.share.export-import`, `guides.share.examples-stay-home`, `guides.share.recipe-carries-its-guides`, `guides.cli.commands`
- Files: new guides routes in the engine's API; the generated CLI and MCP surfaces
- After: Step 2.1, Step 4.1
- Done when: test_guide_export_import_round_trip, test_export_leaves_examples_out_unless_chosen, test_exported_recipe_carries_its_guides, test_guides_cli_commands

#### Step 4.5 — A generated reference page per shipped guide (#9573)
- Behaviours: `guides.publish.generated-reference-page`
- Files: a new generator and guard in `scripts/`; generated pages under `docs/reference_manual/`
- After: Step 2.2, Step 4.1
- Done when: the generator's test and the guard pass; `scripts/check_docs_publication.py` passes

#### Step 5.1 — The Guides list and a guide's page (#9574)
- Behaviours: `guides.app.list-and-page`, `guides.test.score-shown-with-its-limits`
- Files: new views and a store for guides in the app's Recipes window
- After: Step 2.2
- Done when: ReadingGuidesListTests, ReadingGuidePageTests

#### Step 5.2 — A step names its guide, with Change… and Reset (#9575)
- Behaviours: `guides.app.step-names-its-guide`
- Files: the step card view in the Recipes window and Set Up's step rows
- After: Step 3.2, Step 5.1
- Done when: ReadingGuideStepLineTests

#### Step 5.3 — A reading's details name its guide and what was sent (#9576)
- Behaviours: `guides.app.reading-names-its-guide`
- Files: the reading's details in the inspector and the version history
- After: Step 3.3
- Done when: ReadingMadeWithTests

#### Step 5.4 — Review a researched guide, test it, export and import it (#9577)
- Behaviours: `guides.app.review-test-share`
- Files: new review, test and share views for guides in the Recipes window
- After: Step 4.1, Step 4.2, Step 4.4, Step 5.1
- Done when: ReadingGuideReviewTests, ReadingGuideTestAndShareTests

### The first guides to research

Each is an issue of this milestone, researched as section 6 says, reviewed by a person and tested before it ships. In
order: Spanish 1700 to 1900 (#9578); Spanish colonial account books, a document-type guide (#9579); Spanish 1500 to
1700 (#9580); Latin documentary hands (#9581); English secretary and round hands (#9582); German Kurrent (#9583);
Nahuatl in Latin script (#9584); Eastern Algonquian languages in Latin script (#9585); then the other shipped
traditions brought to rule-level citations, and Balinese and Old Javanese (#9586).
