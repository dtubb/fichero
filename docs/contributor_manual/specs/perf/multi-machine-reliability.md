# Multi-machine reliability: the same result on every Mac and on GitHub's runners — Design Spec (#8272)

> Milestone: Builder
> Manual: TBD — the contributor manual's "How Fichero is built" page must explain which machine runs what and why
> Spec: building-fichero-locally.md (the one harness spec). This file is the one current spec for running the builder,
> the engine and the tests on more than one machine. It folds in `harness/github-ci.md` (below, unchanged) and keeps its
> ids.

> **Status: DRAFT — written 2026-12-20 from the owner's direction of that day ("get the specs consolidated and updated",
> #8272).** Tags as in the harness spec: [OK] built and tested by name · [PARTIAL] exists, not wired or not complete ·
> [GAP] not built. Read against the land branch at `b2c60c7e09`.

Siblings: `harness/builder-throughput.md`, `app-speed.md`, `engine-and-runner-speed.md`. Kept apart and linked, not folded:
`compute/runner-reliability.md` (the runner on each machine; its list is the console's progress list).

## What is true today

- **Machine roles.** `[machines]` lists the iMac and the M1 Air only, with no `role`, so role placement, per-machine
  slots and the system-disk floor (`machines.py:33`, `sys_min_free_gb` 15) are inert (`check_tool.py:4066-4072`,
  `test_machines.py:64`). [GAP in effect]
- **A runner that does not fit.** `check_tool.py:860-883` keeps a rung off a machine that cannot run it. [OK]
- **Measuring a machine.** `measure.py`. [OK]
- **A try that falls back.** It runs on the asking machine with no load gate (`try_run.py:100-104`). [PARTIAL]
- **Infrastructure is not red.** A train lost to a machine is not a red step (`train.py:56`, `train.py:261`). [OK]
- **The train's perf rung.** It reports green while `enforce` is true (`train.py:1634`). [PARTIAL]
- **One lock on every runner.** `deps.runners.same-lock` (dependencies.md, line 89). [GAP]
- **Long paths.** The socket path under a long home works; a remote temporary folder was reverted (spaces in TMPDIR). [OK]
  / [GAP]
- **Memory sizes.** No test runs across 8, 16 and 24 GB; `throttle.py` sets floors (Kraken 2.5 GB, one page at a time on
  8 GB). [GAP]

The latest measurements:

| When | What | Number | Source |
|---|---|---|---|
| 2026-12-10/11 | iMac disk full | Swift benched 3 h | base-reds-log.md, lines 30-35 |
| 2026-11 | hosted engine run | 187 failed, 198 errors | the test workflow section below |
| 2026-11-19 | Kraken on a spread page | 7.5 GB peak | the runner measurement of that day |

## Targets

- Every machine in `[machines]` has a role; no rung starts on a machine under its disk floor.
- A try that falls back obeys the same load gate as the ladder.
- The same lock file on every runner; the hosted engine run green.
- A recipe run gives the same readings on 8, 16 and 24 GB, slower on the smaller, never failed by memory.

## How it is measured

`measure.py` and the rung statistics per machine (`builder rung-stats`), the train causes of `builder throughput`
(`harness/builder-throughput.md`), and the bench of `engine-and-runner-speed.md` run on each machine and on GitHub's runners with the
same recorded answers, so two machines are compared on the same pages with no token.

## Order of work

Named steps that are already queued, in order; none is restated here.

1. #8117, #8039, #8028.
2. #7760, #7197.
3. The runtime matrix on every Mac: #6860.
4. The memory budget and the interim 16 GB machine: `local.memory-budget`, `local.interim-16gb` (#6116).
5. #6356, #6357.
6. The GitHub CI lines below that are GAP or PARTIAL.

## What the person sees

The person here is the maintainer; nothing in this spec has a window in the Fichero app itself.

- **Where it opens.** The builder console (`builder console`) shows each train row with its cause, so a train lost to a
  machine reads as infrastructure, not as a red step (`train.py:176`, `train.py:261`). The pull request's checks on GitHub
  show the Actions jobs of the workflows below.
- **Empty.** With no train run and no Actions run yet, the console shows no train rows and the checks list is empty.
  Neither counts as green.
- **Loading.** A rung or a hosted job that is still running shows as running in the console and as pending on GitHub,
  never as passed.
- **Error.** A machine under its disk floor, a runner that does not fit, or a hosted job that cannot start shows its cause
  on the train row or the job, and the step is not blamed for it.
- **Acceptance.** The same step gives the same verdict on every Mac in `[machines]` and on GitHub's runners, and every
  lost train names the machine and the cause in the console.

## GitHub CI and security tools (folded from harness/github-ci.md)

Moved unchanged from `harness/github-ci.md`. Its tags: [OK] built and tested · [PARTIAL] built, partly proven or partly
wired · [GAP] intended, never built (needs an issue) · [BROKEN] regression, code contradicts the rule (needs an issue).

## Intent

The repository is public, so GitHub Actions (including macOS arm64 runners), CodeQL, secret scanning and Dependabot cost
nothing. They add a second, independent reading of every change beside the builder's own ladder; they do not replace
it. Spec-change: owner 2026-11-20.

## Dependabot

- `ci.dependabot` [PARTIAL] (#6600; the file and its shape test are in the tree, no run of it on GitHub has been read yet) — `.github/dependabot.yml` opens weekly update PRs (version and security) against `integration`
  for `fichero-server` (uv, reading `uv.lock`), the Swift package `fichero/fichero-api-client` (the one `Package.swift` under `fichero/`; Dependabot's swift ecosystem reads a `Package.swift`, not the Xcode project's `Package.resolved`, so the app project has no entry),
  `fichero-builder` (pip, reading its `pyproject.toml`: stdlib only, with the `history` and `roadmap` extras `duckdb` and `PyYAML`),
  `requirements-docs.txt` (pip, at the root), the worker images' Dockerfiles in `fichero-server/docker` (docker), and GitHub Actions.
  Every manifest in the tree has an entry except `fichero-server/requirements.txt`, which is generated from `pyproject.toml`; a manifest added later gets its entry in the same change.
  Minor and patch updates are grouped per ecosystem and labelled `dependencies` plus the ecosystem.
  Dependabot edits the manifests and `Package.resolved` itself; nobody edits a `Package.resolved` by hand.
  The `swift` entry ignores `swift-openapi-generator` versions `>=1.13.0`, the cap in `Package.swift` (`"1.6.0"..<"1.13.0"`, apple/swift-openapi-generator#947); lifting the cap removes the ignore in the same commit.
  The same entry also ignores `swift-openapi-generator` major updates (`version-update:semver-major`), held like the `duckdb` and `mcp` majors (manager 2026-12-15): a generator major is its own step, never a group bump.
  A `swift-minor-patch` group PR is landed by its own step without editing `.github/dependabot.yml` (the two generator ignores above are already in it, and a pinned-checks guard refuses a change to that file): the step bumps `swift-openapi-generator` only up to the newest release below the `Package.swift` cap (the `1.12` line, never 1.13 or 1.14) and the other packages of the group to the PR's versions. The PR's `actions/checkout` 6 -> 7 major and the `soundness.yml` bumps are not part of the Swift step: the checkout major is its own step on the `github-actions` entry (manager 2026-12-12 park triage).
  The `uv` entry for `/fichero-server` ignores `duckdb` major updates (`version-update:semver-major`) while `fichero-server/pyproject.toml` pins `"duckdb<2"` (owner 2026-12-02, held lane duckdb-2); lifting the pin removes the ignore in the same commit.
  Acceptance: `.github/dependabot.yml` parses, is `version: 2`, and every entry has
  `target-branch: integration`, a weekly schedule and a `directory` that exists in the tree; a `swift` entry's directory holds a `Package.swift`; the pip entries are `/fichero-builder` and `/`.
  Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_dependabot_yml_targets_integration_weekly_over_directories_that_exist` and `::test_dependabot_swift_entry_ignores_the_generator_versions_above_the_package_swift_cap` and `::test_dependabot_swift_entry_ignores_generator_majors` and `::test_dependabot_uv_entry_ignores_duckdb_majors_while_duckdb_is_pinned_below_2` in fichero-server/tests/unit/scripts/ (the same file also holds the `issue-milestone.yml` test of `pipeline.github-actions`, #8513, and the hosted-swift workflow tests, #9184).
  What Dependabot does not read (the Xcode project's pins, reported by `ci.swift-packages-behind` below; the support package and its OpenSSL, the Xcode on each runner) is `deps.weekly.swift-pins-report`, `deps.weekly.support-package-and-openssl` and `deps.weekly.xcode-per-runner` (`harness/dependencies.md`).
- `ci.swift-packages-behind` [PARTIAL] (deps-coverage-1, #7215; the workflow and its tests are in the tree, no run of it on GitHub has been read yet) — `.github/workflows/swift-packages-behind.yml` runs weekly (Monday) and on dispatch
  on the `xcode-27` runner, resolves the project's packages (the `-resolvePackageDependencies` action of Xcode's command-line build tool, against `fichero/fichero.xcodeproj`),
  and `scripts/swift_packages_behind.py` compares each pin in the app's `Package.resolved` with the package's newest stable tag (`git ls-remote --tags`):
  "newest allowed" is the newest tag in the pin's own major, "latest" the newest overall (a newer major shows as allowed "none").
  It opens or updates ONE open issue titled "Swift packages behind" with the table, and closes it when nothing is behind. It has `contents: read` and `issues: write` only: it never commits, opens no pull request and never edits the project; the person with Xcode applies the list.
  A remote that cannot be read fails the job, never a quiet "current". Tests: `test_github_ci_files.py::test_swift_packages_behind_workflow_is_weekly_resolves_the_project_and_only_files_an_issue` and `::test_swift_packages_behind_script_lists_a_pin_below_its_newest_tag_and_a_major_as_not_allowed` in `fichero-server/tests/unit/scripts/`.
- `ci.dependabot-lands-through-the-builder` [PARTIAL] (deps-coverage-1, #7215; the landing is `local.deps.weekly`, built) — Dependabot's pull requests are never auto-merged: `main` is protected and `integration` lands through the builder.
  Instead the builder's weekly deps step (`builder deps`, `local.deps.weekly` in `harness/building-fichero-locally.md`) lands the week's Dependabot pull requests with the manager's `gh`:
  the grouped minor and patch pull requests of every ecosystem together, each on its own required checks, and each major bump alone as its own `dep-<n>` step on the deps lane, so that lane is fed with no one asking.
  A pull request with a red required check is never landed; it becomes a step. No workflow, bot or setting turns on auto-merge.
  Acceptance: no workflow enables auto-merge. Tests: `test_github_ci_files.py::test_no_workflow_enables_auto_merge` and `fichero-builder/tests/test_deps.py`.

## Security workflow

- `ci.security-workflow` [PARTIAL] (#6600; the file and its shape test are in the tree, no run of it on GitHub has been read yet) — `.github/workflows/security.yml` runs on pull requests to `integration` and nightly. It
  does not add a second scanner: job `scanners` reads the pins and the `osv` switch from `harness.toml [check.security]`,
  installs bandit and semgrep by `uv tool install` and gitleaks from its release at exactly those pinned versions (osv-scanner
  too, only when `osv` is true), then runs `scripts/security_scan_run.py` with those pins and the baselines under `scripts/`:
  bandit, semgrep, gitleaks, and osv-scanner over the Python lock and both Swift `Package.resolved` files read by the rung's
  `security_rung.read_osv` only when `osv = true` (it is false while lane deps-security has open alerts, and the workflow
  follows it, so a PR is not red for an alert it did not cause). A red row fails the job, and so does a `REFUSED` line or a
  scanner that wrote no JSON: a scanner that did not run is never a green.
  Job `codeql` runs CodeQL for Python (ubuntu, `build-mode: none`). Swift is not in the matrix: Swift has no `none` mode, a
  manual build needs the Xcode project, and the project is in Xcode 27's format, which GitHub's hosted macOS runners cannot
  open (the same wall as `ci.swift-on-actions`). Swift comes back into the matrix, as a manual build, when a hosted runner has
  Xcode 27 or on a self-hosted runner; until then the Swift code has no CodeQL scan here. CodeQL results go to
  code scanning; blocking a merge on high or critical alerts is a repository ruleset setting. The owner switches on, in
  Settings > Code security: secret scanning, push protection, and code scanning as a required check on `integration`; these
  are settings, not code, and this workflow does not set them. Acceptance: the workflow triggers on `pull_request` to
  `integration` and on a schedule, names `security_scan_run.py`, reads the pins and `osv` from `harness.toml`, fails on a refused scanner, and its CodeQL matrix is Python only (Swift out, with the reason in a comment).
  Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_security_workflow_runs_on_prs_and_nightly_reuses_the_rungs_scanner_and_adds_codeql` in fichero-server/tests/unit/scripts/.
- `ci.no-secret-on-pull-request` [OK] (deps-coverage-1, #7215) — no workflow that runs on `pull_request` reads the
  `CLAUDE_CODE_OAUTH_TOKEN` secret. A `pull_request` run from a Dependabot branch or a fork gets no secrets, so such a job
  fails every time; moving it to `pull_request_target` would hand the token to a prompt built from Dependabot PR bodies
  (dependency release notes). `claude-code-review.yml` broke this rule and is removed; the builder's deps job reviews each
  Dependabot PR instead (`ci.dependabot-lands-through-the-builder`). `claude.yml` runs only on comments, reviews and issues
  by the owner and is unchanged. Acceptance: no file in `.github/workflows` both triggers on `pull_request` and names
  `secrets.CLAUDE_CODE_OAUTH_TOKEN`. Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_no_workflow_runs_on_pull_request_with_a_secret_dependabot_cannot_read`.

## Test workflow

- `ci.test-workflow` [PARTIAL] (#6600; the file and its shape test are in the tree, no run of it on GitHub has been read yet) — `.github/workflows/tests.yml` runs on pull requests to `integration`, on pushes to `lane-*` branches, hourly against
  `integration`'s tip (Python tiers only; #8091, 2026-12-18: integration moved every 10-20 minutes, so per-push runs were all
  cancelled), and by hand; report-only (every job is `continue-on-error`, so a red run blocks nothing until the maintainer
  has read a few weeks of results). The Python tiers (`ci.python-tiers`) run on every trigger; the Swift job
  (`ci.swift-on-actions`) does not run on a lane push, because the Macs own Swift for lane checks. Public repositories pay
  nothing for these minutes. Acceptance: the workflow triggers on `pull_request` to `integration`, on `push` to `lane-*`
  (never to `integration`) and on an hourly schedule whose run skips the Swift and engine-macos jobs, has exactly the jobs `engine`, `engine-macos`, `contracts`, `cli-mcp`, `builder` and `swift`, all `continue-on-error`, and the
  Python jobs enable the uv cache. Built (2026-11-25): the triggers and jobs above. Test:
  `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_test_workflow_runs_on_prs_to_integration_report_only_with_a_cached_uv_engine_job_and_a_swift_job` in fichero-server/tests/unit/scripts/.

## Python test tiers on Actions

- `ci.python-tiers` [PARTIAL] (#6600; the jobs and their shape tests are in the tree; the first run on integration, GitHub
  run 45666948572 of 2026-11-25, was read and its reds are below, and no Linux run of the engine tiers has been made here:
  this Mac has no Docker) — GitHub Actions runs every Python tier a hosted runner can, one job per tier, in parallel, so a
  red names its tier and the builder can read each by name. Until 2026-11-25 every job ran on macos-15 and the engine and
  contract jobs failed at install, which `continue-on-error` showed as green: Actions tested almost nothing. What runs where:

  | Job | Runner | What it runs |
  |---|---|---|
  | `engine` (thirty-six, `engine (1/36)`..`engine (36/36)`) | ubuntu-latest | the engine's `tests/unit` tier without `macos_only`, split by test file: `scripts/ci_shard_tests.py` deals every `test_*.py` under `tests/unit` to thirty-six shards, each file weighed by the stored timings (the perf ratchet's `test::` rows in `tests/perf_baseline.json`, its best time per test at or above the ratchet's noise floor, plus the floor for each `def test_` in the file, since a test with no row ran under it; no baseline file is an error), heaviest first to the lightest shard, so the shards together are the whole tier, are even by recorded time, and a new file or folder needs no workflow edit; each shard has a 15-minute job limit; shard 1 also runs the `check_spec_*` guards from the repo root as its `Spec guards` step, and its `Unit tests` step runs even when a guard is red |
  | `engine-macos` | macos-26 | exactly the `macos_only` tests of `tests/unit` and `tests/contracts`; when the engine does not install on the hosted runner, the `Install the engine` step says `NOT RUN:` with uv's reason in a notice and the job ends without red, and the tests are skipped (a NOT RUN is not a green; the Macs run these tests either way) |
  | `contracts` | ubuntu-latest | the engine's `tests/contracts` without `macos_only` |
  | `cli-mcp` (`CLI and MCP suites`) | ubuntu-latest | `fichero-cli/tests` and `fichero-mcp/tests` without `macos_only`, in the engine's environment, with the three `src/` dirs on `PYTHONPATH` as the Macs' gate runs them (#8091, 2026-12-18) |
  | `builder` (three, `Builder's own suite (1/3)`..`(3/3)`) | ubuntu-latest | the builder's own suite (stdlib plus pytest, and duckdb, its `history` extra, for the history index's tests; uv's cache keyed on `fichero-builder/pyproject.toml`), dealt to three shards by `scripts/ci_shard_tests.py tests N 3 --by-count`: each file weighed by its count of tests, since the builder has no perf baseline (#8091) |

  The engine jobs install with `uv sync --frozen --all-extras` from the one `fichero-server/uv.lock` on the engine's
  Python, 3.12 (the repo's `.python-version`; `setup-uv`'s `python-version`), never the runner's default: run 45666948572
  took 3.14 on Linux and 3.15 on macos-26, and onnxruntime 1.29.0 has no 3.15 wheel, which was why `engine-macos` failed
  at install. The Apple-only dependencies (the PyObjC frameworks of the `dev` extra; MLX is installed into the app at build
  time, not from the lock) carry `; sys_platform == 'darwin'`, so the same lock syncs on Linux and on macOS with every macOS
  version unchanged. The `engine` and `contracts` jobs then add the briefcase `requires` of
  `[tool.briefcase.app.fichero_server]` with uv.lock's versions as constraints, as `scripts/setup_venv.sh` does on the
  Macs (its step 2): spaCy's two language models come only from there. Kraken and htrmopo come only from the bundle's own
  install step, which needs a built bundle, so the runners have neither; a test that needs them starts with
  `pytest.importorskip`, as the suite's other Kraken tests do (the Macs' venv has them, `setup_venv.sh` fails without).
  A test that only mocks Kraken patches `kraken_runtime._kraken_call` and `_shim_cross_for_2d` as well, so it never
  reaches the package (`test_kraken_speed_instrument_2026_10_19.py`, `test_torch_threads_set_once_per_plan_6229.py`,
  `test_kraken_never_waits_on_use_or_build_5819.py`, `test_kraken_runtime.py`); only a test that really exercises Kraken
  gets `@pytest.mark.skipif(importlib.util.find_spec('kraken') is None, reason='kraken not installed on the hosted runner')`.
  Ruled 2026-12-27 (#7197, wave-builder-3).
  An engine started with `$FICHERO_BASE_PATH` (every test engine) makes nothing under the home's Application Support: on a
  runner with no `~/Library/Application Support/Fichero`, each engine start in run 45676804358 made it and the real-state
  guard (#5530) failed 109 tests. No engine module imports an Apple framework at import time (each import is inside the function that
  needs it), so the package imports on Linux, and no memory or process reading goes through `ctypes.util.find_library`
  off macOS (there it shells out to `ldconfig`, and a page call hung on it under a fork in run 45666948572). A test that
  needs macOS itself (PyObjC, an Apple framework or Apple Vision's worker, a macOS tool such as `plutil`, `sips` or
  `hdiutil`, APFS behaviour) carries `@pytest.mark.macos_only` (registered in `pyproject.toml`; `tests/conftest.py` skips
  it off darwin with the reason); a test already skipped off macOS keeps its own `skipif` and gains the marker, so
  `engine-macos` runs it. Every pytest run in the workflow passes `--timeout=300 --timeout-method=thread` (pytest-timeout,
  in the `dev` extra; the gates' method, #6007) and `-rfE`, so a hang ends the run with each thread's stack and a red
  names its tests. Linux torch wheels pull the CUDA libraries, so a cold Linux install is large; uv's cache keeps it to one
  download per lock. The integration and perf tiers need models, libraries and a quiet machine and stay on the Macs.
  Acceptance: `tests.yml` has one job per tier it runs, named for the tier, each with a cached uv on Python 3.12, none
  gated off a trigger; the Linux jobs exclude `macos_only` and `engine-macos` runs only it or says NOT RUN; the shards
  cover the tier once and are even by recorded time; every pytest run has the per-test timeout. Tests:
  `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_each_python_tier_is_its_own_job_with_cached_uv_and_the_engine_job_keeps_the_steps_the_builder_reads`,
  `::test_the_python_tiers_run_on_linux_with_the_unit_tier_in_thirty_six_shards_and_macos_runs_only_the_macos_only_tests`,
  `::test_the_shards_together_are_the_whole_unit_tier_each_entry_once`,
  `::test_a_file_weighs_its_recorded_test_times_plus_the_noise_floor_per_test_and_a_missing_baseline_is_refused`,
  `::test_apple_only_dependencies_carry_a_darwin_marker_so_the_lock_syncs_on_linux`,
  `::test_macos_only_is_a_registered_marker_that_skips_off_darwin_with_its_reason`.
  *Not proved:* a green Linux run of the engine shards. Run 45676804358 (the first complete one, every shard inside its
  limit) had 187 failed and 198 errors; the real-state, spaCy, Kraken, Apple Silicon, Apple Vision, macOS-tool and APFS
  ones are fixed or marked, and the rest are listed in the report of that commit for the next run to confirm.
- `ci.hosted-decides-after-agreement` [PARTIAL] (#8426) — a hosted rung becomes authoritative for trains after 10 agreeing report rows with the local run and none disagreeing in the last 10; one disagreement returns it to report mode and alerts. Built for `swift-tests` (`hosted_swift.deciding`, read by the train's Swift rung) and `whole-tests` (`hosted_whole.deciding`: a hosted green stands for the Macs' run; anything else runs on the Macs, and a hosted red against a Mac green is the disagreement). Deciding applies only in `report` modes (`hosted_swift` `report`/`report-yml`, `hosted_whole` `report`); `hosted_whole = "rung"` (#9171, `local.train.whole-tests-first-green-wins`) has no report rows, so it does not decide; a deciding train whose hosted run is not green runs the Macs and journals a report row with both verdicts, so a disagreement ends it. `compile` has no train rung or report rows, so it has nothing to decide. Unbuilt: a train-level test of the Swift deciding branch in `train.real_runners` (the closure has no harness), and a sampled Mac check of a hosted green while deciding. Test: `fichero-builder/tests/test_hosted_swift.py::test_ten_agreements_make_it_decide_and_one_disagreement_returns_it_to_report` (the id mapping of #8638 leaves the decision rule as it is); `fichero-builder/tests/test_hosted_whole.py::test_ten_agreements_make_whole_tests_decide_and_one_disagreement_returns_it_to_report`. The report thread end to end (#8737; the report-yml branch has a harness through `real_runners`, the deciding branch none): `fichero-builder/tests/test_hosted_swift.py::test_a_whole_train_swift_rung_on_report_yml_decides_on_the_mac_never_waits_for_github_and_journals_one_report_row`.
- `local.train.area-testers` [PARTIAL] (#9183) — each train area names the testers that may give its train a verdict, in `[train.<area>].testers` (`train_areas.TESTERS`: `hosted-linux`, `mac`, `hosted-macos`, `mac-swift`; docs names none, its verdict is the guards). `builder` and `engine` name `hosted-linux` and `mac`; `app+engine` names `mac-swift` and `hosted-macos`. Once `hosted-linux` and `mac` are named and the area's own `train-python-report` rows (they carry `area`) agree on 18 of the last 20 trains (`journal.agreement`), a hosted whole-tests green answers alone (`hosted_whole.alone`, journalled `train-python-decide`); otherwise GitHub only reports or races. Unbuilt: `[train.app]` has no table (the code defaults hold); the macOS and Swift testers are named but not read by a train rung; `hosted_whole = "rung"` writes no agreement rows, so the count fills only in `report` mode. Test: `fichero-builder/tests/test_hosted_whole.py::test_a_builder_train_lands_on_a_github_green_alone_once_agreement_holds`.
- `ci.python-sharded-on-linux` [PARTIAL] (#8426) — the whole Python tests of a train run on hosted Linux as `[ci].python_shards` head legs (default 8, 1 to 12), dealt by test count with `scripts/ci_shard_tests.py --plan`; the caller of the whole-tests run passes the count to `python-check.yml` as its `shards` input, while a lane check's run sends none and keeps the split of about 600 tests a leg. The rung is green only when every planned head shard reports success: a run that ended success but lacks a head shard is none (`hosted_whole.shard_verdict`, read by `actions.fetch_python`), never a green. Not built: the rerun once of a shard that failed for infrastructure. Built note (#8126): the ladder-hook tests of `test_ci_hosted_python.py` answer a fake sha as a missing object, so they never lazy-fetch from origin in a partial clone. Tests: `fichero-builder/tests/test_hosted_whole.py::test_eight_shards_cover_every_test_file_once_and_a_missing_shard_is_not_run`, `fichero-builder/tests/test_hosted_whole.py::test_the_leg_count_is_capped_at_the_most_shards_a_plan_deals`, `fichero-builder/tests/test_ci_hosted_python.py::test_a_sharded_run_is_green_only_when_every_head_shard_reports_success_and_dispatches_the_leg_count`, `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_python_check_plans_with_its_own_script_and_runs_one_job_per_planned_leg`.
  Built (#8474): the base leg is red only when pytest exits 1 (a failing assertion); exits 2 to 5 (interrupted, collection, internal, usage, no tests) print `NOT RUN` and fail the leg without being a red. Test: `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_the_base_leg_is_red_only_on_a_failing_assertion_and_every_other_failure_is_not_run`.

## Swift on Actions

- `ci.swift-on-actions` [PARTIAL] (#6600; the job and its shape test are in the tree, no run of it on GitHub has been read yet) —
  job `swift` of `tests.yml` builds the app scheme `Fichero (Dev Local)` (the one that does not embed the engine) with
  `build-for-testing` and runs the Swift unit tests (`-testPlan fichero -only-testing:FicheroTests`; never the UI plans), signing
  off, on the newest hosted macOS runner (`macos-26`). It selects its Xcode explicitly: the project needs Xcode 27
  (`LastUpgradeCheck = 2700`, deployment targets 27), so the job looks for `/Applications/Xcode_27*.app` and `xcode-select`s it;
  when the hosted image has none, a `Swift NOT RUN` notice names the Xcodes it has and every later step is skipped, so the job is
  not red and not green. DerivedData and the cloned Swift packages are cached under `.ci/`, keyed on the app project's
  `Package.resolved` and the Xcode major. It runs on pull requests, train pushes, a nightly schedule against integration's tip (06:00 UTC) and by hand, never on a lane or integration push (#8091, 2026-12-18: integration's pushes run the Python tiers only, the newest sha cancelling the run before it, because whole runs queued behind the account's concurrent-job cap; engine-macos runs on the same triggers as this job).
  Acceptance: the shape test below. Test:
  `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_the_swift_job_selects_its_xcode_says_not_run_without_it_caches_by_package_resolved_and_skips_lane_pushes`.
  Was: the runner `macos-26` above; the job now runs on `xcode-27` (the hosted image named for its Xcode) and is report-only on every branch, a `train/` branch
  included: a red Swift build never reaches `train-gate` (`continue-on-error: true`).

- `hosted.swift-job-builds-warm` [PARTIAL] (#7762; measured on a trial workflow, the first run of `tests.yml` with it is not read yet) —
  the `swift` job builds warm. Before, every push was a cold build of 37 to 41 minutes: its cache save was skipped whenever the
  tests failed (every run while the base has known Swift reds), and a fresh checkout gives every file a new mtime, so Xcode
  rebuilt everything; one integration push held one of the 5 free macOS slots for about an hour. Now the DerivedData and
  SwiftPM cache is saved under a key that carries the run id by a step that runs `always()`, restored by the newest entry of
  the same Xcode and package set; each unchanged tracked file (same git blob) gets its mtime back from a manifest saved with the
  cache; and the build runs with `COMPILATION_CACHE_ENABLE_CACHING=YES`. Measured on the trial branch (runs 49440687182 cold,
  49450210117 and 49453197393 warm): build 37 to 41 minutes cold, 3 to 7 minutes warm; the whole job about 20 minutes.
  Acceptance: the second integration push after this lands shows the build step under 10 minutes. The job stays report-only
  and runs the same test plan. Test: `test_the_swift_job_selects_its_xcode_says_not_run_without_it_caches_by_package_resolved_and_skips_lane_pushes`
  (the cache step keeps its name, its package key and both paths).
  Changed 2026-12-23 for `swift.yml` (#8489; then `tests.yml`'s `swift` job and `swift-shards.yml`'s build job too, through `scripts/ci_free_disk.sh`, with `swift2-`/`shards2-` prefixes and their own verdict artifacts, `swift-verdict` and `verdict-build`; their keys keep the run id and the candidate): 18 of `swift.yml`'s last 30 runs
  died "No space left on device" while the cache restored (51329517706, 51302878927, 51259664532; four push runs read green
  under `continue-on-error`), because the entry held `CompilationCache.noindex`, whose sparse store tar writes back in full.
  `swift.yml` now frees the disk before the restore (the other Xcodes, simulators in the macOS modes, Android, .NET, GHCup,
  CodeQL), builds with `COMPILATION_CACHE_ENABLE_CACHING=NO` (as `local.pace.xcode-27-caching-and-explicit-modules` says until
  it is measured), never saves that store, restores with `actions/cache/restore` under a new `swift2-` prefix (an old entry
  would fill the disk again), builds cold when a restore leaves under 10 GB free, and saves at most one entry per mode per hour
  (the key ends in the UTC hour, not the run id, so one run's entry no longer pushes the rest out of the 10 GB repository cache),
  and only an entry of 8 GB or less. A test host that never reached the test runner is rerun once (only that launch fault; a
  test that ran is never rerun), and every job that got a runner uploads `swift-verdict-<mode>` (green, red-build, red-tests,
  infra, not-run or cancelled). Tests (`fichero-server/tests/unit/scripts/test_github_ci_files.py`):
  `test_hosted_swift_jobs_build_without_the_compilation_cache_and_read_only_new_prefix_entries`,
  `::test_hosted_swift_jobs_free_the_disk_before_the_cache_restores`,
  `::test_hosted_swift_jobs_never_save_the_compilation_cache_store_and_cap_the_entry_at_8_gb`,
  `::test_hosted_swift_jobs_upload_a_verdict_whatever_happened`.

- `hosted.swift-on-integration` [PARTIAL] (#8091, manager 2026-12-18; no run of it read yet) — `swift.yml` builds and unit-tests
  the macOS app on every integration push that touches `fichero/`, report-only (`continue-on-error` on a push) until five green runs
  are read, beside the iMac and Pro gates, never instead of them. The repo is public, so the standard `xcode-27` runner is free
  (5 macOS jobs at once); an `-xlarge` runner is billed and never used. Its pushes share one concurrency group that is never
  cancelled, so integration holds at most 1 running + 1 pending macOS job (the newest pending push replaces an older pending
  one), leaving 4 of the 5 for tries and trains. A dispatch runs one mode on a given head: `compile` (build-for-testing),
  `tests` (build-for-testing, then all of `FicheroTests` or the given test ids, each checked against
  `FicheroTests(/Name){0,2}` before it reaches xcodebuild) or `ios-sim` (a generic iOS Simulator build); each mode has its own
  DerivedData cache (the steps and the warm-build manifest of `hosted.swift-job-builds-warm`). No secrets, no deploy, read-only
  contents. The job summary names the cache state (cold or warm) and the build and job minutes. A dispatch is never
  `continue-on-error`: a try's red build is a red run.
  Acceptance: the shape test. Test:
  `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_swift_yml_runs_integration_pushes_report_only_on_free_xcode_27_one_group_never_cancelled_and_three_modes`.
  Built 2026-12-21 (#8309): the one exception is the cache step ("DerivedData and SwiftPM cache"), which is `continue-on-error` with a
  10 minute timeout in `swift.yml` and `tests.yml`, so a cache fault is a cold build. `fetch_swift` reruns once a run that failed before
  its first Build step, and a second such failure is state `none` (infra), never red; a failure at or after Build stays red. Tests:
  `fichero-builder/tests/test_hosted_swift.py::test_a_swift_run_that_fails_before_its_build_step_is_rerun_once_and_then_infra_never_a_red`,
  `::test_a_swift_run_whose_rerun_after_a_cache_fault_goes_green_is_green_and_a_build_failure_is_still_red`.

- `hosted.swift-try` [PARTIAL] (#8091, owner design 2026-12-18; routes (a) and (b) built, (c) off at 0 hours) — a worker proves a
  Swift change with `builder try --compile` (build-for-testing) or `--swift-tests [FicheroTests/Suite[/test] ...]`; it never runs
  Xcode's tools itself. The loop takes the request as it takes every try (bundle, the public-boundary check and gitleaks, fail
  closed) and routes it: (b) first, `swift.yml` on GitHub's free `xcode-27` runner, dispatched from the land branch so
  integration's warm DerivedData cache is read; (a) only while GitHub's Swift share is full or GitHub cannot run it, the first gate
  (`[check].worker_test_remote`, then `build_remotes`) whose locks come free within 10 s builds the head in its own `worker-tree`
  and `derived-worker-test`, never a train's tree (an offline or busy Mac is not free); (c) Xcode Cloud only when
  `[ci].xcode_cloud_hours_month` > 0 (0 today). The order is a manager ruling on velocity (2026-12-18, replacing the owner's
  a-before-b): the iMac's check slots are the bottleneck, so a try never takes one while a free GitHub Mac exists. Swift tries hold at most 2 of GitHub's 5 macOS
  jobs, inside `[ci].try_share`. A try's warm build time is its distance from integration's last cache (measured 2026-12-18:
  cold 39.6 min; warm 11.0 min one push behind; 43.3 min warm but about 2 h of Swift merges behind), so a try builds its head
  rebased over the land branch's tip, never an old base; `swift.yml`'s summary names the cache's run and the files changed since. The result file gains `where` (imac | pro | github | xcode-cloud) and keeps the head sha; a red
  lists the compiler errors and failed test cases. A Swift try that cannot start says NOT RUN, never a local fallback. A try is
  advice, never a landing pass: the review and the train still run the real Swift rung, and when that rung is red on the sha of a
  green Swift try, the loop raises one `try-lies` alert naming the try's route. Tests:
  `fichero-builder/tests/test_try_run.py::test_a_swift_try_dispatches_swift_yml_from_the_land_branch_says_where_and_never_falls_back_to_the_workers_tree`,
  `::test_a_gate_try_takes_the_first_free_gate_and_skips_a_busy_or_offline_one`,
  `::test_a_swift_try_goes_to_github_first_and_takes_a_gate_only_while_githubs_share_is_full_or_github_cannot_run_it`,
  `::test_a_green_swift_try_the_ladder_fails_on_a_swift_rung_for_the_same_sha_is_one_alert`.
- `hosted.daily-on-github` [PARTIAL] (#8091, manager 2026-12-18; built, off until `[ci].daily_hosted` is set) — a daily build named in `[ci].daily_hosted` (`ios-sim`, `tests`)
  runs as `swift.yml` (mode `ios-sim`, or `compile` for `tests`) on `xcode-27` at the land branch's tip instead of on the iMac; when
  GitHub cannot run it the Mac builds it as before. Unset, every daily build stays on the Mac. Test:
  `fichero-builder/tests/test_daily_lock.py::test_a_daily_build_named_in_ci_daily_hosted_is_built_by_swift_yml_on_github_and_the_mac_builds_the_rest`.

## Xcode Cloud

- `ci.xcode-cloud-swift-only` [PARTIAL] (#6600; the repository side is in the tree, the App Store Connect side is the owner's
  and not done) — Xcode Cloud, if it is used, builds and tests Swift only: the app schemes and the Swift test target. It never
  runs Python: no engine tests, no guards, no engine (Briefcase) build. Python stays on GitHub Actions and the Macs.
  Built (2026-11-25): `fichero/ci_scripts/ci_post_clone.sh` (beside the project, where Xcode Cloud looks): it refuses a
  scheme that embeds the engine (`*Embedded*`, `App Store`) with its name, trusts the packages' plugins and macros, and starts
  no Python interpreter. `fichero/ci_scripts/ci_pre_xcodebuild.sh`: for the test build only (`build-for-testing`,
  `test-without-building`) it deletes `keychain-access-groups` from `fichero/fichero/Fichero.entitlements` in Xcode Cloud's
  checkout. The unit tests run inside Fichero.app (TEST_HOST), and that restricted entitlement is honoured only with a
  provisioning profile listing the Mac; Xcode Cloud's test Mac is in none, and build 4's `Test - macOS` ended "Failed to
  install or launch the test runner" (RunningBoard error 5). The app already falls back when the keychain group is missing
  (`OwnerKeyStore.needsLocalFallback(-34018)`), and the host never starts an engine under XCTest (`isRunningXCTests`).
  Not proved until an Xcode Cloud run reads green: the error-5 cause is inferred, not read from a log. Acceptance: every
  `ci_scripts/ci_*.sh` starts no Python and is executable; the pre-xcodebuild script touches only that key, only for the
  test build. Test:
  `fichero-server/tests/unit/scripts/test_github_ci_files.py::test_xcode_cloud_scripts_never_start_python`.

  The workflows (what runs on which trigger):

  | Workflow | Start condition | Scheme | Actions |
  | --- | --- | --- | --- |
  | `Swift PR` | a pull request to `integration` whose changes touch `fichero/` | `Fichero (Dev Local)` | Build (macOS); Test (macOS) with test plan `fichero` (`FicheroTests` only) |
  | `Swift integration` | a push to `integration` touching `fichero/` | `Fichero (Dev Local)` | Build (macOS and iOS); Test (macOS) with test plan `fichero` |
  | (none) | lane branches, schedules, tags | — | lane checks stay on the Macs; UI plans and the embedded and App Store schemes never run here |

  Budget: the free tier is 25 compute hours a month. At about 15 to 25 minutes a run (a measured run will say), that is roughly
  60 to 100 runs a month, so the file-change condition matters: a PR that touches only `fichero-server/`, `scripts/` or docs
  starts no Xcode Cloud run. If a month's usage passes 20 hours, `Swift integration` is the one to switch off first; GitHub
  Actions (`ci.swift-on-actions`) stays the second reading.

  The owner's clicks (App Store Connect and Xcode; no worker or script does these):
  1. Xcode: open `fichero/fichero.xcodeproj`, Product > Xcode Cloud > Create Workflow, choose the `Fichero` app product, and
     grant Xcode Cloud access to the GitHub repository when asked (App Store Connect > Xcode Cloud > Settings > Source Code).
  2. Edit the workflow: name it `Swift PR`; Environment: the Xcode 27 release, macOS latest; Start Conditions: remove the default
     branch condition, add Pull Request Changes, source branch any, target branch `integration`, Files and Folders: `fichero/`.
  3. Actions: remove the default Archive; add Build (platform macOS, scheme `Fichero (Dev Local)`) and Test (platform macOS,
     scheme `Fichero (Dev Local)`, test plan `fichero`); Post-Actions: none.
  4. Duplicate it as `Swift integration`: Start Condition Branch Changes on `integration`, files `fichero/`; add Build for iOS.
  5. App Store Connect > Users and Access > Xcode Cloud usage: note the month's compute hours after the first week.

## Repository settings

- `ci.settings-are-the-owners` [GAP] (#6600) — secret scanning, its push protection, Dependabot alerts and security
  updates, and code scanning as a required check on `integration` are repository settings. The owner switches them
  on; no workflow, script or builder verb sets them, and a worker has no token that could. Until they are on, a
  secret is caught only by the gitleaks scan of `ci.security-workflow` and the builder's own security rung; the builder's `unit` rung
  pushes a batch head only after its own gitleaks scan and the land boundary patterns are clean (`ci.builder-reads-actions`).

## The builder reads the results

Still the design and not built (the `ci.builder-reads-actions` bullet below is what is built): the security rung's scanners may be
  taken from the `security.yml` job `scanners` the same way, and CodeQL alerts are read from code scanning for the head sha and listed in
  the review prompt under SECURITY SCAN as reported, never as a gate. The `build`, `perf`, red-on-base and review rungs never come from GitHub.

- `ci.builder-reads-actions` [PARTIAL] (#6600) — `builder check` takes the GitHub Actions run of the batch head as the `unit` rung.
  `[check].actions` in `harness.toml` lists the rungs Actions may supply (`["unit"]`; `guards` is not read from Actions: the
  `Spec guards` step runs only `check_spec_*.py` and runs the head's own workflow and scripts, so it is neither every guard nor the pinned copy);
  `[check].actions_timeout_s` (default 1500) is how long it waits. For a listed rung, in the loop with the loop's credentials
  (a worker never calls it): once the land boundary patterns (`[land].boundary`) have no hit over `since..head` and the `security` row shows gitleaks ran over the batch with no new finding (whatever `[check.security].enforce` says; a skipped, not-run or refused `security` row blocks it), the batch head is force-pushed to `refs/heads/lane-<lane>` on origin, where `<lane>` is the lane the loop is checking (`do_check` passes it down; never the HEAD of the engine repo, which judges every lane), and only when the head is the tip of that lane's `work-<lane>` ref (`tests.yml`
  runs its Python jobs on that push; `ci.Hosted.push`), then `ci.wait` polls the check runs of exactly that sha (the commit's `check-runs` endpoint)
  until all thirty-six `engine (N/36)` check runs are `completed`; they must belong to one Actions run, whose jobs are read through `ci.Hosted.jobs` for the conclusions of the
  step `Unit tests` (rung `unit`) of every `engine (N/36)` job (the `contracts` and `builder` jobs are not read). The rung is green only
  when all thirty-six jobs are present and each `Unit tests` step is `success`; fewer than thirty-six jobs is no usable run. The jobs are `continue-on-error`, so the run's own conclusion
  is never read. A green step is the rung's green and its row says `from GitHub run <id>`; a red step is the rung's red, with the
  tail of `gh run view <id> --job <job> --log-failed` of each red job (`ci.Hosted.failed_log`) as the fix brief. No finished run of that sha within the timeout, a run for another sha,
  no `gh`, no network, a boundary hit, a `security` row that is not a clean gitleaks scan (nothing is pushed), a failed push, a bad reply, no lane named, a lane name that is no branch name, a head that is not the tip of `work-<lane>`: the rung runs on the Macs as before and the
  journal gets one `check` row (`state = actions-local`) with the reason, and `unit` runs the selected tests on the Macs. Acceptance (a fake `gh`, a local bare origin; tests in
  `fichero-builder/tests/test_actions_rungs.py`): a green run (thirty-six `engine (N/36)` jobs) supplies the rung and the head is on origin; a red `Unit tests` step
  in any one shard is the rung's red with the failing lines; fewer shards, no run, a run for another sha, a run `in_progress` and a `gh` that exits non-zero each run locally with the head already on the bare origin (the push comes before the wait); a rung
  not listed, no lane named, a head that is not the tip of `work-<lane>`, a lane name that is no branch name, a boundary hit, and a `security` row that is report-only with a gitleaks finding, skipped as not required, not run or missing each run locally and leave the bare origin without the head (nothing is pushed). A red already on the base is not told apart: the rung reads the whole engine tier of the head's run with no comparison against the base, so until the tier has a green Linux run (see *Not proved* under `ci.python-tiers`) a `unit` red may be a base red, and the fix brief carries the failing lines for the reader to judge. With the engine repo's HEAD on another lane's branch, only `lane-<lane>` of the checked lane is pushed. With no `[check].always_tests` the `unit` rung is off locally, and Actions does not turn it on: `local()` answers (the rung's skip) and nothing is pushed, whatever `[check].actions` lists. Built: the push and the `unit` rung (`guards` always runs locally), off in this repository: no `.toml` here sets `[check].always_tests`, so the `unit` rung is skipped and never reads Actions; not built: reading the security
  scanners and CodeQL alerts from Actions, and a real run against GitHub (nothing here has run `gh` for real yet).

## What the builder reads from Actions and what it runs on the Macs

- `ci.actions-or-local` [PARTIAL] (#6600) — each check has one place it may come from; the table says which. Everything Swift,
  red-on-base, perf and security stays on the Macs. Acceptance: every rung's row names its source, `local`, a runner, or
  `from GitHub run <id>`; a rung in the last two rows of the table never names a GitHub run (only the `unit` rung is
  wrapped by `from_actions`; `fichero-builder/tests/test_actions_rungs.py` covers a listed and an unlisted rung). No guard checks
  the table against the code yet.

| Rung | Where it runs |
| --- | --- |
| `unit` (engine `tests/unit`) | Actions `Unit tests` step of all thirty-six `engine` jobs when `[check].actions` lists `unit` and `[check].always_tests` is set (it is not in this repository, so the rung is skipped); no usable run: the selected tests run on the Macs |
| `guards` (every `scripts/check_*.py`) | the Macs, against the pinned copy; the Actions `Spec guards` step is not the rung |
| `ready`, `diff-bound`, `red-on-base`, `contract-current`, `since-guards` | the Macs |
| `security` (bandit, semgrep, gitleaks, osv-scanner) | the Macs; `security.yml` is not read yet |
| `build`, Swift tests, `perf`, review | the Macs, never Actions |

Not rungs, not read by the builder yet:

| Check | Where |
| --- | --- |
| CodeQL | code scanning alerts for the head; never run locally, never a gate in the builder |
| Dependabot | its pull requests and alerts live on GitHub |
| Builder's own tests, contract tier | the Macs; the `builder` and `contracts` jobs of `tests.yml` are not read yet (`ci.python-tiers`) |
| Nightly verify, DMG, notarize, smoke, publish | the Macs, never Actions |

## Decisions

- 2026-12-19 owner: Swift compiles and tests run on GitHub's runners. (moved from the master plan of 2026-11-28, §0.3 (2), #8514)
