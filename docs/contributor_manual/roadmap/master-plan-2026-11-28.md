# Fichero master review and roadmap — 2026-11-28

> **Superseded in two places by the owner's rulings of 2026-12-15 (#7819).** (1) The knowledge graph, people and things are no
> longer "after 1.0" or "explicitly not in 1.0": they are worked on from Alpha, in two lanes of their own
> (`../specs/roadmap.yaml`, phase `knowledge`; `../specs/kg/entities-things-and-places.md`). (2) Alpha 1 no longer "stays on 20
> December": it has no fixed date and ships when the first taxonomy and knowledge screens land. The text below is the plan as
> written on 2026-11-28 and is not edited; where it disagrees with these two rulings, the rulings hold.

Read-only review of `origin/integration` at `176e8c0d40`, the builder's queue and journal, the briefs, the open issues
(2,235) and the owner's rulings to 2026-11-28. Nothing in the repo was changed and no issue was filed. Where a claim
was read from code but not run, it says "inferred". Dates are proposals; the lengths come from the measured pace in
section 9.

**The one-paragraph finding.** The app's core loop exists in the engine and is mostly reachable, but almost nothing a
person touches is finished: the spec lines for the areas the owner named are 60 to 95 per cent `[PARTIAL]` or `[GAP]`
(Activity 142 OK against 240 not; training window 1 against 32; Recipes window 0 against 13). Meanwhile the builder is
spread thin. Since 2026-11-25, of about 470 commits on integration, 128 are `docs(spec)`, about 130 are the harness
itself, and fewer than 60 change the app a person sees. In the last 14 days 188 issues closed and 513 were opened. The
fix is not more workers. It is one order, fewer lanes, a channel ladder that says what "finished" means, and a backlog
triage that stops the count growing.

**One source per fact (owner 2026-12-03).** This plan holds the why and the goals. The order of milestones is
`specs/build-order.md` and nowhere else. The phases, dates, releases and lane counts are `specs/roadmap.yaml`. Every
ordered list of milestones and every table of dates below is historical: it shows what was planned on the date its
heading or paragraph carries, and where it differs from those two files, they are right. The places are marked: the
update of 2026-12-01 below, and sections 1.0, 1.1 and 7. Where the phases and the tiers still disagree is question 53
in `questions.yaml`.

**Updated 2026-11-29 with the owner's answers of 2026-11-28** (`questions.yaml`). Section 0 lists every answer and where
it changes this plan; the sections below are edited to match, and section 13 keeps the questions as they were asked.

**Updated 2026-12-18: every step with a specialised model.** The owner's directions of that day are section 0.2:
every step that runs a model gets a small local model of its own (it supersedes answer 5), Fine-tune and Distil are
two actions, training is per step in the Recipes window, and builder capacity grows. 3.6 has the step-by-step table,
4.7 the order of the work, 8.1 the capacity, 9.2 what the wider Phase 4 costs, and section 13 questions 54 to 59.

**Updated 2026-12-19: the owner's rulings of that day, and a measured timeline.** Section 0.3 lists the rulings.
Section 9.3 has the pace as measured (30 landings a day on average, 86 a day the target), the remaining spec lines
milestone by milestone and the calendar they give; it is re-measured weekly. The open-issue count in the first
paragraph (2,235) was 2,687 on 2026-12-19, and the dates in this header (Alpha 1 on 20 December, 1.0 on or about
23 May 2027) were never tied to a measured rate: 9.3 replaces them.

**Updated 2026-11-30: bottom-up, one tier finished before the next.** The owner ruled that specs are finished from the
bottom of the app up, and only the foundation lanes get work until their specs are done and their milestones closed. A
tier is finished when every line is `[OK]`, the spec is APPROVED and each line has a test. The seven tiers, and the
standing tracks beside them, are listed in `specs/build-order.md` ("Tiers", "Standing tracks"). The other areas' lanes
are held.

**Updated 2026-12-01: five milestones (historical: `specs/build-order.md` was ordered the same day into the seven
tiers, with structured data sixth).** The owner's order of 2026-11-30, as the masterplan step was given it, has five
milestones: 1. the source model, 2. the runner (recipe runner, workflow runner, Activity), 3. segments, 4. structured
data and entity cards on the attributes system, 5. the rest. Builder speed and the reuse-first rule (one-path) run
alongside. It differs from the seven tiers in one place: structured data comes fourth, before reading and
recipes, which are now the first of the rest. Section 1 opens with the five milestones, their specs, their build-order
steps, what is done and what is next; section 7 gives the reasons. Section 16 is the old `SPEC-PLAN.md`, the map from
pipeline stage to spec. Three audits this order
rests on had not landed when this was written: source-audit-1 and spec-approval-1 (they fold three source specs into
others, delete the old source plans and build notes, and give about twenty source specs a build order) and
runner-audit-1 (no commits yet). Their counts are not used below; each milestone says what it waits on. Sections 2 to
6 and 8 to 15 still describe the 2026-11-28 phases.

(Historical, of 2026-11-29. Superseded on 2026-12-19 by 9.3: the spec lines end between late January and mid-June
2027, about April in the middle, and no release date is worked to.)
**The new 1.0 date: planned for on or about Sunday 23 May 2027. The range is late April to mid-July 2027.** It was
18 April. Four answers moved scope into 1.0 (the Models window searching online for every step, training on Hugging
Face Jobs and a cluster as well as this Mac, sharing between two Macs as Beta, the Research window as Alpha), the
macOS floor became 15, and one of the six lanes now rotates through the paused areas. That is about 380 more spec
lines and issues on 1,520, at five lanes' pace instead of six (section 9). Alpha 1 stays on 20 December; Beta 1, the
first public beta, moves from 17 to 24 January.

---

## 0. The owner's answers of 2026-11-28, and what each changes

"As recommended" means the plan was already written to it. **Bold** marks an answer that differs from the
recommendation.

| Q | The answer | Where it changes the plan |
|---|---|---|
| 1 | Recipe › Step › Tool. A Step is the graph of Tools (today's workflow, edited on the canvas; the Tools are the editor sidebar's palette). Each Tool has its own instructions (prompt, settings) and typed inputs: a segment, line, word, page, flow or document. "Workflow", "chain" and "node" leave the screen. "Action" stays the engine's undoable edit | 3.3, 3.8; "The words" in the five specs named in section 14, item 7 |
| 2 | Only "Tool"; a tool made of others says "made of 3 tools" as secondary text | 3.3 |
| 3 | "Run steps…"; saving the sequence makes a Recipe | 3.3; `ui/workflows.md`, the bar |
| 4 | **Drop "Stage".** Set Up's pages are pages of steps | 3.1, 3.8; `source/recipe-designer.md` and the windows spec's question 3 |
| 5 | **An order of trainables: regions, lines, spaCy, the knowledge graph, the kinds of reader. 1.0 does the obvious ones: YOLO, spaCy, Kraken, MLX vision models, Hugging Face.** The others say "cannot be taught yet", with the reason | 1, 2, 4.7, 9 (Phases 3 and 4), 12: more than the two steps the plan had. **Superseded 2026-12-18 (0.2, direction 1): every step** |
| 6 | As recommended: reading and finding steps have an error measure in 1.0; names, statements and catalogue after (#5545) | none |
| 7 | As recommended: agreement is shown, labelled "agreement, not accuracy", with a prompt to correct 20 lines; a stated small-sample range replaces the 100-line floor | none (4.2, Phase 3) |
| 8 | Yes: 1.0 as section 1 defines it, teaching inside it as badged Beta | none; section 1 now also holds what questions 25, 27 and 28 added |
| 9 | Yes: a public beta at Beta 1, announced on the site only; no wider notice until Beta 2 | the date moves with Beta 1, to 24 January |
| 10 | The download follows the channel: Alpha until Beta 1, then Beta, then Release at 1.0. The site stays on Dev until channels are switched on | 2.1 |
| 11 | Nightlies go to Dev. **Alpha goes out about weekly, and Beta when an Alpha is ready and tested** | 2.1, the lane |
| 12 | Yes, in Phase 1 | 2; the channels spec's "features.yaml moves" |
| 13 | Yes (2.2): steps and tools carry tiers; `check_recipe` reports them and Start skips a hidden step | 2.2; the channels spec |
| 14 | **Never by itself.** Only the owner's tick closes a `needs-your-test` issue. They go on the owner's daily test list; the owner's feedback there closes or reopens them; the manager reminds the owner of the ones waiting | 11.1, 11.4, 12 |
| 15 | Yes, **applied directly, with no read-only first pass.** Each close has a reason comment with evidence and the 10 per cent second-model review. An issue with a residue is retitled and kept | 11.1; section 14, items 8 and 9 |
| 16 | Yes, in two stages | 11.2; `roadmap.yaml`'s `targets:` is stage 1 |
| 17 | **No. A spec's issues keep being filed as soon as the spec lands, so it is visible what is coming** | 11.1 ("Stop the inflow" is withdrawn), 9, 11.4 |
| 18 | Six writing lanes and one spec lane | none |
| 19 | **Keep the knowledge graph, canvas organise and read-any-hand moving: each has a phase, and one slot of the six rotates through them. The code audit runs behind each phase** | 8, 9 (five lanes on the phase), `roadmap.yaml`'s `rotate:` |
| 20 | Moot: all six Fable spec lanes ran and landed or are landing; their build steps follow the phases | 8 |
| 21 | Yes: the Pro is dropped as a check runner | 8 |
| 22 | **The owner quit the Xcode polish session and handed the `owner-polish` branch and the pane head to the builder (lane `owner-polish`)** | 6 (item 15), 7 (item 7) |
| 23 | Yes: Find Words Beta, characters Alpha, strokes after 1.0 | none (2, 3.7) |
| 24 | **Every step: the Models window searches online for every model-running step's models in 1.0** | 1, 2, 4.3, 9 (Phase 3), 12 |
| 25 | **This Mac, Hugging Face Jobs and a cluster, all in 1.0, with their tiers set in `features.yaml`** | 1, 2, 7, 9 (Phase 4), 11.2 (target 5), 12 |
| 26 | **macOS 15 now** (the platform-floor spec's question 1); ask again about 14 for the client alone | 1, 7, 9 (Phases 2 and 5) |
| 27 | **It is close: sharing between two Macs ships in 1.0 as Beta** | 1, 2, 7, 9, 11.2 (target 12), 12 |
| 28 | **Build the Research window before 1.0, as Alpha** | 1, 2, 7, 9, 11.2 (target 11), 12 |
| 29 | Yes: one spec lane, in Phases 1 and 2 | none (6) |
| 30 | **No public roadmap; it stays in the repository** | 2.4, 10 (`roadmap.yaml` has no `public:` block) |
| site | The website keeps offering the Dev build for now, and changes once channels are switched on | 2.1 |
| central | Yes, all of it: `AGENTS.md` names this plan as the master order; the builder reads `roadmap.yaml` and `questions.yaml`, with a console page and a live ETA | 10 |
| platform floor | The Mac floor is macOS 15 for both apps; the iOS floor is 26; no Intel standalone build (the client covers Intel Macs); Xcode Cloud archives and uploads to TestFlight on release tags only, with the engine as a prebuilt bundle, and every test runs on GitHub Actions (`release/platform-floor-and-ci.md`, questions 1, 2, 6 and 7; its 3, 4, 5 and 8 are open) | 1, 7, 9 |

What "in 1.0 as Beta" and "as Alpha" mean here: the area has passed that rung of the ladder by the 1.0 date and is in
the 1.0 build, shown with its badge to a person who has chosen that channel (2.3, item 2). The Release channel of 1.0
shows the Release areas only. That is this plan's reading of the answers, and of "badged Beta" in question 8.

One thing the answers leave open: question 1 makes a Step the graph of Tools, and question 2 lets a Tool be made of
tools. What Compare and Teach take as the unit when a step's graph holds several tools (3.3 assumed "a Step uses one
Tool") is not answered; 3.6's rule, that the measure belongs to the Step, holds either way.

### 0.1 The owner's answers of 2026-12-01

Questions 31 to 52 in `questions.yaml`, each answered on 2026-12-01. The ruling on each issue is also to be a comment on it
(the manager's message of that day).

| Q | The answer | Where it changes the plan |
|---|---|---|
| 31 | The tier 1 engine milestones are approved in intent: `observable-data-layer`, `audited-action-layer`, `engine-startup-lifecycle`, `importer`, `undo-trash-rollback`. `undo-trash-rollback` folds the safety specs (`safety/`, `safety/undo-trash-rollback.md`) into one current spec. `segment-representations`: slice 0 is approved; it may merge into `source-model` | 1.0 (milestone 1); `build-order.md`, tier 1 and line 10 |
| 32 | A new milestone, `capture` (#373), with its own spec: the person and the researcher agent capture through one audited path | `build-order.md`, tier 7 planned; the spec is to be written |
| 33 | #4609: PyMuPDF is replaced by pypdfium2 and pypdf now, as an early importer step | `build-order.md`, line 5 |
| 34 | #5906 comes first in `source-model` | 1.0 (milestone 1); `build-order.md`, line 7 |
| 35 | #5272: the engine is never kept warm between launches | `build-order.md`, line 4 |
| 36 | #3929: litellm and botocore are dropped if unused | track engine-bugs |
| 37 | #1847: the chat may change data, with a confirm | `build-order.md`, line 3 |
| 38 | #3129: a request with no user is refused | `build-order.md`, line 3 |
| 39 | #6749: a region has free key/value fields | `source/segment-metadata.md` |
| 40 | #5078: a language is stored as a BCP 47 code and shown as a name | `source/languages-scripts-signs.md` |
| 41 | #5115: the Inspector may offer actions; it never edits shapes or text | the Inspector's spec |
| 42 | #5067: the pass reading gets a design note; the owner picks from it | none until the note is written |
| 43 | #6518: hue is stored per region | segments (tier 3) |
| 44 | #6509: regions map onto the selected rendition | segments (tier 3) |
| 45 | #6514: Split is ⌥⌘S, Edit Points is ⌥⌘E | segments (tier 3) |
| 46 | #6522: the wording is "Part of the Text" | segments (tier 3) |
| 47 | #1798: bilingual text is kept, and tagged | `source/languages-scripts-signs.md` |
| 48 | #4830: the NLP draft is off until the purge UI exists | none |
| 49 | IIIF and the W3C annotation model are the first interchange | export (tier 7) |
| 50 | #5544 is split | `build-order.md`, line 5 |
| 51 | Builder: slow tests run nightly and each step runs a fast tier; GitHub Actions and Xcode Cloud take checks, within the `[ci]` caps; runners run flat out, limited by swap | 1.0 (Alongside); `build-order.md`, track builder-speed |
| 52 | The affordances spec (`ui/affordances-and-commands.md`) is extended to the Source view and the editors | the shell (tier 7) |

### 0.2 The owner's directions of 2026-12-18

The owner's words: "we really really want every single step to be able to be done with specialized models. Entities.
Modernization. Etc." and "get all this on the master plan". **Direction 1 supersedes answer 5 of section 0**, which
gave 1.0 four trainers (YOLO regions, Kraken readers, spaCy names, MLX vision readers) and let every other step say
"cannot be taught yet". The other rows are the same day's rulings and directions that go with it.

| # | The direction | Where it changes the plan |
|---|---|---|
| 1 | **Every step can be done by a specialised model.** A step that runs a model gets a small local model for its own job, with a measure, a teacher and a trainer. Entities and modernization are named first. "Cannot be taught yet" becomes a state a step leaves, with the piece it lacks named, not a 1.0 answer | 2 (the training row), 3.6 (the per-step table), 4.7, 9.2 (Phase 4 is wider), 13 (questions 54 to 59); `roadmap.yaml`, `phase-4` |
| 2 | **Fine-tune and Distil are different** ("Fine tune is based on my edits. Distil is a more powerful model. Eg distill from gemini to kraken."). Fine-tune trains the step's model on the person's corrections and nothing else. Distil has a teacher do the step on many pages and a small local student learn from its output; the corrections are the held-out test. Two buttons, two sources of data; one score, one gate, one Use This with Undo | 3.6; `specs/ui/recipes-window.md`, section D (`training-window.actions.distil-fine-tune-evaluate`) |
| 3 | **A Distil teacher is any model or step that does the job well** ("the paleographer or the modernized or the translator. Or the entities"): a cloud model, a step, a compound step or a chain, and several may teach one student | 3.6 (the teachers column); `recipes-window.md`, section D (the Distil sheet) |
| 4 | **Training is per step, in the Recipes window.** There is no Training window; a step is fine-tuned or distilled in its Inspector there. Stage 1 (#7702 to #7705) and Step 3.1 (#7708) of that spec are queued; how a score is shown is #8124 | 4.6, 4.7; it replaces "a Training window" wherever sections 2, 4.7 and 9 say it |
| 5 | **The order of the teaching work** is the five items of 4.7, inside Phase 4, each starting earlier where its step already has a measure | 4.7; `roadmap.yaml`, `phase-4` |
| 6 | **Builder capacity**: GitHub's free `xcode-27` runners take Swift compiles and tests (`builder-try --compile`, landing 2026-12-18); Xcode Cloud is paid overflow and the owner's call; an Ultra Mac is considered for local training on private archives and for Swift builds | 8.1, 9.2 |

**The owner's ruling of 2026-12-19, which answers questions 54 and 55 of section 13:** "all of them get specialised
model, you go systematically." Every step that runs a model gets its own specialised small local model, with a
measure, a teacher and a trainer; entities and modernization are not a first batch that the others wait behind.

- **Question 54 is closed.** No student is tied to a release: the owner's words on 1.0 are "it works steadily", so
  a step's student ships when it passes its gate, and no step is in or out of a build by name.
- **Question 55 is closed.** The order is systematic, not a list of favourites: steps that already have a measure
  first, then by how often the step runs. Entities and statements lead it. The whole list, step by step, is 4.7.1,
  and `roadmap.yaml`, `phase-4`, has one planned milestone for each step in that order.

Where sections 2, 3.6, 4.7 and 9.2 still say "entities and modernization first" or name question 54 or 55 as open,
this ruling and 4.7.1's order are what holds.

**Every language (owner 2026-12-19, #8183).** The entities and statements steps reach every language through data and
models, not code: a language profile, a coverage matrix of language × step scored by the knowledge bench with a tier
per language (Supported, Measured, Unknown) shown in the app, a multilingual base model for every language and a
specialist where its scores call for one, brought in by script family. The draft spec is
`specs/knowledge/kg-all-languages.md`.

**The builder pattern applied to model quality (owner 2026-12-19, #8125).** "yes, the builder pattern applied to model
quality, both locally and remotely. We have HF Jobs. But how to orchestrate?" The search for each step's and each
language's model runs as a loop: agents propose experiments, the engine runs them as jobs on this Mac, on Hugging Face
Jobs or on a cluster, the bench scores them, and a result is kept only if it beats the best on a hidden set and no
other language or script gets worse. The draft spec, with its proposal for the orchestration and its questions for
the owner, is `specs/compute/model-quality-loop.md`.

**A stress corpus, so the app is improved by using it (owner 2026-12-20, #8300).** Small public sets with checked
truth, 3 to 5 pages each, for every script, combination of scripts, hand, document type and source-model case the app
claims to handle; fetched into a scratch library and run every night through the CLI and MCP; what breaks becomes a
bug that lands through the builder with a repro test, and each score is evidence for the reading card (#8293) and the
app's measure views (#8298). The draft spec is `specs/harness/stress-corpus.md`; it builds on the test and benchmark
system (`specs/harness/test-and-benchmark-system.md`, #8272) and on the ground-truth catalogue
(`testing/ground-truth-catalogue.yaml`), and adds no second scorer, judge or catalogue.

**A harness for using Fichero (owner 2026-12-20, #8302).** "Like the builder, but for using Fichero, so it is improved
by being used" (paraphrased). A scratch Fichero with its own home and library is used every night by simulated users
(an archivist, a historian, a student, a newcomer), each with a goal drawn from the stress corpus and only the CLI and
MCP to reach it. The harness watches the engine log, memory, time and cost per step, every pass's score against
truth, and the user's experience; each finding is filed with its exact repro commands and fixed through the builder
with that repro as its test. The request choices per script and document type are searched by the model-quality loop
and the winners become the cards' measured defaults (#8293). Every run has a cloud cap, public pages only, and the
owner's keys only. The draft spec is `specs/harness/usage-harness.md`.

**Text that is not on the page (owner 2026-12-20, #8305).** Models sometimes write text that is not on the page;
Fichero must detect that, record it in the source model and warn the person everywhere a reading is used
(paraphrased). Every model-written reading carries a trust record (the signals checked, a level, who cleared it);
flagged lines are marked, counted and listed in the app; names, statements and search treat them as uncertain;
exports carry the flag; and the flags are scored against truth every night by the usage harness. The draft spec is
`specs/reading/hallucination-trust.md`.

### 0.3 The owner's rulings of 2026-12-19

As they were given to the step that wrote this section, paraphrased; only row 4 carries the owner's own words (in
0.2). Where an older section disagrees with a row, the row holds.

| # | The ruling | Where it changes the plan |
|---|---|---|
| 1 | **Builder speed comes first**, with trains for each area and stacked trains three deep | 1.0a (rows 1 and 10; row 10 said two); `roadmap.yaml`, the phase `builder`, now the first phase listed |
| 2 | **Swift compiles and tests run on GitHub's runners** | 1.0a (row 12), 8.1 |
| 3 | **FicheroCore's fast Swift tests**: code moved into the package is tested without the app host | 1.0a (row 12) |
| 4 | **Every step that runs a model gets its own specialised model, worked through systematically** | 0.2 (the ruling and questions 54 and 55), 4.7.1 (the list); `roadmap.yaml`, `phase-4`, `planned:` |
| 5 | **Release 1.0 does not matter; the work goes on steadily.** No step is tied to a release, and the plan quotes when the spec lines end, not a release date | the header, 9.3, 11.4; `roadmap.yaml`, the phases' `ends:` |
| 6 | **The knowledge graph has three layers**: ontological, source, and hermeneutic (an interpretation by a person or by an AI agent). Every language is handled generically, from the source model's language registry. Export is RDF and RDF-star with SPARQL, and a generic Wikibase export, FactGrid first. A statement from outside the library is cited. An AI's interpretation is shown and marked as one | 9.3 (its size is not known); 15.3. The knowledge-graph specs themselves are consolidated by the step `kg-review-land`, not here |
| 7 | **Two long-context Opus lanes**, one for the source model and one for statements, each step reviewed by Codex | 8 (the lane count), 9.3; `roadmap.yaml`, the phases `phase-1` and `knowledge` |
| 8 | **Releases are made on the iMac** with `release-all.sh`, on the owner's go | 1.0a, 2.1 (which still describe other release paths) |
| 9 | **Codex is a builder provider** | 8.1 |

### 0.4 The owner's directions of 2026-12-20

As they were given to the step that wrote this section, paraphrased, as 0.2's later paragraphs and 0.3 are. Each row
names the issues that carry it and the milestone of 9.3's table they are placed in; the same placements are 9.3's
"Placed 2026-12-20". The stress corpus (#8300), the usage harness (#8302) and text that is not on the page (#8305)
are the same day's and are in 0.2.

| # | The direction | Issues | Milestone in 9.3 |
|---|---|---|---|
| 1 | **Recipes build on the source model and speak to it; nothing is hardcoded.** A recipe's steps read the source's languages, scripts and signs from the source model: any language, any Glottolog languoid, any script, any sign list. Each writing tradition has a reading guide. "Look at the material" detects them, and a source may hold several languages | #8276 | 2 Source model, and 7 Recipes |
| 2 | **Every step is audited, and pages are split properly.** A step audit, and the page splitter | #8273, #8267 | 3 Runner |
| 3 | **The PDF refusal and the setup and Start bugs are fixed** | #8268, #8269, #8270 | 3 Runner |
| 4 | **A test and benchmark system that costs no tokens**, with 45 public ground-truth sets, measured engine profiling, and ground truth for under-served languages | #8272, #8275, #8277, #8263 | 0 Builder and quality, beside every phase |
| 5 | **Model choice, A/B testing and runtimes**, with provider batch APIs and Hugging Face Jobs: Fichero ranks a model and its place for each step from measurements, and the person need not choose | #8278 (`specs/ai/choosing-and-running-models.md`) | 8 Training; Phase 3, "Choose and compare" |
| 6 | **The Recipes window's Stages 1, 2, 3.1 and 5 are approved to build**, with the A/B and the Fine-tune and Distil screens | #7702 to #7717 | 7 Recipes, and 8 Training |
| 7 | **The entity taxonomy is built from `specs/kg/ontological-layer.md`** | #7929, #7973, #7936 | 5 Structured data and entity cards |
| 8 | **The statements Opus lane is resumed** (0.3, row 7) | none new | 6 Knowledge graph and languages |
| 9 | **PyMuPDF is removed, for licensing** | #4609 | 1 Foundations |
| 10 | **A disk sweep** | #8274 | 0 Builder and quality |

Directions given the same day that have their own specs and are placed by them: Fichero runs on CPU as well as GPU on
Hugging Face Jobs and clusters (#8292; `specs/source/recipes-run.md`, section 17, and
`specs/ui/models-and-compute-window.md`), in 3 Runner; and reading cards, the shipped default chain for each language
and script with its measured result (#8293; `specs/source/reading-cards.md`), in 7 Recipes.

### 0.5 Read any hand: the owner's direction and the evidence of 2026-12-21

Paraphrased, as 0.3 and 0.4 are (owner 2026-12-20 and 2026-12-21; #8302, #8316, #8317, #8318). It replaces "Phase 3,
measurement only" for `read-any-hand` in section 8 and widens item 5 of 4.7 ("beat Kraken").

**The direction.**

1. Fichero reads any hand in any language and script, as data and not code: one shared base, and an adapter for each
   script and hand.
2. The order: Latin first, private Jesuit material included and kept private; then under-resourced languages and
   scripts, Chinese in vertical lines among them.
3. The loop for one hand: candidates read the page's existing lines; their agreement is computed; the person checks
   the disputed lines; a checked line is ground truth, with its origin (an open or a closed model) recorded on the
   line; the candidates are scored; Kraken and an open vision-model adapter are fine-tuned; the step switches only if
   the student wins.
4. For testing, an unchecked reading by a closed model may be the reference where no ground truth exists. Such a score
   is labelled "against closed, unchecked", and the reading is never trained on until a person has checked it.
5. Testing happens inside Fichero: the CLI, MCP and the app's own AppleScript (open a node, take a screenshot) on
   scratch libraries. Every finding is an issue and a builder step with a test (the usage harness, #8302).
6. The screens come later: each item is built engine and CLI first, with its app half queued behind it.

**The evidence (2026-12-21; 387 ground-truth lines in 8 scripts; CER capped at 100 per cent).**

| What was measured | Result |
|---|---|
| Closed models | best everywhere measured: 12 to 23 per cent on Arabic, Ottoman, Persian, Latin and Hebrew |
| Open models, zero-shot | CHURRO-3B is the best open model on 6 of 8: Arabic 30, Ottoman 29, Persian 44, Hebrew 60, Old French 19.5, Malayalam 49 per cent. Nanonets-OCR2 is best on medieval Latin, 38. Syriac fails with every model. Qwen3-VL-32B, DeepSeek-OCR-2 and InternVL3.5 are not competitive. The 7 open models cost under $3 to run |
| Kraken | reads well when the lines are right: Hebrew 1.7 to 5.7 per cent on given lines against about 57 end to end. Line finding is Hebrew's bottleneck |
| Public leaderboards | none covers handwritten historical text (FineBooks is printed books). Fichero's comparison by script could fill that gap; publishing it is the owner's call |

**The work, each item with a target.** The quality rule applies to every item (reliability, efficiency, performance,
cost, memory, speed, accuracy). The targets are proposals from the figures above; an item with no baseline yet says so.

| Issue | What | Target |
|---|---|---|
| #8317 | The reader bake-off. Engine: the sample, the candidates, agreement, the check queue, scores written to cards. Teach: Kraken and a vision-model LoRA, held-out pages, switch with Undo. Screen: later | a student replaces a reader only when it is better on held-out pages by more than the noise band (1 point); the first adapters beat the best open zero-shot figure for their script (Arabic under 30, medieval Latin under 38 per cent); a bake-off of 7 open candidates on one hand costs under $5 |
| #8318 | The source model. Script, language, direction and line progression inherited and stored; the origin of each line (machine text is no longer `read_by` the owner; checked is its own state); one governing reading order; an audit command; lossless PAGE, ALTO, hOCR and TEI round trips; import of tagged names as entities | each probe finding is a test that passes: hOCR mojibake, ALTO word order reversed, the wrong PAGE alternative chosen, TEI marginal notes lost and `del` with `add` merged, confidence, direction, types, table cells, expansions and styles dropped, tagged names never becoming entities. The audit reports 0 lines without an origin |
| #8316 | Views. Direction per line, a wrong-script flag, the ground-truth pass shown first, a warning for uncovered lines; the view harness (a walk, screenshots and engine-side checks, nightly on the Air) | direction is right on every line of the 8-script set; the nightly walk opens every view with 0 engine-side check failures |
| #8290 | Remote reading uses the page's existing lines | Hebrew end to end falls from about 57 per cent to under 10 on the same pages |
| #8314 | Reading-path speed | no baseline yet: the first step measures pages a minute per reader, and the target is set from it |
| #8315 | Priority lanes | no baseline yet: the first step measures how long a hand run waits behind a batch run, and the target is set from it |

`roadmap.yaml` lists these under `phase-3` as `read_any_hand:`, with each issue's status.

---

## 1. The roadmap on one page

### 1.0a Builder speed comes first: the merge-queue track (owner, 2026-12-18)

The owner ruled on 2026-12-18 that builder speed is no longer work that runs "alongside": it goes first, because
every milestone below is remaining work divided by the landing rate, and the rate is held down by the builder, not by
the workers. Measured that morning: one train at a time carrying one step, about 1 in 2 trains red, a one-step train
taking 55 minutes of which about 50 were spent waiting for the iMac's build lock behind checks' Swift builds (#8107),
and the iMac starved by worker sessions and checks together. The way out is the one large repositories use (a merge
queue fed by checks that already ran everything, on many hosted machines), and GitHub's hosted runners, free for a
public repository, are far cheaper than more Macs.

The track, in order. Each item lands by itself and is watched for a train cycle before the next; any lane error,
refused slot configuration or loop tick over 60 seconds reverts it.

| # | What | How | State on 2026-12-18 |
|---|---|---|---|
| 1 | Trains split by area | `[train].by_area`: docs, app and other areas each have their own trains | switched on |
| 2 | Runner trouble never makes a red train | `[train].infra_is_not_red` | switched on |
| 3 | Bigger batches | `[train].size_min = 3`, `gather_min = 5` | switched on |
| 4 | The train keeps the build lock across its Swift rungs | #8107 | queued (`builder-stalls`) |
| 5 | Checks judge the tree the train will judge | #8091 | in flight (`builder-stalls`) |
| 6 | Guards on GitHub Actions | `[check].actions` guards, pushed only after a clean gitleaks scan | landed (0190aa6c0d, 105df00ddd) |
| 7 | The Python suites on GitHub, sharded | about 16,800 cases in about 40 parallel Linux jobs, under 10 minutes; `macos_only` and `requires_apple_intelligence` cases stay on the Macs | in flight (manager's agent) |
| 8 | A second train on GitHub's runners | `[train].hosted_track` report, then on, with a lean Python-only report path and the candidate pushed only after a clean gitleaks scan | next (manager's agent) |
| 9 | Flaky cases quarantined, never skipped | `[train].reds_list`, with `reds_never` for contract, security and migration cases | next |
| 10 | Overlapping (speculative) trains, stacked three deep (owner 2026-12-19; 0.3, row 1; it was `[train].overlap = 2`) | `[train].overlap` once 4 of an area's last 5 trains are green | after 9 |
| 11 | Whole tests back in the checks | once checks run on GitHub, `whole_tests` and `security_perf` move back to the step, so a train rarely goes red and carries 5 to 10 steps | after 7 |
| 12 | Fast Swift tests | FicheroCore (`code-organization.md`, #7513): code moved into the package is tested hostless with `swift test` in seconds, on the Macs and on GitHub's macOS runners (Xcode 27.2 is on the `xcode-27` image) | lane resumed |
| 13 | More hosted capacity | a larger GitHub plan (more concurrent jobs, more macOS runners) only when the free plan's concurrency is the measured limit | later |

The measure is landings per hour and the share of green trains, reported to the owner as the plan's velocity.

**Measured 2026-12-19 (9.3).** 30 landings a day on average; 21 in 6 hours on the night of 2026-12-19; the target is
3.6 an hour, 86 a day. The median train took 8 minutes, and 45 to 95 per cent of trains were green on the days since
2026-12-14. "About 1 in 2 trains red" and the 55-minute train above are the morning of 2026-12-18 and no longer
describe it. The table's last column is the state on 2026-12-18: 9 of the 13 items had not landed when the review
counted on 2026-12-19, and rows 4, 5 and 7 may have landed since (not checked by this step).

**Releases (owner 2026-12-19; 0.3, row 8).** A release is made on the iMac with `release-all.sh`, on the owner's go.
Where this section and 2.1 describe a release through Xcode Cloud or TestFlight without it, that ruling holds.

### 1.0 The milestones in order (2026-12-01)

Historical: the order is `specs/build-order.md`'s, which names each milestone's specs on its line. This section is the
five milestones as they stood on 2026-12-01, kept for what each one waits on. Its counts are of 2026-12-01; the
remaining lines of each milestone as counted on 2026-12-19 are 9.3's table. Where it calls
`kg-entities-and-statements` planned: the spec exists (`kg/kg-entities-and-statements.md`), and the milestone is
not on GitHub.

A milestone is finished when every line of its specs is `[OK]` with a test, each spec is APPROVED, and its GitHub
milestone is closed; only then does the next one get lanes. Counts are of `[OK]` and of `[GAP]`, `[PARTIAL]` or
`[BROKEN]` tags in each spec on 2026-12-01 (legend lines included, so they are close, not exact). "Steps" counts the
`Step` headings of the spec's build order. "Next" is the first step in that order: no spec marks its built steps in a
way that can be counted, so what is done is read from the `[OK]` count.

Changed by the owner ruling 2026-12-08: milestone 2, the runner (`recipes-run` and `activity`, tier 2 of `build-order.md`), gets
its lanes from that day, beside milestone 1 and the engine milestones of tier 1, not after them, so Alpha 1 (20
December: Find Regions, Find Lines and Read on 200 pages) can be met. Tier 1 keeps its lanes; `source-model` stays in
tier 1 and does not hold Alpha 1. Milestones 3 to 5 still wait.

**1. The source model.** GitHub milestone `source-model`. Waits on source-audit-1, which gives the specs below without
a build order one, folds `segment-representations.md` into `segments-and-geometry.md`, `line-editor.md` into
`editable-reader.md`, and `segment-editor-crud.md` into `segment-editor.md`.

| Spec | Status | Steps | OK / not | Next |
|---|---|---|---|---|
| `source/source-model.md` | APPROVED | 2 (and 9 ranked slices) | 12 / 28 | Step 1.2, one line pass (Step 1.1, one store and the anchor, is built) |
| `source/segment-metadata.md` | DRAFT | 10 | 2 / 40 | Step 1.1, the segment answer carries every kept field |
| `source/segment-actions.md` | DRAFT | 6 | 0 / 9 | Step 1.1, run a step on the selected segments (#6069) |
| `source/ground-truth.md` | DRAFT | 3 | 4 / 12 | Step 1.1, ground truth on a reading and a region (#4947) |
| `source/segments-and-geometry.md` | APPROVED | none | 64 / 64 | a build order (source-audit-1) |
| `source/readings-and-apparatus.md` | APPROVED | none | 28 / 47 | a build order (source-audit-1) |
| `source/languages-scripts-signs.md` | DRAFT | none | 11 / 26 | a build order (source-audit-1) |
| `source/formats-and-training.md` | DRAFT | none | 21 / 46 | a build order (source-audit-1) |
| `ui/layers-on-the-source.md` | DRAFT | none | 11 / 40 | a build order |

The engine milestones this one stands on come first, approved in intent on 2026-12-01 (0.1, question 31): the observable
data layer, the transport, the audited action layer, startup, the importer, and undo and trash (`build-order.md`, tier 1).
Within `source-model`, #5906 is first (question 34).

**2. The runner: recipe runner, workflow runner, Activity.** GitHub milestones `recipes-run` and `activity`. The
workflow runner's failure and resume lines are in `runner-reliability.md`, its rows in `activity-pane.md`. Waits on
runner-audit-1, which has no commits yet; the runner work in flight is on `lane-runner-reliability` (#6354, #7187).

| Spec | Status | Steps | OK / not | Next |
|---|---|---|---|---|
| `compute/runner-reliability.md` | DRAFT | 16 (Stages 1 to 5) | 26 / 40 | Step 1.1, the pause-or-fail and retry columns (#6675) |
| `source/recipes-run.md` | APPROVED | 22 | 56 / 35 | Step 1.1, dead claims requeue and release their lanes (#6203, #6213) |
| `ui/activity-pane.md` | DRAFT | 89 | 150 / 235 | Step 1.1, the pane kind, the sidebar mode re-homed (#6441) |

**3. Segments.** No GitHub milestone yet: the segment issues sit on `source-model`, and `roadmap.yaml` plans
`segments-and-geometry`, `segment-editor` and `segment-representations` (the names the specs give). Until the issues
move, the loop's first milestone with open issues is `source-model` and it takes segment issues before the runner's;
moving them is the first triage step this order needs.

| Spec | Status | Steps | OK / not | Next |
|---|---|---|---|---|
| `source/segment-editor.md` | APPROVED | none | 15 / 103 | one build order with the CRUD spec folded in (source-audit-1: 87 steps) |
| `source/segment-editor-crud.md` | DRAFT | 40 | 0 / 120 | Step 1.1, N marquees, one audit row, one undo (#6412, #6419) |
| `ui/segment-editor.md` | DRAFT | 23 | 30 / 61 | Step 1.1, merge joins geometry and readings |
| `source/segment-representations.md` | DRAFT | none | 3 / 17 | folded into `segments-and-geometry.md` (source-audit-1) |
| `source/line-editor.md` | DRAFT | none | 0 / 8 | folded into `editable-reader.md` (source-audit-1) |
| `source/editable-reader.md` | DRAFT | none | 3 / 6 | a build order (source-audit-1) |

**4. Structured data and entity cards on the attributes system.** No GitHub milestone yet; `roadmap.yaml` plans
`structured-data`, `attributes-and-prototypes` and `kg-entities-and-statements`. The order of the work is the 20 ranked
steps of `reviews/2026-11-30-things.md`, section 4.

| Spec | Status | Steps | OK / not | Next |
|---|---|---|---|---|
| `source/structured-data.md` | DRAFT | 29 (Stages 1 to 6) | 4 / 61 | Step 1.1, a model cuts a run of pages into entries |
| `source/attributes-and-prototypes.md` | PROPOSED | 12 | 16 / 21 | Step 1.1, declarations gain order, labels, inherits, source and levels |
| `kg/kg-entities-and-statements.md` | DRAFT | 37 | 5 / 80 | Step 0.1, the review's map confirmed against the code (#6283) |
| `ui/catalogue-table.md` | PROPOSED | 4 | 1 / 13 | Step 1.1, folders as rows with the effective prototype's columns |
| `source/cataloguing.md` | DRAFT | none | 15 / 13 | a build order (source-audit-1 gives it 10 steps) |

**5. The rest**, in this order: reading (read any hand, the readers, ground truth scored on marked pages), recipes
(the Recipe Designer and the words recipe › step › tool), then the milestones of `build-order.md` from
`image-enhancement` down, and the phases 2 to 5 below for the 1.0 dates.

**Alongside.** `Builder` (now first: 1.0a; `reviews/2026-11-30-builder-speed.md`) and `one-path` (`architecture/one-path.md`, DRAFT
awaiting the owner, 69 steps in Stages 1 to 5, 2 / 87; next: Step 1.1, the unused log set-up and unreached engine
modules). The builder's checks (0.1, question 51): slow tests nightly, a fast tier per step, GitHub Actions and
Xcode Cloud taking checks within the `[ci]` caps, and runners run flat out, limited by swap.

**Done and next, 2026-12-01.** Done: the order is in the three plans; structured data's and the card's earlier
behaviours each have a step (#5636, #5365); one-path and the things review are written. Next: land source-audit-1
and spec-approval-1 and recount milestone 1 and 3; write runner-audit-1; move the segment issues off `source-model`;
then the lanes for milestone 1 only.

The phases below are the 2026-11-28 plan's time boxes. Phase 1 holds milestones 1 to 3; milestone 4 is the phase
`things` in `roadmap.yaml`; phases 2 to 5 are the rest.

### 1.1 The ladder and the phases (2026-11-28)

The ladder is current. The table of phases is historical for its dates, exits and documents: `specs/roadmap.yaml` holds
them now.

The ladder is the app's own channels (`harness/release-channels-and-feature-tiers.md`, #5299, answered 2026-10-04):
**Dev → Alpha → Beta → Release**. An area climbs a rung when it passes that rung's test:

| Rung | An area is here when | Who sees it |
|---|---|---|
| Dev | it exists; anything goes | the owner and developers |
| Alpha | every behaviour in its 1.0 scope is built and the owner has done its end-to-end test once | anyone who picks Alpha; badged "Alpha" |
| Beta | its spec lines in scope are `[OK]` with tests, no open P0/P1, its manual chapter is drafted, two weeks in Alpha without a data-loss bug | public beta testers; badged "Beta" |
| Release | two weeks in Beta with no new P1, its manual chapter and one video are published | everyone |

| Milestone | Dates (proposed) | Theme | Exit: "you can … end to end" | Climbs | Document and show |
|---|---|---|---|---|---|
| **Step 0** | Sat 28 – Mon 30 Nov | Stop, decide, cut | The owner has answered section 13; the builder runs 6 lanes on one phase; the backlog triage has started | nothing | nothing |
| **Phase 1 — Solid ground** → **Alpha 1** | 1 – 20 Dec (3 weeks) | Segments, runner, Activity; channels switched back on; triage finished | Open a folder of page photos, run Find Regions → Find Lines → Read on 200 pages, quit and relaunch mid-run and it resumes; watch Run → Step → File → Tool in Activity with no wrong spinner; fix lines in the segment editor and the edited lines re-read. Pick "Alpha" in Settings and get the Alpha build | Segment editor, runner, Activity: Dev → Alpha. Library, Reader, Import stay Release | Manual: "Your first project", "Correcting a page". Film: a 3-minute import-to-reading screen recording (private, for testers) |
| **Phase 2 — One vocabulary, one loop** → **Beta 1** (first public beta) | 21 Dec – 24 Jan (5 weeks, holiday slack) | Recipe › Step › Tool on every screen; Recipes window; Models & Cluster window finished; launch speed; the macOS 15 floor; sharing's lane starts | Open the Recipes window, see this project's recipe as Steps, open a Step and see its Tool, change the Tool's model, run that one Step on a selection, see it in Activity under the same names. No screen says "workflow" or "chain" | Segment editor, runner, Activity: Alpha → Beta. Recipes window, Models & Cluster window: Dev → Alpha | Manual: "Recipes, steps and tools", "Activity". Article: "What Fichero is" for the site. Video: the core loop, public |
| **Phase 3 — Choose and compare** → **Beta 2** | 25 Jan – 28 Feb (5 weeks) | Set Up (the recipe designer), Compare on your pages, the model finder searching online for every model-running step | On a new project, Set Up proposes a recipe with a reason for each model; "Compare on your pages" runs two readers on five of your pages and shows CER where you have corrected lines and says "agreement, not accuracy" where you have not; Use This changes the step; the finder lists only models this Mac can run, for any step that runs a model, with a measured score or "unmeasured"; a library shared from one Mac opens on a second | Set Up, Compare, Models & Cluster, Recipes window: Alpha → Beta. Training (this Mac, Hugging Face Jobs), sharing two Macs: Dev → Alpha | Manual: "Setting up a project", "Choosing a model". Video: Compare |
| **Phase 4 — Teach** → **Beta 3** (feature freeze) | 1 Mar – 18 Apr (7 weeks) | Training for the trainers 1.0 names (YOLO regions, Kraken readers, spaCy names, MLX vision readers), on this Mac, on Hugging Face Jobs and on a cluster, measured; sharing two Macs to Beta; the Research window started; search and export made exact; the shell polished | Correct 100 lines, click Teach on Read, a Kraken reader trains on this Mac, comes back as a card with held-out CER beside the reader it replaces, Use This swaps it and Undo swaps it back; the same training sent to Hugging Face Jobs, or to a cluster, lands as the same card; two Macs share a library; search finds what it says; an export re-imports unchanged | Training (this Mac, Hugging Face Jobs), sharing two Macs, Search, Export: → Beta. Training on a cluster: Dev → Alpha. Set Up, Models, Recipes: Beta holds | Manual: "Teaching a reader", "Finding", "Exporting". Article: local models for archives. Video: Teach |
| **Phase 5 — A whole app** → **1.0 RC**, then **1.0** | 19 Apr – 16 May (4 weeks); 1.0 on or about 23 May | Release channel is a whole app (`channel.release-is-a-whole-app`); the Research window to Alpha; soak; zero open issues in 1.0 milestones; the manual and the site | On a clean Mac running macOS 15, download from the site on the Release channel, and do Phases 1 to 4's exits with nothing badged, nothing empty, no Dev surface visible; on the Alpha channel, open the Research window and search a library online | Everything in the Release scope: Beta → Release. Teaching and sharing stay Beta, badged. Research window: Dev → Alpha | The Typst book 1.0, the MkDocs manual, the features-and-channels page, a launch article and a 5-minute film |
| **After 1.0** | from June | Knowledge graph, people and concepts, canvas organise, iPhone and iPad, IIIF, recipe steps at scale on a cluster, App Store, stroke boxes | each gets its own Beta | stay Dev/Alpha/Beta | as each graduates |

**What 1.0 is.** For a historian or archivist with an Apple-silicon Mac and a folder of page photographs or PDFs, mostly
handwritten. Five workflows polished end to end: (1) bring material in and organise it; (2) set up and run a recipe
that finds regions and lines and reads them, locally first, cloud only with permission and a cap; (3) correct the
reading on the page, by segment; (4) watch, stop and resume the work; (5) find text and export it in open formats.
Three more are in the 1.0 build below Release (questions 8, 25, 27 and 28): (6) teach a model from your corrections,
on this Mac or on Hugging Face Jobs, **badged Beta**, and on a cluster, **badged Alpha** (the tiers are proposed
here and set in `features.yaml`); (7) share a library between two Macs, **badged Beta**; (8) the Research window,
**badged Alpha**. The Mac floor is macOS 15 and the iOS floor is 26.

**Explicitly not in 1.0** (kept, hidden from Release, badged elsewhere): the knowledge graph and its paragraph, people
and lives, concepts and terms, reconstruct-the-record, the research pilot's operations beyond the Research window,
canvas organise, iPhone and iPad (TestFlight beta only), IIIF, recipe steps at scale on a cluster, the App Store
build, stroke boxes (characters are Alpha), audio and video tools, agents and automation, an Intel standalone
build, a public roadmap on the site, and the builder as a product.

**What is parked now to make the dates** is section 8.

---

## 2. Feature areas by channel, phase by phase

Today everything ships as one Dev build and `features.yaml` is stale: it has 56 features (7 release, 11 beta, 23 alpha,
15 dev), the 2026-10-04 ruling to move workflows, providers, activity and batches to Release was never applied
(`features.yaml`: Workflows, Activity, Providers are still `beta`), and the areas the owner cares about now have no row
at all: there is no entry for the segment editor, Recipes, the Models & Cluster window, Training, Set Up's Compare
(only `Wide Set Up`, `dev`), canvas organise or sharing.

Proposed tier of each area at the end of each phase (D Dev, A Alpha, B Beta, R Release; **bold** = climbs that phase):

| Area | Today (real) | Alpha 1 (20 Dec) | Beta 1 (24 Jan) | Beta 2 (28 Feb) | Beta 3 (18 Apr) | 1.0 (May) |
|---|---|---|---|---|---|---|
| Library, Reader, Import | R (listed) | R | R | R | R | R |
| Source pane and segment editor (regions, lines) | D | **A** | **B** | B | B | **R** |
| Recipe runner (run, stop, resume, one step on a selection) | D | **A** | **B** | B | B | **R** |
| Activity (pane, window, the run tree) | B (listed), D (real) | **A** | **B** | B | B | **R** |
| Image enhancement / prepare | D | D | **A** | **B** | B | **R** |
| Recipes window (Recipe › Step › Tool, the canvas) | not built | D | **A** | **B** | B | **R** |
| Models & Cluster window, the finder (online search for every model-running step) | D | D | **A** | **B** | B | **R** |
| Set Up (recipe designer), Compare on your pages | D (`wideSetUp`) | D | **A** | **B** | B | **R** |
| Cloud permission and caps | D | **A** | **B** | B | B | **R** |
| Training on this Mac: YOLO regions, Kraken readers, spaCy names, MLX vision readers | D (no window) | D | D | **A** | **B** | B (badged) |
| Training on this Mac, every other step that runs a model (owner 2026-12-18, 0.2; the steps are 3.6's table). In 4.7.1's order (owner 2026-12-19, 0.2), entities and statements leading; each step climbs by itself once it has a measure, a teacher and a student. No tier is tied to a release (question 54, answered 2026-12-19); the tiers shown are the recommendation the answer replaced | D (no trainer; 15 steps) | D | D | D | **A** (entities, modernization) | A or B, step by step (badged) |
| Training on Hugging Face Jobs (proposed tier) | D | D | D | **A** | **B** | B (badged) |
| Training on a cluster (proposed tier) | D | D | D | D | **A** | A (badged) |
| Search (keyword, semantic) | R (listed) | R | R | R | **polish** | R |
| Export and round trip | D | D | D | **A** | **B** | **R** |
| Panes, sidebar, menus (the shell) | mixed | A | **B** | B | B | **R** |
| Find Words (word boxes) | not a step | D | **A** | A | **B** | B |
| Character boxes | action only | D | D | D | A | A |
| Stroke boxes | spec only | — | — | — | — | — |
| Knowledge graph, paragraph, tables | B (listed) | A | A | A | B | B |
| Sharing two Macs | D | D | D | **A** | **B** | B (badged) |
| iPhone / iPad | D (TestFlight) | D | D | A (TestFlight) | A | B (TestFlight) |
| Research window | D | D | D | D | D | **A** (badged) |
| Canvas organise, people, concepts, IIIF | D | D | D | D | D | A |
| MCP server, CLI | A | A | A | A | B | B |

### 2.1 What turning channels back on needs (checked against the code)

| Piece | Built? | Evidence | Needs |
|---|---|---|---|
| Tier per feature, generated to Swift, Python and a docs page | **Built** | `features.yaml`; `scripts/gen_feature_tiers.py`; `scripts/check_features_freshness.py`; `docs/reference_manual/features.md`; `fichero-server/src/fichero_server/api/feature_tiers_generated.py` | new rows for the missing areas; the 2026-10-04 moves applied |
| App hides a feature below the build's tier | **Built** | `FeatureManager+Accessors.swift:96` (rule), `:38-87` (tier from `Info.plist`, fail closed to release) | read the chosen channel, not only the baked tier |
| Engine hides routes below the tier (404 `feature_tier_gated`) | **Built** | `api/main.py:3079-3142` | nothing for routes; **steps and tools have no tier** (2.2) |
| What goes out when (questions 10, 11 and "site") | **Not built** | `release-all.sh` posts the dev image only | nightlies to Dev; an Alpha about weekly; a Beta when an Alpha is ready and tested; the site's download stays the Dev build until channels are switched on, then follows the channel: Alpha until Beta 1, Beta until 1.0, then Release |
| A channel choice in Settings | **Not built** | `channel.the-choice-is-in-settings` [MISSING]; no "channel" in `GeneralSettingsView.swift` | the popup, persistence, Relaunch Now; the General tab moved to Release (it is `beta`) |
| One binary, tier chosen at run time | **Not built** | `channel.one-shipping-binary`, `.features-follow-the-channel` [MISSING]; five build configurations still bake the tier (`scripts/tier_build_map.sh`) | resolve tier = stored channel, default from `Info.plist` |
| Sparkle: four channels on one feed | **Half** | `SparkleUpdater.swift:33`: only `dev` or nothing; `scripts/appcast_upsert.py` writes public and dev items | `allowedChannels` = the chosen channel and every more stable one; appcast items tagged alpha/beta/dev |
| The lane publishes to a channel; promote without rebuilding | **Not built** | `channel.the-lane-publishes-to-a-channel`, `.promotion-is-one-command` [MISSING]; `release-all.sh:203-208` has `--public`, `--tier` | `--channel <c>` and `promote <build> <channel>` |
| TestFlight groups per channel | **Not built** | TestFlight archives the dev tier only (`release-all.sh:19`); `tier_build_map.sh` names an `App Store` scheme the spec says points at a missing target | two groups (internal = Dev, external = Beta); iOS tier baked at archive (ruled) |
| A Release build that is a whole app | **Not built** | `channel.release-is-a-whole-app` [MISSING]; the spec records that a Release build cannot transcribe a page | the tier moves above, then a UI test that runs the core loop at `release` |

This is about 28 `[MISSING]` lines; at 3 to 5 lines a step it is 7 to 9 landings, two lanes for one week, in Phase 1.

### 2.2 Tiers for recipe steps and tools (not built; answered yes, question 13)

The lines are in the channels spec as `channel.steps.*` and `channel.tools.*`.

Today neither registry carries a tier. `recipes/jobs.py:32-49` (`Job`) has `since` and `needs_a_model` and nothing
about readiness; `workflows/types.py:696` (`ToolDef`) has `category`; tools are gated only in groups by
`features.yaml` rows such as "Workflow tools audio", read in Swift (`FeatureManager+Accessors.swift:156-170`), so the
engine and the MCP list every tool whatever the channel.

Proposed, one rule in one place:
- `Job` gains `tier` (required at registration, refused when missing, exactly as `needs_a_model` is at
  `jobs.py:66-71`); `ToolDef` gains `tier`. Both are filled from `features.yaml` (new `steps:` and `tools:` sections)
  so the site and the manual list them from the same file.
- `all_jobs()` and the tool registry's reads take the running tier and leave out what is below it. That one filter
  covers Set Up, the Recipes window, the run sheets, the Run Step menus and the MCP's tool list.
- On Alpha and Dev a hidden-elsewhere step or tool is shown with its badge.
- `check_recipe` (`recipes/recipe.py:109`) never deletes or rewrites. For a step whose job is below the channel it
  adds one sentence, in the style it already uses for an unknown job (`jobs.py:207`): "step 4 (Find Words) is an
  Alpha step; this copy is on Beta. Choose Alpha in Settings › General, or remove the step." Start skips that step
  with the reason on its row (the existing "has no model" skip), and `unmet_inputs` then names any later step that
  needed its output. Results a hidden step already made stay visible.
- A **model** is graded too, by measurement rather than tier: "measured on your pages", "measured by its maker",
  "unmeasured". Release proposes only the first two as a default.

First tiers: `find-regions`, `find-lines`, `read-a-line`, `read-a-page`, `correct`, `put-in-order`, `leave-out`,
`prepare-the-image`, `export` Beta-bound; Find Words Alpha; `find-signs`, `identify-signs`, `trace-a-drawing`,
`transcribe-speech`, `find-a-tables-cells`, `refine-shapes`, character and stroke cuts Dev.

### 2.3 The channel UX in the app

In the spec: the popup in Settings › General › Software Update with one line saying what the channel is; the choice
kept per user; applies at next launch with Relaunch Now; the pane visible on every channel; an empty surface names
the channel; a client hides what its host does not serve; per-feature switches stay internal.

These six were missing from the spec; they are in it now as `channel.ux.*`:
1. **About** shows the channel and build beside the version ("2026.12.20 (812) — Beta"), and links to the popup.
2. **Badges.** A feature below Release, shown because the person chose a wider channel, carries a small "Alpha" or
   "Beta" capsule: on its window title, its sidebar section, its Settings tab, its menu item, and on a step or tool
   row in a recipe. One shared view, one accessibility id.
3. **What you get.** Under the popup, "What's in this channel…" opens the generated list (2.4) filtered to the
   chosen channel, so a person sees what switching will add before they switch.
4. **Opting in.** First choice of Alpha or Dev shows one alert: what may break, that a library is never opened by
   an older build, and that moving back waits for the stabler channel to catch up (`channel.no-downgrade`, [OK]).
5. **The owner's and developers' view.** A Debug menu item "Feature Tiers…" (Dev channel only): the full table, the
   tier, the internal switch, the engine's answer for the route, and a per-launch override for testing "as Release".
6. **A hidden feature reached by a link** (a saved pane, a recipe step, an MCP call) says which channel has it, never
   a blank pane or a raw 404.

### 2.4 The same list on the site and in the manual

One source already exists: `features.yaml` → `gen_feature_tiers.py` → Swift map, Python map and
`docs/reference_manual/features.md` (in the MkDocs nav as "Feature Matrix"). Extend it rather than add a second file:
- Add public fields to each row: `public_name`, `summary` (one sentence a researcher reads), `manual` (the chapter),
  `since`, and `steps:` / `tools:` rows (2.2). Internal fields (flags, route prefixes, notes) stay out of public
  output.
- The generator also writes `features.public.json`: each feature with its status in each channel ("in Release",
  "in Beta", "in Alpha", "in development"). The site's page (tubb.ca/apps/fichero, an Eleventy build deployed with
  the Netlify CLI) reads that file; the MkDocs manual includes the same table; the Tinderbox master gets it as one
  generated note, and each chapter head carries its feature's badge.
- There is no public roadmap (question 30): `roadmap.yaml` stays in the repository and has no `public:` block. The
  site and the manual show the feature list by channel, never phases or dates.
- A guard (`check_docs_publication` already exists) refuses archive names, box ids, places and personal paths in any
  generated public file (owner ruling 2026-11-13). One deleted experiment's docstring named private research
  material; none of it is in these outputs.

---

## 3. The vocabulary

### 3.1 What the code has today

| Thing in the code | Where | What it is |
|---|---|---|
| Recipe | `recipes/recipe.py`, `recipe.yaml` (`steps`, `overrides`) | the plan for a project |
| Job | `recipes/jobs.py:32` (`Job`: `takes`, `gives`, `layer`, `compare`, `needs_a_model`) | the **kind** of step: what is asked, what goes in and comes out, how two runs of it are compared. "A job is not a tool" (`jobs.py:12`) |
| Step | a recipe's `steps[]` entry naming a job, with model, place, prompt | one job in one recipe |
| Stage, Card | `recipes/stages.py:40`, `runner.py:317` | Set Up's page that groups steps; the runner's unit. The engine uses "step" for three different things (a stage's job ids, a step run, a tree row) |
| Workflow | `workflows/`, 60 shipped presets; `WORKFLOW_FOR_JOB` (`recipes/start.py:27-43`) | a saved graph of tool nodes. Each job maps to **one** workflow, with alternates chosen by the model: `read-a-line` → `transcribe_kraken`, or `read_lines_kraken_vision` when the pick is a vision model (`start.py:58`), or Apple Vision lines (`start.py:60`) |
| Node | `NodeDef` (`workflows/types.py`), the canvas in `fichero/fichero/Views/Workflow/Canvas/` | one box on the canvas holding a tool and its settings |
| Tool | `workflows/registry.py` (`_TOOLS`, `_TOOL_DEFS`, about 135 defs, 114 files in `workflows/tools/`) | one capability with ports, a config schema and whether it uses a model |
| Sub-workflow | `workflows/subworkflow.py` | a workflow used as one node of another, with a typed contract |
| Chain | `Views/Workflow/Library/WorkflowChainListView.swift`, `ChainEditorView.swift`, `/api/chains`, the workflow bar's `stagedWorkflowChain` | several workflows run in order over a selection: a recipe by another name |
| Action | `fichero_server/actions`, `docs/contributor_manual/action-registry.md` | the audited, undoable change. Taken |
| Candidate, pick | `source/recipe-designer.md` "The words" | a model and the place it runs that a step could use; the one it does |

### 3.2 The question the owner asked

The draft spec (`ui/windows-models-recipes-training.md`, "The words") and the 2026-11-28 ruling say: Recipe › Step ›
Tool, "a Step runs one or more Tools wired together; that wiring is today's workflow; a Tool is today's node". That
leaves the owner's example without a word. "Read the lines" is the step. Kraken can do it. A graph of a Fable model
and a Google model can do it. Under the draft, the first is one tool and the second is "the step's wiring", so the
two things a person chooses between, compares and trains against each other have different names, and the wiring
has none.

### 3.3 Recommended: a Tool can be made of Tools

**Answered 2026-11-28 (questions 1 to 4).** On screen: **Recipe › Step › Tool**. A Step is the graph of Tools,
today's workflow, edited on the canvas, with the Tools in the editor sidebar's palette. Each Tool has its own
instructions (prompt, settings) and takes typed inputs (a segment, line, word, page, flow or document) joined on the
canvas. A Tool made of other tools is still called "Tool", with "made of 3 tools" as secondary text; "compound tool"
is not said on screen. The bar's unsaved sequence is "Run steps…", and saving it makes a Recipe. "Stage" is
dropped: Set Up's pages are pages of steps. "Workflow", "chain" and "node" leave the screen; "Action" stays the
engine's undoable edit. So the owner kept the draft's sentence for a Step (alternative B's "a Step runs Tools wired
together") and took this section's "a Tool can be made of Tools" with it. The text below is the recommendation as
it was written; where it says a Step uses exactly one Tool, the answer says the Step is the graph.

- **Recipe** — the plan: Steps in order.
- **Step** — what is asked for, in the researcher's words: "Read the lines". It says what it takes and gives, and
  how its result is measured. A Step **uses one Tool**.
- **Tool** — what does it. A Tool is either
  - a **basic tool**: one capability with its settings (the Kraken line reader, the YOLO region finder, one model
    call with a prompt), or
  - a **compound tool**: tools wired together and saved under one name, with the same inputs and outputs as a
    basic tool (Kraken finds the lines, a vision model reads each, a second model checks it).
  The canvas is where a compound tool is built. The boxes on it are tools. "Node" stays a word in the canvas's code.
- **Model** — the weights a tool runs, and the **place** it runs. A tool that needs a model has a model slot.

So the answer to "is a tool a node or a whole graph?" is: both, because a graph of tools is a tool. That is how every
comparable system that has the problem solves it (3.5), it is already in the engine (`subworkflow.py`), and it makes
the three things the owner wants fall out without another word:
- **Choosing.** A Step's candidates are Tools. "Kraken", "YOLO" and "Fable then Google" are three tools for one step.
- **Comparing.** Compare on your pages compares tools on a step, by that step's measure.
- **Training.** See 3.6.

"Workflow" leaves the screen: a workflow a step uses is a compound tool; a workflow a person runs by itself is a
Recipe of one Step. "Chain" leaves the screen: a chain is a Recipe (an unsaved one in the bar is "Run steps…").
"Action" keeps its one meaning. Nothing in the code is renamed; `recipes/`, `workflows/`, `actions/` keep their names.

### 3.4 Alternatives

- **B. The draft as written** (Step = the wiring of Tools; Tool = node). Fewest changes to the draft specs. Cost:
  no name for the thing compared and trained; "a step's wiring" has to be said every time; a step and its wiring
  become one thing, so two ways of doing one step look like two steps.
- **C. Four levels: Recipe › Step › Method › Tool** (Method = the wiring; Tool = node). Clear and not recursive.
  Cost: a fourth word on every screen, and the owner already uses "method" for what a whole recipe is ("each recipe
  is its own method", 2026-10-03).

### 3.5 What others call these levels

| System | The plan | A unit of it | A unit made of units | The thing that runs | Notes |
|---|---|---|---|---|---|
| ComfyUI | workflow | node | group node / subgraph | model (checkpoint, LoRA) loaded by a node | a subgraph is used as a node |
| Node-RED | flow | node | subflow | — | a subflow appears in the palette as a node |
| n8n | workflow | node | sub-workflow (Execute Workflow node) | credential / model on the node | |
| Apple Shortcuts | shortcut | action | "Run Shortcut" action | app intent | "action" is Apple's word for the unit; it is why Fichero should not reuse it |
| Airflow | DAG | task (an instance of an operator) | TaskGroup / sub-DAG | operator | operator : task = Fichero's job : step |
| Nextflow | workflow | process | subworkflow | container / tool in the process | pipeline › subworkflow › process (module) |
| Transkribus | (none; a job per action) | job | — | model (layout, text recognition, "Super models") | the person picks a model per task; trains models; measures CER |
| eScriptorium | (none; per-document tasks) | task (segment, transcribe, align, train) | — | model (segmentation, recognition) | |
| Kraken | a chained command line (`binarize segment ocr`) | subcommand | — | model (`.mlmodel`) | |
| **Fichero (recommended)** | **Recipe** | **Step** | **compound Tool** | **Tool**, running a **Model** at a **place** | |

The archive tools (Transkribus, eScriptorium, Kraken) have no word above "task" and none for a composite; their unit
of choice and training is the model. The automation tools all let a group of units be used as one unit. Fichero needs
both, which is why the recommended model has Step (the task), Tool (the unit, which may be a group) and Model.

### 3.6 Where a trained model plugs in

Three statements, each true in the code today:
1. **The measure belongs to the Step.** Each job declares how two runs of it are compared (`jobs.py:37`, the `compare`
   field: CER/WER for readings, precision and recall for shapes and lists) and the engine scores against held-out
   corrected pages (`training/evaluation.py`, `workflows/transcription_accuracy.py:327`).
2. **The weights belong to a Model, and a Model sits in a basic Tool's slot.** A trained reader lands as a model card
   in the project (`training/landing.py`, `project_models.py`), never the default until chosen.
3. **A Step picks its Tool and Model**, per project or per folder: `recipe.overrides[]` =
   `{step, scope, folder_id, model, card, runs_on, cer, policy, because, …}` (`recipes/bakeoff.py`, `use_this`).

So, as the owner ruled on 2026-12-18 (paraphrased; the screen side is `specs/ui/recipes-window.md`, section D):
**fine-tuning** and **distilling** are two actions with two sources of data, never one "train".

- **Fine-tune** trains the step's model on the person's corrections, the ground truth, and on nothing else. It
  changes the model in a basic tool.
- **Distil** needs no corrections to start. A teacher, a more powerful model, does the step on many pages, and a
  small local model, the student, learns from the teacher's output (the owner's example: from Gemini to Kraken). The
  corrections, where they exist, are the held-out test that scores the student against the teacher. It produces a
  basic tool with a new local model.
- **A teacher is any model or step that does the job well**, not only the step's current tool: a cloud model (Gemini,
  Claude), another step (the Paleographer, the Modernizer, the Translator, the Entities step), a compound tool, or a
  chain of steps. Several teachers may teach one student; the training set is then the lines where the teachers
  agree, or the best teacher for each line by its score on the corrections, and the person is told which.
- **After either** come the same score, the same gate (`training/gate.py`: better, too close, worse, not measured,
  against a noise band), run at the step, and the same Use This with Undo.

A compound tool is therefore trainable as a whole, by replacing it. Its inner tools are trainable only where the inner
tool does a registered job (a "read a line" tool inside a compound tool is still measured as read-a-line). The
per-step registry that already exists, `DISTIL` in `jobs.py:163`, is the right home. Today it has a student for only
two steps, and one `teacher` field that holds both sources ("the lines a person corrected, else the readings of the
reader the project uses"); the ruling splits that field into the corrections Fine-tune trains on and a list of
teachers for Distil. That split is not built.

**Every step, as the owner directed on 2026-12-18 (0.2, direction 1).** The table has a row for each of the 22 entries
of `DISTIL`: the 21 jobs that declare `needs_a_model=True` in `recipes/jobs.py` and Find Where Readers Disagree. Read
from the code on 2026-12-18, not run. How to read the columns:

- **Measure** is "today → needed". "Declared" means the job's `compare` field names the measure and no code computes
  it; "computed" names the code that does. Character error rate is computed (`training/evaluation.py`,
  `training/one_trainer.py`); region overlap is computed by the YOLO trainer (`training/yolo_local.py`, mAP50);
  precision and recall for lists and for shapes other than regions are declared only (#5545).
- **Fine-tune** is the person's corrections of that step's output, and nothing else.
- **Teachers** may be several (the ruling above). A teacher named here is a candidate; none is wired except Read a
  Line's.
- **Student** is a candidate, proposed here and not chosen: no run has compared the candidates for any step but
  Read a Line and Find Regions.
- **Place**: this Mac, or Hugging Face Jobs. The cluster is a third place for whatever `one_trainer.py` can run
  (`training/start_sheet.py`, `PLACES`); it has no training path today (4.7).
- **`DISTIL`**: "has it" means a student and a trainer are named there; otherwise its `why` is quoted in short.

| Step (job) | Measure: today → needed | Fine-tune: the corrections | Distil: teachers | Candidate student | Place | `DISTIL` |
|---|---|---|---|---|---|---|
| Find the Script (`find-the-script`) | none ("side by side") → accuracy on pages whose script a person set | the scripts a person set | a cloud vision model | a small MLX vision classifier | this Mac | no: not built |
| Find Regions (`find-regions`) | computed: mAP50 on held-out pages → the same, beside the model it replaces, through the one gate | the regions a person drew or corrected | a cloud vision model; a larger layout model (none named in the ruling) | a YOLO layout model | this Mac (built); Hugging Face Jobs (not built) | has it, from a person's regions only; no teacher |
| Find Lines (`find-lines`) | declared: precision and recall on checked shapes → computed line overlap on held-out pages | the lines a person drew or corrected | the Kraken segmenter the project uses; a cloud vision model | a Kraken segmentation model, or a YOLO model | this Mac; Hugging Face Jobs | no: not built |
| Refine Shapes (`refine-shapes`) | declared: precision and recall → computed overlap of the refined shape with a person's | the shapes a person edited | a larger segmentation model | a small segmentation model (Kraken or YOLO-seg) | this Mac | no: not built |
| Find Signs (`find-signs`) | declared: precision and recall → computed on held-out pages | the signs a person marked | a cloud vision model | a YOLO detector | this Mac | no: not built |
| Find a Table's Cells (`find-a-tables-cells`) | declared: precision and recall → computed cell overlap on checked tables | the cells a person corrected | a cloud vision model; a table-structure model | a YOLO detector, or a small MLX vision model | this Mac; Hugging Face Jobs | no: not built |
| Read a Line (`read-a-line`) | computed: character and word error rate on held-out corrected lines, four policies | the lines a person corrected | the Paleographer; a cloud model (Gemini, Claude); the reader the project uses | a Kraken reader, or a small MLX vision model by LoRA | this Mac (Kraken, CPU); Hugging Face Jobs (Kraken, the vision LoRA) | has it; one teacher only, and the LoRA never trained on real pages |
| Read a Page (`read-a-page`) | computed: as Read a Line, once the text is tied to lines → the same | the page readings a person corrected | as Read a Line | as Read a Line; a page-level MLX vision reader is the candidate where lines cannot be found | as Read a Line | no: "distilled as read-a-line" |
| Tie Text to Lines (`tie-text-to-lines`) | declared: the text diff → alignment accuracy on pages a person re-tied | the ties a person moved | none proposed | none proposed | none | no: "nothing to distil" (question 57) |
| Correct (`correct`) | declared: error rate before and after on corrected lines; the scorer is Read a Line's → computed, with the lines it made worse counted | the person's corrections of the reading | the Paleographer (#4642); a cloud model | a small MLX LLM, or a character-level seq2seq (ByT5-sized) | this Mac; Hugging Face Jobs | no: not built (#4642) |
| Find Where Readers Disagree (`find-where-readers-disagree`) | none of its own → none: it is a comparison, not a model | none | none | none | none | no: "nothing to distil" (question 57) |
| Trace a Drawing (`trace-a-drawing`) | none ("side by side") → not defined; needs a design | the drawings a person retraced | a cloud vision model | not proposed | none | no: not built |
| Identify Signs (`identify-signs`) | declared: precision and recall → computed accuracy on signs a person named | the identifications a person confirmed or changed | a cloud vision model | a small MLX vision classifier | this Mac | no: not built |
| Transcribe Speech (`transcribe-speech`) | declared: word error rate on corrected transcripts → computed, by the text scorer | the transcript lines a person corrected | a larger speech model; a cloud model | a small Whisper-family model, fine-tuned | this Mac; Hugging Face Jobs | no: not built |
| Modernize, Translate, Transliterate (`translate-transliterate-normalise`, by its `target`) | declared: the text diff → for modernizing and transliterating, character error rate against the person's corrected text (the scorer exists, the held-out set does not); for translating, a translation measure (chrF is the candidate), not built | the modernised text or translation a person corrected | the Modernizer or the Translator itself; a cloud model | a small MLX LLM, or a seq2seq model (ByT5-sized for modernizing) | this Mac; Hugging Face Jobs | no: not built |
| Split into Entries (`split-into-entries`) | declared: precision and recall → computed on entry boundaries a person set (#5545) | the boundaries a person moved | the step's own model; a cloud model | a small MLX LLM, or a line tagger | this Mac | no: not built |
| Names / Entities (`find-names-tag-words`) | declared: precision and recall on confirmed mentions → computed, by span and by kind (#5545) | the names and tags a person corrected | the Entities step itself; a cloud model | a spaCy model, or a small MLX extractor | this Mac (`training/spacy_names_local.py` exists) | no: the trainer exists, no action starts it (#5536) |
| Find Statements (`find-statements`) | declared: precision and recall on confirmed statements → computed (#5545) | the statements a person confirmed, edited or refused | the step's own model; a cloud model | a small MLX LLM | this Mac; Hugging Face Jobs | no: not built |
| Make a Vector (`make-a-vector`) | declared: top results for the person's own questions → recall at k on question and passage pairs a person confirmed | the pairs a person confirmed | a larger embedding model | a small embedding model, fine-tuned | this Mac | no: "the embedding model is chosen, not trained here" (question 57) |
| Catalogue (`describe-for-the-catalogue`) | declared: precision and recall on confirmed values → computed, field by field (#5545) | the catalogue values a person corrected | the step's own model; a cloud model | a small MLX LLM | this Mac; Hugging Face Jobs | no: not built |
| Extract to a Table (`extract-to-a-table`) | declared: precision and recall on confirmed rows → computed, cell by cell (#5545) | the cells a person corrected | the step's own model; a cloud model | a small MLX LLM | this Mac; Hugging Face Jobs | no: not built |
| Check (`check`) | declared: precision and recall → agreement of its verdicts with a person's | the verdicts a person overrode | none: it is the teacher's own judgement | none proposed | none | no: "nothing to distil" (question 57) |

The 12 jobs that declare `needs_a_model=False` have no row and no `DISTIL` entry, because there is no model in them to
replace: Prepare the Image, Split Pages, Leave Out, Put in Order, Find Documents in a Folder, Work Out Dates, Link to
Authorities, Place in a Gazetteer, Pull Out Passages, Train a Model, Export and Publish. Whether "every single step"
reaches any of them (Put in Order and Link to Authorities are the likely ones) is question 57.

**The count.** Of the 22: 2 have a student today (Read a Line, Find Regions); 1 is distilled as another (Read a Page);
1 has a trainer that nothing starts (Names); 14 are not built; 4 say there is nothing to distil. Three student
families cover 11 of the 15 that are owed: a detector (YOLO or Kraken segmentation) for four finding steps, a small
MLX LLM or seq2seq model for six text steps, and spaCy for names. Speech and the two classifiers each stand alone,
and Trace a Drawing has no candidate.

### 3.7 The segment levels, and what makes each

The detailed inventory is the `spec-seg-metadata` lane's job. This is only the placement.

| Level | Step that makes it | Tool today | Stored | Trained model fits | Tier at 1.0 |
|---|---|---|---|---|---|
| Region | Find Regions (`find-regions`) | Kraken blla regions (default) or YOLO DocLayNet (`recipes/regions.py`, `llm/yolo_runtime.py`); a vision-model and Apple Vision path in `tools/detect_regions.py` | yes | **built**: YOLO trained on this Mac from drawn regions (`training/yolo_local.py`, mAP50) | Release |
| Line | Find Lines (`find-lines` → `detect_regions_kraken`) | Kraken blla (baseline and polygon); Apple Vision line boxes for print | yes | **not built**: no line-finder trainer (`DISTIL["find-lines"]`) | Release (untrained) |
| Word | **none today**; Find Words is #7111 part 14 | the action `segment.cut_words` (`api/routes/document/segments.py:4676`): the reader's CTC positions, else ink gaps | yes (`kind="word"`, `cut_source`) | rides on the line reader: a better reader gives better cuts; no trainer of its own | Beta |
| Character | none | the action `segment.cut_characters` (`segments.py:4932`) from Kraken `char_positions` (`kraken_runtime.py:120`); [PARTIAL] | yes | rides on the line reader | Alpha |
| Stroke | none | nothing; the Pencil trace is spec only (`source/segment-editor.md:263-265`) | no | none | not in 1.0 |

Attributes: region type (the finder's label, or the person; stored as `kind_raw`); region name (#6512, not stored,
inferred); language and script (Find the Script → `classify_script`, or the person); direction (Kraken or the person);
orientation (#7108, not built); hand (no column found, unverified); reading order (Put in Order, or the person;
managing orders is #7109); confidence (the reader or the cut).

Order: regions and lines are Phase 1. Find Words becomes a real step (a job with a tier) in Phase 2, after the
vocabulary, so it is born as a Step with a Tool. Characters stay an action until after 1.0. Strokes need a spec first.

### 3.8 Owner decisions in this section (answered; see 3.3)

The names (3.3 against B or C); whether "compound tool" is said on screen or only "Tool" with "made of 3 tools"; what
the bar's unsaved chain is called; whether a Step may hold more than one Tool in parallel (recommended: no; that is a
compound tool). They are questions 1 to 3 in section 13.

---

## 4. What is really working and what is broken

Tags are counted at `origin/integration`. "Built" means reachable in the app, not "the engine has a route".

### 4.1 Recipe designer (Set Up) — built in the engine, hidden in the app

Spec `source/recipe-designer.md`: 17 OK, 31 PARTIAL, 31 GAP, 2 BROKEN.
- **Built:** the engine side (`recipes/how.py`, `defaults.py`, `step_choices.py`, `where_it_runs.py`, `start.py`;
  routes `/api/recipes/questions`, `/defaults`, `/project/start`, `/project/steps/use-candidate`).
- **Built but hidden:** the How step, the pager, the condition tick boxes and the reasons for defaults are all behind
  `wideSetUp`, tier `dev` (`features.yaml` "Wide Set Up": "off in release until ratified"). The spec's own lines say
  "built behind `wideSetUp`, not yet seen in a build" (lines 217, 296, 313, 353, 367, 373). Those lines are tagged
  [OK] for the engine while the person sees the old Set Up.
- **Built but broken:** `defaults.py` is "not yet applied by `assemble.py`" (lines 240, 477, 514, 518), so the table
  of defaults is shown as text and does not choose the models. Hugging Face Jobs has two ids: `hf-jobs`
  (`where_it_runs.py:13`) and `huggingface-jobs` (`start.py:868`), #6816 [BROKEN]. `use-candidate` leaves the old
  model's name on the step, #6815 [BROKEN]. #6167, #6168: Leave Out, Statements and Entities cannot choose a model.
- **Never built:** `designer.how.model-kind-decides-the-compare` (the engine never reads `answers.how.model_kind`),
  `designer.defaults.says-why-on-the-stage-pages`, the budget lines.

### 4.2 A/B: "Compare on your pages" — three things share the name; the one the owner wants shows agreement, not accuracy

- **The bake-off** (`recipes/bakeoff.py:387`; `BakeoffSection.swift`): real CER and WER against a person's corrected
  lines (`training/evaluation.py:482-492`). It refuses below 100 corrected lines on 2 pages (`bakeoff.py:52`, `:398`),
  so on a new project the block is hidden (`BakeoffStore.isShown`). It never downloads: a local candidate not on
  this Mac is "not scored" (`bakeoff.py:96-118`), and with none scoreable it refuses (`:404`).
- **The stage Compare** (`recipes/samples.py:315`; `CompareReadersView`, `StageCompareWindow`): runs up to 3
  candidates on a copy of the pages. Its number is `None` unless lines on those pages were corrected
  (`samples.py:743`); otherwise it shows "agreement" between the candidates (`:675`), which is not accuracy, yet
  `designer.measure.on-your-pages-first` is tagged [OK] (line 778). With one model pre-ticked it compares nothing
  (#6408). The chooser vanishes when the finder list is empty or errors. A cloud candidate raises a 402 unless the
  cost is accepted. A local candidate only queues its download and waits silently (#5806, #5687). And the whole view
  is behind `wideSetUp`. #5727 ("the A/B in Set Up does not work") is open.
- **Two unrelated compares** that also say "Compare models": the prompt fan-out (`workflows/model_comparison.py`,
  `Views/Chat/ModelComparison/`, the workflow bar's Compare) and the diff of two workflow runs
  (`workflows/run_comparison.py`). Neither measures against ground truth.
- **Never built:** the compare row's sentence (`designer.compare.row-sentence` [MISSING]), "says its page count",
  whole-page measure, seconds and memory, cloud models in the bake-off (#5718), every kind of reader (#5533).

### 4.3 Model finder (Models & Cluster window) — works for one case, guesses for the rest

Specs: `ui/models-and-compute-window.md` 5 OK, 31 PARTIAL, 20 GAP, 2 BROKEN; `ai/where-models-run.md` 5, 22, 21, 2.
Why it is inaccurate (`recipes/discovery.py`, `api/routes/system/recipes.py:1692`):
1. The window asks one question only: the first open project, the reading step, the first material
   (`ModelsPaneView.swift:~162`, `ModelFinderStore.readingJob`). With no project open it says "Open a project".
2. Recall rests on Hub tags and repository names: `pipeline_tag` plus `filter=[mlx, <language tag>]` plus keyword
   searches (`search_hugging_face`, `discovery.py:1409`). An exact-tag AND misses a model tagged `lat` instead of
   `la`, or untagged. `reads_text()` (`:1169`) decides "is a reader" from tags and the name.
3. Ranking is language overlap, then a count of keyword hits capped at 6, then downloads (`rank`, `:~1560`). No
   measured score. Only the top 5 cards are read for a stated CER and a licence; the rest say "unmeasured".
4. It lists what Fichero cannot run (Kraken models on the Hub by another route, TrOCR, GGUF, PyLaia) as "cannot run
   yet".
5. Fit is computed for MLX models only (`llm/local_inference.py:193`); others get none; the Fit column is [GAP].
6. Online search needs egress allowed and a project; otherwise it answers from a cache that refreshes daily.
7. The search box matches names only (`ModelCandidateRules.swift:68`).
8. Hugging Face is searched only for the readers and the five steps in `STEP_SEARCHES`; other steps never go online. Question 24 puts this in
   1.0: every step that runs a model is searched online.
- **Never built:** one search over local models, providers and the Hub (line 315); search by step, script, language
  or period; "Use for…"; the Settings panes were moved in whole (`AISettingsView(placement: .window)`,
  `ModelsPaneView.swift:141`), not redesigned as the 2026-11-24 ruling asked.

### 4.4 Recipe runner — the strongest area; reliability is half-tested

Specs: `source/recipes-run.md` 56 OK, 27 PARTIAL, 9 GAP; `compute/runner-reliability.md` 16 OK, 37 PARTIAL, 12 GAP.
- **Built:** a run of a recipe's steps over documents or a folder (`recipes/runner.py:131`), redo of chosen steps,
  one step on selected segments (`RunStepOnSegmentsMenu`, #6069), an edited line re-read by its local model
  (`recipes/reread.py`), adoption of a run paused at quit (`runner.py:511`).
- **Built but weak:** resume across a relaunch (#6584, #6595 open: twinned paused jobs); Pause and Stop on recipe
  runs (#5933); `runner.results.no-silent-loss` and `counted-done-only-with-a-result` [PARTIAL]; the failure alert
  `run.fail.*` mostly [GAP] (#6354); the 100-page finish and flat-memory lines [GAP] (#6212).
- **Never built:** a page-level scope (only documents, folders, segments); a Run sheet with a choice of input reading
  (#7112); the owner's 5,000-pages-overnight test as a standing check.

### 4.5 Activity — a wide pane over a tree it does not show

Spec `ui/activity-pane.md` (571 KB): 142 OK, 206 PARTIAL, 34 GAP.
- **Built:** the pane and window with Runs, Files, Recipes, Cost, Where, Archived; the engine's job tree of a run,
  its steps and their pages, with state, times, cost, model, counts (`workflows/activity.py:708-760`).
- **#7118, never built:** the pane discloses run → files only; steps are a trail cell (the spec's decision 2, not yet
  re-tagged). The engine has no tool-call level: "the rows under its steps are lane work, not pages, and a page read
  without the lane has no row at all" (`activity.py:1209-1211`). So Run → Step → File → Tool needs an engine change
  first, then the outline.
- **#7119, built but wrong:** the spinners do not come from the job tree. Four sources feed one spinner
  (`SidebarRowLabelCore.swift:106-145`): `childrenLoading`, `workflowRunning`, `documentProcessing`,
  `containerProgress`. A folder rolls up direct children only (`SidebarItemRow.swift:219-244`). A recipe run appears
  never to set a page to processing (inferred), which is why some rows spin and others do not. After an engine
  restart the app's status is not re-derived (inferred; #4384, #4346 open). The fix is one source: the engine's tree.

### 4.6 Recipes window — never built

`ui/recipes-window.md`: 0 OK, 13 GAP, a draft of 2026-11-27 with no issue. No `Window` scene; no engine read of a
recipe library, no per-person recipes, no copy-with-origin. The canvas it would hold exists in the main window
(`Views/Workflow/`), with "Workflow" and "Chain" on its labels.

### 4.7 Training — trainers exist; no window, no loop, two steps of twenty

Specs: `compute/distillation.md` 4 OK / 49 not; `jobs-and-fine-tuning.md` 24 / 74; `correct-measure-distil.md` 5 / 25;
`training-and-evaluation.md` 13 / 55; `ui/training-window.md` 1 / 32.
- **Built:** a Kraken reader trained on this Mac (`training/local.py`, CPU) or on Hugging Face Jobs
  (`hf_kraken_train.py`); YOLO regions on this Mac (`yolo_local.py`); a vision-model LoRA on Hugging Face Jobs,
  converted to MLX on landing (`hf_vision_lora_train.py`, `mlx_landing.py`; the spec says never trained on real
  pages); held-out CER under four policies stored on the card; the gate; Use This.
- **Never built:** a Training window (no such view; only Set Up's offers); the loop that chains teacher → lines →
  train → measure → gate → adopt (#6052); trainers for Find Lines, names (#5536), review, statements; cluster
  training (`train_offers.py` says "no training path"); undo of a switch
  (`training-window.switch.never-silent-always-undoable` [GAP]); model versions.
- **In 1.0 (questions 5 and 25):** the trainers for YOLO regions, Kraken readers, spaCy names and MLX vision readers;
  this Mac, Hugging Face Jobs and a cluster as places to train. Of those, spaCy names (#5536) and the cluster path
  are not built, and the vision LoRA has not been trained on real pages. Every other step says "cannot be taught
  yet", with its reason.
- **Unmeasured steps:** every step except Read a Line, Read a Page and Find Regions has no error metric in code
  (extraction precision and recall are #5545, spec only).

**Every step (owner 2026-12-18; 0.2, direction 1).** The "In 1.0" item above is superseded: every step that runs a
model is to have a specialised local model, in 4.7.1's order (owner 2026-12-19). Step by step, with each one's measure,
teacher, candidate student, trainer place and `DISTIL` entry, the state is 3.6's table. In short: 2 of 22 steps
have a student, 1 has a trainer nothing starts, 14 have none, and only reading and Find Regions are scored by code.

**Where it is done (owner 2026-12-18; 0.2, direction 4).** There is no Training window. A step is fine-tuned or
distilled in the Recipes window, in the step's Inspector (`specs/ui/recipes-window.md`, section D), with two buttons,
Fine-tune… and Distil…, and after either the same score, gate and Use This with Undo. That spec's Stage 1 (#7702 to
#7705) and Step 3.1 (#7708) are queued; how a score is worded and drawn is #8124. "Training window" in this section's
heading, in the spec counts above and in sections 2 and 9 means those lines of `ui/training-window.md`, which the
Recipes window draws.

**The order of the teaching work (owner 2026-12-18; 0.2, direction 5).** It belongs to Phase 4, "Teach". An item may
start in an earlier phase for any step whose measure already exists; today that is Read a Line, Read a Page and
Find Regions.

1. **The privacy fix for Hugging Face Jobs uploads.** First, because every later item sends more pages out. What the
   code does today: a training set goes to a private bucket of the person's own account (`training/hf_jobs.py`),
   and the project's own rule must allow pages to leave (`training/job.py`, `_project_must_agree`). What was not
   found, by `git grep` on 2026-12-18 and not by running it: the app-wide gate `core/egress.check_egress` (local-only
   mode, the places the app may send to) on that path; only the bake-off's dataset push calls it
   (`training/bakeoff_lines.py`). The same fix has to cover a Distil teacher that is a cloud model, which sends
   pages before any training starts. No issue number was given for this item.
2. **A measure for every step.** #5545 for the extraction steps (names, statements, catalogue, entries, tables);
   3.6's table names the measure each other step needs. A step with no measure gets no Distil and no Fine-tune
   button that ends in a score, so this gates items 3 to 5 step by step.
3. **The loop as a recipe step** (#5539, #6052): teacher, set, train, measure, gate, and Use This with Undo, run and
   resumed like any other step, the trained model landing inside its project.
4. **Students, step by step,** in the order of 4.7.1 (owner 2026-12-19): entities first (the spaCy trainer exists
   and needs its action, #5536, and its score), then statements, then every other step that runs a model.
5. **Beat Kraken.** A scoreboard of every reader on the project's corrected pages; vision-language readers as
   students; a fine-tune per collection; and an ensemble whose low-confidence lines are routed to a person. The
   exit is a measured one: on a collection's held-out corrected lines, the best local reader's error is below the
   stock Kraken reader's by more than the gate's noise band. Widened on 2026-12-21 (0.5, #8317): the students are
   Kraken and an open vision-model adapter for each script and hand, the scoreboard is the reader bake-off, and a
   student replaces a reader only when it wins on held-out pages.

#### 4.7.1 Every step's model, in order (owner 2026-12-19)

The ruling is 0.2's: every step that runs a model gets its own specialised small local model, worked through
systematically. The rows are the 21 jobs that declare `needs_a_model=True` in `recipes/jobs.py`, read from the code
on 2026-12-19 and not run. `DISTIL`'s 22nd entry, Find Where Readers Disagree, declares `needs_a_model=False` and
has no row. The 12 jobs with no model in them (3.6) have none either.

**The order.**

1. Entities and statements, named first. Their measure is declared and not computed (#5545); its first failing case
   is #8183.
2. The steps whose measure code computes today: Read a Line, Read a Page, Find Regions.
3. Every other step, by how often it runs. No run counts are recorded in the repository, so this part is ordered by
   what the code does say and is to be re-sorted when counts exist: first the steps in the default recipes
   (`recipes/seed/defaults-by-answers.yaml`: Find Lines and Make a Vector in every one, Correct in the handwriting
   one), then the steps a person adds, those that run on each line before those that run on each page or document,
   and last the steps only some material needs (tables, speech, signs, drawings).

**The columns.** "Missing" means there is none in the code. A measure that is only declared (the job's `compare`
field names it and nothing computes it) is missing, with what is declared after it. Teachers and students are 3.6's
candidates: none is wired except Read a Line's teacher, and no run has compared the candidate students for any step
but Read a Line and Find Regions. The trainer is a file under `fichero-server/src/fichero_server/training/`.

| # | Step (job) | Measure | Teacher | Student (family) | Trainer |
|---|---|---|---|---|---|
| 1 | Names / Entities (`find-names-tag-words`) | missing; declared: precision and recall on confirmed mentions, by span and by kind (#5545; first failing case #8183) | the Entities step itself; a cloud model | spaCy, or a small MLX extractor | `spacy_names_local.py`; no action starts it (#5536) |
| 2 | Find Statements (`find-statements`) | missing; declared: precision and recall on confirmed statements (#5545; first failing case #8183) | the step's own model; a cloud model | a small MLX LLM | missing |
| 3 | Read a Line (`read-a-line`) | computed: character and word error rate on held-out corrected lines (`evaluation.py`) | the Paleographer; a cloud model (Gemini, Claude); the reader the project uses | Kraken, or a small MLX vision model by LoRA | `local.py`, `hf_kraken_train.py`, `hf_vision_lora_train.py` (the LoRA never trained on real pages) |
| 4 | Read a Page (`read-a-page`) | computed: as Read a Line, once the text is tied to lines | as Read a Line | as Read a Line; a page-level MLX vision reader where lines cannot be found | Read a Line's; missing for a page-level reader |
| 5 | Find Regions (`find-regions`) | computed: mAP50 on held-out pages (`yolo_local.py`) | missing in the code (a person's regions only); a cloud vision model or a larger layout model | YOLO | `yolo_local.py` |
| 6 | Find Lines (`find-lines`) | missing; declared: precision and recall on checked shapes | the Kraken segmenter the project uses; a cloud vision model | Kraken segmentation, or YOLO | missing |
| 7 | Make a Vector (`make-a-vector`) | missing; declared: top results for the person's own questions | a larger embedding model | a small embedding model, fine-tuned | missing (`DISTIL`: "chosen, not trained here"; question 57) |
| 8 | Correct (`correct`) | missing; declared: error rate before and after on corrected lines (Read a Line's scorer exists) | the Paleographer (#4642); a cloud model | a small MLX LLM, or a character-level seq2seq | missing |
| 9 | Modernize, Translate, Transliterate (`translate-transliterate-normalise`) | missing; declared: the text diff (the character scorer exists, the held-out set does not; no translation measure) | the Modernizer or the Translator itself; a cloud model | a small MLX LLM, or a seq2seq | missing |
| 10 | Check (`check`) | missing; declared: precision and recall | missing (`DISTIL`: "the teacher's own judgement"; question 57) | missing | missing |
| 11 | Tie Text to Lines (`tie-text-to-lines`) | missing; declared: the text diff | missing (question 57) | missing | missing |
| 12 | Find the Script (`find-the-script`) | missing ("side by side") | a cloud vision model | a small MLX vision classifier | missing |
| 13 | Refine Shapes (`refine-shapes`) | missing; declared: precision and recall | a larger segmentation model | Kraken segmentation, or YOLO-seg | missing |
| 14 | Catalogue (`describe-for-the-catalogue`) | missing; declared: precision and recall on confirmed values (#5545) | the step's own model; a cloud model | a small MLX LLM | missing |
| 15 | Split into Entries (`split-into-entries`) | missing; declared: precision and recall (#5545) | the step's own model; a cloud model | a small MLX LLM, or a line tagger | missing |
| 16 | Extract to a Table (`extract-to-a-table`) | missing; declared: precision and recall on confirmed rows (#5545) | the step's own model; a cloud model | a small MLX LLM | missing |
| 17 | Find a Table's Cells (`find-a-tables-cells`) | missing; declared: precision and recall | a cloud vision model; a table-structure model | YOLO, or a small MLX vision model | missing |
| 18 | Transcribe Speech (`transcribe-speech`) | missing; declared: word error rate on corrected transcripts | a larger speech model; a cloud model | a small Whisper-family model | missing |
| 19 | Find Signs (`find-signs`) | missing; declared: precision and recall | a cloud vision model | YOLO | missing |
| 20 | Identify Signs (`identify-signs`) | missing; declared: precision and recall | a cloud vision model | a small MLX vision classifier | missing |
| 21 | Trace a Drawing (`trace-a-drawing`) | missing ("side by side"; not defined) | a cloud vision model | missing | missing |

**The count.** A computed measure: 3 of 21. A trainer in the code: 4 (Read a Line, Read a Page through it, Find
Regions, and Names, whose trainer nothing starts). A teacher wired: 1. Rows 7, 10 and 11 are the steps `DISTIL` says
have nothing to distil; they are in the list because they run a model, and whether each gets a student is still
question 57.

**Every language (#8183).** Rows 1 and 2 are scored per language, not once: the draft
`specs/knowledge/kg-all-languages.md` gives each language a profile, a cell per step in a coverage matrix scored by
the knowledge bench, a tier (Supported, Measured, Unknown), a multilingual base model for every language and a
specialist per language where its scores call for one, brought in by script family.

### 4.8 Segment editor — the tools work; the owner's list has not landed

Specs: `source/segment-editor.md` 15 OK, 66 PARTIAL, 35 GAP; `ui/segment-editor.md` 30, 42, 15;
`segment-editor-crud.md` 0, 30, 76.
- **Built:** draw rectangle and polygon with a kind, Knife, Lasso, Reshape, Join, Convert Kind, split and merge, cut
  words and characters, each undoable; the Inspector form.
- **Built but broken:** #7034 drawing a new region; #7115 boxes appear only when the whole run ends; #7080; #6734
  Brush records nothing; #7111 parts 6, 7, 13 (drag reorder, selection lost on resize, dead reorder buttons).
- **Never built:** all of #7111 (`git log --grep 7111` is empty; the batch is with the worker now); orientation
  (#7108); the Orders sheet (#7109); a line's other readings in the editor; duplicate, copy, paste; expand one axis
  (#6735); Find Words as a step; strokes.

### 4.9 Built but broken, against never built

| | Built but broken or hidden | Never built |
|---|---|---|
| Designer | hidden behind `wideSetUp`; defaults not applied; two place ids | reasons on stage pages; model kind decides the compare |
| Compare | shows agreement as if accuracy; one-model compare; silent waits | the row sentence; cloud in the bake-off; time and memory |
| Finder | one pinned query; tag guessing; lists unrunnable models | one search; fit for all; Use for… |
| Runner | resume twins; Pause/Stop on recipes; silent-loss tests owed | page scope; run sheet; the soak as a check |
| Activity | spinners from four sources | the Step and Tool levels |
| Recipes window | — | all of it |
| Training | — | the window, the loop, 18 of 20 trainers |
| Segments | new region; live boxes; brush | #7111, orientation, orders, Find Words |

---

## 5. What the owner can test today

From what landed on `origin/integration` since 2026-11-25 (the 2026-11-27 dev release has most of it; items dated
11-28 need tonight's build).

1. **Segment editor keys** (#7033, #7083): in Select, Option-drag draws a new box and Control-drag is the lasso; with
   the Line tool a drag draws a line box and clicks still place a polygon; Change Kind is offered only for regions
   and lines.
2. **Join Lines in the Same Row** (#7071): in Edit › Segments, the Preview menu and a line's menu, with a preview.
3. **Make Region from Lines** removes the region it empties, in one undo (#6737); **Convert to Line** refuses a region
   that holds lines and says how many (#6740); **Move Into** offers the level above (#6600).
4. **Run Step on the selected segments** from the right-click menus, and an edited line reading itself again after a
   pause; a cloud-read line says it may be out of date (#6069).
5. **Activity:** a multi-page file is one row that opens to its pages; the filter tokens `kind:` and
   `started by: automatic` (#6441, #6583); the launch alert names the synced folder whose files are held (#6584).
6. **A run meeting a closed project is paused, not failed** (#7088): start a run, close the project, look in Activity.
7. **Missing originals** ask in an alert on the window once per open, not a strip (#7077); Locate Originals' folder
   grant (#7076).
8. **Launch** with a saved library on a volume that does not answer costs about a second (#7105).
9. **Models pane** filters with its own bottom field (#7095); six labels say Project, not Library.
10. **Search:** `entities:` returns entity hits only (11-28).
11. **Knowledge paragraph** (#6837 to #6840): dates lead a statement; a place is stated once and linked; a single
    unsure source is hedged; two contradicting statements are one sentence with both readings.

Not testable yet, though it may look landed: #7111 (none of its 14 parts), the Activity tree (#7118), spinners
(#7119), orientation (#7108), the Orders sheet (#7109), any Recipes or Training window, channels.

There are also **235 open issues labelled `needs-your-test`** (recipe-designer 33, source-model 30,
panes-workspaces 18, activity 14, sharing 13). Section 11 turns them into one list per phase rather than 235 loose
asks.

---

## 6. Overlaps and conflicts

**Specs that say the same thing twice**
1. Two files named `segment-editor.md` (`source/`, approved, and `ui/`, draft "awaiting approval"); both define Join,
   the Knife and cutting words. Plus `segment-editor-crud.md`, `segment-actions.md` (65 lines),
   `segment-representations.md` (says another spec wins), `line-editor.md`. Merge: `ui/segment-editor.md` into
   `source/segment-editor.md` as its Tools chapter, ids kept; `segment-actions.md` into the crud spec;
   `segment-representations.md` to a pointer.
2. Five training specs each claim the gate or the bake-off: `distillation.md` (the loop and the one gate),
   `training-and-evaluation.md` ("the one spec for how a person trains, evaluates and chooses"),
   `correct-measure-distil.md` (the step contract), `jobs-and-fine-tuning.md` (trainers and cards),
   `training-window.md` (the window). Merge `training-and-evaluation.md` into `distillation.md`; keep
   `jobs-and-fine-tuning.md` for places and trainers; keep `correct-measure-distil.md` only as the contract a step
   fills; `training-window.md` is the UI.
3. Three "compare" features with one name (4.2). One spec section should name them: Compare tools on a step (with
   ground truth: a measure; without: agreement, labelled so), Compare prompts, Compare two runs.
4. `source/models-chains-and-projects.md` is 822 KB and `ui/activity-pane.md` 571 KB. Workers cannot hold them, and
   brief tag counts drift (the activity brief quotes 132/209/33; the file has 142/206/34). Split each by its
   Owns list before Phase 2.

**Rules that contradict**
5. The vocabulary: `activity-pane.md` and `recipes-run.md` say Stage, Card, Job; `recipes-window.md` and the windows
   spec say Recipe › Step › Tool; `ui/workflows.md` (approved 2026-11-02) defines a workflow on screen with a bar
   that builds a "chain"; `source/recipe-designer.md` "The words" defines Workflow as on-screen vocabulary.
   `activity.pane.children-are-what-it-works-on` and decision 2 contradict #7118.
6. `features.yaml` contradicts the 2026-10-04 ruling (2).
7. The `spec-research` brief opens with the 2026-11-21 ruling "Research lives in the main window's sidebar … not to
   be reworded" and at line 426 says the 2026-11-28 ruling replaces it with its own window. One brief, both rules.
8. The Models window ruling (2026-11-24: replaces the Settings panes) against the windows spec's question 8
   (Settings keeps caps and one link) against the code (the old view embedded whole).
9. Lane counts: `[loop].lanes = 12` in the live `harness.toml` against the standing rulings of 3 (11-22), 5 (11-26),
   7 and 9 (11-27). The `only` list names about 150 lanes, most finished.

**Lanes doing the same work**
10. #7111 is one queue step (`seg-draw` `batch-7111`, the full brief) and also three unqueued slices (7111a, b, c).
    Parts 11 to 14 are in no slice.
11. `seg-finish` and `seg-hang` both hold parked briefs for #7079; `seg-finish` holds briefs for #7081, #7082, #7083,
    which are closed. Five segment lanes (`seg-tools`, `seg-finish`, `seg-draw`, `seg-inspector`, `seg-hang`) plus
    `segments-rest` and `spec-seg-metadata` all edit `source/segment-editor.md`.
12. #7112 (`runner-reliability`) continues #6069, which is parked in `seg-tools`; its results show in the readings
    list that is #7111 part 3 (`seg-draw`).
13. `code-audit` (17 areas left: shell, library, inspector, reader, settings, onboarding, activity, workflows,
    recipes…) edits the same files as every product lane, by design skipping files with unlanded steps. Run it
    behind a phase, never beside it.
14. Orientation is in `seg-finish` (#7108) and in `spec-seg-metadata`; flows in `seg-inspector` (#7109) and
    `spec-seg-metadata`.
15. `spec-view-choosers` and `spec-affordances` describe the pane head, which the owner is polishing by hand in the
    `owner-polish` worktree (#6741). **Rule for this plan:** the pane head (the one menu button, the head's left,
    centre and right, the breadcrumb icons, the markup toolbar) is owner-polish work. No builder lane touches those
    files. The two specs are written as inputs to that session, inventory and recommendations only, and their build
    steps wait for the owner's result. **Answered otherwise on 2026-11-28 evening (question 22):** the owner quit the
    polish session and handed the `owner-polish` branch and the pane head to the builder, as lane `owner-polish`.
16. Six Fable spec lanes started or queued today (`platform-floor`, `spec-app-search`, `spec-research`,
    `spec-affordances`, `spec-seg-metadata`, `spec-view-choosers`) while 128 of the last four days' commits were
    already specs and 201 issues are labelled `needs-spec`. Three have been sent. Specs for areas outside the
    current phase make issues nobody will work for months.

---

## 7. The master order (why this order)

The order is `specs/build-order.md`'s; this section is the reasons. The two numbered lists are the orders argued on
2026-12-01 and 2026-11-28, and the table of phases and lanes at the end is of 2026-11-28: `specs/roadmap.yaml` holds
each phase's lanes and milestones now.

**Superseded since (2026-12-19).** Where this section puts the knowledge graph or the Research window last, or calls
them paused: the knowledge graph has been worked from Alpha since 2026-12-15 (#7819), in two lanes of its own, and
since 2026-12-19 the source model and statements each have a long-context Opus lane (0.3, row 7). Builder speed
comes before every milestone (1.0a). "Alpha 1 (20 December)" below is a date Alpha 1 no longer has.

**Since 2026-12-01: the five milestones of section 1.0**, each finished before the next gets lanes, with one exception
(owner ruling 2026-12-08): the runner (2) is worked beside the source model (1) and the rest of tier 1 from that day. Alpha 1
(20 December) is Find Regions, Find Lines and Read on 200 pages, which is the runner's and Activity's work; waiting for
all of tier 1 would miss the date. Tier 1 keeps its lanes, and `source-model` stays in tier 1 without holding Alpha 1.

1. **The source model first.** Documents, pages, the segment store, attributes and kinds are what every other part
   reads and writes. A segment, a run's output and a table row are all kept in it, so a change to it later is a change
   to everything above it.
2. **The runner second.** Every reading, segment and row the app makes is made by a run. Until a run pauses, resumes
   and fails the same way on every runner, and Activity shows it as one row with its steps and jobs beneath, no later
   milestone can be tested end to end.
3. **Segments third.** The segment editor and the geometry stand on the store (1) and re-read through the runner (2).
4. **Structured data and entity cards fourth.** Rows and cards are segments read under a kind's attributes: they need
   the store's attributes (1), runs that cut and extract (2) and segments a person can correct (3).
5. **The rest after**, in the order below, which is the 2026-11-28 order for what remains: reading, recipes, then the
   shell, search, export, sharing and the knowledge graph.

Builder speed and one-path run beside all five: a faster builder shortens every milestone, and removing a second path
before building on the first keeps each milestone from being built twice.

**The 2026-11-28 order, kept for the rest.** Each area stands on the one before.

1. **Segments, then the runner, then Activity** (Phase 1). Every later feature reads or writes segments; the runner
   makes them; Activity is how anyone knows the runner works. Activity's tree needs the engine to record a tool
   level, which is a runner change, so they are built together.
2. **Channels in Phase 1 too,** because they are what makes "polished" enforceable. Without them the only build is
   Dev and nothing is ever finished.
3. **The vocabulary before the Recipes window** (Phase 2). The window is the vocabulary made visible. Activity's
   labels, the Run Step menus and Set Up take the same names in the same phase, so no screen is renamed twice.
4. **The Models & Cluster window before Set Up and Compare** (Phase 2 to 3). Set Up proposes models; Compare runs
   them. Both are only as good as the list of what can run here and what is measured.
5. **Compare before Training** (Phase 3 to 4). Compare is the measure; training without the measure is
   unverifiable. Training's card, gate and Use This are Compare's result with one more candidate.
6. **Search and export late** (Phase 4): they are listed Release today and mostly work; they need exactness and a
   round-trip test, not design.
7. **The shell** (panes, sidebar, menus) is polished continuously by the `owner-polish` lane, which the owner handed
   to the builder (question 22), and closed in Phase 4.
8. **Sharing from Phase 2, finished in Phase 4** (question 27). It is close and stands on the library and the
   engine's start, not on recipes, so its lane runs beside Phases 2 and 3 and reaches Beta at the feature freeze.
9. **Places to train after the trainers** (question 25). Hugging Face Jobs already trains a Kraken reader, so it
   climbs with this Mac; a cluster needs the connection and transfer specs built first and reaches Alpha in Phase 4.
10. **The Research window last** (question 28), in Phases 4 and 5: it is new, its spec has ten open questions, and
    Alpha asks only that it is built and tested once.
11. **The macOS 15 floor from Phase 2** (question 26), so every later screen is built once for both systems.

Phases, lanes and issues (more than six lanes are named in Phases 2 to 5; six write at a time, and one of those
six slots rotates through the paused areas, section 8):

| Phase | Lanes (max 6 writing) | Milestones and issues in it |
|---|---|---|
| 1 | `seg-draw` (#7111 then Find Words prep), `seg-finish` (#7108, #7115, #7034, #7080), `seg-inspector` (#7109); `runner-reliability` (#7112, finish 2 and 3, #6584, #6595, #5933); `activity` (#7118 with the engine tool level, #7119, finish 3); `channels` (new: section 2.1) and `triage` (new: section 11) share the sixth slot; `launch` finishes launch-2 then stops | `source-model` (segment issues), `segment-representations`, `recipes-run`, `activity`, `release-channels`, `engine-startup-lifecycle` |
| 2 | `vocabulary` (new: labels, specs, Find Words as a step, step and tool tiers), `recipes-window` (new), `models-window` (resume), `lane-ie` (image enhancement finish), `owner-bugs` (was `app-bugs`), `owner-polish` (the shell); `sharing` starts; the floor's steps ride in the `channels` lane | `workflows`, `workflow-node-config`, `ai-settings`, `image-enhancement`, new `recipes-window`, new `platform-floor-and-ci` |
| 3 | `set-up` (recipe-designer), `compare`, `models-finder` (every model-running step), `cloud-caps`, `owner-bugs`, `training` (engine: the loop, and the trainers question 5 names), `sharing` | `recipe-designer`, `readers-measured`, `cloud-permission-and-spend`, `read-any-hand` (measurement only until 2026-12-21; since 0.5 the bake-off and teach loop of #8317, engine and CLI first) |
| 4 | `training-window`, `training` (Hugging Face Jobs, a cluster), `sharing`, `search`, `export`, `shell`, `owner-bugs`; `research` starts | `training-window`, `remote-compute`, `Sharing & Pairing — Dead-Simple UX`, `search`, `search-correct-and-fast`, `export-pipeline`, `export-roundtrip`, `library-view-modes`, `sidebar-crud`, `menus-and-commands`, `importer`, `undo-trash-rollback` |
| 5 | `release` (whole-app test, the lane, promotion), `research`, `docs` (manual builder), `owner-bugs`, `perf`, `quality` | `research`, new `research-agent`, `release-and-versioning`, the `Bugs - *` and `Performance - *` buckets, `test-environment-contract`, `ui-test-harness` |

---

## 8. What to pause now, and the lane count

**Lane count since 2026-12-19: 6 writing lanes, 2 knowledge lanes (owner 2026-12-15: one on Fichero Server, one on
the app) and 2 long-context Opus lanes (0.3, row 7: the source model, and statements), each Opus step reviewed by
Codex; plus at most 1 spec lane.** All of them land through one pool of trains, so more lanes change the order of
the work and who waits, not the total (9.3). Where the pause table below says the knowledge graph is not in 1.0 and
is paused, the rulings of 2026-12-15 and 2026-12-19 hold. The rest of this section is of 2026-11-28.

**Lane count (2026-11-28): 6 writing lanes, plus at most 1 spec lane.** Reasons: the bottleneck is checks, trains and review
rounds on 4 check machines, not workers (the owner's own finding of 2026-11-22: about 10 landings in 11 hours with 14
workers; and the 2026-11-25 note of the Pro at load 200). Landings per day did not rise with lanes: 22 a day on
average over 14 days, with between 6 and 26 lanes landing on a day; 15 a day over the last four, with 7 to 13. Six lanes on one phase share
files on purpose, so they are batched in one train rather than colliding across a dozen areas. Drop the Pro as a
check runner (it is already "last"; it is also the manager's machine) and keep three.

**Keep (Phase 1):** `seg-draw`, `seg-finish`, `seg-inspector`, `runner-reliability`, `activity`, and one slot that
alternates `launch` (finish launch-2), then `channels`, then `triage`. `app-bugs` finishes `swift-base-reds-1` (red
tests on integration block every train) and then becomes the `owner-bugs` lane, used only for what the owner reports.

**Answered 2026-11-28 (questions 19 to 21).** The knowledge graph, canvas organise and read-any-hand are not
paused: each keeps a phase, and one slot of the six rotates through their lanes (`roadmap.yaml`'s `rotate:`; a
lane keeps the slot until it lands a step, runs out of steps or blocks). The code audit runs behind each phase.
All six Fable spec lanes ran, so the two "hold" rows below are moot, and `spec-research` is no longer after 1.0
(question 28). The Pro is dropped as a check runner. The table is kept as it was proposed.

**Pause now, with what each resumes for:**

| Lane | Why pause | Resumes |
|---|---|---|
| `kg-readable-representation`, `kg-store-and-query` (and parked `kg-store`, `kg-render`, `kg-teach`) | not in 1.0; five landings a day of paragraph work | after 1.0 (one KG lane may run in Phase 5 if slots are free) |
| `read-any-hand` | product code for the flagship before the reader's basics are polished; keep only its measurement steps | Phase 3, measurement only; since 2026-12-21 (0.5) the bake-off and teach loop of #8317 resume, engine and CLI first |
| `canvas-organize` | not in 1.0; its spec's questions are unanswered | after 1.0 |
| `code-audit` (17 areas left) | touches every product file | each area runs after the phase that owns it lands |
| `training` (1b) | let 1b land (it is in a train), then stop | Phase 3 |
| `lane-ie` | finish `ie-finish-1`, then stop | Phase 2 |
| `lane-qwen` | a trial; no product | when the owner asks |
| `spec-research`, `spec-affordances` (queued, not sent) | hold | `spec-affordances` as an input to owner-polish this week if the owner wants it; `spec-research` after 1.0 |
| `spec-app-search`, `platform-floor`, `spec-view-choosers` (sent) | let each finish its one step; file no build issues from them yet | search in Phase 4; the floor decision in Phase 5; view choosers feed owner-polish |
| `spec-seg-metadata` (queued) | **run it**, as the one spec lane: Phase 1 needs it | now |
| `builder-plan`, `builder-fixes`, `builder-speed`, `agent-profiles`, `credit-stop`, `ci-actions` (parked) | the builder gets one lane's worth of work, chosen from section 10, nothing else | section 10's steps, in order |

Also: set `feed_milestones` to stay false until the roadmap file drives it (section 10); cut `[loop].only` to the
lanes above; delete the stale parked briefs for closed issues (#7079, #7081, #7082, #7083 in `seg-finish` and
`seg-hang`).

### 8.1 Builder capacity (owner, 2026-12-18)

Three directions, beside the merge-queue track of 1.0a. None changes the lane count above by itself: the count
follows the measured landing rate.

| What | State on 2026-12-18 | Whose call |
|---|---|---|
| GitHub's free `xcode-27` runners take a worker's Swift compile and unit tests before the ladder (`builder-try --compile`, `--swift-tests`), so a compile error is found without the Macs' build lock | landing 2026-12-18 | in the track (1.0a, row 12) |
| Xcode Cloud as paid overflow for Swift builds and tests, when the free runners' concurrency is the measured limit (1.0a, row 13, names a larger GitHub plan for the same case) | not started; today Xcode Cloud archives on release tags only (section 0, the platform-floor row) | the owner's (question 58) |
| An Ultra Mac, for training on this Mac's side of the wall (private archives whose pages may not go to Hugging Face Jobs) and for Swift builds | considered; not bought | the owner's (question 59) |

The Ultra Mac is the one item here that the teaching work depends on: for a collection that must stay local
(question 56), this Mac is the only trainer place, and 3.6's table puts the MLX students and the vision LoRA there.

### 8.2 The Python core plan (owner, 2026-12-18)

The owner asked: "Should FicheroCore be the priority? Is there no way to do that for Python too?" The manager's
answer: FicheroCore (#7513) goes first after #8118 lands (1.0a, row 12). This is the plan for the Python side of
the same idea: a step that changes one part of the engine is judged by that part's tests, in minutes. It is a plan,
not built; each item names its measure. Measured on 14b3b5e27c (2026-12-19) with the import scan of
`fichero-builder/fichero_builder/affected.py`, unless a row says otherwise.

| | Before | It should become |
|---|---|---|
| A step's check | median 292 s for a whole check (`building-fichero-locally.md`, `local.speed.worker-predicts-red-before-done`) | 240 s, the `[flow]` target `ladder_median_min` |
| A train's whole-tests rung | median 277 s over 20 trains, 2026-12-13 to 12-14, 44 to 578 s (`local.check.tests-by-reach`) | under 180 s, the bar that line names |
| Engine test files a one-file change selects | 2,532 to 2,566 of 2,857 (89 to 90%), whichever of the 861 source files changes | a proposed target: under a quarter for a file outside `api/` and `workflows/`, replaced by the replay's figure |
| Engine packages in one import cycle | 28 of 31 | falls with each stage of item 1; the guard's count only falls |

Both time figures are the specs' last recorded ones: the journal is not readable from a worker's seat. The plan's
first task is the same two medians from `builder rung-stats` for the last 7 days, written into this table.

**The order: 4, then 1, then 2 and 3.**

**4. The base reds are the first gate (#8119, #8120, #8121, #8122).** Nothing below is switched on while one of the
four is open. A selection or a nightly move is judged by "what went red that it left out", and on a red base that
question has no answer. `local.train.depth-three-per-area` names the same four as its gate on train depth.
Before: four named open. After: none.

**1. Package boundaries inside `fichero-server`.** Today the 31 subpackages of `fichero_server` have 254 of 930
possible package-to-package imports (in-function imports counted). Three import no sibling (`mcp`, `resources`,
`search`); the other 28 each reach all 28. The guard is not a new one and not a new dependency:
`scripts/check_engine_package_layout.py` already counts imports of `api` from outside it (`outside-importers`,
baseline 119, `code-org.layers.nothing-imports-routes`). It gains one table, package to the siblings it may import,
and one count of imports off the table, which only falls. Three stages, each its own step:

1. **The leaves, pinned as they are**: `mcp`, `resources`, `search`, `citations`, `editorial`, `integrations`,
   `observability`, `books` (each imports two siblings or fewer today). Baseline zero: a new import is a red.
2. **The base imports nothing above it**: `core`, `models`, `db`, `security`. Today they import 5, 10, 14 and 4
   siblings, `api` and `workflows` among them. This is the stage that breaks the cycle.
3. **Nothing imports `api`**: the existing 119 goes to zero (`code-org.layers.services-own-what-they-share`).

The order inside the base, and which of the remaining 19 packages become isolated next, are for
`harness/code-organization.md` to say, with this table as its start.

**2. Affected tests per step.** `affected.py` maps a changed file to the test files that import it, directly or
through another module; a conftest, a config, a fixture, test data or a migration selects everything; every test
under the touched package's `tests/unit` directory is added. In the committed `harness.toml` neither key that uses
it is set (`[check].always_tests`, `[check].tests_by_reach`), so today a step runs its changed tests and a train
runs whole directories. Switched on as it is, it would save about a tenth: the first table's third row. Two
causes, both measured: the cycle of item 1, and 61 files that import by a computed name (18 in the engine, 43 engine
tests), each counted as importing everything under its root. With that rule off, 94% of source files still select
2,527 test files, so the cycle is the larger cause. With stage 2 of item 1 landed, a change in a leaf selects the
leaf's tests and its importers' and nothing through the base. Then, in order: the replay over the last 100 landed
steps (`python -m fichero_builder.affected replay`, never yet run on real rows), `tests_by_reach` on for trains,
and the escapes file (`local.check.tests-by-reach-escapes`) as the standing measure.

**3. Slow tests to a `nightly` marker (#8048).** No `nightly` marker is registered. `slow` is, in 14 test files,
and no gate excludes it. The one per-test timing in the tree is
`fichero-server/tests/perf_baseline.json`: 3,733 tests at or over 25 ms, each at its best time on a quiet Mac,
1,713 s in all. The 50 slowest take 944 s (55%):

| Tier | Of the 50 | Seconds |
|---|---|---|
| `tests/perf` | 3 | 543 (two entity-list scale tests are 539) |
| `tests/contracts` | 2 | 87 (both rows name a file that is gone) |
| `tests/integration` | 10 | 78 |
| `tests/unit` | 35 | 236 |

Within the unit tier (3,654 rows, 986 s) its own 50 slowest take 271 s (27%); the same share off a 277 s rung
leaves about 200 s, before any selection. That file was last edited on 2026-10-30 and is a best time, not a run:
the first task is one hosted whole run with pytest's `--durations=50`, and that list replaces this one. Rules for
the move: a contract, security or migration case never moves (as `reds_never` in 1.0a, row 9); the nightly run and
the tip watch run every marker; a nightly red opens an issue. In the tree, #8048 is the kill matrix of
`architecture/data-layer.md` (Step 1.5) and not this marker: the marker has no spec line yet, and gets one in
`building-fichero-locally.md`, with its issue, before it is built.

---

## 9. The pace, and how long each phase is

**The pace now (measured 2026-12-19; 9.3): 30 landings a day on average, and 86 a day the target.** Those two
numbers replace the 22, 15 and 25 a day of this section, the 12.5, 21 and 33 of 9.1 and 9.2, and every date worked
out from them. What follows in 9, 9.1 and 9.2 is kept as the estimates of 2026-11-28, 2026-11-29 and 2026-12-18.

Measured on 2026-11-28 from `journal.jsonl` (event `queue`, state `landed`) and GitHub:

| Measure | Value |
|---|---|
| Landings, 2 – 28 Nov | 544 |
| Landings a day, last 14 days | 22 (range 8 to 40) |
| Landings a day, last 4 days | 15 (12 to 20) |
| Of those, product (app or engine a person sees), by commit subjects since 25 Nov | about a third: 5 to 8 a day |
| Issues closed a day, last 14 days | 13 (188 in 14 days; two days of 37 and 69 are bulk closes) |
| Issues opened a day, last 14 days | 37 (513; 187 on 21 Nov alone, from spec steps filed as issues) |
| Net | the backlog grows by about 23 a day |

With six lanes on one phase, the product share should be most of the landings: assume **10 to 14 product landings a
day**, each a batch closing **2 to 4** issues or spec lines (the 2026-11-24 rule). That is 20 to 55 a day; plan on
**25, with a range of 15 to 40**.

| Phase | Work (issues and spec lines in scope, after triage) | At 15 / 25 / 40 a day | Planned |
|---|---|---|---|
| 1 | about 330: segments 90, runner 60, Activity 120 (tests owed on PARTIAL lines dominate), channels 30, launch 10, triage bookkeeping 20 | 22 / 13 / 8 working days | 3 weeks |
| 2 | about 300: vocabulary and labels 40, Recipes window 60, Models window 70, image enhancement 35, shell 95 | 20 / 12 / 8 | 4 weeks (holidays) |
| 3 | about 280: Set Up 100, Compare 40, finder 50, caps 20, training engine 70 | 19 / 11 / 7 | 4 weeks |
| 4 | about 360: training window 60, search 40, export 30, shell and library 180, importer and undo 50 | 24 / 14 / 9 | 4 weeks |
| 5 | about 250: release 40, bugs and performance 110, tests 60, docs 40 | 17 / 10 / 6 | 4 weeks |

The planned lengths sit between the slow and the middle rate because the real gate is the owner's testing, not the
builder. If Phase 1 runs at the slow rate, every later date moves by about 9 working days; section 10's ETA view is
what would show that in the first week.

### 9.1 Re-estimated 2026-11-29 with the answers' added scope

The table above is the estimate of 2026-11-28. Two things changed.

**The rate.** One of the six slots rotates through the knowledge graph, canvas organise and read-any-hand (question
19), so five lanes work the phase: five sixths of 15 / 25 / 40 is **12.5 / 21 / 33** a day. Question 17 keeps a
spec's issues filed as soon as the spec lands, so the open count will keep rising with every spec; the work below
is counted by phase scope, and the ETA view's net rate has to be read per phase, not for the whole backlog.

**The scope.** About 380 more lines and issues, counted from the specs' tags on 2026-11-29 and rounded:

| Added | From | About | Goes in |
|---|---|---|---|
| Sharing two Macs to Beta (question 27) | `source/sharing-two-macs.md`: 82 lines not `[OK]` of 90 (77 `[PARTIAL]`, so mostly tests owed), 46 steps; 48 open issues in the three sharing milestones | 110 | Phase 2: 30; Phase 3: 40; Phase 4: 40 |
| Training on Hugging Face Jobs and a cluster, and the trainers question 5 names (questions 5 and 25) | `compute/jobs-and-fine-tuning.md` 72 not `[OK]`; `targets-and-connection.md` 41; `transfer-and-results.md` 40; `hpc-runner-acenet.md` 21. Beta for Hugging Face Jobs, Alpha for a cluster (built and tested once, not every line pinned) | 140 | Phase 3: 30 (spaCy and MLX vision trainers in the engine); Phase 4: 110 |
| The finder searches online for every model-running step (question 24) | 22 jobs need a model (`recipes/jobs.py`); the readers' search and the five steps in `STEP_SEARCHES` (`recipes/discovery.py`) go online today, so about 16 are added, each with a search, a "can run here" rule and a ranking | 30 | Phase 3 |
| The Research window to Alpha (question 28) | `ui/research-agent.md`: 50 lines not `[OK]`, 18 steps, 10 owner questions open | 60 | Phase 4: 30; Phase 5: 30 |
| The macOS 15 floor, no Intel standalone, Xcode Cloud on tags (question 26, the platform-floor answers) | `release/platform-floor-and-ci.md`: 37 lines, 28 steps | 40 | Phase 2: 25; Phase 5: 15 |

| Phase | Work | At 12.5 / 21 / 33 a day | Planned | Dates |
|---|---|---|---|---|
| 1 | about 330, unchanged | 26 / 16 / 10 working days | 3 weeks, unchanged | 1 – 20 Dec 2026 |
| 2 | about 355: 300, the floor 25, sharing 30 | 28 / 17 / 11 | 5 weeks (holidays) | 21 Dec – 24 Jan 2027 |
| 3 | about 380: 280, the finder 30, sharing 40, trainers 30 | 30 / 18 / 12 | 5 weeks | 25 Jan – 28 Feb |
| 4 | about 540: 360, training places and trainers 110, sharing 40, research 30 | 43 / 26 / 16 | 7 weeks | 1 Mar – 18 Apr |
| 5 | about 295: 250, research 30, the floor and Xcode Cloud 15 | 24 / 14 / 9 | 4 weeks | 19 Apr – 16 May |
| All | about 1,900 (it was 1,520) | 151 / 91 / 58 | 24 weeks (it was 19) | 1.0 on or about 23 May 2027 |

**The range for 1.0.** At the middle rate throughout, 91 working days and one holiday week end in mid-April, and a
week of release candidate makes it **late April 2027**. At the slow rate throughout, 151 working days end in early
July: **mid-July 2027**. The fast rate is not a bound: Beta asks two weeks in Alpha and Release two weeks in Beta,
and the owner's test lists gate every rung, so the calendar cannot shrink to 58 working days. **Planned: on or
about 23 May 2027.**

Phase 1 keeps its three weeks though that is now the middle rate, with no slack: its scope did not change, and its
relief is the one section 14 names (move Activity's `[PARTIAL]`-test backfill to Phase 2). Phase 4 is the long one
and the one to watch: it holds three areas climbing at once (training places, sharing, the shell) and starts a
fourth. If Phase 3 ends late, the first thing to give is the cluster's Alpha, which can ship in a 1.0.x build
without moving 1.0; that would be the owner's decision.

### 9.2 Re-estimated 2026-12-18: Phase 4 with every step

An estimate, not a count: no spec yet has lines for a student of any step but Read a Line, Find Regions and Names,
so the numbers below are sized from 3.6's table and will be replaced by the specs' own counts. Dates are not given;
since 2026-12-15 Alpha 1 has none, and 1.0a makes the landing rate the thing to move.

| Added to Phase 4 | Sized from | About (range) |
|---|---|---|
| The privacy fix (4.7, item 1) | one gate on two paths, with tests | 10 |
| A measure for every step (item 2) | `compute/correct-measure-distil.md` has 25 lines not `[OK]`; 18 steps have a measure declared or missing and not computed | 60 (40 to 80) |
| The loop as a recipe step (item 3) | `compute/distillation.md`, 49 lines not `[OK]`; part was already in Phase 3's "training engine 70" | 40 (30 to 50) |
| Three new student families: a detector beyond regions, a small MLX LLM or seq2seq model, speech (item 4) | a trainer, a set builder, a landing and a card each, as Kraken and YOLO have | 75 (60 to 100) |
| 15 steps on those families: teacher run, corrections reader, held-out set, sheet words, tests (item 4) | about 10 a step | 150 (100 to 200) |
| Beat Kraken: scoreboard, per-collection fine-tunes, ensemble, routing to a person (item 5) | `source/read-any-hand.md` holds part; the ensemble and routing have no spec; 0.5 (2026-12-21) adds an open vision-model adapter per script and hand beside Kraken (#8317) | 50 (30 to 70) |
| **All** | | **about 385 (270 to 510)** |

| | Work | At 12.5 / 21 / 33 a day |
|---|---|---|
| Phase 4 as estimated on 2026-11-29 | about 540 | 43 / 26 / 16 working days |
| Phase 4 with every step | about 925 (810 to 1,050) | 74 / 44 / 28 |
| The whole plan | about 2,285 (it was 1,900) | 183 / 109 / 69 |

**What it does to the milestones, as velocity.** The plan grows by about a fifth, and all of the growth is in Phase 4,
which grows by about seven tenths. At an unchanged landing rate every milestone from Beta 3 on moves later by the
added work divided by the rate: about 18 working days at the middle rate, 31 at the slow one. To hold Beta 3 and
1.0 where they were, the rate through Phase 4 has to be about 1.7 times what 9.1 assumed, or the rate over the whole
plan about 1.2 times. The rates of 9.1 are themselves assumptions the 2026-12-18 measurement did not meet
(1.0a: one step a train, about half the trains red), so the first number to watch is 1.0a's, landings per hour and
the share of green trains; this section's days are only as good as that rate.

Three things lower the cost without lowering the rate, and each is a choice:

1. **Start early where a measure exists** (4.7's order allows it): the privacy fix, the loop and the reader
   scoreboard need nothing from Phases 2 and 3, and entities can start when its score is computed. The phase
   `knowledge` already has entity lanes.
2. **Ship students step by step.** If Beta 3 asks for entities and modernization only, and the other 13 follow as
   badged steps when each passes its gate, Beta 3 carries about 160 of the 385 (the fix, the measures, the loop,
   the MLX text family, two steps) and moves by about 8 working days at the middle rate. That was question 54;
   the owner's answer of 2026-12-19 (0.2) ties no student to a release, so this choice is not taken.
3. **Capacity** (8.1) raises the rate only where checks or Swift builds are the measured limit; it does nothing
   for the owner's testing, which gates every rung.

### 9.3 Measured 2026-12-19: the pace, the remaining lines and the calendar

From the timeline review of 2026-12-19, read from `origin/integration`. It is re-measured weekly, and this section
is replaced each time; the rates, the counts and the dates below are that day's.

**The pace.** 30 landings a day is the measured average. 86 a day (3.6 an hour) is the target and has not been
held: 21 landings in 6 hours came on one night, 2026-12-19. The median train took 8 minutes, and between 45 and 95
per cent of trains were green on the days since 2026-12-14. The rates are per calendar day.

**How the lines were counted.** A remaining line is a spec bullet tagged `[GAP]`, `[PARTIAL]` or `[BROKEN]`, counted
by script over every spec under `specs/`: 1,875 lines are `[OK]` and 6,348 are not. About 4,390 of those are in
the eleven milestones below. `[PARTIAL]` is about 40 per cent of the remainder and is mostly tests owed; it is not
discounted. The 1,900 of 9.1 and the 2,285 of 9.2 were estimates that were never recounted, and this count replaces
them. A step is taken as 0.5 to 1.0 of a line (the owner's estimate), which by itself doubles the answer. Step
headings in the specs cannot be used: 9 of 2,149 are marked built, and many specs have no build order.

**How to read the weeks.** Every lane lands through one pool, so lanes set the order, not the total. A row's weeks
are the pool's time if that milestone had all of it, and the rows add up. The exception is the two Opus lanes (0.3,
row 7), which go at their own pace: about 4 steps a day each is a guess, and nothing has measured it.

| Milestone | Remaining lines | Steps, low to high | Weeks at 30 a day | Weeks at 86 a day |
|---|---|---|---|---|
| 0 Builder speed (1.0a): 9 of 13 items not landed. The `Builder` milestone's own 402 lines are not on the critical path | about 15 items | 8 to 15 | sets the rate; a guess of 1 to 2 weeks to reach 86 a day | the same |
| 1 Foundations, tier 1 (9 specs) | 148 | 74 to 148 | 0.4 to 0.7 | 0.1 to 0.2 |
| 2 Source model (9 specs) | 269 | 134 to 269 | 0.6 to 1.3 | 0.2 to 0.4 (its Opus lane: 5 to 10 weeks at 4 a day) |
| 3 Runner and Activity | 374 | 187 to 374 | 0.9 to 1.8 | 0.3 to 0.6 |
| 4 Segments | 320 | 160 to 320 | 0.8 to 1.5 | 0.3 to 0.5 |
| 5 Structured data and entity cards | 97 | 48 to 97 | 0.2 to 0.5 | 0.1 to 0.2 |
| 6 Knowledge graph and languages (the `kg` specs 573, the umbrella's parts 1 to 3 236; they overlap, and the consolidation will replace both) | 809 | 404 to 809 | 1.9 to 3.9 | 0.7 to 1.3 (the statements Opus lane: 5 to 10 weeks at 4 a day) |
| 7 Recipes and the Recipes window | 370 | 185 to 370 | 0.9 to 1.8 | 0.3 to 0.6 |
| 8 Training, step by step (458 spec lines, and 9.2's estimate of about 385 with no spec yet) | 843 | 422 to 843 | 2.0 to 4.0 | 0.7 to 1.4 |
| 9 Search, export, sharing, the shell and the rest of tier 7 (sharing is 138 lines, 130 of them `[PARTIAL]`) | 1,009 | 504 to 1,009 | 2.4 to 4.8 | 0.8 to 1.7 |
| 10 Research | 134 | 67 to 134 | 0.3 to 0.6 | 0.1 to 0.2 |
| **All** | **about 4,390** | **about 2,190 to 4,390** | **10.4 to 20.9** | **3.6 to 7.3** |

**Placed 2026-12-20 (0.4).** The issues of the owner's directions of 2026-12-20, by the milestone of the table above
they are worked in. The table's line counts are still those of 2026-12-19: these issues' spec lines are not in them.

| Milestone | Placed here on 2026-12-20 |
|---|---|
| 0 Builder speed and quality, beside every phase | the token-free test and benchmark system with 45 public ground-truth sets (#8272, which folds the engine benchmark #8263), measured engine profiling (#8275), ground truth for under-served languages (#8277), the disk sweep (#8274) |
| 1 Foundations | PyMuPDF removed for licensing (#4609) |
| 2 Source model | recipes read the source model: languages, Glottolog languoids, scripts and sign lists, several languages per source, "Look at the material" (#8276, its source-model half) |
| 3 Runner and Activity | the step audit (#8273), the page splitter (#8267), the PDF refusal and the setup and Start bugs (#8268, #8269, #8270), CPU as well as GPU for remote runs (#8292) |
| 5 Structured data and entity cards | the entity taxonomy built from `specs/kg/ontological-layer.md` (#7929, #7973, #7936) |
| 6 Knowledge graph and languages | the statements Opus lane, resumed |
| 7 Recipes and the Recipes window | recipes speak to the source model and reading guides per writing tradition (#8276, its recipes half); the Recipes window's Stages 1, 2, 3.1 and 5, approved to build (#7702 to #7717, the part that is not training); reading cards (#8293) |
| 8 Training, step by step | model choice, A/B and runtimes including provider batch and Hugging Face Jobs (#8278; also Phase 3, "Choose and compare"); the A/B and the Fine-tune and Distil screens (#7702 to #7717, the training part) |

**2026-12-20 and the next re-measure.** 2026-12-20 lost about 6 hours to a restart of the iMac and had 9 landings, so
it is not a day to read the pace from. The next weekly re-measure of this section is due 2026-12-26.

**Not counted, because no spec holds the lines yet.** The knowledge-graph scope of 0.3, row 6: the three layers,
every language from the source model's language registry, RDF and RDF-star with SPARQL, the Wikibase export
(FactGrid first), cited statements from outside the library, and AI interpretations shown and marked. Its size is
unknown until the step `kg-review-land` has consolidated the knowledge-graph, language, date and translation specs.
The plan of 2026-12-18 grew by a fifth in three weeks, and more growth is to be assumed.

**The calendar, from 2026-12-19.** It is when the spec lines end, not a release (0.3, row 5).

| Case | Rate | Steps a line | Days of work | The lines end |
|---|---|---|---|---|
| Low | 86 a day from about 2 January (a guess), about 45 a day before | 0.5 | about 26 | mid to late January 2027; with the holiday and the owner's testing, the end of January |
| | 86 a day | 1.0 | 51 | 8 February 2027; with the ramp, mid-February |
| | 30 a day | 0.5 | 73 | 2 March 2027 |
| | 30 a day | 1.0 | 146 | 14 May 2027 |
| High | 30 a day, and a fifth more scope | 1.0 | about 175 | 12 June 2027 |
| Middle | 30 to 60 a day, a tenth more scope | about 0.75 | | about April 2027 |

"On or about 23 May 2027" (9.1) sits inside the 30-a-day range and was never tied to a measured rate. Alpha 1 has
had no date since 2026-12-15, and `roadmap.yaml` no longer dates the phases before the last.

**Three risks to these dates.**

1. The backlog and the scope grow faster than they close: 442 issues opened against 171 closed in the 7 days to
   2026-12-19, 2,687 open. A fifth more scope moves the high date by a month.
2. 86 a day is a target, not a measure. Items 7 to 11 of 1.0a are still queued or next; if the rate stays near 30,
   the lines end between March and June.
3. Segments, the library, sidebar and search specs, the readers and the twelve explore specs have no build order,
   so their steps cannot be placed. The source model and statements lanes at about 4 steps a day take 5 to 10 weeks
   by themselves, so they, not the pool, date the foundation the rest stands on.

**"Training window".** Where the training rows of sections 2 and 9 say "training window", read the step's Inspector
in the Recipes window: training is per step (0.2, direction 4).

---

## 10. The roadmap as data the builder runs from

Today the pieces exist but are not joined: `build-order.md` (49 milestones in order, edited from the console by
`builder order`, `order.py`); `builder milestone` (`milestone.py`: a milestone's open issues as one cluster brief per
build-order step, a question for anything it cannot place; the console's `start-milestone` verb, `console.py:294`);
lanes already carry `milestone` (`queue.py:297`); the console has `/api/milestones` (`console.py:830`), `/api/progress`
(`spec_ok_series`, `:167`, the [OK] count of each spec over time) and `/api/release`; `[loop].only`, `lanes` and
`feed_milestones` are re-read every tick (`queue.py:2975`, `:3050`).

**The one new file:** `roadmap.yaml` (proposed, to sit beside `build-order.md`).

```yaml
phases:
  - id: phase-1
    title: Solid ground
    ends: 2026-12-20
    release: Alpha 1
    lanes: 6
    exit: "Run Find Regions, Find Lines and Read on 200 pages, quit mid-run, relaunch, it resumes; …"
    owner_tests: [ ... ]            # the list in section 12, by id
    graduates: {segment-editor: alpha, runner: alpha, activity: alpha}
    milestones: [source-model, segment-representations, recipes-run, activity, release-channels]
    document: ["manual: your-first-project", "video: core-loop-private"]
public:                              # what the site and manual may show
  - {phase: phase-1, theme: "Reading and correcting a page", quarter: "2026 Q4"}
```

The file exists (`docs/contributor_manual/specs/roadmap.yaml`). It has no `public:` block (question 30), and it has
`rotate:` (question 19) and `targets:` with `gaps:` (11.2, stage 1).

**Builder changes, as small steps in order** (each one landing):

1. **ETA and history view** (first, because the owner asked for it and it needs no other step). Data: the journal's
   landed rows; GitHub open and closed counts per milestone (already read for `/api/milestones`); the new History
   tab's DuckDB index. Method: for each milestone, phase and the whole 1.0 set, `remaining ÷ rate`, where the rate is
   net closes a day (closed minus opened) over a trailing 7-day and 14-day window, bootstrapped by resampling the
   days, shown as a **range: the 20th, 50th and 80th percentile dates**, never one date. When the net rate is zero or
   negative it says "not converging: N opened, M closed a day". Beside it, the history: open count per phase per
   day, landings per day split product / builder / spec, and the date each estimate was made, so a slipping
   estimate is visible as a line that moves right. Shows: a Roadmap page in the console, one line in the 15-minute
   status text, and `builder eta --json`.
2. `builder roadmap check`: reads `roadmap.yaml`; refuses a milestone that is in no phase, in two, or not in
   `build-order.md` or on GitHub; refuses a phase with no exit.
3. The loop takes `only` and `lanes` from the current phase when `[loop].from_roadmap = true` (a hand-named lane and
   the `owner-bugs` lane still run). The current phase is the first whose milestones have open issues.
4. `feed_milestones` restricted to the current phase: when a lane is free, `builder milestone <m> --enqueue` for the
   phase's first milestone with open issues, batching 3 to 5 issues a step (already its cluster rule).
5. Each lane and step row carries `phase` and `tier` (from `features.yaml` via the milestone), shown in the console
   and the status text.
6. The Roadmap page: per phase, open and closed issues, the [OK] share of its specs' lines (reuse `progress_view`),
   the owner's test list with ticks, the ETA range, and the drift against `ends`.
7. A graduation guard: `features.yaml` may not raise an area to Beta while its spec has `[GAP]` or `[BROKEN]` lines
   in its declared 1.0 scope or an open P0/P1 in its milestone; to Release without two weeks at Beta.
8. Release notes gain "Graduated in this build" per channel (the notes generator exists and is [OK]).
9. `builder triage` in bulk (section 11), each change a reason row in the journal.

---

## 11. The backlog to zero

**The numbers on 2026-12-19:** 2,687 open issues; 442 opened and 171 closed in the 7 days before, a net growth of
about 39 a day. The paragraph and the tables below are of 2026-11-28, and 11.1's estimates were never replaced by
a triage's counts.

**The numbers.** 2,235 open issues in 101 milestones (108 milestones exist); 235 in no milestone; 235 labelled
`needs-your-test`; 201 `needs-spec`; 37 `needs-your-decision`; 536 not updated since 1 November; 136 are spec build
steps filed as issues ("… Step N.M"). By label: 486 bugs, 334 features, 95 tasks, the rest unlabelled.

### 11.1 Triage first (estimates, to be replaced by the triage's own counts)

| Class | Estimate | How it is decided | What happens |
|---|---|---|---|
| Built, waiting for the owner | 235 (`needs-your-test`) | already labelled | moved onto the owner's daily test list. Closed only by the owner's tick (question 14): the owner's feedback on the list closes or reopens each, the manager reminds the owner of the ones waiting, and none closes by itself |
| Already fixed, or a duplicate | 250 to 350 | a landed commit cites it (`Fixes`/`Part of` with the behaviour now `[OK]`), or the title matches a closed issue, or its spec line is `[OK]` with a test | closed with the commit and the test named |
| Obsolete: superseded by a ruling or a spec | 150 to 200 | the feature it names was retired (modes, the old Settings panes, word readings, per-tier builds), or its milestone is a retired bucket | closed with the ruling or spec line cited |
| Belongs to a roadmap phase | 900 to 1,050 | its milestone or `spec:` label maps to a phase (11.2) | moved to that phase's milestone |
| After 1.0 | 450 to 550 | its milestone is in the After 1.0 set (11.2) | one milestone, `After 1.0`, keeping the `spec:` label |
| Builder and test harness | 150 to 180 | milestone `Builder`, the testing milestones | one track, one lane's worth at a time |

**Done by the builder, safely.** A `triage` lane runs `builder triage` in batches of 50. For each issue it writes a
**reason row** (issue, class, evidence: a sha, a spec id and tag, a duplicate's number, or a ruling's date) to the
journal and as a comment, then applies the change. Nothing closes without a row. The owner's rule "update issues,
don't close them" holds: where a residue survives, the issue is retitled to the residue and kept, with a comment
saying what was done; only an issue with no residue closes. Closes are reviewed by a second model on a 10 per cent
sample; any class it disagrees with is redone. The owner sees one page: counts per class, the sample, and an Undo
(reopen) for each batch. Anything the triage cannot place is a question, never a guess (the rule `builder milestone`
already follows). Two days of one lane.

**The inflow stays (question 17, answered no).** A spec's issues keep being filed as soon as the spec lands, so it
is visible what is coming. The proposal to file a step only when its phase starts is withdrawn. The open count
therefore rises with every spec, and "zero" is counted per phase (11.4), not on the whole backlog.

**Applied directly (question 15).** There is no read-only first pass: each close carries its reason comment with
evidence and the 10 per cent second-model review, and an issue with a residue is retitled and kept.

### 11.2 From 108 milestones to 13

GitHub milestones stay the spec-sized unit the builder reads (`milestone.py` finds a spec by its `> Milestone:` line),
so the merge is done in two stages: first the mapping in `roadmap.yaml` (no churn; the console groups by phase), then
the real merge once `builder milestone` selects by the `spec:<slug>` label, which several hundred issues already have.

**Stage 1 is done as data** (question 16): `roadmap.yaml`'s `targets:` lists, for each of the 13, its milestones and
its specs by path with each spec's milestone, and `gaps:` lists the milestones no spec declares (27) and the specs
whose milestone the table below does not list (50), each with a proposed home. No GitHub milestone was changed.
The table is updated for the answers: sharing (target 12) and the Research window (target 11) are due in 1.0 as
Beta and Alpha, so those two targets belong to phases now, and `remote-compute` moves whole into target 5 with
training on Hugging Face Jobs and a cluster. Keeping the Research window in target 11 keeps the count at 13; a 14th
target, `Alpha: Research`, is the alternative if the owner prefers it.

| Target | Takes (open issues today) |
|---|---|
| 1 `1.0 Segments and the page` | source-model 208, segment-representations 17, reader-view 29, preview-surface 25, preview-image-editing 9, preview-magnifier 5, reading-markup-annotations 11, reader-overlay-frame-identity 3, editable-reader 1, panes 8 |
| 2 `1.0 Run and watch` | recipes-run 66, activity 56, engine-startup-lifecycle 28, responsiveness 5, Sidebar & Launch Performance 8, Performance - Engine 18, Performance - SwiftUI 13 |
| 3 `1.0 Recipes` | workflows 55, workflow-node-config 12, recipe-designer 98, image-enhancement 8 |
| 4 `1.0 Models` | ai-settings 50, cloud-permission-and-spend 9, readers-measured 11 |
| 5 `1.0 Teach` | read-any-hand 21 (measurement), remote-compute 48, `HF`, `ACENet`, the training issues now in Later; new `training-window` |
| 6 `1.0 Shell` | affordances-and-commands (41 filed, #7121 to #7161), panes-workspaces 112, modes-to-panes 22, library-view-modes 80, sidebar-crud 41, menus-and-commands 16, UX - Mac 7, about 5, Keyboard Navigation 1, Library View 2, Inspector View 1, UX - Library & Reading Surface 2 |
| 7 `1.0 In and out` | importer 39, undo-trash-rollback 14, search 17, search-correct-and-fast 10, export-pipeline 15, export-roundtrip 4, historical-text-normalization 19 |
| 8 `1.0 Release and channels` | release-channels 6, release-and-versioning 12, version-and-contract-integrity 3, xcode-build-configs 4, App - Release & Distribution 3 |
| 9 `1.0 Quality` | Bugs - * (56), Lint 1, audited-action-layer 22, observable-data-layer 12, write-layer 7, transport-http-uds 14, test-environment-contract 29, ui-testing-strategy 22, ui-test-harness 16, code-organization 6, Testing Overhaul 2 |
| 10 `Builder` | Builder 80, Developer - Dev Experience 3 |
| 11 `Beta and Alpha: Knowledge and research` (was `Beta: Knowledge`) | research 44, new `research-agent`, kg-tables 45, kg-readable-representation 27, kg-entity-inspector 18, kg-enrichment 15, kg-confidence-and-provenance 12, kg-rendering 7, kg-store-and-query 5, kg-lenses 3, hermeneutic-layer 4 |
| 12 `Beta: Sharing and devices` (sharing two Macs is due in 1.0) | Sharing & Pairing 45, sharing-people-and-machines 2, Engine - Sharing 1, Engine - Onboarding 2, Engine - Embed iOS 10, iPhone 10 |
| 13 `After 1.0` | research-operations 14, people-and-lives 18, concepts-and-terms 17, reconstruct-the-record 10, explore 15, iiif 18, the cluster issues of remote-compute that are not training (by `spec:` label at stage 2), automation 3, applescript 2, docs-citations 6, Mac App Store 3, Later 9, cand 14 11 |
| triaged away | Next release 81, cand 16 12, (none) 235: each issue goes to one of the above |

### 11.3 Focus: swarm one phase

One phase at a time; within it, the lanes of section 7; each lane works its milestone through
`builder milestone --enqueue`, one cluster brief per build-order step, 3 to 5 related issues a step, one check per
batch, the phase's lanes ridden in one train. Six lanes. The `owner-bugs` lane takes whatever the owner reports,
batched 3 to 5, and is the only lane allowed outside the phase.

### 11.4 The burn-down

Re-measured 2026-12-19 (9.3): the burn-down starts from 2,687 open, growing by about 271 a week, and from about
4,390 spec lines not `[OK]` in the plan's milestones; no date for zero is planned to. The paragraph below is of
2026-11-29.

After triage, about 1,000 issues stood between 2026-11-28 and 1.0 (targets 1 to 9), plus the builder's 170. The
answers add targets 11 (the Research window's part) and 12 (sharing) and the whole of `remote-compute`: about 140
more open issues, and with the spec lines not yet filed, the 380 of 9.1. At five lanes' net 21 a day (12.5 to 33)
the phases of 9.1 follow, and 1.0 is planned for 23 May 2027. Zero means: zero open in the nine 1.0 milestones and
in the 1.0 scope of targets 11 and 12, zero in no milestone, and everything else in `Builder`, the rest of the two
Beta targets or `After 1.0` on purpose. Two answers bound it from outside the builder: a `needs-your-test` issue
closes only by the owner's tick (question 14), so the 235 waiting are cleared at the pace of the daily test list,
and new specs keep adding issues (question 17).

The console shows (step 1 of section 10): open count per phase over time as stacked lines; opened and closed per
day; the ETA range per phase and to zero; and the triage's class counts. The History tab is its data source.

---

## 12. Owner test lists (each phase ends with one)

**Phase 1 (Alpha 1)**
1. Import a folder of 200 page photos; the window is usable in under 2 seconds at the next launch.
2. Run the default recipe; in Activity expand Run → Step → File → Tool; the row being worked on is highlighted.
3. Quit mid-run; relaunch; the alert offers Resume; no twin job; counts continue.
4. Pause, Stop and Continue a recipe run; each does what it says within 5 seconds.
5. No spinner is left turning after the run ends, on any folder depth, after an engine restart.
6. Every one of #7111's 14 parts, by its number.
7. Draw a new region (#7034); boxes appear page by page during a run (#7115); set a line's orientation (#7108).
8. Select 3 lines, Run Step › Read on them with a chosen input reading (#7112); the new reading is listed and can be
   made current.
9. Settings › General: choose Alpha, relaunch, the About window says Alpha; choose Beta, the Dev-only surfaces go.
10. The triage page: 20 sampled closes, each with a reason you agree with.

**Phase 2 (Beta 1)**: the Recipes window opens on this project's recipe; a Step shows its Tool; a compound tool opens
on the canvas; no screen says workflow or chain; Find Words appears as an Alpha step with a badge; the Models &
Cluster window lists what this Mac can run with fit for every row; add a model by address; image enhancement from
all three doors; a fresh Mac on the Beta channel does Phase 1's list; the same build opens and runs on macOS 15.

**Phase 3 (Beta 2)**: Set Up on three new projects (print, a clear hand, a hard hand) proposes a recipe with reasons;
Compare on five pages with no corrections says "agreement"; after correcting 100 lines it shows CER and WER; Use
This changes the step and its name; a cloud reader asks for permission and stops at its cap; the finder returns a
reader for Spanish, Latin and one non-Latin script, each marked measured or unmeasured; the finder goes online for a
step with no online search today (Find Lines, for one) and lists what this Mac can run; on the Alpha channel,
share a library from one Mac and open it on a second.

**Phase 4 (Beta 3)**: Teach a reader on this Mac from 100 corrected lines, with a time estimate, pause and resume;
the card shows held-out CER beside the old reader; Use This and Undo; draw 30 regions and teach the region finder;
search for a word you corrected and find it; export a project and import it into an empty one with nothing changed;
send the same reader's training to Hugging Face Jobs with a cost shown before it starts, and it lands as a card;
teach the names step (spaCy) from corrected names; on the Alpha channel, train on a cluster and get the card back;
on the Beta channel, two Macs share a library, each sees the other's corrections, and quitting one loses nothing.

**Phase 5 (1.0)**: a clean Mac, the Release channel, the manual open beside it: follow the manual's first four
chapters and report every place the app and the book differ. On the Alpha channel: open the Research window, ask
the agent for a source, see a result card with where it is held and its licence, Accept one, and stop the agent.

**Every day (question 14):** the daily test list holds the `needs-your-test` issues built since the last one; a tick
closes an issue, a note reopens it, and nothing on the list closes by itself.

---

## 13. Questions for the owner

Each has a recommended answer; the plan was written to the recommendations. **All thirty were answered on
2026-11-28; section 0 has each answer.** The questions are kept below as they were asked; these were
answered otherwise than recommended, or with a change: 1, 4, 5, 11, 14, 15, 17, 19, 22, 24, 25, 26, 27, 28 and 30.

**Vocabulary**
1. Is a Tool allowed to be made of Tools (a compound tool), with a Step using exactly one Tool? **Yes** (3.3).
2. On screen, do we say "compound tool", or only "Tool" with "made of 3 tools" under it? **Only "Tool".**
3. The bar that runs several things over a selection: what is its unsaved chain called? **"Run steps…", and saving
   it makes a Recipe.**
4. Does Set Up keep "Stage" for a page that groups steps? **Yes, in Set Up only** (the windows spec's question 3).

**Trainable everything**
5. Is "every unit that runs a model is trainable" a 1.0 promise, or a rule each step meets when its trainer exists?
   **The second: 1.0 trains Read a Line and Find Regions; every other step says "cannot be taught yet" with its
   reason, as `DISTIL` already does.**
6. Must every model-running step have an error measure in 1.0, even untrainable ones? **Yes for reading and finding
   steps; names, statements and catalogue get precision and recall after 1.0 (#5545).**
7. Without corrected lines, may Compare show "agreement between readers"? **Yes, labelled "agreement, not accuracy",
   with a prompt to correct 20 lines for a first measure** (lower the 100-line floor to a stated small-sample range).

**Release and channels**
8. Is 1.0 as defined in section 1, with teaching as badged Beta inside it? **Yes.**
9. A public beta at Beta 1 (17 January)? **Yes, announced on the site only; no wider notice until Beta 2.**
10. What does the public download default to from Alpha 1? **Alpha until Beta 1, then Beta, then Release at 1.0.**
11. Nightly builds: do they keep publishing publicly? **Nightlies go to the Dev channel only; Alpha and Beta are
    promoted by hand from a nightly the owner tested** (this reverses the 2026-11-18 "every nightly is published
    with `--public`").
12. Apply the 2026-10-04 tier moves and add the missing areas to `features.yaml` now? **Yes, in Phase 1.**
13. Do recipe steps and tools carry tiers, with `check_recipe` reporting and Start skipping a hidden step? **Yes**
    (2.2).

**Backlog**
14. May a `needs-your-test` issue close by itself after 14 days in a Beta build with no reopen? **Yes, with a
    comment; the owner's tick closes it sooner.**
15. May the builder close "already fixed", "duplicate" and "obsolete" issues in bulk, each with a reason row and a
    10 per cent review? **Yes.**
16. Merge to 13 milestones (11.2), in two stages? **Yes.**
17. Stop filing a spec's steps as issues until its phase starts? **Yes.**

**Focus**
18. Six writing lanes and one spec lane, on one phase, until Alpha 1? **Yes; review the number on 20 December
    against the ETA view.**
19. Pause the knowledge-graph, read-any-hand product steps, canvas organise and the code audit now (section 8)?
    **Yes.**
20. Of the six Fable spec lanes: run `spec-seg-metadata` now, let the three already sent finish, hold
    `spec-research` and `spec-affordances`? **Yes; `spec-affordances` and `spec-view-choosers` report to the
    owner-polish session and file no build steps.**
21. Drop the Pro as a check runner? **Yes.**
22. Is the pane head wholly the owner's, with no builder lane on those files until the owner says? **Yes.**

**Scope**
23. Find Words in 1.0 as Beta; characters Alpha; strokes after 1.0? **Yes.**
24. Does the Models window search every step's models, or only reading, for 1.0? **Reading, Find Regions and Find
    Lines; other steps list installed and provider models without an online search.**
25. Training on a cluster or Hugging Face Jobs in 1.0? **No: this Mac only; Hugging Face Jobs stays Alpha.**
26. The macOS floor: stay on 26 for 1.0? **Decide from the `platform-floor` spec in Phase 5; assume 26.**
27. Sharing between two Macs: out of 1.0? **Out; Beta after.**
28. Research as its own window (2026-11-28): its spec lane waits until after 1.0? **Yes.**
29. Split `activity-pane.md` and `models-chains-and-projects.md`, and merge the segment and training specs (6)?
    **Yes, in Phase 1 and 2, one spec lane.**
30. The public roadmap on the site: themes and quarters, no dates? **Yes.**

Questions already open in specs that this plan depends on: the eleven in `ui/windows-models-recipes-training.md`
(1 and 2 answered 2026-11-28; 4 to 11 open, each with a recommendation there); the open questions in
`ui/canvas-organize.md` (paused); the layout question the `spec-app-search` brief was told to pose.

**Every step with a specialised model (asked 2026-12-18; 54 and 55 answered 2026-12-19, 56 to 59 open).** Numbered
after question 53 of `questions.yaml`. Each open one has a recommended answer; sections 0.2, 3.6, 4.7, 8.1 and 9.2
are written to the recommendations.

54. Which students must be in the 1.0 build? **Answered 2026-12-19 (0.2): all of them get a specialised model, and
    none is tied to a release ("it works steadily"); a student ships when it passes its gate.** The recommendation
    was entities and modernization in 1.0 and the rest badged.
55. Which steps come after entities and modernization? **Answered 2026-12-19 (0.2): "you go systematically". The
    order is 4.7.1's: entities and statements, then the steps with a computed measure, then by how often the step
    runs.** The recommendation was Correct, Translate, Find Lines, then one student family.
56. May a collection be marked "train on this Mac only", so that neither its training sets nor a Distil teacher's
    pages leave: Hugging Face Jobs and cloud teachers refused for it, local teachers and this Mac the only choices?
    **Yes, and a sensitive collection starts that way.**
57. Does "every single step" include the four steps `DISTIL` says have nothing to distil (Tie Text to Lines, Find
    Where Readers Disagree, Make a Vector, Check) and the 12 steps that run no model (3.6)? **No for those that run
    no model, for Find Where Readers Disagree and for Check; Make a Vector and Tie Text to Lines only when a
    project's scores show the chosen model is the limit.**
58. Xcode Cloud as paid overflow for Swift builds and tests: yes, and up to what monthly spend? **Not yet: only
    when the free GitHub runners' concurrency is the measured limit (1.0a, row 13), then with a monthly cap the
    owner sets.**
59. An Ultra Mac for local training on private archives and for Swift builds: buy it, and when? **Decide when the
    first MLX student (entities or modernization) has a measured training time on the current Macs; before that the
    need is not measured.**

---

## 14. The next 48 hours

Stale: these are the 48 hours after 2026-11-28. What is next now is 1.0a's track, then `specs/build-order.md`.
The next steps from 2026-12-01 are at the end of section 1.0. Kept as written on 2026-11-28. Item 8's read-only first pass was dropped by question 15's answer, and item 7 is the
step that made the 2026-11-29 update.

**Today, Saturday 28 November**
1. The owner reads sections 1, 3 and 13 and answers what they can; unanswered questions take their recommendations.
2. Manager: set `[loop].lanes = 6`; cut `only` to `seg-draw`, `seg-finish`, `seg-inspector`, `runner-reliability`,
   `activity`, `launch`, `app-bugs`, `spec-seg-metadata`; pause the lanes in section 8; hold the two unsent spec
   lanes; take the Pro out of `[check].remote`. Let what is in a train land.
3. Remove the stale parked briefs for closed issues from `seg-finish` and `seg-hang`; make #7111 one step with the
   a, b, c slices folded in and parts 11 to 14 added as a second batch.
4. Queue, in order, behind the running steps: `app-bugs` `swift-base-reds-1` (unblocks every train);
   `activity` #7118 with the engine's tool level first; `activity` #7119 as "one source: the engine's tree";
   `runner-reliability` #7112.
5. Tonight's nightly is the build for section 5's test list.

**Sunday 29 November**
6. One builder step: the ETA and history view (section 10, step 1).
7. One spec step (Fable): write `roadmap.yaml`, apply the vocabulary answer to "The words" in
   `windows-models-recipes-training.md`, `recipes-window.md`, `recipe-designer.md`, `workflows.md` and
   `activity-pane.md` (decision 2), and add the channel UX lines of 2.3 and the step and tool tiers of 2.2 to the
   channels spec. No code.
8. Start the `triage` lane on its first 200 issues, read-only: it proposes classes and reason rows and changes
   nothing. The owner reviews the page.

**Monday 30 November**
9. With the owner's yes on question 15, the triage applies its first batches.
10. Start the `channels` lane: `features.yaml` rows and moves; the Settings popup; the run-time tier.
11. The owner tests section 5's list on the 28 or 29 November build and reports; reports go to `owner-bugs` in
    batches.
12. First ETA reading: Phase 1's range against 20 December. If the 50th percentile is past 3 January, cut Activity's
    PARTIAL-test backfill from Phase 1 to Phase 2 and say so.

---

## 15. Spec coverage: deleted `agent-work/` files and code

`code-audit-2` landed on 2026-11-28 in 15 commits under #115: 429 paths ever existed under `agent-work/`, 6 remain,
about 205 were deleted in this cleanup. Its one "folded" output is
`docs/contributor_manual/design/carried-from-working-notes.md` (398 lines, about 20 findings), which says of itself
"nothing here is a behaviour line", plus four small spec edits. This audit read about 45 of the deleted design, spec,
plan and review files and checked about 25 against the specs by search. No DONE table was found in the journal, so
the commit messages were taken as the worker's claim. "Inferred" means a search found no home; the spec was not read
in full. This is a list only; no spec was written. It overlaps `code-audit-2` by design: that lane decided what to
delete; this checks its "already superseded" verdicts.

**Verdict.** Most deleted files are covered or truly obsolete. The claim is weak where the file held a security or
contract decision rather than a layout.

### 15.1 Decisions with no spec home, or a partial one

| # | Area | Deleted file (under `agent-work/`) | Commit | The decision or design | Spec it should go in | Phase |
|---|---|---|---|---|---|---|
| 1 | Sharing | `superpowers/specs/2026-07-14-sharing-always-on-design.md` | 7bb7f4de76 | Sharing is always on with no enable toggle; whole libraries only; "Share this library" is one action that does its own setup; an empty share set refuses connections; the two owner rows merge | `transport/multiuser-always-on.md` (owner resolution is there; "whole libraries only" and the one action are not) | after 1.0 |
| 2 | Sign-in | `superpowers/specs/2026-07-14-keychain-and-share-sheet-design.md` | 3dbab6748b | A synced enrolment secret mints per-device tokens; per-device revocation survives; invitations weighed against a co-present QR code | `transport/ios-sign-in.md` (partly) | after 1.0 |
| 3 | Sandbox | `superpowers/specs/2026-07-13-mac-app-store-sandbox-research.md`, `…-mas-sandbox-spike-result.md` | 836cfbfcbc | The sandboxed engine inherits the app's sandbox; the library folder is handed over by security-scoped bookmarks; one app, two as the fallback | `harness/release-and-versioning.md` or the channels spec (today it lives only in an entitlements file's header) | 5 |
| 4 | Libraries | `specs/library-location-grants-and-keychain-states.md` | b6e91e7476 | A library may be anywhere; a folder grant is minted only from a panel the person used; three keychain states | `harness/engine-startup-lifecycle.md` (inferred: no line says "only from a panel"; #7076 and #7092 just fixed bugs in exactly this) | 1 |
| 5 | Reader | `superpowers/specs/2026-07-14-reader-view-audit-and-design.md` | 3dbab6748b | Seven answered questions, among them: the Reader's transcript is read-only, no split inside one pane, a windowed transcript for very large folders | `ui/reader-view.md` (inferred) | 2 |
| 6 | Navigation | `superpowers/specs/2026-07-12-navigation-system-design.md` | 836cfbfcbc | One serialisable Location (document, page, box, statement, entity, surface), one resolve route, the MCP reveal tool | `ui/panes-workspaces.md`; the code exists (`LocationService.swift`, the MCP tool) with no spec for its contract | 2 |
| 7 | Recipes | `specs/2026-07-16-paleography-transcription-workflow.md` | b6e91e7476 | Models check each other, never themselves; disputed spans go to a stronger model; zooming in as the accuracy lever | `ui/workflows.md` (partly); it is the first worked example of a **compound tool** and belongs in the vocabulary spec | 2 |
| 8 | Knowledge | `specs/ontology-owning-library-plan.md`, `specs/global-library-scope-sweep.md` | b6e91e7476 | A window's views read the window's library, never the reserved global one (a bug met four times) | a rule in `ui/panes-workspaces.md` (inferred: no such rule found) | 2 |
| 9 | Maps | `specs/map-lens-needs-coordinates.md` | b6e91e7476 | The map had nothing to plot because the geocoding step was missing; the offline gazetteer is tiny | `source/maps-and-georeference.md` (inferred) | after 1.0 |
| 10 | Data model | `plans/datasets-and-records-spec.md` | b6e91e7476 | Structured data through prototypes and attributes; a first draft with new record types was rejected | `source/structured-data.md` (not verified that the rejection is recorded) | after 1.0 |
| 11 | Settings | `superpowers/specs/2026-07-13-settings-typography-ia-design.md` | 3dbab6748b | Settings laid out anew; reader and editor typography | `ai/ai-settings.md` has one sentence; no Settings spec owns typography (inferred) | 4 |
| 12 | Affordances | `superpowers/specs/2026-07-14-ux-critique-toggles-and-pairing.md` | 7bb7f4de76 | An audit of every Settings toggle and an inventory of places the UI silently shows nothing | the `spec-affordances` lane's spec: hand it this file | now (input to owner-polish) |
| 13 | Search | `plans/SEARCH_PLAN_2026-08-19.md`, `plans/search-s2-implementation-plan.md` | b6e91e7476 | The staged search plan | `ui/search.md` cites a plan; per-stage decisions not verified: hand both to `spec-app-search` | 4 |
| 14 | Import | `design/legacy-10-import-review.md` | 772a64cbb2 | Importing an old archive in place without copying it (the file names private research material: path only) | `importer/importer.md` (the in-place case not verified) | 4 |

Rows 1 to 6 are the strongest candidates for `[GAP]` lines. Rows 12 and 13 cost nothing: the two spec lanes already
running should be given the deleted files as sources.

Covered, as a sanity sample: feature gating → `harness/release-and-versioning.md`; the image-editing design →
`ui/preview-image-editing.md`; edit states as renditions → `source/image-enhancement.md`; the Kraken segmenter
evaluation → `ai/local-runtimes.md`; the cluster connection plan → `compute/hpc-runner-acenet.md`; the sidebar review →
`ui/sidebar-crud.md`; the Inspector's tabs → `source/panes.md`; the engine package layout →
`harness/code-organization.md`.

### 15.2 The eight deleted code files

| File | What it was | Now |
|---|---|---|
| `experiments/kraken/kraken_segment.py` (123 lines) | Kraken's neural segmenter run in a scratch environment, dumping each line's baseline and polygon with the pixel frame it was measured on | **In the product**: Kraken is the default line finder (`recipes/regions.py`, `llm/kraken_runtime.py`). The "every box names its frame" rule is `ui/reader-overlay-frame-identity.md`. Nothing lost |
| `experiments/kraken/RecognizeDocuments.swift` (151 lines) | The newer Apple document-structure request (lines, paragraphs **and words** as containers), which only Swift can call | **In the product**: `fichero-server/bin/fm-bridge/FmBridge.swift`, `media/ocr_geometry.py`, `ai/local-runtimes.md`. Whether its **word** containers are stored as word segments was not verified; if they are not, it is a second word-box producer for print, beside the reader's cuts. Give this to `spec-seg-metadata` |
| `experiments/kraken/overlay_report.py` (296 lines) | Kraken lines drawn beside Apple Vision boxes and scored on the same pages (it recorded Vision returning 403 "lines" for 966 words on one page) | **Partly lost**: the comparison lives on as Compare Readers; the scored, drawn overlay as a repeatable check does not. It is the natural test for Find Lines' missing measure (4.7). Put a line in `source/readers.md` (milestone `readers-measured`), Phase 3 |
| `bbox-lab/lab2.py` (909 lines) | Five experiments on Apple Vision boxes: known text fed into the geometry merge; re-reading each line on an enlarged crop; overlapping strips; a sweep of request settings; clustering word boxes into lines | **Partly in the product**: text-guided alignment is `media/geometry_merge.py` and Tie Text to Lines. The enlarged-crop second pass and the strips have no spec line (inferred from a search of `segments-and-geometry.md` and `readers.md`); their measured results went with the file. One `[GAP]` line each in `source/readers.md` if the numbers still matter; otherwise record that they were tried. Its docstring names private research material |
| `specs/lance-ext-migration/*.draft.py` (4 files) | A drafted move of vector search from the LanceDB client to DuckDB's Lance extension through the one connection, with an idempotent rebuild and a parity test, gated on a go/no-go | **Not done and not specified**: `db/__init__.py` still imports `lancedb`; `OPEN-QUESTIONS.md:56` records only that LanceDB is derived data. The decision (do it, or not) has no home. One question in `kg/kg-store-and-query.md` or `ui/search.md`; after 1.0 unless search correctness needs it |

**For word, character and stroke boxes:** nothing in the deleted experiments produced strokes or characters. The
experiments' lasting findings are that Apple's older request fragments handwriting into false lines (so it is a
print-only line finder, which the product already assumes) and that the newer request returns word containers. Word
boxes for handwriting come from the reader's cuts (3.7); for print, the newer Apple request is the candidate.

### 15.3 In the roadmap

"Write the missing specs" is one spec-lane step per phase, never a lane of its own: Phase 1, rows 4 and the Apple
word-container question (into `spec-seg-metadata`); Phase 2, rows 5 to 8; Phase 3, the line-finder measure; Phase 4,
rows 11, 13, 14; Phase 5, row 3; after 1.0, rows 1, 2, 9, 10 and the vector-store question.

**Missing from the map (2026-12-19).** Section 16 and `roadmap.yaml`'s `targets:` did not name the umbrella spec's
parts 2, 3 and 4 (`kg/entities-things-and-places-2-views-and-automatic.md`,
`-3-places-evidence-linked-data-rights.md`, `-4-build-order.md`, the last being its build order); `targets:` names
them now. The one language spec is the draft `knowledge/kg-all-languages.md` (#8183; 0.2), which `targets:` does
not map yet; no date or translation spec exists as a file (`source/languages-scripts-signs.md` is the nearest).
Those specs, and the knowledge-graph scope of 0.3, row 6, are the step `kg-review-land`'s to consolidate; this plan
does not repeat that work and will name the consolidated spec when it lands.

---

## 16. The spec plan: which spec covers what (was `specs/SPEC-PLAN.md`)

This section was `specs/SPEC-PLAN.md` until 2026-12-01, folded here so there is one plan; the spec paths are under
`specs/`, and the order of work is section 1.0, not this list. The specs exist to be built against and tested against:
get the spec right, then implement it, test it against the spec, then update the issues, milestones and the reference
manual. This section is the map from the roadmap (`research-pipeline.md`) and the maintainer's programme of
2026-10-03 to the specs. It names, for each part, the spec that owns it, how far it is built, and
the specs still to write, in the order to write them.

Status words: **built** (behaviours mostly [OK]), **partly built**, **specced** (DRAFT, mostly
[GAP]), **no spec**.

### The pipeline, stage by stage

| Stage | Owning specs | Status | Gaps to spec |
|---|---|---|---|
| 1. Ingest and storage | `importer/importer.md`, `importer/capture-and-clip.md` (clips, phone photographs and the research agent's captures as one audited action; DRAFT 2026-12-01), `source/iiif.md`, `source/synced-folder.md`, `source/formats-and-training.md` | partly built; IIIF by reference specced | none new; IIIF by reference to build |
| 2. Layout and segmentation | `source/image-preparation.md` (the Set Up step: find the page, split at the gutter, turn, blanks, check and correct, detectors and their training, time before Start; DRAFT rewritten 2026-10-29, #5382), `source/image-enhancement.md` (the ported OpenCV pixel steps as renditions; stains, ruling, show-through, versos, prompt fragments, the working rendition; DRAFT 2026-10-26, #6185), `ui/preview-image-editing.md` section T (the editor's tools, one icon each, on the picture; 2026-10-29), `source/segments-and-geometry.md`, `source/segment-editor.md`, `source/languages-scripts-signs.md` (direction), `source/maps-and-georeference.md` | partly built | **hand and style classification before reading** (a job in the registry; see `source.hand.*` in `readings-and-apparatus.md`): add as a job, no new spec |
| 3. Reading the text | `source/models-chains-and-projects.md` (jobs, recipes, tiers, bake-off), `ai/local-runtimes.md`, `source/readings-and-apparatus.md`, `source/languages-scripts-signs.md` (MUFI, declared signs) | specced; runtimes partly built | none new |
| 4. Cleaning and post-correction | `source/historical-text-normalization.md`, `source/readings-and-apparatus.md` (editorial facts), `source/formats-and-training.md` (TEI) | partly built | **character-level post-correction** (ByT5-class) as a job, with its A/B; add to the registry |
| 5. Entities, relations, time, place | `kg/*`, `source/historical-text-normalization.md` (dates), `explore/time.md`, `explore/place.md` | partly built | **project gazetteer and canonical name list** (see below) |
| 6. Grounding and maps | `source/maps-and-georeference.md`, `kg/kg-enrichment.md` | partly built | Wikidata and gazetteer enrichment at project level (below) |
| 7. Curation and editing | `source/segment-editor.md`, `ui/segment-editor.md` (the tools: merge, knife, reassign, marker, paintbrush, outline from baseline, order, word and character cuts; DRAFT 2026-11-13), `source/line-editor.md`, `source/editable-reader.md`, `safety/*` | partly built | none new |
| 8. Model adaptation | `compute/distillation.md` (the ONE loop for every recipe step: teach, correct, train, evaluate, run anywhere, publish; rewritten 2026-11-19), `compute/jobs-and-fine-tuning.md` (the job, the trainers, publishing), `compute/training-and-evaluation.md` (the sheet, the scorers, the A/B), `ui/models-and-compute-window.md` (its UI, the Models and Cluster window), `compute/remote-compute.md` | partly built for reading a line; specced for the other steps (`reviews/2026-11-19-distil-every-step-review.md`) | **the projects harness and the improvement loop** (below) |
| 9. Knowledge and search | `kg/*`, `ui/search.md`, `explore/meaning.md`, `explore/networks.md` | partly built | graph embeddings as proposals: fold into `explore/networks.md` |
| 10. Natural-language generation | `kg/kg-readable-representation.md` | partly built | **summaries that show, not tell** (below) |
| 11. Publishing | `export/exporter.md`, `source/iiif.md` (published folders, static), `source/synced-folder.md` | partly built | **a public family-history site from a regional archive** (below) |

Running all of it: `ui/activity-pane.md` (one job model, the workflow runner inside
it, automatic reprocessing), `ai/local-runtimes.md` (how each model runs), and the recipe and
onboarding sections of `source/models-chains-and-projects.md` (what runs, chosen how). These
three are one connected set and are built together.

Three windows on one layout (DRAFT 2026-11-27, the owner to approve): `ui/windows-models-recipes-training.md` (the shared
layout, the words Recipe, Step and Tool, the owner's open questions), `ui/models-and-compute-window.md` (Models & Cluster),
`ui/recipes-window.md` (Recipes: workflows leave the main sidebar) and `ui/training-window.md` (Training).

### Coverage against the maintainer's pipeline list (checked 2026-10-06)

The maintainer's eleven-stage list (ingest; layout and palaeographic classification; tiered reading
with MUFI/TEI and distillation; post-correction and structure; entities, relations, time, place;
grounding and maps; curation; model adaptation; knowledge, vectors, graph completion and GraphRAG;
generation; static publishing) was checked bullet by bullet against the specs and the job registry.
Almost every bullet has a home above; most are partly built. The recipes catch it through the job
registry (`recipes/jobs.py`, 31 jobs) and the guided path (`source/models-chains-and-projects.md`):
every step can be distilled from a frontier teacher, checked, fine-tuned locally or on Hugging
Face / ACENET, measured, and used, on an 8 GB M1 (`compute/jobs-and-fine-tuning.md`, "Models in
memory"; `compute/distillation.md`, "Best practice").

Built today: Kraken lines; page and line reading by cloud and local models; spaCy + LLM names; regnal
years; the KG in DuckDB with rdflib / JSON-LD / Turtle; PyKEEN link prediction; hybrid full-text +
vector search (LanceDB); Parquet export; the 11ty site; checking by person or model; CER (four
policies); Allmaps georeference annotations; Nominatim geocoding.

The gaps, most important for the goals first:

| # | Gap | Issue | Home |
|---|---|---|---|
| 1 | Hand and script detection before reading | #5456 | a `detect-script-and-hand` job; `recipe.distil.script-and-hand-routed-per-region` |
| 2 | Corrections trigger retraining (the closed loop) | #5404, #5337 | `compute/distillation.md`, `compute.tune.adopted-by-the-recipe` |
| 3 | Tiered and cascade routing by confidence | #4948, #5338 | `source.recipe.reader-tiers`, `distill.cascade.*` |
| 4 | Coreference ("su merced") | #5541 | a `resolve-references` job or `kg/coreference.md` |
| 5 | Feast days and liturgical dates | #5542 | `source.date.*` |
| 6 | Character-level post-correction (ByT5-class) | #5543 | a `correct-characters` job with its A/B |
| 7 | Page furniture, entries, logical structure | #4927, #4949 | `source.segment.furniture`, `source.job.split-into-entries` |
| 8 | Archive-scale ingest and storage backends | #5544, #5540 | `source/iiif.md`, `source/synced-folder.md` |
| 9 | ACENET / Slurm training and reading | #5238, #5457 | `compute/targets-and-connection.md` |
| 10 | F1 and WER as measured behaviours | #5545 | `distill.eval.*` |
| 11 | Money and institutions as typed entities | #5546 | `kg/kg-tables.md` |
| 12 | Map warping in the app | #1755 | `source.geo.map-view-georeference-overlay` |
| 13 | CIDOC-CRM mapping | #1678 | `kg.enrich.ontology-layer` |
| 14 | Image-patch vectors, federated SPARQL, apparatus and collation, network prose, lemmatisation, crowd transcription, GraphRAG | #5547 | as listed in the issue |

Named tools Fichero does not plan to embed, with what it uses instead: LayPa and LayoutLM (Kraken,
YOLO planned); PyLaia and Calamari (Kraken); BookNLP (spaCy); GLiNER and NuExtract (LLM jobs, distilled);
GeospaCy (Nominatim and the gazetteers); JiWER (the engine's own CER); Leaflet and MapLibre (MapKit);
PostGIS (DuckDB Spatial, planned). Allmaps and Mapwarper are exchanged with by file, not embedded. Any
of them can enter as a candidate through discovery (#5519) and be measured in the bake-off (#5533).

### The programme beyond the pipeline

**Onboarding is the user manual.** Each setup step explains itself from the job registry, and the
same text is the manual's page for that step (`source.onboard.*`, "What onboarding teaches"). The
maintainer's step document (Mellel, to come) sets the order. Build next.

**Specs to write, in this order:**

1. **Projects harness and the improvement loop** (`~/code/fichero-projects/SPEC.md`, its own
   private repository). Fichero as the harness for real projects that train models: a notebook corpus
   with its notebooks (one hand, about 400 pages, a Qwen-VL transcription to correct) and the
   a handwritten diary (one hand) first; then a regional court and civil archive (damaged, many hands, 1870s to 1980s);
   Spanish hands from the twenty-first century backwards. The loop:
   1. a frontier model drafts ground truth;
   2. a person checks it in Fichero;
   3. small models (Kraken lines and text, YOLO regions, a small Qwen-VL with LoRA, spaCy) train;
   4. they are measured by character and word error rate against the checked pages;
   5. the winners become recipe steps;
   6. good ones are released on Hugging Face as part of Fichero.

   Training is proven on Hugging Face Jobs first, so it is known to work reliably, then on
   ACENET; and as much as possible runs locally (fine-tuning YOLO and Kraken inside Fichero on a
   16 GB Mac). The loop also improves Fichero itself: every defect a project hits becomes an
   issue against the specs here.
2. **Catalogue entries that show, not tell** (DRAFT written 2026-10-03: `source/cataloguing.md`, with item 3). Today's catalogue text is too long and analyses.
   Wanted: the facts of each item (what, who, when, where, extent) from its metadata fields and
   claims, with no AI interpretation. Fold into the cataloguing spec (#5365, prototypes).
3. **Cataloguing and metadata on prototypes** (#5365).
4. **Project gazetteer and canonical names** (DRAFT written 2026-10-03: `kg/project-gazetteer-and-names.md`, #5380). One project-level gazetteer and one canonical name
   list, as good as the evidence allows, enriched from Wikidata and the gazetteers in
   `kg/kg-enrichment.md`, every enrichment a claim with its source, kept apart from what the pages
   say.
5. **Better natural-language summaries.** Written from claims with their sources, in plain prose,
   showing what the record says (`kg/kg-readable-representation.md`); measured by readers.
6. **The agents: MCP and the in-app agent.** Clean up and test the MCP surface used by Claude and
   other external agents, and the in-app agent (an external agent through the same audited
   actions is the likely path; a vendor's licence decides what can be embedded).
7. **The public archive site** (DRAFT written 2026-10-03: `export/public-site.md`, #5381). A public, searchable site from a regional archive for people
   there to look for family history: names, places, dates, the page images by IIIF, built by the
   publishing stage, with rights and consent respected (`source/rights-and-access.md`).

### How a spec moves

DRAFT (written, reviewed against the code) → reviewed by the maintainer → APPROVED with a filled
test matrix → built and tested against it → issues closed as each behaviour turns [OK] → the
reference manual updated (`docs/reference_manual`), and the user manual through onboarding.
