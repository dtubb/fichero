# The Fichero Server API — areas, names, doors and classes — Design Spec (#7174, #1925)

> Milestone: transport-http-uds
> Manual: TBD — the reference manual's API page must list the fifteen areas with what each holds, and say that the
> CLI and the MCP tools are grouped by the same areas. No user-manual section: nothing here changes what a person sees
> in the app.

> **Status: DRAFT 2026-12-10, awaiting the owner's approval.** Written from the Fichero Server surface review of
> 2026-12-10 (read at `5522c8e30d`: 1,033 operations, 706 the app calls, 327 it does not). The review put six
> questions to the owner and none is ruled yet. Where a line below rests on one, it states the review's recommended
> answer as the spec's current position and says **pending owner ruling (question N)**; the six are listed once under
> "Open questions for the owner", so a ruling is an edit to that one line and to the lines that cite it.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built.
>
> **Owns / Does not own.** This spec OWNS the shape of the Fichero Server's API: which areas exist, what a path and a
> schema are called, which door a client uses for a write, the classes of an operation the app does not call, and the
> guard that holds them. It does NOT own: the removals themselves, one line per route module that goes
> (`architecture/one-path.md`, section D); how the CLI and the MCP tools are generated from the contract
> (`harness/surfaces-from-openapi.md`); that the committed contract is current (`harness/version-and-contract-integrity.md`);
> the audited action a write runs through (`harness/audited-action-layer.md`); how bytes travel
> (`transport/transport-http-uds.md`); the layout of the server's code (`harness/code-organization.md`). The other specs
> that name a route are not edited by this spec: each removal, merge or rename step edits the specs it touches, in the
> same step as the route.

## Intent (the design)

The Fichero Server's API grew one feature at a time: the contract has 1,033 operations in 98 path families, several
words for one thing (project, library and registry; workflow, chain and recipe; claim and statement), and for many writes
two doors, a typed route and an audited action. No spec said which areas exist, what a path is called or which door a
client uses, so nothing could be checked against a rule.

The rule is one name per thing and one door per job, in the product's words. Fifteen areas replace the 98 families.
A path says its area first and then the thing, in the word a person sees in the app. The app writes through one door.
Every operation the app does not call is in one ledger under one of four classes, so "what the app does not do yet"
is one list and one command, and a route with no caller and no reason cannot be added.

Renames are cheap now and will not stay cheap: the Swift client, the CLI and the MCP tools are all generated from the
contract (`harness/surfaces-from-openapi.md`), and there are no outside callers yet.

## The fifteen areas

"Now" counts today's operations that would live in the area; "uncalled" counts those the app does not call. A prefix
is given where the review names one; the others are question 7.

| Area | Now | Uncalled | Holds | Prefix | Families today |
|---|---|---|---|---|---|
| library | 62 | 19 | the thing a person opens, its registry, vocabularies, snapshots, synced folders | `/api/libraries` | registry, registries, libraries, library, library-items, storage, classifications, bookmarks, locations, stats, sync-folders |
| sources | 132 | 34 | documents and pages, import, images, the one typed link, rights, annotations | question 7 | documents, ingest, images, conversion, formats, pages, sources, source-settings, links, annotations, references, rights, fonts, changes, view |
| segments | 58 | 28 | geometry, passes, matches, georeference | question 7 | segments, artifacts, georeference |
| readings | 46 | 20 | readings, reading orders, hands, letterforms, signs, editorial marks, checking | `/api/readings` | content-representations, reading-orders, hands, letterforms, campaigns, signs, editorial, check, multilingual |
| recipes | 150 | 29 | recipes, steps, tools, runs, set up, bake-offs, Find the Documents | `/api/recipes` | recipes, workflows, workflow-execution, chains, batches, schedules, triggers, find-documents, reading-at-scale |
| activity | 54 | 21 | the one job model: jobs, the stream, pause, history | `/api/activity` | activity, tasks |
| models | 96 | 31 | providers, installed models, runtimes, run settings, clusters, training, evaluation | `/api/models` | providers, models, local-models, local-inference, model-comparison, training, evaluation, hpc, ai |
| knowledge | 171 | 40 | entities, statements, review, predictions, notes, citations, interpretations | `/api/knowledge` | kg, entities, claims, claim-links, notes, citations, citation-usages, bibliography, topics, hermeneutics |
| search | 21 | 5 | one search door, saved searches, the embedding choice | question 7 | search |
| explore | 18 | 12 | boards, sets, orders | question 7 | canvas, organize |
| export | 20 | 11 | one export door with a format, kept exports, IIIF | question 7 | export, iiif |
| sharing | 57 | 18 | sign-in, people, devices, pairing, other Macs, local clients | question 7 | auth, authz, pair, users, machines, clients, sandbox |
| research | 60 | 18 | research projects, chat | question 7 | research, chat (agent-memory, agents and policies go) |
| integrations | 26 | 5 | other apps, MCP servers | question 7 | integrations, mcp-servers, mcp |
| system | 47 | 21 | health, settings, the action door, the audit | question 7 | health, settings, actions (migrations and workers go) |

## What the person sees

Nothing in the app: no window, menu or pane changes, and a rename step leaves every screen as it was. The one thing a
person looks at is the guard's printed table, and that person is a contributor at a terminal.

- **Opener.** `scripts/check_endpoint_coverage_matrix.py` with no flags prints the counts per class and the
  class-by-area table; `--todo` opens the list of what the app does not do yet.
- **Empty.** A class or an area with no entry prints its row with 0, never a missing row; `--todo` with no app-todo
  entry prints "nothing owed" and exits 0.
- **Loading.** None: the scan reads files and prints once, in seconds.
- **Error.** Each failure is one line naming the operation, the missing field or the stale entry, and what to do; the
  exit code is non-zero.
- **Acceptance.** A contributor who adds a route with no caller and no ledger entry reads, from the guard's output
  alone, that the route needs wiring or a class, and which fields that class needs.

## Behaviours

Each naming and schema rule is tested by a scan of the committed contract
(`fichero-server/tests/contracts/openapi.json`), so the rule fails in seconds with no server running. The scans are to
write as one test module, test_server_api_shape, under `fichero-server/tests/unit/api/`; a rule not yet true starts as a count that may only
fall, with today's number in the test.

### A. The areas

- `server-api.areas.every-operation-has-one-area` — **[GAP]** (#7174) every operation in the contract belongs to exactly
  one of the fifteen areas of the table above, and the table is the only list of areas. Today the contract's paths
  start with 94 different first segments, which the review groups as 98 families. Acceptance: the scan maps every
  operation to one area and fails on a path that maps to none or to two. *Test:* to write,
  test_server_api_shape (`every_operation_has_one_area`).
- `server-api.areas.toolsets-are-the-areas` — **[GAP]** (#5453) the MCP server's toolsets and the CLI's command groups
  are the fifteen areas, so an agent and a person at a terminal pick work by the same names the app uses
  (`openapi.mcp.toolsets-by-tag` in `harness/surfaces-from-openapi.md` builds toolsets from the contract's tags; the tags
  become the areas). Acceptance: the set of tags in the contract is the fifteen area names. *Test:* to write,
  test_server_api_shape (`tags_are_the_areas`); `fichero-mcp/tests/test_mcp_generated.py` unchanged.

- `server-api.areas.every-route-has-an-app-half` — **[OK]** (#7820) every engine route is called by Swift code a view reaches
  (by name or path, through the functions and stores in between), or is marked internal in the guard's short allowlist
  or in the endpoint ledger, or is in a shrink-only baseline of today's gaps. Acceptance: a route added with no caller in a view
  fails `scripts/check_route_has_app_half.py` and names the route; a baseline entry that is now reached or gone
  also fails. *Test:* `fichero-server/tests/unit/scripts/test_check_route_has_app_half_7820.py`.

### B. Names: one word per thing, the product's words

- `server-api.names.library-not-project` — **[GAP]** (#7174) **pending owner ruling (question 3)**; current position:
  library is the one word for what a person opens, in every path and schema (`/api/libraries`); `registry`,
  `registries` and `library` fold into it, `/api/projects` goes, and project survives at most in text a person reads.
  Acceptance: no path segment and no schema name says project, registry or registries. *Test:* to write,
  test_server_api_shape (`one_word_for_the_library`, a count that only falls).
- `server-api.names.recipe-step-tool` — **[GAP]** (#7174) **pending owner ruling (question 6)**; current position: the
  running of work is said in recipe, step and tool: `/api/workflows` becomes `/api/recipes`, `/api/workflows/tools`
  becomes `/api/recipes/tools`, `/api/workflow-execution/threads` becomes `/api/recipes/runs`. Acceptance: no path says
  workflow, workflows or workflow-execution. *Test:* to write, test_server_api_shape (`recipe_step_tool`).
- `server-api.names.batches-go-schedules-run-as-jobs` — **[GAP]** (#7174) **pending owner ruling (question 4)**; current
  position: chains and batches leave the contract (a recipe run over a selection is the batch); schedules and triggers
  stay only if the Automation menu stays, and then they run through the job queue under the recipes area. Acceptance:
  no path says chains or batches. *Test:* to write, test_server_api_shape (`no_chains_no_batches`).
- `server-api.names.statement-not-claim` — **[GAP]** (#7174) **pending owner ruling (question 6)**; current position:
  where a person can see the word it is statement: `/api/claims`, `/api/claim-links` and `/api/kg/claim-*` become one
  `/api/knowledge/statements`. Acceptance: no path says claim. *Test:* to write, test_server_api_shape
  (`statements`).
- `server-api.names.interpretation-not-hermeneutics` — **[GAP]** (#7174) **pending owner ruling (question 6)**; current
  position: `/api/hermeneutics` becomes `/api/knowledge/interpretations`. Acceptance: no path says hermeneutics.
  *Test:* to write, test_server_api_shape (`interpretations`).
- `server-api.names.a-reading-is-a-reading` — **[GAP]** (#7174) **pending owner ruling (question 6)**; current position:
  `/api/content-representations` becomes `/api/readings`; source, segment and reading are the words of the paths under
  the sources, segments and readings areas. Acceptance: no path says content-representations. *Test:* to write,
  test_server_api_shape (`readings`).
- `server-api.names.one-job-model` — **[GAP]** (#7174) everything that runs is a job under `/api/activity/jobs`: the 15
  `/api/tasks` routes fold in (status, list, cancel and result are the jobs routes; each start becomes an action that
  reports as a job), and a model's state leaves `/api/activity/models` for `/api/models`. Acceptance: no path starts
  with `/api/tasks` or `/api/activity/models`. *Test:* to write, test_server_api_shape (`one_job_model`).
- `server-api.names.no-doubled-segments-one-spelling` — **[GAP]** (#7174) a path repeats no segment
  (`/api/iiif/iiif/...` today) and one job has one spelling: not `/many` beside `/batch` beside `/bulk`, and not a
  `/delete` post beside `DELETE`. Acceptance: the scan finds no path with a repeated neighbouring segment and at most
  one of the three plural spellings in the contract. *Test:* to write, test_server_api_shape
  (`no_doubled_segments`, `one_spelling`).
- `server-api.names.one-family-a-step` — **[GAP]** (#7174) **pending owner ruling (question 6)**; current position: the
  API is renamed by area now, one family in each step, after the removals: the step regenerates the contract, the Swift
  client, the CLI and the MCP tools, and edits every spec that names the old prefix in the same step. Acceptance: after a
  rename step the old prefix is in no path of the contract and in no file under `docs/contributor_manual/specs/`.
  *Test:* to write in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`: the guard's scan of
  the specs for a prefix its ledger records as replaced (`replaced_by`, `target`).

### C. Doors: one door per write

- `server-api.doors.the-app-writes-through-the-action-invoke` — **[GAP]** (#7174) **pending owner ruling
  (question 2)**; current position: the app makes every write through the action invoke (`POST /api/actions/invoke`,
  `harness/audited-action-layer.md`), so a write is one undo step and one audit row and the guard can count it. Today
  23 actions have two doors in the app. Acceptance: no app code calls a typed write route that has an action; the
  guard's action axis shows each of the 23 reached once. *Test:* to write in
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py` (`a_write_has_one_door_in_the_app`, a count that only falls from 23).
- `server-api.doors.typed-write-routes-are-for-the-cli-and-mcp` — **[GAP]** (#7174) **pending owner ruling
  (question 2)**; current position: a typed write route that stands beside an action stays for the CLI and the MCP
  tools only, and its ledger entry is `not-for-app` with `app_reach: action:<name>`. Acceptance: every such route has
  that entry, and the entry fails when the action's name leaves the Swift code. *Test:* to write in
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py` (`a_typed_write_beside_an_action_is_not_for_app`).

### D. The classes of an operation the app does not call, and the guard

The guard is `scripts/check_endpoint_coverage_matrix.py` and its one ledger
`scripts/check_endpoint_coverage_matrix_known_gaps.json`. The ledger is the list; this spec states the rule, not the
entries.

- `server-api.guard.unreached-and-unlisted-fails` — **[OK]** (#1925) an operation is reached when its generated name is
  in the Swift code of the Mac and iOS clients, or its path is in Swift code that is not a comment; an operation not reached and not in the
  ledger fails the guard, so a new route arrives wired or listed. *Tests:*
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`,
  `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py`.
  Built note (#8071): the scan also reads `fichero/fichero-core/Sources`; the matrix test pins it through `scan_rglob`.
- `server-api.guard.four-classes` — **[GAP]** (#1925) every ledger entry is an object with `class`, `area` and `why`,
  and the class is one of four: **app-todo** (a capability the app should offer: `spec`, a file that exists or the
  words `no spec`, and `surface`, where it will show), **not-for-app** (by design: `user`, who calls it, and
  `app_reach` when the app reaches it another way, `action:<name>` or `webview`), **remove** (`issue`, and
  `replaced_by` when something replaces it) and **merge** (`target`, the operation or area it folds into, and
  `issue`). Today an entry is a free-text string (334 entries). At the review the 327 uncalled operations were 115
  app-todo, 83 not-for-app, 73 remove and 56 merge. Acceptance: the guard fails on an entry with no class, an unknown
  class, a missing field for its class, an app-todo whose spec file does not exist, or a remove or merge with no
  issue. *Test:* to write in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py` (one case per failure).
- `server-api.guard.reach-through-an-action` — **[GAP]** (#1925) a second reach axis: an operation is also reached when
  its handler invokes a registered action whose name is in Swift code outside the generated AppleScript verb tables;
  an `app_reach` claim is checked the same way and fails when the scan cannot confirm it. Action names the server
  hands the app at run time stay declared in the ledger. Today 42 not-for-app operations are reached by the app
  another way (39 through an action, 3 through the web pane) and the guard counts them as gaps. Acceptance: an
  operation whose action the app invokes is not listed as unreached; removing the action's name from Swift fails the
  guard. *Test:* to write in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`.
- `server-api.guard.a-stale-entry-fails` — **[GAP]** (#1925) a ledger entry whose operation is now reached, or gone
  from the contract, fails the guard. Today the guard prints the stale entries and passes (seven at the review).
  Acceptance: an entry for a reached operation exits non-zero with its key. *Test:* to write in
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`.
- `server-api.guard.no-spec-only-falls` — **[PARTIAL]** (#1925) the number of operations no spec owns may only fall.
  *Built:* a baseline list (`scripts/check_endpoint_coverage_matrix_no_spec_baseline.json`, 691 entries by path or
  operation id) and a failure for a new route no spec names. *Not built:* the count as one number in the ledger's
  `_meta` entry, over all operations (99 at the review, placed by subject: 63 after the removal batches, zero when the
  eight queued specs land), a second number for app-todo entries that say `no spec` (4 at the review), and the baseline
  file retired once every entry carries a spec field. *Test:*
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`; the `_meta` cases to write there.
- `server-api.guard.prints-what-the-app-does-not-do` — **[GAP]** (#1925) with no flags the guard prints the counts per
  class and a class-by-area table; `--todo` lists the app-todo entries grouped by surface with their spec; `--class`
  and `--area` filter. Acceptance: `--todo` prints every app-todo entry once under its surface. *Test:* to write in
  `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`.
- `server-api.classes.uncalled-route-modules-leave` — **[GAP]** (#7174) **pending owner ruling (question 1)**; current
  position: the route modules nobody calls leave the contract in removal batches A (30 operations) and B (about 16);
  georeference, campaigns and comments stay as app-todo, because the ledger and a spec both say an app surface is
  coming. The removals themselves are `architecture/one-path.md`'s lines (section D); this line is the class they
  carry until they land. Acceptance: every operation of batches A and B has a `remove` entry with its issue, and none
  of the three kept modules has one. *Test:* to write in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`.
- `server-api.classes.bibliography-import-is-not-for-app-yet` — **[GAP]** (#7174) **pending owner ruling
  (question 5)**; current position: bibliography attach and import are not a feature of the first release: their two
  routes are `not-for-app` until `export/citations-and-bibliography.md` exists, and the citation rendering the app
  already calls stays. Acceptance: the two routes' entries are `not-for-app` and name that spec as the reason. *Test:*
  to write in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`.

### E. The schemas

- `server-api.schema.one-answer-of-each-kind` — **[GAP]** (#7174) the schema set has one list-answer shape, one deleted
  answer and one action answer, each used by every route that returns that kind. Acceptance: the scan finds one schema
  of each kind and no second shape with the same fields under another name. *Test:* to write,
  test_server_api_shape (`one_list_answer`, `one_deleted_answer`, `one_action_answer`; counts that only fall).
- `server-api.schema.no-untyped-answers` — **[GAP]** (#7174) no operation answers with an untyped object: every answer
  names a schema with its fields. Acceptance: the scan finds no response whose schema is a bare object. *Test:* to
  write, test_server_api_shape (`no_untyped_answers`, a count that only falls).

## Build order

Not here: the removal batches (`architecture/one-path.md`), the server code moves (`harness/code-organization.md`),
tasks into jobs as built (`ui/activity-pane.md`), and the specs the review found missing (each has its own line in
the retired build order). A step that changes a route edits the specs that name it in the same step.

### Stage 1 — The guard holds the classes

#### Step 1.1 — The ledger's entries are objects with a class; the stale ones go (#1925)
- Behaviours: `server-api.guard.four-classes`, `server-api.guard.a-stale-entry-fails`, `server-api.classes.uncalled-route-modules-leave`, `server-api.classes.bibliography-import-is-not-for-app-yet`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py (extended)
- Size: M

#### Step 1.2 — Reach through an action; the printed table and its filters (#1925)
- Behaviours: `server-api.guard.reach-through-an-action`, `server-api.guard.prints-what-the-app-does-not-do`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py (extended)
- Depends on: 1.1
- Size: M

#### Step 1.3 — No spec is one number that only falls (#1925)
- Behaviours: `server-api.guard.no-spec-only-falls`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py (extended)
- Depends on: 1.1
- Size: S

### Stage 2 — The shape as scans of the contract

#### Step 2.1 — Every operation has one area; tags are the areas (#7174, #5453)
- Behaviours: `server-api.areas.every-operation-has-one-area`, `server-api.areas.toolsets-are-the-areas`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 1.1
- Size: M

#### Step 2.2 — The naming and schema scans, each a count that only falls (#7174)
- Behaviours: `server-api.names.no-doubled-segments-one-spelling`, `server-api.schema.one-answer-of-each-kind`, `server-api.schema.no-untyped-answers`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 2.1
- Size: M

### Stage 3 — One door per write (after question 2)

#### Step 3.1 — The app's 23 double-door writes go through the action invoke (#7174)
- Behaviours: `server-api.doors.the-app-writes-through-the-action-invoke`, `server-api.doors.typed-write-routes-are-for-the-cli-and-mcp`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py (extended)
- Depends on: 1.2
- Size: L

### Stage 4 — The renames, one family a step (after the removal batches and questions 3, 4 and 6)

#### Step 4.1 — The rename rule and its scan of the specs (#7174)
- Behaviours: `server-api.names.one-family-a-step`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py (extended)
- Depends on: 1.1
- Size: S

#### Step 4.2 — Library, not project (#7174)
- Behaviours: `server-api.names.library-not-project`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 4.1
- Size: L

#### Step 4.3 — Recipe, step and tool; chains and batches go (#7174)
- Behaviours: `server-api.names.recipe-step-tool`, `server-api.names.batches-go-schedules-run-as-jobs`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 4.1
- Size: L

#### Step 4.4 — Statements and interpretations (#7174)
- Behaviours: `server-api.names.statement-not-claim`, `server-api.names.interpretation-not-hermeneutics`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 4.1
- Size: L

#### Step 4.5 — Readings; the one job model (#7174)
- Behaviours: `server-api.names.a-reading-is-a-reading`, `server-api.names.one-job-model`
- Tests: test_server_api_shape (fichero-server/tests/unit/api/, to write)
- Depends on: 4.1
- Size: L

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | the contract scans: areas, names, schemas | test_server_api_shape (`fichero-server/tests/unit/api/`, to write) |
| Guard (Python) | y | the ledger's classes and fields, the two reach axes, stale entries, the no-spec numbers, the printed table | `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py` |
| App (Swift) | n | nothing a person sees changes; a rename step's proof is that the generated client still builds and the app's tests pass unchanged | the app's existing suites |
| CLI and MCP | y | groups and toolsets are the areas | `fichero-mcp/tests/test_mcp_generated.py` |

## Decisions

- 2026-12-10 manager: Why every server capability gets a spec with a server half and an app half and a guard flags what the app does not do yet: with no users, routes and server code are cleaned up now; landings follow the build order, tiers 1 and 2 first. Added from the owner's rulings of that day and two reviews (Fichero Server surface review; Recipes window and training proposal). (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-10 owner: The Fichero Server API as fifteen areas in the product's words, one name per thing, one door per write, and for every server capability a spec with a Fichero Server half and an app half; with it the surface guard (check_endpoint_coverage_matrix, a class on every entry): of 1,033 operations the app calls 706; 99 operations have no spec, a count that may only fall. After the guard come removal batches A (30 operations) and B (about 16): with no users yet, now is when routes are removed, merged and renamed. (moved from the old build order, §In order, #8514)

## Open questions for the owner

Questions 1 to 6 are the surface review's, in its numbering; each gives the review's recommended answer, which the
lines above hold as the current position. Question 7 is this spec's.

1. **Do the route modules nobody calls leave the contract** (`architecture/one-path.md`, Question 1)? Recommended: yes
   for removal batches A and B; georeference, campaigns and comments stay as app-todo.
   (`server-api.classes.uncalled-route-modules-leave`)
2. **Which door does the app use for a write that has both a typed route and an action?** Recommended: the action
   invoke for every write; typed write routes stay for the CLI and MCP only, marked not-for-app.
   (`server-api.doors.*`)
3. **Does the word project stay?** Recommended: library is the thing a person opens, in every path and schema; project
   survives only in text a person reads, if wanted, and `/api/projects` goes. (`server-api.names.library-not-project`)
4. **Do batches, schedules and triggers stay** (`architecture/one-path.md`, Question 4)? Recommended: retire batches
   now; keep schedules and triggers only if the Automation menu stays, and then run them through the job queue.
   (`server-api.names.batches-go-schedules-run-as-jobs`)
5. **Is bibliography and citation import a feature of the first release?** Recommended: no; the two routes are
   not-for-app until an export and citation spec exists, and the citation rendering the app already calls stays.
   (`server-api.classes.bibliography-import-is-not-for-app-yet`)
6. **May the API be renamed by area now** (workflows to recipes, claims to statements, content-representations to
   readings, hermeneutics to interpretations)? Recommended: yes, one family in each step after the removals, while
   every client is generated and there are no outside callers. (`server-api.names.recipe-step-tool`,
   `.statement-not-claim`, `.interpretation-not-hermeneutics`, `.a-reading-is-a-reading`, `.one-family-a-step`)
7. **The path prefix of the nine areas the review gives none for** (sources, segments, search, explore, export,
   sharing, research, integrations, system). Recommended: the area's name as the first segment after `/api`, as for
   the other six, except system, whose health, settings and action routes keep their own first segments.

## Sources

- The Fichero Server surface review of 2026-12-10 (the manager's inputs; sections Target organization, Where the
  organization is written down, The guard, Questions for the owner), with its classification of the 327 uncalled
  operations, which seeds the ledger.
- `architecture/one-path.md` (the rule this spec applies to the API, and the removals).
- `scripts/check_endpoint_coverage_matrix.py` (the guard as built, #1925).

## Open questions

- The spec is a draft the owner approves and its six questions are not ruled yet; removal batches A and B wait on the owner's answer to the surface review's question 1. (asked 2026-12-10 in the old build order, §In order; moved #8514)
