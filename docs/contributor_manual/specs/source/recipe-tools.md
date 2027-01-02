# Recipe tools — the catalogue of what a step can use — Design Spec (#4322, #6052)

> Milestone: workflow-node-config
> Manual: TBD — the "Recipes" section needs a page "Tools": what a tool is, the groups, and for each tool what it
> takes, what it makes, what kind of model it needs and whether it is in the released app.

> **Status: DRAFT 2026-12-10, awaiting the owner's approval.** Proposed by the Fichero Server surface review of
> 2026-12-10 (its Spec coverage section, new spec 2): no tool had an owning spec, only passing mentions, and 27 tools
> were named in no spec at all. Written from the code at `9b60a1ae4f`.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the rule.
>
> **Owns / Does not own.** This spec OWNS the catalogue of tools a step can use: the one list of tools, what each tool
> says about itself (its name in the designer, what it takes and makes, the kind of model it needs, its release state),
> the 27 tools no other spec names, and where a person meets a tool by itself. It does NOT own: the words Tool, Ingredients and
> Makes, how a tool relates to a step, and the names of steps and tools (`source/processing-model.md`, sections A, B,
> C and F); the designer's screens (`source/recipe-designer.md`); the fields of a tool's settings (`ui/workflow-node-config.md`);
> the canvas a step's tools are wired on (`ui/workflows.md`); the Recipes window (`ui/recipes-window.md`); how a run
> goes (`source/recipes-run.md`); the image tools one by one (`source/image-enhancement.md`); the readers
> (`source/readers.md`); sources with a time line, where the audio and video tools get their source view
> (`source/audio-and-video-sources.md`, queued); tools that come from an MCP server (`ui/integrations.md`, queued,
> and `mcp.client.tools-reach-a-workflow`); the tiers themselves (`harness/release-channels-and-feature-tiers.md`).

## Intent (the design)

A Recipe has Steps in order, and a Step runs one or more Tools (the words: `processing-model.md`, sections A and B). A tool is the smallest thing that does
work: read a page, clean a text, find the people in it, write a file. A person designing a step, or running one tool
alone on a selection, needs four facts about a tool before choosing it: what it is called, what it needs to be given,
what it makes, and what must be installed or paid for to run it. A person on a released build also needs not to be
offered a tool that is not ready.

Fichero Server already keeps one list of tools and serves it. What is missing is the part a person reads: the list
says a tool takes `files` and gives `json`, a tool says only whether it uses a model and not which kind, most of the
release flags are read by nothing, and there is no place in the app to look a tool up. This spec says what the
catalogue holds and gives every tool an owner.

## What exists today (read at `9b60a1ae4f`)

- **The registry.** `fichero-server/src/fichero_server/workflows/registry.py`: `register_tool` records a `ToolDef` per
  tool with a name, a display name, a description, a category, an icon and colour, typed input and output ports
  (`PortDef`: a name, a data type of files, file, text, json, array, image, number, boolean or any, and whether it is
  required), a settings schema with defaults, a default prompt, and five flags (`uses_llm`,
  `requires_generative_model`, `supports_batch`, `supports_streaming`, `supports_structured_output`) plus `tested`.
  The tool modules are under `workflows/tools/` (116 files).
- **How many.** The registry holds 154 definitions in 15 categories: llm 56, transform 33, vision 26, source 10, logic
  5, agent 5, utility 4, convert 4, research 3, sink 2, output 2, audio 1, video 1, text 1, workflow 1. The review
  counted 102; the 52 it left out are definitions made in families (the extract and clean-up tools per kind of name,
  the single image operations) and the placeholders below.
- **What can run.** 138 have an implementation. 16 are placeholders with none: `enhance`, `crop`, `rotate`,
  `segment`, `custom_llm`, `if`, `switch`, `loop`, `filter`, `merge`, `to_pdf`, `to_word`, `to_excel`, `to_json`,
  `save_to_library`, `export`. The tools answers leave them out (#4322).
- **The answers.** `GET /api/workflows/tools` (a flat list, with search, category and paging),
  `GET /api/workflows/tools/grouped` (by category, for the designer's palette) and `GET /api/workflows/tools/{name}`
  (one tool whole), in `api/routes/workflow/workflows.py`. Category names shown are Sources, Vision, Transform, LLM,
  Convert, Logic, Outputs, Utility, and the raw word for the rest.
- **Models.** 83 definitions say `uses_llm`; 25 say `requires_generative_model`, which the preflight uses to refuse a
  recognition-only reader before a run (#6029). No definition says which kind of model. Three tools in the llm
  category use no model (`language_identification`, `detect_ai_text`, `kg_writer`).
- **Release state.** `features.yaml` has ten flags for groups of tools: files (beta); convert, audio and MCP (alpha);
  search, transform, logic, outputs, video and agents (dev). The designer's palette gate
  (`WorkflowPaletteGate`, `fichero/fichero/Views/Workflow/Inspector/WorkflowInspector+DataLoading.swift`) reads two of
  them, agents and MCP; every other category is always offered. Fichero Server's tools answers apply no tier. Six
  definitions say `tested`.
- **In the app.** The palette in the canvas editor's Inspector lists the tools by category, and the toolbar's tools
  popover (`Views/Shell/Toolbar/WorkflowToolsPopover.swift`) offers them. No screen shows one tool's page.

## What the person sees

Drafted from the surface review and the Recipes window proposal of 2026-12-10; nothing here is built. The main window
shows no catalogue: it has no Activity pane and no Models pane, and it gets no Tools pane either. The words are
recipe, step, tool, instructions and ingredients.

- **Opener.** Window › Recipes, then the **Tools** section of its sidebar, which lists every tool in its groups,
  closed until opened. Choosing a tool opens its page in the window's detail column. From the main window, the run
  bar and a selection's context menu offer tools to run alone, and Edit Instructions… there opens the tool's page in
  the Recipes window.
- **A tool's page.** Its name and one sentence of what it does; **Ingredients** (what it needs: pages, regions, lines,
  a reading, names, each with its kind and whether it is required); **Makes** (what it leaves: a reading, regions,
  names, a file); **Needs** (the kind of model, and which installed or added models fit, with a link that opens the
  Models window on them); its release state when that is not release; and its own instructions, used when it runs
  alone.
- **Run alone.** A tool the selection cannot feed is dimmed in the bar and the menu, with help that says what is
  missing ("Needs lines"). A tool run alone is one row in the Activity window; the main window shows only that work is
  going.
- **Empty.** A group with no tool on this build is not listed. A search with no match says "No Tools" with the search
  term, in the system's empty-content view.
- **Loading.** The list comes with the window's one read; while it is on its way the section shows the system's
  progress indicator in place of its rows, and no placeholder rows.
- **Error.** When Fichero Server does not answer, the section says so in one line with Try Again; a tool whose model
  is not installed says which kind is missing on its page and offers to open the Models window.
- **Acceptance.** A person who has never seen the canvas can find Clean Up Text, read that it needs a reading and
  makes a reading and needs no model by default, and run it on the selected page from the bar.

## Behaviours

### A. One catalogue

- `recipe-tools.catalogue.one-registry` — **[OK]** (#4322) every tool is registered once, by `register_tool`, with
  its name, display name, description, category, ports and settings schema; a step's tools, the palette, the CLI and
  the MCP tools all read that one list. *Tests:* `fichero-server/tests/unit/workflows/test_tool_registry.py`,
  `fichero-server/tests/unit/workflows/test_registry_builtins.py`,
  `fichero-server/tests/unit/workflows/test_builder_tool_name_registry.py`.
- `recipe-tools.catalogue.offered-means-runnable` — **[OK]** (#4322) the tools answers list only a tool that has an
  implementation, directly or through its alias, so a step can never be given a tool that stops the whole recipe when
  it is built. *Test:* `fichero-server/tests/unit/workflows/test_palette_executable_contract.py`.
- `recipe-tools.catalogue.no-definition-without-an-implementation` — **[PARTIAL]** (#4322) a definition with no
  implementation is not in the registry: each of the 16 placeholders is either given its implementation or deleted,
  and the filter that hides them goes with the last one (question 1 says which are wanted). Acceptance: the count of
  registered definitions equals the count of runnable ones. *Built:* a test fails for any definition with no
  implementation that is not in the shrink-only baseline, and for a baseline entry that is now fine. *Left:* the 16
  placeholders in the baseline's `no_implementation` list, each to be implemented or deleted. *Test:*
  `fichero-server/tests/unit/workflows/test_tool_catalogue_contract.py` (baseline `tool_catalogue_baseline.json`).
- `recipe-tools.catalogue.every-tool-has-an-owning-line` — **[PARTIAL]** (#4322) every registered tool is named, by its
  registry name, in a behaviour line or a catalogue table of one spec. The 27 the review found unnamed are named in
  section C below; the 52 definitions the review did not count are not yet checked. Acceptance: a scan of the registry
  against `docs/contributor_manual/specs/` finds no tool name absent from every spec, and a new tool with no line
  fails. *Built:* test_every_tool_is_named_in_a_spec scans every registered name against all spec files; a new tool
  with no line fails, and so does a baseline entry that is now named. *Left:* the 24 names in the baseline's
  `unnamed_in_specs` list (the entity extract and cleanup tools and the hyphenated consistency check), each to get its line.
  *Test:* `fichero-server/tests/unit/workflows/test_tool_catalogue_contract.py`.

### B. What a tool says about itself

- `recipe-tools.card.name-and-one-sentence` — **[PARTIAL]** (#4322, #7118) a tool has one name a person reads and one
  sentence of what it does, the same in the palette, on its page, in the bar and in Activity. *Built:* every
  definition has a display name and a description, served by the tools answers. *Not built:* the names are not yet a
  person's words: categories read LLM and Utility, and tools read KG Persist / Finalize, Write KG, Extract SVO Claims
  and ReAct Agent; `source/recipe-designer.md` ("The names a person sees") has a table for steps and none for tools
  (question 2). *Tests:* `fichero-server/tests/unit/workflows/test_tool_registry.py`; the name table's test to write
  with the table.
- `recipe-tools.card.ingredients-and-makes` — **[PARTIAL]** (#4322, #6052) a tool says what it takes and what it
  makes in the words a person uses for the material: pages, regions, lines, a reading, names, a file; each ingredient
  says whether it is required. *Built:* typed input and output ports with a name, a data type and a required flag, and
  a check that two ports can be wired. *Not built:* the kinds of material; today a port says files, json or array,
  and the model tools share seven generic outputs (Text, Value, Texts, Values, Results, Records, Artifacts) that do
  not say what the tool makes. Acceptance: Clean Up Text reads "needs a reading; makes a reading" from the answer
  alone, with no table in the app. *Tests:* `fichero-server/tests/unit/workflows/test_tool_registry.py`,
  `fichero-server/tests/unit/seams/test_declared_port_seam.py`; the kinds' test to write.
- `recipe-tools.card.kind-of-model` — **[PARTIAL]** (#6029, #4322) a tool says which kind of model it needs: none, a
  text model, a model that reads images, a speech model, a line and region reader, or an embedding model, so the
  designer lists the models that fit and the check before a run names what is missing. *Built:* `uses_llm` and
  `requires_generative_model`, and the refusal of a recognition-only reader before the run; the tools answers carry
  `model_kind` (none, text, vision or speech). *Not built:* the line and region reader and the embedding model as
  kinds, and the list of models that fit; `model_kind` is a free string, not an enum. Acceptance: the answer for Transcribe Audio names a speech model, and for OCR Cleanup none.
  *Test:* `fichero-server/tests/unit/api/test_routes_workflows.py` (`test_tools_answers_name_the_kind_of_model`).
- `recipe-tools.card.release-state-is-applied` — **[BROKEN]** (#4322) a tool below the build's tier is not offered.
  `features.yaml` gives ten groups of tools a tier, and the notes on eight of them say the group is not shipped, but
  only the agents and MCP flags are read by the palette: a dev-tier transform, logic, output, search or video tool,
  and an alpha convert or audio tool, is offered on every build. Acceptance: on a release build the tools answers and
  the palette hold no tool of a group below release. *Tests:*
  `fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift` (the two flags that are read);
  the other eight to write there until `recipe-tools.card.the-server-says-the-state` replaces the gate.
- `recipe-tools.card.the-server-says-the-state` — **[GAP]** (#4322) Fichero Server decides what a build offers: each
  tool's answer carries its release state (release, beta, alpha or dev, from its group's line in `features.yaml`),
  the tools answers leave out a tool below the build's tier, and the app keeps no gate of its own, so the palette, the
  bar, the CLI and the MCP tools agree. Acceptance: with the tier set to release, `GET /api/workflows/tools` lists no
  agent tool and the palette shows none, with no flag read in Swift. *Test:* to write,
  test_tools_answers_follow_the_tier (`fichero-server/tests/unit/api/`);
  `fichero-server/tests/unit/api/test_feature_tier_routing.py` unchanged.
- `recipe-tools.card.tested-is-shown` — **[PARTIAL]** (#4322) a tool that has not been run against real material says
  so where it is chosen. *Built:* the `tested` flag on a definition (six say it) and in the tools answers. *Not
  built:* a rule for when a tool may say it; where a person sees it. *Test:*
  `fichero-server/tests/unit/api/test_untested_flag.py`.

### C. The 27 tools no other spec names

Each is registered and can run; the tests named are the ones that exercise the tool today. "Takes" and "makes" are the
ports as registered, in today's words. The state is the group's tier in `features.yaml`; "none" means no flag covers
the tool's category.

| Tool (registry name) | Name in the designer | Group | Takes | Makes | Model | State |
|---|---|---|---|---|---|---|
| `annotations_source` | Annotations Source | Sources | nothing (reads a document's highlights, notes and regions) | files, documents, a count | none | files: beta |
| `artifacts_source` | Artifacts Source | Sources | nothing (reads a document's readings) | records, text, documents, a count | none | files: beta |
| `detect_structure` | Detect Structure | Sources | documents (optional) | a book's chapters and sections | none | files: beta |
| `split_chapters` | Split Chapters | Sources | documents (optional) | one document per chapter, a count | none | files: beta |
| `clean_text` | Clean Up Text | LLM | text | cleaned text, as a correction of the reading | optional (off by default) | none |
| `ocr_cleanup` | OCR Cleanup | Transform | text | text | none | transform: dev |
| `language_identification` | Language Identification | LLM | text | the languages found | none | none |
| `detect_ai_text` | Detect AI Text | LLM | text | an analysis | none | none |
| `recombine_segments` | Recombine Segments | Transform | segment image files | one image | none | transform: dev |
| `key_people` | Key People | LLM | text | the important people | a text model | none |
| `summarize_folder` | Summarize Folder | LLM | the texts of a folder | a summary | a text model | none |
| `summarize_collection` | Summarize Collection | LLM | folder summaries or texts | a summary | a text model | none |
| `interpret` | Interpret | LLM | text | interpretations, saved | a text model that writes | none |
| `citations_extract` | Extract Citations | LLM | documents or text | citations, a summary | a text model | none |
| `book_index_extract` | Extract Book Index Topics | LLM | a back-of-book index as text or records | topics and statements | a text model | none |
| `kg_writer` | Write KG | LLM | a bundle of names and statements | nothing (it saves them) | none | none |
| `kg_persist_finalize` | KG Persist / Finalize | Utility | documents (optional) | a summary, a count | none | none |
| `organize_same_documents` | Organize Same Documents | Utility | groups of duplicate documents | a summary, a count | none | none |
| `audio_transcribe` | Transcribe Audio | Audio | audio files | text | a speech model (Whisper, Apple Speech or a cloud provider) | audio: alpha |
| `video_describe` | Describe Video | Video | video files | text | a model that reads images, and a speech model | video: dev |
| `research_web_search` | Web Search | Research | a query | results | none | none |
| `research_browser_navigate` | Browser Navigate | Research | an address | the page's text and links | none | none |
| `research_document_fetch` | Document Fetch | Research | an address, a project | the document, saved as a source | none | none |
| `react_agent` | ReAct Agent | Agent | a task | a result, its messages and tool calls | a text model | agents: dev |
| `agent_coordinator` | Agent Coordinator | Agent | a task | a combined result | a text model | agents: dev |
| `supervisor_agent` | Supervisor Agent | Agent | a task | a result, the workers' results | a text model | agents: dev |
| `swarm_agent` | Swarm Agent | Agent | a task | a result, who handed to whom | a text model | agents: dev |

- `recipe-tools.tools.sources-from-a-document` — **[OK]** (#4322) `annotations_source` and `artifacts_source` start
  a step from what a document already holds, its marks or its readings, and `detect_structure` and `split_chapters`
  find a book's chapters and make one document for each. *Tests:*
  `fichero-server/tests/unit/workflows/test_annotations_source.py`,
  `fichero-server/tests/unit/workflows/test_artifacts_source.py`,
  `fichero-server/tests/unit/workflows/test_book_structure.py`.
- `recipe-tools.tools.text-clean-up` — **[OK]** (#4322, #5599) `clean_text` and `ocr_cleanup` correct a reading
  without a model by default and save the result beside the reading, never over it; `language_identification` and
  `detect_ai_text` describe a text and change nothing; `recombine_segments` stitches segment images into one. *Tests:*
  `fichero-server/tests/unit/workflows/test_clean_text.py`, `fichero-server/tests/unit/workflows/test_ocr_cleanup.py`,
  `fichero-server/tests/unit/workflows/test_language_identification.py`,
  `fichero-server/tests/unit/workflows/test_detect_ai_text.py`.
- `recipe-tools.tools.summaries-and-names` — **[OK]** (#4322) `key_people`, `summarize_folder`,
  `summarize_collection`, `interpret`, `citations_extract` and `book_index_extract` read text with a model and leave a
  summary, names, interpretations, citations or index topics; `kg_writer`, `kg_persist_finalize` and
  `organize_same_documents` save or tidy what earlier tools made and call no model. *Built:* `citations_extract` runs
  every selected document and returns each one's entries and claims under `citations.documents` (#9375). *Tests:*
  `fichero-server/tests/unit/workflows/test_key_people.py`,
  `fichero-server/tests/unit/workflows/test_book_index_extract.py`,
  `fichero-server/tests/unit/models/test_citations_extract.py`,
  `fichero-server/tests/unit/workflows/test_text_outputs_are_readings.py`.
- `recipe-tools.tools.audio-and-video` — **[PARTIAL]** (#4322) `audio_transcribe` turns audio into text with Whisper,
  Apple Speech or a cloud provider, and `video_describe` describes a video and transcribes its sound. *Built:* both
  tools. *Not built:* a source with a time line to run them on and a view to read the result in, which
  `source/audio-and-video-sources.md` (queued) owns. *Test:*
  `fichero-server/tests/unit/workflows/test_video_describe_tool.py`.
- `recipe-tools.tools.research-and-agents` — **[OK]** (#4322) `research_web_search`, `research_browser_navigate`
  and `research_document_fetch` reach the web inside a sandbox that allows only http and https and refuses private
  addresses; `react_agent`, `agent_coordinator`, `supervisor_agent` and `swarm_agent` run a model that calls other
  tools. The agent tools are dev tier and the palette hides them unless that flag is on; the research tools have no
  flag (`recipe-tools.card.release-state-is-applied`). *Tests:*
  `fichero-server/tests/unit/llm/test_research_ssrf_security.py`,
  `fichero-server/tests/unit/api/test_research_agents_api.py`,
  `fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift`.

### D. Where a person meets a tool

- `recipe-tools.surface.tools-section-and-page` — **[PARTIAL]** (#6052) the workflow list in the main window (`WorkflowListView`) has a Tools section
  listing every tool the build offers, in its groups, and a tool's page shows its name, one sentence, ingredients,
  what it makes, the kind of model it needs with the models that fit, its release state and its own instructions; all
  of it read from the tools answers, with no table of tools in the app. No pane of the main window lists tools.
  Acceptance: the page of Transcribe Audio names a speech model and lists the installed ones; a tool added to the
  registry appears in the section with no app change. *Test:*
  `fichero/Tests/Unit/general/Views/Workflow/RecipesToolsSectionTests.swift`. *Built:* the section is in the recipe library
  (the workflow list, `fichero/fichero/Views/Workflow/Library/`) and a row opens the tool's page (`RecipeToolPageView`),
  read from `GET /api/workflows/tools/grouped`; the engine answer carries `model_kind`
  (`test_tools_answers_name_the_kind_of_model`). *Not built:* the installed models that fit a kind, and the release
  state (`recipe-tools.card.the-server-says-the-state`).
- `recipe-tools.surface.run-alone-from-the-bar-and-the-menu` — **[PARTIAL]** (#6052, #6069) a tool can be run alone on the
  selection from its page in the workflow list (`WorkflowListView`) and from the menu bar's Workflows submenu; one the selection cannot feed is dimmed with help
  that names the missing ingredient; the run is one row in the Activity window; Edit Instructions… opens the tool's
  page. Acceptance: with a page that has no lines selected, Clean Up Text is dimmed and its help reads "Needs a
  reading"; with a read page it runs and the Activity window shows one row named for the tool. *Test:* `test_run_tool_alone.py`
  (fichero-server/tests/unit/api/: one Activity job named for the tool, a speech tool with no model refused, an unknown tool 404,
  an unknown Whisper size refused in words, `cli_agent` and `write_file` refused, a setting the tool does not declare or of the
  wrong kind refused, a built-in tool's JSON Schema settings read by their `properties`, an over-long or odd tool name and an
  over-large config refused by the request model, a refused selection and a cloud refusal answered as `/execute` answers them)
  and `RunAToolAloneTests` (fichero/Tests/Unit/general/Views/Workflow/: the dimming reasons). The route passes the same door
  as `/execute` (`refuse_at_the_door`: the cloud refusal with its typed fixes, the recipe access check, the selection check) and
  a write check on the pages it names; it refuses a tool that writes a path or runs a program (`PATH_WRITING_TOOLS`:
  `cli_agent`, `write_file`, `export_documents`); its settings are bounded by the tool's schema and the request by 100
  characters of tool name, 64 settings and 20000 characters of settings. A tool that reads text is fed by `artifacts_source`,
  which the recipe access check counts as library-wide, so a collaborator whose reads differ page by page is refused it.
  *Built:* the route
  `POST /api/workflow-execution/run-tool` (`run_tool_alone_api_workflow_execution_run_tool_post`) with its contract, CLI and MCP; `WorkflowExecutionService.runToolAlone`; the
  Run Alone button on the tool's page; Project > Workflows > Run Alone ▸ with each tool dimmed by its reason. *Not built:*
  the page button reads the pages from the focused Items selection, so it is dimmed "Select a page" when the workflow list has focus;
  the app side has not been built or run by a person, so the tag stays PARTIAL.

## Build order

Not here: the Recipes window itself (`ui/recipes-window.md`), the settings fields (`ui/workflow-node-config.md`), the
source view for audio and video (`source/audio-and-video-sources.md`).

### Stage 1 — The catalogue is whole

#### Step 1.1 — Every tool has an owning line; no definition without an implementation (#4322)
- Behaviours: `recipe-tools.catalogue.every-tool-has-an-owning-line`, `recipe-tools.catalogue.no-definition-without-an-implementation`
- Tests: test_every_tool_is_named_in_a_spec (fichero-server/tests/unit/workflows/, to write); fichero-server/tests/unit/workflows/test_palette_executable_contract.py (changed)
- Size: M

### Stage 2 — A tool says what a person needs to know

#### Step 2.1 — Fichero Server says each tool's release state and applies the tier (#4322)
- Behaviours: `recipe-tools.card.release-state-is-applied`, `recipe-tools.card.the-server-says-the-state`, `recipe-tools.card.tested-is-shown`
- Tests: test_tools_answers_follow_the_tier (fichero-server/tests/unit/api/, to write); fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift (changed)
- Size: M

#### Step 2.2 — The kind of model; ingredients and what a tool makes; names in a person's words (#4322, #6029)
- Behaviours: `recipe-tools.card.kind-of-model`, `recipe-tools.card.ingredients-and-makes`, `recipe-tools.card.name-and-one-sentence`
- Tests: test_a_tool_names_its_kind_of_model (fichero-server/tests/unit/workflows/, to write); fichero-server/tests/unit/workflows/test_tool_registry.py (extended)
- Depends on: 1.1
- Size: M

#### Step 2.3 — The audio and video tools get their source (after `source/audio-and-video-sources.md`)
- Behaviours: `recipe-tools.tools.audio-and-video`
- Tests: fichero-server/tests/unit/workflows/test_video_describe_tool.py (extended)
- Depends on: 2.2
- Size: S

### Stage 3 — In the app (after `ui/recipes-window.md` Step 2.1)

#### Step 3.1 — The Tools section and a tool's page (#6052)
- Behaviours: `recipe-tools.surface.tools-section-and-page`
- Tests: RecipesToolsSectionTests (fichero/Tests/Unit/general/Views/Workflow/)
- Depends on: 2.1, 2.2
- Size: M

#### Step 3.2 — A tool run alone from the bar and the context menu (#6052, #6069)
- Behaviours: `recipe-tools.surface.run-alone-from-the-bar-and-the-menu`
- Tests: RunAToolAloneTests (fichero/Tests/Unit/general/Views/Workflow/, to write)
- Depends on: 3.1
- Size: M

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | the registry, the runnable filter, every tool named in a spec, the kind of model | `fichero-server/tests/unit/workflows/` |
| API (Python) | y | the tools answers carry the state and follow the tier | `fichero-server/tests/unit/api/` |
| App (Swift) | y | the Tools section, a tool's page, a tool run alone, the palette with no gate of its own | `fichero/Tests/Unit/general/Views/Workflow/`, `fichero/Tests/Unit/general/Views/Workflow/` |
| CLI and MCP | n | generated from the same answers (`harness/surfaces-from-openapi.md`) | - |

## Open questions for the owner

1. **The 16 definitions with no implementation.** Which are wanted: the four converters (To PDF, To Word, To Excel,
   To JSON), the two sinks (Save to Library, Export), the five logic tools (IF, Switch, Loop, Filter, Merge), Custom
   LLM, and the four old image tools (Enhance, Crop, Rotate, Segment), which the newer image tools replace?
   Recommended: delete the four old image tools now; keep the others only where a step of a shipped recipe needs one,
   and delete the rest. The owner asked on 2026-12-13 what each is and whether any should be built: each is listed
   with its purpose, the step it would serve and a recommendation in `processing-model.md`, section K. Still open.
2. **Tool names in a person's words.** The designer has a table of names for steps and none for tools, and several
   tools and two groups are in the builder's words (LLM, Utility, Write KG, KG Persist / Finalize, ReAct Agent).
   Recommended: one table of tool names in `source/recipe-designer.md` beside the steps' table, ruled with it.
3. **The eight group flags the palette does not read.** Are transform, convert, logic, outputs, search, audio and
   video meant to be hidden below their tier today, as their notes say, or have they been shipping long enough to be
   promoted? Recommended: Fichero Server applies the tier as written, and each group is promoted by its own line in
   `features.yaml` once it has been looked at.
4. **The research tools on a released build.** Web Search, Browser Navigate and Document Fetch have no flag and are
   offered on every build. Recommended: they take the research feature's tier.

## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Where each app-todo lives in the app, Target
  organization) and its coverage table, which lists the 27 tools no spec names.
- The Recipes window and training proposal of 2026-12-10 (the words instructions and ingredients; a tool's page; a
  tool run alone from the bar and the context menu).
- The code at `9b60a1ae4f`: `workflows/registry.py`, `workflows/tools/`, `api/routes/workflow/workflows.py`,
  `features.yaml`, `WorkflowInspector+DataLoading.swift`.

## Open questions

- The spec is a draft the owner approves: the catalogue of tools a step can use (154 registered, 138 that run), the 27 named in no other spec. (asked 2026-12-10 in the old build order, §In order; moved #8514)
