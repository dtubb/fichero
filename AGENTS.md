# AGENTS.md: the Manager's Manual

This is the operational manual for the **manager**: the interactive agent session that keeps the plan, feeds and
rules the builder, integrates, tests and pushes. A person working in the repository reads it too (`CLAUDE.md` is a
thin pointer here). Product north-star: `CONSTITUTION.md`.

**Workers do not read this file.** A builder worker's rules are its own prompt, assembled by
`fichero-builder/fichero_builder/profiles.py` from `fichero-builder/agents/` (common, roles, stacks, projects,
adapters), plus its brief. To change what workers do, change those files, not this one. How the whole process
works: `docs/contributor_manual/how-fichero-is-built.md`. The builder: `fichero-builder/README.md`.

Work lands on `integration` through the builder's merge trains. The hard rules are at the end
("Rules I Don't Break") and under "Handoff".

**The one plan (owner, 2026-12-23, #8513/#8514).** The plan is the public GitHub Project "Fichero 1.0"
(https://github.com/users/dtubb/projects/16): one milestone per spec, in build order (each milestone's description
starts "Build order: N of M"); inside a milestone the order of work is the issue order in the Project, and the builder
tells each worker its step's place. `docs/contributor_manual/specs/milestones.txt` is a snapshot of that order,
generated from GitHub so the guards run offline; never hand-edit it, and read it only through
`fichero_builder.target_milestones`. The owner's rulings live in each spec's `## Decisions` section, dated; open
questions in its `## Open questions`. Specs hold no build order, and there is no other plan file
(`scripts/check_spec_milestones.py` refuses one). The vocabulary stands: a Recipe has Steps; a Step is a graph of Tools;
each Tool has its own instructions and typed inputs.

---

## Who Verifies What

- **Worker**: lints and tests **only its own diff**, then commits. Backend: `ruff check` + `pytest` on the area you touched. Swift: `swiftlint`. A worker does not compile the whole app or run the full suite.
- **Manager / integrator**: owns the Xcode build, the full `FicheroTests` run, and the cross-stack gate before anything merges (one Xcode, the backend on :8765).

Activate the virtualenv first (`source .venv/bin/activate`, see `CONTRIBUTING.md`), then
call the tools on `PATH`. Run everything from the repo root of the tree you are editing.

```bash
# Backend — PYTHONPATH=fichero-server/src on every Python command. The CLI and
# MCP products live in sibling trees (#4227); tests reach them via the conftest
# sys.path seam, but lint them explicitly:
PYTHONPATH=fichero-server/src:fichero-cli/src:fichero-mcp/src ruff check fichero-server/src/ fichero-cli/src/ fichero-mcp/src/
PYTHONPATH=fichero-server/src pytest fichero-server/tests/unit/
# Engine for the Dev Local scheme (Debug config never spawns one). UDS only;
# the default socket IS the container path the scheme dials (#4222), so no env
# var is needed. Check `pgrep -fl "Fichero Server"` first: an engine already on
# that socket is a Dev Embedded app's own — quit that app.
FICHERO_BASE_PATH="$HOME/Fichero Dev Test/state" ./fichero-server/scripts/start_fichero_server.sh --uds
# CLI / MCP need the HTTPS engine instead (app quit, or a scratch library):
FICHERO_BASE_PATH="$HOME/Fichero Dev Test/state" bash fichero-server/scripts/start_fichero_server.sh   # HTTPS :8765; app pins it fail-closed — never bare uvicorn/HTTP, #2538
# Both launchers REFUSE to start without FICHERO_BASE_PATH set to a scratch folder (never the app's default library
# folders ~/Fichero*, the app's state dir or an app container, #5924). Only the owner, on purpose, by hand: FICHERO_ALLOW_REAL_STATE=1
# ./fichero-server/scripts/start_fichero_server.sh --uds  (no script or agent ever sets it). It lifts only the
# unset-base and default-state-dir refusals: ~/Fichero* and the app containers stay refused.

# Swift — lint your diff; the manager runs the build + test (prefer the Xcode MCP)
swiftlint lint fichero/fichero/
```

**`Fichero (Dev Embedded)` is the RUN scheme** (design lead, 2026-08-04); **`Fichero
(Dev Local)` is the TEST scheme.** Dev Embedded's config is `Dev Embedded`, not
`Debug` — `DEBUG` is undefined, so `EngineConfig.engineProvisioningStrategy()`
resolves to `.releaseEmbedded` and **the app spawns and owns the bundled engine**
on the same UDS socket a hand-started `start_fichero_server.sh` uses
(`EngineConfig.udsSocketPath`) — stop any hand-started engine first, or you get
two engines on one socket. The embedded engine is also UDS-only (no TCP, no TLS),
so **the CLI and MCP server cannot reach it**; to exercise CLI/MCP, run a
`start_fichero_server.sh` engine (HTTPS `:8765`) instead — app quit, or against a
scratch library (two engines must never open the same DuckDB).

Dev Local's config IS `Debug`, resolving to `.debugExternal`: it never spawns
and *requires* a developer-run engine (not bundled in Debug, #3042) — the
opposite requirement of Dev Embedded. Swift optimization is `-Onone` in both;
they differ in who owns the engine, not in speed.

**Which tests the gates actually run — and what they deliberately skip.** Every
gate (`verify_python.sh`, `verify_all.sh --standard`, `build-and-validate.sh`)
covers `fichero-server/tests/unit/` plus, in `verify_all`, `tests/contracts/`.
**`fichero-server/tests/perf/` is run by NOTHING automatically** — run it on
purpose via `scripts/verify_perf.sh` (~50 min).

Do NOT reach for the whole-tree `pytest fichero-server/tests` form: it silently
pulls in the perf suite and takes ~70 minutes (two perf tests alone were 73% of
a measured 4219s full run, #4039) — they're SLOW, not hung, and print nothing
under `-q` for ~25 min each; `verify_perf.sh` streams progress instead.

A perf run and an Xcode build together can push the machine past the load
where the OS starts killing processes — check `pgrep -f xcodebuild` before
starting either the perf suite or a whole-tree pytest run.

**Working in a git worktree?** A worktree has no `.venv` of its own. Activate the one from
your main checkout, but keep `PYTHONPATH=fichero-server/src` **relative to the worktree**
— the venv is an editable install pointing at the main checkout, so without it you lint
and test the *other* tree and get a green run that means nothing. Never write an absolute
path to a checkout or its `.venv` into a doc or a script; it is only true on one machine.

- **Backend API changed?** `start_fichero_server.sh` **auto-syncs the OpenAPI client on startup** (default;
  `--no-sync`/`--fast` skip it), so a normal server restart regenerates the committed client for you
  — then commit the regen. Run `./fichero-server/scripts/sync_openapi_schema.sh` directly only when
  you changed the API but aren't restarting the server. (Skipping the sync → the Swift build breaks
  against a stale client.)
- **Ship tests with the change.** Every SwiftUI fix or feature lands with new/updated unit tests in the same commit; write the failing test first for a bug. Test the logic (state, predicates, builders, ID parsing) rather than the rendered pixels, and eyeball pixels by running the built app.
- **Risky diff?** Anything touching auth, file I/O, network, secrets, or keychain → run `/security-review`.

**Testing manual: `docs/contributor_manual/TESTING.md`.** Short version:
`fichero/Tests/Unit/general/` mirrors `fichero/fichero/` — a new test goes in
the matching folder (plus `Transport/`/`Contract/` buckets); shared specimen
files live in `test-fixtures/files/`, resolved ONLY via `tests/fixture_paths.py`
/ `TestFixtures.swift`; seeded libraries come only from `seed_test_library.py`;
the coverage ratchet (`scripts/check_coverage_ratchet.py` + `coverage-baseline.json`)
fails any run whose coverage drops — baselines move only by deliberate
`--update-baseline` commits.

**Design-led surfaces carry ONE name across FOUR places** (guardrails enforce, in the builder's
checks on the Macs and on GitHub's hosted runners): a spec `docs/contributor_manual/specs/<name>.md`, a GitHub milestone named `<name>`
(its description points back at the spec), a **user-manual section** that tells a USER about the
surface, and a test tag of the same area name **front and back** — Swift `@Tag` in
`fichero/Tests/Unit/general/TestTags.swift`, pytest marker in `fichero-server/pyproject.toml`.
`scripts/check_specs_have_tests.py` binds spec↔test; `scripts/check_spec_milestones.py` binds
spec↔milestone; `scripts/check_spec_manual_refs.py` binds spec↔manual.

Approving a spec means: flip `Status: APPROVED`, declare `Milestone: <name>` (a name on the target list,
`docs/contributor_manual/specs/milestones.txt`) and `Phase: <1-7>`, declare `Manual: <path>` (not TBD), and cite the
spec from ≥1 test. A spec carries no Build order: the order of work is the milestone's issue order in the GitHub
Project. See `docs/contributor_manual/TEST-TEMPLATE.md` and `specs/_TEMPLATE.md`, the one spec template.

**No orphans, both directions** (creative-director, 2026-09-17). The three checks above only look
OUTWARD from a spec; they cannot see a milestone with no design behind it, or a shipped surface the
manual never mentions. Run `python scripts/audit_spec_milestone_manual.py` for the bidirectional
coverage table (milestone→spec→manual, and spec→milestone/manual). Rules of thumb:
- A **surface** milestone (something a user sees: a view, a pane, an editor) MUST earn a spec and a
  manual section. Work with neither is work nobody designed and nobody was told about.
- A **workstream** bucket (Bugs, Docs, Performance, Ratchets, Hygiene, Testing) is a lane, not a
  design — it does not need a spec. Do not manufacture ceremony for these.
- `Manual: TBD — <what the section must explain>` is the sanctioned way to record a known gap on a
  DRAFT: visible and filed, never silent. TBD blocks APPROVED.

---

## Handoff — state, machines and the rules that apply in any harness

Machine values (host aliases, absolute paths, the worktrees folder, which Mac is which) are local config: they live
in the builder's live `harness.toml` and the gitignored handoff notes, never in this public file.

Read this first when you pick the work up from another session or another tool (Claude Code, OpenCode, Codex). Nothing below depends on one harness's memory.

**Where state lives.** GitHub issues and milestones are the source of truth: the milestone is the spec, labels say order and kind within it (`step:N.M`, `type:*`, `priority:*`, `needs-spec`, `needs-your-decision`, `needs-your-test`, `status:blocked`), and the milestones' build order (the GitHub Project; its offline snapshot `docs/contributor_manual/specs/milestones.txt`) says which milestone is worked first; the harness keeps all of it current after landing, never a person by hand (spec `docs/contributor_manual/specs/harness/issues-and-labels.md`). `STATE.md` (current state, "Next Session — Start Here"), `HISTORY.md` and `MEMORY.md` are gitignored and live in the main (repo-root) checkout, not in a worktree. Branches: `integration` is what is tested and pushed; `main` is only ever fast-forwarded by the manager locally, and pushed to GitHub only by the maintainer. Unfinished work is kept as commits on its own branch (never merged half-done): `c-batch-store` (#5711 run-log lines; its fold at open is too slow), `b-residues` (#5713 WebKit test flake).

**Commands that matter.**
- Dev engine for the Xcode "Fichero (Dev Local)" scheme: `scripts/start_dev_local_engine.sh` (restarts it from this checkout; scratch base `~/Fichero Dev Test/state`). The maintainer runs the app from Xcode; you restart the engine, the maintainer presses ⌘R.
- Engine suite on a second Mac (the runner): ssh to it (its host alias, bare test repo and check worktree are in the local handoff notes), then `scripts/m4_suite_by_dir.sh <out-dir>` (one pytest per test directory; wait for `DONE` in `SUMMARY.txt`). Push the commit there with `git push -f <runner>:<bare-test-repo> <sha>:refs/heads/check`, then in the runner's check worktree `git fetch <bare-test-repo> check && git reset --hard FETCH_HEAD`. Use it only when idle and on AC; never fill its disk.
- Contract regen without a Swift toolchain run: `FICHERO_FEATURE_TIER=dev FICHERO_PYTHON_BIN=<venv>/bin/python bash fichero-server/scripts/sync_openapi_schema.sh` (put a stub `swift` that prints "Build complete" first on PATH to skip the 7 GB client build); then `check_contract_identity_current`, `check_openapi_route_set_current`, `check_mcp_generated_current`.
- Real-run check of onboarding on a scratch project: `scripts/realrun_check.py "~/Fichero Dev Test/<project>.fichero" --redo read-a-line,find-names-tag-words` (it refuses any other path).

**Rules from the maintainer that outlive a session.**
- Real data is never touched by tests, workers or experiments: the app's default library folders (`~/Fichero*`), the owner's research collections, the engine's state folder, and the saved app containers (restore only when told; the local handoff notes name them). Use a scratch copy under `~/Fichero Dev Test`, the one folder the dev scripts accept.
- Push only `integration`, and only after the gates are green (combined tree: app suite + engine suite + every guard). Never push `main`, tag, or release without the maintainer. Never print the Hugging Face token or enter a password.
- **Mac unit tests run from a GUI-session shell, not a sandboxed agent shell** (#6111): WebKit's web-content process cannot start under a sandboxed shell, so `ReaderAllHitsTests` and `ReaderTranscriptWrapTests` (a real `WKWebView`) fail there with "error 159 - Sandbox restriction". They now fail with that cause named (`WebKitProbe`); they are never skipped. A red from them in an agent shell is the shell's, so rerun them from a GUI-session shell before calling the code wrong.
- No `xcodebuild test` while the maintainer is using the app (the test host shares its bundle id and quits the running app). One `xcodebuild` at a time. Do not take over the screen.
- Models trained from a contributor's transcriptions are trained but never released. No change to a shipped dependency (`pyproject.toml`) without the maintainer. Do not author `docs/user_manual/`. Do not quote the maintainer verbatim in specs.
- Cost: use the cheapest model that will do; spawn no subagents unless asked (and then the smallest model). Fix 5–10 issues in one milestone, then test once; test to the spec; do not spend the session testing.
- **Test to spec, as practised.** (1) Write or amend the spec entry first: a behaviour ID, tagged `[OK]`, `[PARTIAL]`, `[GAP]` or `[BROKEN]` (the last two cite an issue). (2) Write the test from the spec's words and see it fail (red) before the fix. (3) The test cites the spec ID, and the spec cites the test: `check_specs_have_tests`, `check_spec_behaviors_are_tagged`, `check_spec_broken_has_issue`, `check_spec_milestones` and `check_spec_manual_refs` hold the binding in both directions. (4) Test behaviour (build the item, press it against a stub engine, read the answer), never that a word appears in the source: `check_capability_scrapes` rejects new presence-scrapes, and only absence scans may be baselined. (5) Then the gate on the combined tree. The full method is in `docs/contributor_manual/TESTING-CONSTITUTION.md` and `TEST-TEMPLATE.md`; the spec loop is under "Worker Orchestration".
- Close an issue only when its fix is on `integration` AND, for anything that reads, names, dates or organises pages, a real run (not just the suites) has confirmed it; otherwise label it `needs-your-test`.

**Tools.** In Claude Code the jcodemunch index and the pyright/swift LSP plugins speed up navigation; in another harness use the repo's own search (`rg`), `fichero` CLI and the MCP server (`fichero-server/.venv/bin/python -m fichero_mcp.server`). The rules above and the pitfalls below hold either way.

---

## Manager: waves, feeder, grooming, rulings

The process is described once, in `docs/contributor_manual/how-fichero-is-built.md`. What the manager does with it:

- **Order.** Work the milestones in Build order (the GitHub Project). A milestone builds only after its spec has
  passed the spec gate (a review by other frontier models); when it is finished it gets a done-check (audit,
  tests, one bug review), and the audit closes done issues with evidence.
- **Groom** a milestone before lanes take it: every open issue is KEEP, FOLD, DONE (cite the code) or OBSOLETE
  (close as not planned and delete its spec step in the same move). Set the waves and the land order. Flag
  owner-visible and data-risk changes for the owner. `python -m fichero_builder waves plan --milestone <name>`
  shows what would be handed out.
- **Feed.** Wave lanes have one writer each. The feeder gives a hungry lane the next issue in land order; an issue
  naming a file another lane holds waits for that lane; small issues of one area may share a step (up to three; a
  data-risk issue never rides a bundle); a lane with nothing safe to take falls through to the next groomed
  milestone. Never start a second loop beside the running one: use `queue resume`, `queue move` or `[loop].only`.
- **Rule.** Answer alerts with `python -m fichero_builder alert <id> retry|park|approve|send-back|ask-owner`. A
  change to a pinned guard file needs your ruling. Never approve a weakened or deleted test or a raised baseline.
- **Tune.** Match `[queue].workers` and `[loop].lanes` to the machine's load; the loop re-reads them every tick.
  A hot change to the live `harness.toml` is also landed, so the live and pinned copies do not drift.
- **Ask the owner** only about changes a user would see, risk to stored data, releases and spending; batch the
  questions. A bug the owner reports becomes an issue and a queued step, never a hand fix.
- **Measure.** `python -m fichero_builder metrics`: landings and closes per hour, cost per landing by tier,
  first-time-ready rate, waits needing a ruling, queued-to-landed time.

## Worker Orchestration

Fichero is built by AI coding agents, **one layer deep** (spec:
`docs/contributor_manual/specs/harness/dev-orchestration-harness.md`):

- **Manager = the interactive session.** It coordinates, does the design, root-cause and review work, rules the
  builder's alerts, and owns the verify gate. It does not grind implementation when a worker can.
- **Workers = builder sessions**, jailed, one step each, on a Sonnet-class model by default; a step that fails
  escalates. Frontier models review; they do not write. A worker does not spawn its own managers.
- **Subagents** (the `Agent` tool) are for a bounded task that reports back within the turn, on the cheapest model
  that will do. One at a time in a worktree unless their files are disjoint.
- A hand-made worktree goes under the worktrees folder (`<worktrees>/<name>`, rule 11), **from the branch's HEAD sha**
  (`git worktree add <path> <sha>`), then at once
  `git -C <path> config --worktree user.name Claude && git -C <path> config --worktree user.email noreply@anthropic.com`
  (a repo that refuses `--worktree` needs `git config extensions.worktreeConfig true` once).
- **Clean up.** When work has landed: close the issue, `git worktree remove` the worktree (never `rm -rf`), delete
  the branch, `git worktree prune`. Keep only worktrees with an active worker or unintegrated commits.
- **Every agent uses jcodemunch and writes ponytail code**: shortest working diff, stdlib/native/existing
  dependency before new code, no speculative abstraction, delete over add, a test per non-trivial change, a
  `ponytail:` comment on a deliberate simplification.

**Reusable prompts:** retired. The root `agents/` folder (prompts, skills, README) is deleted; the worker prompts are now `fichero-builder/agents/` (common, roles, stacks, projects, adapters), and the old files stay in git history before the commit that deleted them.

**Spec-lead development — the systematic loop, every surface, every time** (authority:
`docs/contributor_manual/TESTING-CONSTITUTION.md` + `TEST-TEMPLATE.md`; run the design half in **plan
mode** with a **ponytail lens**). One `<name>` binds four artifacts — spec, GitHub milestone,
tests (tagged), docs. The eight steps:
1. **Prior art first** — survey how the field solves this (DH standards, NLP/NLG, Hugging Face,
   libraries) and cite what we reuse. Don't invent what the field has solved.
2. **Spec** — DRAFT a one-line-per-behavior spec (`specs/<name>.md`, format per `_TEMPLATE.md`).
3. **Approve** — the design lead approves the intent; flip APPROVED + declare the milestone.
4. **Test-first, per surface it touches** — **server (pytest) · MCP · CLI · Swift unit · UI-Mac
   (XCUITest) · iPhone · iPad**. Cross-surface invariant + capability-availability tests HARD-GATE.
5. **Reuse, don't duplicate** — search for an existing code path first (we too often grow a SECOND
   implementation); extend it, never add a parallel one.
6. **Implement** to green.
7. **Verify** — the gate (`verify_all`).
8. **Document both audiences** — contributor docs AND the user manual (reuse the snapshot as the
   screenshot). A regression isn't fixed until a test that would have caught it exists.

## Git Practices — Lanes, Integration, Commits

**Worktree layout and cleanup: `docs/contributor_manual/specs/harness/git-worktree-workflow.md`** — one repo,
worktrees as ephemeral branch-views. The essentials:

Each builder lane has one worker and one worktree. A lane's green steps are merged by a **merge train**, tested
together, and pushed to `integration`; `main` is fast-forwarded from `integration` at release time. A lane
branch is deleted once its commits have landed: they stay reachable by SHA, `git log --grep` and the closed issue.

**Commit, never stash.** Park interrupted work as a WIP commit on the lane
branch — a stash doesn't survive a worktree teardown. Baseline-diffing happens
in a **separate worktree**, never stash-and-checkout in the same one.

**Bring an agent up to speed with data, not a long-lived branch:**
the GitHub Project and its milestones (`scripts/choose_next.py`) for "what's next", `*_STATUS.md` /
fabel-review docs for "what's the current state", commit-scope grep (`git log
--grep '(#1234)'`) for "what happened and why" — not a branch several agents
keep rebasing onto.

**Verification runs in the foreground.** Any agent whose job is "verify then
commit" blocks on its own check and commits in the SAME turn it sees the
result — never a background test + a `Monitor` + pause, or the turn ends
before the result lands and the agent loops without ever committing.

**Path-keyed guardrails move with the file.** A commit that moves, renames, or
splits a file must update every `scripts/check_*.py` `TARGET_FILES`-style
constant and guardrail allowlist in the SAME commit (see "A `pytest -k` subset
skips the architecture guardrails" below) — the guardrail's own test files are
part of the gate, not optional.

### Manager loop — use the scripts, don't improvise

The builder picks, briefs, checks and lands (see "Manager: waves, feeder, grooming, rulings"). For work outside
it, use these scripts. **Do not hand-edit the milestone order or `gh issue create` by hand**: that is how
duplicate and mis-placed milestones crept in.

1. **Next work** — `python3 scripts/choose_next.py [--json]`: walks the milestones in build order and returns the
   ready, unclaimed batch of the first with ready work.
2. **Size an issue** — `python3 scripts/dispatch_advisor.py <issue#>`.
3. **File an issue** — `scripts/file_issue.sh --title ... --type ... --lane ... [--milestone ...]` (`--dry-run`
   previews). It validates that the milestone is open and the labels are canonical.
4. **A red test** — `python3 scripts/tests_to_issues.py <junit.xml>` files one issue per failing test.
5. **Gate by hand** from the repo root: `bash scripts/verify_all.sh --standard|--full`.

**Lane discipline:** two workers must never own the same file — overlap = an
unmergeable collision (see the disjoint-ownership rule). Before dispatching, check
the target paths don't overlap another live lane. When a collision slips through, the
worker that *wrote* the code reconciles it; the manager does not blind-`--theirs` a
test whose semantics it can't verify.

---

## Working in Xcode

When an agent runs **inside Xcode**, prefer the MCP tools over command-line `ls`/`find` — every shell invocation may prompt the user for approval.

- **Build** with `BuildProject` (Xcode MCP) rather than raw `xcodebuild` — it shares Xcode.app's cache and avoids `build.db` lock contention.
- **New Apple APIs**: use `DocumentationSearch` (Xcode MCP) liberally — it's newer than training data. ALWAYS search for **Liquid Glass** (design system), **FoundationModels** (on-device ML), and evolving **SwiftUI** patterns (`NSViewRepresentable`-era) before assuming an implementation doesn't exist.
- **The three-leg Swift check** before declaring SwiftUI work done, in order: (1) `swiftlint lint fichero/fichero/` clean; (2) `BuildProject` succeeds; (3) `RunAllTests` passes. `XcodeRefreshCodeIssuesInFile` gives fast per-file diagnostics but does NOT substitute for a full build; use `RenderPreview` for rendered-UI changes.
- **Limit changes to the requested task** — don't make unrelated edits.

SwiftUI code-style guidelines live in `docs/contributor_manual/swiftui-development-standards.md`; the deeper architecture reference in `docs/contributor_manual/architecture-overview.md`.

---

## Verification (`verify_all`)

One gate, tiered. Run from the repo root:

- `bash scripts/verify_all.sh --fast` — swiftlint + ruff + `scripts/check_*.py` guardrails + version-date + OpenAPI model sync. Cheap; workers can run it.
- `--standard` — fast + backend pytest unit tests.
- `--full` — standard + platform legs (macOS Xcode build/test + the generic, device-less iOS Simulator compile gate; `--macos` / `--ios` to select). The manager owns `--full`.

Backend pytest needs `PYTHONPATH=fichero-server/src`; write-suites need their `FICHERO_RUN_*` flag. Parse the summary — merge only on **0 failed**. The macOS/UI leg needs a live window server (screen unlocked + `caffeinate -d`) or XCUITest times out. The iOS leg (`--ios`) is compile-only, using isolated DerivedData/output dirs so it never boots or names a simulator.

## Verify the part you touched (`gate part`) — do this AS YOU WORK

**Before you say an issue is done, run `scripts/gate part <area>`.** Not at the
end of the day, not before a release — while the work is in your hands and you
still remember what you changed.

```bash
scripts/gate areas              # what areas exist
scripts/gate part sidebar       # lint + build + Swift tests + engine tests + perf ratchet
```

It runs the SAME checks the release gate runs, scoped to one area, so green
here means what green means there. Minutes instead of ninety.

### It measures performance and memory too, automatically

Every test is timed and held to its **best-ever** result (#4439, milestone
#268). You do not opt in and there is nothing to remember:

- **Faster** → the bar tightens itself, permanently. Free.
- **Slower** → it FAILS, and tells you to re-run on a quiet machine or raise the
  entry in `fichero-server/tests/perf_baseline.json` **saying what bought the
  time**.

Comparison is against the best ever, never against last week — otherwise the
window absorbs each regression and the bar drifts up with the thing it was
meant to catch (fifty accepted 5% slips are a 12x slowdown).

**Why this is a working habit, not a release step:** a slowdown found before a
release is attributable to one person, one change, one afternoon; found at
release time it belongs to nobody, and the answer becomes "raise the budget."
**The issue you are working on is the unit of performance, not the release.**
If your area has no entry in `area_table()` in `scripts/gate`, add one — a
prefix and a test path, two minutes — rather than skipping the check.

## Releasing

The app ships as a notarized DMG (Sparkle/GitHub) and, separately, to TestFlight. Wrapper: `scripts/release-all.sh --help`; lane doc: `docs/contributor_manual/release/release-lane.md`.

1. **Gate:** `verify_all.sh --full` green.
2. **Build + package the Mac DMG:** `scripts/build-release-dmg.sh` — stamps today's dated version (`YYYY.MM.DD-beta`; opt out with `FICHERO_RELEASE_VERSION`), builds the Release app with the **embedded** engine (Briefcase), re-signs inside-out with Developer ID, and styles the DMG. (Reuse an already-built app with `--skip-app-build`, but note that **skips the date re-stamp**.)
3. **Notarize + staple:** `scripts/notarize.sh build/releases/Fichero.dmg` (needs the `notarytool` keychain profile or an App Store Connect API key). Verify with `spctl -a -t exec` / `stapler validate`.
4. **iOS/iPhone/iPad → TestFlight:** archive + upload separately (build in a worktree per the iOS-build-gate rule).

Public releases are made by hand, on the owner's go. The nightly internal build is off until its
`[nightly]` table in `harness.toml` is switched back on.

The version date is stamped **at build time** — it does not auto-update when you open the DMG later.

---

## Pydantic + OpenAPI Discipline

Failure modes that bite *silently*: no exception, no failing test, just data that vanishes. Load-bearing, not
style. The reasons and the worked cases are in `docs/contributor_manual/pydantic-openapi-discipline.md`.

1. **Declare every field on the Pydantic model.** DB column, model field and OpenAPI-typed schema field in the
   same commit; `extra="allow"` writes an undeclared field and the next read drops it.
2. **Swift wrappers set OpenAPI-typed fields, not `additionalProperties`.**
3. **No endpoint default matched by strict equality against seed data.** Default `Optional[T] = None`, filter only
   when the caller passes a value, add a regression test. A seed-shape change ships with every filter that reads it.
4. **A closed set of values is an enum in the schema, never a bare `str`.** The one carve-out is a genuinely open
   vocabulary, and then the server validates the value and refuses an unknown one with a typed error naming the
   valid list.
5. **A structured payload is a typed field, never `dict[str, Any]`.**
6. **A type that mirrors the contract carries every field the contract declares**, proved by a round-trip test
   per field; a thin total mapping of the generated type, never a second hand-kept declaration.

Prefer *impossible* over *checked* over *documented*.

**Timestamps are aware UTC.** Write `fichero_server.core.timeutil.utc_now()`, never
`datetime.now()` / `datetime.utcnow()` — a naive local value serializes without an
offset and every ISO-8601 decoder reads it as UTC, which rendered a just-finished
run as "3 hours ago" (#4347). `scripts/check_naive_datetimes.py` fails the gate on
the naive forms. DuckDB `TIMESTAMP` columns are naive and DuckDB shifts an aware
value into the *session* timezone on bind, so open connections with
`fichero_server.core.duckdb_session.connect_utc` (pins `TimeZone='UTC'`) and pass
naive values read back out through `ensure_utc()` — a naive stored value **is** UTC.

---

## Two-Stack Rule

Before completing a backend route change: does OpenAPI need updating? Do the Swift generated files need regenerating? Do frontend callers need updating? Plan first for architectural, OpenAPI-schema, feature-flag-tier, or database-schema changes; proceed directly on clear-root-cause fixes, tests, and lint/build fixes.

**Engine bug or rendering bug?** The typed `fichero` CLI mirrors every endpoint reachable from SwiftUI. Reproduce against the CLI first; if it fails the same way, the engine owns it.

---

## Architecture at a Glance

```
SwiftUI app · fichero CLI · fichero-mcp
              |
   Unix domain socket (local) or
   HTTPS on 127.0.0.1:8765 (TLS, pinned fail-closed)
              |
        FastAPI engine  ──→ DuckDB (metadata) + LanceDB (vectors)
                        ──→ LangGraph (workflows)
                        ──→ LangChain (LLM providers)
```

The Swift app is a rendering layer: storage, ingest, search, workflows, the KG and
all validation live in the engine. `litellm` is metadata only — `get_model_info()`
and `cost_per_token()`. It never routes a call.

**Why the split is load-bearing, not stylistic.** Other clients exist (CLI, MCP, and
later web and other people's machines), and they must agree. Two clients with the
same logic drift; two clients rendering the same server state cannot — a workflow's
target set resolved client-side went wrong twice, once too wide (#4396), once
collapsed to one item (#4419). **Clients send what the user pointed at; the server
resolves what that means.**

The corollary is real-time propagation: a change in one client reaches the others
without a refresh via `api/change_stream.py`'s domain-typed vocabulary
(`entity.updated`, `claim.updated`, `document.updated`, `stream.gap`/
`stream.resync_required`) — but a mutation that does not emit is invisible to every
other client (how the KG inspector stopped updating, #4392). **Emit at the write,
not at each caller**, or the next caller forgets. See #4427.

**Where things live.** Pydantic models in `fichero-server/src/fichero_server/models/`;
the OpenAPI schema generated from them; the Swift client generated from that schema;
Swift **services** in `fichero/fichero/Services/` wrapping the generated client; Swift
**stores** (`@Observable`) as the only endpoint accessors, with views observing stores
rather than fetching. `fichero-cli` and `fichero-mcp` are thin — every command or tool
is one or two HTTP calls through `FicheroClient`, and **no backend logic lives in
either**. If a client needs logic, the logic belongs in the engine.

- **Route tiers.** `FICHERO_FEATURE_TIER` (`release` | `beta` | `alpha` | `dev`, default
  `release`) in `api/main.py`, table in `api/feature_tiers_generated.py`.
  **22 route groups are tier-gated** (`scripts/check_agents_route_tier_claim.py` checks it); a
  default (release) engine registers only `/api/ingest` and `/api/search` — `workflows`,
  `kg`, `claims`, `chat`, `mcp` and the rest need `beta`+. The app spawns its engine at
  its own build tier so it never notices, but a hand-started engine at the default tier
  404s the whole workflow/KG surface (#4470) — the 404 now NAMES the tier that would
  expose it. Route registration is a poor usability signal — the UI is flag-gated separately.
- **What ships to a user** is decided by `FeatureManager.resetToV001()` in
  `fichero/fichero/Models/FeatureManager.swift`, re-applied on every `releaseProfileVersion` bump.
- **Databases:** `fichero.duckdb` and `lance/` in the engine's state folder.
  Never query them directly — everything goes through `db.py`.
- **Engine is macOS-only when embedded.** Briefcase declares one platform; iOS and
  iPadOS always talk to a remote engine. See `fichero-server/README.md`.
- **Restaging the embedded engine — use a script, never bare `briefcase`:**

  ```bash
  scripts/preflight-embedded-engine.sh --rebuild   # the restage; Xcode runs the no-arg form itself
  fichero-server/scripts/build_backend_bundle.sh   # full rebuild + Briefcase sign (release path)
  ```

  `briefcase update -r` by hand is **not** a restage — it never re-renders the generated
  app template, so `Info.plist` keeps a stale `CFBundleShortVersionString` (once left three
  drifted version stamps at once, 2026-09-01). Both scripts above recreate the template
  when the stamped version has drifted.
- **The version label is checked at launch, not just at build.** The embed phase stamps
  `FicheroEmbeddedEngineVersion` (bundle copied) and `FicheroExpectedEngineVersion`
  (checkout's `pyproject.toml` at build time) into `Info.plist`; `AppState` compares them
  against `/api/health`'s `backend_version` and shows a banner on mismatch.
  `scripts/check_engine_version_stamp.py` guards that the embed phase writes the stamps.

---

## MCP Tools

**The live tool list in your session is authoritative.** The repo pins nothing — no
`.mcp.json`. Every MCP server comes from the agent's own global/plugin config, varies
per harness, and changes over time; a roster here would rot. What the harness *needs*,
and what to do when it is missing:

| Capability | Server | If absent |
|---|---|---|
| Code navigation | **jcodemunch** — required, see Code Navigation below | fall back to Read/Grep **and say so** |
| Xcode build / test | **xcode** MCP (`BuildProject`, `RunAllTests`) | raw `xcodebuild` + `-skipPackagePluginValidation` |
| Apple API docs | **xcode** MCP `DocumentationSearch`, or sosumi | say you could not check; do not guess new API |

`XcodeBuildMCP` supports macOS targets as well as simulators (it did not always —
prefer the macOS / device-less variants, but do not assume macOS is unsupported).
Prefer the `xcode` MCP over raw `xcodebuild`: it shares Xcode.app's cache, avoids
`build.db` lock contention, and — see the LaunchServices pitfall below — is the only
path that reliably launches an app-hosted test bundle on the builder machine.

**The `xcode` MCP needs Xcode.app running.** It reports `CONNECTION_CLOSED` when
Xcode is closed, which reads like a broken server rather than a closed editor. Open
Xcode, and it connects. Its actions also need a `tabIdentifier` — the error names the
open windows, so call one action, read the identifier out of the error, and reuse it.

**Switch to `Fichero (Dev Local)` before running tests.** The `Dev Embedded` scheme's
TEST action builds `FicheroAPIClient` without `-enable-testing`, so the test build
fails to resolve the module. `XcodeSwitchScheme` does it in one call.

**Two tools are not optional.** Every worker navigates with **jcodemunch** and writes
**ponytail** code (shortest working diff; stdlib → native → existing dep → one line;
delete over add; no speculative abstraction; a `ponytail:` comment on any deliberate
simplification). Both are enforced by review, not by a script.

### Prefer the harness's own tools over a plugin that wraps them

The default is the built-in. A plugin earns its place only by doing something the
harness cannot, because every enabled plugin costs context in *every* session —
its skill names and tool schemas are loaded whether or not they are ever used.

| Need | Use | Not |
|---|---|---|
| Review a diff or PR | built-in `/code-review` | a review plugin |
| Tidy code after a change | built-in `/simplify` (quality only — `/code-review` finds bugs) | a simplifier plugin |
| Write or refresh a CLAUDE.md | built-in `/init` | a CLAUDE.md plugin |
| Plan non-trivial work before coding | **plan mode** (rule 5 below) | a planning plugin |
| Anything on GitHub — issues, PRs, labels, milestones, releases | **`gh` via Bash** | a GitHub MCP |

**GitHub goes through `gh`, never an MCP.** Measured on five issues: `gh` with a
`--json`/`--jq` projection is ~500 bytes; the same five as full JSON objects — the
shape an MCP returns — is ~11.7 KB. 23×. An MCP serialises its whole schema
(`author`, `labels`, `assignees`, `body`, timestamps…) on every item; with `gh`
you name the two fields you want and nothing else is ever produced.

That saving is a DISCIPLINE, not a property of the tool: bare `gh issue list` is
already half again as large as a projection. So always pass `--json <fields>` with
a `--jq` projection, and never `--json` a field you are not about to read.

**Issues ARE the task list.** There is no separate to-do surface, and the harness may
not expose a to-do tool at all — check rather than assume. Work that is real enough
to track is real enough to be an issue: file it, then work it. A plan that lives only
in a chat transcript is lost at the next compaction.

---

## Common Pitfalls

The ones that cost hours and that no test catches. Each has its story and its diagnosis in
`docs/contributor_manual/common-pitfalls.md`; read that page before a long test run, a rename or an Xcode test
session.

- **A suite with no output is usually `| tail`, not a hang.** Redirect to a log and read the log.
- **`PYTHONPATH=fichero-server/src` on every Python command**, or a worktree gates the stale tree.
- **Never bare `uvicorn`.** Use `fichero-server/scripts/start_fichero_server.sh` with `FICHERO_BASE_PATH` set to a
  scratch folder. Only the owner, by hand, sets `FICHERO_ALLOW_REAL_STATE=1`.
- **New `.swift` files just work.** Never run `add-swift-file.rb` on the app target or hand-edit `project.pbxproj`.
- **Multi-library requests need the `X-Fichero-Library-Path` header.**
- **A `pytest -k` subset skips the architecture guardrails.**
- **Renames and moves break path-keyed guardrails.** Grep `scripts/check_*.py` for the old path first; paths
  assembled from parts hide from a string sweep.
- **Use `git commit -F <file>`**: backticks inside `-m "..."` are run by the shell.
- **AST-audit after any scripted import change.**
- **Never use `Mirror` to enumerate a generated type's fields**; key a coverage guard on the contract.
- **`HOST NEVER STARTED` means LaunchServices, not your code.** Diagnose with `lsregister -dump`; do not retry.
- **The reader WebKit tests fail in a sandboxed shell and in the full suite, and pass alone** (#5713, #6111).
- **Unit tests never touch the network or depend on what a Mac has installed.**
- **Tests that pass can still miss a real run.** After a batch touching reading, names, dates or Find the
  Documents, run `scripts/realrun_check.py` on a scratch project.
- **macOS has no `timeout`, git's ERE has no `\b`, and zsh reads `$SHA:ref` as a modifier.**
- **Never run CPU-hog loops on the builder machine to prove a flake.**

---

## Code Navigation

jcodemunch is an AST index with large token savings over Read/Grep/Glob (fallback per
MCP Tools above). Typical routing:

| Question | tool |
|---|---|
| Where is a symbol defined? | `search_symbols` |
| What's in a file before I edit? | `get_file_outline` |
| One symbol's source | `get_symbol_source` |
| What breaks if I change X? | `get_blast_radius` |
| Who imports / references this? | `find_importers` / `find_references` |
| Repo overview / file tree | `get_repo_outline` / `get_file_tree` |
| String/comment/config search | `search_text` |

**LSP plugins (pyright-lsp, swift-lsp) complement jcodemunch:** use jcodemunch to find and read code, and the `LSP` tool for exact `goToDefinition`, `findReferences`, `hover` and call hierarchy on a known position. `pyright-langserver` must be on PATH (`npm install -g pyright`); the Swift server needs no setup. Pyright reports many pre-existing type errors in the engine; ignore ones in lines you did not touch.

Start a session with `plan_turn { repo: ".", query: "<task>" }` for confidence + recommended files. **Top god nodes** (run `get_blast_radius` before touching): `Database`, `KnowledgeClaim`, `KnowledgeEntity`, `Document`, `LLMConfig`, `EntityType`, `DocType`, `Artifact`, `WorkflowDef`.

---

## Commit Format & Attribution

Conventional commits — `feat:`, `fix:`, `chore:`, `refactor:`, `test:`, `docs:`, `style:`
— always referencing a GitHub issue: `feat: add tasks router (#420)`. GitHub Issues +
Milestones is the source of truth for the backlog. **File issues with the templates** in `.github/ISSUE_TEMPLATE/` (Bug: the spec behaviour it breaks; Spec task: the behaviours it delivers, UX and server), and name milestones after their spec, as in `docs/contributor_manual/specs/_TEMPLATE.md`. GitHub matches milestone names case-insensitively, so move issues by milestone NUMBER. Keeping GitHub tidy (legacy milestones folded, stale labels retired, fixed issues closed) is ongoing work in the `github-hygiene` milestone. **A commit that finishes an issue says `Fixes #N` in its body** (GitHub only auto-closes on main; `scripts/close_fixed_issues.py --apply`, run after each push to integration, closes them with a comment; then `scripts/issue_triage.py --check` must pass: every open issue older than 14 days is cited by a spec behaviour, or waits on the maintainer). Part still owed → label the issue `residue` and file the rest. Done but needing the maintainer's eyes on screen → label `needs-your-test`, saying what to try and which build has it. When the maintainer asks "what's the update?" or "what should I test?", answer by running `scripts/maintainer_queue.py` (deterministic, from GitHub): DECIDE (`needs-your-decision`: blocked on the maintainer: a ruling, token, credit or account), TEST (`needs-your-test`), OWED (`residue`) and CLOSED. Anything blocked on the maintainer gets `needs-your-decision` the moment it is found. Keep the tree clean as you go: every worktree's work merged into integration (or set aside with a reason on its issue), merged branches deleted locally and on GitHub, and no stray worktrees. **Before filing a bug or feature, search
existing issues** (`gh issue list --search "<terms>"` / `--state all`) and comment on the match
instead of opening a duplicate — the same reuse-don't-duplicate discipline we apply to code.

**Each agent is the AUTHOR of its own commits — NOT a `Co-Authored-By` trailer on a
human-authored commit.** The agent doing the work is the git *author* (Claude →
`Claude <noreply@anthropic.com>`, whatever model wrote it: the authorship checks accept no other, and the model is named in the trailer); the human who directed it is
not credited in the commit at all. The commit carries ONE trailer, `Written-By: <MODEL> using <HARNESS> using Fichero Builder`, naming the model that wrote the code (its display name) and the harness it ran in (owner 2026-11-16); no `Co-Authored-By`, no `Directed-By`; older commits keep theirs. This is what makes
`git log --author=Claude` and GitHub's contributor view cleanly separate agent work from the
maintainer's own edits — a `Co-Authored-By` line does not (it leaves the human as author). Every agent worktree
carries `user.name Claude` / `user.email noreply@anthropic.com` in its `--worktree` config, set at creation (the
repo default is the maintainer, kept for the maintainer's checkout, `owner` and `integration`); the `-c` form below covers a
commit made anywhere else:

```bash
git -c user.name="Claude" -c user.email="noreply@anthropic.com" \
  commit -m "docs: fix faq models (#1234)

Written-By: Claude Opus 5.5 using Claude Code using Fichero Builder"
```

---

## Docs Placement

ONE docs folder, `docs/` (the MkDocs `docs_dir`). It is BOTH the published site AND
the reference contributors read on GitHub. It holds **three manuals**, each with a
distinct owner:

- **`docs/user_manual/`** — the User Guide: using Fichero. **The maintainer's own** —
  authored in **Tinderbox** and exported to this folder. Agents do NOT write or draft
  its prose; agents keep the *facts* it relies on accurate (behaviors, screenshots).
- **`docs/contributor_manual/`** — the Contributor Guide: building it. Architecture, API
  reference, release runbooks, QA, design notes, and `specs/`. **AI-authored** (agent
  writes and maintains it from the code + the spec, as part of finishing a surface).
  Entry point `docs/contributor_manual/README.md`. (Agents read this file, `AGENTS.md`,
  not a copy inside `docs/`.)
- **`docs/reference_manual/`** — the generated Reference. **Code-generated, not written:**
  `tool_references/` is produced from the engine by
  `scripts/generate_capability_reference.py` (guardrail `check_capability_reference_current.py`);
  per-feature reference material generated by specs also lands here. Never hand-edit a
  generated page — change the generator or the source, then regenerate.

Ownership rule: **the maintainer owns `user_manual`; the agent owns `contributor_manual`
and `reference_manual`** — and keeping the latter two current is part of the spec-lead
loop, not a separate task (no personal names in any of it — Rules I Don't Break).

**`nav` does not gate publication.** MkDocs builds EVERY `.md` under `docs_dir` into
a live public page; `mkdocs.yml` `nav` controls only site navigation — a page left
out of `nav` is still public at its URL, just unlinked (`/ROADMAP/`, `/CLAUDE/` and
`/archive/` all shipped this way before anyone noticed). So:

- **`docs/`** — durable documentation you are content to publish; anything added here is public, except what `mkdocs.yml` `exclude_docs` names (`docs/contributor_manual/` and `docs/contributors.md`: kept for the agents, never built).
- **`agent-work/`** — AGENT scratch, never part of `docs/` or the build: session notes, handoffs, QA logs, reviews, audits, design explorations, proposals.
- **delete** — pure crud or superseded material: `git rm` it.

`scripts/check_docs_publication.py` enforces this: every built page must be reachable
from `nav` or listed in `scripts/check_docs_publication_allowlist.json` (a deliberate
decision to publish an unlinked page). When unsure between `docs/` and `agent-work/`:
point-in-time "what I found" material is agent-work, durable "how it works" reference
is `docs/`; anything that must never be public goes outside `docs/` entirely.

**Editing the contributor manual.** One topic per file, `# Title` H1, plain markdown; `> 🤖 *AI Drafted (Not
reviewed)*` marks an unreviewed page. Gate every edit with `scripts/check_docs_publication.py` and
`scripts/check_docs_paths.py`. The contributor manual is not built into the site (owner 2026-12-01): `mkdocs.yml`
excludes it, a new page needs no nav line, and the guard refuses one.

**Screenshots (any manual).** Capture a surface deterministically via Xcode
`RenderPreview` (or the Swift snapshot `ImageRenderer` pass — one render, two uses: the
committed snapshot reference IS the doc screenshot). Store images under
**`docs/assets/<milestone>/`** (a subfolder named for the spec/milestone), so a manual's
image can never drift from the tested surface. The spec's Documentation matrix names the
shots it owes; see `docs/contributor_manual/TEST-TEMPLATE.md` §2b and `DOC-TEMPLATE.md`.

---

## Where Things Live (file placement)

Nothing new lands at the repo root. Root holds only governance docs (`AGENTS.md`,
`CONSTITUTION.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `README.md`, `USER.md`,
`CHANGELOG.md`, `RELEASE_NOTES.md`), repo-wide config (`mkdocs.yml`,
`features.yaml`, `coverage-baseline.json`, `.swiftlint.yml`), and the
product/tooling directories below. A new note, report, or plan at the root is
misplaced — no exceptions.

**Agent scratch → `agent-work/`.** Never the repo root, never `docs/`.

| What you are writing | Where |
|---|---|
| Status / handoff / session notes | `agent-work/status/` |
| Plans, sequencing, dispatch batches | `agent-work/plans/` |
| Specs and design explorations | `agent-work/specs/` |
| Reviews, audits, QA logs, validation reports | `agent-work/reviews/` |

A `FOO_STATUS.md` belongs in `agent-work/status/`; one at the root is wrong by
construction.

`agent-work/` is listed in `.gitignore`, so a note that is worth keeping must be
added deliberately: `git add -f agent-work/status/<file>.md`. Scratch you do not
add stays local, which is the point.

**Builder and manager files.** The worktrees folder holds worktrees only. Manager briefs, handoffs, reports and
build logs live in the builder's state dir, under `manager/{briefs,handoffs,reports,logs}`. Everything else the builder writes
(logs, land snapshots, scratch) goes under its state dir or its scratch dir (`[jail].workroot`), never in `$HOME` or
the worktrees folder. `builder queue add` copies the brief it is given into `manager/briefs`, so a lane never
depends on a loose file.

**Product code.** Four peer products, one docs tree, one fixtures tree — full paths in
Key Paths below. Pure crud or superseded material is `git rm`-ed, not parked at the root.

---

## Key Paths

| Path | What |
|---|---|
| `CONSTITUTION.md` | Product north star: what we're building, why, what it's not, hard constraints |
| `AGENTS.md` | This file — operational manual + hard rules |
| `docs/contributor_manual/architecture/` | Architecture docs |
| `docs/contributor_manual/architecture/vocabulary.md` | Shared backend/frontend terminology |
| `USER.md` | About the design lead — who they are, constraints |
| `STATE.md` | Local working notes (gitignored, not in the repo) — current branch, focus, next session |
| `MEMORY.md` | Local working notes (gitignored, not in the repo) — persistent lessons and decisions |
| `fichero/fichero/` | Swift/SwiftUI frontend (Xcode project: `fichero/fichero.xcodeproj`) |
| `fichero/fichero-api-client/` | Generated Swift OpenAPI client package |
| `fichero-server/src/fichero_server/` | Python FastAPI backend (the server; was `fichero-engine/src/fichero/`, #4227) |
| `fichero-cli/src/fichero_cli/` | `fichero` command-line client (thin HTTP client of a running server) |
| `fichero-mcp/src/fichero_mcp/` | MCP server product (also shipped inside the app bundle) |
| `fichero-server/tests/` | The gated Python suite for all three products (`unit/`, `integration/`, `contracts/`, and `perf/` — gated separately via `scripts/verify_perf.sh`) |
| `fichero-cli/tests/`, `fichero-mcp/tests/` | Each product's own unit tests. Run directly (`pytest fichero-cli/tests`) — their conftest supplies the sibling `src/` paths. **Not yet in `verify_all`/`verify_python`, which name `fichero-server/tests/` explicitly** |
| `test-fixtures/` | Shared specimen files, resolved only via `tests/fixture_paths.py` / `TestFixtures.swift` |
| `docs/` | Published documentation — `docs/user_manual/` and `docs/contributor_manual/` (see Docs Placement above) |
| `scripts/` | Repo-wide gates and tooling (`check_*.py`, `verify_*.sh`) |

---

## Rules I Don't Break

- **An issue is not done until `scripts/gate part <area>` is green.** It runs
  the release gate's checks on your area — lint, build, tests, and the perf
  ratchet — in minutes. Performance is the property of the change that caused
  it, not of the release that happens to ship it.

0. **Fail loudly; never fall back silently.** A rename or move is atomic: new path only, every caller repointed in the SAME commit, nothing left at the old location. No compatibility shims, no legacy-path aliases, no "try the new name, then the old name" resolution chains, no `except ImportError` bridges, no default that quietly substitutes a different id, value, model, or file. If something can't be resolved, raise/throw with what was expected and what was found.
   Why this is rule zero: a shim lets a stale caller keep working, so nobody finds it, and the failure surfaces weeks later, far from the change that caused it — #2566's "identity-preserving shims" turned into a **silently skipped** test suite that no gate could see (#4365). A hard cutover would have broken it immediately, at an obvious cause.
   Corollaries: a test that can't run must FAIL, not skip (a conditional skip is only legitimate for a genuinely optional capability, never a broken harness); a guardrail whose input is missing fails, never passes vacuously; grep does not see cross-language references embedded in strings.
   **A guardrail must know when it has gone blind** — not just when input is missing, but when it's present and only half-parsed: finding no violations in the part it managed to read and reporting success is a lie, not a gap. Every parsing/discovery check must assert a floor on what it found and FAIL with a distinct exit code when it comes up short, paired with a `--self-test` that synthesises (never borrows from a shrinking baseline) a known defect and asserts the check catches it. Distinguish BLIND (*my own committed inputs are missing* → exit 2) from NOT ARMED (*the thing I measure doesn't exist here yet* → exit 0). Worked examples: `scripts/check_environment_forwarding.py`, `scripts/check_release_size_ratchet.py`.
1. Never push directly to `main` — always go through a PR (create it and merge it yourself).
2. Never skip build, test, lint before marking work complete.
3. **Never modify genuinely auto-generated files** — `openapi.json`, or anything under `fichero/fichero-api-client/.build/` or `.../Sources/FicheroAPIClient/` produced by the OpenAPI generator. Regen via `fichero-server/scripts/sync_openapi_schema.sh` and commit the output.
   **ONE FIELD IS STILL HAND-EDITING.** The tempting version is not rewriting the document, it is `sed`-ing `info.version` so a guard stops complaining. That happened during slice 7 (2026-09-26) and it is how the contract came to lag four releases behind the code (#5046): the abort was real, the workaround hid it, and nothing downstream could tell.
   **When the sync refuses, the ENVIRONMENT is wrong, not the guard.** `check_openapi_version_regression.py` (#4199) aborts when the interpreter reports an older version than the committed contract. The canonical venv (the main checkout's `.venv`) is editable-installed against the MAIN checkout and drifts; point the script at one that holds a current install rather than editing its output:
   ```sh
   FICHERO_PYTHON_BIN=/path/to/.venv/bin/python ./fichero-server/scripts/sync_openapi_schema.sh
   ```
   The script regenerates all three `openapi.json` copies, the contract fixtures and the CLI surface together — which is exactly what keeps the shadow-type, typed-field and client-parity guardrails agreeing. A hand-edit updates one of them and silently desynchronises the rest.
4. When editing a service wrapper that builds a request body, **always use the OpenAPI-typed fields** on `Components.Schemas.*`, not `additionalProperties`, for any field declared in `openapi.json` — dumping declared fields into `additionalProperties` silently loses writes under Pydantic `extra="allow"` (commit 31fc4141; `docs/contributor_manual/architecture/fichero/api_client.md`).
5. Never start coding before a plan exists for non-trivial work.
6. `PYTHONPATH` must be set to `fichero-server/src` for all Python commands.
7. Never create per-task branches — commit all work to the milestone branch directly.
8. Never start a milestone more than one ahead of what the design lead is currently testing.
9. **Schema changes are no-migration in 0.0.x for fresh DBs, but real data needs migrations.** A new column on a Pydantic model is picked up by `_ensure_table` on fresh databases — don't add an `ALTER TABLE ADD COLUMN` for a column already in the model. But once a persisted DB (`app.duckdb` or a real library) exists, a new column needs an idempotent `ALTER`+backfill, not `CREATE-IF-NOT-EXISTS`; structural changes (table renames, data backfills) belong in `db_migrations.py`.
10. **New .swift files just work — do NOT register them.** The `Fichero` main target is a SYNCHRONIZED folder; running `scripts/add-swift-file.rb` on a file it already picked up creates a duplicate build-file warning. Never edit `project.pbxproj` by hand; use `git mv` for moves.
11. **Worktrees live ONLY under the worktrees folder, `<worktrees>/<name>` (the `fichero-worktrees/` folder beside the main checkout; its absolute path is local config); never `rm` a sibling of the main checkout.** Create with `git worktree add <worktrees>/<name> -b <branch> main`, then at once `git -C <path> config --worktree user.name Claude && git -C <path> config --worktree user.email noreply@anthropic.com` — never as bare siblings `fichero-<name>` beside the main checkout (those are SEPARATE projects with their own remotes and uncommitted work). Remove ONLY with `git worktree remove --force <path>`. **NEVER `rm -rf` a path beside the main checkout or glob-delete `fichero-*` there.** Before any destructive fs op, confirm the path is under the worktrees folder AND in `git worktree list`; otherwise stop and surface it. To build on un-pushed integration-branch state, create the worktree from that branch's HEAD sha explicitly (`git worktree add <path> <sha>`) — not the Agent tool's default `isolation: "worktree"`, which branches from `origin/main` and won't see integration-only commits.
12. **No personal names in new or revised code, comments, commits, issues, milestones, or docs.** Speak in ROLES ("the design lead", "the maintainer", "the reviewer") or drop the "who" and keep the date + intent: `(<name>, 2026-08-27)` → `(2026-08-27)`. A name is acceptable ONLY where it materially improves clarity. Genericize an existing mention when you're already editing that file — never a big-bang sweep of the codebase.

---

## Before editing backend or API-client code

Read `docs/contributor_manual/architecture/` first — specifically:
- `docs/contributor_manual/architecture/fichero/api_client.md` for the OpenAPI round-trip contract.
- `docs/contributor_manual/backend-development-standards.md` for backend conventions.
- `docs/contributor_manual/swiftui-development-standards.md` for Swift conventions.

`AGENTS.md` is the canonical detailed guidance and also references these.
