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
> core module). Its five questions are ruled (see Decisions, manager 2026-12-27); it adds no behaviour and changes no acceptance text.
>
> Added 2026-12-11: section J, the layout of the Fichero Server package, with Stage 6 of the build order and the
> table "Measured a third time". It is written from the Fichero Server surface review of 2026-12-10 (its section
> "Server code layout") and recounted on the tree; it is an engineering layout ruled by the manager on 2026-12-27 (see Decisions: it has no user-visible effect), and no line of sections A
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
| Guards still to write (2026-12-27) | 14 | 5 to write: `check_pyright_ratchet`, `check_vulture_ratchet`, `check_periphery_ratchet`, `check_swift_dead_declarations_ratchet`, `review_dead_code`; built: the other nine, and the Swift compiler-warning ratchet is `check_xcode_warning_ratchet` | `ls scripts/` |
| Function bodies of 8 lines or more that exist in two files, exact copies | app 65 clusters, engine 23 (the review's scan, 2026-11-30) | app 29 clusters (59 functions, 730 lines), Python 9 (23 functions, 306 lines) | a simpler scan (bodies compared after comments and blank lines are removed; Python by syntax tree); the review's scan is not in the repository, so the two columns are not one measure and no fall is claimed |
| Dead declarations, tests-only symbols, operations with no hand-written caller | 301; 280 and 191; 260 | not counted again | the review's scans are not in the repository (`code-org.review.monthly-numbers`) |

What the second column says: the file guards held (nothing new was misplaced), and the size rules with no guard did
not (five more modules passed 3,000 lines in three weeks, the two largest Builder modules among them). The size
ratchet of Step 1.8 is the oldest unbuilt guard that would have stopped a measured rise.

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
  feature; a folder named for a layer (`Views/Models/`) or for a single file is wrong. Built: the 18-file limit, two
  named mixed-concern folders (#1944), the single-file-folder check and the layer-name check
  (`test_check_folder_organization.py`). Test:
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
  two or more features (ruled by the owner 2026-11-14). A view's own state is view code: a pure-logic file (no UI import,
  no view type) does not belong under `Views/` or `App/`, it goes to FicheroCore or the engine (`code-org.core.closed-once-moved`, #9316). Today 38 observable types sit under `Views/`; the guard names the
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
- `code-org.folders.python-packages` [PARTIAL] — Engine code lives in one domain package under
  `fichero-server/src/fichero_server/`: `api/` (routes by resource under `api/routes/<resource>/`, transport, startup),
  `models/`, `db/`, `core/` (small utilities with no domain), `llm/`, `media/`, `formats/`, `importers/`, `knowledge/`,
  `workflows/` (+ `tools/`), `recipes/`, `execution/`, `training/`, `security/`, `transfer/`, `remote_read/`, `finddocs/`,
  `checking/`, `actions/`, `mcp/`. The package root holds `__init__.py`, `__main__.py` and nothing else. Built: the
  packages exist (#2566, #2569), and `check_file_placement` refuses a new module at the package root (`--since`) and
  baselines the 18 that sit loose (`KNOWN_VIOLATIONS` entry `[engine package root]`, 18 on 2026-12-27; the root also holds
  `__init__.py` and `__main__.py`). Not built: moving the 18 (Step 2.2; the earlier text named `check_engine_package_layout`,
  which holds the three layer counts only).
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.python-no-shim-modules` [OK] — A moved module leaves nothing behind: no `from new import *` plus a
  `sys.modules[__name__]` alias (`AGENTS.md` rule 0). Built (#7523): the 18 modules that sat under `api/routes/` are gone. `check_file_placement` refuses a new module whose body
  assigns `sys.modules[__name__]` and baselines the six that remain, under `workflows/` (`jail`, `policy_hook`, `brief_tool`,
  `start_tool`, `check_tool`, `land_tool`: aliases of the Builder's modules for the dev-tier route, owned by the dev-workflows spec).
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.python-test-mirror` [PARTIAL] — `fichero-server/tests/unit/<package>/` mirrors a package of
  `fichero_server`; `tests/unit/scripts/` tests `scripts/`; `tests/unit/cli/` and `tests/unit/mcp/` test the sibling
  products until their own `tests/` dirs join the gate; `tests/integration/`, `tests/contracts/`, `tests/perf/` are the
  other legs. Built: 44 of 55 unit dirs match a package. Not built: `jobs/` (119 files, tests `execution/`), `kg/` (27,
  tests `knowledge/` and `api/routes/kg/`), `transport/` (29, tests `security/` and `api/`), `export/` (12, tests a
  module with no package), `check/`, `harness/`, `seams/`, `activity/`, `packaging/` match nothing (#2566). Built:
  `check_file_placement` refuses a new test outside the mirror folder of its package and baselines the 230 files in the folders named
  above (`[tests]` entries of `KNOWN_VIOLATIONS`, 2026-12-27); Step 2.3 renames them.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.folders.scripts-vs-package` [PARTIAL] (#8767) — `scripts/` holds repo-wide gates and tooling (`check_*.py`, `verify_*.sh`,
  release and site scripts); code the engine runs lives in the package, code the builder runs in
  `fichero-builder/fichero_builder/`; a guard imports only the stdlib and its two helpers (`_scan_files.py`,
  `_check_floor.py`). Test: `fichero-builder/tests/test_no_engine_import.py`.
- `code-org.folders.fixture-provenance` [OK] — Every file under a `tests/fixtures` or `Tests/Fixtures` folder is named
  in backticks, by its path relative to the note, in a `PROVENANCE.md` in its own folder or one above it up to the fixtures
  root, with its source and licence (#8187). The files that predate the rule are listed in
  `fichero-server/tests/fixtures/fixture-provenance-known.json` (outside the pinned `scripts/` folder); that list only
  shrinks: an entry whose file is gone, or that now has a note, fails. Hidden folders and build output are not judged.
  Built (`e665671f7c`, 10 `PROVENANCE.md`; run by the guards rung through `guard_glob`, so wired): `scripts/check_fixture_provenance.py` exits 1 on a file with no note or a stale known-list entry and 2 when it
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
  Test: `BANNED_NAMES` in `scripts/check_file_placement.py`, held by its `--self-test`.
- `code-org.naming.python-tests` [PARTIAL] — A test file is `test_<what_it_proves>.py`, in the folder mirroring the code
  it tests; when it pins an issue the number is a suffix, `test_<what>_<issue>.py` (553 of 2,434 files, the convention in
  use). A prefix form (`test_6085_one_listing.py`, one file) is wrong. A behaviour id from a spec goes in the docstring,
  not the name. Built: `test_globs` in `harness.toml`. Not built: the suffix rule (#1915); `test_6085_one_listing.py` still exists. Test (to write): `check_file_placement` refuses `test_<digits>_*.py` (Step 2.3).
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (`check_file_placement` whole-tree mode, baselined in KNOWN_VIOLATIONS; `--since` judges each new file).
- `code-org.naming.swift-tests` [OK] — A Swift test file ends in `Tests.swift` and names the type or surface it covers
  (`PageImageGridTests.swift`); the 11 non-test helpers (`TestFixtures`, `AppSource`, `EngineHarness`…) carry no suffix.
  Test: fichero-server/tests/unit/scripts/test_check_file_placement.py (the Swift test-file name case).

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
- `code-org.dead.test-only-code` [OK] — Production code reached only by its own test is dead with a pension: delete the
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
- `code-org.size.python-file` [OK] — A Python module is under 1,500 lines (ruled by the owner 2026-11-14: 1,500, as a
  ratchet); a generated module (`*_generated.py`) is exempt; the gate is a ratchet (no module grows past its own count, the count of modules over the line never rises).
  Today 84 non-generated modules are over 1,000 and 8 over 3,000 (`db/__init__.py` 8,503; `workflows/tools/vision_base.py`
  6,430; `api/routes/document/segments.py` 6,150; `execution/jobs.py` 5,554; `llm/__init__.py` 5,119). A package
  `__init__.py` re-exports and holds no logic beyond 200 lines. Built: `check_python_file_size_ratchet` holds each module over the line to its baselined length, fails a new module over the line, and baselines a package `__init__.py` over 200 lines the same way; a module that shrinks fails until the baseline is lowered (#7541). Test: fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py; `check_python_file_size_ratchet --self-test`
  (`ok: over-line 52, init-logic 5` on 2026-12-27).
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
- `code-org.ratchet.swift-compiler-warnings` [PARTIAL] — The build rung's `xcodebuild` log from a CLEAN build (incremental
  builds report only the files they recompiled) is counted for `warning:` lines, deduplicated by file, line and text, in
  two buckets: hand-written (`fichero/fichero`, `fichero/Tests`, the client package's own `Sources/`) and generated (the
  swift-openapi-generator plugin output under `BuildToolPluginIntermediates`, `*.generated.swift`), each against a committed
  baseline (`swift_compiler_warning_baseline.json` beside the swiftlint one in `scripts/`, ruled by the owner 2026-11-14)
  that never rises; a lower count
  prints the number to lower it to, `--update-baseline` is a decision in its own commit. Per batch because the build already
  runs; nightly on the Release configuration too. Checked 2026-11-14: nothing counted warnings (`check_tool.py`
  `build` kept `error:` lines) (#4446). Built since (#6610, found 2026-12-27): `scripts/check_xcode_warning_ratchet.py` counts each KIND of
  warning per platform from the build's result bundle, holds it to `scripts/xcode_warning_baseline.json` (empty today), and runs as the build rung's
  post-step (`check_tool.py:1998`). Decided (manager 2026-12-27): that script is the ratchet; no `check_swift_compiler_warning_ratchet` is written.
  Not built: the two buckets (hand-written, generated) and the refusal of a generated-bucket entry with no upstream reference (Steps 1.3, 1.4).
  Test (to write): the two bucket cases in `test_check_xcode_warning_ratchet.py`.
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
  so every machine resolves the same generator (#4446; issue to file). Test (to write): `check_xcode_warning_ratchet`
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
| placement of every added or renamed file, per batch | `check_file_placement --since` (Python, root and Swift) | [OK] |
| root allowlist | `check_file_placement.py` | [OK] |
| Swift feature folders, 18-file cap | `check_folder_organization.py` | [OK] with 8 known offenders |
| Models/Services by feature | `check_folder_organization.py` allowlist | [GAP] until the two entries leave |
| Swift test mirror | `check_folder_organization.py` | [OK] (`code-org.folders.swift-test-mirror`) |
| Python package root, test mirror, shims, test names | `check_file_placement.py` (new files refused; debt in `KNOWN_VIOLATIONS`) | [PARTIAL] 18 loose modules, 230 misplaced tests, 6 alias modules (Steps 2.2, 2.3) |
| one type per file, View suffix, platform suffix | `check_swift_one_type_per_file.py` (`fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py`) | [OK] built; `KNOWN_VIOLATIONS` ratchets the baseline |
| dead Swift files | `check_dead_files.py` | [OK]; periphery nightly [GAP] (Step 1.9) |
| dead Python | — | [GAP] `check_vulture_ratchet` (Step 1.8) |
| commented-out code | `check_comment_hygiene.py`, `check_python_comment_hygiene.py` | [OK] |
| Swift sizes | SwiftLint, `check_shell_chrome.py`, `lint.py` | [OK] |
| Python sizes | `check_python_file_size_ratchet.py` | [OK] (built, #7541) |
| SwiftLint warnings | `check_swiftlint_warning_ratchet.py` | [OK] per batch `--since`, nightly whole tree |
| Swift compiler warnings, two buckets | — | [GAP] `check_xcode_warning_ratchet` (generated bucket) |
| generated warnings fixed at source | — | [GAP] `check_xcode_warning_ratchet` + the generator range cap |
| Python type warnings | — | [GAP] `check_pyright_ratchet` |

### G. Duplicate and dead code (review of 2026-11-30)

A review of both trees at `5e0333fe8e`, asked for by the owner on 2026-11-30: `reviews/2026-11-30-duplicate-and-dead-code.md`
has the evidence, the ranked table, the owner's questions and the removal batches. Measured there: 58 dead Swift files
(32 with no reference, 26 reached only by tests; `check_dead_files.py` knows 8 of them); 301 Swift declarations with no
reference and 280 named only in tests; 7 dead engine modules and 7 built but never wired in; 97 Python symbols with no
reference and 191 named only in tests; 260 operations that no hand-written code calls; 30 parallel systems. Two lines
above are measured again: `code-org.dead.no-unused-python` says one module has no reference anywhere, and the count
is 7; `code-org.folders.python-no-shim-modules` is tagged [OK], and six modules have that shape today (all under
`workflows/`, since 2026-11-01), because `check_file_placement` judges only the files a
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
- `code-org.dup.flag-has-a-reader-and-an-end` [OK] — A feature flag has a reader outside the flag store and its
  tests, and a flag kept as a way back names the issue that removes it. At the review: 15 accessors in
  `FeatureManager+Accessors.swift` had no reader, 6 more were read only by tests, and the two canvas renderer flags
  defaulted on with no control that changes them; in the engine `FICHERO_STREAM_ELEMENTWISE` was set only by tests and
  `FICHERO_EMBEDDINGS_INT8` by nothing. Built (#7531): `scripts/check_feature_flags_have_readers.py` over `features.yaml`,
  with a `--self-test` and `fichero-server/tests/unit/scripts/test_check_feature_flags_have_readers.py`.
- `code-org.dup.no-second-copy-of-a-function` [PARTIAL] — A function body of 8 or more lines exists once: exact copies
  across files (comments and whitespace removed) are counted per tree against a baseline that never rises. Today 65
  clusters in the app (137 members, 911 lines; 30 of 30 sampled are real copies) and 23 in the engine (58 functions,
  378 lines; 11 of 12). The looser shape match (names blanked) is a report for the monthly review, never a gate: 8 of
  30 and 11 of 20 sampled were real. 
  Built: `check_duplicate_functions_ratchet` counts same-name copies of 8 or more lines per tree (20 in the engine, 36 in the app on 2026-12-18) with a `--self-test` and a pytest (#7531); the shape match and the name-blind report are not built.
- `code-org.review.monthly-numbers` [GAP] — The duplicate and dead code review is rerun each month from one command
  that prints its numbers table (dead files, dead declarations, tests-only symbols, operations with no hand-written
  caller, duplicate clusters) for the commit it read, so one month is compared with the last. Today the scans were
  one-off scripts outside the repository. Not built (#7174; Step 3.4, #8694). Test (to write): a pytest for the guard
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

- `code-org.core.package` [OK] — One local Swift package, `fichero/fichero-core` (module `FicheroCore`), beside
  `fichero/fichero-api-client` and named the same way, but with tools version 6.2, which `defaultIsolation` and `swiftLanguageMode` need: `Sources/FicheroCore/<Feature>/` by feature as
  `code-org.folders.swift-models-services-by-feature` names them, `Tests/FicheroCoreTests/<Feature>/` as their mirror
  (`code-org.folders.swift-test-mirror`). It depends on `FicheroAPIClient` by path and on nothing else; its
  `Package.resolved` is committed and holds the client package's pins, so no machine resolves a second version of
  swift-nio or the generator. The project names it as its second local package and the `Fichero` target links it, on
  macOS and iOS. Nothing is declared twice: a file is in the package or in the target (#1944; issue to file under this
  milestone). Test (to write): the suite `PackageShapeTests` in the package's test target (the package builds
  and its one product is `FicheroCore`); guard `check_swift_core_boundary` rule 1 (the pins the three files share are equal: both packages' `Package.resolved` and the workspace's
  `fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved`; Step 0.7 first brings the client's file to the workspace's; no file name is in both trees), with a `--self-test`.
  Built: the package, its project wiring and `PackageShapeTests` exist (Tests: fichero/fichero-core/Tests/FicheroCoreTests/PackageShapeTests.swift); `check_swift_core_boundary` rule 1 counts the pins that differ across the three `Package.resolved` files against `PIN_BASELINE` 21, which never rises (Step 0.1 of the pins brings it to 0), with a `--self-test` planting a differing pin (#7513).
- `code-org.core.pins-agree` [GAP] (#8681) — The three `Package.resolved` files (the core package's, the client package's, the workspace's) hold the same version of every pin, so no machine resolves two versions of swift-nio, the generator or the runtime. Today 21 pins differ and `check_swift_core_boundary` rule 1 holds `PIN_BASELINE` 21. Test: the pins case of the boundary guard's pytest, with `PIN_BASELINE` 0.
- `code-org.core.package-tests-build` [GAP] (#8548) — `swift build --build-tests --package-path fichero/fichero-core` succeeds on integration, and a test file of the package that names a type declared only under `fichero/fichero` is refused by the boundary guard (rule 8) before it reaches CI. Today `EngineRestartPolicyTests.swift` fails to build (`EngineProcessControl`, `EmbeddedBackendService`, `EngineLifecycleController`). Test: the boundary guard's pytest, `test_a_package_test_naming_an_app_only_type_is_refused`.
- `code-org.core.settings-match-the-target` [OK] — The package compiles its sources as the `Fichero` target compiles
  them, and its tests as `FicheroTests` compiles them, so a file means the same thing on both sides of a move: sources
  in Swift language mode 6 with no default actor isolation and no upcoming feature the target does not set; tests in
  language mode 5 with `MainActor` default isolation (Swift Testing runs a suite off the main actor otherwise, and a
  synchronous call into main-actor code traps at run time, not at compile time). A function is off the main actor only
  when it is marked so; a comment is not a marking. When the target adopts a feature (`MemberImportVisibility`,
  approachable concurrency), the package adopts it in the same commit (#1944; issue to file). Test (built):
  `check_swift_core_boundary` rule 2 reads `Package.swift` and `project.pbxproj` and fails on a language mode, a
  default isolation or an upcoming feature that differs, with a `--self-test` planting each.
  Built: `check_swift_core_boundary` rule 2 reads `Package.swift` and `project.pbxproj` and fails on a language mode, default isolation or upcoming feature that differs between the sources and `Fichero`, or the tests and `FicheroTests`, with a `--self-test` planting each (#7513). Test: fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py.
- `code-org.core.no-ui-imports` [OK] — No file of the package imports a UI framework, in sources or in tests:
  `SwiftUI`, `AppKit`, `UIKit`, `WebKit`, `PDFKit`, `MapKit`, `QuickLook`, `QuickLookUI`, `Charts`, `AVKit`, `SceneKit`,
  `RealityKit`, `Sparkle`, `AppIntents`. The allowed set is a closed list in the guard, today's measured imports:
  `Foundation`, `Observation`, `OSLog`, `os`, `CoreGraphics`, `Combine`, `CryptoKit`, `Security`, `Network`,
  `UniformTypeIdentifiers`, `SystemConfiguration`, `Darwin`, `simd`, `FicheroAPIClient`, `OpenAPIRuntime`, `HTTPTypes`;
  a new one is added to the list in its own commit with its reason. An `@Observable` store needs `Observation`, never
  `SwiftUI` (#1944; issue to file). Test (built): `check_swift_core_boundary` rule 3, per batch, with a
  `--self-test` planting `import SwiftUI` and an import outside the list.
  Built: rule 3 of `check_swift_core_boundary`, with its `--self-test`. Test: fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py.
- `code-org.core.tests-run-hostless` [PARTIAL] — The package's tests run with `swift test --package-path fichero/fichero-core`:
  no app host, no screen session, no signing, over plain ssh. A test moves with the code it tests, in the same batch,
  and exists once: it leaves `fichero/Tests/Unit` when it enters `Tests/FicheroCoreTests`, with `@testable import
  FicheroCore` as its only change. A test stays hosted when it names a type still in the target, reads the app's source
  text (`AppSource`), or starts an engine (`EngineHarness`); it moves when those are gone (#1944; issue to file). Test
  (to write): the Builder pytest `test_swift_core_rung` (the rung's command has no `xcodebuild`, no `-destination`
  and no `TEST_HOST`); `check_swift_core_boundary` rule 4 (no test file name is in both test trees).
  Built: rule 4 (no test file name in both trees) is built; the rung is `code-org.core.rung`. Test: fichero-builder/tests/test_swift_core_rung.py; a case that names an app-type stays hosted: fichero/Tests/Unit/general/Models/CandidateFitGreyedRowTests.swift. That the package's tests build is `code-org.core.package-tests-build`.
- `code-org.core.rung` [OK] — The builder's check has a rung that runs `swift test` on both Swift packages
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
  Built: `check_tool.swift_core` and the `swift-core` entry of `RUNG_ORDER` in `train.py` run `swift test` of the packages a diff touches, host-less, and journal a `swift-core-time` row per run. Test: fichero-builder/tests/test_swift_core_rung.py.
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
  Built (#8788): the route is `package_only.decide`, computed by `package_only.route_for` in `train.rungs_for` and read by
  `train.names_for`: a package-only train drops the `build` rung, and one whose `swift-core` rung is not named is marked red
  (`Route.red`) and keeps it; a public (or `open`) declaration change or a migration keeps it too. Tests in
  `fichero-builder/tests/test_train_package_only_skips_hosted.py`. Not built: `Route.red` only keeps the `build` rung (`train.names_for`); nothing turns the train red or fails its verdict yet. The build lock and the hosted run are not read
  from the route (`Route.lock`, `Route.hosted` are only tested), so the bullet stays PARTIAL. Limit: a change to a parameter line of a multi-line `public` signature is not seen as a public change.
- `code-org.core.one-import-line` [OK] — A move edits the moved files and nothing that calls them. The target sees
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
  Built: `App/CoreModule.swift` holds the one `@_exported import FicheroCore`, and `check_swift_core_boundary` rule 5 fails unless exactly one file of the app has it, with a `--self-test` planting two and none (#7513); the move tool is `scripts/move_to_core.py`. Test: fichero-server/tests/unit/scripts/test_move_to_core.py; the hosted consumer of a moved type runs unchanged through that one import: fichero/Tests/Unit/general/Models/SegmentEditCommandTests.swift.
- `code-org.core.suite-or-covering-suite` [OK] (#9278) — A file moves into the package only with a test that proves it there: its same-name suite, or, where it has none, a suite named on the command line (`--covered-by <Suite>Tests.swift`) that names the file's primary type and moves in the same batch. A file no moving suite names is refused, with the words "write its suite first". The tool never moves a file on the strength of a suite that stays hosted. Test: `fichero-server/tests/unit/scripts/test_move_to_core.py` (a struct with no same-name suite and a covering suite that names it moves; the same struct with a covering suite that does not name it is refused; with no covering suite it is refused as today).
  Built (#9278): `move_to_core --covered-by <Suite>Tests.swift` finds the file's primary type (the first struct, enum, class, actor or protocol it declares) in the covering suite, which must move in the same batch; a covering suite that stays hosted is refused. The three cases and a fourth for the hosted suite are in `test_move_to_core.py`.
- `code-org.core.move-is-only-a-move` [PARTIAL] — The batch that moves a file into the package changes nothing in it
  but its path, its access words and its imports, and adds no logic to the package. A file with `#if FICHERO_APP_STORE`,
  or any compile condition the package does not define, does not move (`check_swift_core_boundary` rule 7 fails on one under
  `Sources/`): a rule that sorts, filters, counts,
  pages or ranks engine data is not moved, it is filed against the engine. The package is where the app's
  thin layer lives, not a place for work the engine owes (#1944; issue to file). Test (to write):
  `check_swift_core_boundary --since <base>` rule 6: for each file renamed into `fichero/fichero-core/Sources`, the
  diff of its body with access words and import lines removed is empty, with a `--self-test` planting a moved file
  with one changed line.
  Built: rules 6 and 7 of `check_swift_core_boundary`, with their `--self-test`. Tagged [PARTIAL], not [OK], only because `scripts/check_spec_app_evidence.py` wants a Swift test for a line that names the app; the guard is pytest-proved (Step 0.3).
- `code-org.core.closed-once-moved` [PARTIAL] — New logic does not land in the target where the package is its home.
  Per batch, an added Swift file under `fichero/fichero/Models/`, `Services/`, `Views/` or `App/` that imports no UI
  framework, and declares no view type or names none of the target, is red, with the package folder it belongs in (for
  `Views/` and `App/` the engine too, when it is domain logic; #9316); and once a feature folder
  exists under `Sources/FicheroCore/`, an added file for that feature under `Models/` or `Services/` is red whatever it
  imports unless it is the UI half of a split (`Type+SwiftUI.swift` shape, `code-org.core.models-services-import-no-ui`).
  The two ratchets of `Models` and `Services` (355 and 220 loose files) fall with each move and never rise (#1944;
  issue to file). Test (to write): the placement guard's own pytest gains the two cases;
  `check_file_placement --self-test`.
  Built: `check_file_placement --since` judges both cases (a new `Models/` or `Services/` file that imports no UI framework and names no Views/App type; a new file for a feature that has a folder in the package, unless it is `Type+SwiftUI.swift`), with the self-test and pytest cases (#7514); the two ratchets of 355 and 220 files are held by the folder guard. #9316: the same refusal for an added file under `Views/` or `App/` (a view type, or a UI import, keeps it in the app; the packaged-folder case stays `Models/` and `Services/` only), with fixture cases in `fichero-server/tests/unit/scripts/test_check_file_placement.py::test_a_new_view_or_app_file_without_a_ui_framework_or_view_type_goes_into_the_package`. Tagged [PARTIAL] for the same reason as `code-org.core.move-is-only-a-move`.
- `code-org.core.no-upward-names` [PARTIAL] — A file under `Models/` or `Services/` names no type declared under `Views/`
  or `App/`. Today 58 files name 74 view-declared types and 22 name an app-declared one (`LaunchProfile` is one); most
  of those types are not views at all (`ActivityDetails`, `WorkflowStatus`, `SidebarDestination`, `WorkflowBarPolicy`),
  they are shared types written beside the first view that used them, so the fix is to move the declaration to its
  feature folder under `Models/`, or straight into the package, never to copy it. The count is a committed baseline
  that never rises (#1944; issue to file). Test (built): guard `check_swift_layer_direction`, baselined on today's
  80 files, with a `--self-test` planting a model that names a view-declared type; `--list` prints each type with the
  files that name it, most-named first.
- `code-org.core.models-services-import-no-ui` [PARTIAL] — A file under `Models/` or `Services/` imports no UI framework.
  Today 54 do (38 and 16). Where a type needs one for a small part (a `Color`, an `NSImage`, a `Binding`), that part
  goes into an extension file beside the views that use it (`Views/<Feature>/Type+SwiftUI.swift`) and the type itself
  is free to move. The count is a committed baseline that never rises (#1944; issue to file). Test (built):
  `check_swift_layer_direction` rule 2, baselined at 54, with a `--self-test`.
- `code-org.core.second-wave.activity` [GAP] (#7540) — The shared types of `Views/Activity` leave their view files and `ActivityStore` moves into the package. Test: `check_swift_layer_direction` and `check_swift_hostless_share` baselines moved; swift test green in the rung.
- `code-org.core.second-wave.workflow` [GAP] (#8685) — The same for `Views/Workflow` (`WorkflowStore`). Test: `check_swift_layer_direction` and `check_swift_hostless_share` baselines moved; swift test green in the rung.
- `code-org.core.second-wave.sidebar` [GAP] (#8686) — The same for `Views/Sidebar` (`SidebarItem`). Test: `check_swift_layer_direction` and `check_swift_hostless_share` baselines moved; swift test green in the rung.
- `code-org.core.second-wave.rest` [GAP] (#8687) — The same for the remaining view files `check_swift_layer_direction --list` names. Test: `check_swift_layer_direction` and `check_swift_hostless_share` baselines moved; swift test green in the rung.
- `code-org.core.guards-scan-the-package` [PARTIAL] — Every Swift guard that reads `fichero/fichero` reads
  `fichero/fichero-core` too, so a moved file keeps its rules: `check_folder_organization` (the 18-file cap and the
  test mirror, inside the package), `check_dead_files`, `check_swift_one_type_per_file`, `check_file_placement`,
  `check_comment_hygiene`, SwiftLint with the one root config, the per-file lint ratchet, and the guard inputs in
  `harness.toml` (`[check.guard_inputs]`), which name the package so a diff there runs them (#1944; issue to file).
  Test (built): the pytest `test_swift_guards_scan_the_core_package` (the engine's `tests/unit/scripts/`) (each guard, given a
  temp tree with one offending file under the package, reports it).
  Built (#8787): `check_swift_one_type_per_file`, `check_folder_organization`, `check_dead_files` and `check_comment_hygiene` scan `fichero/fichero-core/Sources` too (core keys are prefixed `fichero-core/Sources/`); the pytest `fichero-server/tests/unit/scripts/test_swift_guards_scan_the_core_package.py` proves each one. The test line moved from "to write" to "built" with these guards (manager ruling for this step). Not yet: SwiftLint and the per-file lint ratchet, and the `harness.toml` `[check.guard_inputs]` entries (standing ruling 3 keeps `harness.toml` off this lane, so a core-only diff does not yet run these four guards by its inputs).
- `code-org.core.hostless-share` [PARTIAL] — One number says how far this has gone: the share of Swift unit test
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
  `fichero/fichero-core/Tests/FicheroCoreTests/` (`fichero/fichero-core/Tests/FicheroCoreTests/SelectionGrammarTests.swift` first; its inspector cases that name app-only types run hosted in `fichero/Tests/Unit/general/Models/SelectionGrammarInspectorTests.swift`); the two suites that stay hosted are `fichero/Tests/Unit/general/Models/CanvasArrangementBoundsTests.swift` and `fichero/Tests/Unit/general/Models/ReadySectionsTests.swift` (they go back to the package when their app-only types move in, #8548); the hosted consumer of a moved type, `fichero/Tests/Unit/general/Models/SegmentEditCommandTests.swift`, still runs against it through the app's one import; `CoreTestTags.swift` holds the
  tag the hosted tree's `TestTags.swift` also declares, under a name no test file shares (#8260).
- `code-org.core.cluster-engine-client` [GAP] — The client glue and the small shared rules every other cluster
  names: `Services/APIClient*.swift`, `EngineConfig`, `ChangeStreamTransport`, `LibraryChangeStream`,
  `Models/ObservableDomainStore.swift`, the `*ServiceTypes.swift` wire bundles with no view type in them,
  `Services/StorageResource/`, `ErrorService`, `PersonFacingError`, `ErrorModel.swift`, `InFlightCoalescer`,
  `ImageFetchGate`, `CoalescingSaveRunner`, `AnyCodable`, and the engine-lifetime policies (`EmbeddedEngineVersionCheck`,
  `TerminationDeadlinePolicy`, `UDSSocketProbe`, `SandboxEnvironment`); about 35 files, 19 same-name test files.
  The scan says the first try stops on three pairing files it names; they ride with this cluster (#1944; issue to
  file). Test (to write): the moved test files under fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/
  (`InFlightCoalescerTests.swift`, `PersonFacingErrorTests.swift`).
  Built so far (#9272): `InFlightCoalescer`, `PersonFacingError`, `ErrorModel`, `ErrorService`, `CoalescingSaveRunner`, `LogExport`,
  `PerfWorkload`, `LibraryLevel`, `MultiuserSwitchWords` and their nine suites are in the package under `EngineClient/`; `APIClient*.swift` and the rest wait.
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
- `code-org.core.cluster-actions` [PARTIAL] — Actions, automation, chains and chat: `Services/Action*.swift`,
  `Models/Action*.swift`, `Services/Automation*.swift`, `Services/Chain*.swift`, `Models/Chain*.swift`,
  `Services/Batch*.swift`, `Models/BatchStore.swift`, the workflow wire types with no view type in them,
  `ChatService*`, `ConversationService`, `IntegrationsService*`, `ModelService*`, `SavedSearchService*`; about 44
  files, 13 same-name test files (#1944; issue to file). Test (to write): the moved test files under
  fichero/fichero-core/Tests/FicheroCoreTests/Actions/ (`ChainLoadRetryTests.swift`).
  Built (#9274, part 1): `AutomationServiceTypes`, `IntegrationsServiceTypes`, `WorkflowToolTypes` and `ChainLoadRetry` with their
  same-name suites are in `Sources/FicheroCore/Actions/` (one type per file under `Automation/`, `Integrations/`, `Tools/`)
  and `Tests/FicheroCoreTests/Actions/`; `WorkflowChain` (part 2) and the rest of the cluster are open.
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

### I. The engine client: a design review (ruled by the manager, 2026-12-27; written 2026-12-10)

> **Status: RULED (manager 2026-12-27, see Decisions).** A review asked for on 2026-12-10: is there now a better way for the app to reach Fichero
> Server than the generated client chosen a year ago. Nothing in this section is a behaviour yet and no acceptance line
> of sections A to H changes. The bar is today's design, which works. The five questions at the end each carry a
> recommended answer, and the recommended answers are the rulings.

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

### J. The Fichero Server package: one package per area, thin routers (surface review 2026-12-10; ruled by the manager 2026-12-27)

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

- `code-org.layers.routers-are-thin` [PARTIAL] — A module under `api/routes/` holds route functions and their request and
  answer shapes, and calls its area's package; it defines no audited action. Counted, not yet refused: 481 actions are
  defined in routers on 2026-12-27 (baseline of Step 6.1). Test (built): `check_engine_package_layout` counts `@action` definitions under
  `api/routes/` against a baseline that only falls (#2566, #2569).
- `code-org.layers.nothing-imports-routes` [PARTIAL] — No module outside `api/` imports from `api`, at the top of the
  module or inside a function: a service never depends on a router. The review counted 53 such modules; a scan of
  every import statement counts 57 today. Test (built): `check_engine_package_layout` counts them against a
  baseline that only falls (#2566).
- `code-org.layers.no-private-names-across-routers` [PARTIAL] — No router imports a name with a leading underscore from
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
- `code-org.layers.services-own-what-they-share.readings` [GAP] (#7543) — The readings routers (`segment_readings`, `reading_orders`) export nothing a module outside `api/` imports. Test: the `outside-importers` count of `check_engine_package_layout` lowered.
- `code-org.layers.actions-live-with-their-area.segments` [GAP] (#7544) — The `segments` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.actions-live-with-their-area.documents` [GAP] (#8689) — The `documents` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.actions-live-with-their-area.recipes` [GAP] (#8690) — The `recipes` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.actions-live-with-their-area.activity` [GAP] (#8691) — The `activity` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.actions-live-with-their-area.entities` [GAP] (#8692) — The `entities` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.actions-live-with-their-area.search` [GAP] (#8693) — The `search` router defines no audited action; its actions live in the area package. Test: scripts/check_openapi_route_set_current.py; the `actions-in-routers` count lowered.
- `code-org.layers.database-by-area` [GAP] — The one `Database` class is assembled from one mixin module per area
  beside the embedding mixin that exists (one each for segments, documents, knowledge and jobs, under `db/`); the
  search result classes at the top of `db/__init__.py` go to `search/`; `db/__init__.py`, `llm/__init__.py` and
  `models/__init__.py` re-export and hold no logic, as `code-org.size.python-file` already says of a package
  `__init__`. Acceptance: each of the three is under 200 lines and every importer's line is unchanged. Test:
  `check_python_file_size_ratchet` lowered for the three modules (#2566).
- `code-org.layers.database-search-classes` [GAP] (#7545) — The search result classes at the top of `db/__init__.py` live in `search/`. Part of `code-org.layers.database-by-area`; the importers' lines are unchanged and the `Database` method names are the same set before and after. Test (to write): `test_database_method_names_are_unchanged` and the size ratchet (Step 6.5).
- `code-org.layers.database-segments-mixin` [GAP] (#8797) — The `Database` methods of the segments area are one mixin module under `db/`. Part of `code-org.layers.database-by-area`; the importers' lines are unchanged and the `Database` method names are the same set before and after. Test (to write): `test_database_method_names_are_unchanged` and the size ratchet (Step 6.15).
- `code-org.layers.database-documents-mixin` [GAP] (#8797) — The `Database` methods of the documents area are one mixin module under `db/`. Part of `code-org.layers.database-by-area`; the importers' lines are unchanged and the `Database` method names are the same set before and after. Test (to write): `test_database_method_names_are_unchanged` and the size ratchet (Step 6.16).
- `code-org.layers.database-knowledge-mixin` [GAP] (#8797) — The `Database` methods of the knowledge area are one mixin module under `db/`. Part of `code-org.layers.database-by-area`; the importers' lines are unchanged and the `Database` method names are the same set before and after. Test (to write): `test_database_method_names_are_unchanged` and the size ratchet (Step 6.17).
- `code-org.layers.llm-init-reexports` [GAP] (#8772) — `llm/__init__.py` re-exports and holds no logic: under 200 lines, every importer's line unchanged. Test: the size ratchet with its baseline entry deleted (Step 6.19).
- `code-org.layers.models-init-reexports` [GAP] (#8773) — `models/__init__.py` re-exports and holds no logic: under 200 lines, every importer's line unchanged. Test: the size ratchet with its baseline entry deleted (Step 6.20).
- `code-org.layers.one-package-per-area` [GAP] — Each area's logic is one package, `fichero_server/<area>/`: its
  actions, its services, and the records that are only its own. `execution/jobs.py` (the scheduler, the kind
  registry, the lanes and the job record, four concerns) and the activity modules of `workflows/` become `activity/`;
  library sync becomes part of `sharing/`. `db/`, `core/`, `security/`, `actions/`, `models/` and `observability/`
  stay as packages every area uses. A package of two modules (`books/`, `citations/`, `editorial/`, `retrieval/`)
  joins its area when that area's package is made, not before. Step 6.6 makes `activity/` and `sharing/`; the guard baselines today's packages, and the others (`sources/`, `readings/`, `explore/`, `export/`, `research/`, `integrations/`, `ai/`) arrive with Steps 6.9 to 6.14 as each area's code moves in. Acceptance: `check_engine_package_layout` lists the
  fifteen area packages and the shared ones and refuses any other new package. Test (to write): that rule of
  `check_engine_package_layout` (#2566).
- `code-org.layers.package-import-table` [GAP] (#8774) — A table says which `fichero_server/` package may import which; `check_engine_package_layout` counts imports off the table and the count only falls. The leaves (`mcp`, `resources`, `search`, `citations`, `editorial`, `integrations`, `observability`, `books`) are pinned at zero; `core`, `models`, `db` and `security` import nothing above them, which breaks the cycles. Decision of 2026-12-19. Acceptance: the guard and its baseline. Test (to write): `test_check_engine_package_layout.py` (Step 6.21).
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
  come after the removals, and `check_vulture_ratchet` (Step 1.8) finds the rest.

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

How the steps are worked (rewritten 2026-12-27 for the wave model of #8649; the issues are sub-issues of #8680). A wave is the open steps with the same first number; the steps of a wave touch different files, and where two of them must edit one file the later one names the earlier in `After:`. Wave N+1 starts when wave N has landed; no step names a step of a later wave. The milestone is worked beside the feature lanes and no step may hold a feature lane up.

- A move step is one batch of pure moves (`git mv`, access words, imports): no behaviour edit rides with it, so it is reviewed as a move and a red after it is a red of the move.
- Before a move the lane reads the open lane branches on origin. A file an open lane has changed since its base is left out of the batch and named in the step's issue; it moves in the next batch after that lane lands. A cluster is never held for one file.
- A batch moves at most about 50 files and is rebased on integration the hour it is sent to the check.
- A guard step lands its guard with today's count as its baseline in one batch; lowering a count is never part of the batch that adds the guard. A step that moves files lowers the integers of the baselines it falls under in the same batch (`harness.toml` `auto` rule `baseline-ints-only-lowered`); that is not an edit of "the file" for the purpose of `After:`, a new guard's line in `harness.toml` `[check.guard_inputs]` is.
- A Swift file bound for the core module (named by a cluster of Stage 4) is left out of the tree steps 5.5, 5.6 and 5.7, which run after Stage 5 so that a file the second scan names is not first filed under `Models/<Feature>/`: it moves once, in its cluster.
- Order against `architecture/data-layer.md` (milestone 04, #8679), whose steps edit the same engine files: Stage 6 steps 6.5, 6.8, 6.10, 6.13 and 6.15 to 6.20, and Step 2.7 for the `db` modules `app` and `embeddings` and the `llm` module `kraken_runtime`, start only when data-layer waves 1 to 3 have landed; Step 4.1 moves `TerminationDeadlinePolicy` after data-layer Step 1.10; Step 0.6 lands before data-layer Step 1.3; Step 2.2 moves `startup_warnings.py` and `sync_folder.py` after data-layer Steps 1.14 and 4.13. A data-layer AST guard that named a split file by path is re-pointed in the same batch.
- A step whose Done-when is a lowered count states its target integer, read from the guard's `--list` on the day the issue is groomed (for example 6.3: `outside-importers` from 119 to N); a step over many files (2.3, 2.4, 2.7, 6.9, 6.14) is groomed into one issue per folder, module, feature or router folder, each with its file list.
- Stage 6 (section J) comes after Stage 0 and after the removal batches of `architecture/server-api.md`. Its wave starts when the independent review of section J is on #8680 (see Decisions).

### Stage 0 — the Swift core module: the ground (first; owner 2026-12-06)

#### Step 0.1 — the host-less rung, on the package that exists (#7318, #7512 closed)
- Behaviours: `code-org.core.rung`
- Files: fichero-builder/fichero_builder/check_tool.py, fichero-builder/fichero_builder/train.py, fichero-builder/fichero_builder/swift_core_timing.py, fichero-builder/tests/test_swift_core_rung.py
- Done when: `test_swift_core_rung`, `test_an_env_red_swift_core_row_carries_what_the_test_run_printed_after_its_build_not_the_build`
- Tests: `test_swift_core_rung`, `test_an_env_red_swift_core_row_carries_what_the_test_run_printed_after_its_build_not_the_build`
- State: built (`check_tool.swift_core`, the `swift-core` entry of `RUNG_ORDER`, a `swift-core-time` journal row per package run). The one piece the issue named and did not do, bringing the three `Package.resolved` files to one set of pins, is Step 0.7. Verified on `4f5ad8d595`: `fichero-builder/tests/test_swift_core_rung.py`, 16 passed (landed by `fa9d8d8777` and `cec7a8b46c`, #7513); the Builder's step for #9127 needed no code change.
Tests: <fichero-builder/tests/test_swift_core_rung.py>

#### Step 0.2 — the package, the move tool and the first cluster (#7319, closed as a duplicate of #7513)
- Behaviours: `code-org.core.package`, `code-org.core.settings-match-the-target`, `code-org.core.one-import-line`, `code-org.core.tests-run-hostless`, `code-org.core.cluster-first-leaves`
- Files: fichero/fichero-core/Package.swift, fichero/fichero-core/Sources/FicheroCore/, fichero/fichero/App/CoreModule.swift, scripts/move_to_core.py
- Done when: `PackageShapeTests` (the suite), `test_move_to_core`, `check_swift_core_boundary --self-test`
- Tests: `PackageShapeTests` (the suite), `test_move_to_core`, `check_swift_core_boundary --self-test`
- State: built (#7513 closed 2026-12-27): the package (`45e5ee88b5`), `App/CoreModule.swift` with the one `@_exported import FicheroCore`, `scripts/move_to_core.py` with `test_move_to_core.py`, 27 source files and 18 test files under the package, `PackageShapeTests` at `fichero/fichero-core/Tests/FicheroCoreTests/PackageShapeTests.swift:5`. What was left of the issue's tests is Steps 0.6 and 0.7.
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/PackageShapeTests.swift>, <fichero-server/tests/unit/scripts/test_move_to_core.py>

#### Step 0.3 — every Swift guard reads the core package too (#7514)
- Behaviours: `code-org.core.guards-scan-the-package`, `code-org.core.move-is-only-a-move`, `code-org.core.closed-once-moved`
- Files: scripts/check_swift_one_type_per_file.py, scripts/check_folder_organization.py, scripts/check_dead_files.py, scripts/check_comment_hygiene.py, harness.toml (`[check.guard_inputs]` of those four guards), <fichero-server/tests/unit/scripts/test_swift_guards_scan_the_core_package.py>
- Done when: `test_swift_guards_scan_the_core_package` (each of the four guards, given a temp tree with one offending file under `fichero/fichero-core/Sources`, reports it)
- Tests: `test_swift_guards_scan_the_core_package` (each of the four guards, given a temp tree with one offending file under `fichero/fichero-core/Sources`, reports it)
- State: the boundary guard, its pytest and the two closed-once-moved cases of `check_file_placement` are built (#7514, `475ee6e`, `884042c`); the four guards named above scan `fichero/fichero` only (`SWIFT_ROOT` in `check_swift_one_type_per_file.py`).
Tests: <fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py>

#### Step 0.4 — the measure and the two direction ratchets (#7321, closed)
- Behaviours: `code-org.core.hostless-share`, `code-org.core.no-upward-names`
- Files: scripts/check_swift_hostless_share.py, scripts/check_swift_layer_direction.py
- Done when: `check_swift_hostless_share --self-test`, `check_swift_layer_direction --self-test`
- Tests: `check_swift_hostless_share --self-test`, `check_swift_layer_direction --self-test`
- State: built; on 2026-12-27 the first prints `327 of 9937 (3.2 in 100, baseline 1.5)`, the second `upward-name files 81, ui-import files 53`, both at their baselines.
Tests: <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>, <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 0.5 — a package-only train skips the hosted run (#7516)
- Behaviours: `code-org.core.train-skips-hosted`
- Files: `package_only.py` in fichero-builder/fichero_builder/ (new: the package-only decision; `check_tool.py` and `train.py` are held exactly by the size ratchet and only call it), fichero-builder/fichero_builder/train.py, fichero-builder/fichero_builder/check_tool.py, <fichero-builder/tests/test_train_package_only_skips_hosted.py>
- Done when: `test_package_only_train_runs_swift_test_with_no_build_and_no_hosted_run`, `test_public_interface_change_adds_the_compile_only_build_for_testing`, `test_a_migration_commit_adds_the_compile_only_build_for_testing`, `test_a_mixed_train_keeps_the_hosted_run`, `test_a_package_only_train_with_no_swift_core_result_is_red`
- Tests: `test_package_only_train_runs_swift_test_with_no_build_and_no_hosted_run`, `test_public_interface_change_adds_the_compile_only_build_for_testing`, `test_a_migration_commit_adds_the_compile_only_build_for_testing`, `test_a_mixed_train_keeps_the_hosted_run`, `test_a_package_only_train_with_no_swift_core_result_is_red`
- State: only the spec sentence landed (`692fad1`); no code decides a package-only train (`git grep package-only fichero-builder` is empty).
Tests: <fichero-builder/tests/test_swift_core_rung.py>

#### Step 0.6 — the package's tests build, and a guard keeps them building (#8548)
- Behaviours: `code-org.core.package-tests-build`
- Files: fichero/fichero-core/Tests/FicheroCoreTests/EngineRestartPolicyTests.swift, <fichero/Tests/Unit/general/Services/EngineLifecycleControllerRestartTests.swift> (the type is in `Services/`, so the mirror rule puts its test there), scripts/add-swift-file.rb (registers the new hosted test), scripts/check_swift_hostless_share.py (the baseline raised from 15 to the measured 32 per mille), scripts/check_swift_core_boundary.py, fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py
- Done when: `swift test --package-path fichero/fichero-core` green (the `swift-core` row), `test_a_package_test_naming_an_app_only_type_is_refused` (new rule 8 of `check_swift_core_boundary`: a test file under the package names no type declared only under `fichero/fichero`), `check_swift_hostless_share` baseline 32
- Tests: `swift test --package-path fichero/fichero-core` green (the `swift-core` row), `test_a_package_test_naming_an_app_only_type_is_refused` (new rule 8 of `check_swift_core_boundary`: a test file under the package names no type declared only under `fichero/fichero`), `check_swift_hostless_share` baseline 32
- State: confirmed red on 2026-12-27: `swift build --build-tests --package-path fichero/fichero-core` fails in `EngineRestartPolicyTests.swift:100-113` (`EngineProcessControl`, `EmbeddedBackendService`, `EngineLifecycleController` are app types). Two earlier cases of the same cause were moved out (`16e38a8b67`, `83df18371a`) and CI now builds the package tests; nothing stops the next one before CI.
Tests: <fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py>

#### Step 0.7 — the three Package.resolved files agree (pin baseline to 0) (#8681)
- Behaviours: `code-org.core.pins-agree`
- Files: fichero/fichero-core/Package.resolved, fichero/fichero-api-client/Package.resolved, fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved, scripts/check_swift_core_boundary.py
- After: Step 0.6
- Depends on: 0.6
- Done when: `check_swift_core_boundary` with `PIN_BASELINE = 0` reports 0 differing pins, `test_check_swift_core_boundary.py` (the pins case)
- Tests: `check_swift_core_boundary` with `PIN_BASELINE = 0` reports 0 differing pins, `test_check_swift_core_boundary.py` (the pins case)
- State: 21 pins differ on 2026-12-27 (`openapikit` 3.9.0 / 3.9.0 / 6.2.0, `async-http-client` 1.35.0 / 1.35.0 / 1.36.1, `swift-argument-parser` 1.7.0 / 1.7.0 / 1.8.2 …); the guard holds `PIN_BASELINE = 21`. Step 0.1 of #7512 closed without bringing them to one set.
Tests: <fichero-server/tests/unit/scripts/test_check_swift_core_boundary.py>

#### Step 0.8 — the move tool accepts a file whose type a moving suite names (#9278)
- Behaviours: `code-org.core.suite-or-covering-suite`
- Files: scripts/move_to_core.py, fichero-server/tests/unit/scripts/test_move_to_core.py, docs/contributor_manual/specs/harness/code-organization.md
- After: Step 0.6
- Done when: the three cases of `test_move_to_core.py` named in the bullet; `move_to_core.py --check` on a file with no same-name suite and no `--covered-by` still exits 1
- Tests: the three cases of `test_move_to_core.py` named in the bullet
- State: built (#9278): `move_to_core.py` takes `--covered-by`; `test_move_to_core.py` 15 passed (the three cases, a fourth for a covering suite that stays hosted, and the eleven existing cases unchanged)
Tests: <fichero-server/tests/unit/scripts/test_move_to_core.py>

### Stage 1 — guards first, then the tree

#### Step 1.0 — placement checked on every batch (#7517, closed)
- Behaviours: `code-org.enforce.per-batch-placement`
- Files: scripts/check_file_placement.py, harness.toml (`since_guards`)
- Done when: `check_file_placement --self-test`, `test_check_file_placement.py`, `fichero-builder/tests/test_guard_inputs.py`
- Tests: `check_file_placement --self-test`, `test_check_file_placement.py`, `fichero-builder/tests/test_guard_inputs.py`
- State: built.

#### Step 1.1 — the engine layout and root guards (#7518, closed)
- Behaviours: `code-org.folders.root`
- Files: scripts/check_file_placement.py (the root rule), scripts/check_engine_package_layout.py (the three layer counts)
- Done when: `check_file_placement --self-test`, `check_engine_package_layout --self-test`
- Tests: `check_file_placement --self-test`, `check_engine_package_layout --self-test`
- State: built. There is no `check_repo_root` script: the root rule is in `check_file_placement`; the earlier name in this step was wrong.
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>, <fichero-server/tests/unit/scripts/test_check_file_placement.py>

#### Step 1.2 — the Swift file guard (#7519, closed)
- Behaviours: `code-org.naming.swift-file-is-type`, `code-org.folders.swift-view-local-state`, `code-org.folders.swift-test-mirror`
- Files: scripts/check_swift_one_type_per_file.py, scripts/check_folder_organization.py
- Done when: `test_check_swift_one_type_per_file.py`, `test_check_folder_organization.py`
- Tests: `test_check_swift_one_type_per_file.py`, `test_check_folder_organization.py`
- State: built.
Tests: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py, fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 1.3 — the Swift compiler-warning ratchet counts two buckets (#7520)
- Behaviours: `code-org.ratchet.swift-compiler-warnings`
- Files: scripts/check_xcode_warning_ratchet.py, fichero-server/tests/unit/scripts/test_check_xcode_warning_ratchet.py
- Done when: `test_a_warning_under_a_build_tool_plugin_folder_is_counted_in_the_generated_bucket`, `test_the_hand_written_bucket_is_held_apart_from_the_generated_one`
- Tests: `test_a_warning_under_a_build_tool_plugin_folder_is_counted_in_the_generated_bucket`, `test_the_hand_written_bucket_is_held_apart_from_the_generated_one`
- State: the ratchet exists as `scripts/check_xcode_warning_ratchet.py` (#6610): per-kind counts per platform from a result bundle, baseline `scripts/xcode_warning_baseline.json` (both platforms empty today), run as the build rung's post-step (`check_tool.py:1998`). What is not built is the two buckets. This step does not add a second script (Decided, manager 2026-12-27).
Tests: <fichero-server/tests/unit/scripts/test_check_xcode_warning_ratchet.py>

#### Step 1.4 — the generator range cap (#6608, #7521)
- Behaviours: `code-org.ratchet.generated-warnings-fixed-at-source`
- Files: scripts/check_xcode_warning_ratchet.py, fichero-server/tests/unit/scripts/test_check_xcode_warning_ratchet.py
- After: Step 1.3
- Depends on: 1.3
- Done when: `GeneratorRangeCapTests` (built), `test_a_generated_bucket_baseline_entry_without_an_upstream_reference_is_refused`
- Tests: `GeneratorRangeCapTests` (built), `test_a_generated_bucket_baseline_entry_without_an_upstream_reference_is_refused`
- State: the `Package.swift` cap (`"1.6.0"..<"1.13.0"`, line 21) and the `Package.resolved` pin (1.10.3) are in place and `GeneratorRangeCapTests` asserts both; the generated-bucket rule waits on Step 1.3.
Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests/GeneratorRangeCapTests.swift

#### Step 1.5 — dead code out (#6606, #7522, closed)
- Behaviours: `code-org.dead.test-only-code`
- Files: scripts/check_dead_files.py, scripts/_check_floor.py
- Done when: `test_check_dead_files.py`, `test_check_floor.py`
- Tests: `test_check_dead_files.py`, `test_check_floor.py`
- State: built; S5 deleted five of the six types with their tests.
Tests: fichero-server/tests/unit/scripts/test_check_dead_files.py, <fichero-server/tests/unit/scripts/test_check_floor.py>

#### Step 1.6 — every fixture has a provenance note (#8187, #8603 closed)
- Behaviours: `code-org.folders.fixture-provenance`
- Files: scripts/check_fixture_provenance.py
- Done when: `test_check_fixture_provenance_8187.py`, `scripts/check_fixture_provenance.py` on the real tree (prints `ok`)
- Tests: `test_check_fixture_provenance_8187.py`, `scripts/check_fixture_provenance.py` on the real tree (prints `ok`)
- State: built (`e665671f7c`, 10 `PROVENANCE.md`). The guards rung runs every `scripts/check_*.py` that `guard_skip` does not name (`harness.toml` `guard_glob`), so it is wired.
Tests: fichero-server/tests/unit/scripts/test_check_fixture_provenance_8187.py

#### Step 1.7 — the pyright ratchet (#8682)
- Behaviours: `code-org.ratchet.python-type-warnings`
- Files: <scripts/check_pyright_ratchet.py>, scripts/pyright_baseline.json, pyrightconfig.json, harness.toml (`guard_skip`, `[check.guard_inputs]`), <fichero-server/tests/unit/scripts/test_check_pyright_ratchet.py>
- Done when: `check_pyright_ratchet --self-test`, `test_check_pyright_ratchet.py`
- Tests: `check_pyright_ratchet --self-test`, `test_check_pyright_ratchet.py`
- State: no pyright or mypy in the repo; nightly first (whole tree, minutes), so the guard is named in `guard_skip`.
Tests: <fichero-server/tests/unit/scripts/test_check_pyright_ratchet.py>

#### Step 1.8 — the vulture ratchet (#8683)
- Behaviours: `code-org.dead.no-unused-python`
- Files: <scripts/check_vulture_ratchet.py>, scripts/vulture_baseline.json, harness.toml (`[check.guard_inputs]`), <fichero-server/tests/unit/scripts/test_check_vulture_ratchet.py>
- After: Step 1.7
- Depends on: 1.7
- Done when: `check_vulture_ratchet --self-test`, `test_check_vulture_ratchet.py`
- Tests: `check_vulture_ratchet --self-test`, `test_check_vulture_ratchet.py`
- State: per batch (seconds), so not in `guard_skip`; `media/image_prep_samples.py` (a documented `python -m` tool, no importer) takes a waiver with its reason (`code-org.dead.waiver`).
Tests: <fichero-server/tests/unit/scripts/test_check_vulture_ratchet.py>

#### Step 1.9 — the periphery ratchet (#8684)
- Behaviours: `code-org.dead.no-unused-files-swift`
- Files: <scripts/check_periphery_ratchet.py>, scripts/periphery_baseline.json, harness.toml (`guard_skip`, `[check.guard_inputs]`), <fichero-server/tests/unit/scripts/test_check_periphery_ratchet.py>
- After: Step 1.8
- Depends on: 1.8
- Done when: `check_periphery_ratchet --self-test`, `test_check_periphery_ratchet.py`
- Tests: `check_periphery_ratchet --self-test`, `test_check_periphery_ratchet.py`
- State: nightly, whole project; the 16 `check_dead_files.py` candidates (5 of them extension-only false positives) stay in `check_dead_files.py` until this guard has run green a week.
Tests: <fichero-server/tests/unit/scripts/test_check_periphery_ratchet.py>

#### Step 1.10 — a guard imports only the stdlib and its two helpers (#8767)
- Behaviours: `code-org.folders.scripts-vs-package`
- Files: scripts/check_file_placement.py (the rule), <fichero-server/tests/unit/scripts/test_check_file_placement.py>
- Done when: `test_a_guard_importing_the_engine_or_a_third_party_package_is_refused` (a planted `scripts/check_*.py` importing `fichero_server` is red; `_scan_files.py` and its second helper are allowed), `check_file_placement --self-test`
- Tests: `test_a_guard_importing_the_engine_or_a_third_party_package_is_refused`, `check_file_placement --self-test`
Tests: <fichero-server/tests/unit/scripts/test_check_file_placement.py>

### Stage 2 — the tree (one review batch per step; the review names the files)

#### Step 2.1 — shims out of `api/routes` (#6605, #7523, closed)
- Behaviours: `code-org.folders.python-no-shim-modules`
- Files: fichero-server/src/fichero_server/api/routes/
- Done when: `scripts/check_openapi_route_set_current.py`, `test_routes_kg_reset_removed.py`
- Tests: `scripts/check_openapi_route_set_current.py`, `test_routes_kg_reset_removed.py`
- State: built; no alias module is left under `api/routes/`. Six alias modules remain under `workflows/` and are baselined in `check_file_placement` `KNOWN_VIOLATIONS`; they are the Builder's modules (`jail`, `policy_hook`, `brief_tool`, `start_tool`, `check_tool`, `land_tool`) and go with the dev-workflows spec, not here.
Tests: scripts/check_openapi_route_set_current.py, fichero-server/tests/unit/api/test_routes_kg_reset_removed.py

#### Step 2.2 — loose engine modules into packages (#7524)
- Behaviours: `code-org.folders.python-packages`
- Files: the 18 modules at `fichero-server/src/fichero_server/` (`_pdfium_probe`, `bookmarks`, `canvas_picture`, `catalogue_sheet`, `errors`, `export_service`, `feast_days`, `histdate`, `image_op_job`, `kept_export`, `page_export`, `sharing_host_file`, `spatial_arrange`, `split_carry`, `startup_warnings`, `sync_folder`, `tool_context`, `verification_targets`) and each importer, scripts/check_file_placement.py (`KNOWN_VIOLATIONS`)
- Done when: `check_file_placement` whole-tree with the `[engine package root]` entry deleted, `scripts/check_openapi_route_set_current.py`
- Tests: `check_file_placement` whole-tree with the `[engine package root]` entry deleted, `scripts/check_openapi_route_set_current.py`
- State: 18 loose; the entry `fichero-server/src/fichero_server  [engine package root]: 18` is the baseline, and a new one is refused today. One batch of about six modules at a time, each into the package of its area (section J's list of areas).
Tests: <fichero-server/tests/unit/scripts/test_check_file_placement.py>

#### Step 2.3 — Python test folders renamed to their packages (#7525)
- Behaviours: `code-org.folders.python-test-mirror`, `code-org.naming.python-tests`
- Files: fichero-server/tests/unit/jobs/, fichero-server/tests/unit/kg/, fichero-server/tests/unit/transport/, fichero-server/tests/unit/export/, fichero-server/tests/unit/check/, fichero-server/tests/unit/harness/, fichero-server/tests/unit/seams/, fichero-server/tests/unit/activity/, fichero-server/tests/unit/packaging/, the loose `fichero-server/tests/unit/test_*.py`, scripts/check_file_placement.py (`KNOWN_VIOLATIONS`)
- After: Step 2.2
- Depends on: 2.2
- Done when: `check_file_placement` whole-tree with the `[tests]` entries deleted (today 22, 2, 2, 11, 11, 1, 128, 24, 1, 28 files), `check_file_placement` refuses `test_<digits>_*.py` and `test_6085_one_listing.py` is renamed
- Tests: `check_file_placement` whole-tree with the `[tests]` entries deleted (today 22, 2, 2, 11, 11, 1, 128, 24, 1, 28 files), `check_file_placement` refuses `test_<digits>_*.py` and `test_6085_one_listing.py` is renamed
- State: the mirror rule is built in `check_file_placement` (not `check_engine_package_layout`, which holds only the three layer counts); the debt is the `[tests]` entries.
Tests: <fichero-server/tests/unit/scripts/test_check_file_placement.py>

#### Step 2.7 — the oversized engine modules split (#7529)
- Behaviours: `code-org.size.python-split`
- Files: the modules over 1,500 lines `check_python_file_size_ratchet --list` names, except the six that Stage 6 owns (`db/__init__.py`, `llm/__init__.py`, `models/__init__.py`, `execution/jobs.py`, `api/main.py` and every module under `api/routes/`), scripts/check_python_file_size_ratchet_baseline.json
- After: Step 2.2
- Depends on: 2.2
- Done when: `scripts/check_openapi_route_set_current.py`, `test_check_python_file_size_ratchet.py`, the baseline lowered per module
- Tests: `scripts/check_openapi_route_set_current.py`, `test_check_python_file_size_ratchet.py`, the baseline lowered per module
- State: one module a batch (review lanes P4); the size ratchet exists (`ok: over-line 52, init-logic 5` on 2026-12-27).
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py, <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

### Stage 3 — duplicate and dead code (review of 2026-11-30)

The counts first, so nothing rises while the review's removal batches lower it.

#### Step 3.1 — dead Swift declarations are counted (#7530)
- Behaviours: `code-org.dead.swift-declarations-counted`
- Files: <scripts/check_swift_dead_declarations_ratchet.py>, scripts/swift_dead_declarations_baseline.json, harness.toml (`[check.guard_inputs]`), <fichero-server/tests/unit/scripts/test_check_swift_dead_declarations_ratchet.py>
- After: Step 1.9
- Depends on: 1.9
- Done when: `check_swift_dead_declarations_ratchet --self-test`, `test_check_swift_dead_declarations_ratchet.py`
- Tests: `check_swift_dead_declarations_ratchet --self-test`, `test_check_swift_dead_declarations_ratchet.py`
- State: reads the periphery report of Step 1.9; no second tool.
Tests: <fichero-server/tests/unit/scripts/test_check_swift_dead_declarations_ratchet.py>

#### Step 3.2 — flags have readers, functions exist once (#7531, closed)
- Behaviours: `code-org.dup.flag-has-a-reader-and-an-end`, `code-org.dup.no-second-copy-of-a-function`
- Files: scripts/check_feature_flags_have_readers.py, scripts/check_duplicate_functions_ratchet.py
- Done when: `check_feature_flags_have_readers --self-test`, `check_duplicate_functions_ratchet --self-test`
- Tests: `check_feature_flags_have_readers --self-test`, `check_duplicate_functions_ratchet --self-test`
- State: built; the shape match and the name-blind report of the second guard are not (kept as the `[PARTIAL]` of `code-org.dup.no-second-copy-of-a-function`, no step: the exact-copy count is the measure that matters).
Tests: <fichero-server/tests/unit/scripts/test_check_feature_flags_have_readers.py>, <fichero-server/tests/unit/scripts/test_check_duplicate_functions_ratchet.py>

#### Step 3.3 — a route names its caller (#7532)
- Behaviours: `code-org.dead.route-names-its-caller`
- Files: scripts/check_endpoint_coverage_matrix.py, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Done when: `test_a_route_with_no_hand_written_caller_is_counted_as_generated_surface_only`, the count and its baseline printed by `check_endpoint_coverage_matrix` and gating nothing
- Tests: `test_a_route_with_no_hand_written_caller_is_counted_as_generated_surface_only`, the count and its baseline printed by `check_endpoint_coverage_matrix` and gating nothing
- State: Decided (manager 2026-12-27): a generated CLI command or MCP tool counts as a caller for now; the step only reports the count. Removing a route is a separate issue per route group, filed from the count.
Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py

#### Step 3.4 — the monthly dead and duplicate numbers; tests-only code counted in both trees (#8694)
- Behaviours: `code-org.review.monthly-numbers`, `code-org.dead.tests-only-counted-in-both-trees`
- Files: <scripts/review_dead_code.py>, scripts/dead_code_review_baseline.json, harness.toml (`[check.guard_inputs]`), <fichero-server/tests/unit/scripts/test_review_dead_code.py>
- After: Step 3.1
- Depends on: 3.1
- Done when: `test_a_function_only_a_test_calls_is_reported_as_tests_only`, `test_a_waived_function_is_not_reported`
- Tests: `test_a_function_only_a_test_calls_is_reported_as_tests_only`, `test_a_waived_function_is_not_reported`
Tests: <fichero-server/tests/unit/scripts/test_review_dead_code.py>

#### Step 3.5 — a waiver names its issue (#8695)
- Behaviours: `code-org.dead.waiver`
- Files: scripts/check_dead_files.py, scripts/_check_floor.py, fichero-server/tests/unit/scripts/test_check_dead_files.py
- Done when: `test_main_refuses_a_waiver_with_no_issue_number`, the two `check_dead_files.py` entries with no `#NNNN` given one
- Tests: `test_main_refuses_a_waiver_with_no_issue_number`, the two `check_dead_files.py` entries with no `#NNNN` given one
Tests: fichero-server/tests/unit/scripts/test_check_dead_files.py

### Stage 4 — clusters into the core module (leaves first; one batch of pure moves per step)

Each step is the script `move_to_core` over the files its behaviour names, less any file an open lane has changed. The order is by what names what: the client glue is named by every later cluster. Counts are the scan's of 2026-12-06. A step lowers the `Models` and `Services` loose-file integers of `check_folder_organization.py` by the files it moved and edits no other baseline; the measured share of `check_swift_hostless_share` (15 per mille in the baseline, 32 measured) is raised in Step 0.6 to what it measures, and each step of Stages 4 and 5 raises it again to its own measure; the `auto` rule covers lowered integers only, so a raised share is allowed for this one constant. Parallel Stage 4 steps lower the same two integers of `check_folder_organization.py` each by its own count, never by an absolute number read before a sibling landed.

#### Step 4.1 — the engine client and shared rules (#7533)
- Behaviours: `code-org.core.cluster-engine-client`
- Files: fichero/fichero/Services/APIClient*.swift, `EngineConfig`, `ChangeStreamTransport`, `LibraryChangeStream`, `Models/ObservableDomainStore`, the `*ServiceTypes.swift` wire bundles with no view type, `Services/StorageResource/`, the error and coalescing types the behaviour names, their same-name tests, and everything under fichero/fichero-core/Sources/FicheroCore/EngineClient/
- After: Step 0.3, Step 0.6
- Depends on: 0.3, 0.6
- Done when: `swift test` of the package green in the rung with `InFlightCoalescerTests`, `PersonFacingErrorTests` moved to fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/; the app build green
- Tests: `swift test` of the package green in the rung with `InFlightCoalescerTests`, `PersonFacingErrorTests` moved to fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/; the app build green
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/TransportModeTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/EngineClient/RequestDeadlineTests.swift>

#### Step 4.2 — segments and geometry (#7534)
- Behaviours: `code-org.core.cluster-segments`
- Files: `Models/Segment*.swift`, `Models/Segments/`, `Models/ReadingOrder/`, `Models/Selection/`, the geometry types the behaviour names, `Services/SegmentPictureService`, their tests, fichero/fichero-core/Sources/FicheroCore/Segments/
- After: Step 4.1
- Depends on: 4.1
- Done when: `swift test` green in the rung with `SegmentOtherReadingsTests`, `CutMarksTests` under fichero/fichero-core/Tests/FicheroCoreTests/Segments/
- Tests: `swift test` green in the rung with `SegmentOtherReadingsTests`, `CutMarksTests` under fichero/fichero-core/Tests/FicheroCoreTests/Segments/
- State: moves in the hour after the source-model lane lands a step, never while it has one open.
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Segments/SegmentSelectionTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Segments/SegmentLabelTests.swift>

#### Step 4.3 — pairing, sign-in and connectivity (#7535)
- Behaviours: `code-org.core.cluster-pairing`
- Files: `Services/Pairing*.swift`, `Services/Connectivity/`, `Services/Auth/`, `Models/IdentityStore` and the other types the behaviour names, their tests, fichero/fichero-core/Sources/FicheroCore/Pairing/
- After: Step 4.1
- Depends on: 4.1
- Done when: `swift test` green in the rung with `HostChoicesTests`, `FirewallCheckTests` under fichero/fichero-core/Tests/FicheroCoreTests/Pairing/
- Tests: `swift test` green in the rung with `HostChoicesTests`, `FirewallCheckTests` under fichero/fichero-core/Tests/FicheroCoreTests/Pairing/
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Pairing/PairingSequenceTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Pairing/PairingPayloadTests.swift>

#### Step 4.4 — actions, automation and chains (#7536)
- Behaviours: `code-org.core.cluster-actions`
- Files: `Services/Action*.swift`, `Models/Action*.swift`, `Services/Automation*.swift`, `Services/Chain*.swift`, `Models/Chain*.swift`, `Services/Batch*.swift`, `ChatService*`, `ConversationService`, `IntegrationsService*`, `ModelService*`, `SavedSearchService*`, their tests, fichero/fichero-core/Sources/FicheroCore/Actions/
- After: Step 4.1
- Depends on: 4.1
- Done when: `swift test` green in the rung with `ChainLoadRetryTests` under fichero/fichero-core/Tests/FicheroCoreTests/Actions/
- Tests: `swift test` green in the rung with `ChainLoadRetryTests` under fichero/fichero-core/Tests/FicheroCoreTests/Actions/
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Actions/RunStepOnSegmentsTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Actions/AutomationVerbsMenuTests.swift>

#### Step 4.5 — activity and runs (#7537)
- Behaviours: `code-org.core.cluster-activity`
- Files: `Services/Activity*.swift`, `Services/Activity/`, `Models/Activity/`, the run, trace and cloud-cap types the behaviour names (not `ActivityStore`, which Step 5.1 frees), their tests, fichero/fichero-core/Sources/FicheroCore/Activity/
- After: Step 4.3, Step 4.4
- Depends on: 4.3, 4.4
- Done when: `swift test` green in the rung with `FailureAlertPromptTests` under fichero/fichero-core/Tests/FicheroCoreTests/Activity/
- Tests: `swift test` green in the rung with `FailureAlertPromptTests` under fichero/fichero-core/Tests/FicheroCoreTests/Activity/
- State: moves while no runner or Activity lane step is open.
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Activity/ActivityLiveRunRowsTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Activity/ActivityModelsHeldTests.swift>

#### Step 4.6 — entities, statements and annotations (#7538)
- Behaviours: `code-org.core.cluster-knowledge`
- Files: `Services/EntityService*.swift`, `Models/EntityStore*.swift`, `ClaimStore`, `Services/AnnotationService*.swift`, `InterpretationStore`, `ReferenceStore`, `KGCurationService`, `KGQueryStore`, `TopicStore`, the `Inspector*` fact types, their tests, fichero/fichero-core/Sources/FicheroCore/Knowledge/
- After: Step 4.2, Step 4.4
- Depends on: 4.2, 4.4
- Done when: `swift test` green in the rung with `TopicStoreTests`, `InspectorStatementsTests` under fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/
- Tests: `swift test` green in the rung with `TopicStoreTests`, `InspectorStatementsTests` under fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/StatementCorrectionTests.swift>, <fichero/fichero-core/Tests/FicheroCoreTests/Knowledge/EntityFingerprintTests.swift>

#### Step 4.7 — the remaining stores and rules (#7539)
- Behaviours: `code-org.core.cluster-stores-and-rules`
- Files: the small stores and rules the behaviour names (`BackupStore`, `SyncFolderStore`, `TrashStore`, `WorkspaceStore`, `Models/Training/`, `Models/Navigation/`, `ModelFinderTiers` …) in two batches by folder (Models, then Services), their tests, scripts/check_swift_hostless_share.py (the baseline)
- After: Step 4.5, Step 4.6
- Depends on: 4.5, 4.6
- Done when: `swift test` green in the rung with `BackupStoreTests`, `ModelFinderTiersTests` moved; `check_swift_hostless_share` baseline raised to the measured share
- Tests: `swift test` green in the rung with `BackupStoreTests`, `ModelFinderTiersTests` moved; `check_swift_hostless_share` baseline raised to the measured share
Tests: <fichero/fichero-core/Tests/FicheroCoreTests/BackupStoreTests.swift>, <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>

### Stage 5 — shared types out of view files, then the second wave

One feature a batch, one step each, in this order; each step lowers the `check_swift_layer_direction` baseline and raises the `check_swift_hostless_share` one, so they are a chain.

#### Step 5.0 — UI parts out of `Models/` and `Services/` (#8766)
- Behaviours: `code-org.core.models-services-import-no-ui`
- Files: the files `check_swift_layer_direction --list` names under `ui-import files` (53 on 2026-12-27), split into the logic half and a `Type+SwiftUI.swift` half, one feature a batch, scripts/check_swift_layer_direction.py (the baseline)
- After: Step 4.7
- Depends on: 4.7
- Done when: `check_swift_layer_direction` `ui-import files` lowered from 53 to the stated number per batch and to the number the groomed issue names for the last, `swift test` green in the rung
- Tests: `check_swift_layer_direction` `ui-import files` lowered from 53 to the stated number per batch, `swift test` green in the rung
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 5.1 — shared types leave view files: Activity (#7540)
- Behaviours: `code-org.core.second-wave.activity`
- Files: the view files `check_swift_layer_direction --list` names under `Views/Activity/`, their types' new files, `ActivityStore` into fichero/fichero-core/Sources/FicheroCore/Activity/, scripts/check_swift_layer_direction.py (the baseline), scripts/check_swift_hostless_share.py (the baseline)
- After: Step 5.0
- Depends on: 5.0
- Done when: `check_swift_layer_direction` baseline lowered by the types moved, `check_swift_hostless_share` baseline raised, `swift test` green in the rung
- Tests: `check_swift_layer_direction` baseline lowered by the types moved, `check_swift_hostless_share` baseline raised, `swift test` green in the rung
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>, <fichero-server/tests/unit/scripts/test_check_swift_hostless_share.py>

#### Step 5.2 — shared types leave view files: Workflow (#8685)
- Behaviours: `code-org.core.second-wave.workflow`
- Files: the view files `check_swift_layer_direction --list` names under `Views/Workflow/` (`WorkflowStore` and its types), scripts/check_swift_layer_direction.py (the baseline), scripts/check_swift_hostless_share.py (the baseline)
- After: Step 5.1
- Depends on: 5.1
- Done when: the two baselines moved as in Step 5.1, `swift test` green in the rung
- Tests: the two baselines moved as in Step 5.1, `swift test` green in the rung
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 5.3 — shared types leave view files: Sidebar (#8686)
- Behaviours: `code-org.core.second-wave.sidebar`
- Files: the view files `check_swift_layer_direction --list` names under `Views/Sidebar/` (`SidebarItem` and its types), the two guard baselines
- After: Step 5.2
- Depends on: 5.2
- Done when: the two baselines moved as in Step 5.1, `swift test` green in the rung
- Tests: the two baselines moved as in Step 5.1, `swift test` green in the rung
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 5.4 — shared types leave view files: the rest (#8687)
- Behaviours: `code-org.core.second-wave.rest`, `code-org.core.second-wave`
- Files: the remaining view files `check_swift_layer_direction --list` names (`WindowState`, `SearchResult` …), the two guard baselines
- After: Step 5.3
- Depends on: 5.3
- Done when: `check_swift_layer_direction --list` prints no file the scan calls free and `ui-import files` is 0, `check_swift_hostless_share` baseline raised again
- Tests: `check_swift_layer_direction --list` prints no file the scan calls free and `ui-import files` is 0, `check_swift_hostless_share` baseline raised again
Tests: <fichero-server/tests/unit/scripts/test_check_swift_layer_direction.py>

#### Step 5.5 — `Models/` and `Services/` by feature (#7526)
- Behaviours: `code-org.folders.swift-models-services-by-feature`
- Files: the loose files of fichero/fichero/Models/ (346) and fichero/fichero/Services/ (217) not named by a Stage 4 cluster, scripts/check_folder_organization.py (`KNOWN_VIOLATIONS`)
- After: Step 5.4
- Depends on: 5.4
- Done when: `check_folder_organization` with the `Models` and `Services` entries deleted, `test_check_folder_organization.py`
- Tests: `check_folder_organization` with the `Models` and `Services` entries deleted, `test_check_folder_organization.py`
- State: one feature cluster per batch (review lanes S1 to S4), at most about 50 files a batch, groomed into one issue per feature folder with its file list from `check_folder_organization --list`. It files only what the second scan leaves in the target.
Tests: fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 5.6 — `Views/Components` and `Views/Library` emptied of feature files (#7527)
- Behaviours: `code-org.folders.swift-feature-folders`
- Files: fichero/fichero/Views/Components/ (27 loose files and subfolders), fichero/fichero/Views/Library/ (48 loose files), scripts/check_folder_organization.py (`KNOWN_VIOLATIONS`)
- After: Step 5.5
- Depends on: 5.5
- Done when: `check_folder_organization` with `Views/Components` and `Views/Library` deleted from `KNOWN_VIOLATIONS`
- Tests: `check_folder_organization` with `Views/Components` and `Views/Library` deleted from `KNOWN_VIOLATIONS`
Tests: fichero-server/tests/unit/scripts/test_check_folder_organization.py

#### Step 5.7 — names (#7528)
- Behaviours: `code-org.naming.swift-views-end-view`, `code-org.naming.swift-platform-suffix`
- Files: the Swift files `check_swift_one_type_per_file --list` names under rules 3 and 4 and not in a Stage 4 cluster, scripts/check_swift_one_type_per_file.py (`KNOWN_VIOLATIONS`)
- After: Step 5.6
- Depends on: 5.6
- Done when: `test_check_swift_one_type_per_file.py`, the baseline lowered to the files not renamed
- Tests: `test_check_swift_one_type_per_file.py`, the baseline lowered to the files not renamed
Tests: fichero-server/tests/unit/scripts/test_check_swift_one_type_per_file.py

### Stage 6 — the Fichero Server package (section J; surface review 2026-12-10)

Nine moves in this order. Each is a pure move: functions and classes change file, every importer is repointed in the same batch, nothing is left behind, the contract diff is empty and the unit tests pass unchanged apart from import lines. Each lands alone. The second of the nine, the loose root modules into their packages, is Step 2.2 and is not repeated here. The three counts of `check_engine_package_layout` on 2026-12-27: `actions-in-routers` 481, `outside-importers` 119, `private-names` 84.

#### Step 6.1 — the two guards, with the three counts as baselines (#7541, closed)
- Behaviours: `code-org.layers.routers-are-thin`, `code-org.layers.nothing-imports-routes`, `code-org.layers.no-private-names-across-routers`
- Files: scripts/check_engine_package_layout.py, scripts/check_python_file_size_ratchet.py
- Done when: `check_engine_package_layout --self-test`, `check_python_file_size_ratchet --self-test`
- Tests: `check_engine_package_layout --self-test`, `check_python_file_size_ratchet --self-test`
- State: built; both pass on 2026-12-27.
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>, <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.2 — one dependencies module under `api/`, one action helper (#7542)
- Behaviours: `code-org.layers.one-deps-module`
- Files: <fichero-server/src/fichero_server/api/deps.py> (new), the routers that define a `_require_*` dependency or an `_invoke` wrapper, fichero-server/src/fichero_server/actions/
- After: Step 2.2
- Depends on: 2.2
- Done when: `scripts/check_openapi_route_set_current.py`, the `private-names` count of `check_engine_package_layout` lowered
- Tests: `scripts/check_openapi_route_set_current.py`, the `private-names` count of `check_engine_package_layout` lowered
- State: `api/deps` does not exist.
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.3 — invert the imports: readings first (#7543)
- Behaviours: `code-org.layers.services-own-what-they-share.readings`
- Files: fichero-server/src/fichero_server/api/routes/ (the readings routers: `segment_readings`, `reading_orders`), the readings area package, the modules outside `api/` that import them
- After: Step 6.2
- Depends on: 6.2
- Done when: the `outside-importers` count of `check_engine_package_layout` lowered by the imports of those two modules
- Tests: the `outside-importers` count of `check_engine_package_layout` lowered by the imports of those two modules
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 6.9 — invert the imports: the other areas (#8688)
- Behaviours: `code-org.layers.services-own-what-they-share`
- Files: the routers `check_engine_package_layout --list` names under `outside-importers` after Step 6.3, one area a batch, the area packages, the modules outside `api/` that import them
- After: Step 6.3
- Depends on: 6.3
- Done when: `outside-importers` at 0 and its baseline 0
- Tests: `outside-importers` at 0 and its baseline 0
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 6.4 — actions out of the segments router (#7544)
- Behaviours: `code-org.layers.actions-live-with-their-area.segments`
- Files: fichero-server/src/fichero_server/api/routes/document/segments.py (7,221 lines), fichero-server/src/fichero_server/segments/ (new), scripts/check_python_file_size_ratchet_baseline.json (the module's integer)
- After: Step 6.2, Step 6.3
- Depends on: 6.2, 6.3
- Done when: `scripts/check_openapi_route_set_current.py`, the action registry lists the same names, `actions-in-routers` lowered by the actions moved
- Tests: `scripts/check_openapi_route_set_current.py`, the action registry lists the same names, `actions-in-routers` lowered by the actions moved
- State: scheduled against the tier that owns the router (segments with tier 3).
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.10 — actions out of the documents router (#8689)
- Behaviours: `code-org.layers.actions-live-with-their-area.documents`
- Files: fichero-server/src/fichero_server/api/routes/document/documents.py (4,711 lines), its area package, the module's size integer
- After: Step 6.4
- Depends on: 6.4
- Done when: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
- Tests: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.11 — actions out of the recipes router (#8690)
- Behaviours: `code-org.layers.actions-live-with-their-area.recipes`
- Files: fichero-server/src/fichero_server/api/routes/system/recipes.py (3,449 lines), fichero-server/src/fichero_server/recipes/, the module's size integer
- After: Step 6.10
- Depends on: 6.10
- Done when: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
- Tests: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
- State: scheduled against the tier that owns recipes (tier 5).
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.12 — actions out of the activity router (#8691)
- Behaviours: `code-org.layers.actions-live-with-their-area.activity`
- Files: the activity routers under fichero-server/src/fichero_server/api/routes/, fichero-server/src/fichero_server/activity/ (new), the modules' size integers
- After: Step 6.11
- Depends on: 6.11
- Done when: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
- Tests: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.13 — actions out of the entities router (#8692)
- Behaviours: `code-org.layers.actions-live-with-their-area.entities`
- Files: the entity routers under fichero-server/src/fichero_server/api/routes/entity/, fichero-server/src/fichero_server/knowledge/, the modules' size integers
- After: Step 6.12
- Depends on: 6.12
- Done when: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
- Tests: `scripts/check_openapi_route_set_current.py`, `actions-in-routers` lowered
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.14 — actions out of the search router; the count reaches 0 (#8693)
- Behaviours: `code-org.layers.actions-live-with-their-area.search`, `code-org.layers.actions-live-with-their-area`
- Files: the search routers under fichero-server/src/fichero_server/api/routes/search/, fichero-server/src/fichero_server/search/, the remaining routers `check_engine_package_layout --list` names under `actions-in-routers`
- After: Step 6.13
- Depends on: 6.13
- Done when: `actions-in-routers` at 0 and its baseline 0, `scripts/check_openapi_route_set_current.py`
- Tests: `actions-in-routers` at 0 and its baseline 0, `scripts/check_openapi_route_set_current.py`
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.5 — the search result classes of `db/__init__.py` go to `search/` (#7545)
- Behaviours: `code-org.layers.database-search-classes`
- Files: fichero-server/src/fichero_server/db/__init__.py, fichero-server/src/fichero_server/search/, scripts/check_python_file_size_ratchet_baseline.json (the `db/__init__.py` integer)
- After: Step 6.14, Step 6.2
- Depends on: 6.14, 6.2
- Done when: `check_python_file_size_ratchet` with the `db/__init__.py` integer lowered by the lines moved, every importer's line unchanged, every data-layer AST guard that named `db/__init__.py` by path re-pointed and shown red on a violation planted in a new module, `test_database_method_names_are_unchanged` (a pytest over `dir(Database)`: the same set before and after)
- Tests: `check_python_file_size_ratchet` with the `db/__init__.py` integer lowered by the lines moved, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.6 — jobs and the activity parts of `workflows/` into `activity/`; library sync into `sharing/` (#7546)
- Behaviours: `code-org.layers.one-package-per-area`
- Files: fichero-server/src/fichero_server/execution/jobs.py, the activity modules of fichero-server/src/fichero_server/workflows/, the library-sync modules, fichero-server/src/fichero_server/activity/, fichero-server/src/fichero_server/sharing/, scripts/check_engine_package_layout.py (the package rule)
- After: Step 6.12, Step 2.2
- Depends on: 6.12, 2.2
- Done when: `test_check_engine_package_layout.py` (the package rule: fifteen area packages and the shared ones, any other new package refused), `execution/jobs.py` baseline lowered
- Tests: `test_check_engine_package_layout.py` (the package rule: fifteen area packages and the shared ones, any other new package refused), `execution/jobs.py` baseline lowered
- State: the package rule is not built; `check_engine_package_layout` holds the three layer counts only.
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 6.7 — the router folders take the fifteen area names (#7547)
- Behaviours: `code-org.layers.router-folders-are-the-areas`
- Files: the folders under fichero-server/src/fichero_server/api/routes/ (`document/`, `system/`, `ingest/`, the 7 loose modules), `api/main.py` imports, scripts/check_engine_package_layout.py (the folder rule), scripts/check_file_placement.py (`[api/routes root]`)
- After: Step 6.14, Step 2.3
- Depends on: 6.14, 2.3
- Done when: the folder rule of `check_engine_package_layout` (folder names under `api/routes/` are the fifteen area names), `scripts/check_openapi_route_set_current.py` (no URL path changed)
- Tests: the folder rule of `check_engine_package_layout` (folder names under `api/routes/` are the fifteen area names), `scripts/check_openapi_route_set_current.py` (no URL path changed)
- State: Decided (manager 2026-12-27): this step renames folders and modules only; every URL path stays, so the contract diff is empty. The path renames of `architecture/server-api.md` are that spec's.
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

#### Step 6.8 — `api/main.py` into three modules (#7548)
- Behaviours: `code-org.layers.app-assembly-in-three`
- Files: fichero-server/src/fichero_server/api/main.py, fichero-server/src/fichero_server/api/ (the three new modules), the size baseline integer
- After: Step 6.7
- Depends on: 6.7
- Done when: `check_python_file_size_ratchet` with `api/main.py` under the line, `scripts/check_openapi_route_set_current.py`, every data-layer AST guard that named `api/main.py` by path re-pointed and shown red on a violation planted in a new module
- Tests: `check_python_file_size_ratchet` with `api/main.py` under the line, `scripts/check_openapi_route_set_current.py`, every data-layer AST guard that named `api/main.py` by path re-pointed and shown red on a violation planted in a new module
Tests: fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py

#### Step 6.15 — `Database`: the segments mixin (#8768)
- Behaviours: `code-org.layers.database-segments-mixin`
- Files: fichero-server/src/fichero_server/db/__init__.py, the new `segments_mixin.py` in `db/`, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.5
- Depends on: 6.5
- Done when: (Step 6.15) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: (Step 6.15) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.16 — `Database`: the documents mixin (#8769)
- Behaviours: `code-org.layers.database-documents-mixin`
- Files: fichero-server/src/fichero_server/db/__init__.py, the new `documents_mixin.py` in `db/`, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.15
- Depends on: 6.15
- Done when: (Step 6.16) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: (Step 6.16) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.17 — `Database`: the knowledge mixin (#8770)
- Behaviours: `code-org.layers.database-knowledge-mixin`
- Files: fichero-server/src/fichero_server/db/__init__.py, the new `knowledge_mixin.py` in `db/`, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.16
- Depends on: 6.16
- Done when: (Step 6.17) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: (Step 6.17) `check_python_file_size_ratchet` with the integer lowered by the lines moved, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.18 — `Database`: the jobs mixin; `db/__init__.py` re-exports only (#8771)
- Behaviours: `code-org.layers.database-by-area`
- Files: fichero-server/src/fichero_server/db/__init__.py, the new `jobs_mixin.py` in `db/`, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.17
- Depends on: 6.17
- Done when: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `db/__init__.py` baseline entry deleted and the module under 200 lines, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `db/__init__.py` baseline entry deleted and the module under 200 lines, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.19 — `llm/__init__.py` re-exports only (#8772)
- Behaviours: `code-org.layers.llm-init-reexports`
- Files: fichero-server/src/fichero_server/llm/__init__.py, the new modules beside it, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.14, Step 6.2
- Depends on: 6.14, 6.2
- Done when: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `llm/__init__.py` entry deleted and the module under 200 lines, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `llm/__init__.py` entry deleted and the module under 200 lines, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.20 — `models/__init__.py` re-exports only (#8773)
- Behaviours: `code-org.layers.models-init-reexports`
- Files: fichero-server/src/fichero_server/models/__init__.py, the new modules beside it, scripts/check_python_file_size_ratchet_baseline.json (the integer)
- After: Step 6.19
- Depends on: 6.19
- Done when: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `models/__init__.py` entry deleted and the module under 200 lines, every importer's line unchanged, `test_database_method_names_are_unchanged` (the same method names before and after), every data-layer AST guard that named the file by path re-pointed and shown red on a violation planted in a new module
- Tests: `check_python_file_size_ratchet` with the integer lowered by the lines moved, the `models/__init__.py` entry deleted and the module under 200 lines, every importer's line unchanged (`test_check_python_file_size_ratchet.py`), `test_database_method_names_are_unchanged`
Tests: <fichero-server/tests/unit/scripts/test_check_python_file_size_ratchet.py>

#### Step 6.21 — the package-import table, and the leaves pinned at zero (#8774)
- Behaviours: `code-org.layers.package-import-table`
- Files: scripts/check_engine_package_layout.py (the table of which package may import which, and a count of imports off the table), scripts/check_engine_package_layout_baseline.json, <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>
- After: Step 6.1
- Depends on: 6.1
- Done when: `test_check_engine_package_layout.py` (the leaves `mcp`, `resources`, `search`, `citations`, `editorial`, `integrations`, `observability` and `books` pinned at baseline zero; `core`, `models`, `db` and `security` importing nothing above them; a planted import off the table is red), the count of imports off the table lowered, never raised
- Tests: `test_check_engine_package_layout.py` (the leaves pinned at zero; `core`, `models`, `db`, `security` import nothing above them; a planted import off the table is red)
Tests: <fichero-server/tests/unit/scripts/test_check_engine_package_layout.py>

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

### Stage 8 — FicheroCore stays done (#9316, #9318)

#### Step 8.1 — FicheroCore stays done (#9316)
- Behaviours: `code-org.core.package` (built; this step keeps it true); any further behaviour is inferred from the issue title and named by the step that builds it
- Tests: `fichero/fichero-core/Tests/FicheroCoreTests/PackageShapeTests.swift`
- Files: `fichero/fichero-core`, `scripts/check_swift_core_boundary.py`
- Done when: a file that belongs in FicheroCore cannot be added to the app target, and `check_swift_core_boundary` says so
- Size: M

## Decisions

- 2026-12-27 manager (`code-org.core.tests-run-hostless`): a test of the package that names a type declared only in the app target does not stay in the package: it moves to `fichero/Tests/Unit/general/` (hosted) unless the type has no UI import, in which case the type moves with `move_to_core` instead; rule 8 of `check_swift_core_boundary` refuses the next one (Step 0.6).
- 2026-12-27 manager (`code-org.ratchet.swift-compiler-warnings`): the ratchet is `scripts/check_xcode_warning_ratchet.py` with its baseline `xcode_warning_baseline.json`, which meets ruling 6 (a baseline in `scripts/` beside the swiftlint one); a second script is not written. The generated bucket is added to it (Steps 1.3, 1.4).
- 2026-12-27 manager (`code-org.ratchet.python-type-warnings`, `code-org.dead.no-unused-files-swift`): pyright and periphery are nightly guards named in `guard_skip`; vulture runs per batch. The three new guards add a line to `[check.guard_inputs]`, so their steps are a chain (1.7, 1.8, 1.9).
- 2026-12-27 manager (`code-org.dead.route-names-its-caller`): a generated CLI command or MCP tool counts as a caller; the count is reported and gates nothing, and a route is removed only by its own issue (Step 3.3).
- 2026-12-27 manager (`code-org.dead.test-only-code`): `ScrollWheelZoom`, `SimpleWorkflowView`, `WorkflowExecutionView` and `WorkflowChainListView` stay with their waivers; whether they go is decided by the workflows and automation specs, which own them.
- 2026-12-27 manager (`code-org.core.one-import-line`, section H, open points): `@_exported import FicheroCore` is accepted (built in `App/CoreModule.swift`); the package's tests do not join the Xcode test plan: the rung is the one place they run.
- 2026-12-27 manager (section I, the five questions): (1) keep Apple's generator as a build plugin with its output not committed, and close the search for another client; (2) the timing of the client module's compile is already kept: the rung writes a `swift-core-time` row per package run, the client package included (`fichero_builder/swift_core_timing.py`), so no step; (3) filtering the generated client to the operations the app calls opens as a step only if the kept timing shows a fall of a third or more is available, and then reads both trees (`code-org.core.guards-scan-the-package`); (4) lifting the generator cap is a step when upstream issue 947 ships, with a timing before and after; (5) the `422` answer is not changed now. Nothing in section I is a step today.
- 2026-12-27 manager (section J and Stage 6): an engineering layout with an empty contract diff (`check_openapi_route_set_current` proves it) and no user-visible effect, so it needs an independent review, not the owner's sign-off; the wave of Stage 6 starts when that review is recorded on #8680. Step 6.7 renames folders and modules and changes no URL path.
- 2026-12-27 manager (Stage 2 and Stage 6): Step 2.7 leaves to Stage 6 the modules it owns (the three package `__init__.py` files, `execution/jobs.py`, `api/main.py`, every module under `api/routes/`), so no file has two owners; a file bound for the core module moves once, in its cluster, not in 5.5, 5.6 or 5.7.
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

The two points left open at that time are ruled in Decisions (2026-12-27): `@_exported import` is accepted, and the package's tests do not join the Xcode test plan.

