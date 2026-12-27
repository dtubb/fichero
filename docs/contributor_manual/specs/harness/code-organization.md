# Code Organisation — how the tree is laid out and kept tidy — Design Spec

> Milestone: code-organization
> Manual: docs/contributor_manual/swiftui-development-standards.md — the "File Organization & Size Guidelines" section
> carries the Swift half for contributors; `backend-development-standards.md` gets a matching "Where a module lives"
> section when Step 1.1 lands. No user-manual section: this is a contributor rule set.

> **Status: APPROVED by the owner 2026-11-14 (the six rulings in the last section folded into the bullets they decide;
> owner request 2026-11-14: a spec for how the code is organised and kept tidy, and a review of the tree against it; the
> review is `agent-work/reviews/code-organization-review-2026-11-14.md`, the first-wave briefs, G0, V1, G1, G2, P1 and S5, were run and are deleted; what each built is in the bullets below).**
> Tags: **[OK]** built and enforced · **[PARTIAL]** a guard exists, the rule is wider than it checks · **[GAP]** a rule with no
> guard. Issues: #1944 (folders), #1945 (dead files), #1941 (Xcode registration), #4446 (lint ratchet), #1915 (comment
> hygiene), #3040 (shell size), #2569 (routes grouping), #2566 (engine package reorg), #6318 (`--since` guards).
>
> Scope with other docs: `AGENTS.md` "Where Things Live" stays the short rule for agent scratch and the repo root; this spec
> is the long form for product code and the one the guards cite. `design/swiftui-app-reorg.md` (2026-07) and
> a survey of the engine package (2026-07, a working note since deleted) are the surveys this spec grew from; their **shim strategy is
> superseded** by `AGENTS.md` rule 0 (a move is a hard cutover in one commit, never an alias module).
>
> Added 2026-12-06 (owner's ruling of that day: the whole milestone is foundational and sits in tier 1 of
> the retired build order; shared types leave view code for a Swift package first): section H, the Swift core module, with
> Stages 0, 4 and 5 of the build order, and the table "Measured again". Section H is written from the ruling; the manager
> approved its cut on 2026-12-06 after a Fable review, with its fixes folded in (tools 6.2, three-way pins, hosted
> tests reach moved types as `public`, compile conditions stay, no double link, two batches in Step 0.2, the hosted-run
> skip for a package-only train); no line of sections A to G changed its acceptance text.
>
> Added 2026-12-10: section I, a design review of the engine client (plugin, contract size, alternatives, fit with the
> core module). It is a proposal, AWAITING OWNER, with five questions; it adds no behaviour and changes no acceptance text.
>
> Added 2026-12-11: section J, the layout of the Fichero Server package, with Stage 6 of the build order and the
> table "Measured a third time". It is written from the Fichero Server surface review of 2026-12-10 (its section
> "Server code layout") and recounted on the tree; it is a **DRAFT until the owner rules**, and no line of sections A
> to I changed its acceptance text. The Swift core module (section H, Stage 0) stays first in the order.
>
> Added 2026-12-19: section K, views beside the core module rendered to images (snapshot tests and the manuals'
> screenshots from one mechanism), with Stage 7 of the build order, from the owner's word of that day (#7513). The views
> live in a sibling package, `fichero/fichero-ui`, on the manager's direction of the same day. It is a **DRAFT until
> the owner rules** its one question, and no line of sections A to J changed its acceptance text.

## Intent

A contributor or an agent who knows one feature finds its code in one place, names tell what a file holds before it is
opened, nothing in the tree is unreachable, no file is too big to review, and every one of these holds by a guard that
runs on the builder, not by a sweep: the files a batch adds or moves are judged in that batch, the tree's old debt nightly. Two trees: the SwiftUI app under `fichero/fichero` with its tests under
`fichero/Tests`, and the Python engine under `fichero-server/src/fichero_server` with its tests under
`fichero-server/tests` (the CLI, MCP and Builder packages follow the same rules). Measurements in this spec are from
2026-11-14 at `7438dd2f5d`.

## Prior art (reuse, do not invent)

- **Feature folders**, not layer folders, for SwiftUI: Apple's sample apps and the SwiftUI community put a feature's
  views, its view-local state and its previews together; shared layers stay small. The app already does this under
  `Views/<Feature>/`; `Models/` and `Services/` are the two layer folders that outgrew the pattern.
- **One type per file, `Type+Topic.swift` for extensions**: the Swift API design guidelines and SwiftLint's
  `file_types_order`/`file_name` rules; the app's `ContentView+*.swift` family is the local example.
- **Python src layout and PEP 8 module names**: `src/<package>/<domain>/<module>.py`, `snake_case`, a module named for
  what it does; tests mirror the package tree (pytest's convention and the engine's own `tests/unit/<package>/`).
- **Dead code by tool, not by eye**: `periphery` for Swift (whole-project, needs an index build, so nightly),
  `vulture` for Python (static, seconds, so per batch), jcodemunch `find_dead_code` for the import graph, and the repo's
  own `check_dead_files.py`. The existing guard's blind spot (a file reached only through an extension) is why the
  adopted tools are the rule and the home-made scanner is the floor.
- **Ratchets, held exactly**: `check_swiftlint_warning_ratchet.py` (#4446), `check_coverage_ratchet.py` (#4249),
  `check_release_size_ratchet.py` (#4444): a committed baseline, a count that may never rise, `--update-baseline` as a
  decision. The compiler-warnings ratchet below copies that shape.

## What exists today (measured 2026-11-14)

| Concern | Guard | Runs | Notes |
|---|---|---|---|
| Catch-all Swift folders | `scripts/check_folder_organization.py` | per batch | >18 loose files in one folder, or a named mixed-concern folder; 8 known offenders |
| Dead Swift files | `scripts/check_dead_files.py` | per batch | primary type referenced nowhere else; 18 known candidates, 5 of them false positives (extension-only files) |
| Swift file in the target | `scripts/check_xcode_registration.py` | per batch | synchronized root, so a file on disk compiles; catches `membershipExceptions` |
| Shell file size | `scripts/check_shell_chrome.py` rule 3 | per batch | `ContentView*` / `Sidebar*` ≤ 1000 lines, no allowlist |
| SwiftLint sizes | `.swiftlint.yml` (the one config) | per batch (errors) | file 400 warn / 1000 error; type 250 / 500; function 50 / 100; line 140 / 200 |
| SwiftLint warnings | `scripts/check_swiftlint_warning_ratchet.py` | `--since` per batch; whole tree nightly | baseline 123 in `scripts/swiftlint_warning_baseline.json`; harness.toml `since_guards` |
| Per-file lint ratchet | `fichero-builder/fichero_builder/lint.py` | ready check, per batch | swiftlint and ruff by rule per touched file against the base; a new file must be clean |
| Python lint | `ruff.toml` (`E4 E7 E9 F`) | per batch | error-only set, zero tolerance; no warning class to ratchet |
| Commented-out code | `scripts/check_comment_hygiene.py`, `scripts/check_python_comment_hygiene.py` | per batch | 3+ code-like comment lines; `TODO` must cite an issue |
| Duplicate handlers | `scripts/check_duplicate_paths.py` | per batch | same METHOD+PATH twice, two KG row writers |
| Compiler warnings (Swift) | none | — | the build rung keeps `error:` lines only (`check_tool.py`) |
| Type checking (Python) | none | — | no pyright or mypy anywhere in the repo |
| Dead Python | none | — | no vulture; jcodemunch `find_dead_code` is advisory |

### Measured again (2026-12-06, at `0e202ecd25`)

The table above and the "Today" figures in the bullets are of 2026-11-14 and stay as written. These are the same things
counted again, by the guards where a guard exists and by a text scan where none does.

| What | 2026-11-14 | 2026-12-06 | How counted |
|---|---|---|---|
| Swift files under `fichero/fichero` | — | 1,898 (Views 1,150, Models 409, Services 257, App 75, Intents 5, root 2) | `git ls-files` |
| Loose files at the root of `Models/`, of `Services/` | 355, 220 | 355, 220 (the guard held both; every new file went into a subfolder) | `ls` |
| Catch-all Swift folders | 8 known offenders | 28 known entries, none new | `check_folder_organization.py` |
| Dead Swift file candidates | 18 known | 16 known, none new | `check_dead_files.py` |
| Swift files over 1,000 lines; from 400 to 1,000 | 1; 86 | 1 (`SpaceSceneView.swift`, 1,170); 83 | `wc -l` |
| SwiftLint warning baseline | 123 | 149 | `scripts/swiftlint_warning_baseline.json` |
| Python modules over 1,000 lines, not generated, the four products | 84 | 84 (engine 77, Builder 5, CLI 2) | `wc -l` |
| Python modules over 1,500 lines (the owner's line) | not counted | 49 (engine 44, Builder 3, CLI 2) | `wc -l` |
| Python modules over 3,000 lines | 8 | 13 (engine 10, Builder 2, CLI 1) | `wc -l` |
| The largest engine modules | `db/__init__.py` 8,503; `vision_base.py` 6,430; `segments.py` 6,150; `execution/jobs.py` 5,554; `llm/__init__.py` 5,119 | 9,139; 6,436; 7,221; 6,456; 5,119; then `api/routes/document/documents.py` 4,864 | `wc -l` |
| Builder and CLI modules over 1,500 lines | not counted | `fichero_builder/queue.py` 5,822; `fichero_builder/check_tool.py` 4,496; `fichero_builder/console.py` 1,597; `fichero_cli/__main__.py` 4,787; `fichero_cli/client.py` 2,471 | `wc -l` |
| Guards this spec calls "(to write)" | 14 | 9 to write, 5 built (`check_python_file_size_ratchet` #7541, `check_engine_package_layout`, `check_swift_core_boundary`, `check_swift_hostless_share`, `check_swift_layer_direction`): `check_vulture_ratchet`, `check_pyright_ratchet`, `check_swift_compiler_warning_ratchet`, `check_repo_root`, `check_periphery_ratchet`, `check_swift_dead_declarations_ratchet`, `check_feature_flags_have_readers`, `check_duplicate_functions_ratchet`, `review_dead_code` | `ls scripts/` |
| Function bodies of 8 lines or more that exist in two files, exact copies | app 65 clusters, engine 23 (the review's scan, 2026-11-30) | app 29 clusters (59 functions, 730 lines), Python 9 (23 functions, 306 lines) | a simpler scan (bodies compared after comments and blank lines are removed; Python by syntax tree); the review's scan is not in the repository, so the two columns are not one measure and no fall is claimed |
| Dead declarations, tests-only symbols, operations with no hand-written caller | 301; 280 and 191; 260 | not counted again | the review's scans are not in the repository (`code-org.review.monthly-numbers`) |

What the second column says: the file guards held (nothing new was misplaced), and the size rules with no guard did
not (five more modules passed 3,000 lines in three weeks, the two largest Builder modules among them). The size
ratchet of Step 1.3 is the oldest unbuilt guard that would have stopped a measured rise.

### Measured a third time (2026-12-11, at `a3b09b7f20`): the Fichero Server package

The two tables above stay as written. These are the figures section J stands on. The surface review of 2026-12-10
counted at `5522c8e30d`; the last column is a count on today's tree by a scan of the syntax tree of every module
under `fichero-server/src/fichero_server` (`git ls-files`, `wc -l`, `ast`).

| What | The review (2026-12-10) | 2026-12-11 |
|---|---|---|
| Modules; lines | 840; 358,000 | 840; 358,270 |
| Modules over 1,000 lines; over 1,500; over 3,000 | 78; not given; 10 | 78; 44; 10 |
| The largest | `db/__init__.py` 9,166; `api/routes/document/segments.py` 7,221; `execution/jobs.py` 6,500; `workflows/tools/vision_base.py` 6,439; `llm/__init__.py` 5,155; `api/routes/document/documents.py` 4,711 | 9,174; 7,221; 6,500; 6,439; 5,155; 4,711; then `workflows/tools/extractors.py` 3,577, `api/routes/system/recipes.py` 3,449, `api/main.py` 3,257, `models/__init__.py` 3,182 |
| Methods of the one `Database` class in `db/__init__.py` | 276 | 251 lines that open a method (`def` at class depth) |
| Audited actions (`@action`), and how many are defined in a module under `api/routes/` | 480; 470 | 480; 470 |
| Router modules over 1,000 lines | 33 | 32 |
| Modules outside `api/` that import from `api.routes` | 53 | 57, every one inside a function (none at the top of a module) |
| Private names (a leading underscore) one router imports from another | 56 | 86 import statements in 49 router modules, bringing 82 distinct names across 63 pairs of modules |
| Folders under `api/routes/`; modules loose beside them | 17 | 16 folders and 7 loose modules |
| Modules loose at the package root beside `__init__.py` and `__main__.py` | 20 | 18 |
| Shim modules that assign `sys.modules[__name__]` | 6, none under `api/routes` | 6, all under `workflows/` |
| Permission dependencies named `_require_*` defined in routers | 14 | 12 distinct names |

Where the two columns differ the method differs or the tree moved; the review does not give its scan. Each count of
section J is fixed by its guard on the day the guard lands (Step 6.1), not by either column.

## Behaviours

### A. Folders

- `code-org.folders.root` [OK] — The repo root holds governance docs (`AGENTS.md`, `CLAUDE.md`, `CONSTITUTION.md`,
  `CONTRIBUTING.md`, `README.md`, `USER.md`, `CHANGELOG.md`, `RELEASE_NOTES.md`, `LICENSE`, `LICENSING.md`, `NOTICE`,
  `CLA.md`, `CODE_OF_CONDUCT.md`), repo-wide config (`mkdocs.yml`, `features.yaml`, `harness.toml`, `ruff.toml`,
  `.swiftlint.yml`, `coverage-baseline.json`, `requirements-docs.txt`, `.python-version`) and the product and tooling
  directories (`fichero/`, `fichero-server/`, `fichero-cli/`, `fichero-mcp/`, `fichero-builder/`, `scripts/`, `docs/`,
  `agents/`, `agent-work/`, `test-fixtures/`, `icons/`, `web/`, `pipeline/` until its removal). Nothing else: a new file
  at the root is misplaced. Built: `check_file_placement` judges a root file and the first folder of every path against this list, in `--since` and whole-tree mode (#7518); the one tracked root file off the list is baselined. Test: fichero-server/tests/unit/scripts/test_check_file_placement.py.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.swift-layers` [OK] — The app has five top-level folders under `fichero/fichero`: `App/` (lifecycle,
  windows, menus, `AppState`), `Models/` (stores and domain types), `Services/` (engine clients and manual services),
  `Intents/` (App Intents and AppleScript entry points), `Views/` (the UI), plus `Resources/`. A sixth is a ruling.
  Test: fichero-server/tests/unit/scripts/test_check_folder_organization.py (the scan floor names the tree).
- `code-org.folders.swift-feature-folders` [PARTIAL] — Under `Views/` a feature's files live in `Views/<Feature>/`, with
  subfolders when a feature passes 18 loose files (`Views/Library/ViewModes/Canvas/2D/` is the shape). A folder holds one
  feature; a folder named for a layer (`Views/Models/`) or for a single file is wrong. Built: the 18-file limit and two
  named mixed-concern folders (#1944). Not built: a single-file folder check and the layer-name check. Test:
  `scripts/check_folder_organization.py`.
- `code-org.folders.swift-models-services-by-feature` [GAP] — `Models/` and `Services/` carry one subfolder per feature
  (`Models/Segments/`, `Services/Pairing/`), named as the matching `Views/<Feature>/`; the flat root of each holds only
  cross-feature types. Today 355 and 220 files sit flat; both are known offenders of the 18-file rule since #1944 and the
  guard's allowlist lets them grow. Test: `scripts/check_folder_organization.py` once the two entries leave its
  `KNOWN_VIOLATIONS`.
  Was: the allowlist let them grow; now each `KNOWN_VIOLATIONS` entry carries its file count at baseline (355 and 220) and the
  guard fails when a count rises.
  Measured 2026-12-06: still 355 and 220 loose; 409 and 257 with the subfolders. A file that section H moves to the core
  module moves once, straight to its feature folder there, and is never first filed under `Models/<Feature>/`.
- `code-org.folders.swift-view-local-state` [OK] — A view's own `@Observable` state (a `*State`, `*Model` or `Focused*`
  type used by one feature) sits BESIDE its views in `Views/<Feature>/`; `Models/<Feature>/` holds shared state, read by
  two or more features (ruled by the owner 2026-11-14). Today 38 observable types sit under `Views/`; the guard names the
  ones a second feature reads (#1944). Built: `check_folder_organization` reports an `@Observable`/`ObservableObject` type
  under `Views/<Feature>/` that another `Views/<Other>/` or `App/` reads, with "→ Models/<Feature>/ (read by two features)";
  today's 18 are baselined (`KNOWN_SHARED_STATE`), new ones fail, `--list` names them.
  Test: fichero-server/tests/unit/scripts/test_check_folder_organization.py; `check_folder_organization --self-test`.
- `code-org.folders.swift-test-mirror` [OK] — `fichero/Tests/Unit/<platform>/<Layer>/<Feature>/` mirrors
  `fichero/fichero/<Layer>/<Feature>/`, `Tests/UI/<platform>/<Feature>/` the surfaces; a test of `Views/Segments/` goes
  under `Tests/Unit/general/Views/Segments/`. Shared helpers (`TestFixtures.swift`, `AppSource.swift`, `EngineHarness.swift`)
  sit at `Tests/Unit/general/` root. Built: the tree has the shape; 437 model tests sit flat because `Models/` is flat.
  Built: `check_folder_organization` reports a test folder
  `Tests/Unit/<platform>/<Layer>/<Feature>/` with no app folder to mirror (today 2, baselined in `KNOWN_TEST_ORPHANS`).
  Test: fichero-server/tests/unit/scripts/test_check_folder_organization.py; `check_folder_organization --self-test`.
- `code-org.folders.python-packages` [OK] — Engine code lives in one domain package under
  `fichero-server/src/fichero_server/`: `api/` (routes by resource under `api/routes/<resource>/`, transport, startup),
  `models/`, `db/`, `core/` (small utilities with no domain), `llm/`, `media/`, `formats/`, `importers/`, `knowledge/`,
  `workflows/` (+ `tools/`), `recipes/`, `execution/`, `training/`, `security/`, `transfer/`, `remote_read/`, `finddocs/`,
  `checking/`, `actions/`, `mcp/`. The package root holds `__init__.py`, `__main__.py` and nothing else. Built: the
  packages exist (#2566, #2569). Not built: 18 modules still sit loose at the root (`export_service.py`, `histdate.py`,
  `sync_folder.py`…) and nothing refuses a new one. Test (built): guard `check_engine_package_layout`, root allowlist
  of two files.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.python-no-shim-modules` [OK] — A moved module leaves nothing behind: no `from new import *` plus a
  `sys.modules[__name__]` alias (`AGENTS.md` rule 0). Today 18 such modules sit under `api/routes/` (`kg_*.py`,
  `folders.py`, `search_explain.py`, all "Moved to … (#2569)"), `api/main.py` imports 17 of them and 31 other files the
  rest. Test (built): `check_engine_package_layout` refuses a module whose body assigns `sys.modules[__name__]`.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.python-test-mirror` [OK] — `fichero-server/tests/unit/<package>/` mirrors a package of
  `fichero_server`; `tests/unit/scripts/` tests `scripts/`; `tests/unit/cli/` and `tests/unit/mcp/` test the sibling
  products until their own `tests/` dirs join the gate; `tests/integration/`, `tests/contracts/`, `tests/perf/` are the
  other legs. Built: 44 of 55 unit dirs match a package. Not built: `jobs/` (119 files, tests `execution/`), `kg/` (27,
  tests `knowledge/` and `api/routes/kg/`), `transport/` (29, tests `security/` and `api/`), `export/` (12, tests a
  module with no package), `check/`, `harness/`, `seams/`, `activity/`, `packaging/` match nothing (#2566). Test (to
  write): `check_engine_package_layout` compares the two dir sets.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.scripts-vs-package` [OK] — `scripts/` holds repo-wide gates and tooling (`check_*.py`, `verify_*.sh`,
  release and site scripts); code the engine runs lives in the package, code the builder runs in
  `fichero-builder/fichero_builder/`; a guard imports only the stdlib and its two helpers (`_scan_files.py`,
  `_check_floor.py`). Test: `fichero-builder/tests/test_no_engine_import.py`.
- `code-org.folders.fixture-provenance` [GAP] — Every file under a `tests/fixtures` or `Tests/Fixtures` folder is named
  in backticks, by its path relative to the note, in a `PROVENANCE.md` in its own folder or one above it up to the fixtures
  root, with its source and licence (#8187). The files that predate the rule are listed in
  `fichero-server/tests/fixtures/fixture-provenance-known.json` (outside the pinned `scripts/` folder); that list only
  shrinks: an entry whose file is gone, or that now has a note, fails. Hidden folders and build output are not judged.
  Built: `scripts/check_fixture_provenance.py` exits 1 on a file with no note or a stale known-list entry and 2 when it
  finds no fixture folder. Test: fichero-server/tests/unit/scripts/test_check_fixture_provenance_8187.py (a missing note,
  a note beside it or above it by relative path, a bare name from above not counting, the known-list and its stale
  entries, the real tree).

### B. Naming

- `code-org.naming.swift-file-is-type` [OK] — A Swift file is named for the one primary type it declares;
  `Type+Topic.swift` holds an extension of `Type` and declares no second public type; `#Preview` and `private` helper
  types may share the file. A file holding a family of wire types for one service is named `<Service>Types.swift` and is
  the one allowed bundle (ruled by the owner 2026-11-14: kept). Today 135 files match none of their types and 303 declare more than two top-level types. Built:
  SwiftLint `file_length`/`type_body_length` bound the size, not the count. Built (#1944): `check_swift_one_type_per_file`, baselined per
  file in `KNOWN_VIOLATIONS`, the count may only fall; it also judges the View shape word and place and the `IOS`/`MacOS`
  spelling (`code-org.naming.swift-views-end-view`, `code-org.naming.swift-platform-suffix`).
  Test: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py; `check_swift_one_type_per_file --self-test`.
- `code-org.naming.swift-views-end-view` [OK] — A `View`-conforming type ends in `View`, or in one of the shape words
  the shell uses (`Pane`, `Sheet`, `Row`, `Bar`, `Button`, `Menu`, `Picker`, `Popover`, `Cell`, `Badge`, `Label`,
  `Overlay`, `Section`, `Item`, `Field`, `Panel`, `Strip`, `Card`, `Line`, `Notice`, `Pill`); a type under `Views/` that
  is not a view is named for what it is (`*Policy`, `*State`, `*Model`). A View type outside `Views/` lives in
  `App/Menus/` (menu commands) or is misplaced. Today 33 View types sit outside `Views/`, 30 of them menus (#1944).
  Built: `check_swift_one_type_per_file` rule 3, baselined; `check_file_placement` judges a new one by the same rule. The
  guard's `SHAPE_WORDS` also accepts the shapes the tree already uses (`Host`, `Content`, `Modifier`, `Stage`, `Screen`, `Page`,
  `Tab`, `Tabs`, `Toolbar`, `Header`, `Footer`, `Chip`, `Indicator`, `Banner`, `Grid`, `List`, `Stack`, `Canvas`, `Editor`,
  `Viewer`, `Inspector`, `Reader`, `Sidebar`, `Window`, `Scene`, `Renderer`, `Commands`), and a `*Scene` or `*Window` under
  `App/` (the app's own window roots) may stay outside `Views/`.
  Test: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py; `check_swift_one_type_per_file --self-test`.
- `code-org.naming.swift-platform-suffix` [OK] — A platform-specific file or type ends in `IOS` or `MacOS` (ruled by the owner
  2026-11-14); today 13 files use `IOS`, 2 use `iOS`, 1 uses `MacOS`, so the two `iOS` files are renamed. Built: `check_swift_one_type_per_file` rule 4 flags a file or type ending `iOS`,
  `macOS` or `iOSOnly`, baselined (#1944).
  Test: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py; `check_swift_one_type_per_file --self-test`.
- `code-org.naming.python-modules` [OK] — A Python module is `snake_case` and named for what it does
  (`segment_readings.py`, `kraken_runtime.py`), never for its layer alone (`utils.py`, `helpers.py`) and never a stdlib
  name at the package root (`core/logging.py` is inside a package and allowed). Every module in the four products passes.
  Test: fichero-server/tests/unit/scripts/test_check_python_comment_hygiene.py (the scan floor walks every module); the
  name rule rides with `check_engine_package_layout` when it lands.
- `code-org.naming.python-tests` [OK] — A test file is `test_<what_it_proves>.py`, in the folder mirroring the code
  it tests; when it pins an issue the number is a suffix, `test_<what>_<issue>.py` (553 of 2,434 files, the convention in
  use). A prefix form (`test_6085_one_listing.py`, one file) is wrong. A behaviour id from a spec goes in the docstring,
  not the name. Built: `test_globs` in `harness.toml`. Not built: the suffix rule (#1915). Test (to write): one rule in
  `check_engine_package_layout`.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.naming.swift-tests` [OK] — A Swift test file ends in `Tests.swift` and names the type or surface it covers
  (`PageImageGridTests.swift`); the 11 non-test helpers (`TestFixtures`, `AppSource`, `EngineHarness`…) carry no suffix.
  Test: `scripts/check_swift_test_self_references.py`.

### C. Dead code

- `code-org.dead.no-unused-files-swift` [PARTIAL] — No Swift file whose types nobody else references. Built:
  `check_dead_files.py` (#1945) with 18 known candidates. Not built: `periphery` as the whole-project tool, nightly, so
  the extension-only false positives (5 of 18) stop living in an allowlist. Test: `scripts/check_dead_files.py`; (to
  write) `check_periphery_ratchet`, nightly, baseline count never rising.
  Measured 2026-12-06: 16 known candidates, none new.
- `code-org.dead.no-unused-python` [GAP] — No Python module, function or class with zero references, and no route that
  no client, CLI command or MCP tool reaches. `vulture` at confidence 80 over the four packages, baselined and shrink-only,
  per batch (seconds); jcodemunch `find_dead_code` stays the advisory cross-check. Today one module has no reference
  anywhere (`media/image_prep_samples.py`) (#1945; issue to file). Test (to write): guard `check_vulture_ratchet` with
  `--self-test` planting an unused function.
- `code-org.dead.test-only-code` [PARTIAL] — Production code reached only by its own test is dead with a pension: delete the
  code and the test together. The 6 Swift types reached only from `fichero/Tests` (`CacheModel`, `DragDropModel`,
  `MCPServersSheet`, `IntegrationsPlaceholderSheet`, `PageImageGrid`, `FicheroShortcuts`) go with their tests (ruled by the
  owner 2026-11-14; review batch S5). Built: (#7522) `check_dead_files.py --test-only`
  counts a reference from `fichero/Tests` separately and reports the production types only a test names (11 files on 2026-12-15, a report, exit 0); test_check_dead_files.py.
  Built: S5 deleted `CacheModel`, `MCPServersSheet`, `IntegrationsPlaceholderSheet`, `DragDropModel` and `PageImageGrid` with
  their tests (`DragDropTests.swift` keeps its URL, ID-prefix and drop-target tests); `FicheroShortcuts` stays, as the Shortcuts and Siri phrases are a
  product feature. `ScrollWheelZoom`, `SimpleWorkflowView`, `WorkflowExecutionView` and `WorkflowChainListView` (with its
  parts) are outside ruling 3 and stay, with their `KNOWN_VIOLATIONS` waivers, until the owner rules on them. Guard: `scripts/check_dead_files.py`; test: `fichero-server/tests/unit/scripts/test_check_dead_files.py`.
- `code-org.dead.no-commented-out-code` [OK] — No commented-out code blocks; a `TODO`/`FIXME` cites an issue. Test:
  fichero-server/tests/unit/scripts/test_check_comment_hygiene.py, fichero-server/tests/unit/scripts/test_check_python_comment_hygiene.py.
- `code-org.dead.waiver` [PARTIAL] — A deliberate keep is a `KNOWN_VIOLATIONS` entry (or a `# noqa: vulture` /
  `// periphery:ignore` comment) that names the issue and the reason in one line; an entry whose file is gone fails the
  guard; the list only shrinks. Built: the pattern in `check_dead_files.py` and `check_duplicate_paths.py`. Built: `_check_floor.require_reasoned_allowlist` refuses a blank reason
  (fichero-server/tests/unit/scripts/test_check_floor.py). Built: `check_dead_files.py` calls it and exits on a blank reason
  (fichero-server/tests/unit/scripts/test_check_dead_files.py::test_main_refuses_a_waiver_with_no_reason). Not built: nothing refuses an
  entry with no `#NNNN` (#1945); two `check_dead_files.py` entries have none.

### D. Size

- `code-org.size.swift-file` [OK] — A Swift file is under 400 lines (warning) and never over 1000 (SwiftLint error, the
  gate); shell files (`ContentView*`, `Sidebar*`) never over 1000 with no allowlist (#3040). A type body is under 250
  lines (warning), 500 (error); a function under 50, 100. Today one file is over 1000 (`SpaceSceneView.swift`, 1169,
  under an inline `swiftlint:disable file_length`) and 86 are between 400 and 1000. Test: fichero-builder/tests/test_lint.py (the per-file size ratchet),
  `scripts/check_shell_chrome.py` rule 3.
- `code-org.size.swift-split` [OK] — A split is by concern into `Type+Topic.swift` extensions or into sub-views in their
  own files, in the same folder; never `Helpers.swift`. A new file under `fichero/fichero` compiles by being on disk
  (synchronized root, `AGENTS.md` rule 10); a move is `git mv`; `scripts/add-swift-file.rb` and
  `scripts/remove-swift-file.rb` are for the test targets and for a `membershipExceptions` entry, never a hand edit of
  `project.pbxproj`. Test: fichero-server/tests/unit/scripts/test_check_xcode_registration.py.
- `code-org.size.python-file` [PARTIAL] — A Python module is under 1,500 lines (ruled by the owner 2026-11-14: 1,500, as a
  ratchet); a generated module (`*_generated.py`) is exempt; the gate is a ratchet (no module grows past its own count, the count of modules over the line never rises).
  Today 84 non-generated modules are over 1,000 and 8 over 3,000 (`db/__init__.py` 8,503; `workflows/tools/vision_base.py`
  6,430; `api/routes/document/segments.py` 6,150; `execution/jobs.py` 5,554; `llm/__init__.py` 5,119). A package
  `__init__.py` re-exports and holds no logic beyond 200 lines. Built: `check_python_file_size_ratchet` holds each module over the line to its baselined length, fails a new module over the line, and baselines a package `__init__.py` over 200 lines the same way; a module that shrinks fails until the baseline is lowered (#7541). Test: fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py; `check_python_file_size_ratchet --self-test`.
  Measured 2026-12-06: 84 over 1,000, 49 over 1,500, 13 over 3,000; the Builder's own `queue.py` (5,822) and
  `check_tool.py` (4,496) and the CLI's `__main__.py` (4,787) are among them, so the ratchet covers the four products
  from its first run (the table "Measured again").
- `code-org.size.python-split` [GAP] — A split moves whole functions and classes into a sibling module named for the
  concern (`segments.py` → `segments/` package with `readings.py`, `conversion.py`…), every importer repointed in the same
  commit, no re-export left behind unless the package `__init__` is the public door. Test: the ready check's
  `red_on_base` and `scripts/check_openapi_route_set_current.py` prove nothing moved off the contract (#2566).

### E. Ratchets and when they run

- `code-org.enforce.per-batch-placement` [OK] — Every batch is checked for where it put its files, not only the nightly
  tree: a guard beside `check_folder_organization.py`, `check_file_placement --since <base>`, reads `git diff --name-status
  <base>..HEAD` and judges each ADDED or RENAMED path (the new name) against the rules of this spec: a Swift file under
  `fichero/fichero/<Layer>/<Feature>/` whose layer and feature exist and whose name follows `code-org.naming.swift-*`, with
  its test under the mirror folder of `fichero/Tests` when the batch adds a test; a Python module inside a package of
  `fichero_server` (never the package root), `snake_case`, its test under `tests/unit/<package>/` named
  `test_<what>[_<issue>].py`; nothing new at the repo root or at `api/routes/` root; no new module that aliases
  `sys.modules`. A misplaced file is red with the path it should have, one line per file (the file, an arrow, the folder it belongs in, and the rule in
  a few words). Wired through `harness.toml` `since_guards` on `fichero/` and `fichero-server/`
  (the `--since` shape of #6318), so it runs in the guards rung of every batch under the 60 s budget; the whole-tree
  question stays with `check_folder_organization.py`. A deleted or modified-in-place file is not judged (the tree's debt is
  the nightly guard's). Built (#1944): the guard `check_file_placement` with a `--self-test`
  that stages a synthetic range holding one right and one wrong file per rule; a pytest under
  `fichero-server/tests/unit/scripts/` that runs it over a temp repo.
  Built (#6607): the Python and repo-root rules, wired on every diff (`since_guards` prefix ""); a new test also passes in a
  `tests/unit/` folder the merge-base already had. The Swift rules are built too: a new `.swift` under `fichero/fichero/` sits
  in a layer folder, a new View type under `Views/<Feature>/` or `App/Menus/`, the name passes the file-is-type, shape-word and
  `IOS`/`MacOS` rules, and a new test under `fichero/Tests/Unit/` is `*Tests.swift` in the mirror of an existing app folder.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py; `check_file_placement --self-test`.
- `code-org.ratchet.per-batch` [OK] — Every `scripts/check_*.py` not in `harness.toml` `guard_skip` runs on each batch in
  the builder's guards rung, under 60 s each, from the pinned copy; the ready check runs `lint.py` per touched file;
  `since_guards` runs `check_swiftlint_warning_ratchet.py --since <base>` when the diff touches `fichero/`. Test:
  `fichero-builder/tests/test_build_check.py`.
- `code-org.ratchet.nightly` [OK] — The whole-tree and build-needing guards run in the nightly gate (`guard_skip`, reasons in
  `pipeline/projects/fichero.toml` `[ladder.skip]`): `check_swiftlint_warning_ratchet` over the whole app,
  `check_coverage_ratchet`, `check_release_size_ratchet`, `check_hang_ratchet`, `check_test_plans_runnable`. Test:
  fichero-builder/tests/test_verify_all.py.
- `code-org.ratchet.swift-compiler-warnings` [GAP] — The build rung's `xcodebuild` log from a CLEAN build (incremental
  builds report only the files they recompiled) is counted for `warning:` lines, deduplicated by file, line and text, in
  two buckets: hand-written (`fichero/fichero`, `fichero/Tests`, the client package's own `Sources/`) and generated (the
  swift-openapi-generator plugin output under `BuildToolPluginIntermediates`, `*.generated.swift`), each against a committed
  baseline (`swift_compiler_warning_baseline.json` beside the swiftlint one in `scripts/`, ruled by the owner 2026-11-14)
  that never rises; a lower count
  prints the number to lower it to, `--update-baseline` is a decision in its own commit. Per batch because the build already
  runs; nightly on the Release configuration too. Checked 2026-11-14: nothing counts warnings today (`check_tool.py`
  `build` keeps `error:` lines) (#4446; issue to file). Test (to write): guard `check_swift_compiler_warning_ratchet
  --log <path>` with a `--self-test` over a synthetic log holding both buckets, wired as a build-rung post-step.
- `code-org.ratchet.generated-warnings-fixed-at-source` [GAP] — A warning in generated code is never fixed by editing the
  generated file (`AGENTS.md` rule 3). It is fixed where it comes from, in this order: the generator config
  (`fichero/fichero-api-client/Sources/FicheroAPIClient/openapi-generator-config.yaml`), the generator or runtime package
  version (`Package.swift` range and `Package.resolved` pin), the target's Swift settings (upcoming features, import
  access levels), the OpenAPI schema the engine emits. Last resort: a baseline entry in the generated bucket naming the
  upstream issue and the reason, dropped when upstream ships. Worked example (owner's build, 2026-11-14): 3× "public
  import of 'Foundation' was not used in public declarations" and 1× the same for `OpenAPIRuntime` in the generated
  `Types.swift`. Cause: swift-openapi-generator 1.13.0 (its PR #883) puts `public import` of `OpenAPIRuntime` and of
  `Foundation.URL/.Data/.Date` at the head of every generated file, and since 1.13 the output is split into nine files, so
  `Types.swift` (the `APIProtocol` only) uses none of them in a public declaration; upstream issue #968, a duplicate of
  #946, fix pending in PR #947 (Swift 6.4 warning suppression). Not fixable from the config (`accessModifier: public` is
  what the app needs), not from a target setting (SE-0443 has no per-group suppression), not from the schema (the schemas
  file uses `Date` 412 times; the warning is per file). The fix that applies is the **package version**: the repo pins
  1.10.3 (`Package.resolved`), which is warning-free, but `Package.swift` says `from: "1.6.0"`, so the owner's Xcode
  resolved 1.13.1 and built the warnings the builder never sees. Cap the range at `"1.6.0"..<"1.13.0"` until #947 ships,
  so every machine resolves the same generator (#4446; issue to file). Test (to write): `check_swift_compiler_warning_ratchet`
  refuses a generated-bucket baseline entry with no upstream reference; a `Package.swift` range test in
  `fichero/fichero-api-client/Tests/`.
- `code-org.ratchet.python-type-warnings` [GAP] — `pyright` in basic mode over the four packages, errors and warnings
  counted against a committed baseline (`pyright_baseline.json` in `scripts/`), never rising; nightly first (minutes over 373 modules), per batch with
  `--since` on touched files once the whole-tree count is stable. ruff needs no ratchet: its set is error-only and at
  zero. Checked 2026-11-14: no pyright or mypy in the repo (#4446; issue to file). Test (to write): guard
  `check_pyright_ratchet` with `--self-test`.

### F. Enforcement map

| Rule | Guard today | Status |
|---|---|---|
| placement of every added or renamed file, per batch | `check_file_placement --since` (Python and root) | [PARTIAL] the Swift rules are not built |
| root allowlist | `check_file_placement.py` | [OK] |
| Swift feature folders, 18-file cap | `check_folder_organization.py` | [OK] with 8 known offenders |
| Models/Services by feature | `check_folder_organization.py` allowlist | [GAP] until the two entries leave |
| Swift test mirror | — | [GAP] in `check_folder_organization` |
| Python package root, test mirror, shims, test names | — | [OK] `check_engine_package_layout` |
| one type per file, View suffix, platform suffix | `check_swift_one_type_per_file.py` (`fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py`) | [OK] built; `KNOWN_VIOLATIONS` ratchets the baseline |
| dead Swift files | `check_dead_files.py` | [OK]; periphery nightly [GAP] |
| dead Python | — | [GAP] `check_vulture_ratchet` |
| commented-out code | `check_comment_hygiene.py`, `check_python_comment_hygiene.py` | [OK] |
| Swift sizes | SwiftLint, `check_shell_chrome.py`, `lint.py` | [OK] |
| Python sizes | — | [PARTIAL] `check_python_file_size_ratchet` (built, #7541) |
| SwiftLint warnings | `check_swiftlint_warning_ratchet.py` | [OK] per batch `--since`, nightly whole tree |
| Swift compiler warnings, two buckets | — | [GAP] `check_swift_compiler_warning_ratchet` |
| generated warnings fixed at source | — | [GAP] same guard + the generator range cap |
| Python type warnings | — | [GAP] `check_pyright_ratchet` |

### G. Duplicate and dead code (review of 2026-11-30)

A review of both trees at `5e0333fe8e`, asked for by the owner on 2026-11-30: `reviews/2026-11-30-duplicate-and-dead-code.md`
has the evidence, the ranked table, the owner's questions and the removal batches. Measured there: 58 dead Swift files
(32 with no reference, 26 reached only by tests; `check_dead_files.py` knows 8 of them); 301 Swift declarations with no
reference and 280 named only in tests; 7 dead engine modules and 7 built but never wired in; 97 Python symbols with no
reference and 191 named only in tests; 260 operations that no hand-written code calls; 30 parallel systems. Two lines
above are measured again: `code-org.dead.no-unused-python` says one module has no reference anywhere, and the count
is 7; `code-org.folders.python-no-shim-modules` is tagged [OK], and seven modules have that shape today (six under
`workflows/` since 2026-11-01, and `citations/renderer.py`), because `check_file_placement` judges only the files a
batch adds. Neither line's text or tag is changed here; the lines below carry what is owed.

- `code-org.dead.swift-declarations-counted` [GAP] — Dead Swift code is counted by declaration (function, property,
  type), not only by file: a declaration with no reference in the app or its tests is reported with its file, line and
  extent, against a committed baseline that never rises. Today 301 declarations (3,177 lines) outside the dead files
  have no reference, and the file guard judges a file by its primary type only. `periphery` gives the number once it
  runs nightly (`code-org.dead.no-unused-files-swift`); until then a reference-count scan does, with the false
  positives the review measured (2 of 45, both system protocol witnesses) in its allowlist. Not built (#1945; issue
  to file). Test (to write): guard `check_swift_dead_declarations_ratchet` with a `--self-test` planting one unused
  function and one protocol witness.
- `code-org.dead.tests-only-counted-in-both-trees` [GAP] — Code that only a test reaches is counted in both trees, by
  symbol. `vulture` runs over source and tests together and cannot see it: of the 191 Python symbols named only in
  tests, it flags 11. The count (Python 191 symbols; Swift 280 declarations and 26 files) is a committed baseline that
  never rises; a test seam kept on purpose carries a waiver naming its reason (`code-org.dead.waiver`). Not built
  (#1945; issue to file). Test (to write): a pytest for the guard `review_dead_code` (a temp tree with one function
  only a test calls is reported as "tests only", and one with a waiver is not).
- `code-org.dead.route-names-its-caller` [GAP] — Every operation of the contract is called by the app, by hand-written
  CLI or MCP code, or carries a reason in the endpoint-coverage known-gaps file; an operation reached only through a
  generated command or tool is counted apart, against a baseline that never rises. Today 260 operations are of that
  kind, in 13 route modules where no route has a hand-written caller. Waits for the owner's answer to question 1 of
  the review (whether a generated command counts as a caller); until then the count is reported and gates nothing.
  Not built (#7174; issue to file). Test (to write): scripts/check_endpoint_coverage_matrix.py gains the
  "generated surface only" count with its own baseline, and its `--self-test` a route with no hand-written caller.
- `code-org.dup.flag-has-a-reader-and-an-end` [GAP] — A feature flag has a reader outside the flag store and its
  tests, and a flag kept as a way back names the issue that removes it. Today 15 accessors in
  `FeatureManager+Accessors.swift` have no reader, 6 more are read only by tests, and the two canvas renderer flags
  default on with no control that changes them; in the engine `FICHERO_STREAM_ELEMENTWISE` is set only by tests and
  `FICHERO_EMBEDDINGS_INT8` by nothing. Not built (#7174; issue to file). Test (to write): guard
  `check_feature_flags_have_readers` over `features.yaml`, with a `--self-test` planting a flag nobody reads.
- `code-org.dup.no-second-copy-of-a-function` [GAP] — A function body of 8 or more lines exists once: exact copies
  across files (comments and whitespace removed) are counted per tree against a baseline that never rises. Today 65
  clusters in the app (137 members, 911 lines; 30 of 30 sampled are real copies) and 23 in the engine (58 functions,
  378 lines; 11 of 12). The looser shape match (names blanked) is a report for the monthly review, never a gate: 8 of
  30 and 11 of 20 sampled were real. Not built (#7174; issue to file). Test (to write): guard
  `check_duplicate_functions_ratchet` with a `--self-test` planting two identical functions in two files.
  Built: `check_duplicate_functions_ratchet` counts same-name copies of 8 or more lines per tree (20 in the engine, 36 in the app on 2026-12-18) with a `--self-test` and a pytest (#7531); the shape match and the name-blind report are not built.
- `code-org.review.monthly-numbers` [GAP] — The duplicate and dead code review is rerun each month from one command
  that prints its numbers table (dead files, dead declarations, tests-only symbols, operations with no hand-written
  caller, duplicate clusters) for the commit it read, so one month is compared with the last. Today the scans were
  one-off scripts outside the repository. Not built (#7174; issue to file). Test (to write): a pytest for the guard
  `review_dead_code` (`review_dead_code --numbers` over a temp tree with one planted case of each kind prints a count
  of one for each).

### H. The Swift core module (owner's ruling, 2026-12-06)

The app is one module. Its models and services name types that view files declare, so no rule can be compiled or tested
apart from the whole app, and every Swift unit test is hosted by the app: the `FicheroTests` target sets `TEST_HOST` and
`BUNDLE_LOADER` to the built `Fichero.app`, so a test run needs a logged-in screen session on a runner Mac. That is the
builder's narrowest point: a merge train waits, or is cancelled, when no runner with a screen is free. The owner ruled
that moving the shared types out of view code into a Swift package is foundational work, in tier 1.

Measured 2026-12-06 at `0e202ecd25` (a text scan of names and imports; the compiler is the judge of each move):

| What | Count |
|---|---|
| Swift files in the app target | 1,898 (Views 1,150; Models 409; Services 257; App 75; Intents 5; root 2) |
| Unit test files and test declarations (`@Test` and `func test`) under `fichero/Tests/Unit` | 1,336 files, about 9,300 declarations, 1,285 files with `@testable import Fichero`; all hosted by the app |
| Tests that run today with no app host | 132, in `fichero/fichero-api-client/Tests` (20 files); no check rung runs them (only `scripts/gate` does) |
| `Models/` files that name a type declared under `Views/` | 41 of 409 (50 types); 8 more name a type declared under `App/` |
| `Services/` files that name a type declared under `Views/` | 17 of 257 (24 types); 14 more name a type declared under `App/` |
| Most-named view-declared types | `ActivityDetails` (4 files), `RecipeFolderSteps` (3), `WorkflowStatus` (4 across both layers), `DocumentProgress`, `SidebarDestination`, `RecipeRunFolders`, `RecipeRunPagesAtOnce`, `ActivityWindowSelectionState`, `WorkflowBarPolicy` (2 each) |
| Files that name the most | `Services/LooveCoverageService.swift` (6 types), `Models/ActivityStore.swift` and `Models/ActivityStore+RunTrees.swift` (5 each), `Models/WindowState.swift` (3) |
| `Models/` and `Services/` files that import a UI framework | 38 and 16 (SwiftUI in about 42 of the 54) |
| `Models/` and `Services/` files with no UI import, no view or app type named, and nothing reached that has one | 306 of 666 (Models 164, Services 142; 34,717 lines); 147 of them name no other app file at all |
| What holds the other 360 back | 117 offend directly (a UI import, or a view or app type named: Models 74, Services 43); 243 are held only by what they reach, so each type that leaves a view file frees several files |
| What the 306 import | `Foundation` 298, `FicheroAPIClient` 129, `OSLog` 71, `Observation` 66, `OpenAPIRuntime` 37, `CryptoKit` 7, `CoreGraphics` 6, `Combine` 5, and `Darwin`, `os`, `Security`, `UniformTypeIdentifiers`, `Network`, `simd`, `SystemConfiguration`, `QuartzCore`, `AVFoundation` under five each |
| `public` declarations in `Models/` and `Services/` today | 45 |
| The app target's Swift settings | language mode 6, no default actor isolation set, no upcoming feature set |
| The `FicheroTests` target's Swift settings | language mode 5, `SWIFT_DEFAULT_ACTOR_ISOLATION = MainActor` |
| The `FicheroIOSTests` target's Swift settings | language mode 5, approachable concurrency, `MemberImportVisibility` |
| The client package | `fichero/fichero-api-client`, tools version 5.9, macOS 26 and iOS 27, one library `FicheroAPIClient`, the OpenAPI generator as a build plugin, seven remote packages (the generator, runtime, URLSession and AsyncHTTPClient transports, `swift-http-types`, `async-http-client`, `swift-nio`); the project names it as its one local package (`XCLocalSwiftPackageReference`, `relativePath = "fichero-api-client"`) beside Sparkle |

An earlier trial is the evidence for the cost of each try: branch `wip/host-less-logic-tests` (`1b0ffbb3f3`,
the host-less logic folder) built the same 306 files in place through a symlink, as a second module named like the app,
with 207 test files (about 1,249 tests, 16 in 100 of the tests it counted). It reached 1,900 of 1,934 compile steps
and stopped on two kinds of miss: a member declared in a file left out (`DroppedURLs.swift`), and a member whose
module the file did not import (`OpenAPIRuntime` in `EntityTableRow.swift`), which is `MemberImportVisibility`, a
feature that trial turned on and the app target does not. Each build cycle took about ten minutes and 4 GB of disk; the
first resolve fetches the swift-nio and OpenAPI generator trees, about 2 GB. That trial is a measuring tool: it compiles
the files where they lie, so the app can still grow a view type into any of them. The end state is a real package the
files live in.

What the module is, and is not. It holds what `Models/` and `Services/` hold today and no more: the types the engine's
answers are mapped into, the observable stores, the generated client's glue, and the small rules of the app's own state
(a selection, a geometry, a retry policy). It is not a second home for engine logic: sorting, filtering, counting,
paging, ranking and decisions over engine data are the engine's (`AGENTS.md`, the architecture rules; `harness/observable-data-layer.md`),
and a rule that is in the app only because nobody moved it to the engine is not promoted by being moved to the package.
A move is a move: no behaviour changes in the batch that moves a file.

- `code-org.core.package` [PARTIAL] — One local Swift package, `fichero/fichero-core` (module `FicheroCore`), beside
  `fichero/fichero-api-client` and named the same way, but with tools version 6.2, which `defaultIsolation` and `swiftLanguageMode` need: `Sources/FicheroCore/<Feature>/` by feature as
  `code-org.folders.swift-models-services-by-feature` names them, `Tests/FicheroCoreTests/<Feature>/` as their mirror
  (`code-org.folders.swift-test-mirror`). It depends on `FicheroAPIClient` by path and on nothing else; its
  `Package.resolved` is committed and holds the client package's pins, so no machine resolves a second version of
  swift-nio or the generator. The project names it as its second local package and the `Fichero` target links it, on
  macOS and iOS. Nothing is declared twice: a file is in the package or in the target (#1944; issue to file under this
  milestone). Test (to write): the suite `PackageShapeTests` in the package's test target (the package builds
  and its one product is `FicheroCore`); guard `check_swift_core_boundary` rule 1 (the pins the three files share are equal: both packages' `Package.resolved` and the workspace's
  `fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved`; Step 0.1 first brings the client's file to the workspace's; no file name is in both trees), with a `--self-test`.
  Built: the package, its project wiring and `PackageShapeTests` exist; `check_swift_core_boundary` rule 1 counts the pins that differ across the three `Package.resolved` files against `PIN_BASELINE` 21, which never rises (Step 0.1 of the pins brings it to 0), with a `--self-test` planting a differing pin (#7513).
- `code-org.core.settings-match-the-target` [PARTIAL] — The package compiles its sources as the `Fichero` target compiles
  them, and its tests as `FicheroTests` compiles them, so a file means the same thing on both sides of a move: sources
  in Swift language mode 6 with no default actor isolation and no upcoming feature the target does not set; tests in
  language mode 5 with `MainActor` default isolation (Swift Testing runs a suite off the main actor otherwise, and a
  synchronous call into main-actor code traps at run time, not at compile time). A function is off the main actor only
  when it is marked so; a comment is not a marking. When the target adopts a feature (`MemberImportVisibility`,
  approachable concurrency), the package adopts it in the same commit (#1944; issue to file). Test (built):
  `check_swift_core_boundary` rule 2 reads `Package.swift` and `project.pbxproj` and fails on a language mode, a
  default isolation or an upcoming feature that differs, with a `--self-test` planting each.
  Built: `check_swift_core_boundary` rule 2 reads `Package.swift` and `project.pbxproj` and fails on a language mode, default isolation or upcoming feature that differs between the sources and `Fichero`, or the tests and `FicheroTests`, with a `--self-test` planting each (#7513).
- `code-org.core.no-ui-imports` [PARTIAL] — No file of the package imports a UI framework, in sources or in tests:
  `SwiftUI`, `AppKit`, `UIKit`, `WebKit`, `PDFKit`, `MapKit`, `QuickLook`, `QuickLookUI`, `Charts`, `AVKit`, `SceneKit`,
  `RealityKit`, `Sparkle`, `AppIntents`. The allowed set is a closed list in the guard, today's measured imports:
  `Foundation`, `Observation`, `OSLog`, `os`, `CoreGraphics`, `Combine`, `CryptoKit`, `Security`, `Network`,
  `UniformTypeIdentifiers`, `SystemConfiguration`, `Darwin`, `simd`, `FicheroAPIClient`, `OpenAPIRuntime`, `HTTPTypes`;
  a new one is added to the list in its own commit with its reason. An `@Observable` store needs `Observation`, never
  `SwiftUI` (#1944; issue to file). Test (built): `check_swift_core_boundary` rule 3, per batch, with a
  `--self-test` planting `import SwiftUI` and an import outside the list.
  Built: rule 3 of `check_swift_core_boundary`, with its `--self-test`.
- `code-org.core.tests-run-hostless` [PARTIAL] — The package's tests run with `swift test --package-path fichero/fichero-core`:
  no app host, no screen session, no signing, over plain ssh. A test moves with the code it tests, in the same batch,
  and exists once: it leaves `fichero/Tests/Unit` when it enters `Tests/FicheroCoreTests`, with `@testable import
  FicheroCore` as its only change. A test stays hosted when it names a type still in the target, reads the app's source
  text (`AppSource`), or starts an engine (`EngineHarness`); it moves when those are gone (#1944; issue to file). Test
  (to write): the Builder pytest `test_swift_core_rung` (the rung's command has no `xcodebuild`, no `-destination`
  and no `TEST_HOST`); `check_swift_core_boundary` rule 4 (no test file name is in both test trees).
  Built: rule 4 (no test file name in both trees) is built; the rung is `code-org.core.rung`.
- `code-org.core.rung` [PARTIAL] — The builder's check has a rung that runs `swift test` on both Swift packages
  (`fichero/fichero-api-client`, whose 132 tests no rung runs today, and `fichero/fichero-core`), on any runner Mac,
  with or without a screen session, for every step whose diff touches a package or a file a package compiles, never
  only once per train. It uses the pins of the committed `Package.resolved` (no resolve on a runner), one kept build
  folder per runner outside the checked tree (the first resolve is about 2 GB and a cold build about ten minutes, so a
  fresh folder per run is refused), and its own time budget. A red is a red of the step; "no runner with a screen" is
  never a reason this rung did not run. The hosted rung (`run.swift-tests`, `harness/building-fichero-locally.md`) keeps
  the tests still in `fichero/Tests` and shrinks as they move (#1944; issue to file under the Builder milestone for
  the rung). Test (to write): the Builder pytest `test_swift_core_rung` (the rung is chosen for a diff under either
  package and not for a diff under `Views/`; it is routed to a runner that reports no screen session; a missing kept
  folder is built once and kept).
  Built: `check_tool.swift_core` and the `swift-core` entry of `RUNG_ORDER` in `train.py` run `swift test` of the packages a diff touches, host-less, and journal a `swift-core-time` row per run.
- `code-org.core.train-skips-hosted` [PARTIAL] — The one rule for a change that lies wholly under the two packages (it
  replaces the earlier text here and the "no app build" text of `local.pace.core-package-first`, which now point here).
  A *package-only* change is a Swift diff wholly under `fichero/fichero-core` and `fichero/fichero-api-client` that
  changes no `public` declaration and renames no file out of the target. Judged by `swift test` of the packages it
  touches, on the candidate: no app build, no build lock, no hosted run (the full hosted run stays on every other train
  and nightly, so a package change that breaks a hosted test's behaviour surfaces by the next nightly at the latest;
  manager's ruling 2026-12-06, on the owner's goal of the same safety with less compute) (#1944). A change that alters
  a `public` declaration, a migration commit (a file renamed into `Sources/`) and a train that mixes package and app
  files each add the app's compile-only `build-for-testing` of `FicheroTests` under the build slot, and a mixed train
  keeps the hosted run. The package's `swift test` on the train candidate must be green before any hosted run is
  dropped; a package-only train with no `swift-core` result is red, never skipped. Test (to write): the Builder
  pytest for the routing decision table (package-only: `swift test`, no build, no lock, no hosted run; public-interface
  change, migration commit and mixed train: compile-only `build-for-testing`; mixed: hosted run kept; no runner
  result: red).
- `code-org.core.one-import-line` [PARTIAL] — A move edits the moved files and nothing that calls them. The target sees
  the package through one line, `@_exported import FicheroCore`, in one file (`CoreModule`, under `App/`), and
  `FicheroTests` the same way (it imports the module and does not link the product; its symbols come from the host app,
  so no type exists twice at run time), so no caller gains an import and a move never touches a file another lane has open.
  The moved declarations become `public` by the move tool, not by hand: the script `move_to_core <file>...` (in `scripts/`) does the
  `git mv` to the feature folder, marks `public` each declaration another file names, hosted test files under `fichero/Tests` included
  (`@testable import Fichero` does not reach the package's internals), writes the memberwise
  initialiser a `public` struct loses, moves the same-name tests, and prints what it could not decide. The attribute is
  underscored and is used on purpose, in that one place; if a toolchain drops it, the fallback is an import per
  calling file, written by the same tool (#1944; issue to file). Test (to write):
  the pytest `test_move_to_core` (the engine's `tests/unit/scripts/`) (a temp tree: one struct with two stored properties and one
  caller; after the tool the caller is unchanged and the struct has a `public` initialiser); `check_swift_core_boundary`
  rule 5 (exactly one `@_exported import FicheroCore` in the target).
  Built: `App/CoreModule.swift` holds the one `@_exported import FicheroCore`, and `check_swift_core_boundary` rule 5 fails unless exactly one file of the app has it, with a `--self-test` planting two and none (#7513); the move tool is `scripts/move_to_core.py`.
- `code-org.core.move-is-only-a-move` [PARTIAL] — The batch that moves a file into the package changes nothing in it
  but its path, its access words and its imports, and adds no logic to the package. A file with `#if FICHERO_APP_STORE`,
  or any compile condition the package does not define, does not move (`check_swift_core_boundary` rule 7 fails on one under
  `Sources/`): a rule that sorts, filters, counts,
  pages or ranks engine data is not moved, it is filed against the engine. The package is where the app's
  thin layer lives, not a place for work the engine owes (#1944; issue to file). Test (to write):
  `check_swift_core_boundary --since <base>` rule 6: for each file renamed into `fichero/fichero-core/Sources`, the
  diff of its body with access words and import lines removed is empty, with a `--self-test` planting a moved file
  with one changed line.
  Built: rules 6 and 7 of `check_swift_core_boundary`, with their `--self-test`.
- `code-org.core.closed-once-moved` [GAP] — New logic does not land in the target where the package is its home.
  Per batch, an added Swift file under `fichero/fichero/Models/` or `fichero/fichero/Services/` that imports no UI
  framework and names no type of the target is red, with the package folder it belongs in; and once a feature folder
  exists under `Sources/FicheroCore/`, an added file for that feature under `Models/` or `Services/` is red whatever it
  imports unless it is the UI half of a split (`Type+SwiftUI.swift` shape, `code-org.core.models-services-import-no-ui`).
  The two ratchets of `Models` and `Services` (355 and 220 loose files) fall with each move and never rise (#1944;
  issue to file). Test (to write): the placement guard's own pytest gains the two cases;
  `check_file_placement --self-test`.
  Built: `check_file_placement --since` judges both cases (a new `Models/` or `Services/` file that imports no UI framework and names no Views/App type; a new file for a feature that has a folder in the package, unless it is `Type+SwiftUI.swift`), with the self-test and pytest cases (#7514); the two ratchets of 355 and 220 files are held by the folder guard.
- `code-org.core.no-upward-names` [GAP] — A file under `Models/` or `Services/` names no type declared under `Views/`
  or `App/`. Today 58 files name 74 view-declared types and 22 name an app-declared one (`LaunchProfile` is one); most
  of those types are not views at all (`ActivityDetails`, `WorkflowStatus`, `SidebarDestination`, `WorkflowBarPolicy`),
  they are shared types written beside the first view that used them, so the fix is to move the declaration to its
  feature folder under `Models/`, or straight into the package, never to copy it. The count is a committed baseline
  that never rises (#1944; issue to file). Test (built): guard `check_swift_layer_direction`, baselined on today's
  80 files, with a `--self-test` planting a model that names a view-declared type; `--list` prints each type with the
  files that name it, most-named first.
- `code-org.core.models-services-import-no-ui` [GAP] — A file under `Models/` or `Services/` imports no UI framework.
  Today 54 do (38 and 16). Where a type needs one for a small part (a `Color`, an `NSImage`, a `Binding`), that part
  goes into an extension file beside the views that use it (`Views/<Feature>/Type+SwiftUI.swift`) and the type itself
  is free to move. The count is a committed baseline that never rises (#1944; issue to file). Test (built):
  `check_swift_layer_direction` rule 2, baselined at 54, with a `--self-test`.
- `code-org.core.guards-scan-the-package` [GAP] — Every Swift guard that reads `fichero/fichero` reads
  `fichero/fichero-core` too, so a moved file keeps its rules: `check_folder_organization` (the 18-file cap and the
  test mirror, inside the package), `check_dead_files`, `check_swift_one_type_per_file`, `check_file_placement`,
  `check_comment_hygiene`, SwiftLint with the one root config, the per-file lint ratchet, and the guard inputs in
  `harness.toml` (`[check.guard_inputs]`), which name the package so a diff there runs them (#1944; issue to file).
  Test (to write): the pytest `test_swift_guards_scan_the_core_package` (the engine's `tests/unit/scripts/`) (each guard, given a
  temp tree with one offending file under the package, reports it).
- `code-org.core.hostless-share` [GAP] — One number says how far this has gone: the share of Swift unit test
  declarations that run with no app host (both packages' tests over all unit tests), printed with the two counts by
  `check_swift_hostless_share` and held in a committed baseline that never falls; a batch that moves a test back into
  the hosted target, or adds hosted tests for code that is in the package, is red. Today 132 of about 9,430 (1.4 in
  100). The name scan says 16 in 100 can move with no other change (Stages 0 and 4), and each type that leaves a view
  file (Stage 5) frees more. The builder's status shows the number beside the Swift rung's wait (#1944; issue to
  file). Test (built): guard `check_swift_hostless_share` with a `--self-test` (a temp tree with three hosted tests
  and one package test prints 25 in 100; a baseline of 30 fails).
- `code-org.core.cluster-first-leaves` [PARTIAL] — The first cluster proves the path end to end and is chosen to be
  boring: thirteen files that name no other app file, each with a same-name test file, eleven of which need no app
  helper (`CanvasArrangementBounds` needs the app's `CanvasZoomRange` and `ReadySections` needs `RecipeSetupStore`), about
  166 tests: `SelectionGrammar`, `PaneList`, `SidebarColumnState`, `SegmentSelection`, `SegmentSelectionGestures`,
  `RegionEditTarget`, `CanvasArrangementBounds`, `BoxResize`, `CandidateFit`, `ReadySections`, `AccessError`,
  `EngineRestartPolicy` and `StaleEngineSweep`. The app builds, the hosted tests are green without them, and `swift test`
  is green with them (#1944).
  Built: the thirteen sources are under `fichero/fichero-core/Sources/FicheroCore/` and eleven of their suites under
  `fichero/fichero-core/Tests/FicheroCoreTests/` (`fichero/fichero-core/Tests/FicheroCoreTests/SelectionGrammarTests.swift` first); the two suites that stay hosted are `fichero/Tests/Unit/general/Models/CanvasArrangementBoundsTests.swift` and `fichero/Tests/Unit/general/Models/ReadySectionsTests.swift` (they go back to the package when their app-only types move in, #8548); the hosted consumer of a moved type, `fichero/Tests/Unit/general/Models/SegmentEditCommandTests.swift`, still runs against it through the app's one import; `CoreTestTags.swift` holds the
  tag the hosted tree's `TestTags.swift` also declares, under a name no test file shares (#8260).
- `code-org.core.cluster-engine-client` [GAP] — The client glue and the small shared rules every other cluster
  names: `Services/APIClient*.swift`, `EngineConfig`, `ChangeStreamTransport`, `LibraryChangeStream`,
  `Models/ObservableDomainStore.swift`, the `*ServiceTypes.swift` wire bundles with no view type in them,
  `Services/StorageResource/`, `ErrorService`, `PersonFacingError`, `Models/ErrorModel.swift`, `InFlightCoalescer`,
  `ImageFetchGate`, `CoalescingSaveRunner`, `AnyCodable`, and the engine-lifetime policies (`EmbeddedEngineVersionCheck`,
  `TerminationDeadlinePolicy`, `UDSSocketProbe`, `SandboxEnvironment`); about 35 files, 19 same-name test files.
  The scan says the first try stops on three pairing files it names; they ride with this cluster (#1944; issue to
  file). Test (to write): the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/
  (`InFlightCoalescerTests.swift`, `PersonFacingErrorTests.swift`).
- `code-org.core.cluster-segments` [GAP] — The segment types and geometry: `Models/Segment*.swift`,
  `Models/Segments/`, `Models/ReadingOrder/`, `Models/Selection/`, `ReadFlag`, `FlaggedLines`, `BoundingBoxGeometry`,
  `PDFRegionGeometry`, `PreviewImageGeometry`, `PreviewMarqueeSelection`, `PageRegionSummary`, `CutMarks`,
  `Services/SegmentPictureService.swift`; about 32 files, 15 same-name test files. Tier 1's source-model lane edits
  these names most, so this cluster moves in the hour after that lane lands a step, never while it has one open
  (#1944; issue to file). Test (to write): the moved test files under
  fichero/fichero-core/Tests/FicheroCoreTests/Segments/ (`SegmentOtherReadingsTests.swift`, `CutMarksTests.swift`).
- `code-org.core.cluster-pairing` [GAP] — Pairing, sign-in and connectivity: `Services/Pairing*.swift`,
  `Services/Connectivity/`, `Services/Auth/`, `RemoteAccessConfig`, `SharingStateTypes`, `HostKeyProbe`,
  `DeviceTokenRenewal`, `LocalNetworkPolicy`, `Firewall*`, `GuestLibrary*`, `Models/IdentityStore.swift`,
  `PairedHostEndpoints`, `MultiuserMigration`, `BackendHost`; about 47 files, 19 same-name test files, 138 tests
  (#1944; issue to file). Test (to write): the moved test files under
  fichero/fichero-core/Tests/FicheroCoreTests/Pairing/ (`HostChoicesTests.swift`, `FirewallCheckTests.swift`).
- `code-org.core.cluster-actions` [GAP] — Actions, automation, chains and chat: `Services/Action*.swift`,
  `Models/Action*.swift`, `Services/Automation*.swift`, `Services/Chain*.swift`, `Models/Chain*.swift`,
  `Services/Batch*.swift`, `Models/BatchStore.swift`, the workflow wire types with no view type in them,
  `ChatService*`, `ConversationService`, `IntegrationsService*`, `ModelService*`, `SavedSearchService*`; about 44
  files, 13 same-name test files (#1944; issue to file). Test (to write): the moved test files under
  fichero/fichero-core/Tests/FicheroCoreTests/Actions/ (`ChainLoadRetryTests.swift`).
- `code-org.core.cluster-activity` [GAP] — Activity and runs, the part with no view type in it today:
  `Services/Activity*.swift`, `Services/Activity/`, `Models/Activity/`, `ActivityErrorLedger`, `ActivityLogFilter`,
  `ActivityOneBar`, `Run`, `RunHistoryStore`, `RunFailurePrompt`, `Trace`, `Event`, `ToolCall`, the cloud cap and
  refusal types; about 36 files, 16 same-name test files, 97 tests. `ActivityStore` itself waits for Step 5.1: it
  names five view-declared types. Tier 2's runner and Activity lanes edit these names, so the rule of the segments
  cluster holds here too (#1944; issue to file). Test (to write): the moved test files under
  fichero/fichero-core/Tests/FicheroCoreTests/Activity/ (`FailureAlertPromptTests.swift`).
- `code-org.core.cluster-knowledge` [GAP] — Entities, statements and annotations: `Services/EntityService*.swift`,
  `Models/EntityStore*.swift`, `ClaimStore`, `ClaimPatchFields`, `Services/AnnotationService*.swift`,
  `InterpretationStore`, `ReferenceStore`, `KGCurationService`, `KGQueryStore`, `KGFocusState`, `TopicStore`, the
  `Inspector*` fact types; about 42 files, 17 same-name test files (#1944; issue to file). Test (to write): the moved
  test files under fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/ (`TopicStoreTests.swift`,
  `InspectorStatementsTests.swift`).
- `code-org.core.cluster-stores-and-rules` [GAP] — The rest of the 306: the small stores and rules that belong to no
  cluster above (`BackupStore`, `SyncFolderStore`, `HtrUnitedStore`, `TrashStore`, `WorkspaceStore`,
  `CanvasItemStore*`, `CanvasLayoutStore*`, `TrainedModelsStore*`, `Models/Training/`, `Models/Navigation/`,
  `ConfidenceBand`, `ModelFinderTiers`, `RouteWords`…); about 57 files after the first cluster, moved in two batches
  by folder. When this lands, every file the scan called free is in the package (#1944; issue to file). Test (to
  write): the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/ (`BackupStoreTests.swift`,
  `ModelFinderTiersTests.swift`); `check_swift_hostless_share` baseline raised to the measured share.
- `code-org.core.second-wave` [GAP] — After Stage 5 has taken the shared types out of view files and the UI imports
  out of `Models/` and `Services/`, the scan is run again and what it now calls free moves, one feature folder per
  batch, the stores first (`ActivityStore`, `WorkflowStore`, `WindowState`, `SidebarItem`, `SearchResult`). What is
  left in `Models/` and `Services/` after that is there for a reason the guard can name (it needs a UI framework), and
  `code-org.folders.swift-models-services-by-feature` files it by feature (#1944; issue to file). Test (to write):
  `check_swift_layer_direction --list` prints no file the scan calls free; `check_swift_hostless_share` baseline
  raised again.

### I. The engine client: a design review (proposal, AWAITING OWNER, 2026-12-10)

> **Status: AWAITING OWNER.** A review asked for on 2026-12-10: is there now a better way for the app to reach Fichero
> Server than the generated client chosen a year ago. Nothing in this section is a behaviour yet and no acceptance line
> of sections A to H changes. The bar is today's design, which works. The five questions at the end each carry a
> recommended answer.

**Today.** The engine writes `openapi.json` (committed in `fichero/fichero-api-client/Sources/FicheroAPIClient/`, 3.76 MB).
Apple's swift-openapi-generator runs as a build plugin (range `1.6.0..<1.13.0`, pinned 1.10.3) and writes `Types.swift`
and `Client.swift` into the build folder; neither is committed. Two transports: URLSession for https and
async-http-client on NIO for the Unix socket. Eighteen hand-written files in the package (about 174 KB) hold the
transports, the certificate pinning, the middlewares and the error reading. The `check_openapi_*` guards,
`check_generated_wrapper_drift` and `check_contract_identity_current` keep the contract, the client and the app in step.

**Measured 2026-12-10** (the contract at `5522c8e30d`; the generated files as #7309 committed them on the branch
`code-organization-part2`, generator 1.12.2, the same contract version with one operation more):

| What | Count | How counted |
|---|---|---|
| The contract | OpenAPI 3.0.3, 869 paths, 1,033 operations in 94 tags, 1,579 named schemas, 1,600 parameters | `json` over `openapi.json` |
| `Types.swift` | 306,744 lines, 15.6 MB | `wc` |
| `Client.swift` | 96,383 lines, 4.6 MB | `wc` |
| Where the lines of `Types.swift` are | `Operations` 187,804 (61 in 100); `Components` 94,408 (31 in 100, all of it schemas); `APIProtocol` and its extension 24,516 (8 in 100) | top-level declarations |
| Lines per operation | 181 in `Types.swift` (median 185, largest 346) and 93 in `Client.swift`: 274 generated lines for each route | the same scan |
| Lines per schema | mean 63, median 43; the largest are `SearchClaimHit` 1,363, `KnowledgeClaim` 1,348, `Document` 1,165 | the same scan |
| Doc comments | 121,716 of the 403,127 lines (30 in 100) | lines that start `///` |
| The validation answer (`422`) | declared on 896 operations; about 51 lines each in `Types.swift` and 18 in `Client.swift`, about 61,000 lines (15 in 100) | the `UnprocessableContent` blocks |
| Operations the app's code names | 605 of 1,033 (59 in 100), from 183 files (`Services` 106, `Models` 69, `App` 4, `Views` 4); 2 more are named only in tests | generated function names as whole words in `fichero/fichero`, comments removed |
| Operations the store layer reaches by name or by a dialled path | 706; 327 are not reached | `scripts/check_endpoint_coverage_matrix.py` |
| Tags with no caller in the app | 21 of 94, 112 operations | the same scan, by tag |
| Schemas the 605 operations reach | 1,090 of 1,579 | `$ref` closure |
| App files that import the client; that name a generated type; distinct schema types named | 611; 378; 449 | text scan |
| Sites that read the typed `422` case; the `.undocumented` case | 409 in 121 files; 434 | `git grep` |
| Enums | 228 sites, 937 values in all, the largest has 26 values; 25 value sets are written twice or more (55 sites) | `json` |
| Schemas with the same shape as another | 114 in 37 groups (22 `…ListResponse`, 10 deleted and status answers) | shapes compared with titles and descriptions removed |
| Bodies written inline in a route, not named | 59 of about 2,300 (52 answers, 7 requests) | `json` |
| Commits that changed the client's `openapi.json` in 30 days | 124 (115 with a diff: 16,180 lines added, 703 removed) | `git log --since=2026-11-10` |
| Places that pass the plugin trust flag | 29 lines in 17 files (`harness.toml`, `scripts/`, the workflow, the Xcode Cloud script) | `git grep -c skipPackagePluginValidation` |

Not measured: build time. The builder keeps a build log only for a red build (`check_tool.py`), and what it records of
a green one is the whole build's seconds, not the client module's. The runner this review ran on had a load average
over 200 from other lanes: a resolve of the package took 205 s and 536 MB, and the build was stopped unfinished after
22 minutes. That is a measure of the runner, not of the client, and no number is taken from it. The only figures are
upstream's, from the generator's pull request 866 (opened 2026-02, still open): a single generated file of 687,829
lines took 170 s in a forced debug rebuild; in a second comparison there, one file in one module took 5 min 24 s debug
and 12 min release. This client is 403,127 lines, so the order is one to two minutes debug and several minutes release
each time the contract changes, on a quiet machine. That is an estimate from another machine and another contract, and
it is the first thing to replace with a measurement (question 2).

**1. Keep the plugin, commit the output, or something else.** Keep the plugin.

- Committing the output puts 20 MB and 403,127 lines into the tree and rewrites part of them in every one of the 124
  contract commits of a month. The contract identity alone already needs a rule for rebase conflicts
  (`harness.toml`, `generated` and `rebake`); the generated client would be the same conflict, far larger, in every
  lane that adds a route. The compiler reads the same lines either way, so no compile time is saved. The manager
  declined #7309 for these reasons and the numbers agree.
- What committing would save is the generator's own build (OpenAPIKit, Yams, the argument parser) on a cold runner and
  the trust flag. The runners keep their build folder, so the first is paid once per runner. The second is already
  paid: the flag is in every `xcodebuild` command, and the host-less rung (Step 0.1) runs `swift test`, which takes no
  such flag.
- The plugin has one cost that is real: no reviewer sees the generated diff. A contract change is reviewed as
  `openapi.json`, and a type the app uses wrongly is a compile error.

**2. Why 300,000 lines of types, and what would shrink them.** The size is the number of routes, not the shape of the
schemas. Six lines in ten of `Types.swift` are the per-operation `Input` and `Output` types; three in ten are schemas.

- *Schema shape is not the cause.* There is no giant enum (the largest has 26 values). Bodies are named, not inline
  (59 of about 2,300). The duplicated shapes are 114 small schemas, about 5,000 lines if every group became one: worth
  doing in the engine as tidying, not for size.
- *Fewer routes is the first fix and it is already a behaviour.* `code-org.dead.route-names-its-caller` counts 260
  operations no hand-written code calls. Each one deleted in the engine removes 274 generated lines and its schemas for
  every surface, with no filter to keep.
- *A filter to the operations the app calls.* The generator has one (`filter:` with `operations`, `tags`, `paths`,
  `schemas` in `openapi-generator-config.yaml`; it keeps what the chosen operations reach). By operation it keeps 605
  of 1,033 routes and 1,090 of 1,579 schemas: about 250,000 of the 403,000 lines, 38 in 100 fewer (operations and
  schemas counted, the client and the protocol taken in proportion). By tag it drops only the 21 unused tags, 112
  operations, about 11 in 100. The cost is a list of 605 names that must hold every operation the app calls. It would
  be written by `sync_openapi_schema.sh` from the same scan the coverage guard runs, never by hand, and checked by a
  guard; a lane that calls an operation for the first time runs the sync, and a missing name is a compile error, never
  a silent gap. It is one more generated file that parallel lanes touch, one line per operation.
- *The `422` answer.* It is 15 in 100 of the generated lines and the same type on 896 operations. The engine could
  stop declaring it per route and the app read it in one place (`EngineErrorDetail` already decodes that body). That
  edits 409 sites in 121 files, so it comes after the filter, if at all.
- *Several targets by area.* Not with this generator: each target gets its own `Components.Schemas`, so `Document` in
  two targets is two Swift types and every shared schema needs a conversion. One target for types and one for the
  client (which the generator supports through `additionalImports`) saves nothing, since both change with every
  contract change. The generator itself is moving here: from 1.13 the output is nine files, not two (recorded in
  `code-org.ratchet.generated-warnings-fixed-at-source`), which lets the compiler work on them in parallel, and
  upstream's pull request 866 measures, against its 5 min 24 s for one file, 3 min 7 s for about twenty files in three
  modules, 2 min 15 s for a split by layer and 1 min 33 s for a split into modules (debug). The repo is held below 1.13 only by
  the import warnings of upstream issue 947. Lifting that cap is the split that costs the repo nothing.

**3. Alternatives in 2026.** None beats today on reliability, so none is recommended.

- *A hand-written thin client over shared `Codable` types.* The app was this until #2414 moved it to the generated
  client, and the shadow-type and typed-field guards exist because hand-kept types drifted from the engine. 605 calls
  and 449 types written by hand would be smaller to compile and would lose the one property the design was chosen
  for: a contract change that breaks the app fails the build.
- *A generator of our own that writes less* (plain `Codable` structs and one short function per route). It would
  write far fewer lines. It would also be a second generator to keep correct for nullable fields, dates, binary and
  multipart bodies and streams, and all 183 calling files are written against Apple's shapes. A second path, refused.
- *Another generator.* OpenAPI Generator's Swift 6 client needs Java and runs outside SwiftPM, so its output would be
  committed or scripted (point 1 again), and its answers are not typed per status code. This review found no Swift
  generator stricter than Apple's; that search was short and is not proof there is none.
- *Typed RPC over the socket (gRPC or Connect).* It needs a second contract beside OpenAPI. The CLI and the MCP
  server are generated from the one OpenAPI contract (`harness/surfaces-from-openapi.md`) and a second Mac reaches the
  engine over https with the same client; an RPC for the local socket only would make two contracts and two clients.

**4. How this fits the core module (section H).**

- Nothing in the recommendation moves the boundary: `FicheroCore` depends on `FicheroAPIClient` by path
  (`code-org.core.package`) and the generated types stay in that one module. They are never generated a second time
  into the core package.
- The core module makes the client's compile time matter more, not less. The host-less rung builds the client package
  in its own kept folder, so a contract change is compiled twice per runner, once for `swift test` and once for the
  app. 129 of the 306 free files import `FicheroAPIClient` and 37 import `OpenAPIRuntime`, so generated types are in
  the core module's public surface and a contract change rebuilds the core module and then the app.
- The client-glue cluster (Step 4.1) moves the app's glue (`Services/APIClient*.swift`, `EngineConfig`, the change
  stream) into the core package. The client package's own 18 hand-written files stay where they are. If the filter is
  adopted, its scan reads `fichero/fichero`, `fichero/fichero-core` and both test trees, as
  `code-org.core.guards-scan-the-package` says for every other guard, or the first moved file that calls an operation
  breaks the build.
- Order: the measurement (question 2) can land with Step 0.1's rung, which already builds the package. The filter and
  the cap lift wait for Step 4.1, so the scan is written once, over both trees.

**Recommendation.** Keep Apple's generator as a build plugin and keep its output out of the tree. Measure the client's
compile time in the rung that already builds it. Then shrink what the generator is given, in this order, each step
kept only if the measurement falls: delete the routes nobody calls (already a behaviour), lift the generator cap when
upstream issue 947 ships, filter to the operations the app calls. Leave the `422` answer and the schema tidying for
later. No alternative client is worth its risk.

**Questions for the owner** (each with a recommended answer):

1. Keep the build plugin and Apple's generator, with the output not committed, and close the search for another client
   (hand-written, another generator, RPC)? **Recommend: yes.** It is the design here where a contract change that
   breaks the app fails the build, and committing the output costs conflicts in every lane and saves no compile time.
2. Add a timing of the client module's compile to the host-less rung, kept for green runs too, before any change is
   made for speed? **Recommend: yes.** No timing of the client module is kept today, so no option here can be judged;
   this is a small change to a rung that exists.
3. Filter the generated client to the operations the app calls (605 of 1,033 today), the list written by the sync tool
   and checked by a guard? **Recommend: yes, after question 2, and only if the measured compile time falls by a third
   or more.** Below that the list is one more generated file for lanes to collide on and is not worth it.
4. Lift the generator cap to the first release that carries the fix for upstream issue 947, as its own step with a
   timing before and after? **Recommend: yes.** It is already the plan of `code-org.ratchet.generated-warnings-fixed-at-source`;
   the nine-file output is the one split that costs the repo nothing.
5. Declare the `422` answer once and read it in one place, in place of 896 per-route copies (409 sites in 121 files to
   edit)? **Recommend: not now.** It is 15 in 100 of the generated lines but the widest edit on this list; decide it
   again with the timings of questions 2 to 4 in hand.

### J. The Fichero Server package: one package per area, thin routers (surface review 2026-12-10; DRAFT until the owner rules)

Sections A and D rule where a Python module lives, the size line and the split rule. This section adds what they do
not say: which package a piece of logic belongs to, and which way the imports point. It is no second layout: the
no-shim rule (`code-org.folders.python-no-shim-modules`), the split rule (`code-org.size.python-split`) and the size
ratchet (`code-org.size.python-file`) are used as written.

**What the tree is today.** The packages are by technical layer and by history. Three things matter more than any
file's size. The logic lives in the routers: 470 of the 480 audited actions are defined in modules under
`api/routes/`, and `api/routes/document/segments.py` is 7,221 lines. The layers point the wrong way: modules outside
`api/` import from `api.routes` (`sync_folder.py`, `kept_export.py`, `llm/__init__.py`, `remote_read/`, `importers/`),
so a service depends on a router, and routers import each other's private names. Two folders are grab-bags:
`api/routes/document/` holds sources, segments, readings, hands, rights, the canvas organizer and transfer between
Macs; `api/routes/system/` holds recipes, activity, chat, storage, settings, fonts and topics; `workflows/` holds the
recipe executor and its tools, and also the activity store, library sync, the scheduler and the file watcher.

**The areas.** The fifteen areas of the API (`architecture/server-api.md`): library, sources, segments, readings,
recipes, activity, models, knowledge, search, explore, export, sharing, research, integrations, system. The logic
package of the models area is named `ai/` in code, because `models/` is the package of record classes and stays.

- `code-org.layers.routers-are-thin` [GAP] — A module under `api/routes/` holds route functions and their request and
  answer shapes, and calls its area's package; it defines no audited action. Counted, not yet refused: 470 actions are
  defined in routers today. Test (built): `check_engine_package_layout` counts `@action` definitions under
  `api/routes/` against a baseline that only falls (#2566, #2569).
- `code-org.layers.nothing-imports-routes` [GAP] — No module outside `api/` imports from `api`, at the top of the
  module or inside a function: a service never depends on a router. The review counted 53 such modules; a scan of
  every import statement counts 57 today. Test (built): `check_engine_package_layout` counts them against a
  baseline that only falls (#2566).
- `code-org.layers.no-private-names-across-routers` [GAP] — No router imports a name with a leading underscore from
  another router: what two routers share is a public name of an area package or of the one dependencies module
  of `api/` (`code-org.layers.one-deps-module`). The review counted
  56; a scan counts 86 such import statements today. Test (built): `check_engine_package_layout` counts them
  against a baseline that only falls (#2569).
- `code-org.layers.one-deps-module` [GAP] — The dependencies routers share live in one new module, `deps`, under `api/`: the
  permission dependencies now defined in separate routers and imported privately across them, and one helper that
  invokes an action, in `actions/`, in place of the `_invoke` wrappers routers define for themselves. Acceptance: no
  router defines a `_require_*` dependency or an `_invoke` wrapper another module imports, and the contract is
  unchanged. Test: scripts/check_openapi_route_set_current.py; the private-names count of
  `check_engine_package_layout` lowered (#2569).
  Test: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py
- `code-org.layers.services-own-what-they-share` [GAP] — What a module outside `api/` needs from a router moves out
  of the router into the area package that owns it, one area a batch, readings first (`segment_readings` and
  `reading_orders` are the most imported). Acceptance: the count of `code-org.layers.nothing-imports-routes` is zero
  and its baseline file is empty. Test: the count of `check_engine_package_layout` lowered per batch (#2566).
- `code-org.layers.actions-live-with-their-area` [GAP] — An audited action and the helpers only it uses are defined
  in its area's package (`segments/`, `sources/`, `recipes/`, `activity/`, `knowledge/`, `search/`…), in `actions.py`
  or a few modules by concern; the router keeps the routes. One router a batch, largest first: segments, documents,
  recipes, activity, entities, search. Acceptance: the count of `code-org.layers.routers-are-thin` is zero, the
  action registry lists the same names as before the move, and the contract is unchanged. Test:
  scripts/check_openapi_route_set_current.py; `check_python_file_size_ratchet` lowered per module (#2566).
  Test: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py
- `code-org.layers.database-by-area` [GAP] — The one `Database` class is assembled from one mixin module per area
  beside the embedding mixin that exists (one each for segments, documents, knowledge and jobs, under `db/`); the
  search result classes at the top of `db/__init__.py` go to `search/`; `db/__init__.py`, `llm/__init__.py` and
  `models/__init__.py` re-export and hold no logic, as `code-org.size.python-file` already says of a package
  `__init__`. Acceptance: each of the three is under 200 lines and every importer's line is unchanged. Test:
  `check_python_file_size_ratchet` lowered for the three modules (#2566).
- `code-org.layers.one-package-per-area` [GAP] — Each area's logic is one package, `fichero_server/<area>/`: its
  actions, its services, and the records that are only its own. `execution/jobs.py` (the scheduler, the kind
  registry, the lanes and the job record, four concerns) and the activity modules of `workflows/` become `activity/`;
  library sync becomes part of `sharing/`. `db/`, `core/`, `security/`, `actions/`, `models/` and `observability/`
  stay as packages every area uses. A package of two modules (`books/`, `citations/`, `editorial/`, `retrieval/`)
  joins its area when that area's package is made, not before. Acceptance: `check_engine_package_layout` lists the
  fifteen area packages and the shared ones and refuses any other new package. Test (to write): that rule of
  `check_engine_package_layout` (#2566).
- `code-org.layers.router-folders-are-the-areas` [GAP] — The folders under `api/routes/` are the fifteen areas and no
  module sits loose beside them: `document/` dissolves into sources, segments, readings and explore, `system/`
  dissolves, export leaves `ingest/`. A router folder and its path prefix change name in the same step, so this
  rides with the path renames of `architecture/server-api.md`. Acceptance: the folder names under `api/routes/` are
  the fifteen area names. Test (to write): that rule of `check_engine_package_layout` (#2569).
- `code-org.layers.app-assembly-in-three` [GAP] — `api/main.py` (3,257 lines) is three modules under `api/`: the
  registration of routers, startup, and the rules for library paths and allowed roots. Acceptance: no module under
  `api/` outside `api/routes/` is over the size line. Test: `check_python_file_size_ratchet` lowered for the module;
  scripts/check_openapi_route_set_current.py (#2566).
  Test: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

**Not worth it (non-goals).** These were weighed in the review and are not done:

- Moving the routers out of `api/routes/` into the area packages. The rule of section A works; fifteen folder names
  in place of today's are enough.
- Dissolving `media/`, `formats/`, `importers/` and `loaders/` into `sources/`. They are coherent, of a good size and
  import cleanly; a module moves only when it is touched for another reason.
- Splitting `workflows/tools/`. It is one module a tool already. `workflows/tools/vision_base.py` (6,439 lines) is one
  tool family's internals: it is split by concern under the size ratchet, and no move between areas earns anything.
- Renaming the record package `models/` so that it does not collide with the models area. The area's logic package is
  `ai/` in code; one code name that differs from the product's word is cheaper than moving 13,000 lines of records.
- Bringing every module under 1,500 lines. The ratchet holds the line and the moves take the top of the list.
- Moving code the removal batches delete (about 8,100 lines of route modules and what only they reach). The moves
  come after the removals, and `check_vulture_ratchet` (Step 1.3) finds the rest.

### K. Views rendered to images beside the core module (owner 2026-12-19, #7513; DRAFT until the owner rules)

The owner, 2026-12-19: "FicheroCore will also allow screenshots with Xcode." Once views move out of the app, a view
can be drawn to an image by `swift test`, with no app and no screen, on the runner Macs and on GitHub's macOS runners.
One mechanism has two uses: snapshot tests that catch visual regressions, and the manual's and the website's
screenshots, generated from fixtures so that they match each release. This section is the one home for both; the
screenshot lines of `TEST-TEMPLATE.md` §2b, `DOC-TEMPLATE.md` ("Screenshot rule"), `AGENTS.md` ("Screenshots (any
manual)") and `specs/testing/ui-testing-strategy.md` (layer 4) point here once the owner has ruled the question
below, and keep no copy of the rules.

**Where the views live (manager 2026-12-19, from the FicheroCore review).** `code-org.core.no-ui-imports` refuses
`SwiftUI`, `AppKit` and `UIKit` in every file of `fichero/fichero-core`, sources and tests, and rule 3 of
`check_swift_core_boundary` enforces it. That rule stands unchanged. The views go in a sibling local package,
`fichero/fichero-ui` (module `FicheroUI`), beside `fichero-core` and `fichero-api-client`. It depends on
`FicheroCore`, may import the UI frameworks, and has one test target, `FicheroUISnapshotTests`. `FicheroCore` never
depends on `FicheroUI`.

**One question for the owner.** `specs/testing/ui-testing-strategy.md` rules "no pixel-diff, no snapshot dependency"
and deleted the hand-written `SnapshotSupport.swift` diff engine. Comparing against a reference image with a tolerance
is automatic pixel-regression. This section proposes the comparison as a few lines of test support in
`FicheroUISnapshotTests`, with no new dependency. The other way is capture only: the images are drawn and reviewed by
eye, and the regression use is dropped. That ruling stands until the owner rules otherwise.

**Prior art (reuse, do not invent).** `Views/Library/ViewModes/Canvas/Engine/Cards/CanvasCardFace.swift`
(`image(pictures:size:)`) draws a plain SwiftUI view with `ImageRenderer` on the main actor, at a fixed frame and scale
2. That is the first renderer. `fichero/Tests/Unit/general/Views/Onboarding/OnboardingScreenshotsTests.swift` draws
every onboarding screen to a PNG from a fixture engine. Its header records that `ImageRenderer` draws AppKit-backed
controls (`List`, `ScrollView`, text fields, pickers) as empty placeholders, so it draws through `NSHostingView`'s
`cacheDisplay` instead. That test is hosted by the app, and whether `cacheDisplay` works under `swift test` with no
window-server session is not measured. `Views/About/AboutPreview.swift` is a static-data mirror of the About window
drawn the same way, for `docs/assets/about/`. `Services/FicheroUICapture.swift` (the `screenshot` UI verb) draws the
running app's window. It stays for the app as a whole and is not this mechanism. Native window chrome, WebKit and
platform-backed controls stay in GUI-capable integration tests. Xcode's `RenderPreview` needs Xcode open and is not
hostless.

- `code-org.snapshot.render-hostless` [GAP] — One deterministic view in `FicheroUI` renders to a PNG inside
  `swift test --package-path fichero/fichero-ui`, with no app host and no screen session, on a runner Mac over plain
  ssh and on a GitHub-hosted macOS runner. The test fixes everything the image depends on: the fixture data, the frame
  size, the scale, the locale, the appearance and the fonts. It draws with `ImageRenderer` on the main actor and
  encodes PNG. The first view has plain SwiftUI content only; a view with AppKit- or UIKit-backed controls waits
  until drawing it through its hosting view is shown to work hostless. A renderer that draws a placeholder fails the
  test and never passes as an empty image (#7513). Test (to write): the suite `RenderHostlessTests` in
  `FicheroUISnapshotTests`.
- `code-org.snapshot.regression` [GAP] — Each view in `FicheroUI` that has a fixture is drawn in light and dark
  mode, at three Dynamic Type sizes (the default, `.xxxLarge` and one accessibility size), right to left, and with
  vertical text where the view shows text that can run vertically. Each drawing is compared to a reviewed reference
  image within a stated tolerance: how far one pixel may move, and how many pixels may move. A changed reference image
  is its own commit and the reviewer looks at it. A missing reference fails the test and is never written silently.
  A mismatch leaves its failure artifacts: the drawn image, the reference and an image of the moved pixels, attached
  to the test result and named after the view and the variant (#7513). Test (to write): the suite `SnapshotRegressionTests`, with a case that plants a one-pixel change under the
  tolerance and a case that plants a change over it.
- `code-org.snapshot.labels-alongside` [GAP] — The same test that draws a variant also reads the view's accessibility
  elements and checks each control's label and identifier against the fixture's list. A control that has no label
  fails, in every variant (#7513). Test (to write): the suite `SnapshotLabelsTests`, with a case that plants a
  control with no label.
- `code-org.snapshot.doc-shots-from-fixtures` [GAP] — The manual's and the website's screenshots are the reviewed
  reference images of the views they show, copied into `docs/assets/<milestone>/` under the surface's name by one
  command and never drawn a second time. The release steps run the command, and a guard fails when a committed doc
  image differs from its reference (#7513). Test (to write): `check_doc_screenshots_current --self-test`.
- `code-org.snapshot.fixtures-public` [GAP] — A fixture's text and images are synthetic or in the public domain, and
  each fixture file carries one provenance line saying which. Real archive material is used only when the owner says
  so and is never committed to the public repository. An image drawn from it stays on the Mac outside the
  repository until the owner approves that image (#7513). Test (to write): `check_snapshot_fixture_provenance
  --self-test`, which plants a fixture with no provenance line.

## Build order

How a lane works this build order (2026-12-06). The milestone is in tier 1, worked by one lane beside the feature lanes,
one step at a time, and no step of it may hold a feature lane up:

- The stages are numbered as they were written, not as they are worked. The lane takes Stage 0 first, then Stage 4
  (the moves the scan calls free), with the guard steps of Stage 1 in between when a move is waiting for another lane.
  Stage 5 follows Stage 4. Stages 2 and 3 fill the gaps.
- A move step is one batch of pure moves (`git mv`, access words, imports): no behaviour edit rides with it, so it is
  reviewed as a move and a red after it is a red of the move.
- Before a move the lane reads the open lane branches on origin. A file an open lane has changed since its base is
  left out of the batch and named in the step's issue; it moves in the next batch after that lane lands. A cluster is
  never held for one file.
- A batch moves at most about 50 files and is rebased on integration the hour it is sent to the check, so the window
  in which another lane can collide with it is one check, not a day.
- A tree step of Stage 2 (2.2, 2.4, 2.5, 2.7) is worked one feature folder or one module per batch, by the same rule.
  A Swift file bound for the core module is not first moved by Step 2.4: it moves once.
- A guard step lands its guard with today's count as its baseline in one batch; lowering a count is never part of
  the batch that adds the guard.
- Stage 6 (the Fichero Server package, section J) comes after Stage 0 and after the removal batches of
  `architecture/server-api.md`, so the Swift core module stays first and dead code is not moved. Its Steps 6.2 and
  6.5, and Step 2.2, touch no route and can run beside the removals in a second lane; Step 6.4 edits one router a
  batch and is scheduled against the tier that owns that router (segments with tier 3, recipes with tier 5).

### Stage 0 — the Swift core module: the ground (first; owner 2026-12-06)

#### Step 0.1 — the host-less rung, on the package that exists (#7318)
- Behaviours: `code-org.core.rung`
- A `swift-core` run that is the runner's, not the code's (no failed case, no Swift source error) is a `not-run` row whose detail is what the test run printed after `Build complete!`, never the build's tail (#8117); a green run with warning lines is green. Test: `test_an_env_red_swift_core_row_carries_what_the_test_run_printed_after_its_build_not_the_build`
- Tests: the Builder pytest `test_swift_core_rung`; the 132 tests of fichero/fichero-api-client/Tests run by the rung on a runner with no screen session
- Size: M
Tests: <fichero-builder/tests/test_swift_core_rung.py>

#### Step 0.2 — the package, the move tool and the first cluster (#7319)
- Behaviours: `code-org.core.package`, `code-org.core.settings-match-the-target`, `code-org.core.one-import-line`, `code-org.core.tests-run-hostless`, `code-org.core.cluster-first-leaves`
- Tests: the suite `PackageShapeTests` in the package's test target; the pytest `test_move_to_core` (the engine's `tests/unit/scripts/`); the thirteen moved test files, green under `swift test` in the rung of 0.1; the app build and the hosted tests green without them
- Two batches: the empty package wired into the project, then the thirteen moves.
- State: the package, `FicheroCore.swift` and `PackageShapeTests` exist; the move tool (`test_move_to_core`) and the thirteen moves do not.
- Depends on: 0.1
- Size: M
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/PackageShapeTests.swift>, <fichero-server/tests/unit/scripts/test_move_to_core.py>

#### Step 0.3 — the boundary guard (#7320)
- Behaviours: `code-org.core.no-ui-imports`, `code-org.core.move-is-only-a-move`, `code-org.core.closed-once-moved`, `code-org.core.guards-scan-the-package`
- Tests: (to write) `check_swift_core_boundary --self-test`; the placement guard's own pytest; the pytest `test_swift_guards_scan_the_core_package` (the engine's `tests/unit/scripts/`)
- Depends on: 0.2
- Size: M
Tests: <fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py>, <fichero-server/tests/unit/scripts/test_swift_guards_scan_the_core_package.py>

#### Step 0.4 — the measure and the two direction ratchets (#7321)
- Behaviours: `code-org.core.hostless-share`, `code-org.core.no-upward-names`, `code-org.core.models-services-import-no-ui`
- Tests: (to write) `check_swift_hostless_share --self-test`, `check_swift_layer_direction --self-test`; both baselined on the day's tree
- Depends on: 0.2
- Size: S
Tests: <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>, <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 0.5 — a package-only train skips the hosted run (issue to file)
- Behaviours: `code-org.core.train-skips-hosted`
- Tests: (to write) the Builder pytest for the train rule
- Depends on: 0.1
- Size: M

### Stage 1 — guards first, then the tree

#### Step 1.0 — placement checked on every batch
- Behaviours: `code-org.enforce.per-batch-placement`
- Tests: `check_file_placement --self-test`; fichero-server/tests/unit/scripts/test_check_file_placement.py; harness.toml `since_guards` gains the guard, proved by fichero-builder/tests/test_guard_inputs.py
- Size: M

#### Step 1.1 — the engine layout and root guards
- Behaviours: `code-org.folders.root`
- Tests: (built) `check_engine_package_layout`, `check_repo_root`, each with `--self-test`; baselined on today's tree
- Depends on: 1.0
- Size: M
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>, <fichero-server/tests/unit/scripts/test_check_repo_root.py>

#### Step 1.2 — the Swift file guard
- Behaviours: `code-org.naming.swift-file-is-type`, `code-org.folders.swift-view-local-state`, `code-org.folders.swift-test-mirror`
- Tests: `check_swift_one_type_per_file` (built); new rules in scripts/check_folder_organization.py
- Depends on: 1.1
- Size: M
Tests: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py, fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 1.3 — the ratchets
- Behaviours: `code-org.ratchet.swift-compiler-warnings`, `code-org.ratchet.python-type-warnings`, `code-org.size.python-file`, `code-org.dead.no-unused-python`, `code-org.dead.no-unused-files-swift`
- Tests: (to write) `check_swift_compiler_warning_ratchet`, `check_pyright_ratchet`, `check_python_file_size_ratchet` (built, #7541), `check_vulture_ratchet`, `check_periphery_ratchet`; fichero-builder/tests/test_build_check.py for the build-rung post-step
- State: only `check_python_file_size_ratchet` exists; the pyright, vulture, periphery and Swift compiler-warning ratchets do not.
- Depends on: 1.1
- Size: M

#### Step 1.4 — the generator range cap (#6608)
- Behaviours: `code-org.ratchet.generated-warnings-fixed-at-source`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests/GeneratorRangeCapTests.swift; (to write) the generated bucket of `check_swift_compiler_warning_ratchet` at zero on a clean build
- Depends on: 1.3
- State: the `Package.swift` cap and the `Package.resolved` pin (1.10.3) are in place and `GeneratorRangeCapTests` asserts both; the generated-bucket check waits on the Step 1.3 guard `check_swift_compiler_warning_ratchet`, which does not exist yet.
- Size: S

#### Step 1.5 — dead code out (#6606)
- Behaviours: `code-org.dead.test-only-code`, `code-org.dead.waiver`
- Tests: scripts/check_dead_files.py (the test-only report), `_check_floor.require_reasoned_allowlist` (built, called by `check_dead_files.py`)
- Depends on: 1.3
- Size: S
Tests: fichero-server/tests/unit/scripts/test_check_dead_files.py, <fichero-server/tests/unit/scripts/test_check_floor.py>

#### Step 1.6 — every fixture has a provenance note (#8187)
- Behaviours: `code-org.folders.fixture-provenance`
- Tests: fichero-server/tests/unit/scripts/test_check_fixture_provenance_8187.py; `scripts/check_fixture_provenance.py` on the real tree
- Size: S

### Stage 2 — the tree (one review batch per step; the review names the files)

#### Step 2.1 — shims out of `api/routes`
- Behaviours: `code-org.folders.python-no-shim-modules`
- Tests: scripts/check_openapi_route_set_current.py, fichero-server/tests/unit/api/test_routes_kg_reset_removed.py
- Depends on: 1.1
- Size: S

#### Step 2.2 — loose engine modules into packages
- Behaviours: `code-org.folders.python-packages`
- Tests: (built) `check_engine_package_layout` with an empty root allowlist beyond the two files
- Depends on: 2.1
- Size: M
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 2.3 — Python test folders renamed to their packages
- Behaviours: `code-org.folders.python-test-mirror`, `code-org.naming.python-tests`
- Tests: (built) `check_engine_package_layout` mirror rule at zero
- Depends on: 2.2
- Size: M
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 2.4 — `Models/` and `Services/` by feature
- Behaviours: `code-org.folders.swift-models-services-by-feature`
- Tests: scripts/check_folder_organization.py with `Models` and `Services` out of `KNOWN_VIOLATIONS`
- Depends on: 1.2
- Size: M (review lanes S1–S4, one feature cluster each)
Tests: fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 2.5 — `Views/Components` and `Views/Library` emptied of feature files
- Behaviours: `code-org.folders.swift-feature-folders`
- Tests: scripts/check_folder_organization.py with `Views/Components`, `Views/Library` out of `KNOWN_VIOLATIONS`
- Depends on: 1.2
- Size: M
Tests: fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 2.6 — names
- Behaviours: `code-org.naming.swift-views-end-view`, `code-org.naming.swift-platform-suffix`
- Tests: `check_swift_one_type_per_file` (built in 1.2); its baseline lowered to the files not renamed
- Depends on: 1.2
- Size: S
Tests: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py

#### Step 2.7 — the oversized engine modules split
- Behaviours: `code-org.size.python-split`
- Tests: scripts/check_openapi_route_set_current.py, (built) `check_python_file_size_ratchet` baseline lowered per module
- Depends on: 1.3, 2.2
- Size: M (review lanes P4, one module each)
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py, <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

### Stage 3 — duplicate and dead code (review of 2026-11-30)

The counts first, so nothing rises while the review's removal batches lower it. 3.3 waits for the owner's answer.

#### Step 3.1 — declarations and tests-only code are counted
- Behaviours: `code-org.dead.swift-declarations-counted`, `code-org.dead.tests-only-counted-in-both-trees`, `code-org.review.monthly-numbers`
- Tests: (to write) `check_swift_dead_declarations_ratchet --self-test`, a pytest for `review_dead_code`
- Depends on: 1.3
- Size: M
Tests: <fichero-server/tests/unit/scripts/test_check_swift_dead_declarations_ratchet.py>, <fichero-server/tests/unit/scripts/test_review_dead_code.py>

#### Step 3.2 — flags have readers, functions exist once
- Behaviours: `code-org.dup.flag-has-a-reader-and-an-end`, `code-org.dup.no-second-copy-of-a-function`
- Tests: (to write) `check_feature_flags_have_readers --self-test`, `check_duplicate_functions_ratchet --self-test`
- Depends on: 3.1
- Size: S
Tests: <fichero-server/tests/unit/scripts/test_check_feature_flags_have_readers.py>, <fichero-server/tests/unit/scripts/test_check_duplicate_functions_ratchet.py>

#### Step 3.3 — a route names its caller
- Behaviours: `code-org.dead.route-names-its-caller`
- Tests: scripts/check_endpoint_coverage_matrix.py (the "generated surface only" count and its baseline)
- Depends on: 3.1
- Size: S
Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py

### Stage 4 — clusters into the core module (leaves first; one batch of pure moves per step)

Each step is the script `move_to_core` over the files its behaviour names, less any file an open lane has changed. The
order is by what names what: the client glue is named by every later cluster. Counts are the scan's of 2026-12-06.

#### Step 4.1 — the engine client and shared rules
- Behaviours: `code-org.core.cluster-engine-client`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/; `swift test` green in the rung; the app build green
- Depends on: 0.3
- Size: M
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/TransportModeTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/RequestDeadlineTests.swift>

#### Step 4.2 — segments and geometry
- Behaviours: `code-org.core.cluster-segments`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/Segments/; `swift test` green in the rung
- Depends on: 4.1
- Size: S
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Segments/SegmentSelectionTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Segments/SegmentLabelTests.swift>

#### Step 4.3 — pairing, sign-in and connectivity
- Behaviours: `code-org.core.cluster-pairing`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/Pairing/; `swift test` green in the rung
- Depends on: 4.1
- Size: M
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Pairing/PairingSequenceTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Pairing/PairingPayloadTests.swift>

#### Step 4.4 — actions, automation and chains
- Behaviours: `code-org.core.cluster-actions`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/Actions/; `swift test` green in the rung
- Depends on: 4.1
- Size: M
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Actions/RunStepOnSegmentsTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Actions/AutomationVerbsMenuTests.swift>

#### Step 4.5 — activity and runs
- Behaviours: `code-org.core.cluster-activity`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/Activity/; `swift test` green in the rung
- Depends on: 4.3, 4.4
- Size: S
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Activity/ActivityLiveRunRowsTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Activity/ActivityModelsHeldTests.swift>

#### Step 4.6 — entities, statements and annotations
- Behaviours: `code-org.core.cluster-knowledge`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/; `swift test` green in the rung
- Depends on: 4.2, 4.4
- Size: M
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/StatementCorrectionTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/EntityFingerprintTests.swift>

#### Step 4.7 — the remaining stores and rules
- Behaviours: `code-org.core.cluster-stores-and-rules`
- Tests: the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/; `check_swift_hostless_share` baseline raised
- Depends on: 4.1
- Size: M (two batches, by folder)
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/IdentityStoreTests.swift>, <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>

### Stage 5 — shared types out of view files, then the second wave

#### Step 5.1 — shared types leave view files, and what that frees moves
- Behaviours: `code-org.core.second-wave`
- Tests: (built) `check_swift_layer_direction` baseline lowered per batch (one feature per batch: Activity first, then Workflow, Sidebar, the rest); `check_swift_hostless_share` baseline raised
- Depends on: 0.4, 4.7
- Size: M (one feature per batch; the guard's `--list` names the files)
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>, <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>

### Stage 6 — the Fichero Server package (section J; surface review 2026-12-10; DRAFT until the owner rules)

Nine moves in this order. Each is a pure move: functions and classes change file, every importer is repointed in the
same batch, nothing is left behind, the contract diff is empty and the unit tests pass unchanged apart from import
lines. Each lands alone. The second of the nine, the loose root modules into their packages, is Step 2.2 above (18
modules today) and is not repeated here; it sits between Steps 6.1 and 6.2.

#### Step 6.1 — the two guards, with the three counts as baselines
- Behaviours: `code-org.layers.routers-are-thin`, `code-org.layers.nothing-imports-routes`, `code-org.layers.no-private-names-across-routers`
- Tests: (built) `check_engine_package_layout` and `check_python_file_size_ratchet` (built, #7541), each with `--self-test`, baselined on the day's tree; the two are the guards of Steps 1.1 and 1.3 and are written once
- Size: M

#### Step 6.2 — one dependencies module under `api/`, one action helper
- Behaviours: `code-org.layers.one-deps-module`
- Tests: scripts/check_openapi_route_set_current.py; the private-names baseline of `check_engine_package_layout` lowered
- Depends on: 6.1
- Size: M
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.3 — invert the imports: what services need leaves the routers (one area a batch, readings first)
- Behaviours: `code-org.layers.services-own-what-they-share`
- Tests: the outside-importers baseline of `check_engine_package_layout` lowered per batch, to zero
- Depends on: 6.1
- Size: M (one area each)

#### Step 6.4 — actions out of routers (one router a batch: segments, documents, recipes, activity, entities, search)
- Behaviours: `code-org.layers.actions-live-with-their-area`
- Tests: scripts/check_openapi_route_set_current.py; the actions-in-routers baseline lowered per batch; `check_python_file_size_ratchet` lowered per module
- Depends on: 6.2, 6.3
- Size: M (one router each)
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.5 — `db/__init__.py` into one mixin module per area; `llm/__init__.py` and `models/__init__.py` re-export only
- Behaviours: `code-org.layers.database-by-area`
- Tests: `check_python_file_size_ratchet` lowered for the three modules
- Depends on: 6.1
- Size: M (one module each)

#### Step 6.6 — jobs and the activity parts of `workflows/` into `activity/`; library sync into `sharing/`
- Behaviours: `code-org.layers.one-package-per-area`
- Tests: the package rule of `check_engine_package_layout`; `check_python_file_size_ratchet` lowered for `execution/jobs.py`
- Depends on: 6.4
- Size: M

#### Step 6.7 — the router folders take the fifteen area names (with the path renames)
- Behaviours: `code-org.layers.router-folders-are-the-areas`
- Tests: the folder rule of `check_engine_package_layout`; scripts/check_openapi_route_set_current.py
- Depends on: 6.4
- Size: M

#### Step 6.8 — `api/main.py` into three modules
- Behaviours: `code-org.layers.app-assembly-in-three`
- Tests: `check_python_file_size_ratchet` lowered for the module; scripts/check_openapi_route_set_current.py
- Depends on: 6.7
- Size: S
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

### Stage 7 — views rendered to images (section K; owner 2026-12-19, #7513; DRAFT until the owner rules)

Starts when the first views are out of the app, after Step 0.2. Steps 7.2 and 7.5 compare against reference
images and wait for the owner's ruling on the question of section K. Each step is one day of work with its tests.

#### Step 7.1 — one view drawn hostless, on a runner Mac and on a GitHub runner (#7513)
- Behaviours: `code-org.snapshot.render-hostless`
- Tests: (to write) the suite `RenderHostlessTests` in `FicheroUISnapshotTests`, green under `swift test --package-path fichero/fichero-ui` in the rung of Step 0.1 and on a GitHub-hosted macOS runner with no GUI session
- Depends on: 0.2
- Size: S
- Files: the UI test target `FicheroUISnapshotTests` in `fichero/fichero-ui`
- Done when: `RenderHostlessTests` green under `swift test` and on a GitHub-hosted macOS runner

#### Step 7.2 — the reference images, the tolerance and the variants (#7513)
- Behaviours: `code-org.snapshot.regression`
- Tests: (to write) the suite `SnapshotRegressionTests`, with the planted changes under and over the tolerance
- Depends on: 7.1
- Size: M
- Files: `SnapshotRegressionTests` and the reference images in `fichero/fichero-ui`
- Done when: `SnapshotRegressionTests` fails on the planted change over the tolerance and passes under it

#### Step 7.3 — the accessibility labels, checked in the same pass (#7513)
- Behaviours: `code-org.snapshot.labels-alongside`
- Tests: (to write) the suite `SnapshotLabelsTests`, with the planted control that has no label
- Depends on: 7.2
- Size: S
- Files: `SnapshotLabelsTests` in `fichero/fichero-ui`
- Done when: `SnapshotLabelsTests` fails on the planted control with no label

#### Step 7.4 — fixture provenance (#7513)
- Behaviours: `code-org.snapshot.fixtures-public`
- Tests: (to write) `check_snapshot_fixture_provenance --self-test`
- Depends on: 7.1
- Size: S
- Files: (to write) the guard `check_snapshot_fixture_provenance` under scripts
- Done when: `check_snapshot_fixture_provenance --self-test` passes

#### Step 7.5 — the doc screenshots copied from the references, at each release (#7513)
- Behaviours: `code-org.snapshot.doc-shots-from-fixtures`
- Tests: (to write) `check_doc_screenshots_current --self-test`
- Depends on: 7.2, 7.4
- Size: M
- Files: (to write) the guard `check_doc_screenshots_current` under scripts
- Done when: `check_doc_screenshots_current --self-test` passes

## Decisions

- 2026-12-19 manager: Item 1, package boundaries inside fichero-server: extend scripts/check_engine_package_layout.py with a table of package to siblings it may import and a count of imports off the table (only falls). Stage 1 pins the leaves (mcp, resources, search, citations, editorial, integrations, observability, books) at baseline zero; stage 2 makes core, models, db, security import nothing above them (breaks the cycle); stage 3 takes imports of api from 119 to zero. The order inside the base is for code-organization.md. (moved from the master plan of 2026-11-28, §8.2, #8514)
- 2026-12-10 manager: The server code layout moves come after the Swift core module and after the removal batches (so dead code is not moved): one logic package per area, routers thin, nothing outside api importing from it; three counts that only fall and nine pure moves, the two unwritten guards first. Written 2026-12-11 as section J and Stage 6 of the spec, a draft the owner approves; each baseline is what its guard counts the day it lands. (moved from the old build order, §In order, #8514)
- 2026-12-06 owner: code-organization is in phase-1 as tier 1 (the Swift core module first); its lane id is the manager's to add. (moved from the old roadmap data, §header, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | — | — |
| Backend (pytest) | y | every guard's `--self-test` and the builder's build-rung post-step | `fichero-server/tests/unit/scripts/`, `fichero-builder/tests/` |
| Swift package (`swift test`, no app host) | y | the core module's own tests and every test that moves with its code (section H) | `fichero/fichero-core/Tests/FicheroCoreTests/` |
| Snapshot (`swift test`, no app host) | y, once section K is ruled | the views of `FicheroUI` drawn per variant, compared to reviewed references, labels checked alongside (section K) | `fichero/fichero-ui`, target `FicheroUISnapshotTests` |
| MCP / CLI / UI legs | n | contributor tooling, no user surface | — |

## Rulings (owner, 2026-11-14)

1. View-only `@Observable` state sits beside its view in `Views/<Feature>/`; `Models/` holds shared state
   (`code-org.folders.swift-view-local-state`).
2. The `<Service>Types.swift` wire bundles stay as the one exception to one type per file (`code-org.naming.swift-file-is-type`).
3. The six test-only types are deleted together with their tests, in batch S5 (`code-org.dead.test-only-code`).
4. Platform suffixes are `IOS` and `MacOS` (`code-org.naming.swift-platform-suffix`).
5. The Python size line is 1,500 lines, as a ratchet (`code-org.size.python-file`).
6. The compiler-warnings baseline lives in `scripts/` beside the swiftlint one (`code-org.ratchet.swift-compiler-warnings`).

## Rulings (owner, 2026-12-06)

7. Moving the shared types out of view code into a separate Swift package is foundational: it is tier 1 work, so that
   unit tests run with no app host and the check does not wait for a runner with a screen (section H).
8. The whole milestone is foundational and sits in tier 1 of the retired build order, worked in steady small steps
   beside the feature lanes ("How a lane works this build order").

Open, for the manager when the cut is approved: whether `@_exported import` is accepted (`code-org.core.one-import-line`
gives the fallback), and whether the package's tests also join the Xcode test plan so one test command in Xcode runs
both (this spec says no: the rung is the one place they run, so a train never runs them twice).

