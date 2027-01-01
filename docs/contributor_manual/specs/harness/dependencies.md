# Dependencies: every package, pin and toolchain is read weekly and a known vulnerability is worked that day — Design Spec (#6600)

> Milestone: Security and dependencies
> Manual: TBD — nothing for a user of the app; the contributor manual's "Dependencies" section
> (`docs/contributor_manual/security-model.md`) is the page.
>
> Design-led (Testing Constitution). **Status: DRAFT, 2026-12-04** (design only; no builder, engine or workflow file is
> changed by this spec). Written from the manager's brief of 2026-12-03 and a read of the tree on integration at
> c60fcb98ea. Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven · **[GAP]** intended, not built.
> The worker that wrote this has no GitHub access: each open line cites #6600 (profile and scan every batch, the open
> issue this work continues) until the manager files its own issue; each number replaces the provisional one here when
> it exists.
> This file exists because neither spec that already speaks of dependencies can own these lines: `harness/github-ci.md`
> belongs to the milestone `harness` and `harness/building-fichero-locally.md` to `Builder`, and an issue goes to the
> milestone of the spec that cites it. It links to their lines and repeats none of them. It has no build order of its
> own: the milestone's is in `transport/cryptography-policy.md`, Stages 6 and 8.

## Purpose

A weakness in a package is cheapest the week it is published, and a package three majors behind is a rewrite. Today
one tool reads two of the four places a version is pinned, once a week, and a person reads the rest when they think of
it. This spec makes each place a weekly read with a named result, makes a known vulnerability a step the same day, and
puts the counts where the manager already looks.

## Existing behaviour (measured on integration)

| What | Today | Where |
|---|---|---|
| Dependabot | six entries, weekly on Monday against `integration`: `uv` for `/fichero-server`, `pip` for `/fichero-builder` and for `/` (`requirements-docs.txt`), `swift` for `/fichero/fichero-api-client` only, `docker` for `/fichero-server/docker`, `github-actions` for `/` | `.github/dependabot.yml`; owned by `ci.dependabot` (`harness/github-ci.md`) |
| What the builder does with its pull requests | merges a green grouped or Actions bump, queues a step for a major or a red one, on the configured day | `local.deps.weekly` (`harness/building-fichero-locally.md`), tests `fichero-builder/tests/test_deps.py` |
| The vulnerability scanner | osv-scanner over the Python lock and both `Package.resolved` files, in the `security` rung and the security workflow, behind the `osv` switch | `dev-workflows.quality.security-scan-rung` (`harness/building-fichero-locally.md`), `ci.security-workflow` (`harness/github-ci.md`) |
| The engine's outdated packages | 165 (the brief's count on integration at b2bb8f2b62) | `fichero-server/uv.lock` |
| Held versions | `duckdb<2` and `PyMuPDF>=1.28,<2`, each with its reason in a comment beside the pin, each written twice | `fichero-server/pyproject.toml` lines 96 to 97 and 408 to 409; 191 and 457 |
| The Xcode project's Swift pins | read by nothing weekly: Dependabot's swift ecosystem reads a `Package.swift`, and the project has only `fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved` | `ci.dependabot` says why |
| The Briefcase support package and its OpenSSL | read by nothing; the bundle carries OpenSSL 3.0.16 | `release/platform-floor-and-ci.md`, Sources P4 and P5 |
| The Xcode on each runner | read by nothing; recorded once under Findings (2026-12-04) for the worker's Mac only | — |
| The runner venvs | `builder machines sync <name>` installs the test plugins at the jail venv's pins | `fichero-builder/fichero_builder/__main__.py` (the `machines` verb) |

Lane deps, step deps-coverage-1, owns the weekly Swift-pins workflow and the builder's own manifest. Its spec lines are
not on integration yet; when they land, `deps.weekly.swift-pins-report` below cites them for the workflow and keeps
only what the report must contain.

## Behaviours

Every open line names its test; `test_deps_weekly.py` exists. Each part is behind a `[deps]` key (`python`, `swift`, `support`, `backlog`, `scan`). The committed `harness.toml` turns `enabled` and `backlog` on (owner 2026-12-11; test `fichero-builder/tests/test_deps_weekly.py::test_the_committed_harness_toml_turns_the_backlog_part_on`); `python`, `swift`, `support` and `scan` stay off until the maintainer turns them on; a [PARTIAL] line is built and tested, not yet running.

### The weekly pass

- `deps.weekly.python-patch-and-minor` [PARTIAL] (#6600) — every week one `uv lock --upgrade` pass takes the patch and
  minor updates of every engine package that `deps.exceptions.one-list` does not hold; its test tier is green on a
  runner Mac; it lands as one step. A red tier lands nothing and names the packages whose bump it bisected to. It runs
  beside `local.deps.weekly` (`harness/building-fichero-locally.md`), which handles the pull requests Dependabot opens,
  and never bumps a package a Dependabot pull request already carries. Test: `fichero-builder/tests/test_deps_weekly.py`.
- `deps.weekly.majors-one-step-each` [PARTIAL] (#6600) — a major bump is its own issue and its own step (the `dep-<n>`
  step `local.deps.weekly` already makes). None waits as queued longer than 7 days without a stated reason on its
  issue; one that does is an alert. Test: `test_deps_weekly.py`.
- `deps.exceptions.one-list` [PARTIAL] (#6600) — held versions live in one file, each with a reason and a review date:
  today `duckdb` under 2 (2.0 upgrades a library's storage so that 1.5 cannot open it) and `PyMuPDF` under 2 (2.0
  pulls packages with no licence metadata). An upper bound or an exact pin in a manifest that the file does not list
  fails a check naming the file and the line; a row whose review date has passed is an alert, not a red. Test (to
  write): `test_check_dependency_exceptions.py` in `fichero-server/tests/unit/scripts/`.
  Built: the list is `fichero-server/dependency-exceptions.toml` and `builder deps` reads it. Not built: the manifest check.
- `deps.exceptions.mcp-held-under-2` [PARTIAL] (#6941; manager ruling 2026-12-12, from `fichero-mcp/pyproject.toml` and the
  `#4337` cap) — `mcp` stays under 2 (`<2` in `fichero-mcp/pyproject.toml` and `fichero-server/pyproject.toml`) and Dependabot's
  2.x pull request is not ported, shimmed or forced: mcp 2.0 removed `mcp.server.fastmcp`, which both `fichero-mcp` (`server.py` and
  its tests) and `langchain-mcp-adapters` (the engine's MCP client) import, and the adapters' release in `uv.lock` (0.3.2) has no 2.x
  support. A port of `fichero-mcp` alone would leave the engine unable to import its client, so the step ends `BLOCKED: #6941:
  langchain-mcp-adapters has no mcp 2.x release` and is set aside, no person asked. The hold is a row in `dependency-exceptions.toml`
  (reason: the adapters; review date: the next weekly pass), so `deps.weekly.majors-one-step-each` does not alert on it. When an
  adapters release that imports `mcp.server.mcpserver` (or whatever 2.x provides) is in the lock, the port is one step: move every
  `mcp.server.fastmcp` import to the 2.x server class, keep every tool name, argument and result shape (the generated-tool
  tests in `fichero-mcp/tests/` are the proof), lift both caps and the exception row in the same commit, and re-pin the two
  tests below. Tests: `fichero-mcp/tests/test_mcp_dependency_bounds.py`, `fichero-server/tests/unit/test_dependency_floors.py`.
- `deps.step.ruff-pin-follows-the-lock` [PARTIAL] (#7177; answered from `deps.weekly.python-patch-and-minor` and the deps ruling of 2026-12-29, no owner asked) — the `ruff==` version in every workflow that runs the builder tests (`tests.yml`, `python-check.yml`) equals the `ruff` version in `fichero-server/uv.lock`. A dependency step that does not bump ruff never edits those pins, and never edits the guard test (`test_github_ci_files.py`) to pass: a red of this test that is also red on `origin/integration` is named in DONE as not the step's and the step goes on. A step that does bump ruff changes the lock and both workflow pins in the same commit. A worker whose shell is refused by the policy hook ends `WAITING: tool: <the hook's reason>` (retried once) and does not route around the hook; a red that is the hook's, not the code's, never parks the step as a design question. Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py` (the builder-tests ruff pin assertion).
- `deps.weekly.swift-pins-report` [PARTIAL] (#6600) — every `Package.resolved` in the repository, the Xcode project's
  too, is compared with each package's latest release and its advisories, and one issue carries the exact list
  (package, from, to, why). A worker never commits a `Package.resolved` or the project file: the person with Xcode
  applies the list (`ci.dependabot`, `harness/github-ci.md`: nobody edits a `Package.resolved` by hand). The workflow
  that runs the comparison is `.github/workflows/swift-packages-behind.yml` (`ci.swift-packages-behind`, `harness/github-ci.md`). Test: `test_deps_weekly.py` (the report issue is read and shown; the workflow's issue body starts with the `deps:swift-pins` key, checked in `test_github_ci_files.py`).
- `deps.weekly.support-package-and-openssl` [PARTIAL] (#6600) — the Briefcase support package's version and the OpenSSL
  version inside it are read weekly. A newer build, or one whose OpenSSL is 3.5 or newer, files an issue. The floor
  itself is `crypto.tls.engine-openssl-floor` (`transport/cryptography-policy.md`); this line only watches for a
  package that meets it. Test: `test_deps_weekly.py` (the support and Xcode reads).
- `deps.weekly.xcode-per-runner` [PARTIAL] (#6600) — the Xcode build on each runner and the project's minimums are
  recorded weekly; two runners on different Xcode builds is an alert naming both. Test: `test_deps_weekly.py`.

### Vulnerabilities

- `deps.scan.vulnerabilities-weekly` [PARTIAL] (#6600) — a vulnerability audit over the Python lock and the advisories
  for the Swift pins runs weekly and on every change to a lock file, with the scanner the `security` rung already
  runs (`dev-workflows.quality.security-scan-rung`, `ci.security-workflow`): no second scanner. What is missing today
  is the schedule and the trigger on a lock change while the `osv` switch is off. Test: `test_deps_weekly.py`.
- `deps.scan.known-vulnerability-is-a-step-that-day` [PARTIAL] (#6600) — a known vulnerability in a locked package is an
  alert and an issue in the milestone "Security and dependencies" the same day, queued at the front of its lane, with
  the advisory, the fixed version and the packages that pull it in. Test: `test_deps_weekly.py`.

### Nothing left waiting

- `deps.backlog.no-pr-older-than-7-days` [PARTIAL] (#6600) — a dependency pull request is landed, rebased or closed with
  a reason within 7 days of opening; an older one is an alert naming it, once a day; a major bump older than 7 days is one entry (`dep-<n>`) on the owner's `/review` list, never a silent park. Test: `fichero-builder/tests/test_deps_weekly.py`.
- `deps.runners.same-lock` [GAP] (#6600) — the runner venvs carry the locked versions, installed by
  `builder machines sync`. A runner whose versions differ makes its rung NOT RUN, naming the package and both
  versions; it is never a red, and never a green. Test (to write): `test_deps_runners_same_lock.py` in
  `fichero-builder/tests/`.

### Where it is read

- `deps.console.panel` [PARTIAL] (#6600) — the console shows the last run, the outdated counts by ecosystem (Python,
  Swift, GitHub Actions, the support package), the open dependency issues, and the age of the oldest. Test: `test_deps_weekly.py`.
- `deps.command.dry-run` [PARTIAL] (#6600) — `builder deps --dry-run` lists every part above with its counts and changes
  nothing: the weekly pass, the majors, the exceptions, the Swift pins, the support package, Xcode per runner, the
  scan, the backlog and the runners. A part that could not be read says so and is not counted as zero. Test: `test_deps_weekly.py`.

## Findings, 2026-12-04 (read-only; no version changed here)

Issue numbers: the umbrella is #7215 and the engine floor is #7213; each finding below is filed by the manager as its
own issue in the milestone "Security and dependencies" (label `filed-by-claude`), listed in the step report under
"Issues to file". All of them "refs" #7215 or #7213; none completes either.

### Swift pins (`deps.weekly.swift-pins-report`)

Two files hold pins: the app's (`fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved`)
and the API client's (`fichero/fichero-api-client/Package.resolved`). Latest release read from each package's git tags;
advisories read from each repository's published GitHub security advisories. For a person to apply in Xcode; a worker
never commits either file.

| Package | App pin | API-client pin | Latest | Why | Breaking notes |
|---|---|---|---|---|---|
| swift-crypto | 4.5.2 | 4.5.1 | 5.2.0 | GHSA-rch3-xxjq-365j (critical: X25519 accepts low-order keys, all-zero share) and GHSA-c24m-vphm-p22w, both fixed in 5.1.2 and covering `<=5.1.1`; GHSA-8q93-f6xh-4f6f (critical double-free) is fixed in 4.5.1 | Major bump 4 to 5; check that swift-certificates and swift-nio-ssl allow 5 |
| Sparkle | 2.9.6 | n/a | 2.10.1 | 2.9.6 holds the fixes for GHSA-3x7w-j75x-ppq5 and GHSA-4v99-qgq9-6pxp (high); GHSA-gcjm-h3jh-p2vc (medium, package installs) names 2.11, not yet released | none expected |
| swift-nio-ssl | 2.37.4 | 2.37.2 | 2.37.8 | the critical SAN read (GHSA-xfxg-9975-pc2j) is fixed in 2.37.2, so both pins are past it | patch |
| swift-nio | 2.102.0 | 2.101.3 | 2.105.3 | the advisories listed (latest fix 2.101.0) are covered by both pins | minor |
| swift-nio-http2 | 1.46.0 | 1.44.0 | 1.46.1 | GHSA-q3g2-m552-3r9c (header CR/LF/NUL) is fixed in 1.45.0: the API-client pin 1.44.0 is below it | patch for the app; the API client needs 1.45 or newer |
| async-http-client | 1.36.1 | 1.35.0 | 1.37.1 | none open | minor |
| swift-certificates | 1.20.0 | 1.19.3 | 1.21.2 | none open | minor |
| swift-asn1 | 1.7.2 | 1.7.1 | 1.7.6 | none open | patch |
| swift-collections | 1.6.0 | 1.3.0 | 1.7.7 | none | minor |
| swift-configuration | 1.2.0 | 1.2.0 | 1.5.2 | none | minor |
| swift-distributed-tracing | 1.4.1 | 1.4.1 | 1.7.4 | none | minor |
| swift-async-algorithms | 1.1.5 | 1.1.3 | 1.1.7 | none | patch |
| swift-http-types | 1.7.0 | 1.5.1 | 1.8.0 | none | minor |
| swift-log | 1.15.0 | 1.14.0 | 1.17.2 | none | minor |
| swift-nio-extras | 1.35.1 | 1.34.3 | 1.35.4 | none | patch |
| swift-openapi-generator | 1.12.2 | 1.10.3 | 1.14.4 | none | minor; regenerates the client, review the diff |
| swift-openapi-runtime | 1.12.1 | 1.9.0 | 1.13.4 | none | minor |
| swift-openapi-urlsession | 1.3.1 | 1.2.0 | 1.4.0 | none | minor |
| swift-service-context | 1.3.0 | 1.3.0 | 1.5.1 | none | minor |
| swift-service-lifecycle | 2.12.0 | 2.11.0 | 2.13.0 | none | minor |
| swift-system | 1.8.1 | 1.7.4 | 1.9.0 | none | minor |
| yams | 6.2.2 | 6.2.0 | 6.3.0 | none | minor |
| OpenAPIKit | 6.2.0 | 3.9.0 | 7.0.0 | none | the two files are on different majors (6 and 3); 7 is a major |
| swift-argument-parser | 1.8.2 | 1.7.0 | 1.8.2 | none | API client is behind a minor |
| swift-algorithms, swift-atomics, swift-http-structured-headers, swift-nio-transport-services, swift-numerics, swift-openapi-async-http-client | at latest | at latest except swift-openapi-async-http-client (1.3.0 against 1.5.0) | | none | none |

One issue carries this table for the person with Xcode (priority order: swift-crypto 5.x for both pins, then
swift-nio-http2 in the API client, then the rest). Move the API client's pins together with the app's.

### The support package and OpenSSL (`deps.weekly.support-package-and-openssl`, `crypto.tls.engine-openssl-floor`)

Question: is there a Python-Apple-support build with OpenSSL 3.5 or newer for 3.12, 3.13 or 3.14? Answer: **no for 3.12;
yes for 3.13 and 3.14.** Verified by downloading each release's macOS asset
(`Python-<v>-macOS-support.<b>.tar.gz` from `beeware/Python-Apple-support`), unpacking it and reading the version string
out of the framework's `libcrypto` with `strings`:

| Build | Release notes say | The binary says |
|---|---|---|
| newest 3.12 build (2026-10-26) | OpenSSL 3.0.22-1 | OpenSSL 3.0.16 11 Feb 2025 |
| 3.13 b18 (newest 3.13) | OpenSSL 3.5.9-1 | OpenSSL 3.5.9 29 Sep 2026 |
| 3.14 b14 (newest 3.14) | OpenSSL 3.5.9-1 | OpenSSL 3.5.9 29 Sep 2026 |

The notes for the newest 3.12 build and the binary disagree; the binary is what ships, so 3.12 stays at 3.0.16 and the notes are not
evidence. The engine's pin (`fichero-server/pyproject.toml`, `python_version = "3.12"`) is the 3.12 line.

Options for the step that makes the switch (`nsa-fix-1`), each its own issue:

1. **Move the engine to 3.13.** Needs a Briefcase that selects the 3.13 support package (the repository pins no
   Briefcase version; PyPI's newest is 0.4.7; the switch step records the version it uses). Engine dependencies with no
   macOS arm64 wheel for cp313 in `uv.lock`: `fastavro` 1.14.0 (cp311, cp312, cp314 and cp315 only, so it would build
   from source). `pymeeus` is a pure-Python sdist on every line. The nvidia, `triton`, `cuda-bindings` and `pywin32` rows
   of the same scan are not macOS packages. The ML packages that kept the line at 3.12 need the same check against cp313,
   on a runner.
2. **Move the engine to 3.14.** Same Briefcase need. No cp314 macOS arm64 wheel in the lock: `backports-zstd` 1.7.0 (a
   backport 3.14 does not need; 1.8.1 is available). The comment in `pyproject.toml` says ML packages lack 3.14 wheels;
   not verified here.
3. **Rebuild the 3.12 support package** with OpenSSL 3.5 from the BeeWare build scripts, host and sign it ourselves, and
   point Briefcase at it with `support_package`. Keeps 3.12 and every wheel; costs a build we own and re-run for each
   OpenSSL release.

Recommendation: option 1 if the wheel check passes on a runner; option 3 if it fails. The floor itself stays
`crypto.tls.engine-openssl-floor`.

### Xcode (`deps.weekly.xcode-per-runner`)

Read on the worker's Mac from `/Applications/Xcode.app/Contents/version.plist`: Xcode 27.2, build 27B48. The runners in
`harness.toml [machines]` (`imac`, `air`, `m4`) could not be reached from this headless worker (`ssh: Could not resolve
hostname`), so their builds are **not recorded**; that is a finding of its own, and an unread runner is not counted as
equal. The project's minimums, from `fichero/fichero.xcodeproj/project.pbxproj`: `objectVersion = 110`,
`LastUpgradeCheck = 2700`, `MACOSX_DEPLOYMENT_TARGET = 26.0`, `IPHONEOS_DEPLOYMENT_TARGET = 27.0`, `SWIFT_VERSION` 5.0
and 6.0. Next: read `plutil -p /Applications/Xcode.app/Contents/version.plist` on each runner from a session that can
reach them, and alert on any two that differ.

## Decisions

- 2026-12-01 owner (#3929): litellm and botocore are dropped if unused. (moved from the master plan of 2026-11-28, §0.1 (Q36), #8514)

## Open questions for the owner (collected, not waited on)

1. **Ruled** (manager 2026-11-30; the owner may change it): by itself, as `local.deps.weekly` rules for grouped bumps. Whether the weekly Python pass lands by itself when its tier is green, as a grouped Dependabot bump does today, or
   waits for a reviewer. Recommended: by itself, as `local.deps.weekly` already rules for grouped bumps.
