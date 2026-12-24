# Version and Contract Integrity — Design Spec (#5046)

> Milestone: version-and-contract-integrity
> Manual: contributor-facing. The one user-visible consequence — a connection refused or
> flagged because two machines disagree about the contract — belongs to
> `transport/` alongside the pairing surfaces.

> Design-led (Testing Constitution). **Status: DRAFT — awaiting approval.**
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired ·
> **[GAP]** intended, never built (needs an issue) · **[BROKEN]** regression, code
> contradicts the rule (needs an issue).

## Intent (the design)

There is **one truth about what version this is**, and everything that claims a version
either derives from it or is checked against it. A version that can drift silently is not a
version; it is a decoration that happens to be right for a while.

Three places can disagree today, and all three did:

- **The code** (`fichero-server/pyproject.toml`) says what the engine is.
- **The contract** (`openapi.json` `info.version`) says what the wire looks like.
- **The pair of machines actually talking** — an app and an engine, which on a remote
  connection are two different builds from two different days.

On 2026-09-26 the code said `2026.9.20`, the contract said `2026.9.8`, and `v2026.09.20`
had shipped six days earlier. Nothing noticed, because nothing was looking.

**The failure was not the guard. It was the response to the guard.** The environment drifted,
the regeneration correctly refused, and the refusal was worked around by hand-editing the one
field it complained about. Every downstream check stayed green, because each was asking a
narrower question than "is this still true".

So this spec is as much about *how a refusal must be answered* as about what is checked.

## Behaviours

### The contract never lags the code

- `contract.version-tracks-code` [OK] (#5046) — the committed contract's `info.version` equals `pyproject.toml`.
  Built: `scripts/check_openapi_version_current.py` (exit 2 when an input cannot be read, `--self-test`), a guard in
  `harness.toml`. Tests: `fichero-server/tests/unit/api/test_contract_identity.py::test_baked_version_tracks_pyproject`,
  `fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py::test_the_version_guard_claims_only_what_it_checked`.
  Retagged from [BROKEN] in the 2026-12-03 audit.

The committed `openapi.json` `info.version` matches `pyproject.toml`. A release cannot ship
with a stale contract.

Today nothing asserts this. `check_openapi_version_regression.py` (#4199) prevents the version
going **backwards** — a real and separate property — but a contract frozen four releases behind
never regresses, so it passes forever.

The check must FAIL when it cannot read either input, never pass vacuously, and ship with a
`--self-test` that synthesises a stale contract and asserts it is caught (AGENTS.md rule 0).

### A generated file is regenerated, never patched

- `contract.never-hand-edited` [OK] (#5046) — a patched contract is caught: a one-byte change no longer matches the
  baked digest (`scripts/check_contract_identity_current.py`), and the committed contract is compared with what the
  engine serves, shapes included. Tests: `fichero-server/tests/unit/scripts/test_check_contract_identity_current.py::test_a_one_byte_change_is_caught`,
  `fichero-server/tests/unit/api/test_openapi_export.py::test_committed_contract_matches_the_code`. Retagged from
  [BROKEN] in the 2026-12-03 audit.

AGENTS.md rule 3 already forbids editing generated files. The rule needed strengthening
because the tempting violation is not rewriting the document — it is `sed`-ing a single field
so a guard stops complaining, which does not feel like editing the file.

It matters more than it looks: `sync_openapi_schema.sh` regenerates all three `openapi.json`
copies, the contract fixtures and the CLI surface **together**. Patching one desynchronises the
rest while the shadow-type, typed-field and client-parity guardrails all still report green.

**A refusal to regenerate means the environment is wrong.** The canonical venv is
editable-installed against the main checkout and drifts. Point the script at a venv holding a
current install (`FICHERO_PYTHON_BIN=...`) rather than editing its output (#5043).

### Both ends verify they agree

- `contract.runtime-compatibility` [OK] (#5047) — app and engine compare the contract identity on connect and after
  pairing; a mismatch or a missing identity refuses, naming both sides. Built: `ContractCompatibility` in
  `fichero/fichero-api-client`, read by `AppState+HealthCheck.swift`, `LivePairingHost.swift`,
  `RemoteClientPairingFlow+Exchange.swift` and `EngineSocketConflict.swift`. Tests:
  `fichero/Tests/Unit/general/Transport/ContractCompatibilityTests.swift`, `fichero-server/tests/unit/api/test_contract_identity.py::test_client_and_engine_bake_the_same_identity`.
  Retagged from [GAP] in the 2026-12-03 audit.

An app and an engine confirm at connect time that they share a contract, and say so plainly
when they do not.

`/api/health` already returns `backend_version`. That is the **app** version, and it is the
wrong thing to compare: two builds can share a contract, and one build can change it. Wire
compatibility is decided by the **contract**, which nothing currently reports and nothing
compares.

**Corrected 2026-09-26.** This section first said the engine should hash the SERVED schema at
startup. That is wrong and would never have worked: `app.openapi()` is OpenAPI 3.1, raw, and its
path set depends on `FICHERO_FEATURE_TIER` (default `release`), while the committed
`openapi.json` the client is generated from is 3.0.3, exported at tier `dev`, with injected
Input/Output split variants and down-converted nullables. The two documents are not the same
bytes and never can be, so a hash comparison would have refused **every** remote connection on a
false premise — a guard failing closed for a reason that is not true, which is unfalsifiable from
the user's side and worse than no guard.

Both ends bake their identity from the SAME bytes — the committed contract:

- `export_openapi_schema.py` writes a generated `contract_identity_generated.py` beside
  `openapi.json`, hashing the bytes it just wrote, so a sync cannot produce one without the other
  (the `feature_tiers_generated.py` precedent).
- The engine reads it once at import into a module constant — zero per-request cost, which is
  what "at startup, not per request" was reaching for.
- The client carries the same identity from the same file, baked at build time so the two cannot
  be skewed by hand.
- Compared on connect and after pairing. Same version with a different hash is its own defect —
  one version published twice with different content — and must be loud.
- A missing identity is reported as `null`, never fabricated. An engine too old to send the field
  yields the same. Both mean "cannot be verified", and under ruling 1 both refuse.

**Boundary, stated so nobody erases it.** This check CANNOT tell you that an engine's live routes
have drifted from its own committed contract, and must not try. That is
`contract.version-tracks-code`'s job; it belongs in the repository, where it runs every day, not
at connect time on someone's machine. Two checks, two questions.

Whether a mismatch refuses or warns is a **ruling, not an assumption**. Refusing is safest and
matches rule 0; warning is kinder during a staged rollout where a user cannot upgrade both
machines at once. The embedded engine always matches its app, so this only bites remote
connections — which is exactly where two builds from different days are normal.

### A lane verifies its ground before working

- `lane.preflight-deterministic` [PARTIAL] (#5048) — a lane checks its environment once, before work, and reports.
  Built in pieces: `fichero-server/scripts/dev_venv_preflight.py` (the launcher's venv, `fichero-server/tests/unit/scripts/test_dev_venv_preflight.py`),
  `builder nightly-preflight` (`local.nightly.preflight` in `harness/building-fichero-locally.md`) and
  `builder machines scanners`. Not built: one per-lane preflight before a step starts that checks the branch, the
  venv, the contract, the Swift test path, stale test-host registrations and stale spec tags, and only reports.

A worker or manager lane confirms its environment before doing work, and refuses loudly rather
than discovering the problem hours later through a confusing symptom.

Everything that cost time on 2026-09-26 was an unverified assumption about the environment, not
a mistake in reasoning: a revoked token, a closed Xcode reported as a broken server, sixty stale
`LaunchServices` registrations behind a `HOST NEVER STARTED`, a drifted venv behind a refused
regeneration. Each was cheap to check and expensive to diagnose.

The preflight answers, deterministically and in one place: the right worktree and branch; a venv
that can actually run the sync; whether the contract matches the code; whether the Swift test
path is available at all; whether stale processes or registrations will sabotage a test host; and
whether the spec's own tags still match GitHub.

That last one is here because a check nobody runs is not a check. `spec_pipeline check` has caught
behaviours tagged broken against closed issues since it was written, but it is network-dependent
and therefore a manual dispatch step — so it went unrun and five stale tags accumulated by
2026-09-26. A stale tag is expensive in a specific way: work is chosen by reading which behaviours
are broken, so it sends someone to fix what is already fixed, and they find working code and
conclude they misread the spec rather than that the spec is wrong. Running it once per lane, before
any work is chosen, is the cheapest point at which that cannot happen. It is a NOTE, never a
blocker: each finding is either a stale tag or an issue closed too early, and only a person can
say which.

It **reports** rather than repairs. Repair is a decision — reinstalling an editable package
changes the contract version, which is a release decision, not housekeeping.

## Test matrix

Spec-led: each behaviour is pinned by a test that names it, and asserts the BEHAVIOUR rather
than the implementation.

| Behaviour | Test asserts |
|---|---|
| `contract.version-tracks-code` | a contract behind `pyproject.toml` FAILS; a matching one passes; an unreadable input FAILS rather than passing |
| `contract.never-hand-edited` | regenerating produces byte-identical output to the committed contract; a patched single field is detected |
| `contract.runtime-compatibility` | matching contracts connect; a version mismatch is surfaced naming both sides; same-version/different-hash is caught; an unreadable identity fails loudly |
| `lane.preflight-deterministic` | each condition is detected on a synthesised broken environment; a healthy environment passes; the check never reports success on input it could not read |

A guard that can return an empty set and satisfy an empty expectation is worse than no guard.
This was live on the same day: three field-coverage tests used `Mirror`, which sees only stored
properties, and went blind the moment `swift-openapi-generator` moved a schema to copy-on-write
storage. They now read the contract instead, and a companion test asserts the reader actually
sees known fields — so "blind" and "satisfied" cannot look alike.

## Rulings (design lead, 2026-09-26)

1. **A runtime contract mismatch REFUSES a remote connection**, and the UI names both
   versions and which side is older. Matches rule 0: fail loudly, never fall back silently.
   The cost is accepted — a remote library is unusable until both machines are updated.
2. **`info.version` ALWAYS equals `pyproject.toml`.** Any divergence is a failure, checkable
   every day rather than only in the release lane. A version bump therefore carries a contract
   regeneration, even when the wire did not change. (It is how drift reached four releases:
   a rule that only binds at release boundaries is invisible in between.)
3. **The lane preflight REPORTS ONLY.** It never repairs. Reinstalling an editable package
   changes the contract version, which is a release decision, not housekeeping — and an
   unattended lane must not surprise the maintainer while he is away.

Related ruling, `#5044`: `AgentNoteSourceAnchor` is **kept** and the spec corrected. The
"subset" claim is a factual error, and anchoring a note to a page or expediente with no
document is deliberate. `SourceAnchor.document_id` stays required.
**Superseded by the manager ruling of 2026-12-24 (#8185, `source.builds-on-the-anchor`):** notes now take a
`SourceAnchor`, and `SourceAnchor.document_id` stays required: a note on a case file is a page-less anchor on the
case file's folder, which is a document, with the case file kept as an extra field. The old shape is accepted and
converted for one release.

## Triaged from the backlog (2026-10-04)
- `contract.no-interpolated-api-paths` — **[GAP]** (#4526) the ~60 interpolated "/api/..." strings sent through requestData in EntityService+* and ImageEditingService are replaced by generated typed operations. Not yet: on 2026-12-03, 88 `endpointData(path: "/api/…")` calls remain, most in `EntityService+KnowledgeGraph.swift` and `EntityService+Claims.swift`; #1406 asked the same and closes as its duplicate.
- `contract.endpoint-ownership-decided` — **[GAP]** (#3759) GET /api/registry/open, /api/storage/debug/{doc_id} and /api/workflow-execution/stream/{thread_id} each have a recorded owner: Swift-wired or engine/CLI-only.
- `contract.every-route-in-the-api-reference` — **[GAP]** (#5095) every FastAPI route is documented in the API reference; 15 landed, residual coverage-check reds remain. Not yet: on 2026-12-03, `api-reference/path_allowlist.json` excuses 582 paths, 536 with one pasted sentence; #3638 asked the same and closes as its duplicate.
- `contract.rest-convention-offenders-fixed` — **[GAP]** (#4266) POST /registry/update-access becomes PATCH/PUT and the get_tool_prompt operation (POST /workflows/tools/{tool_name}/prompt) becomes GET, then their KNOWN_VIOLATIONS entries in check_rest_conventions.py are removed.
- `contract.coverage-matrix-known-gaps-clean` — **[OK]** (#4212) check_endpoint_coverage_matrix.py fails when a known_gaps entry names an operation the Swift code now reaches, or one that is gone. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::TestAStaleEntryFails::test_an_entry_for_a_reached_operation_fails`, `::TestAStaleEntryFails::test_an_entry_for_a_gone_operation_fails`. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`.
- `contract.coverage-matrix-says-why` — **[OK]** (#4212) every operation the Swift code does not reach has a known_gaps entry with a class from `CLASS_FIELDS`, an area, a why and the fields its class needs (the guard's module docstring lists the four classes and their fields); a spec it names is a file, "no spec" stays at most `_meta.no_spec_max`, which may only fall; an issue is a number or "to-file"; an `app_reach` claim is confirmed in Swift code. An operation also counts as reached when its handler invokes a registered action whose name is in Swift code outside the generated AppleScript verb tables. The default output counts each class and tabulates class by area; `--todo` lists the to-do entries by surface with their spec; `--class` and `--area` filter. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::TestEveryLedgerEntryHasAClassAndItsFields`, `::TestAnActionTheAppInvokesReachesItsTypedRoute`, `::TestAnAppReachClaimIsChecked`, `::TestTheOutputSaysWhyByClassAndArea`.
- `contract.coverage-matrix-checks-call-sites` — **[OK]** (#4213) the endpoint coverage matrix verifies the generated operation call sites, not a path string in a doc comment. Built: in #5105/#5108, the store axis looks up the operation name from the operation id and strips comments. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::test_the_operation_name_is_derived_from_the_operation_id`, `::test_a_doc_comment_naming_a_path_is_stripped`.
- `contract.no-hand-maintained-mirror-models` — **[GAP]** (#4608) Swift uses generated OpenAPI types directly; ToolInfo (Models/WorkflowToolTypes.swift:18) and its convertToToolInfo mirror are retired.
- `contract.version-has-one-source` — **[OK]** (#5053) the OpenAPI sync and `check_openapi_version_current` read the same version source, so the sanctioned sync command always satisfies the guard. Built: the export runs the engine from the source checkout, whose version is read from `pyproject.toml` (`_resolve_engine_version`, #5679), and the guard reads the same file. Test: `fichero-server/tests/unit/api/test_contract_identity.py::test_baked_version_tracks_pyproject`.
- `contract.health-with-no-project` — **[OK]** (#5679) `GET /api/health` answers for the engine: with no
- `contract.health-fast-under-load` — **[PARTIAL]** (#5843) `/api/health` answers from held state in under a second while a model loads and a page is read: it is served on the event loop, its provisioned-runtime versions are held for 30 s rather than read from disk each poll, and model loads and reads run in threads or the model server's own process. A loop held up for over a second (a blocking call in an `async def`, or a thread holding the GIL, like Kraken's first `import torch`) is logged with the loop thread's stack (`core/loop_lag.py`), so the log names the cause; the watcher also re-arms faulthandler's one process-wide dump timer each heartbeat, ONE-SHOT, so a loop held over 30 s gets one stack dump of every thread per stall (a repeating dump kept walking live frames at 99% CPU and spun the gate's api part; #6008, found in #6007; `fichero-server/tests/unit/core/test_no_test_arms_a_repeating_dump_6007.py::test_the_watchers_dump_is_one_shot_per_stall`), unless `FICHERO_LOOP_DUMP=0`, which the test suite sets so the engine never replaces the suite's own hang dump (#6007; `fichero-server/tests/unit/api/test_previous_stall_in_health_5843.py::test_the_loop_watcher_leaves_the_suites_hang_dump_alone_when_told_to`) and the lifespan runs its WHOLE shutdown in a `finally`, however the server ends (a body that raises, a cancelled lifespan at a forced shutdown): the watcher and its dump timer, live runs paused at a checkpoint, the event streams, then the projects and the app database checkpointed and closed (first, as a normal quit always did), then Bonjour, Tailscale and local models, each step guarded so one failure does not skip the rest and leave a WAL to replay (#6007, ## 990; `fichero-server/tests/unit/api/test_lifespan_stops_its_loop_watcher_6007.py`); the in-process Kraken import is the suspected one and moving it to a process is not done (open). Pinned by `test_health_while_the_loop_is_busy_5843.py`.
  project named it is healthy and says "No project is selected."; naming a project that is not on this Mac it
  is still healthy, says "The project this caller names is not on this Mac; choose one.", and echoes no path
  and names no route (a caller's stale default, such as an old container path, is not repeated back). Nothing
  is created on disk (#5136 holds). WHY (2026-10-11, the MCP onboarding walk): with no project chosen, health
  said `unhealthy`, named a stale container path and told an agent to POST /api/library. Tested in
  `fichero-server/tests/unit/api/test_health_with_no_project_5679.py`.
- `contract.dev-engine-version-is-its-source` — **[OK]** (#5679) an engine run from a source checkout reports
  the version in the `pyproject.toml` it runs from, not an older install's metadata in its venv (seen
  2026-10-11: `backend_version` 2026.9.20 beside contract 2026.10.11); a built engine, with no
  `pyproject.toml` beside its package, reports its distribution's. Same test file.
- `contract.release-engine-reports-its-release` — **[OK]** (#6723) a release's engine reports the release it shipped in,
  "2026.11.18 (29)" (version and build), as `backend_version` and in a bug report's `engine_version`, not its distribution's
  version, which is the API contract's (seen 2026-11-18: an engine reporting 2026.10.30 in a 2026.11.18 release). The
  contract version is reported apart, as `contract.version` in health and `contract_version` in a bug report.
  `scripts/stamp_release_into_engine.sh` writes `fichero_server/release-stamp.txt` ("<version> <build>") into the staged
  engine in `build-release-dmg.sh`, before signing; the file is never tracked. A source checkout and an unstamped build
  report what they did before. `release_guard.smoke` refuses to publish a DMG whose engine stamp is missing or differs
  from the app's `CFBundleShortVersionString` and `CFBundleVersion`; the Mac app's launch check compares the
  contract version, not the release one, to its stamps, and the pairing version-mismatch sentence
  (`sharing.version-mismatch-says-which-side`) keeps comparing contract versions on both Macs. Tests: `fichero-server/tests/unit/api/test_engine_reports_its_release_6723.py`
  (a stage stamped with 2026.11.18 build 29 resolves to `2026.11.18 (29)`), `fichero-server/tests/unit/scripts/test_release_guard.py`. Built note (#8511): the same test file also covers the release-notes generator.
  Built 2026-12-23 (#8514): the same test file's release-notes order now reads `docs/contributor_manual/specs/milestones.txt`
  through `fichero_builder.target_milestones` (`::test_milestones_without_a_build_order_go_by_commit_count_and_the_order_is_read_from_the_list`), not the old build order file.
- `contract.identity-guard-sees-code-drift` — **[OK]** (#5080) the contract-identity guard fails when the committed contract no longer describes the code, not only when it differs from its own hash. Built: as a second check beside it (#4989), the committed contract is compared with the live export, paths and schemas, and `scripts/check_openapi_route_set_current.py` compares the route set. Tests: `fichero-server/tests/unit/api/test_openapi_export.py::test_committed_contract_matches_the_code`, `fichero-server/tests/unit/scripts/test_check_openapi_route_set_current.py::test_a_route_served_but_absent_from_the_contract_fails`.

## Build order

Cut in the 2026-12-03 milestone audit. Every behaviour above that is not [OK] is in one step.

### Stage 1 — the guards fail on what they report

#### Step 1.1 — a stale coverage-matrix entry fails, and the two REST offenders are fixed (#4212, #4266)
- Behaviours: `contract.coverage-matrix-known-gaps-clean`, `contract.rest-convention-offenders-fixed`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Size: S

#### Step 1.2 — each unowned endpoint has a recorded owner (#3759)
- Behaviours: `contract.endpoint-ownership-decided`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Size: S

#### Step 1.3 — the API reference documents routes, and the pasted allowlist reason is refused (#5095)
- Behaviours: `contract.every-route-in-the-api-reference`
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Size: M

### Stage 2 — the app calls the generated client

#### Step 2.1 — the hand-kept Swift mirror models are retired (#4608)
- Behaviours: `contract.no-hand-maintained-mirror-models`
- Tests: fichero/Tests/Unit/general/Contract
- Size: M

#### Step 2.2 — the interpolated `/api/` paths become generated operations (#4526)
- Behaviours: `contract.no-interpolated-api-paths`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py, fichero/Tests/Unit/general/Contract
- Size: L (split by service file when it is started: the knowledge graph and claims files hold most of the 88 calls)

### Stage 3 — health and the lane

#### Step 3.1 — health answers in under a second while a model loads (#5843)
- Behaviours: `contract.health-fast-under-load`
- Tests: fichero-server/tests/unit/api/test_health_while_the_loop_is_busy_5843.py, fichero-server/tests/unit/api/test_event_loop_not_held_5843.py
- Size: M

#### Step 3.2 — one lane preflight reports its ground before a step (#5048)
- Behaviours: `lane.preflight-deterministic`
- Tests: a lane-preflight test in fichero-builder/tests, to write
- Size: M

## Future (ideas, not scheduled)
