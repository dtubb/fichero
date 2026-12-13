# Source Model — The processing model: recipe, step, tool, what each makes, and how each is named — Design Spec (#6052)

> Milestone: recipe-designer
> Manual: TBD — a "Recipes, steps and tools" section in the Projects part: what a Recipe, a Step and a Tool are; what a
> step's ingredients and instructions are and what it makes; how a step and a run are named from the project's
> language, script and targets; what a page holds when its recipe is done; and what each row of Activity says.
>
> Design-led (Testing Constitution). **Status: DRAFT, written 2026-12-13 — not approved; the owner approves.** Asked
> for by the owner on 2026-12-13 (paraphrased): one canonical spec and system for recipes, steps, tools, ingredients
> and naming, the taxonomy of what steps make, the entity taxonomy and the node system, tied into the source model,
> with buildable steps that leave the recipe designer working. Facts read from the code at 49a897ff0e.
>
> **Owns / Does not own.** This spec OWNS, and is the only place that defines:
> the words Recipe, Step, Tool, Instructions, Ingredients and Makes and the words never shown (section A); how a step
> relates to a saved graph, a node and a tool (section B); the table of what each step makes, by kind, level, language
> and script (section C); how what a step makes meets the entity taxonomy (section D); what a source holds when its
> recipe is done (section E); how a recipe, a step and a run are named from Set Up's and the designer's choices
> (section F); Normalise per language and script (section G); and the rule for what each row of Activity is named
> (section H). It does NOT own, and points to: Set Up's pages and the ranking of models (`recipe-designer.md`,
> `wide-onboarding.md`); the recipe file and the job registry (`models-chains-and-projects.md`, `source.recipe.*`);
> reading kinds and levels as stored (`readings-and-apparatus.md`, `source.reading.*`); the segment store
> (`source-model.md`, `segments-and-geometry.md`); the entity types, mentions and statements
> (`../kg/kg-entities-and-statements.md`); the canvas and a tool's fields (`../ui/workflows.md`,
> `../ui/workflow-node-config.md`); the tool catalogue (`recipe-tools.md`); the Recipes window
> (`../ui/recipes-window.md`); a run (`recipes-run.md`); the Activity pane (`../ui/activity-pane.md`); languages and
> scripts as facts of a source (`languages-scripts-signs.md`). Each of those keeps its own behaviours and a one-line
> pointer here for the definitions.
>
> Tags: [OK] built · [PARTIAL] exists in part · [GAP] not built · [BROKEN] built, wrong.

## Questions only the owner can decide

Seven are open. Each has a recommended default, and the sections below are written to that default, marked "pending
owner ruling (Processing question N)" where it matters, so a ruling is a one-line edit. Questions 1 to 3 were questions
10 to 12 of `recipe-designer.md` (the design review of 2026-12-10) and are asked here once.

1. **The rename table.** Is the column "Name everywhere" in section F right, row by row? Three rows are new words and
   not only a change of case: "Write As Written", "Make Searchable" and "Translate into <Language>".
   *Recommended default:* the table as written.
2. **Pages and steps.** Set Up's pages (Read, Names) and the steps on them (Read Each Line, Find Names) are two sets of
   names. Does a run say the step's name or the page's? *Recommended default:* the step's; a run is of one step and a
   page can hold several.
3. **Where a saved graph's and a Tool's name may show.** *Recommended default:* in two places only, the Recipes
   window's editor and the detail of a run (Activity's Tool rows and the Details of a step); never as a row's, a menu
   item's or a header's name.
4. **The recipe's own name.** Is the rule of section F right (languages, material, the hand or script when it is not
   the language's usual one, then the targets), and may a person rename it? *Recommended default:* yes to both; a
   renamed recipe keeps the person's name.
5. **The run's row in Activity.** Does it show the recipe's name alone, without the words "Run the recipe:" before it?
   *Recommended default:* yes; what it ran on is the second line.
6. **A level the script has no profile for.** Does Set Up hide it, or show it dimmed with the reason?
   *Recommended default:* dimmed, with one sentence saying no profile for this script defines it yet.
7. **Transliteration.** The step is called "Translate, transliterate or normalise" and nothing in a recipe makes a
   transliteration. Is it a target to build, or does the name drop the word? *Recommended default:* the long name
   goes (each run is named by its target); transliteration is a row of the table in section C marked not built, with
   its own step when it is built.

## Intent (the design)

A person sets up a project by saying what the material is and what they want from it. From those answers Fichero
writes a recipe. Everything the person later sees about that recipe is said in the same few words, and every name is
made once, from those answers, and kept in the recipe: the recipe's name, each step's name, each run's name, what a
step takes in and what it makes. Nothing on any screen is named after the internal graph that carries a step out, and
nothing in a name, a default, a prompt or a rule assumes a language or a script the person did not choose. A person
with German letters in Kurrent who wants English, a person with an Arabic manuscript who wants French and a person
with an English typescript who wants no translation each read their own languages in their own recipe and in Activity.

The same answers say what the project will hold when the recipe is done. Each step makes a named thing of a known
kind: lines, a reading at a level, a translation in a language, names, statements. The table of those things is
written once, here. The designer reads it to say what a step makes; the run reads it to know when a page is done; the
Reader and the Inspector read it to label what they show; the knowledge graph rests on it.

It lives in the engine's recipe code (`fichero-server/src/fichero_server/recipes/`: `assemble.py`, `start.py`,
`jobs.py`, `stages.py`, `answers.py`, `names.py`, `review_profiles.py`, `done.py`, `runner.py`, `seed/topics.yaml`),
the tool registry and the saved graphs (`fichero-server/src/fichero_server/workflows/registry.py`,
`fichero-server/src/fichero_server/resources/default_workflows/`), the reading model
(`fichero-server/src/fichero_server/models/readings.py`) and the job tree
(`fichero-server/src/fichero_server/execution/jobs.py`). The app composes no name: it shows what Fichero Server
serves (`fichero/fichero/Views/Activity/`, `fichero/fichero/Views/Onboarding/`).

## Prior art / best practices (don't invent from scratch)

- **TEI and the levels of a transcription.** TEI keeps the reading as written beside its expansion and regularisation
  (`<choice>` with `<abbr>`/`<expan>`, `<orig>`/`<reg>`) and a translation as a parallel text with its own
  `xml:lang`. Adopted: a level is a property of a transcription, a translation is a reading of its own kind with its
  own language, and none replaces another (`readings-and-apparatus.md`, `source.reading.levels`).
- **BCP 47, ISO 639-3, ISO 15924 and Unicode CLDR.** A language is a tag, a script a four-letter code, and the usual
  script and the name of each come from the registries. Adopted as built (`recipes/names.py`): every language and
  script name on a screen comes from there, so no list of languages is written by hand.
- **Transkribus and eScriptorium.** Both name a job by what it does to the page (layout analysis, text recognition)
  and name a model by its training data. Adopted: a step is named for what it does for the person. Done differently:
  the engine or model family is never part of a step's name.
- **CIDOC-CRM and the factoid model.** A person, place or event is an entity; what a source says about one is a
  statement that rests on a passage. Adopted from `../kg/kg-entities-and-statements.md`: a step makes mentions and
  statements that rest on readings, never free-floating records.
- **Review profiles, in this repository.** A review prompt is a shared frame, the project's facts and a profile
  chosen by language, script, material and period, with a generic profile that says it is generic
  (`recipes/review_profiles.py`, `source.job.review-is-built-from-the-project-and-a-profile`). Reused for Normalise
  (section G), not rebuilt.

## A. The words (one meaning each)

On screen, as the owner answered on 2026-11-28 and 2026-12-10 (paraphrased). This list replaces the copies that were
in `../ui/windows-models-recipes-training.md`, `recipe-designer.md`, `../ui/recipes-window.md`, `source-model.md` and
`models-chains-and-projects.md`.

| Word | One meaning | Does the person see it? |
|---|---|---|
| **Recipe** | The plan for a project: its steps in order, each with its model, place and instructions. | Yes |
| **Step** | One job of the recipe, named by what it does for the person. | Yes |
| **Tool** | One capability with its own instructions and ingredients. A step runs one or more tools. A tool made of other tools is still a Tool, with "made of 3 tools" as secondary text. | Yes: the Recipes window, the run bar, the context menu, the lowest rows of Activity |
| **Instructions** | What a tool is told to do: its prompt and the settings that shape the result. A step's instructions are its tools' instructions shown together. | Yes |
| **Ingredients** | What a step or tool takes in: pages, regions, lines, a reading, names. Each has a kind and a source: the project's material, or an earlier step that makes it. | Yes |
| **Makes** | What a step or tool leaves behind, as a row of the table in section C. Pairs with Ingredients (pending the owner's ruling on Recipes question 2 of `../ui/windows-models-recipes-training.md`). | Yes |
| **Material** | What the project holds before any step runs. | Yes, in Set Up |
| **Project** | What a person opens: This Project, Use in This Project. | Yes |
| **Run steps…** | The unsaved sequence the bar runs over a selection; saving it makes a Recipe. | Yes |

Words that appear on no screen, and what each means in the code and the specs:

| Word | In the code | On screen instead |
|---|---|---|
| workflow | a saved graph of tool nodes (`workflows/`); what carries one step out | the Step |
| node | one place a tool sits in a saved graph, with its own instructions | the Tool |
| chain | steps in order | the Recipe |
| job | a step's kind in the job registry (`recipes/jobs.py`), and a row of Activity's one job model | the Step; a row |
| stage | a page of steps in Set Up (`recipes/stages.py`) | a page of steps, by its title |
| action | the audited, undoable change to a project (`actions/`); never a run's unit | Undo's own words |
| frontier model | the engine's word for a large cloud model | "large cloud model" |
| engine | Fichero's server process | "Fichero Server" |

Fichero Server's names do not change: `recipes/`, `workflows/` and `actions/` keep their names and meanings.

Where Instructions and Ingredients appear:

| Place | Instructions | Ingredients |
|---|---|---|
| A recipe's step list (the Recipes window's editor) | not shown; a row stays short | a column ("Lines" for Read Each Line, "A reading" for Translate); a missing one is the sentence under the step |
| A step on the canvas | a tool's card opens them | the dots on a tool's left edge; their help says the kind |
| The Inspector, a step | a group, Instructions: the prompt as editable text with Reset to Built-in, then the settings; one sub-group per tool | the first group, Ingredients: each with its kind and where it comes from |
| The Inspector, a tool; a tool's page | the tool's own instructions, used when it runs alone | what it needs; this is what the bar checks |
| The bar and the context menu | Edit Instructions… opens the tool or step in the Recipes window | a tool or step the selection cannot feed is dimmed, with help "Needs lines" |
| Activity, a step that waits | | "Waiting for an ingredient: a reading" (`recipes-run.md`, section 13) |
| Set Up, a page of steps | "Instructions" where it says so today (Review) | not said; Set Up orders the steps so the ingredients are there |

The words these two meet:

| Existing word | Position |
|---|---|
| Reads / Writes | Ingredients replaces Reads and Makes replaces Writes (pending Recipes question 2). |
| typed inputs | On screen a tool's inputs are ingredients too. "Typed inputs" and `accepted_inputs` stay words of the code. |
| Prompt | The group is Instructions; the text field inside it may still be labelled Prompt. Chat is left alone. |
| Model and Place | Not instructions: instructions are how, Model and Place are who and where, in a group of their own (pending Recipes question 2). |
| Translate from | It chooses an ingredient, so it sits under Ingredients. |
| Teach / Fine-tune | Teach names the tab; Fine-tune… and Distil… are its two buttons (pending Recipes question 3). |

Why Tool and not another word: Tool is the word the code and the specs already use for exactly this unit (the tool
registry, the `tool` id on every node, the palette, the tools the MCP server and chat offer). Action is the audited
change and what Shortcuts calls its units. Workflow is the wiring of a whole step. Job and Operation are each taken
twice. Node is a drawing word.

## B. Step, saved graph, node and tool: how they relate

```
Recipe  (a file: source.recipe.is-a-file)
  Step            one job from the job registry, with its name, model, place, instructions, ingredients and makes
    carried out by   one saved graph (today's workflow), or one built-in tool where no graph is needed
      Node           one place in the graph
        Tool         one entry of the tool registry, with that node's instructions
```

- **A step is a job plus how it is carried out.** The job (`recipes/jobs.py`) says what the step takes and gives. How
  it is carried out is a saved graph of tools, chosen when the recipe is assembled. Today that choice is a table in
  the engine, `WORKFLOW_FOR_JOB` in `recipes/start.py`, read again at every Start.
- **A saved graph is a step's wiring, and nothing else to the person.** The canvas (`../ui/workflows.md`,
  `workflows.canvas.*`) draws it; the Recipes window's Canvas view of a step is that canvas. A person's own saved
  graph is a step of their own.
- **A node is where a tool sits.** A node has the tool's id, a label and its own instructions
  (`../ui/workflow-node-config.md`, `nodeconfig.*`). The label in words is the Tool's name on screen; the node's id
  never is.
- **A tool is one entry of the one registry** (`workflows/registry.py`, `recipe-tools.catalogue.one-registry`). Its
  card says its ingredients, what it makes and the kind of model it needs (`recipe-tools.md`).
- **Some steps have no graph.** Some jobs are carried out by Fichero's own code (a "card" in `recipes/start.py`,
  `OTHER_CARDS`: Find Regions, Leave Out, Check, Export and others). On screen each is a step with one built-in tool,
  so the Recipes window and Activity show every step the same way.
- **One step may run more than once.** A step with targets (section C) runs once per target; each run is named by its
  target (section F).

## C. What each step makes: the one table

A step makes segments, readings, mentions, statements, attributes or files. A **reading** has a **kind** and, when
its kind is transcription, a **level**; both vocabularies are `readings-and-apparatus.md`'s (`source.reading.levels`,
`source.reading.counts-per-level`) and are not redefined here. This table adds what that spec does not say: which
step makes which, in what language and script, and what it is called.

| Step | Ingredients | Makes | Kind | Level | Language and script | Named on screen |
|---|---|---|---|---|---|---|
| Split Pages | page images | page images | — | — | — | Pages |
| Prepare the Image | a page image | a rendition of the page | — | — | — | Prepared image |
| Find the Script | a page image | the page's script, proposed | — | — | proposes them | Script |
| Find Regions | a page image | region segments | — | — | from the cascade | Regions |
| Find Lines | a page image, regions where there are any | line segments, in the page's one line pass | — | — | from the cascade | Lines |
| Leave Out | lines | the same lines, some marked left out | — | — | — | Lines left out |
| Put in Order | lines | a reading order | — | — | direction from the script | Reading order |
| Read Each Line | lines | a reading on each line | transcription | as written | the source's | As written |
| Read the Whole Page, then Tie Text to Lines | a page image; lines | a reading on each line | transcription | as written | the source's | As written |
| Review the Reading | a reading | a reading derived from it, with a reason per change | transcription | as written | the source's | As written, reviewed |
| Expand Abbreviations | a reading | a reading | transcription | expanded | the source's | Abbreviations expanded |
| Normalise Spelling | a reading | a reading | transcription | regularised | the source's | Normalised spelling |
| Modernise | a reading | a reading | transcription | modernised | the source's | Modernised |
| Translate into X | a reading (Translate from) | one reading for each language X | translation | — | X, in X's usual script unless another is chosen | Translation, X |
| Transliterate into script Y (not built; Processing question 7) | a reading | a reading | transliteration | — | the source's language, script Y | Transliteration, Y |
| Find Documents in a Folder | a reading | groups of pages, proposed | — | — | — | Documents |
| Split into Entries | a reading | entries | — | — | from the cascade | Entries |
| Find Names | a reading | mentions, each proposing a name (section D) | — | — | the form as written, in the reading's language | Names |
| Work Out Dates | mentions | dates as values | — | — | the calendar asked | Dates |
| Place in a Gazetteer, Link to Authorities | mentions | places, links, proposed | — | — | — | Places · Links |
| Find Statements | a reading, mentions | statements (section D) | — | — | the original's, plus a translation where asked | Statements |
| Extract to a Table | a reading | rows of attributes, each citing its words | — | — | — | Table rows |
| Describe for the Catalogue | a reading | attributes on the folder, and a description | description | — | the language asked for the catalogue | Catalogue description |
| Make Searchable | a reading | vectors and search entries (worked-out things) | — | — | — | not named: search works |
| Export, Publish | a reading | files; a published site | — | — | — | Files |

Rules:

1. **A reading's name is its level, or its kind, then its language where that is not the source's.** "Modernised";
   "Translation, French". The step's name is the doing form of the same row: "Modernise"; "Translate into French"
   (section F). The labels a reading is shown by are one served table (`source.editor.reading-names-come-from-one-table`
   in `segment-editor-crud.md`); this table's last column is that table's content for what recipes make.
2. **Every reading says its language and script.** A transcription takes them from the cascade
   (`source.lang.cascade`); a translation or transliteration records its target.
3. **The source's language and script are never part of a step's name.** They are part of the recipe's name and of
   the artefact.
4. **Nothing replaces anything.** Each row adds a sibling reading or a new set of segments; which reading counts is
   worked out per kind and level (`source.reading.counts-per-level`).
5. **Older stores are read through this table.** A stored artifact type (`transcription`, `transcription_review`,
   `translation` and the rest the tools write) maps to one row; the type itself is never shown.

## D. What steps make and the entity taxonomy

The entity taxonomy is `../kg/kg-entities-and-statements.md`'s ("Words"): a **name** (entity) is a person, a
location, an organisation or an event, or a concept a project declares; a **date** is a value, never an entity; a
**mention** is one form on one stretch of one reading; a **statement** is subject, verb and object, each copied from
the page, resting on its line. The types a project uses are its own list (the project's entity types, with the planned
entity-taxonomy milestone of `../build-order.md`, tier 1). None of that is redefined here. This section says how the
table of section C meets it.

| Step | Makes | Rests on | Becomes, once a person or a rule decides |
|---|---|---|---|
| Find Names | a mention: a form as written, a stretch of a reading (kind, level, language), a proposed type | a line's reading | a name of the project's one set (`kg.names.one-canonical-set`) |
| Work Out Dates | a date value on a mention | the mention | a value on a statement or a page |
| Place in a Gazetteer, Link to Authorities | a proposed place or link | the mention | a link on the name |
| Find Statements | a statement proposed, in the original language | the mentions it joins, so the lines they sit on | a verified statement; a translation of it is derived and kept beside it |

Rules:

1. **A mention is found in one reading and says which.** Names found in the modernised reading and names found in the
   reading as written are the same mention only when they sit on the same line and stretch; the mention records the
   kind, level and language of the reading it was found in.
2. **The kinds Set Up offers are the project's entity types.** "Which kinds of names" lists the project's entity
   types by their names, with a type the project declared among them. Dates and times is offered beside them as a
   kind of mention, since a date is a value and not a name.
3. **The original is the record.** A name's form and a statement's words stay in the language the page writes them;
   a translation of either is a derived thing with its producer and date.
4. **A step never writes straight to the graph.** What it makes is a proposal until resolved
   (`kg.names.one-canonical-set`).

## E. The finished source: what a source holds when its recipe is done

`source-model.md` rules that a page has one canonical model, its segments and what stands on them, and that every
output comes into it ("Every output comes into the page"). This section says what that model holds once a recipe has
run on it, from the recipe alone. A page is **finished for a recipe** when, for every step of the recipe that applies
to it, the row of section C is there and is not out of date.

For a recipe of Find Lines, Read Each Line, Review the Reading, Modernise, Translate into English, Find Names and Find
Statements, a finished page holds:

| On | Held | From |
|---|---|---|
| the page | its image, and a prepared rendition where one was made | the material; Prepare the Image |
| the page | one line pass: regions, and lines nested in them, in a reading order | Find Regions, Find Lines, Put in Order |
| each line | a transcription as written | Read Each Line |
| each line | a reviewed transcription as written, derived from the first, with the reason for each change | Review the Reading |
| each line | a transcription at level modernised | Modernise |
| the page, tied to line ranges | a translation in English, saying the reading it was made from | Translate into English |
| stretches of a line's reading | mentions, each with its proposed type | Find Names |
| mentions | statements resting on them | Find Statements |
| every one of the above | the step that made it, by the step's name; the model and the place; when | the run |

Rules:

1. **Finished is worked out, never stored.** It is read from what the page holds against the recipe's steps and
   their Makes rows. Today it is worked out per job by rules of their own (`recipes/done.py`), and for a translation
   by "any translation by the step's model, whatever its language".
2. **Out of date is said, never silently redone.** A line corrected after a later step read it marks what that step
   made as out of date; a free local step may run again by itself, a paid one is offered
   (`recipes-run.translate.out-of-date-is-said-and-never-paid-unasked`, `segment-actions.rerun-never-pays-unasked`).
3. **A folder and a project are finished when their pages are**, plus the steps that run on the folder (Find
   Documents in a Folder, Describe for the Catalogue).
4. **What is not there says why.** A step that could not run on a page leaves the reason in words (no model, the
   cloud not allowed, an ingredient missing), so "not finished" always names the step and the reason.

Where the three specs stood before this section, and what the code does:

| Question | `source-model.md` | `recipe-designer.md` | Code at 49a897ff0e |
|---|---|---|---|
| The readings a segment holds | one list that mixed kinds and levels (now a pointer here) | four levels and translations as targets | 15 kinds and 5 levels (`models/readings.py`) |
| A translation | a reading of kind translation on a line | one reading per language, aligned to line ranges (section 6b) | one page reading and one artifact, no language recorded, tied to no line |
| Names | mentions on segments | not said | tied to the document; the stretch discarded (#5488) |
| When a page is done | not said | per language for Translate (`recipes-run.md`) | rules per job; language ignored |

## F. How names are generated

**The one rule.** Set Up and the designer generate every name from the person's answers when the recipe is assembled,
and write it into the recipe. Every answer of Fichero Server and every screen reads the name from the recipe. No
other code composes a name, and none looks one up from a saved graph, a node or an id.

What the recipe carries:

| Where | Field | Made from | Example |
|---|---|---|---|
| the recipe | its name | the rule below | German handwriting in Kurrent, into English |
| each step | its name | the rename table; for a step with targets, one name per run, by the target | Read Each Line · Translate into English |
| each step | its words while running | the same table's "-ing" form, with who does it | Reading each line with <reader> |
| each step | its ingredients | the job's `takes`, in the words of section C, each with the step it comes from | Lines, from Find Lines |
| each step | what it makes | its row or rows of section C | Translation, English |

A run's rows copy the names when the run starts, so history keeps the name a step ran under after the recipe is
edited. The saved graph's name stays on the row in a field of its own, for the Details only.

**The recipe's name** (pending owner ruling, Processing question 4):
`<languages> <material>[ in <hand or script, when it is not the language's usual one>][, into <target languages>]`.
Language and script names come from the registries (`recipes/names.py`, `language_name`, `script_name`); the hand
from the "Which hand" answer; the material from Set Up's own words (handwriting, print, typescript, text). Several
languages are joined with "and". A person's own name for the recipe replaces it and is kept.

**Examples.**

| Project | The recipe's name | Its steps, and its runs by name |
|---|---|---|
| A Spanish archive in a seventeenth-century hand, expanded and modernised, no translation | Spanish handwriting | Find Lines · Read Each Line · Review the Reading · Expand Abbreviations · Modernise · Find Names |
| German letters in Kurrent, into English | German handwriting in Kurrent, into English | Find Lines · Read Each Line · Review the Reading · Normalise Spelling · Translate into English |
| An Arabic manuscript, into French | Arabic handwriting, into French | Find Lines · Read Each Line · Review the Reading · Translate into French. A level is offered only where an Arabic profile defines it (section G) |
| An English archive in typescript, no translation | English typescript | Find Lines · Read Each Line · Find Names · Find Statements |

Two targets at once are two runs of one step, "Translate into English" and "Translate into French". Translating from
a level other than the current reading shows in the Ingredients ("A reading: Modernised, from Modernise"), never in
the name.

**The rule the tables below came with** (moved here from `recipe-designer.md`, "The names a person sees", with the
behaviours `designer.names.*` that state it): a step has one name, the one Set Up shows on its row, and that is its
name everywhere a person looks. A step that runs once per target is named by its target. The name of a saved graph
and of a Tool inside it are details: shown where a person opens the step to see how it is carried out, and nowhere
else. The inventory of where each name comes from today stays in `recipe-designer.md`.

### The rename table

The left columns are today's; "Name everywhere" is proposed (pending owner ruling, Processing question 1). Where the
step's name in Set Up already says what the step does, the proposal is that name in title case; the saved graph's
name stops being shown, and the preset files keep their keys.

| Step id (job) | Step name today | Saved graph's name today | Name everywhere | While running |
|---|---|---|---|---|
| `split-pages` | Split pages | Split Pages | Split Pages | Splitting the pages |
| `prepare-the-image` | Prepare the image | none | Prepare the Image | Preparing the images |
| `find-the-script` | Find the script | Classify Script | Find the Script | Finding the script |
| `find-regions` | Find regions | none | Find Regions | Finding regions |
| `find-lines` | Find lines | Detect Segments (Kraken), Detect Segments (Apple Vision, lines only) | Find Lines | Finding the lines |
| `put-in-order` | Put in order | none | Put in Order | Putting the lines in order |
| `refine-shapes` | Refine shapes | none | Refine Shapes | Refining the shapes |
| `leave-out` | Leave out | none | Leave Out | Leaving out what is not writing |
| `read-a-line` | Read each line | Transcribe (Kraken), Read Lines (Kraken lines, vision model) | Read Each Line | Reading each line |
| `read-a-page` | Read the whole page | Transcribe HTR | Read the Whole Page | Reading the whole page |
| `correct` | Review the reading | Review the Reading | Review the Reading | Reviewing the reading |
| `tie-text-to-lines` | Tie text to lines | none ("Check on the pages" in Activity) | Tie Text to Lines | Tying the text to its lines |
| `find-where-readers-disagree` | Find where the readers disagree | none | Find Where the Readers Disagree | Finding where the readers disagree |
| `translate-transliterate-normalise`, target `as_written` | Translate, transliterate or normalise | Modernización (Spanish) | Write As Written | Writing the text as written |
| the same, target `expanded` | the same | the same | Expand Abbreviations | Expanding abbreviations |
| the same, target `regularised` | the same | the same | Normalise Spelling | Normalising the spelling |
| the same, target `modernised` | the same | the same | Modernise | Modernising |
| the same, target `translation:<language>` (its own step once `recipe-designer.md` section 6b is built) | the same | the same | Translate into <Language> | Translating into <Language> |
| `find-documents-in-a-folder` | Find documents in a folder | none | Find Documents in a Folder | Finding the documents |
| `split-into-entries` | Split into entries | none | Split into Entries | Splitting into entries |
| `find-names-tag-words` | Find names | Extract Entities | Find Names | Finding names |
| `place-in-a-gazetteer` | Place in a gazetteer | none | Place in a Gazetteer | Placing names in the gazetteer |
| `link-to-authorities` | Link to authorities | none | Link to Authorities | Linking to authorities |
| `find-statements` | Find statements | Extract SVO → Claims | Find Statements | Finding statements |
| `work-out-dates` | Work out dates | Work Out Dates | Work Out Dates | Working out dates |
| `pull-out-passages` | Pull out passages | none | Pull Out Passages | Pulling out passages |
| `find-a-tables-cells` | Find a table's cells | none | Find a Table's Cells | Finding the table's cells |
| `extract-to-a-table` | Extract to a table | none | Extract to a Table | Filling the table |
| `make-a-vector` | Make vectors for search | none | Make Searchable | Making the pages searchable |
| `describe-for-the-catalogue` | Describe for the catalogue | none | Describe for the Catalogue | Describing for the catalogue |

Where each surface changes is in its own spec: the run's answers in `recipes-run.md` (`recipes-run.names.*`), Activity
in `../ui/activity-pane.md` (`activity.names.*`), the Run Step menus and the run sheet in `segment-actions.md`
(`segment-actions.menu-names-are-the-step-names`), the Reader and the Inspector's readings in `segment-editor-crud.md`,
Set Up's own words in `recipe-designer.md` (`designer.names.set-up-*`, `designer.names.help-says-step-and-the-names`).

## G. Normalise, for any language and script

The four levels a recipe can write (as written, expanded, regularised, modernised) are defined today in terms of one
script: the level prompts in `recipes/start.py` (`LEVEL_PROMPTS`) tell the model to regularise u/v, i/j and the long
s, to add modern accents, and give one abbreviation of one language as the example; the comment that defines the
levels in `models/readings.py` uses the same letters. Every level and every translation is carried by one saved graph
whose name and tags say one language (`WORKFLOW_FOR_JOB` in `recipes/start.py`). For a hand of another Latin-script
language the instructions are partly wrong; for a script without those letters they mean nothing.

The design is the review's, reused:

1. **A normalisation profile is a data file** (`recipes/seed/normalise-profiles/`, to create) chosen by the rules
   that choose a review profile and a reader's card: language, script, material and period. It says, for each level
   it defines, what the level means for that script and language, with its own examples.
2. **A generic profile** defines as written and modernised in words that name no letter and no language, and says it
   is generic. A project no other profile fits uses it and is told so.
3. **A level prompt is a shared frame, the project's facts, the profile's text for that level, and the tail.** No
   letter, example or language is written in code.
4. **Set Up offers the levels the chosen profile defines** (pending owner ruling, Processing question 6, for how the
   others are shown).
5. **One default.** What Normalise writes when the person ticked nothing is one value, the same in Set Up's question,
   in the run and in the run titles. Today Set Up's default is as written and the run's is regularised.
6. **The carrier is neutral.** No saved graph that carries a recipe's step is named for, described for or tagged with
   a language.

The same rule for the helpers around a recipe, which today know some languages and not others (language detection
for Latin script, the document cues of Find Documents in a Folder, the catalogue's dates in words and its markers,
the name rules): a helper says which languages it has rules for, does nothing for the others, and never applies one
language's rules to another.

## H. What Activity shows

The rule for the names; the rows, columns and verbs are `../ui/activity-pane.md`'s.

| Row | Name | Second line or columns | Never |
|---|---|---|---|
| Run | the recipe's name (pending owner ruling, Processing question 5) | what it ran on ("42 pages of <folder>"), steps done of total, state, time, cost | a recipe id, a language tag, a script code |
| Step | the step's name; a run per target by its target | model and place; pages done, failed and left; while running, its words while running | a saved graph's name, a step id, "1 of 2" |
| File or page | the file's name; a page as the file's name and its number | state, time, what it waits for ("Waiting for an ingredient: a reading") | a document id |
| Tool | the Tool's label in words | model, tokens, cost | a node id, an artifact type |
| Made (Details) | the name from section C ("Translation, English") | the step that made it, by its name | a node id with an artifact type |
| Details of a step | a line "Tools" listing the step's tools, with the saved graph's name as secondary text | Open in the Editor | |

Up Next and the Steps column use the step's name, so a run that translates is listed as Translate.

## What the person sees

This spec adds no window. Its names and its Makes rows show on screens other specs own.

- **Where it opens.** Set Up's Ready page and its pages of steps (`recipe-designer.md`); the Recipes window's step
  list and Inspector (`../ui/recipes-window.md`); the Run Steps bar and the context menu (`../ui/workflows.md`);
  Activity's rows and Details (`../ui/activity-pane.md`); the Recipe section of the main window's Inspector, which
  opens on a selected page or folder and says what each step made there and whether the source is finished.
- **Empty.** A project with no recipe says so in the Recipe section, with Set Up… as the one button. A page no step
  has run on lists the recipe's steps, each "not run yet". A step that makes nothing on this kind of source is not
  listed.
- **Loading.** A row shows the step's name at once, since the name is in the recipe; what the step made there fills
  in when Fichero Server answers, and until then the row says "Checking…", never "missing".
- **Error.** A step that could not run on the page says why in one sentence beside its name (no model, the cloud not
  allowed, an ingredient missing, no profile for this script). A recipe that cannot be read is named by its file with
  the reason. If Fichero Server does not answer, the section says so and offers Try Again; it never shows a made
  thing as missing because the answer failed.
- **Acceptance.** For each of the four projects of section F: the recipe's name, each step's name and what each step
  made read the same in Set Up's Ready page, in Activity, in the Recipes window and in the Inspector's Recipe
  section; no screen shows a saved graph's name outside the two detail places; and a finished page says it is
  finished.

## Where the code stands (read at 49a897ff0e)

| What | Today | Where |
|---|---|---|
| A step's name outside Set Up | the saved graph's name | `recipes/runner.py:398` (`workflow_name`); `execution/jobs.py:1415` (`_run_kind_name`); `workflows/activity_recipes.py:173`; `api/routes/system/recipes.py:2080` (`RedoStep`); `fichero/fichero/Views/Activity/Monitor/ActivityMonitorRow+Build.swift:24`; `fichero/fichero/Views/Activity/Detail/ActivityDetails+Recipe.swift:91` |
| A Tool row's name | the node's step id or label | `execution/jobs.py:977` |
| The recipe's name | "Generated for" with purpose ids, language tags and script codes | `recipes/assemble.py:1305` |
| The run row | "Run the recipe:" and that title | `recipes/runner.py:187` (`name_and_pages`) |
| Words while running | eleven jobs have words; the rest say "Running" and the job's id | `recipes/runner.py:2179` (`_DOING`) |
| A run per target | named in Set Up alone, from the language chosen | `recipes/answers.py:278` (`normalise_run_titles`) |
| The carrier of Normalise and Translate | one saved graph named for one language | `recipes/start.py:42` |
| Level prompts | fixed, in the letters of one script | `recipes/start.py:45` |
| Normalise's default | as written in Set Up, regularised in the run | `recipes/stages.py:105`; `recipes/start.py:781` |
| Level labels | three copies that differ | `models/readings.py:95`; `recipes/stages.py:50`; `recipes/answers.py:274` |
| What a step gives | internal kinds, no kind, level or language of a reading | `recipes/jobs.py` (`gives`) |
| Done | rules per job, by artifact type and model | `recipes/done.py:33` (`KNOWS_DONE`) |
| Entity types | the spec's five, and two more in code (citation, other) | `models/knowledge.py` (`EntityType`) |
| Kinds of names in Set Up | a fixed list of five that includes dates | `recipes/stages.py` (`NAME_KINDS`) |
| Languages and scripts | any, from the registries | `recipes/names.py` |
| Review prompts | a profile per language and script, else generic | `recipes/review_profiles.py:208` (`choose`) |
| Latin-script detection | two languages | `llm/multilingual.py:121` (`detect_language`) |

Paths are under `fichero-server/src/fichero_server/` unless they begin `fichero/`.

## Behaviors

### The words and the node system

- `processing.words.one-set-on-every-screen` — **[GAP]** (#6052; app) every string a person reads says Recipe, Step,
  Tool, Instructions, Ingredients or Makes for the things section A defines, and none says workflow, chain, node,
  stage or job for them. The Recipes window's own labels are `recipes-window.words.recipe-step-tool`; this line is
  the rest of the app: the bar, the menus, Activity, Set Up, the Inspector, Settings. Acceptance: a scan of the app's
  person-facing strings finds none of the five words outside an allowed list that is empty when the last screen is
  changed. *Tests (to write):* `ProcessingWordsTests` in fichero/Tests/Unit/general/App/.
- `processing.step.every-step-lists-its-tools` — **[GAP]** (#6052, #7118; Fichero Server) every step of a recipe is
  served with its tools in order, each by its name in words (`designer.names.tools-have-a-names-table`): the nodes of
  the saved graph that carries it, or the one built-in tool of a step that has no graph. The recipe names the saved
  graph for each step when it is assembled, so Start reads the recipe and not a table in code. Acceptance: the
  recipe's steps answer lists "Find Regions" with one tool and "Review the Reading" with its passes in order, and a
  recipe assembled before a change to the engine's table still runs the graph it names. *Tests (to write):*
  `test_every_step_lists_its_tools` in fichero-server/tests/unit/recipes/.
- `processing.step.neutral-carriers` — **[BROKEN]** (#6052, #6452; Fichero Server) every level of Normalise and every
  translation runs on one saved graph whose name, description and tags say one language, and that name is the run's
  on every surface outside Set Up. Proposed: the graph that carries those runs is named and described for what it
  does, in no language's words, the old name is retired as other renamed presets are, and no saved graph that
  `WORKFLOW_FOR_JOB` names holds a language's name in its name, tags or description. Acceptance: a test over the
  shipped graphs a recipe step can use finds no language name in those three fields. *Tests (to write):*
  `test_step_carriers_name_no_language` in fichero-server/tests/unit/recipes/.

### What a step makes

- `processing.makes.one-table-served` — **[GAP]** (#6052, #6429; Fichero Server) the table of section C is data in
  the engine, one row per thing a step makes (what, kind, level, language and script rule, the name on screen), held
  with the job registry and served with every step. A step with targets has one row per target. The designer's
  Makes, the Recipes window's Makes group and Activity's made list read it. Acceptance: for a recipe of Read Each
  Line, Modernise and Translate into French the steps answer holds "As written", "Modernised" and "Translation,
  French" as what they make, each with its kind and level, and every registered job has at least one row. *Tests (to
  write):* `test_every_job_says_what_it_makes` in fichero-server/tests/unit/recipes/.
- `processing.makes.every-reading-says-language-and-script` — **[BROKEN]** (#6052, #6463; Fichero Server) a reading a
  recipe step writes does not always say its language: a translation made by a recipe run records none. Proposed:
  every reading a step writes records its language and script, the cascade's for a transcription and the target's
  for a translation. Acceptance: after a run of Translate into French on an Arabic page, the page's translation
  reads back with language French and its script, and its transcription with Arabic. *Tests (to write):*
  `test_a_steps_reading_says_its_language_and_script` in fichero-server/tests/unit/recipes/.
- `processing.makes.stored-types-map-to-rows` — **[GAP]** (#6052, #5490; Fichero Server) every artifact type a tool
  of a recipe step writes maps to one row of the table, in one mapping in the engine, and no answer a screen names a
  made thing from holds a raw artifact type. Acceptance: a test lists the artifact types the step tools write and
  fails on one with no row. *Tests (to write):* `test_stored_types_map_to_what_a_step_makes` in
  fichero-server/tests/unit/recipes/.

### Entities and the finished source

- `processing.entities.name-kinds-are-the-projects-types` — **[GAP]** (#6052, #5478; Fichero Server) Set Up's "Which
  kinds of names" offers a fixed list of five written in the recipe code, with dates among the names. Proposed: the
  list is the project's entity types by their names, a type the project declared included, and dates and times is
  offered beside them as a kind of mention. Acceptance: a project that declares a type sees it among the kinds, and
  the answer marks dates as a value and not a type of name. *Tests (to write):*
  `test_name_kinds_are_the_projects_entity_types` in fichero-server/tests/unit/recipes/.
- `processing.entities.a-mention-says-its-reading` — **[GAP]** (#5488; Fichero Server) a mention Find Names makes
  records the line, the stretch and the reading it was found in (kind, level, language), so a name found in the
  modernised text leads back to the same words as written. Built on the mention's anchor to its line (#5488).
  Acceptance: a mention found in a modernised reading reads back with level modernised and the line's id. *Tests (to
  write):* `test_a_mention_says_the_reading_it_was_found_in` in fichero-server/tests/unit/knowledge/.
- `processing.finished.worked-out-from-the-recipe` — **[GAP]** (#6052, #6212; Fichero Server) one answer says, for a
  page, a folder or the project, each step of the recipe with what it makes there: present, missing with the reason
  in words, or out of date; and whether the source is finished (section E). It is worked out from the Makes rows and
  what the page holds; the per-job rules in `recipes/done.py` become that one rule, and a translation counts per
  language. Acceptance: a page with a translation in English and a recipe that asks for English and French answers
  "Translate into French: missing", and a page whose line was corrected after Modernise ran answers "Modernise: out
  of date". *Tests (to write):* `test_finished_is_worked_out_from_the_recipe` in fichero-server/tests/unit/recipes/.
- `processing.finished.shown-on-the-source` — **[GAP]** (#6052; app) the Inspector's Recipe section for a page or a
  folder lists the recipe's steps by name with what each made there, in the words of section C, and says in one
  sentence whether the source is finished, from the engine's answer. Acceptance: on the page of the line above the
  section reads "Modernise: out of date" with the offer to run it again. *Tests (to write):*
  `RecipeSectionFinishedTests` in fichero/Tests/Unit/general/Views/Inspector/.

### Names

- `designer.names.one-name-per-step` [GAP] (#6052) — the engine serves every step's name from one place (the job's
  topic title in `recipes/seed/topics.yaml`) as a field `name` on every answer that lists steps or runs of steps: the
  recipe's steps, Start's plan, `redo_steps`, a run's status, the job tree's step rows, the Recipes view, a failure's
  `step` and the estimate's rows. No answer names a step by its workflow's name, a node id or a job id, and the app
  composes no step name of its own. Acceptance: for a recipe with Read, Normalise (Modernised) and Names, every one
  of those answers names the runs "Read Each Line", "Modernise" and "Find Names", and none holds "Transcribe (Kraken)",
  "Modernización" or "Extract Entities" outside a field named `workflow` or `tool`. *Tests (to write):*
  `test_a_step_has_one_name_on_every_answer` in fichero-server/tests/unit/recipes/.
- `designer.names.a-run-per-target-is-named-by-its-target` [GAP] (#6052) — a step that runs once per target names each
  run by the target, from one table in the engine (`answers.normalise_run_titles`, extended): "Expand Abbreviations",
  "Normalise Spelling", "Modernise", "Write As Written", "Translate into English". The name is the run's `name`
  wherever `designer.names.one-name-per-step` serves one, so two runs of one step are never told apart by a step id
  or "1 of 2". The table is built today and reaches only the assemble answer's `run_titles`. Acceptance: with Modernised
  and English asked, Start's plan and `redo_steps` hold "Modernise" and "Translate into English". *Tests (to write):*
  `test_a_run_per_target_is_named_by_its_target` in fichero-server/tests/unit/recipes/.
- `designer.names.the-rename-table` [GAP] (#6052) — the step names are those of the rename table in section F: in title case as a
  menu item is, in British spelling (normalise, modernise, organise, catalogue), with no abbreviation (HTR, OCR, SVO,
  KG, LLM) and no name of a model, a library or a language that is not the target. Acceptance: the topic registry's
  job titles equal the table's column "Name everywhere", and a test fails on a title holding one of the listed
  abbreviations. *Tests (to write):* `test_step_names_are_the_rename_table` in fichero-server/tests/unit/recipes/.
- `designer.names.workflow-and-tool-names-are-details` [GAP] (#6052) — the name of a shipped workflow and the label of
  a Tool are shown in two places: the Recipes window's editor, where the step's Tools are edited (`../ui/recipes-window.md`),
  and the detail of a run (Activity's Tool rows and the Inspector's Details for a step, `../ui/activity-pane.md`). They are
  never the title of a menu item, a run's or a step's row, a group header, a picker row or a sentence. A Tool's row is
  named by its label in words, never by a node id. Acceptance: in the app's sources no menu item, row name or header
  reads `workflowName`, `workflow.name` or a node id for a recipe step outside those two places. *Tests (to write):*
  `StepNamesOnEverySurfaceTests` in fichero/Tests/Unit/general/App/ (a source scan with the two places allowed).
- `designer.names.tools-have-a-names-table` [GAP] (#6052; Fichero Server) — every tool has one name in words, served
  with the tool by the tool routes and shown wherever a tool is listed: the Recipes window's Tools section and
  palette, the bar and the context menu's Run Tool. The names follow the rule of the steps' table: title case as a
  menu item is, British spelling, no abbreviation (HTR, OCR, SVO, KG, LLM), no name of a model or a library, and
  never a node id. The table is written with this step, one row per registered tool (101 on 2026-12-11), before any
  tool is shown in the bar. Acceptance: every registered tool has a name, no two tools share one, and a test fails on
  a name holding one of the listed abbreviations. *Tests (to write):* `test_tool_names_are_the_table` in
  fichero-server/tests/unit/recipes/.
- `processing.names.written-into-the-recipe` — **[GAP]** (#6052; Fichero Server) assembling a recipe writes into it,
  for each step, its name, its words while running, its ingredients and what it makes, and for a step with targets
  one name per run, all composed from the answers by the rules of section F. Every answer that
  `designer.names.one-name-per-step` lists reads them from the recipe, and a run's rows copy them when the run starts.
  A recipe written before this reads as if assembled again for its names, nothing else changed. Acceptance: a recipe
  assembled for German in Kurrent into English holds "Translate into English" on its step's run, a run of it keeps
  that name after the recipe's target is changed to French, and a recipe file saved before this lists the same names
  when opened. *Tests (to write):* `test_names_are_written_into_the_recipe` in fichero-server/tests/unit/recipes/.
- `processing.names.the-recipe-has-a-name-in-words` — **[BROKEN]** (#6052; Fichero Server; pending owner ruling,
  Processing question 4) a generated recipe is titled with purpose ids, language tags and script codes, and Activity's
  run row repeats that title. Proposed: the name is composed by the rule of section F from the registries' names, and
  a name the person gives replaces it and is kept when the recipe is assembled again. Acceptance: the four projects
  of section F get exactly the four names in its table, and no generated name holds a purpose id, a language tag or a
  script code. *Tests (to write):* `test_a_recipe_is_named_in_words` in fichero-server/tests/unit/recipes/.
- `processing.names.words-while-running-for-every-step` — **[BROKEN]** (#6052, #5685; Fichero Server) the line that
  says what is running has words for eleven jobs and says "Running" with the job's id for the rest. Proposed: every
  step's words while running come from the rename table's last column, a run per target by its target, with who does
  it after them. Acceptance: no running line holds a job id, and a run that translates into French says "Translating
  into French with" and the model's name. *Tests (to write):* `test_every_step_has_words_while_running` in
  fichero-server/tests/unit/recipes/.

### Normalise and the helpers

- `processing.normalise.profile-per-language-and-script` — **[BROKEN]** (#6052, #5660; Fichero Server) the prompt for
  each level is written in code in the letters and with the example of one script and language, and is sent for
  every project. Proposed: section G's profiles, chosen as a review profile is, with a generic one that names no
  letter and no language and says it is generic; the prompt is the frame, the project's facts and the profile's text
  for the level. First profiles: the ones the review has (two Spanish, Latin, Kurrent, Secretary), and generic.
  Acceptance: for an Arabic project no level prompt holds a Latin letter rule or an example in another language, and
  the plan says the generic profile is used; for a Spanish project of the seventeenth century the prompt holds that
  profile's examples. *Tests (to write):* `test_level_prompts_come_from_a_profile` in
  fichero-server/tests/unit/recipes/.
- `processing.normalise.levels-offered-by-profile` — **[GAP]** (#6052; Fichero Server; pending owner ruling,
  Processing question 6) Set Up's "Into what?" offers each level with whether the chosen profile defines it; one it
  does not define is served with the reason and is not run. Acceptance: for a project whose profile is generic the
  answer offers As written and Modernised, and marks Abbreviations expanded and Normalised spelling as not defined
  for this script yet. *Tests (to write):* `test_levels_offered_follow_the_profile` in
  fichero-server/tests/unit/recipes/.
- `processing.normalise.one-default-level` — **[BROKEN]** (#6052, #5795; Fichero Server) with no level ticked Set Up
  shows As written as the answer and the run writes Normalised spelling. Proposed: one default, held in one place,
  read by the question, the run and the run titles. Acceptance: a project that ticks Normalise and answers nothing
  shows, plans and writes the same one level. *Tests (to write):* `test_normalise_has_one_default_level` in
  fichero-server/tests/unit/recipes/.
- `processing.lang.helpers-say-what-they-know` — **[GAP]** (#6052, #5572; Fichero Server) the helpers a recipe's steps
  use that hold rules for some languages only (the detector of a Latin-script page's language, the cues of Find
  Documents in a Folder, the catalogue step's dates in words and its markers) each state the languages they have
  rules for. For a project in another language the step's summary says in one sentence that no rules for that
  language exist yet, nothing of another language's rules is applied, and no kind or marker is written in another
  language's words. Latin-script detection uses the one word table Set Up's guess already has. Acceptance: Find
  Documents in a Folder on a German project proposes no kind named in another language and says it has no cues for
  German; a French page with no stated language is detected as French. *Tests (to write):*
  `test_helpers_say_the_languages_they_know` in fichero-server/tests/unit/recipes/.

### Activity, and the designer end to end

- `processing.activity.run-row-is-the-recipes-name` — **[GAP]** (#7118, #6052; pending owner ruling, Processing
  question 5) a recipe run's row is named by the recipe's name, with what it ran on as its second line; the engine
  serves both, and the row holds no prefix, id, tag or code. The step, Tool and made rows are
  `activity.names.*` in `../ui/activity-pane.md`. Acceptance: a run of the second project of section F is the row
  "German handwriting in Kurrent, into English" with "42 pages" and the folder's name under it. *Tests (to write):*
  `test_a_recipe_runs_row_is_the_recipes_name` in fichero-server/tests/unit/recipes/; `ActivityRunRowNameTests` in
  fichero/Tests/Unit/general/Views/Activity/.
- `processing.designer.end-to-end-on-four-projects` — **[GAP]** (#6052, #6212; Fichero Server) the recipe designer is
  proven working by one journey run for each of the four projects of section F, from answers alone: Set Up's answers
  are saved, the recipe is assembled and passes the recipe check, Start's plan lists every step with a model or a
  reason in words, and a run with stand-in models finishes with every page finished by section E's rule. On each
  project every step, run, ingredient and made thing carries the names of section F, every reading its kind, level,
  language and script, and for the three projects that are not Spanish no name, prompt or made thing holds a Spanish
  or an English word that the person did not choose. A step with no model here (a profile, a reader or a pipeline
  that does not exist for the language) is said as that, never run with another language's. Acceptance: the four
  journeys pass, and removing any one of sections C, F or G's behaviours fails at least one. *Tests (to write):*
  `test_the_designer_works_end_to_end_on_four_projects` in fichero-server/tests/integration/.
- `processing.designer.set-up-to-finished-in-the-app` — **[GAP]** (#6052, #5668; app) the same journey seen: for one
  of the four projects, Set Up is walked from About the Material to Start, the run is watched in Activity, and a
  page is opened; the recipe's name, the steps' names and what each made are the same words in Set Up's Ready page,
  in Activity's rows, in the Inspector's Recipe section and in the Reader's Showing menu. Acceptance: one click-around
  test on a scratch project with stand-in models reads the same step name on those four screens. *Tests (to write):*
  `SetUpToFinishedSourceUITests` in fichero/Tests/UI/.

## Build order

Engine before app. Stage 2 waits on no question. Step 1.1 waits on Processing questions 1 and 2; Step 1.2 on
question 4; Step 5.1 on questions 3 and 5; the levels line of Step 2.1 on question 6 (it is built to the recommended
default and changed by one line if the owner rules otherwise). The surfaces that show the names follow Stage 1 in
their own specs: `recipes-run.md` Step 7.1, `../ui/activity-pane.md` Step 12.1, `segment-actions.md` Step 1.7,
`segment-editor-crud.md` Step 1.41. Translate as a step of its own stays `recipe-designer.md` Steps 20.2 and 20.3 and
`recipes-run.md` Step 7.2; they come after Stage 3 here.

### Stage 1 — Names are written into the recipe (Fichero Server)

#### Step 1.1 — One name per step and per target run, from the rename table, written into the recipe; words while running
- Behaviours: `designer.names.one-name-per-step`, `designer.names.a-run-per-target-is-named-by-its-target`, `designer.names.the-rename-table`, `processing.names.written-into-the-recipe`, `processing.names.words-while-running-for-every-step`
- Tests: test_a_step_has_one_name_on_every_answer, test_a_run_per_target_is_named_by_its_target, test_step_names_are_the_rename_table, test_names_are_written_into_the_recipe, test_every_step_has_words_while_running (fichero-server/tests/unit/recipes/, to write)
- Size: M

#### Step 1.2 — The recipe's name in words; every step lists its tools; the tools' names table
- Behaviours: `processing.names.the-recipe-has-a-name-in-words`, `processing.step.every-step-lists-its-tools`, `designer.names.tools-have-a-names-table`
- Tests: test_a_recipe_is_named_in_words, test_every_step_lists_its_tools, test_tool_names_are_the_table (fichero-server/tests/unit/recipes/, to write)
- Depends on: 1.1
- Size: M

### Stage 2 — Normalise and the helpers assume no language (Fichero Server; waits on no question)

#### Step 2.1 — A neutral carrier, level prompts from a profile, the levels offered, one default
- Behaviours: `processing.step.neutral-carriers`, `processing.normalise.profile-per-language-and-script`, `processing.normalise.levels-offered-by-profile`, `processing.normalise.one-default-level`
- Tests: test_step_carriers_name_no_language, test_level_prompts_come_from_a_profile, test_levels_offered_follow_the_profile, test_normalise_has_one_default_level (fichero-server/tests/unit/recipes/, to write)
- Size: M

#### Step 2.2 — The helpers say which languages they know
- Behaviours: `processing.lang.helpers-say-what-they-know`
- Tests: test_helpers_say_the_languages_they_know (fichero-server/tests/unit/recipes/, to write)
- Size: M

### Stage 3 — What a step makes, and the finished source (Fichero Server)

#### Step 3.1 — The table served; every reading says its language and script; stored types map to rows
- Behaviours: `processing.makes.one-table-served`, `processing.makes.every-reading-says-language-and-script`, `processing.makes.stored-types-map-to-rows`
- Tests: test_every_job_says_what_it_makes, test_a_steps_reading_says_its_language_and_script, test_stored_types_map_to_what_a_step_makes (fichero-server/tests/unit/recipes/, to write)
- Depends on: 1.1
- Size: M

#### Step 3.2 — Finished worked out from the recipe; name kinds are the project's types; a mention says its reading
- Behaviours: `processing.finished.worked-out-from-the-recipe`, `processing.entities.name-kinds-are-the-projects-types`, `processing.entities.a-mention-says-its-reading`
- Tests: test_finished_is_worked_out_from_the_recipe, test_name_kinds_are_the_projects_entity_types (fichero-server/tests/unit/recipes/, to write); test_a_mention_says_the_reading_it_was_found_in (fichero-server/tests/unit/knowledge/, to write)
- Depends on: 3.1
- Size: M

### Stage 4 — The designer works end to end (Fichero Server)

#### Step 4.1 — The four journeys, from answers to finished pages
- Behaviours: `processing.designer.end-to-end-on-four-projects`
- Tests: test_the_designer_works_end_to_end_on_four_projects (fichero-server/tests/integration/, to write)
- Depends on: 1.2, 2.1, 3.2
- Size: M

### Stage 5 — The app shows the generated names (app)

#### Step 5.1 — The words on every screen; saved graphs' names only as details; the run's row; finished on the source
- Behaviours: `processing.words.one-set-on-every-screen`, `designer.names.workflow-and-tool-names-are-details`, `processing.activity.run-row-is-the-recipes-name`, `processing.finished.shown-on-the-source`
- Tests: ProcessingWordsTests, StepNamesOnEverySurfaceTests (fichero/Tests/Unit/general/App/, to write); ActivityRunRowNameTests (fichero/Tests/Unit/general/Views/Activity/, to write); RecipeSectionFinishedTests (fichero/Tests/Unit/general/Views/Inspector/, to write); test_a_recipe_runs_row_is_the_recipes_name (fichero-server/tests/unit/recipes/, to write)
- Depends on: 1.2, 3.2
- Size: M

#### Step 5.2 — Set Up to a finished source, seen in the app
- Behaviours: `processing.designer.set-up-to-finished-in-the-app`
- Tests: SetUpToFinishedSourceUITests (fichero/Tests/UI/, to write)
- Depends on: 4.1, 5.1
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | no string says a word of section A's second table; no row is named from a saved graph | `fichero/Tests/Unit/general/App/` (to write) |
| Availability (Swift) | y | the Recipe section says finished on the source | `fichero/Tests/Unit/general/Views/Inspector/` (to write) |
| Backend (pytest) | y | names written into the recipe; the table served; finished worked out; profiles; the four journeys | `fichero-server/tests/unit/recipes/`, `fichero-server/tests/integration/` (to write) |
| MCP | y | the generated recipe tools carry the same names and Makes rows | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | `recipes` commands list steps by name | `fichero-cli/tests/` |
| Click-around (XCUITest, Mac) | y | Set Up to a finished source, one name on four screens | `fichero/Tests/UI/` (to write) |
| iPhone (iOS) | n | | |
| iPad | n | | |
| Load (#4634) | n | | |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's; the Manual line above names the section |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | generated from the route docs |
| Scripter | CLI `--help` | y | generated from the route docs (`designer.names.help-says-step-and-the-names`) |
| Reference | capability/endpoint reference | y | generated |
