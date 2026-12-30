# Surfaces from OpenAPI — Design Spec (#5453)

> Milestone: SwiftUI/Engine - OpenAPI
> Manual: TBD — the reference manual's MCP and CLI pages must say every tool and command comes
> from the engine's contract, and list the toolsets.
> Facts for the maintainer to write it from (no user-manual page yet): `docs/contributor_manual/manual-facts/2026-10-05.md`, section 4.
> Status: DRAFT

## Intent (the design)

Everything Fichero can do is an engine route in one OpenAPI contract
(`fichero-server/tests/contracts/openapi.json`, 831 operations). The CLI is already generated
from that contract (`fichero-server/scripts/generate_openapi_cli.py` writes
`fichero-cli/src/fichero_cli/openapi_surface_generated.py`: one command per operation). The MCP
is not. About fifty tools are written by hand in `fichero-mcp/src/fichero_mcp/` and fall behind
every time a route is added. So an agent driving a recipe finds no tool for training, evaluation,
clusters or the recipe itself (#5453), and someone has to write each missing one.

The MCP is generated the same way as the CLI, from the same contract. Adding a route adds its
tool. An agent picks **toolsets** (OpenAPI tags) at start, so it sees the tools for its job and
not all 831. Hand-written tools retire as generated ones cover their routes: one route, one tool.
The toolsets are to be the fifteen areas of the API (`architecture/server-api.md`, `server-api.areas.toolsets-are-the-areas`).

Two surfaces drive the app rather than the engine, and they are not routes:

- AppleScript: `fichero/fichero/Fichero.sdef`.
- App Intents: `fichero/fichero/Intents/`, which run on Mac, iPhone and iPad.

Their verbs open a node, select, reveal a line, or open a pane or Inspector tab. Each verb calls
the same store method the click calls. They are how an agent, a script or a UI test checks what
a person would see. This is the only way to drive iPhone and iPad from outside.

## Prior art / best practices

- The CLI generator in this repo is the model. Its exclusion list (stream and debug routes) and
  its `x-cli-required` handling of request bodies are reused, not rebuilt.
- FastMCP 2.x (`fastmcp`) has `FastMCP.from_openapi`. It is not installed: we run the official
  `mcp` SDK (`mcp.server.fastmcp`, pinned `<2` in `fichero-mcp/pyproject.toml`). A second MCP
  framework for one feature costs more than a generator of about 200 lines writing calls to
  `FicheroClient.request`.
- GitHub's MCP server exposes toolsets chosen at start (`--toolsets`). Tags as toolsets follow that
  convention.
- App Intents (`AppIntent`, `AppShortcutsProvider`) are Apple's cross-platform automation surface.
  Shortcuts and XCUITest both drive them.

## Behaviors

### A. MCP generated from the contract

- `openapi.mcp.one-tool-per-operation` **[OK]** (#5453) every operation in the contract, outside the
  shared exclusion list, has exactly one MCP tool. It is named from its tag and operation, and its
  description and parameter docs come from the route's summary, description and schema. The tool
  makes one `FicheroClient.request` call and holds no logic of its own. Built:
  `fichero-server/scripts/generate_openapi_mcp.py` writes
  `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` (825 tools; the event streams are left
  out with the exclusion list, which lives in `fichero-server/scripts/openapi_operations.py`,
  shared with the CLI generator). A tool is `fichero_<tag>_<handler>`. Pinned by
  `fichero-mcp/tests/test_mcp_generated.py` and, against the real routes,
  `fichero-server/tests/unit/mcp/test_generated_mcp_tools_reach_the_engine.py`.
- `openapi.mcp.toolsets-by-tag` **[OK]** (#5453) the MCP server starts with `--toolsets`, a list of
  OpenAPI tags, and lists only those tags' tools. The default is the recipe golden path (recipes,
  training, check, segments, documents, activity, local-models and hpc) plus what organising a
  project needs (#5568): canvas and classifications. `--toolsets all` lists every tool.
  An unknown tag is refused, naming the known ones. Pinned by `fichero-mcp/tests/test_mcp_generated.py`.
- `openapi.mcp.pictures-are-images` **[OK]** (#5568) a generated tool for a GET that answers a picture
  (a 200 offering `image/*`: a folder's canvas, a segment, a thumbnail, a run's diagram) returns MCP
  image content, so the agent sees the picture rather than a count of bytes; an answer that is not a
  picture is returned parsed, and a refusal is the same typed error. Built: the generator emits
  `_rt.image` for those routes (`generate_openapi_mcp.py`'s `image_routes`), which fetches the bytes
  with `FicheroClient.get_bytes`. Pinned by `test_a_picture_route_answers_the_agent_with_an_image` in
  `fichero-mcp/tests/test_mcp_generated.py`.
- `openapi.mcp.organise-a-project` **[OK]** (#5568) an agent organises a project through the default
  MCP surface as a historian does in the app: it groups pages into a document in their order
  (`fichero_documents_create_group`, `_reorder`, `_move`; `_ungroup` undoes it), gives the document
  a prototype (`fichero_classifications_list_values` / `_create_value` with `attributes`,
  `fichero_documents_assign_prototype`) and attribute values (`fichero_documents_update` with
  `attributes`; `_get_effective_attributes` reads them resolved), lays the folder's board out
  (`fichero_canvas_get_folder_layout`, `_save_folder_layout`, `_arrange_folder_layout`), labels it
  (`fichero_canvas_create_folder_item` and its update, delete and list), and LOOKS at it:
  `fichero_canvas_get_folder_picture` returns the board as one PNG, drawn by the engine from the
  saved layout and the stored thumbnails (`GET /api/canvas/folders/{id}/canvas-picture`: cards at
  their saved centres labelled with name and id, groups outlined with their member count, notes as
  yellow boxes, unplaced pages in a strip below, longest side bounded). Every tool is the route's
  generated tool; the picture is the one new route. Pinned end to end through the MCP protocol
  against the real routes by `fichero-server/tests/unit/mcp/test_mcp_organises_a_project.py`, and
  the picture's pixels by `fichero-server/tests/unit/api/test_canvas_picture.py`.
- `openapi.mcp.current-with-the-contract` **[OK]** (#5453) a guard regenerates the MCP module and fails
  if it differs from the committed one, as the CLI's does. A route added without regenerating
  fails the gate. Built: `scripts/check_mcp_generated_current.py` (run by
  `test_every_guard_passes_on_the_real_tree.py`); `sync_openapi_schema.sh` regenerates both
  surfaces. Pinned failing on a stale module by `fichero-mcp/tests/test_mcp_generated.py`.
- `openapi.mcp.one-route-one-tool` **[PARTIAL]** (#5453) no route has both a generated tool and a
  hand-written one. A guard lists any hand-written tool whose route a generated tool covers. That
  hand-written tool is removed, or kept only where it composes several routes, and then says
  which routes. Built: the covered hand-written tools are retired, and
  `test_one_route_one_tool` in `fichero-mcp/tests/test_mcp_generated.py` fails on any left that
  names one covered route and is not in `KEPT_SINGLE_ROUTE`. Still partial: four stay on one route
  each for what the route does not do (`fichero_docs_list` and `fichero_workflow_list` answer lean
  summaries the routes have no view for; `fichero_page_import` sends the YOLO dataset file found
  beside the labels; `fichero_use_library` sets the session's library, by its path or by the name
  the sidebar shows, #5567), and `OPERATOR_ALIASES`
  keeps the old tool names an agent configuration still calls, pointing at the generated tools.
- `openapi.mcp.mutations-act-as-the-agent` **[OK]** (#5453) a generated tool that changes data
  calls as the agent account (`_agent_client` in `fichero-mcp/src/fichero_mcp/server.py`), so the
  audit log names the agent. Reads may use the default client. Built through `_mutating_client`:
  the agent account when one is signed in; on a single-user engine with no accounts, the owner,
  labelled `client=fichero-mcp` in the audit (#4469). Pinned by
  `fichero-mcp/tests/test_mutating_client_attribution.py`.
- `openapi.mcp.reads-say-so` **[OK]** (#5584) a generated tool says whether it reads or changes
  data. A GET reads; a route that takes its question as a body but writes nothing (`POST
  /api/recipes/assemble`) is marked a read in the contract (`x-fichero-reads: true` through the
  route's `openapi_extra`), and its tool says it reads rather than "changes data". Built: the
  shared parse reads the mark into `Operation.reads` (`openapi_operations.py`) and
  `generate_openapi_mcp.py` words the tool from it. Pinned, the contract's mark and the tool's words,
  by `fichero-mcp/tests/test_mcp_reads_say_so.py::test_openapi_mcp_reads_say_so__assemble_is_a_read`,
  `…__a_write_still_says_it_changes_data`, `…__the_generator_reads_the_mark`.
- `openapi.mcp.errors-reach-the-agent` **[OK]** (#5453) a refused or failed call returns the
  engine's typed error (status and detail) as an MCP tool error. It is never an empty result.
  The error text is `{"status", "detail", "route"}` as JSON. Pinned through the MCP protocol by
  `fichero-mcp/tests/test_mcp_generated.py` and against the real routes by
  `fichero-server/tests/unit/mcp/test_generated_mcp_tools_reach_the_engine.py`.
- `openapi.mcp.answers-are-never-empty` **[OK]** (2026-10-11, the hands-on pass over every read-only tool) a
  generated tool's answer reaches the agent as one block, never none: an empty list reads `[]`, a null answer
  `null`, and a list is one JSON array, not one block per item. FastMCP gave `GET /api/machines` (`[]`) and
  `GET /api/documents/in-icloud` (`null`) as results with no content, which read as nothing said. Built:
  `openapi_runtime.as_tool`, which the server registers every generated tool and alias through. Pinned by
  `fichero-mcp/tests/test_mcp_generated.py::test_an_empty_or_list_answer_reaches_the_agent_as_one_json_block`.
- `openapi.mcp.answers-fit-an-agent` **[OK]** (2026-10-11) no generated read tool hands an agent more than 64 KB on
  a small project unless its route is marked bulk (`x-fichero-bulk: true`: the Reader's HTML views). The four lists
  that answered hundreds of KB on a ten-page project (the workflow tools, grouped and flat; the action registry; the
  workflows) take `summary` (each item's name, category and one line, no ports, schemas or prompts), a filter `q`,
  and paging (`limit`, `offset`, with `total`); an agent's tool asks for the summary by default, the contract's
  `x-fichero-agent-defaults` read into the tool by `generate_openapi_mcp.py` (the tool lists also a page of 50, the documents list a page of 25), while the app, calling with no
  parameters, keeps the whole answer. One item is one GET away whole (`/api/workflows/tools/{tool_name}`,
  `/api/workflows/{id}`, the new `/api/actions/registry/{name}`). Pinned by
  `fichero-server/tests/unit/mcp/test_answers_fit_an_agent.py`, whose guard calls every generated read tool through
  the MCP protocol. **The documents lists too (#5695):** a folder's children and the documents list take `summary`
  (an agent's default): each item without its text (`page_content`), its workflow runs or a metadata value over
  200 characters (a transcription), its name, kind, counts and dates kept; the app, calling with no parameters,
  keeps every field. *Test:* `fichero-server/tests/unit/api/test_children_answer_fits_an_agent_5695.py`.
  **The Start plan too:** `GET /api/recipes/project/start` takes `summary` (an agent's default): each step's
  candidates are its picked and recommended ones (else its first), not the whole menu, which grows with the models a
  Mac has (a reviewer's machine answered 75 KB); the app, calling with no parameters, keeps the whole menu. *Test:*
  `fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py::test_the_start_plan_for_an_agent_names_each_steps_pick_not_its_whole_menu`.
- `openapi.mcp.onboarding-journey` **[PARTIAL]** (2026-10-12) an agent onboards a project end to end through
  the generated MCP tools on their default surface: it opens the project, saves Set Up's answers and recipe,
  reads the start plan, starts, reads the run's status and summary, lists Find the Documents' proposals, accepts
  one, undoes it, and reads the training preview. Every tool it needs is listed, every answer parses and stays
  under the step's own ceiling (the accept 8 KB, a folder's children 16 KB, the start plan 32 KB), and a refusal
  is a sentence, never a traceback. Found and fixed walking it: undo was not on the default surface
  (`fichero_actions_undo` joins it); a proposal answered every join's signals (the find-documents reads and
  writes take `summary`, an agent's default, leaving out the joins, the pages looked at and the examples); every
  JSON answer was indented (now compact); a lean documents list carried every field at its default (now left
  out). *Test:* `fichero-server/tests/unit/mcp/test_onboarding_journey_through_mcp.py`, in-process, no model
  loaded (the recipe is Find the Documents on pages already read). **A recipe that reads (#5704):** the same
  checks over Start → find the lines and read them → find names → the summary, on three page images, the readers
  stubbed where the recipe tests stub them (Kraken at its runtime, spaCy's entity finder); one page read unsurely
  is left out of Names, by name and with why, and the summary warns (#5694). Found walking it: a page whose
  reading was Kraken's own pass (its lines found and read in one go) carried its certainty on the pass's lines,
  not on readings, so the bar never saw it; the certainty now falls back to the working lines'. *Test:*
  `fichero-server/tests/unit/mcp/test_reading_journey_through_mcp.py`.
- `openapi.mcp.refusals-in-words` **[OK]** (2026-10-11, the same pass; every refusal that pass met) a refusal an agent reads says what is
  missing and what to do, in words: never a route to call, an internal record's class name, or a target the
  caller did not name. Fixed: search by meaning before anything is indexed (claims, entities); the rights of a document, folder or segment asked without naming it; citing a document with no bibliographic record; and an absence is an answer, not an error: a document with no note answers an empty note (`test_document_with_no_note.py`; the app never read that route). Pinned by
  `fichero-server/tests/unit/mcp/test_refusals_an_agent_reads.py`.
- `openapi.mcp.installed-from-the-app` — **[OK]** (#509) Fichero › Install Command-Line & MCP Tools… writes `~/.local/bin/fichero-mcp`, a two-line script that execs the signed bundled engine binary with `FICHERO_RUN_MODULE=fichero_mcp.server`, and shows the Claude Code, Claude Desktop and Codex registration snippets. *Test:* none pins the script text; add `InstallToolsWindowTests` (the script names the module and the launcher path).
- `openapi.mcp.attaches-never-starts` — **[OK]** (#5512) the launcher attaches to the running app engine over its Unix socket (or TLS :8765) and never starts a second engine; with none running it says so in words. *Test:* `fichero-mcp/tests/test_launcher_attaches.py`. Built: `fichero-mcp/tests/test_launcher_attaches.py` exists and the duplicate line below carries it as [OK].
- `openapi.mcp.live-round-trip` — **[OK]** (#4465) a gate-run test starts `fichero-mcp` over stdio against a seeded engine and gets `tools/list` and one `fichero_health` call back. Extends `harness.cli-mcp-live-verified`. Built: `fichero-server/tests/integration/test_mcp_live_round_trip.py` exists and the duplicate line below carries it as [OK].

- `openapi.mcp.installed-from-the-app` **[PARTIAL]** (#509) Fichero › Install Command-Line & MCP Tools… writes `~/.local/bin/fichero-mcp`, a two-line script that execs the signed bundled engine binary with `FICHERO_RUN_MODULE=fichero_mcp.server`, and shows the Claude Code, Claude Desktop and Codex registration snippets. Built; no test pins the script text yet (`InstallToolsWindowTests`: the script names the module and the launcher path).
- `openapi.mcp.attaches-never-starts` **[OK]** (#5512; `fichero-mcp/tests/test_launcher_attaches.py`) the launcher attaches to the running app engine over its Unix socket (or TLS :8765) and never starts a second engine; with none running it says so in words. *Test:* `fichero-mcp/tests/test_launcher_attaches.py`.
- `openapi.mcp.live-round-trip` **[OK]** (#4465; `fichero-server/tests/integration/test_mcp_live_round_trip.py`) a gate-run test starts `fichero-mcp` over stdio against a seeded engine and gets `tools/list` and one `fichero_health` call back. Extends `harness.cli-mcp-live-verified`.

### B. CLI (already generated)

- `openapi.cli.one-command-per-operation` **[OK]** `generate_openapi_cli.py` writes one command per
  operation, pinned by the `test_cli_generated_*` integration tests.
- `openapi.cli.operator-rough-edges` **[OK]** (#5567) what an operator found running reads through the
  CLI. A trained model's id is accepted as the app shows it: `--model fichero-trained/<name>` (or
  the whole id with no provider) runs on the local MLX server with the whole id, because the engine's
  execute request keeps a split trained id whole (`run_model_choice`), whichever client split it.
  `workflow run <workflow> <doc>...` runs ONE run over several pages, as the Run menu runs a
  selection. A project is opened by the name the sidebar shows as well as by its path: `--library`,
  `library open` and MCP `fichero_use_library` resolve a name through `GET /api/registry/resolve`
  (404 naming the known projects; 409 naming the paths when two share the name). Pinned by
  `fichero-server/tests/unit/api/test_run_model_trained_id.py`,
  `fichero-server/tests/unit/api/test_resolve_project_by_name.py`,
  `fichero-server/tests/unit/cli/test_cli_commands.py` and `fichero-mcp/tests/test_mcp_server.py`.
  A name the registry kept with its package's extension ("Test 14.fichero") resolves by the shown name too (owner 2026-10-24; `fichero-server/tests/unit/api/test_resolve_name_kept_with_extension.py`).
- `openapi.cli.path-ids-positional` **[OK]** (#5584) every path parameter of a generated command
  is positional (`fichero docs get-children <doc_id>`, as `docs get <doc_id>`), and every
  body field and query parameter an option. The MCP tools take every argument by name, the path's
  ids under the same names (`doc_id` for both `fichero_documents_get` and
  `fichero_documents_get_children`). The rule already held for `get-children`; it did not for a `{name}`
  inside a segment (`/api/citations/document/{document_id}.bib`, the IIIF image request's
  `{quality}.{format}`), whose commands and tools sent the braces literally. Built: the shared parse
  takes every `{name}` in the path (`openapi_operations.py`). Pinned on every generated command by
  `fichero-cli/tests/test_cli_path_ids_positional.py::test_openapi_cli_path_ids_positional__get_children_takes_the_id_as_get_does`,
  `…__every_path_parameter_is_an_argument`.
- `openapi.cli.flags-say-what-they-take` **[OK]** (#5501) a generated flag's `--help` is the field's
  description from the contract (its choices and default after), never only `Request field: X`, as the
  MCP tool's parameter doc says it (one `field_doc` in `openapi_operations.py`). A list of plain values
  (`languages`, `scripts`, `document_ids`) is given by repeating the flag, as one comma-separated value,
  or as a JSON list, and its help says so; a structured field (an object, a list of objects) says it
  takes JSON. The request models of recipes, documents, segments and workflow runs describe every field.
  Pinned by `fichero-cli/tests/test_cli_flags_and_names.py::test_openapi_cli_flags_say_what_they_take__help_is_the_fields_description`,
  `…__no_generated_flag_says_only_request_field`, `…__a_list_three_ways`, `…__a_bad_json_list_is_refused`,
  `…__a_list_query_parameter_splits_too`. Built: (#8300) `fichero-cli/tests/test_cli_flags_and_names.py` gains a case for `evaluation stress-fetch`; these pins are unchanged.
- `openapi.cli.names-from-the-handler` **[OK]** (#5501) a generated command is named, as its MCP tool is,
  by the route handler's name less the words its group already says (`evaluation start`,
  `sync-folders tie`), never by cutting the group's words out of the summary sentence
  (`sync-folders tie-the-project-to-a-on-the-engine-s-disk`). The name it had before runs still, hidden,
  so a command written down keeps working. A generated command never takes the name of a hand-written
  one in the same group (typer keeps one of two). Pinned by `fichero-cli/tests/test_cli_flags_and_names.py::test_openapi_cli_names_from_the_handler__readable_name_old_name_hidden`, `…__no_group_registers_a_name_twice`, `…__hand_written_command_still_answers`.

- `openapi.cli.library-option-everywhere` **[OK]** (#8442) every command and MCP tool that needs a library
  takes the global library (`--library`, a project's name or its path; MCP: the session's library) when it is
  not given its own `library_path`: a required `library_path` falls back to it and is refused in words when
  there is none. A friendly command that takes a library by argument (`library snapshot`) resolves a project
  name the same way the global option does. Built: `_library_or_refuse` in the generated CLI module, `session_library` in
  `fichero-mcp/src/fichero_mcp/openapi_runtime.py`, and `library_snapshot` in `fichero-cli/src/fichero_cli/__main__.py`. Test: `fichero-cli/tests/test_cli_library_option_8442.py`,
  `fichero-mcp/tests/test_mcp_library_option_8442.py`.
- `openapi.cli.enum-values-in-help` **[OK]** (#8442) a query parameter or request field whose schema is an
  enum (a `$ref` to a named enum, as `initiator` of `POST /api/storage/snapshots`) says its values in its
  `--help` and its MCP parameter doc: `One of: user, ai, system.`. Built: `fichero-server/scripts/openapi_operations.py`
  resolves a parameter's `$ref` schema and names its enum values; the CLI and MCP generators regenerate from it.
  Test:
  `fichero-cli/tests/test_cli_library_option_8442.py::test_generated_enum_flag_lists_its_values_in_help`,
  `fichero-mcp/tests/test_mcp_library_option_8442.py::test_enum_parameter_doc_lists_its_values`.
- `openapi.cli.docs-list-answers` **[OK]** (#8442) `docs list` asks the engine for a lean answer (no page
  text) so a whole library (about 1,900 documents) comes back in one answer; `--full` asks for the page text
  too. An empty listing is said in words (`No documents.`), never silence. Test:
  Built: `docs_list` in `fichero-cli/src/fichero_cli/__main__.py` and the `summary` argument of `FicheroClient.list_documents`.
  Test: `fichero-cli/tests/test_cli_library_option_8442.py::test_docs_list_*`.
- `openapi.cli.docs-update-language` **[OK]** (#8442, #8460) `docs update <id> --language <name>` sets the
  document's language through the action the app uses (`document.set_language`, undoable), not the document
  PUT, which does not take a language. `--script <code>` sets the script through `PATCH /api/documents/language-script`
  with that one id (#8460). Built: `--language` and `--script` in `docs_update` (`fichero-cli/src/fichero_cli/__main__.py`).
  Test: `fichero-cli/tests/test_cli_library_option_8442.py::test_docs_update_takes_a_language_and_sends_it_as_the_action_the_app_uses`,
  `fichero-cli/tests/test_cli_language_script_8460.py::test_docs_update_script_sets_one_documents_script_through_the_same_route`,
  `fichero/Tests/Unit/general/Views/Inspector/DocumentSetScriptUndoTests.swift` (the app's own setter registers the undo step).
- `docs.set-language-script` **[PARTIAL]** (#8460) a document's language (BCP 47 name) and script (ISO 15924) are
  settable per document and in bulk, by document ids, by a folder (`--folder-id`), or by a file-name prefix
  (`--name-prefix`, case-sensitive, scoped to the folder when given), from the API, CLI and MCP. Recipe steps read
  them: a document's own tag overrides the project's languages. `docs create --language --script` sets them on
  creation. Built: `document.set_language_script` and `PATCH /api/documents/language-script`
  (`fichero-server/src/fichero_server/api/routes/document/view.py`), the generated `docs set-language-script`
  and `docs create` options, the generated MCP tools `fichero_documents_set_language_script` and
  `fichero_documents_create`, and the recipe step's resolver (`workflows/tools/transcribe.py::_resolve_transcribe_language`).
  The Swift app's per-document language setter registers undo (`DocumentInspectorInfoTab+Language.swift`).
  Tests: `fichero-server/tests/unit/api/test_document_language_script_8460.py`,
  `fichero-server/tests/unit/api/test_create_document_language_script_8460.py`,
  `fichero-server/tests/unit/workflows/test_recipe_step_language_from_document_tag_8460.py`,
  `fichero-cli/tests/test_cli_language_script_8460.py`, `fichero-mcp/tests/test_language_script_tool_8460.py`, `fichero/Tests/Unit/general/Views/Inspector/DocumentSetScriptUndoTests.swift`.

### C. Driving the app: AppleScript and App Intents

- `openapi.ui.verbs-are-the-click` **[PARTIAL]** (#5453) each UI verb (open a node, select nodes,
  reveal a line in Preview, open a pane, show an Inspector tab) is an `AppIntent` in shared code.
  It calls the same store method its click calls, never a second path. On the Mac the same verb is
  an AppleScript command. Built: `fichero/fichero/Intents/UIVerbs.swift` is the one path, called by
  the intents (`Intents/FicheroUIVerbIntents.swift`: Open Project, Open Node, Select Nodes, Reveal
  Lines in Preview, Show Pane, Show Inspector Tab, Take Screenshot) and the AppleScript commands
  (`Services/AppleScriptUIVerbs.swift`: `open project`, `open node`, `select nodes`, `reveal
  segments`, `show pane`, `show inspector tab`). Open project is File ▸ Open's `openLibrary(at:)`,
  open node the sidebar's reveal, reveal a line `WindowState.revealSegments`; select, pane and tab
  are a request on the front window's `WindowState` that `ContentView.applyUIVerb` does through the
  click's own method (`setPaneVisible`, the Inspector button, the tab's scene storage). Open project
  takes a .fichero path or the name of a project the app knows (`UIVerbs.projectURL`); any other text
  is refused and nothing opens (a bare name was taken as a path under /, #6588). Pinned
  through the real `LibraryManager`, `WindowState` and `SegmentStore` by
  `fichero/Tests/Unit/general/Intents/UIVerbsTests.swift`, and the commands by
  `fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift`. Still partial: no UI test yet checks that
  the window's `applyUIVerb` changes what is on screen.
- `openapi.ui.verbs-on-every-device` **[PARTIAL]** (#5453) the UI verbs build and run on Mac, iPhone and
  iPad. A UI test on each device drives at least *open a node* and *reveal a line* through its
  intent and checks what is on screen. Built: the intents are shared code and compile for the iOS
  Simulator; on iPhone and iPad the one window state is the front one. Still partial: no UI test
  on any device drives an intent yet.
- `openapi.ui.mcp-reaches-the-verbs` **[OK]** (#5453) on the Mac, MCP `ui` tools call the AppleScript
  verbs (`fichero-mcp/src/fichero_mcp/ui_control.py` grows from its four commands). An agent can
  then check on screen what it did through the engine tools. Built: `--toolsets ui` lists
  `fichero_ui_open_project`, `fichero_ui_open_node`, `fichero_ui_select_nodes`,
  `fichero_ui_reveal_segments`, `fichero_ui_show_pane`, `fichero_ui_show_inspector_tab` and
  `fichero_ui_screenshot` (`FICHERO_UI_APP` names a built app by path). Pinned by
  `fichero-mcp/tests/test_mcp_ui_control.py`: each builds the command the sdef declares, quoted.
- `openapi.ui.screenshot` **[PARTIAL]** (#5453) an agent can ask the app for a picture of the
  window, or of one pane (Library, Preview, Reader, Inspector, Activity), saved as a PNG at a path it
  names, through the same UI verb surface (AppleScript on the Mac, an App Intent everywhere). It is
  how an agent checks on screen what it did, and how documentation screenshots are made
  (`docs/assets/<milestone>/`), never a second capture path. Ruled 2026-10-04. Built: `screenshot
  "<path>" of pane "<name>"` and Take Screenshot call `UIVerbs.screenshot`; the app draws its own
  window (`Services/FicheroUICapture.swift`: `cacheDisplay` on the Mac, `drawHierarchy` on iOS) and
  crops to the frame each pane records as it is laid out (`WindowState.paneFrames`); Activity is its
  own window on the Mac. Pinned by `UIVerbsTests` (a test window's PNG at its pixel size; a pane's
  crop is that pane's pixels; a pane not shown is refused, naming those shown). Still partial: the
  live panes' recorded frames are not yet checked in the running app.
- `openapi.ui.agents-connect-as-accounts` **[GAP]** (#5453; the owner adds the agent account in Settings › Sharing › Accounts, and `fichero auth login agent` keeps its session per engine, `sharing.cli-session-per-engine`) with Multi-user on, an agent connects to
  the engine as its own account, which the owner adds in Settings' accounts list like a person's;
  its MCP writes are audited under that account and its device. No new switch: sharing and
  Multi-user stay the only two. With Multi-user off the MCP acts as the owner, labelled
  `fichero-mcp`. Driving the app this way is also how Multi-user gets tested end to end. Ruled
  2026-10-04.
- `openapi.applescript.engine-verbs-from-the-contract` **[GAP]** (#5453) any AppleScript command that
  reaches the engine calls the generated Swift client, never a hand-built URL (see
  `automation.applescript.*` in `ui/automation.md` for the dictionary's own checks: #5258, #5259).

### D. The golden path is drivable

- `openapi.golden-path.every-step-has-a-tool` **[GAP]** (#5453) every step of
  `recipe.distil.golden-path` (recipe, Start plan, the teacher-line check, the clean set,
  training, evaluation, model nodes, cluster submit and status) has a route and therefore a
  generated tool. A missing route is engine work, filed against the step's own spec.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Python) | y | generator: naming, exclusions, toolsets; drift guard | `fichero-mcp/tests/test_mcp_generated.py` |
| Backend (pytest) | y | a generated tool calls the live route and returns its result | `fichero-server/tests/unit/mcp/test_generated_mcp_tools_reach_the_engine.py` |
| MCP | y | toolsets list the right tools; errors are typed | `fichero-mcp/tests/test_mcp_generated.py`, `fichero-server/tests/integration/test_mcp_server_contract.py` |
| CLI | y | one command per operation | `fichero-server/tests/integration/test_cli_generated_*` |
| Click-around (XCUITest, Mac) | y | an intent drives what the click drives | planned |
| iPhone (iOS) | y | open a node, reveal a line through intents | planned |
| iPad | y | same | planned |

## Order of work

1. The generator plus toolsets plus the drift guard (A1–A3), with tests.
2. Retire the hand-written tools that are now covered (A4), and move mutations to the agent
   account (A5).
3. UI verbs as App Intents and AppleScript commands (C).
4. Fill the golden path's missing routes (D), each in its owning spec.
