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
| Dependabot | three entries, weekly on Monday against `integration`: `uv` for `/fichero-server`, `swift` for `/fichero/fichero-api-client` only, `github-actions` for `/` | `.github/dependabot.yml`; owned by `ci.dependabot` (`harness/github-ci.md`) |
| What the builder does with its pull requests | merges a green grouped or Actions bump, queues a step for a major or a red one, on the configured day | `local.deps.weekly` (`harness/building-fichero-locally.md`), tests `fichero-builder/tests/test_deps.py` |
| The vulnerability scanner | osv-scanner over the Python lock and both `Package.resolved` files, in the `security` rung and the security workflow, behind the `osv` switch | `dev-workflows.quality.security-scan-rung` (`harness/building-fichero-locally.md`), `ci.security-workflow` (`harness/github-ci.md`) |
| The engine's outdated packages | 165 (the brief's count on integration at b2bb8f2b62) | `fichero-server/uv.lock` |
| Held versions | `duckdb<2` and `PyMuPDF>=1.28,<2`, each with its reason in a comment beside the pin, each written twice | `fichero-server/pyproject.toml` lines 96 to 97 and 408 to 409; 191 and 457 |
| The Xcode project's Swift pins | read by nothing weekly: Dependabot's swift ecosystem reads a `Package.swift`, and the project has only `fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved` | `ci.dependabot` says why |
| The Briefcase support package and its OpenSSL | read by nothing; the bundle carries OpenSSL 3.0.16 | `release/platform-floor-and-ci.md`, Sources P4 and P5 |
| The Xcode on each runner | read by nothing | — |
| The runner venvs | `builder machines sync <name>` installs the test plugins at the jail venv's pins | `fichero-builder/fichero_builder/__main__.py` (the `machines` verb) |

Lane deps, step deps-coverage-1, owns the weekly Swift-pins workflow and the builder's own manifest. Its spec lines are
not on integration yet; when they land, `deps.weekly.swift-pins-report` below cites them for the workflow and keeps
only what the report must contain.

## Behaviours

Every open line names its test; none of the test files exists yet unless the line says so.

### The weekly pass

- `deps.weekly.python-patch-and-minor` [GAP] (#6600) — every week one `uv lock --upgrade` pass takes the patch and
  minor updates of every engine package that `deps.exceptions.one-list` does not hold; its test tier is green on a
  runner Mac; it lands as one step. A red tier lands nothing and names the packages whose bump it bisected to. It runs
  beside `local.deps.weekly` (`harness/building-fichero-locally.md`), which handles the pull requests Dependabot opens,
  and never bumps a package a Dependabot pull request already carries. Test (to write): new cases in the builder's
  deps tests in `fichero-builder/tests/`.
- `deps.weekly.majors-one-step-each` [GAP] (#6600) — a major bump is its own issue and its own step (the `dep-<n>`
  step `local.deps.weekly` already makes). None waits as queued longer than 7 days without a stated reason on its
  issue; one that does is an alert. Test (to write): the same file.
- `deps.exceptions.one-list` [GAP] (#6600) — held versions live in one file, each with a reason and a review date:
  today `duckdb` under 2 (2.0 upgrades a library's storage so that 1.5 cannot open it) and `PyMuPDF` under 2 (2.0
  pulls packages with no licence metadata). An upper bound or an exact pin in a manifest that the file does not list
  fails a check naming the file and the line; a row whose review date has passed is an alert, not a red. Test (to
  write): `test_check_dependency_exceptions.py` in `fichero-server/tests/unit/scripts/`.
- `deps.weekly.swift-pins-report` [GAP] (#6600) — every `Package.resolved` in the repository, the Xcode project's
  too, is compared with each package's latest release and its advisories, and one issue carries the exact list
  (package, from, to, why). A worker never commits a `Package.resolved` or the project file: the person with Xcode
  applies the list (`ci.dependabot`, `harness/github-ci.md`: nobody edits a `Package.resolved` by hand). The workflow
  that runs the comparison is lane deps step deps-coverage-1's. Test (to write): `test_deps_coverage.py` in
  `fichero-builder/tests/`.
- `deps.weekly.support-package-and-openssl` [GAP] (#6600) — the Briefcase support package's version and the OpenSSL
  version inside it are read weekly. A newer build, or one whose OpenSSL is 3.5 or newer, files an issue. The floor
  itself is `crypto.tls.engine-openssl-floor` (`transport/cryptography-policy.md`); this line only watches for a
  package that meets it. Test (to write): the same `test_deps_coverage.py`.
- `deps.weekly.xcode-per-runner` [GAP] (#6600) — the Xcode build on each runner and the project's minimums are
  recorded weekly; two runners on different Xcode builds is an alert naming both. Test (to write): the same
  `test_deps_coverage.py`.

### Vulnerabilities

- `deps.scan.vulnerabilities-weekly` [GAP] (#6600) — a vulnerability audit over the Python lock and the advisories
  for the Swift pins runs weekly and on every change to a lock file, with the scanner the `security` rung already
  runs (`dev-workflows.quality.security-scan-rung`, `ci.security-workflow`): no second scanner. What is missing today
  is the schedule and the trigger on a lock change while the `osv` switch is off. Test (to write):
  `test_deps_scan.py` in `fichero-builder/tests/`.
- `deps.scan.known-vulnerability-is-a-step-that-day` [GAP] (#6600) — a known vulnerability in a locked package is an
  alert and an issue in the milestone "Security and dependencies" the same day, queued at the front of its lane, with
  the advisory, the fixed version and the packages that pull it in. Test (to write): the same `test_deps_scan.py`.

### Nothing left waiting

- `deps.backlog.no-pr-older-than-7-days` [GAP] (#6600) — a dependency pull request is landed, rebased or closed with
  a reason within 7 days of opening; an older one is an alert naming it. Test (to write): new cases in the builder's
  deps tests in `fichero-builder/tests/`.
- `deps.runners.same-lock` [GAP] (#6600) — the runner venvs carry the locked versions, installed by
  `builder machines sync`. A runner whose versions differ makes its rung NOT RUN, naming the package and both
  versions; it is never a red, and never a green. Test (to write): `test_deps_runners_same_lock.py` in
  `fichero-builder/tests/`.

### Where it is read

- `deps.console.panel` [GAP] (#6600) — the console shows the last run, the outdated counts by ecosystem (Python,
  Swift, GitHub Actions, the support package), the open dependency issues, and the age of the oldest. Test (to
  write): new cases in the builder's deps tests in `fichero-builder/tests/`.
- `deps.command.dry-run` [GAP] (#6600) — `builder deps --dry-run` lists every part above with its counts and changes
  nothing: the weekly pass, the majors, the exceptions, the Swift pins, the support package, Xcode per runner, the
  scan, the backlog and the runners. A part that could not be read says so and is not counted as zero. Test (to
  write): the same.

## Open questions for the owner (collected, not waited on)

1. Whether the weekly Python pass lands by itself when its tier is green, as a grouped Dependabot bump does today, or
   waits for a reviewer. Recommended: by itself, as `local.deps.weekly` already rules for grouped bumps.
