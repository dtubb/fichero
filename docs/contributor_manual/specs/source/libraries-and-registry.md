# Libraries and the registry — what a person opens — Design Spec (#1131, #1661, #7174)

> Milestone: engine-startup-lifecycle
> Manual: TBD — the "Libraries" section needs a page "Opening and closing a library": what a library is on disk, the
> list of known libraries, open, close and release, and what happens when two libraries have the same name.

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
- `libraries.registry.open-is-live` — **[OK]** (#1131) the list of open libraries is the connections held now, read
  without opening anything and never stored. *Test:* `fichero-server/tests/unit/db/test_library_registry.py`.
- `libraries.registry.add-makes-known-and-ready` — **[OK]** (#5464) adding a library records it (or stamps its last
  access when known), opens its connection, and, when the owner on this Mac asks, lets Fichero Server serve that
  exact package wherever it is; a path that does not exist or is not a `.fichero` package is refused. *Test:*
  `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`.
- `libraries.registry.close-forgets-and-deletes-nothing` — **[OK]** (#1661) closing a library closes its connection,
  takes it off the known list and withdraws the owner's allowance for it; closing one that is not listed succeeds;
  the package is untouched. *Test:* `fichero-server/tests/unit/api/test_nfc_path_boundaries.py`.
- `libraries.registry.three-verbs` — **[PARTIAL]** (#5563, #7174) open, release and close are three acts with three
  names on every surface. *Built:* the three operations (add, release, delete) and the CLI's `close`. *Not built:*
  the CLI has `remove` and `close` for one act and an `open` that closes (below); the operation for open is named
  add and the one for close is a DELETE on the registry; release has no command in the app. Acceptance: each surface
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
  (`fichero-server/tests/unit/api/`).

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
  holding both sets of sources and one package renamed aside. *Test:* to write, UnicodeLibraryCollisionAlertTests
  (fichero/Tests/Unit/general/Views/Library/).

### D. The word

- `libraries.word.library-everywhere` — **[GAP]** (#7174; ruled by the owner 2026-12-13) one thing, two words, each
  in its own place: a person reads **project** (menus, windows, alerts, Help), and Fichero Server's paths, schemas
  and refusals say **library**. A project is the library in the sidebar; neither side uses a third word, and
  registry is not a word a person or a client reads. No other thing is called a project on any screen ("Project and
  library", below). The engine's older names that say project for the library (the seven `/api/recipes/project`
  paths, the set-up and facts schemas, the words resolve and release answer in) are kept, listed in one allowlist
  that only shrinks, and no new path or schema adds one. Acceptance: a scan of the app's strings finds "library" in
  no sentence a person reads and "project" for nothing but the library; a scan of the contract finds "project" for
  the library only in the allowlist. *Test:* to write, with the naming guard of `architecture/server-api.md`.

### E. In the app

- `libraries.surface.known-and-open-lists` — **[PARTIAL]** (#1131, #5652) the File menu's Open Recent and the
  sidebar are read from Fichero Server's known and open lists, a library is noted when a window opens it and again
  after a reconnect, and Close takes it off both. *Built:* the store, the note on open and on reconnect, Close.
  *Not built:* a library missing from disk is not shown dimmed with where it was; the empty state of a first window.
  *Tests:* `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`,
  `fichero/Tests/Unit/general/App/ProjectNamingTests.swift`.

## Build order

Not here: release (`harness/engine-startup-lifecycle.md`), snapshots (`safety/undo-trash-rollback.md`), the path
renames (`architecture/server-api.md`).

### Stage 1 — The three verbs

#### Step 1.1 — Opening records recency; open, release and close have one name each (#1131)
- Behaviours: `libraries.registry.opening-records-recency`, `libraries.registry.three-verbs`
- Tests: test_open_stamps_recency_and_keeps_it_open (fichero-server/tests/unit/api/, to write); fichero-server/tests/unit/cli/test_cli_commands.py (changed)
- Size: S

### Stage 2 — Two libraries with one name

#### Step 2.1 — The merge has a declared answer and a tested refusal; the person is told (#3076)
- Behaviours: `libraries.unicode.merge-is-safe`, `libraries.unicode.the-person-is-told`
- Tests: fichero-server/tests/unit/api/test_unicode_library_merge_action.py (extended); UnicodeLibraryCollisionAlertTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Size: M

### Stage 3 — The word and the lists (after the owner's answer to question 1)

#### Step 3.1 — Library is the one word; a missing library is shown; the first window's empty state (#7174)
- Behaviours: `libraries.word.library-everywhere`, `libraries.surface.known-and-open-lists`
- Tests: the naming guard's test (with architecture/server-api.md); fichero/Tests/Unit/general/App/ProjectNamingTests.swift (changed)
- Depends on: 1.1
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

## Open questions for the owner

1. **The word.** Ruled by the owner on 2026-12-13 (paraphrased): the app says project, and a project is the library
   in the sidebar. The engine is renamed to library only if that is not complex; it is not, and is left
   ("Project and library", above). Whatever else the app or the engine calls a project gets a better name; the
   names proposed above are for the owner to choose.
2. **Close in the app.** Close Project takes a library off the known list, so it leaves Open Recent as well as the
   sidebar. Should a closed library stay in Open Recent? Recommended: yes; close keeps it known and not open, and a
   separate Remove from Recents forgets it.
3. **Which library a merge keeps.** Today the one written in the composed form, else the larger. Recommended: the
   alert names the one that will be kept and lets the person choose the other.
4. **The CLI's `library reset` and `library delete`.** One clears the whole known list, the other deletes a package
   from disk. Recommended: delete goes through the Trash rules of `safety/undo-trash-rollback.md` or goes; reset stays
   for operators.
5. **The names for the other things called a project.** Dossier for the set of items inside a library, and
   Investigation for a piece of research. Recommended: both, and "open-source software" in the credits.


## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Where each app-todo lives in the app, Target
  organization, its question 3) and its coverage table.
- The code at `3dfa6776a1`: `api/routes/library/registry.py`, `api/routes/library/core.py`,
  `KnownLibraryRegistryStore.swift`, the CLI's library commands.

## Open questions

- The spec is a draft the owner approves: what a library is on disk and in the registry, open, close, release and resolve by name, and the one word for what a person opens; the CLI command named open closes the library today. (asked 2026-12-10 in the old build order, §In order; moved #8514)
