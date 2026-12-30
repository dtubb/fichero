# Libraries and the registry — what a person opens — Design Spec (#1131, #1661, #7174)

> Milestone: engine-startup-lifecycle
> Manual: TBD — the "Libraries" section needs a page "Opening and closing a library": what a library is on disk, the
> list of known libraries, open, close and release, and what happens when two libraries have the same name.

> **Groomed 2026-12-27** against the code at `c3f8b8ff67` (Spec track: libraries-and-registry): tags re-read with the tests run
> (224 of 225 pass; the one red is named under `open-is-live`), the build order cut into waves of small steps.
> **Status: approved by the manager 2026-12-27 after an independent Fable review (Decisions); the owner's 12-26 rulings are applied.** Proposed by the Fichero Server surface review of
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
  sources and date changed, says which one will be kept and lets the person choose the other, and offers Merge…, Keep
  Both and Cancel. Merge is the owner's act and says first that a snapshot of each is taken. A pair that is one
  package under two spellings offers no Merge… (nothing to merge); it is said plainly and the duplicate listing is
  dropped.
- **Empty.** With no known library, Open Recent is dimmed. The first window is never blank: the always-there project
  (`ui/sidebar-crud.md`) is open and the welcome sheet shows on first run; an empty state of the Projects section is
  owned by that spec, not this one.
- **Remove from Recents.** An entry in Open Recent can be forgotten on its own (Option held on the row); Clear Menu
  forgets all. Choosing an entry whose folder is gone keeps it, dimmed.
- **Loading.** The sidebar shows the libraries the app last had open at once and corrects them when Fichero Server
  answers; no placeholder rows.
- **Error.** A library that is no longer on disk stays in Open Recent, dimmed, with help that says where it was, and choosing it
  does not remove it;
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
  *Test:* `fichero-server/tests/unit/db/test_library_registry.py`. **Built:** (#7197) the unicode-collision case is macOS-only (NFC/NFD), skipped elsewhere with its reason.
- `libraries.registry.open-is-live` — **[PARTIAL]** (#1131) the list of open libraries is the connections held now, read
  without opening anything and never stored. *Built:* all of that; each entry now also carries `volume_kind` and
  `volume_warning`. *Not asserted:* the test names the old four-key entry and fails on the two new keys
  (`test_open_inventory_reflects_live_manager_handles`, red at `c3f8b8ff67`). Test (to write): the same test updated to
  the six keys, nothing else loosened. Step 1.2. *Test:* `fichero-server/tests/unit/db/test_library_registry.py`.
- `libraries.registry.add-makes-known-and-ready` — **[PARTIAL]** (#5464) adding a library records it (or stamps its last
  access when known), opens its connection, and, when the owner on this Mac asks, lets Fichero Server serve that
  exact package wherever it is; a path that does not exist or is not a `.fichero` package is refused. *Built:* all of
  it. *Asserted:* the owner's allowance in `test_owner_opened_library_is_served.py`; the refusals and the stamp in
  `test_library_registry.py`; that the connection is opened is asserted only by the red test of `open-is-live`.
  Test owed: that add leaves the library in the open list (Step 1.1's
  `test_open_stamps_recency_and_keeps_it_open`). *Tests:* `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`,
  `fichero-server/tests/unit/db/test_library_registry.py`.
- `libraries.registry.close-forgets-and-deletes-nothing` — **[OK]** (#1661) closing a library closes its connection,
  takes it off the known list and withdraws the owner's allowance for it; closing one that is not listed succeeds;
  the package is untouched. *Tests:*
  `fichero-server/tests/unit/api/test_nfc_path_boundaries.py` (found and closed in the other form),
  `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py` (the allowance withdrawn),
  `fichero-server/tests/unit/db/test_library_registry.py` (closing one not listed succeeds).
- `libraries.registry.three-verbs` — **[PARTIAL]** (#5563, #7174) open, release and close are three acts with three
  names on every surface. *Built:* the three operations (add, release, delete) and the CLI's `close`. *Not built:*
  the CLI has `remove` and `close` for one act and an `open` that closes (below; Steps 1.1, 1.4). Decided: the
  engine's operation names stay (add, release, DELETE); the app has no release command (the app calls
  `/registry/release` nowhere and this spec plans none; if the owner wants one it is a step of
  `harness/engine-startup-lifecycle.md`). Acceptance: the CLI has exactly one command for each of open, release and
  close, each documented by what stays listed and what stops. *Tests:*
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
  (`fichero-server/tests/unit/cli/`). Steps 1.1, 2.1 and 2.4.
- `libraries.registry.one-operation-for-open` — **[GAP]** (#1131) the contract, the generated client, the CLI client and
  the MCP tools carry no `update-access` operation; `add` is the one that opens and stamps. Test (to write):
  `test_registry_has_no_update_access_operation.py` (`fichero-server/tests/unit/api/`). Steps 2.1 and 2.4. The other
  spec's Step 1.1 (#4266, "update-access becomes PATCH") is retired by this one: a route that is deleted is not
  converted (Decisions).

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
  answer has no declared shape in the contract (Step 1.3); the refusal for a caller who is not the owner is not tested
  through the route (Step 1.3); *Test:*
  `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`.
- `libraries.unicode.merge-of-one-package-is-harmless` — **[BROKEN]** (#7498) a pair the scan reports as one package
  under two spellings (`case_a_same_inode`, the only kind an APFS disk can hold) is not merged: nothing is renamed or
  snapshotted, only the duplicate registry row goes, and the answer says `same_package`. Today the merge never asks
  whether the pair is one package, renames the only real package aside, leaves a husk holding only
  `storage/merge-journals/` and drops the registry row, so the person's library appears gone (confirmed by experiment
  2026-12-27); it also deletes the loser's registry row even when that is the winner's stored path. Test owed:
  `test_unicode_merge_of_one_package_under_two_names_renames_nothing` and
  `test_merge_keeps_the_winners_row_when_the_two_paths_compose_alike`. Step 1.6.
- `libraries.unicode.merge-keeps-the-copy-the-person-chooses` — **[GAP]** (#7498; owner ruling 2026-12-26) the merge
  alert names the copy that will be kept and lets the person choose the other; the merge takes an optional `keep`
  path that must be one of the two. Test owed: `test_unicode_merge_keep_other_makes_it_the_winner`
  (in the merge action test file) and `testChoosingTheOtherIsSent`
  (`UnicodeLibraryCollisionAlertTests`). Steps 1.7 and 3.3.
- `libraries.unicode.the-person-is-told` — **[GAP]** (#3076) when a library is opened and the scan finds it in a
  pair, the window says so in an alert that names both and offers Merge…, Keep Both and Cancel; Keep Both is
  remembered for that pair. Today only the CLI's `library unicode-collisions` shows a pair, and nothing offers the
  merge. Acceptance: opening the second of a synthetic pair shows the alert once; Merge… leaves one library open
  holding both sets of sources and one package renamed aside. *Not built:* (added 2026-12-27) a same-package pair offers
  no Merge…, and Keep Both is remembered in the app's UserDefaults, keyed by the pair's composed path. Test (to write): UnicodeLibraryCollisionDecisionTests
  (the pair found on open, shown once, Keep Both remembered; Step 2.2) and UnicodeLibraryCollisionAlertTests (the
  alert's three buttons, the merge call, the choice of the other copy, no Merge… for a same-package pair; Step 3.3), in `fichero/Tests/Unit/general/Views/Library/`.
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
  that starts empty because Step 3.2 rewords the few sentences the scan finds, and only shrinks; Step 3.2) and the allowlist test of `libraries.word.engine-allowlist`.
- `libraries.word.engine-allowlist` — **[GAP]** (#7174) the engine's paths and schemas that say project for the library
  are listed once, in a data file that only shrinks, and a new path or schema that says project for the library fails.
  Test (to write): `test_contract_project_word_allowlist.py` (`fichero-server/tests/unit/api/`). Step 3.1.

### E. In the app

- `libraries.surface.known-and-open-lists` — **[PARTIAL]** (#1131, #5652) the File menu's Open Recent and the
  sidebar are read from Fichero Server's known and open lists, a library is noted when a window opens it and again
  after a reconnect, and Close takes it off both. *Was:* "takes it off both" is wrong by the owner's 2026-12-26 ruling: Close takes the library off the sidebar and the
  registry's known list, while Open Recent keeps it (Open Recent is the app's own `LibraryRecents`, not the registry). *Built:* the store, the note on open and on reconnect, Close.
  *Not built:* a library missing from disk is not shown dimmed with where it was, and choosing it deletes the entry
  (`openRecentEntry`, `FileMenuCommands.swift`; Step 1.5). Open Recent is dimmed when it is empty (built, no test).
  Test owed: `LibraryRecentsMissingTests` (Step 1.5). *Tests:* `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`,
  `fichero/Tests/Unit/general/App/ProjectNamingTests.swift`.

- `libraries.surface.closed-known-project-in-sidebar` — **[PARTIAL]** (#9097) owner ruling 2026-12-30: a project Fichero knows about
  that is closed (created or opened from the CLI, MCP or AppleScript, so in the engine's known list) shows in the sidebar's Projects
  section dimmed, and clicking it opens it. The sidebar reads the known list again every 5 s while it is showing, so such a project
  appears with no Finder open. A package gone from disk keeps its own missing row. Local engine only. *Built:* `ClosedProjectRows`
  (in `KnownLibraryRegistryStore.swift`, with the on-disk check made once per refresh off the main actor), `ClosedProjectRow` (a plain
  button, so VoiceOver and the keyboard reach it) and the refresh task `refreshingKnownProjects` (both in `ClosedProjectRow.swift`). *Not built:* a click-through test of the dimmed row.
  *Tests:* `fichero/Tests/Unit/general/Models/ClosedProjectRowsTests.swift`.

- `libraries.surface.remove-from-recents` — **[GAP]** (#7497; owner ruling 2026-12-26) a separate Remove from Recents
  forgets one entry of Open Recent and nothing else; Clear Menu forgets all; nothing on disk changes. Test (to
  write): `LibraryRecentsRemoveTests` (`fichero/Tests/Unit/general/App/`). Step 1.9.

### F. The CLI

- `libraries.cli.delete-goes-to-the-trash` — **[BROKEN]** (#7499; owner ruling 2026-12-26) `library delete` moves the
  package to the Trash and takes it off the known list; it never removes it for good. Today `library_delete` runs
  `shutil.rmtree` on the package after one y/n (permanent loss). `library reset` says plainly in its help and prompt
  that it erases no data (it clears the known list only). Test owed:
  `test_library_delete_moves_to_the_trash_and_never_rmtrees`, `test_library_reset_help_says_it_erases_no_data`
  (in the CLI library test file). Step 1.8.

## Build order

Not here: release (`harness/engine-startup-lifecycle.md`), snapshots (`safety/undo-trash-rollback.md`), the path
renames (`architecture/server-api.md`). A wave is Step N.x; a step never depends on a later wave, and steps in one
wave that touch one file say After.

### Stage 1 — Wave 1: the three verbs, the merge, the Trash, the missing library

#### Step 1.1 — `library open` records recency and keeps the library open (#7497)
- Behaviours: `libraries.registry.opening-records-recency`, `libraries.registry.add-makes-known-and-ready`
- Tests: test_open_stamps_recency_and_keeps_it_open (fichero-server/tests/unit/cli/, to write); the two tests that now assert add (test_cli_library.py, test_cli_commands.py; changed)
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`library_open` calls the add operation, not update-access), `test_open_stamps_recency_and_keeps_it_open.py` (in `fichero-server/tests/unit/cli/`) (new; the CLI half), `fichero-server/tests/unit/cli/test_cli_library.py` (line 345 asserted `update_library_access`), `fichero-server/tests/unit/cli/test_cli_commands.py` (line 2057 asserted it)
- Done when: test_open_stamps_recency_and_keeps_it_open (after `library open` the library is in `/api/registry/open` and its last access is later than before); the two changed tests assert the add call; `update_library_access` is no longer called by any command
- Size: S

#### Step 1.2 — the open-inventory test names the current entry (#9047)
- Behaviours: `libraries.registry.open-is-live`
- Tests: fichero-server/tests/unit/db/test_library_registry.py (changed)
- Files: `fichero-server/tests/unit/db/test_library_registry.py`
- Done when: test_open_inventory_reflects_live_manager_handles passes with the entry's keys `id`, `path`, `is_open`, `synced_host`, `volume_kind`, `volume_warning`, and no other assertion in the file is loosened
- Size: S

#### Step 1.3 — the merge answer has a declared shape and a tested refusal (#7498)
- Behaviours: `libraries.unicode.merge-is-safe`
- Tests: fichero-server/tests/unit/api/test_unicode_library_merge_action.py (extended)
- Files: `fichero-server/src/fichero_server/api/routes/library/registry.py` (`response_model` on the merge route only), `fichero-server/src/fichero_server/models/__init__.py` (the answer model: one model whose optional keys cover both answers), `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`, `fichero-server/tests/contracts/openapi.json` (regenerated)
- Done when: test_unicode_merge_route_refuses_a_remote_caller (403); test_unicode_merge_route_answer_has_the_declared_shape lists every key of the merged answer (status, winner_path, the loser's paths, both snapshot ids, journal_path, dispositions); test_unicode_merge_route_noop_answer_has_the_declared_shape lists every key of the noop answer (status, reason, left_path, right_path); the existing merge tests still pass
- Size: S

#### Step 1.4 — the CLI has one command for closing a library (#9048)
- Behaviours: `libraries.registry.three-verbs`
- Tests: fichero-server/tests/unit/cli/test_cli_commands.py (changed); fichero-server/tests/unit/cli/test_cli_library.py (changed)
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`library remove` kept as a hidden alias of `library close`; help says what stays listed and what stops), `fichero-server/tests/unit/cli/test_cli_commands.py`, `fichero-server/tests/unit/cli/test_cli_library.py` (line 236 tests `library remove`)
- After: Step 1.1 (one file)
- Done when: test_library_close_and_remove_are_one_act (both name the same operation; `remove` is hidden from `--help`), test_library_open_help_says_what_stays_listed; the existing `library remove` test still passes
- Size: S

#### Step 1.5 — a library missing from disk is shown in Open Recent, dimmed, with where it was (#7499)
- Behaviours: `libraries.surface.known-and-open-lists`
- Tests: LibraryRecentsMissingTests (fichero/Tests/Unit/general/App/, to write)
- Files: `fichero/fichero/Models/LibraryRecents.swift` (an `isMissing` read of each entry), `fichero/fichero/App/Menus/FileMenuCommands.swift` (the row dimmed, help text with the path; `openRecentEntry` no longer removes an entry whose folder is gone), `LibraryRecentsMissingTests.swift` (in `fichero/Tests/Unit/general/App/`) (new; the test target is a synchronized folder, so the file needs no project edit)
- Done when: LibraryRecentsMissingTests: testAnEntryWhoseFolderIsGoneIsMarkedMissing, testItsHelpNamesWhereItWas, testAnEntryThatExistsIsNotMissing, testChoosingAMissingEntryKeepsIt
- Size: S

#### Step 1.6 — merging one package under its two spellings renames nothing (#9073)
- Behaviours: `libraries.unicode.merge-of-one-package-is-harmless`
- Tests: fichero-server/tests/unit/api/test_unicode_library_merge_action.py (extended)
- Files: `fichero-server/src/fichero_server/api/routes/library/registry.py` (`_action_unicode_merge_library`: when `_same_inode` says the pair is one package it renames nothing, snapshots nothing, removes only the duplicate registry row and answers `status: "same_package"`; the loser's row is deleted only when its stored path differs from the winner's), `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`
- After: Step 1.3 (one file)
- Done when: test_unicode_merge_of_one_package_under_two_names_renames_nothing (the package, its database and its registry row are intact afterwards), test_merge_keeps_the_winners_row_when_the_two_paths_compose_alike (stubbed paths); the existing merge tests still pass
- Size: S

#### Step 1.7 — the merge takes an optional keep path, so the person can choose the other copy (#9074)
- Behaviours: `libraries.unicode.merge-keeps-the-copy-the-person-chooses`
- Tests: fichero-server/tests/unit/api/test_unicode_library_merge_action.py (extended)
- Files: `fichero-server/src/fichero_server/api/routes/library/registry.py` (`UnicodeLibraryMergeParams` gains optional `keep`; `_choose_merge_winner` honours it; a `keep` that is neither path is refused), `fichero-server/tests/unit/api/test_unicode_library_merge_action.py`, `fichero-server/tests/contracts/openapi.json` (regenerated)
- After: Step 1.6 (one file)
- Done when: test_unicode_merge_keep_other_makes_it_the_winner, test_unicode_merge_keep_outside_the_pair_is_refused, test_unicode_merge_without_keep_keeps_the_composed_form (the old rule is unchanged)
- Size: S

#### Step 1.8 — CLI `library delete` moves the package to the Trash; `library reset` says it erases no data (#9075)
- Behaviours: `libraries.cli.delete-goes-to-the-trash`
- Tests: fichero-server/tests/unit/cli/test_cli_library.py (extended)
- Files: `fichero-cli/src/fichero_cli/__main__.py` (`library_delete` moves the package to the system Trash instead of `shutil.rmtree`; `library_reset` help and prompt say it erases no data), `fichero-server/tests/unit/cli/test_cli_library.py`
- After: Step 1.4 (one file)
- Done when: test_library_delete_moves_to_the_trash_and_never_rmtrees (the package is in the Trash and the known list lacks it), test_library_reset_help_says_it_erases_no_data
- Size: S

#### Step 1.9 — Remove from Recents forgets one entry (#9076)
- Behaviours: `libraries.surface.remove-from-recents`
- Tests: LibraryRecentsRemoveTests (fichero/Tests/Unit/general/App/, to write)
- Files: `fichero/fichero/Models/LibraryRecents.swift` (remove one entry, nothing else), `fichero/fichero/App/Menus/FileMenuCommands.swift` (the Option-held alternate item on each row), `LibraryRecentsRemoveTests.swift` (in `fichero/Tests/Unit/general/App/`) (new)
- After: Step 1.5 (same files)
- Done when: LibraryRecentsRemoveTests: testRemovingOneEntryKeepsTheOthers, testClearMenuStillForgetsAll, testRemovingNeverTouchesTheFolder
- Size: S

### Stage 2 — Wave 2: one operation to open, the app finds the pair

#### Step 2.1 — the contract has no update-access operation (#9049)
- Behaviours: `libraries.registry.one-operation-for-open`
- Tests: test_registry_has_no_update_access_operation.py (fichero-server/tests/unit/api/, to write)
- Files: `fichero-server/src/fichero_server/api/routes/library/registry.py` (the route removed), `fichero-server/tests/contracts/openapi.json` and `endpoints.json` (regenerated), `docs/contributor_manual/api-reference/openapi.json` (regenerated), `docs/contributor_manual/api-reference/path_allowlist.json`, `fichero-server/scripts/routes_outside_action_layer_baseline.json`, `scripts/check_rest_conventions.py` (the `KNOWN_VIOLATIONS` entry for update-access removed), `scripts/check_undo_coverage_known_gaps.json`, `scripts/check_endpoint_coverage_matrix_known_gaps.json`, `scripts/check_endpoint_coverage_matrix_no_spec_baseline.json` (each: the route's entry removed, never added), `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` (regenerated), `fichero-server/tests/unit/security/test_holds_close_6320.py` (the one path removed from its list), `test_registry_has_no_update_access_operation.py` (in `fichero-server/tests/unit/api/`) (new)
- After: Step 1.1
- Done when: test_registry_has_no_update_access_operation; every endpoint-coverage and contract guard still passes and no baseline rises (entries for the route are removed)
- Size: M (about 12 files, every one a removal or a regeneration)

#### Step 2.2 — the app asks the collision scan when a library is opened (#9050)
- Behaviours: `libraries.unicode.the-open-finds-the-pair`
- Tests: UnicodeLibraryCollisionDecisionTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Files: `UnicodeLibraryCollisionDecision.swift` (in `fichero/fichero/Models/`) (new; the pure rule: the pair that holds this library, once per pair, Keep Both remembered in UserDefaults keyed by the pair's composed path), `fichero/fichero/Models/KnownLibraryRegistryStore.swift` (a call to the collisions operation after `noteOpenedLibrary`), `UnicodeLibraryCollisionDecisionTests.swift` (in `fichero/Tests/Unit/general/Views/Library/`) (new)
- Done when: UnicodeLibraryCollisionDecisionTests: testOpeningTheSecondOfAPairYieldsThePair, testAPairIsOfferedOnce, testKeepBothIsRemembered, testALibraryInNoPairYieldsNothing, testASamePackagePairIsMarkedSoItOffersNoMerge
- Size: S

#### Step 2.4 — the CLI client, its generated surface and its test fakes lose update-access (#9077)
- Behaviours: `libraries.registry.opening-records-recency`
- Tests: fichero-server/tests/unit/cli/test_cli_library.py and test_cli_commands.py (changed)
- Files: `fichero-cli/src/fichero_cli/client.py` (`update_library_access` removed), `fichero-cli/src/fichero_cli/openapi_surface_generated.py` (regenerated), `fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json` (regenerated; the app calls no update-access), the fake clients in `fichero-server/tests/unit/cli/test_cli_library.py` and `fichero-server/tests/unit/cli/test_cli_commands.py` (the method removed)
- After: Step 2.1
- Done when: no file under `fichero-cli/` or `fichero-server/tests/unit/cli/` names `update_library_access` or `update-access`, and the CLI tests pass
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
- Files: `ProjectWordScanTests.swift` (in `fichero/Tests/Unit/general/App/`) (new), `fichero/Tests/Unit/general/App/project_word_known_strings.json` (new; starts empty), the few app strings the scan finds (reworded to say project; the scan lists them)
- Done when: ProjectWordScanTests: testNoNewSentenceSaysLibraryToAPerson, testTheKnownListHasNoStaleEntry; the known list is empty
- Size: M

#### Step 3.3 — the alert offers Merge…, Keep Both and Cancel (#9054)
- Behaviours: `libraries.unicode.the-person-is-told`
- Tests: UnicodeLibraryCollisionAlertTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Files: `UnicodeLibraryCollisionAlert.swift` (in `fichero/fichero/Views/Library/`) (new; names both, size, sources, date, which is kept, lets the person choose the other, says a snapshot of each is taken first; a same-package pair offers no Merge…), `fichero/fichero/Models/KnownLibraryRegistryStore.swift` (the merge call, with `keep`), `fichero/fichero/App/LibraryWindow.swift` (one call site), `UnicodeLibraryCollisionAlertTests.swift` (in `fichero/Tests/Unit/general/Views/Library/`) (new)
- After: Step 1.7, Step 2.2
- Done when: UnicodeLibraryCollisionAlertTests: testTheAlertNamesBothAndWhichIsKept, testChoosingTheOtherIsSent, testMergeCallsTheMergeOperation, testKeepBothChangesNothing, testAFailedSnapshotIsSaidAndNothingChanges, testASamePackagePairOffersNoMerge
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

**Other things called a project.** The owner ruled on 2026-12-26: "project" everywhere, **no Dossier and no
Investigation renames**; only the credits' wording is a proposal:

| What it is | Where | Called today | Proposed | Why |
|---|---|---|---|---|
| the software Fichero is built on | the credits ("open-source projects") | projects | **open-source software** | a third meaning on screen for no gain |
| a model trained on a project's corrections | the engine (`training/project_models.py`) | project model | no change | it means the library's, which is what a project is |

The engine's own names for the set of items (`Project`, `/api/projects`) and for research (`ResearchProject`) are
internal and are left; the screen's word for them is not changed by this spec.

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | the collision scan, the merge, the registry record | `fichero-server/tests/unit/api/`, `fichero-server/tests/unit/db/` |
| API (Python) | y | create, add, close, resolve, recency on open | `fichero-server/tests/unit/api/` |
| App (Swift) | y | the collision alert, Open Recent and the sidebar, the words | `fichero/Tests/Unit/general/Views/Library/`, `fichero/Tests/Unit/general/App/` |
| CLI and MCP | y | open, release and close, one command each | `fichero-server/tests/unit/cli/` |

## Decisions

- 2026-12-27 manager, applying the owner's 12-26 rulings (on #7497, #7498, #7499): Close in the app takes the library
  off the sidebar and the registry, Open Recent keeps it (it is the app's own `LibraryRecents`); a separate **Remove
  from Recents** per entry is built (Step 1.9); a merge **names the copy that will be kept and lets the person choose
  the other** (Steps 1.7, 3.3); CLI **`library delete` moves the package to the Trash** and `library reset` says
  plainly it erases no data (Step 1.8); **"project" everywhere, no Dossier and no Investigation renames** (the table
  above is cut to the credits' wording).
- 2026-12-27 manager (engineering): the word is settled by the owner's 2026-12-13 ruling; the work is the two guards
  (Steps 3.1, 3.2), not a rename.
- 2026-12-27 manager (engineering): the GitHub milestone is `libraries-and-registry` (Build order 5), but the header
  keeps `engine-startup-lifecycle` until the builder regenerates `milestones.txt` with the new name (that file is
  generated, never hand-edited); then the header is changed in one line. Release stays owned by
  `harness/engine-startup-lifecycle.md`.
- 2026-12-27 manager (engineering), Fable review findings 1 to 10, each checked in the code: **confirmed and fixed**
  1 (merge of one package under two spellings: Step 1.6; Step 3.3 offers no Merge… for it), 2 (the rulings: Steps
  1.7, 1.8, 1.9), 3 (update-access: see the next decision), 4 (Step 2.3 and its behaviour deleted: the
  always-there project of `AlwaysThereProject.swift` and the welcome sheet make a first window never empty, and
  "New Library…" breaks the word rule; issue #9051 closed as not planned), 5 (`add-swift-file.rb` removed from every
  Files line: AGENTS.md forbids it, the targets are synchronized folders), 6 (Files completed: Steps 1.1, 1.4, 1.5,
  2.1; Step 2.1 is cut to size M and its CLI half is split off as Step 2.4), 7 (Step 1.3 lists every key of both answers),
  8 (Step 1.6 deletes the loser's row only when it differs from the winner's), 9 (three-verbs acceptance cut to the
  CLI; the app has no release command and none is planned here), 10 (citations added to add-makes-known-and-ready,
  close-forgets-and-deletes-nothing; the surface sentence rewritten; the stale `_issue-actions` file deleted; After
  lines of 2.2 and 3.2 dropped; Keep Both is kept in UserDefaults; this header no longer says DRAFT).
  **Partly rejected:** finding 10's "the app has about four such strings" for Step 3.2: a search of the app finds four
  lines with the word, and they are code variables or a third-party name, not sentences about the person's project, so
  the known-strings list starts empty and the step rewords whatever the scan does find. add-makes-known-and-ready is
  tagged PARTIAL, not OK, because "opens its connection" is asserted only by Step 1.1's new test.
- 2026-12-27 manager (engineering): `POST /registry/update-access` is deleted, not turned into PATCH.
  `harness/version-and-contract-integrity.md` Step 1.1 (#4266) is retired in the same move (step deleted, its issue
  closed as not planned, its `KNOWN_VIOLATIONS` entry removed here in Step 2.1). Its Steps 1.2 and 1.10 lose their
  After on it.
- 2026-12-27 manager (engineering): `library delete` uses the system Trash on this Mac (not the engine's own trash,
  which is for documents inside a library); the safety spec's snapshot rules are not involved.

## Open questions for the owner

None. Both earlier questions are answered by the owner's 12-26 rulings (Decisions).

## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Where each app-todo lives in the app, Target
  organization, its question 3) and its coverage table.
- The code at `3dfa6776a1`: `api/routes/library/registry.py`, `api/routes/library/core.py`,
  `KnownLibraryRegistryStore.swift`, the CLI's library commands.

## Open questions

- The spec is a draft the owner approves: what a library is on disk and in the registry, open, close, release and resolve by name, and the one word for what a person opens; the CLI command named open closes the library today. (asked 2026-12-10 in the old build order, §In order; moved #8514)
