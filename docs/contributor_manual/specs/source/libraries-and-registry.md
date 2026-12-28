# Libraries and the registry — what a person opens — Design Spec (#1131, #1661, #7174)

> Milestone: engine-startup-lifecycle
> Manual: TBD — the "Libraries" section needs a page "Opening and closing a library": what a library is on disk, the
> list of known libraries, open, close and release, and what happens when two libraries have the same name.

> **Groomed 2026-12-27** against the code at `c3f8b8ff67` (Spec track: libraries-and-registry): tags re-read with the tests run
> (224 of 225 pass; the one red is named under `open-is-live`), the build order cut into waves of small steps.
> **Status: DRAFT 2026-12-10, awaiting the owner's approval.** Proposed by the Fichero Server surface review of
> 2026-12-10 (its Spec coverage section, new spec 3): the registry and library operations had no owning spec, four of
> them were named in no spec, and the thing a person opens is called library, registry and project by turns. Written
> from the code at `3dfa6776a1`.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the rule.
>
> **Owns / Does not own.** This spec OWNS what a library is on disk and in the registry: the package, the list of
> known libraries, the list of open ones, add, close, resolve by name, recency, the one Unicode form of a path and the
> collision of two libraries whose names differ only by that form, and the one word for what a person opens. It does
> NOT own: release, which stops a library's work and keeps it listed (`harness/engine-startup-lifecycle.md`,
> `engine.release-keeps-the-project-registered`); snapshots, their schedule and restore
> (`safety/undo-trash-rollback.md`, `safety.snapshot.*`), of which this spec says only that a merge takes one first;
> which folders Fichero Server may read and who the owner is (`source/rights-and-access.md`); a development server
> refusing real libraries (`ai/local-runtimes.md`); the path names of the API (`architecture/server-api.md`); a
> library shared from another Mac (`transport/library-sharing.md`); vocabularies kept per library
> (`source/attributes-and-prototypes.md`, `kg/ontological-layer.md`); the library's table and its view modes
> (`ui/library-view-modes.md`).

## Intent (the design)

Opening a library is the first thing a person does, and closing one is the last. A library is one package on disk
that a person can see in the Finder, copy and back up. Fichero Server keeps a short list of the libraries it has been
shown, so the app, the CLI and an agent can offer them by name without being told a path. Three verbs act on that
list and they must not be confused: **open** makes a library known and ready; **release** stops its work and leaves
it listed; **close** takes it off the list. None of them deletes anything on disk.

Two things are unsettled and this spec states them. The word: the paths say registry and library, the answers and the
app say project. And a name can be written in two Unicode forms that look the same, so two packages can carry one
visible name; Fichero Server can find and merge such a pair, and nothing in the app says so.

## What exists today (read at `3dfa6776a1`)

- **The package.** A library is a folder whose name ends in `.fichero`, holding `fichero.duckdb`, `files/` and
  `vectors/`. `POST /api/library` (`fichero-server/src/fichero_server/api/routes/library/core.py`) makes one inside
  an allowed location, answers `created=False` for one that exists, and registers it. A request that names a library
  that is not on disk never makes it (#5136).
- **The registry.** One record per known library (`KnownLibrary`: path, name, added, last accessed) in Fichero
  Server's own global library, not in any one library. Eight operations in `api/routes/library/registry.py`:
  `GET /api/registry` (known, newest access first), `GET /api/registry/open` (the connections held now, not stored),
  `GET /api/registry/resolve` (one library by name), `POST /api/registry/add`, `POST /api/registry/release`,
  `POST /api/registry/update-access`, `DELETE /api/registry/{path}`, and the two under
  `/api/registry/unicode-collisions`.
- **Unicode.** Every path is stored and compared in the composed form (`nfc_path`). The collision scan looks at the
  registry and at the sibling packages of each known library; the merge is the audited action
  `library.unicode_merge`, loopback only.
- **Recency.** `add` stamps last accessed on a library already known. `update-access` stamps it too, is called only
  by the CLI's `library open`, and also closes the library's connection.
- **In the app.** `fichero/fichero/Models/KnownLibraryRegistryStore.swift` reads the known and open lists, notes a
  library when a window opens it and on reconnect (`add`), and removes it for Close Project (`DELETE`). The app calls
  neither resolve, release, update-access nor the collision operations. Its words are Project and Close Project.
- **The CLI.** `library list`, `add`, `remove`, `create`, `clone`, `open`, `close`, `reset`, `delete`, `snapshot`,
  `snapshots`, `restore`, `unicode-collisions`; `close` and `remove` are the same act.

## What the person sees

Drafted from the surface review; the collision alert is not built. The main window shows libraries in its sidebar and
nothing else of the registry: it has no Activity pane and no Models pane, and a library's running work is read in the
Activity window.

- **Opener.** The File menu: New, Open…, Open Recent (the known libraries, most recent first) and Close, which acts
  on the key window's library. The sidebar lists the open libraries; a library's context menu has Close too.
- **Close.** The library leaves the sidebar and the Open Recent order keeps it; nothing on disk changes. Work going in
  it is stopped at a safe point and waits for the next open.
- **Two libraries with one name.** When a library is opened and another known or neighbouring package has the same
  name in the other Unicode form, an alert opens on that window: it names both, with each one's size, number of
  sources and date changed, says which one will be kept, and offers Merge…, Keep Both and Cancel. Merge is the
  owner's act and says first that a snapshot of each is taken.
- **Empty.** With no known library, Open Recent is dimmed and the first window shows the system's empty-content view
  with New Library… and Open….
- **Loading.** The sidebar shows the libraries the app last had open at once and corrects them when Fichero Server
  answers; no placeholder rows.
- **Error.** A library that is no longer on disk stays in Open Recent, dimmed, with help that says where it was;
  choosing Open… on a folder that is not a library says so in an alert. A merge that could not take its snapshots
  changes nothing and says which snapshot failed.
- **Acceptance.** A person opens two libraries, closes one, quits, and finds on the next launch the one still open
  and the other first in Open Recent.

## Behaviours

### A. The package

- `libraries.package.one-folder` — **[OK]** (#1661) a library is one `.fichero` package with its database, its files
  and its search vectors; creating one is refused outside an allowed location and for a name without the extension,
  creating one that exists changes nothing, and a new one is ready to query at once and is registered. *Test:*
  `fichero-server/tests/unit/api/test_routes_library.py`.
- `libraries.package.a-missing-one-is-never-made` — **[OK]** (#5136) a request naming a library that is not on disk
  is refused and leaves no folder behind. *Test:* `fichero-server/tests/unit/api/test_missing_library_not_created.py`.

### B. Known and open

- `libraries.registry.known-is-global` — **[OK]** (#1131) the list of known libraries is kept by Fichero Server
  itself, outside every library, so it answers with no library named, and two libraries see the same list.
  *Test:* `fichero-server/tests/unit/db/test_library_registry.py`.
- `libraries.registry.open-is-live` — **[PARTIAL]** (#1131) the list of open libraries is the connections held now, read
  without opening anything and never stored. *Built:* all of that; each entry now also carries `volume_kind` and
  `volume_warning`. *Not asserted:* the test names the old four-key entry and fails on the two new keys
  (`test_open_inventory_reflects_live_manager_handles`, red at `c3f8b8ff67`). Test (to write): the same test updated to
  the six keys, nothing else loosened. Step 1.2. *Test:* `fichero-server/tests/unit/db/test_library_registry.py`.
- `libraries.registry.add-makes-known-and-ready` — **[OK]** (#5464) adding a library records it (or stamps its last
  access when known), opens its connection, and, when the owner on this Mac asks, lets Fichero Server serve that
  exact package wherever it is; a path that does not exist or is not a `.fichero` package is refused. *Test:*
  `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`.
- `libraries.registry.close-forgets-and-deletes-nothing` — **[OK]** (#1661) closing a library closes its connection,
  takes it off the known list and withdraws the owner's allowance for it; closing one that is not listed succeeds;
  the package is untouched. *Test:* `fichero-server/tests/unit/api/test_nfc_path_boundaries.py`.
- `libraries.registry.three-verbs` — **[PARTIAL]** (#5563, #7174) open, release and close are three acts with three
  names on every surface. *Built:* the three operations (add, release, delete) and the CLI's `close`. *Not built:*
  the CLI has `remove` and `close` for one act and an `open` that closes (below; Step 1.4); the operation for open is
  named add and the one for close is a DELETE on the registry; release has no command in the app (the engine's names
  stay; the app half is owed to `harness/engine-startup-lifecycle.md`). Acceptance: each surface
  has exactly open, release and close for a library, each documented by what stays listed and what stops. *Tests:*
  `fichero-server/tests/unit/api/test_release_project.py`, `fichero-server/tests/unit/cli/test_cli_commands.py`.
- `libraries.registry.resolve-by-name` — **[OK]** (#5567) a library can be found by the name a person sees: an exact
  path first, then the shown name without the extension and ignoring case; no match is refused with the known names,
  and two matches are refused with their paths. *Tests:*
  `fichero-server/tests/unit/api/test_resolve_project_by_name.py`,
  `fichero-server/tests/unit/api/test_resolve_name_kept_with_extension.py`.
- `libraries.registry.opening-records-recency` — **[BROKEN]** (#1131) opening a library is what records its last
  access, and nothing else is needed. Today a second operation, `POST /api/registry/update-access`, stamps it for the
  CLI's `library open`, and that operation first closes the library's connection, so the command named open stops
  the library's work. Acceptance: `library open` leaves the library in the open list with its last access stamped,
  and the contract has no update-access operation. *Test:* to write, test_open_stamps_recency_and_keeps_it_open
  (`fichero-server/tests/unit/api/`). Steps 1.1 and 2.1.
- `libraries.registry.one-operation-for-open` — **[GAP]** (#1131) the contract, the generated client, the CLI client and
  the MCP tools carry no `update-access` operation; `add` is the one that opens and stamps. Test (to write):
  `test_registry_has_no_update_access_operation.py` (`fichero-server/tests/unit/api/`). Step 2.1.

### C. One name, two Unicode forms

- `libraries.unicode.one-stored-form` — **[OK]** (#3076) a library's path is stored and compared in the composed
  form at every boundary (the header, the registry, the connection cache, the owner's grants), so a library added in
  one form is found and closed in the other. *Tests:* `fichero-server/tests/unit/api/test_nfc_path_boundaries.py`,
  `fichero-server/tests/unit/api/test_owner_granted_folder_either_unicode_form.py`.
- `libraries.unicode.collision-is-found` — **[OK]** (#3076) the scan reports each pair of packages whose paths are
  equal in the composed form and differ as written, among the known libraries and their neighbours on disk, with each
  one's size, number of sources and date, and whether the two are one package under two names or two packages.
  *Test:* `fichero-server/tests/unit/api/test_unicode_library_collision_detector.py`.
- `libraries.unicode.merge-is-safe` — **[PARTIAL]** (#3076) merging a pair keeps the one written in the composed
  form (else the larger), takes a snapshot of each with its files first and stops if either fails, copies the other's
  sources, files, notes, marks and names into it without duplicating what both hold, renames the other package aside
  rather than deleting it, takes it off the known list, writes a journal of what went where, and is recorded as
  `library.unicode_merge`; asking twice merges once. *Built:* all of that, for a caller on this Mac. *Not built:* the
  answer has no declared shape in the contract; the refusal for a caller who is not the owner is not tested through
  the route. *Test:* `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`.
- `libraries.unicode.the-person-is-told` — **[GAP]** (#3076) when a library is opened and the scan finds it in a
  pair, the window says so in an alert that names both and offers Merge…, Keep Both and Cancel; Keep Both is
  remembered for that pair. Today only the CLI's `library unicode-collisions` shows a pair, and nothing offers the
  merge. Acceptance: opening the second of a synthetic pair shows the alert once; Merge… leaves one library open
  holding both sets of sources and one package renamed aside. Test (to write): UnicodeLibraryCollisionDecisionTests
  (the pair found on open, shown once, Keep Both remembered; Step 2.2) and UnicodeLibraryCollisionAlertTests (the
  alert's three buttons and the merge call; Step 3.3), in `fichero/Tests/Unit/general/Views/Library/`.
- `libraries.unicode.the-open-finds-the-pair` — **[GAP]** (#3076) the app asks the collision scan when a library is
  opened and keeps the answer for that pair; nothing in the app calls the scan today. Test (to write):
  UnicodeLibraryCollisionDecisionTests. Step 2.2.

### D. The word

- `libraries.word.library-everywhere` — **[GAP]** (#7174; ruled by the owner 2026-12-13) one thing, two words, each
  in its own place: a person reads **project** (menus, windows, alerts, Help), and Fichero Server's paths, schemas
  and refusals say **library**. A project is the library in the sidebar; neither side uses a third word, and
  registry is not a word a person or a client reads. No other thing is called a project on any screen ("Project and
  library", below). The engine's older names that say project for the library (the seven `/api/recipes/project`
  paths, the set-up and facts schemas, the words resolve and release answer in) are kept, listed in one allowlist
  that only shrinks, and no new path or schema adds one. Acceptance: a scan of the app's strings finds "library" in
  no sentence a person reads and "project" for nothing but the library; a scan of the contract finds "project" for
  the library only in the allowlist. Test (to write): `ProjectWordScanTests.swift` (the app's strings, with a list
  that only shrinks; Step 3.2) and the allowlist test of `libraries.word.engine-allowlist`.
- `libraries.word.engine-allowlist` — **[GAP]** (#7174) the engine's paths and schemas that say project for the library
  are listed once, in a data file that only shrinks, and a new path or schema that says project for the library fails.
  Test (to write): `test_contract_project_word_allowlist.py` (`fichero-server/tests/unit/api/`). Step 3.1.

### E. In the app

- `libraries.surface.known-and-open-lists` — **[PARTIAL]** (#1131, #5652) the File menu's Open Recent and the
  sidebar are read from Fichero Server's known and open lists, a library is noted when a window opens it and again
  after a reconnect, and Close takes it off both. *Built:* the store, the note on open and on reconnect, Close.
  *Not built:* a library missing from disk is not shown dimmed with where it was (Open Recent already survives Close:
  it is the app's own `LibraryRecents`, not the registry; Step 1.5); the empty state of a first window (`libraries.surface.first-window-is-empty`, Step 2.3).
  Open Recent is dimmed when it is empty (built, no test). Test (to write): `LibraryRecentsMissingTests` (Step 1.5);
  `FirstWindowEmptyStateTests` (Step 2.3). *Tests:* `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`,
  `fichero/Tests/Unit/general/App/ProjectNamingTests.swift`.

- `libraries.surface.first-window-is-empty` — **[GAP]** (#7499) a first window with no known library shows the system's
  empty-content view with New Library… and Open…, not a blank window. Test (to write): `FirstWindowEmptyStateTests`
  (`fichero/Tests/Unit/general/App/`). Step 2.3.

## Build order

Not here: release (`harness/engine-startup-lifecycle.md`), snapshots (`safety/undo-trash-rollback.md`), the path
renames (`architecture/server-api.md`). A wave is Step N.x; a step never depends on a later wave, and steps in one
wave that touch one file say After.

### Stage 1 — Wave 1: the three verbs, the merge answer, the missing library

#### Step 1.1 — `library open` records recency and keeps the library open (#7497)
- Behaviours: `libraries.registry.opening-records-recency`
- Tests: test_open_stamps_recency_and_keeps_it_open (fichero-server/tests/unit/api/, to write)
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`library_open` calls the add operation, not update-access), `fichero-cli/src/fichero_cli/client.py` (call site only), `test_open_stamps_recency_and_keeps_it_open.py` (in `fichero-server/tests/unit/api/`) (new)
- Done when: test_open_stamps_recency_and_keeps_it_open (after `library open` the library is in `/api/registry/open` and its last access is later than before)
- Size: S

#### Step 1.2 — the open-inventory test names the current entry (#9047)
- Behaviours: `libraries.registry.open-is-live`
- Tests: fichero-server/tests/unit/db/test_library_registry.py (changed)
- Files: `test_library_registry.py` (in `fichero-server/tests/unit/db/`)
- Done when: test_open_inventory_reflects_live_manager_handles passes with the entry's keys `id`, `path`, `is_open`, `synced_host`, `volume_kind`, `volume_warning`, and no other assertion in the file is loosened
- Size: S

#### Step 1.3 — the merge answer has a declared shape and a tested refusal (#7498)
- Behaviours: `libraries.unicode.merge-is-safe`
- Tests: fichero-server/tests/unit/api/test_unicode_library_merge_action.py (extended)
- Files: `src: api/routes/library/registry.py` (`response_model` on the merge route only), `src: models/__init__.py` (the answer model), `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`, `fichero-server/tests/contracts/openapi.json` (regenerated)
- Done when: test_unicode_merge_route_refuses_a_remote_caller (403), test_unicode_merge_route_answer_has_the_declared_shape (status, winner, loser, journal path); the existing merge tests still pass
- Size: S

#### Step 1.4 — the CLI has one command for closing a library (#9048)
- Behaviours: `libraries.registry.three-verbs`
- Tests: fichero-server/tests/unit/cli/test_cli_commands.py (changed)
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`library remove` kept as a hidden alias of `library close`; help says what stays listed and what stops), `fichero-server/tests/unit/cli/test_cli_commands.py`
- After: Step 1.1 (one file)
- Done when: test_library_close_and_remove_are_one_act (both name the same operation; `remove` is hidden from `--help`), test_library_open_help_says_what_stays_listed
- Size: S

#### Step 1.5 — a library missing from disk is shown in Open Recent, dimmed, with where it was (#7499)
- Behaviours: `libraries.surface.known-and-open-lists`
- Tests: LibraryRecentsMissingTests (fichero/Tests/Unit/general/App/, to write)
- Files: `fichero/fichero/Models/LibraryRecents.swift` (an `isMissing` read of each entry), `fichero/fichero/App/Menus/FileMenuCommands.swift` (the row dimmed, help text with the path), `LibraryRecentsMissingTests.swift` (in `fichero/Tests/Unit/general/App/`) (new), `scripts/add-swift-file.rb` (run for the new file)
- Done when: LibraryRecentsMissingTests: testAnEntryWhoseFolderIsGoneIsMarkedMissing, testItsHelpNamesWhereItWas, testAnEntryThatExistsIsNotMissing
- Size: S

### Stage 2 — Wave 2: one operation to open, the app finds the pair, the first window

#### Step 2.1 — the contract has no update-access operation (#9049)
- Behaviours: `libraries.registry.one-operation-for-open`
- Tests: test_registry_has_no_update_access_operation.py (fichero-server/tests/unit/api/, to write)
- Files: `src: api/routes/library/registry.py` (the route removed), `fichero-cli/src/fichero_cli/client.py` (`update_library_access` removed), `fichero-server/tests/contracts/openapi.json` and `endpoints.json` (regenerated), `docs/contributor_manual/api-reference/openapi.json` (regenerated), `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` (regenerated), `fichero-server/tests/unit/security/test_holds_close_6320.py` (the one path removed from its list)
- After: Step 1.1, Step 1.3
- Done when: test_registry_has_no_update_access_operation; every endpoint-coverage and contract guard still passes and no baseline rises (entries for the route are removed)
- Size: M

#### Step 2.2 — the app asks the collision scan when a library is opened (#9050)
- Behaviours: `libraries.unicode.the-open-finds-the-pair`
- Tests: UnicodeLibraryCollisionDecisionTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Files: `UnicodeLibraryCollisionDecision.swift` (in `fichero/fichero/Models/`) (new; the pure rule: the pair that holds this library, once per pair, Keep Both remembered), `fichero/fichero/Models/KnownLibraryRegistryStore.swift` (a call to the collisions operation after `noteOpenedLibrary`), `UnicodeLibraryCollisionDecisionTests.swift` (in `fichero/Tests/Unit/general/Views/Library/`) (new), `scripts/add-swift-file.rb`
- After: Step 1.3
- Done when: UnicodeLibraryCollisionDecisionTests: testOpeningTheSecondOfAPairYieldsThePair, testAPairIsOfferedOnce, testKeepBothIsRemembered, testALibraryInNoPairYieldsNothing
- Size: S

#### Step 2.3 — the first window with no library has an empty state (#9051)
- Behaviours: `libraries.surface.first-window-is-empty`
- Tests: FirstWindowEmptyStateTests (fichero/Tests/Unit/general/App/, to write)
- Files: `LibraryWindowEmptyState.swift` (in `fichero/fichero/App/`) (new; the system's empty-content view with New Library… and Open…), `fichero/fichero/App/LibraryWindow.swift` (one call site), `FirstWindowEmptyStateTests.swift` (in `fichero/Tests/Unit/general/App/`) (new), `scripts/add-swift-file.rb`
- Done when: FirstWindowEmptyStateTests: testNoKnownLibraryShowsTheEmptyState, testAKnownLibraryDoesNot, testItsTwoButtonsAreNewAndOpen
- Size: S

### Stage 3 — Wave 3: the alert, the one word

#### Step 3.1 — the engine's project-for-library names are an allowlist that only shrinks (#9052)
- Behaviours: `libraries.word.engine-allowlist`
- Tests: test_contract_project_word_allowlist.py (fichero-server/tests/unit/api/, to write)
- Files: `test_contract_project_word_allowlist.py` (in `fichero-server/tests/unit/api/`) (new), `fichero-server/tests/contracts/project_word_allowlist.json` (new; the seven `/api/recipes/project` paths and the set-up and facts schemas)
- Done when: test_a_new_path_that_says_project_for_the_library_fails, test_the_allowlist_has_no_entry_the_contract_lacks (it shrinks only)
- Size: S

#### Step 3.2 — the app says project for the library and never library to a person (#9053)
- Behaviours: `libraries.word.library-everywhere`
- Tests: ProjectWordScanTests (fichero/Tests/Unit/general/App/, to write)
- Files: `ProjectWordScanTests.swift` (in `fichero/Tests/Unit/general/App/`) (new), `fichero/Tests/Unit/general/App/project_word_known_strings.json` (new; every sentence found today, which only shrinks), `scripts/add-swift-file.rb`
- After: Step 3.1
- Done when: ProjectWordScanTests: testNoNewSentenceSaysLibraryToAPerson, testTheKnownListHasNoStaleEntry
- Size: M

#### Step 3.3 — the alert offers Merge…, Keep Both and Cancel (#9054)
- Behaviours: `libraries.unicode.the-person-is-told`
- Tests: UnicodeLibraryCollisionAlertTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Files: `UnicodeLibraryCollisionAlert.swift` (in `fichero/fichero/Views/Library/`) (new; names both, size, sources, date, which is kept, says a snapshot of each is taken first), `fichero/fichero/Models/KnownLibraryRegistryStore.swift` (the merge call), `fichero/fichero/App/LibraryWindow.swift` (one call site), `UnicodeLibraryCollisionAlertTests.swift` (in `fichero/Tests/Unit/general/Views/Library/`) (new), `scripts/add-swift-file.rb`
- After: Step 1.3, Step 2.2
- Done when: UnicodeLibraryCollisionAlertTests: testTheAlertNamesBothAndWhichIsKept, testMergeCallsTheMergeOperation, testKeepBothChangesNothing, testAFailedSnapshotIsSaidAndNothingChanges
- Size: M

## Project and library (owner, 2026-12-13; paraphrased)

The app says project. A project is the library in the sidebar: the package a person opens. The engine's word for
the same thing is library, and stays.

**Is the engine to be renamed? Read from the code at 49a897ff0e: it already says library, and the rest is not a
simple rename.**

- Under `fichero-server/src/fichero_server/` 6,936 lines say library and its routes are `/api/libraries/…`; nothing
  needs renaming for the thing itself.
- 2,864 lines in 256 files say project, and they mean four different things: the library (the seven
  `/api/recipes/project…` paths, `ProjectSetup`, `ProjectFacts`, the trained models of a project, the answers of
  resolve and release), a set of items inside a library (`Project`, `ProjectInclusion`, `/api/projects`), a piece of
  research (`ResearchProject`), and ordinary English. No search and replace can tell them apart.
- The paths and schemas that say project for the library are in the contract, so the generated client, the CLI's
  commands and the MCP tools carry the word in their names (start project, get project setup, copy pages into
  project); renaming them changes names that scripts and saved agent set-ups call.

So the engine is left as it is. Two cheaper things are done: the allowlist of
`libraries.word.library-everywhere`, so the word spreads no further, and the renames below, which free the word
project for the one thing a person means by it.

**Other things called a project, and the names proposed** (the owner chooses; question 5 below):

| What it is | Where | Called today | Proposed | Why |
|---|---|---|---|---|
| a named set of documents, names, statements and notes inside one library, gathered for one piece of writing | the engine alone (`Project`, `ProjectInclusion`, `/api/projects`, #918); no screen shows it today | Project | **Dossier** (or Working Set) | it is a gathering inside a project, not a project; the word must not collide before it reaches a screen |
| one piece of research an agent carries out, with its tasks and findings | the research window ("New Research Project"), `ResearchProject` | Research Project | **Investigation** | it lives inside a project and a person may have many; "Research" alone names the window |
| the software Fichero is built on | the credits ("open-source projects") | projects | **open-source software** | a third meaning on screen for no gain |
| a model trained on a project's corrections | the engine (`training/project_models.py`) | project model | no change | it means the library's, which is what a project is |

The engine's own names for the first two follow the screen's word when the screen gets it; until then they are
internal and are left.

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | the collision scan, the merge, the registry record | `fichero-server/tests/unit/api/`, `fichero-server/tests/unit/db/` |
| API (Python) | y | create, add, close, resolve, recency on open | `fichero-server/tests/unit/api/` |
| App (Swift) | y | the collision alert, Open Recent and the sidebar, the words | `fichero/Tests/Unit/general/Views/Library/`, `fichero/Tests/Unit/general/App/` |
| CLI and MCP | y | open, release and close, one command each | `fichero-server/tests/unit/cli/` |

## Decisions

- 2026-12-27 manager (engineering): question 2 (Close in the app) is answered by the code: Open Recent is the app's own
  `LibraryRecents`, which survives Close; only the registry's known list loses the library. Nothing to build for it; a
  per-row Remove from Recents is not planned (Clear Menu forgets all).
- 2026-12-27 manager (engineering): question 3 (which library a merge keeps): the rule stays (composed form, else the
  larger) and the alert names the one kept (Step 3.3); choosing the other is not built until a person asks.
- 2026-12-27 manager (engineering): the word is settled by the owner's 2026-12-13 ruling; the work is the two guards
  (Steps 3.1, 3.2), not a rename.
- 2026-12-27 manager (engineering): the GitHub milestone is `libraries-and-registry` (Build order 5), but the header
  keeps `engine-startup-lifecycle` until the builder regenerates `milestones.txt` with the new name (that file is
  generated, never hand-edited); then the header is changed in one line. Release stays owned by
  `harness/engine-startup-lifecycle.md`.

## Open questions for the owner

1. **The CLI's `library reset` and `library delete`.** One clears the whole known list, the other deletes a package
   from disk. Recommended: delete goes through the Trash rules of `safety/undo-trash-rollback.md`; reset stays for
   operators.
2. **The names for the other things called a project.** Dossier for the set of items inside a library, and
   Investigation for a piece of research. Recommended: both, and "open-source software" in the credits.


## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Where each app-todo lives in the app, Target
  organization, its question 3) and its coverage table.
- The code at `3dfa6776a1`: `api/routes/library/registry.py`, `api/routes/library/core.py`,
  `KnownLibraryRegistryStore.swift`, the CLI's library commands.

## Open questions

- The spec is a draft the owner approves: what a library is on disk and in the registry, open, close, release and resolve by name, and the one word for what a person opens; the CLI command named open closes the library today. (asked 2026-12-10 in the old build order, §In order; moved #8514)
