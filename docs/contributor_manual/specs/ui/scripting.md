# Scripting: AppleScript, the command line and MCP as one capability — Design Spec (#8209)

> Milestone: automation
> Manual: TBD — a "Scripting Fichero" page for the reference manual: installing `fichero` and `fichero-mcp`, the one
> verb table, where a script may read and write files, and each permission prompt a person will see and why.
>
> **Status: DRAFT.** Written 2026-12-20 from the owner's issue #8209 (2026-12-19: the dictionary, the command-line
> tool and the MCP server are how agents use Fichero, so they must work reliably on the shipped build) and a read of
> the code at `origin/integration`. This file is the home of scripting; `ui/automation.md` deferred it here (its three
> `automation.applescript.*` lines carry a note pointing here). How the CLI commands and MCP tools are generated from
> the engine's OpenAPI contract is owned by `harness/surfaces-from-openapi.md` and is not repeated.

Legend: **[OK]** built · **[GAP]** decided, not built · **[BROKEN]** the code contradicts the rule ·
**[PROPOSED]** not yet ruled. Paths are under `fichero/fichero/` unless they start with `docs/`, `scripts/`,
`fichero/Tests/`, `fichero-cli/`, `fichero-mcp/` or `fichero-server/`. Line numbers are from 2026-12-20 and drift; the
symbol is the anchor.

## Intent

An agent or a script does through any of the three surfaces what a person does with the mouse: open a project, find a
page, open it, read and change its sources, run a recipe, look at the result. The three surfaces are one capability
with one set of verbs. A verb has the same name, the same arguments and the same result on each surface, and every
result that names a thing carries its id, so the next command can act on it. A failure says why in words, never a bare
error number. A file is read or written only where the person can find it again, and every permission prompt is
explained before it appears.

## The three surfaces today

| Surface | Where | What it reaches |
|---|---|---|
| AppleScript | `Fichero.sdef` (Fichero Suite :32) | hand-written UI verbs (#5453): open project :86, open node :92, select nodes :98, reveal segments :107, show pane :121, show inspector tab :127, screenshot :152; run, stop, pause, resume, status and chains (:133-:179, `Services/AppleScriptRunCommands.swift`); list workflows :188, list documents :195, search documents :208, import file :219, get document info :231 (`Services/AppleScriptCommands.swift`, through `AppleScriptBridge` in `Services/AppleScriptSupport.swift:114`); and one generated verb per registered action (`FicheroActionCommand`, JSON in and out, `POST /api/actions/invoke`), written by `scripts/check_sdef_current.py` between its marker comments |
| Command line | `fichero` (`fichero-cli/src/fichero_cli/__main__.py`, Typer) | hand-written groups (docs, workflow, threads, kg, library, …, :30-:67) and one generated command per OpenAPI operation (`openapi_surface_generated.py`); no UI verb |
| MCP | `fichero-mcp` (`fichero-mcp/src/fichero_mcp/server.py`, FastMCP) | generated tools per OpenAPI operation chosen by toolset (`openapi_tools_generated.py`, `DEFAULT_TOOLSETS` :57); a few hand-written tools (health :242, workflow run :254, use library :302, docs list :326, workflow list :367, page import :398); the `ui` toolset (`ui_control.py`, `UI_TOOLS` :151), which runs the AppleScript UI verbs through `osascript` (`_run` :165) |

Both command-line tools are shell scripts that Fichero ▸ Install Command-Line & MCP Tools… writes
(`Views/Settings/Tools/InstallToolsWindow.swift`, `script(module:)` :119). Each sets `FICHERO_RUN_MODULE` and execs
the bundled engine binary (`launcherBinary` :114), which runs the named module
(`fichero-server/src/fichero_server/__main__.py:376`, a whitelist).

## The verb table (one capability)

| Verb | AppleScript | Command line | MCP |
|---|---|---|---|
| open project | `open project` (answers the project id, `Services/AppleScriptUIVerbs.swift:43`) | — | `fichero_ui_open_project` |
| open node | `open node` (takes an id, :55) | — | `fichero_ui_open_node` |
| select nodes, reveal segments, show pane, show inspector tab | the four verbs (:67-:108) | — | `fichero_ui_select_nodes`, `…_reveal_segments`, `…_show_pane`, `…_show_inspector_tab` |
| screenshot | `screenshot` (`Services/FicheroUICapture.swift:22`) | — | `fichero_ui_screenshot` |
| list documents | `list documents` (names, `AppleScriptSupport.swift:242`) | `fichero docs list` (:2278) | `fichero_docs_list` |
| search | `search documents` (names, else the id, :260) | `fichero search` (:2087) | the generated search tool |
| list workflows, run workflow | `list workflows` (names, :201), `run workflow` | `fichero workflow list`, `fichero workflow run` | `fichero_workflow_list`, `fichero_workflow_run` |
| import a file | `import file` (answers an id) | `fichero import` (:946) | `fichero_page_import` |
| document info | `get document info` | `fichero docs get` (:2345) | the generated document tool |
| any registered action | one generated verb per action | `fichero actions invoke` (generated) | `fichero_actions_invoke` |
| any engine route | — (only through the actions) | one generated command per operation | one generated tool per operation |

The rows marked — are the gaps `scripting.ui-verbs-in-the-cli` and `scripting.one-verb-table` close. An engine route
with no action behind it has no AppleScript verb on purpose: a route is a reachable engine call, a verb is what a person
can do; the table names each such exclusion with its reason.

## Behaviors

- `scripting.install-tools-run-in-this-build` — **[OK]** (#8356) the `fichero` and `fichero-mcp` wrappers the Install
  window writes run in the build that wrote them: the embedded Fichero Server when the bundle has it, else (Dev Local,
  which embeds none) the checkout's engine Python (`scripts/start_dev_local_engine.sh --print-python`) running
  `-m <module>` with the checkout's `src` folders on `PYTHONPATH`. With neither, both Install buttons are disabled and
  the window says why. Built: `ToolLauncher` (`fichero-core/Sources/FicheroCore/Install/ToolLauncher.swift`),
  `Views/Settings/Tools/InstallToolsWindow.swift`. Acceptance: a bundle without the embedded server and with no checkout gives a reason and no script. *Test:*
  `fichero/fichero-core/Tests/FicheroCoreTests/ToolLauncherTests.swift`.
- `scripting.install-tools-self-check` — **[OK]** (#8356) after each install the app runs the wrapper once, off the
  main thread: `fichero --version` for the CLI, an MCP `initialize` handshake for `fichero-mcp`. A failure shows the
  exit status and output, in red, instead of "Installed". `fichero --version` prints the version and exits 0 with no
  engine, also when run from a checkout through `PYTHONPATH`. Built: `fichero_cli/formatters.py` `version_option`.
  Acceptance: a missing wrapper target shows "Failed:" with the exit status and output. *Test:*
  `fichero-cli/tests/test_cli_version_8356.py`; `fichero/Tests/Unit/general/App/InstallToolsWindowTests.swift`;
  `fichero/fichero-core/Tests/FicheroCoreTests/ToolLauncherTests.swift` (`theSelfChecksNameTheExactFailure`).

- `scripting.one-verb-table` — **[GAP]** (#8209) one committed table lists every verb with its AppleScript command,
  its `fichero` command and its MCP tool; every MCP tool and every hand-written CLI command has an AppleScript
  equivalent, and every AppleScript verb has a CLI command and an MCP tool, or the table gives the reason it has none.
  A guard regenerates the table from `Fichero.sdef`, the CLI's Typer tree and the MCP tool list and fails when a new
  tool, command or verb is missing from it. Acceptance: adding an MCP tool with no AppleScript verb and no listed
  reason fails the guard. *Test:* test_check_scripting_parity.py.
- `scripting.ui-verbs-in-the-cli` — **[GAP]** (#8209) the UI verbs exist on the command line as `fichero ui
  open-project`, `open-node`, `select`, `reveal-segments`, `show-pane`, `show-inspector-tab` and `screenshot`, running
  the same AppleScript command the MCP `ui` toolset runs (one module, `ui_control.py`, never a copy). Acceptance: `fichero
  ui open-node <id>` builds the same `osascript` command as `fichero_ui_open_node`. *Test:* test_cli_ui_verbs.py.
- `scripting.results-carry-ids` — **[BROKEN]** (#8209) every result that names a thing carries its id: `list
  documents`, `search documents` and `list workflows` answer records `{id, name}` (AppleScript records, JSON objects on
  the CLI and MCP), so `open node (id of item 1 of (search documents "x"))` opens the first hit. Today they answer
  names (`AppleScriptSupport.swift:242`, :201) or a name with the id only when the name is absent (:260), and `open node`
  takes an id, so a script cannot get from a search to a page. *Test:*
  `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift` (a new case for this line).
- `scripting.list-documents-works` — **[BROKEN]** (#8208) `list documents` answers the project's documents on the
  shipped build. Today it fails with error 1: every refusal in `Services/AppleScriptCommands.swift` (:101, :120, :142)
  sets `NSInternalScriptError`, so the engine's reason never reaches the script. Acceptance: on the installed App Store
  build with a project open, `list documents` answers a non-empty list. *Test:* smoke_installed_automation.sh.
- `scripting.errors-say-why` — **[GAP]** (#8208) a refused command's error message is the engine's words or the app's
  reason (as `AppleScriptBridgeError.engineRefused` already carries, `AppleScriptSupport.swift:15`), and its number
  tells the kinds apart (no project open, not found, refused, engine down) instead of 1 for all. The CLI and MCP give
  the same words. Acceptance: `open node "missing"` fails with a message naming the id and "not found". *Test:*
  `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift` (a new case for this line).
- `scripting.screenshot-whole-window` — **[BROKEN]** (#8208) `screenshot` with no pane saves the window as a person
  sees it: the toolbar, the sidebar and the title bar included. Today `render` draws `window.contentView` only
  (`Services/FicheroUICapture.swift:101`), which leaves out the toolbar and the sidebar's title-bar area. Acceptance:
  the PNG's height equals the window frame's, and the toolbar's pixels are in it. *Test:*
  `fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift` (a new case for this line).
- `scripting.files.written-where-the-caller-reads` — **[BROKEN]** (#8208) a command that writes a file (screenshot,
  export) writes it at the path the script gave when that path is in a folder the person has granted, and answers the
  real absolute path. When the path is outside every grant, the app asks once with a save panel opened on that folder,
  naming the command and the path, and keeps the folder as a bookmark so the next write does not ask. It never writes
  into the container in place of the path asked for. Today `write` expands `~` with `expandingTildeInPath`
  (`Services/FicheroUICapture.swift:144`), which in the sandbox is the container's home, so `~/Desktop/shot.png` lands
  inside the container. *Test:* FicheroUICaptureTests.swift.
- `scripting.files.reads-what-the-person-granted` — **[GAP]** (#8209) a command that reads a file (import file,
  `fichero import`, `fichero_page_import`) reads any file in a folder the person has granted (an open project, a
  folder chosen in an open panel and kept as a bookmark); a path outside every grant fails with a message naming the
  path and saying how to grant it (open the folder once in Fichero), never a bare permission error. *Test:*
  `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift` (a new case for this line).
- `scripting.permissions.explained` — **[GAP]** (#8209) each prompt a script can cause is named before it appears and
  explained when it is refused: the system's Automation prompt ("Terminal wants to control Fichero", the first time a
  terminal or an agent host sends Fichero an Apple Event), and Fichero's own save and open panels for files. The
  Install window lists both; a refused Apple Event (`-1743`) reaches the CLI and MCP as a sentence naming System
  Settings ▸ Privacy & Security ▸ Automation, not `osascript`'s stderr (today `AppleScriptError` passes stderr through,
  `fichero-mcp/src/fichero_mcp/ui_control.py:39`). A protected decision is asked in the app, as
  `automation.applescript.protected-decisions-ask-in-the-app` sets out. *Test:*
  `fichero-mcp/tests/test_mcp_ui_control.py` (a new case for this line).
- `scripting.install.default-folder-on-path` — **[BROKEN]** (#8205) the Install window's save panel opens in a folder
  on the person's command path that this account can write: `/usr/local/bin`, else `/opt/homebrew/bin`, the first that
  exists and is writable; else `~/.local/bin`, else `~/bin` under the real home, the first that exists and is writable;
  else `~/.local/bin`, created first. After the install it says whether the folder the file went into is on the PATH,
  with the line to add when it is not, and the MCP registration snippets use the chosen folder. Today the panel is
  pointed at `~/.local/bin` without creating it, and the shipped build opens on Documents, off the PATH. *Test:*
  `ToolInstallLocationTests.swift` (the choice) and `InstallToolsWindowTests.swift` (the folder is created, the note).
- `scripting.install.shims-launch` — **[BROKEN]** (#8207) on the App Store build, the installed `fichero --help` prints
  its help and `fichero-mcp` answers an MCP `initialize`. Today both crash at launch with an App Sandbox trap: the shim
  execs the engine binary from a shell, and that binary is signed with only `app-sandbox` and `inherit`
  (`FicheroEngineAppStore.entitlements`), which the system lets start only as the child of a sandboxed parent. Which
  signed binary the shims exec instead is not settled here (an open question below). *Test:*
  smoke_installed_automation.sh.
- `scripting.smoke.installed-app` — **[GAP]** (#8209) the release check runs the smoke test below against the signed,
  installed app, and the release fails if any step breaks. *Test:* smoke_installed_automation.sh.

## Where a script may read and write (the sandbox)

The app is sandboxed with user-selected read-write and app- and document-scoped bookmarks
(`FicheroAppStore.entitlements`). So a script reaches, and only reaches:

- **Read and write:** the open projects, any folder the person has chosen in an open or save panel (kept as a
  bookmark), and the app's container.
- **Write a new file elsewhere:** only after a save panel the person answers (`scripting.files.written-where-the-caller-reads`).
- **The engine** inherits the app's static rights only; a panel grant is not inherited and travels as a
  security-scoped bookmark (the note in `FicheroEngineAppStore.entitlements`). A CLI or MCP path argument is resolved
  by the app against these grants, never by the shim's own process.

## The installed-app smoke test

A script, `smoke_installed_automation.sh` (new), run by the release check after the signed build is installed in
`/Applications`, on a standard (non-admin) account with a fixture project. It follows
`scripts/smoke-release-embedded-backend.sh` in launching the installed app, not the build product. Each step fails the
run with the command and its output:

1. **Install the shims** as the Install window does (the same `script(module:)` text, written to a fresh
   `~/.local/bin`), and check they are executable.
2. **`fichero --help`** exits 0 and prints the command groups; `fichero health` answers ok.
3. **MCP:** start `fichero-mcp`, send `initialize`, read the result, then call one tool (`fichero_health`) and check
   its answer; then `tools/list` includes the `ui` tools when `--toolsets ui` is given.
4. **AppleScript round trip** through `osascript`: `open project` on the fixture (answers an id); `search documents`
   for a word the fixture holds (answers records with ids); `open node` with the first id (answers true); `screenshot`
   to a path in a granted folder outside the container; then the PNG exists at that path, and its size is the window
   frame's.

The same steps run through the CLI (`fichero ui …`) and MCP (`fichero_ui_…`) once `scripting.ui-verbs-in-the-cli` is
built. `automation.applescript.every-command-smoke-tested` (`ui/automation.md`) is the wider test of every dictionary
command against the built app; this one is the installed, signed app and the three surfaces end to end.

## Owned elsewhere (not repeated here)

| Lines | Spec | What |
|---|---|---|
| the generated CLI commands and MCP tools, toolsets | `harness/surfaces-from-openapi.md` | one command and one tool per OpenAPI operation |
| `automation.applescript.debug-dictionary-loads`, `automation.applescript.every-command-smoke-tested`, `automation.applescript.protected-decisions-ask-in-the-app` | `ui/automation.md` | the Debug dictionary, the every-command test, protected decisions |

## Open questions

- Which binary the shims exec on the App Store build (#8207): a second helper signed with its own sandbox entitlements
  that talks to the running app's engine socket, or the app itself in a command-line mode. Not ruled.
- Whether an engine route with no action behind it gets an AppleScript verb through one generic `call route` verb, or
  stays CLI and MCP only (the table's exclusions). Not ruled.

## What the person sees

- **Where it opens:** Fichero ▸ Install Command-Line & MCP Tools… installs `fichero` and `fichero-mcp` and lists the
  snippets to register the MCP server; scripts then run from Terminal, Script Editor or an agent host.
- **Install window states:** while the app works out what this build can run, the buttons are disabled under "Checking
  what this build can run…"; a build with nothing to run shows the reason in red and keeps them disabled; after an
  install the row says "Installed <path>" in green, or "Failed: …" in red with the self-check's exact failure.
- **Empty:** with no project open, a verb that needs one fails with "No project is open" instead of an empty list.
- **Loading:** a long command (run workflow, import) shows its job in Activity, as the click does; the script waits or
  polls its status.
- **Error:** a refused command says why in words on every surface (`scripting.errors-say-why`); a refused Automation
  prompt names the System Settings pane to change (`scripting.permissions.explained`).
- **Acceptance:** in the Install window, a Dev Local build shows both Install buttons enabled and, after an install,
  "Installed <path>" only when `fichero --version` and the `fichero-mcp` handshake ran; a build with nothing to run
  shows the reason with the buttons disabled. On the installed App Store build, `fichero --help`, an MCP `initialize` and one tool call, and an
  AppleScript open project, search, open node and screenshot all work, and the screenshot is the whole window at the
  path asked for.

## Build order

### Stage 1 — The installed tools start (#8205, #8207)

#### Step 1.1 — The shims launch on the App Store build (#8207)
- Behaviours: `scripting.install.shims-launch`
- Tests: smoke_installed_automation.sh
- Size: M

#### Step 1.2 — The installer opens on a folder on the PATH (#8205)
- Behaviours: `scripting.install.default-folder-on-path`
- Tests: InstallToolsWindowTests.swift
- Depends on: 1.1
- Size: S

### Stage 2 — AppleScript tells the truth (#8208, #8209)

#### Step 2.1 — Results carry ids (#8209)
- Behaviours: `scripting.results-carry-ids`
- Tests: fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift
- Size: M

#### Step 2.2 — list documents works and errors say why (#8208)
- Behaviours: `scripting.list-documents-works`, `scripting.errors-say-why`
- Tests: fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift, smoke_installed_automation.sh
- Size: M

#### Step 2.3 — The whole window, at the path asked for (#8208)
- Behaviours: `scripting.screenshot-whole-window`, `scripting.files.written-where-the-caller-reads`, `scripting.files.reads-what-the-person-granted`
- Tests: fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift, FicheroUICaptureTests.swift, fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift
- Size: M

### Stage 3 — One capability (#8209)

#### Step 3.1 — The verb table and its guard (#8209)
- Behaviours: `scripting.one-verb-table`
- Tests: test_check_scripting_parity.py
- Size: M

#### Step 3.2 — The UI verbs on the command line (#8209)
- Behaviours: `scripting.ui-verbs-in-the-cli`
- Tests: test_cli_ui_verbs.py
- Size: S

#### Step 3.3 — Permission prompts explained (#8209)
- Behaviours: `scripting.permissions.explained`
- Tests: fichero-mcp/tests/test_mcp_ui_control.py
- Depends on: 3.2
- Size: S

### Stage 4 — The release proves it (#8209)

#### Step 4.1 — The installed-app smoke test in the release check (#8209)
- Behaviours: `scripting.smoke.installed-app`
- Tests: smoke_installed_automation.sh
- Depends on: 1.1, 1.2, 2.1, 2.2, 2.3
- Size: M
