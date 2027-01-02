# Version and Contract Integrity — Design Spec (#5046)

> Milestone: version-and-contract-integrity
> Manual: contributor-facing. The one user-visible consequence — a connection refused or
> flagged because two machines disagree about the contract — belongs to
> `transport/` alongside the pairing surfaces.

> Design-led (Testing Constitution). **Status: groomed 2026-12-27 (#8649), Fable-reviewed; no open owner question.**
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

- `contract.runtime-compatibility` [PARTIAL] App half not built: the person sees no mismatch notice in the app naming both sides; Test (to write): <fichero/Tests/Unit/ContractMismatchTests.swift>. (#5047) — app and engine compare the contract identity on connect and after
  pairing; a mismatch or a missing identity refuses, naming both sides. Built: `ContractCompatibility` in
  `fichero/fichero-api-client`, read by `AppState+HealthCheck.swift`, `LivePairingHost.swift`,
  `RemoteClientPairingFlow+Exchange.swift` and `EngineSocketConflict.swift`. Tests:
  `ContractCompatibilityTests.swift (in fichero/Tests/Unit/general/Transport)`, `fichero-server/tests/unit/api/test_contract_identity.py::test_client_and_engine_bake_the_same_identity`.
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

- `lane.preflight-deterministic` [PARTIAL] (#5048; closed, left work is Steps 1.5 to 4.1) — a lane checks its environment once, before work, and reports.
  Built in pieces: `fichero-server/scripts/dev_venv_preflight.py` (the launcher's venv, `fichero-server/tests/unit/scripts/test_dev_venv_preflight.py`),
  `builder nightly-preflight` (`local.nightly.preflight` in `harness/building-fichero-locally.md`) and
  `builder machines scanners`. Not built: one per-lane preflight before a step starts that checks the branch, the
  venv, the contract, the Swift test path, stale test-host registrations and stale spec tags, and only reports.

- `lane.preflight.branch-venv-contract` [PARTIAL] (#7687) — the lane preflight reports the worktree and branch, whether the venv can run the OpenAPI sync (reusing `dev_venv_preflight.py`) and whether the contract version equals `pyproject.toml`; report only. Tests: `fichero-builder/tests/test_lane_preflight.py::test_the_worktree_and_branch_are_reported`, `::test_a_stale_contract_version_is_reported`, `::test_unreadable_input_is_a_failure_not_a_pass`. Built note: the contract line runs `scripts/check_openapi_version_current.py` in the worktree; Left: the venv line (whether the venv can run the OpenAPI sync) is not built; it is Step 1.16 (#8900).
- `lane.preflight.swift-path-and-stale-hosts` [GAP] (#7687) — it reports whether the Swift test path is available and how many stale test-host registrations exist. Test (to write): same file (Step 2.1).
- `lane.preflight.stale-spec-tags` [GAP] (#7687) — it reports spec tags that disagree with GitHub as a NOTE, never a blocker, and says so when the network is down. Test (to write): same file (Step 3.1).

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

## Triaged from the backlog (2026-10-04)
- `contract.no-interpolated-api-paths` — **[PARTIAL]** (#4526) the interpolated "/api/..." strings sent through requestData in EntityService+* are replaced by generated typed operations. Built: part. Recounted 2026-12-27 as every `"/api/` literal in hand-written Swift (the earlier 88 and 46 came from a single-line regex that missed multi-line and helper-wrapped calls, so that progress claim is withdrawn): about 112, namely `EntityService+KnowledgeGraph.swift` 46, `EntityService+Claims.swift` 37, `EntityService+Bibliography.swift` 15, `Taxonomy/EntityService+SwiftUI.swift` 8, `EntityService+EntityCuration.swift` 3, `EntityService+Enrichment.swift` 2, and `ImageEditingService.swift` 1 (an image preview URL built with `URLComponents`, not a JSON call: the one written exemption). Test (to write): a guard that fails on any such literal, including a multi-line and a helper-wrapped call, ending at baseline zero (Step 3.2). #1406 asked the same and closes as its duplicate.
- `contract.endpoint-ownership-decided` — **[PARTIAL]** (#3759) GET /api/registry/open, /api/storage/debug/{doc_id} and /api/workflow-execution/stream/{thread_id} each have a recorded owner: Swift-wired or engine/CLI-only. Built: `registry/open` is read by `KnownLibraryRegistryStore.swift`, `PairingService+HostState.swift` and `SyncedHostAsk.swift`; the other two have ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json` (`storage/debug`: class `remove`; `workflow-execution/stream`: class `merge` into `GET /api/activity/stream`). Test (to write): one test pins that each of the three is Swift-reached or in the ledger with a class (Step 1.2); the two decisions are carried out by Step 2.5 and Step 2.6.
- `contract.every-route-in-the-api-reference` — **[GAP]** (#5095; Steps 1.11, 1.13, 2.3 to 4.3) every FastAPI route is documented in the API reference. Not yet: on 2026-12-27 `api-reference/path_allowlist.json` excuses 581 paths, 535 with one pasted sentence; 31 name paths no longer in the contract, 46 are already documented, and 12 public paths are neither documented nor allowlisted, so `test_docs_coverage` is red today. #3638 asked the same and closes as its duplicate. Test (to write): `test_docs_coverage` with an empty allowlist (Step 4.3).
- `contract.docs-allowlist-reasons-are-distinct` — **[GAP]** (#5095) the docs-coverage guard refuses one pasted reason on many paths and holds the live tree to committed baselines (`max_paths`, `max_repeat`) that may only fall. Test (to write): `test_docs_coverage.py`, `test_a_reason_pasted_on_many_paths_is_refused`, on a synthesised allowlist (Step 1.3).
- `contract.api-reference-covers-kg` — **[GAP]** (#5095) the first 36 still-allowlisted `/api/kg/*` paths (sorted; 71 in all on 2026-12-27) are in the API reference on their own page and out of the allowlist. Test (to write): the same guard, shrinking baseline (Step 2.3).
- `contract.api-reference-covers-kg-rest` — **[GAP]** (#5095) the other `/api/kg/*` paths likewise (Step 2.4).
- `contract.api-reference-covers-documents` — **[GAP]** (#5095) the `/api/documents/*` paths (35 on 2026-12-27) likewise (Step 3.3).
- `contract.api-reference-covers-research` — **[GAP]** (#5095) the `/api/research/*` paths (24 on 2026-12-27) likewise (Step 3.4).
- `contract.claims-service-uses-typed-operations` — **[PARTIAL]** (#4526) the first 18 of the 37 `"/api/` literals in `EntityService+Claims.swift` are generated operations that return the generated type, with no re-encoding to `Data`. Built: the 18 are converted (the four entity lookups moved to `EntityService+Entities.swift` and the classification calls to `EntityService+Prototypes.swift`; the review-queue model reads the generated `QueueListResponse`; the other 19 are `contract.claims-service-uses-typed-operations-rest`). Test: `fichero/Tests/Unit/general/Transport/ClaimsTypedOperationsTests.swift`, one round-trip test per converted write route (Step 1.7).
- `contract.kg-service-uses-typed-operations` — **[GAP]** (#4526) the first 16 of the 46 literals in `EntityService+KnowledgeGraph.swift` likewise. Test (to write): `KnowledgeGraphTypedOperationsATests.swift` (Step 1.8).
- `contract.kg-service-uses-typed-operations-rest` — **[GAP]** (#4526) the next 15 likewise. Test (to write): `KnowledgeGraphTypedOperationsBTests.swift` (Step 2.2).
- `contract.taxonomy-service-uses-typed-operations` — **[PARTIAL]** (#4526) the 8 literals in `Taxonomy/EntityService+SwiftUI.swift` likewise. Built: every route but two is a generated operation; the tree read maps the generated rows into `TaxonomyTable.rows(from:)` without re-encoding. Not built: `starter-trees/{id}/import` and `category-decision` stay on their path strings, because both answer `audit_ids` and `check_undo_coverage.py` counts only `audit_id`, so converting them adds two undo gaps; they convert once the check also accepts `audit_ids`. Test: `fichero/Tests/Unit/general/Transport/TaxonomyTypedOperationsTests.swift` (Step 1.9).
- `contract.rest-convention-offenders-fixed` — **[GAP]** (#8894) the `get_tool_prompt` operation (`POST /workflows/tools/{tool_name}/prompt`) keeps POST because it carries a JSON `config` body, which a GET cannot, and moves to `RULE_IS_WRONG` with that reason (the app calls it from `WorkflowService.swift`). `POST /registry/update-access` is not converted: `source/libraries-and-registry.md` deletes it (Steps 2.1, 2.4), which retires the former Step 1.1 (#4266, closed as not planned) and removes its `KNOWN_VIOLATIONS` entry. Checked 2026-12-27: both entries are still in `KNOWN_VIOLATIONS` of `scripts/check_rest_conventions.py`. Test (to write): `check_rest_conventions.py` with an empty `KNOWN_VIOLATIONS` passes on the regenerated contract (Step 1.10, after the other spec's Step 2.1 lands).
- `contract.docs-red-paths-documented` — **[OK]** (#8895) the 12 public paths that are neither documented nor allowlisted (8 `/api/taxonomy/*`, 2 `/api/signs/sequences/*`, 2 `/api/mcp-servers/*secrets*`) are documented. Test: `fichero-server/tests/contracts/test_docs_coverage.py::test_every_public_openapi_path_is_documented_or_allowlisted`. Built note: 16 paths were undocumented by 12-30 (the 12 above and 4 `/api/training/*`), and 2 more (`/api/documents/{doc_id}/file` and `/api/documents/{doc_id}/working-reading`) joined the contract later; `taxonomy.md`, `signs.md`, `mcp-servers.md`, `training.md` and `documents.md` in `api-reference/` cover all 18.
- `contract.docs-allowlist-has-no-stale-entries` — **[GAP]** (#8897) the allowlist holds no path that is gone from the contract and none that is already documented. Test (to write): `test_an_allowlist_entry_for_a_gone_path_fails` (Step 1.13).
- `contract.api-reference-documented-means-exact` — **[GAP]** (#8903) a path counts as documented only as an exact path with its method on a heading or table row, not as a substring of a longer path or a bare list. Test (to write): `test_a_path_inside_a_longer_path_is_not_documented` (Step 2.7).
- `contract.api-reference-generated` — **[GAP]** (#5095) the remaining per-path reference is generated from the contract's operation summaries, with a guard that every operation has one. Test (to write): `test_generate_api_reference.py` (Step 4.2).
- `contract.claims-service-uses-typed-operations-rest` — **[GAP]** (#8896) the other 19 literals in `EntityService+Claims.swift` likewise. Test (to write): `ClaimsTypedOperationsRestTests.swift` (Step 1.12).
- `contract.kg-service-uses-typed-operations-last` — **[GAP]** (#8905) the last 15 literals in `EntityService+KnowledgeGraph.swift` likewise. Test (to write): `KnowledgeGraphTypedOperationsCTests.swift` (Step 3.5).
- `contract.bibliography-service-uses-typed-operations` — **[PARTIAL]** (#8898) the 15 literals in `EntityService+Bibliography.swift` likewise. Built: the file has no `"/api/` literal; the reference edit sheet builds a generated `ReferencePatchRequest`, and `ReferenceStore` reads `ReferenceWithProvenanceResponse.reference`. Test: `fichero/Tests/Unit/general/Transport/BibliographyTypedOperationsTests.swift` (Step 1.14).
- `contract.curation-enrichment-use-typed-operations` — **[PARTIAL]** (#8899) the 3 literals in `EntityService+EntityCuration.swift` and 2 in `EntityService+Enrichment.swift` likewise. Tests: `fichero/Tests/Unit/general/Transport/CurationEnrichmentTypedOperationsTests.swift` (`testEnrichPreviewRoundTripsTheGeneratedResponse`, `testEnrichImportRoundTripsTheGeneratedResponse`, `testCandidatePairsRoundTripTheGeneratedEnvelopeWithTheScopeOnTheWire`). Left: `POST /authority/refresh` and `POST /authority/link` keep their path literals, because converting them drops the literal `check_undo_coverage.py` reads and adds 2 undo gaps; they wait on a ruling on that guard (register the undo for `link`, cache-fill status for `refresh`).
- `contract.storage-debug-route-removed` — **[GAP]** (#8901) `GET /api/storage/debug/{doc_id}` is removed, as its ledger class `remove` records. Test (to write): the coverage-matrix guard passes with its entry gone (Step 2.5).
- `contract.workflow-stream-merged-into-activity` — **[GAP]** (#8902) `GET /api/workflow-execution/stream/{thread_id}` is merged into `GET /api/activity/stream`, as its ledger class `merge` records. Test (to write): the coverage-matrix guard passes with its entry gone (Step 2.6).
- `contract.toolinfo-parity-pinned` — **[GAP]** (#4608) a test pins `ToolInfo` against the generated tool type, including which fields are optional (an older engine's missing fields). Test (to write): `ToolInfoParityTests.swift` (Step 1.6).
- `contract.toolinfo-callers-use-generated-type` — **[GAP]** (#8906) every folder that names `ToolInfo` moves to the generated type, one step per folder group. Test (to write): the callers tests of Steps 3.6 to 3.8.
- `lane.preflight.venv` — **[GAP]** (#8900) the lane preflight reports whether the venv can run the OpenAPI sync, reusing `dev_venv_preflight.py`. Test (to write): `test_a_venv_that_cannot_run_the_sync_is_reported` (Step 1.16).
- `contract.coverage-matrix-known-gaps-clean` — **[OK]** (#4212) check_endpoint_coverage_matrix.py fails when a known_gaps entry names an operation the Swift code now reaches, or one that is gone. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::TestAStaleEntryFails::test_an_entry_for_a_reached_operation_fails`, `::TestAStaleEntryFails::test_an_entry_for_a_gone_operation_fails`. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`.
- `contract.coverage-matrix-says-why` — **[OK]** (#4212) every operation the Swift code does not reach has a known_gaps entry with a class from `CLASS_FIELDS`, an area, a why and the fields its class needs (the guard's module docstring lists the four classes and their fields); a spec it names is a file, "no spec" stays at most `_meta.no_spec_max`, which may only fall; an issue is a number or "to-file"; an `app_reach` claim is confirmed in Swift code. An operation also counts as reached when its handler invokes a registered action whose name is in Swift code outside the generated AppleScript verb tables. The default output counts each class and tabulates class by area; `--todo` lists the to-do entries by surface with their spec; `--class` and `--area` filter. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::TestEveryLedgerEntryHasAClassAndItsFields`, `::TestAnActionTheAppInvokesReachesItsTypedRoute`, `::TestAnAppReachClaimIsChecked`, `::TestTheOutputSaysWhyByClassAndArea`.
- `contract.coverage-matrix-checks-call-sites` — **[OK]** (#4213) the endpoint coverage matrix verifies the generated operation call sites, not a path string in a doc comment. Built: in #5105/#5108, the store axis looks up the operation name from the operation id and strips comments. Tests: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py::test_the_operation_name_is_derived_from_the_operation_id`, `::test_a_doc_comment_naming_a_path_is_stripped`.
- `contract.no-hand-maintained-mirror-models` — **[GAP]** (#4608; Steps 1.6, 2.8, 3.6 to 3.9) Swift uses generated OpenAPI types directly; `ToolInfo` (`fichero/fichero-core/Sources/FicheroCore/Actions/Tools/ToolInfo.swift`, named in 41 files) and its `convertToToolInfo` mirror are retired in stages: parity test, typealias, callers by folder, then the alias goes. Test (to write): `WorkflowToolTypesTests.swift` (Step 3.9).
- `contract.version-has-one-source` — **[OK]** (#5053) the OpenAPI sync and `check_openapi_version_current` read the same version source, so the sanctioned sync command always satisfies the guard. Built: the export runs the engine from the source checkout, whose version is read from `pyproject.toml` (`_resolve_engine_version`, #5679), and the guard reads the same file. Test: `fichero-server/tests/unit/api/test_contract_identity.py::test_baked_version_tracks_pyproject`.
- `contract.health-with-no-project` — **[OK]** (#5679) `GET /api/health` answers for the engine: with no
  project named it is healthy and says "No project is selected."; naming a project that is not on this Mac it
  is still healthy, says "The project this caller names is not on this Mac; choose one.", and echoes no path
  and names no route (a caller's stale default, such as an old container path, is not repeated back). Nothing
  is created on disk (#5136 holds). WHY (2026-10-11, the MCP onboarding walk): with no project chosen, health
  said `unhealthy`, named a stale container path and told an agent to POST /api/library. Tested in
  `fichero-server/tests/unit/api/test_health_with_no_project_5679.py`.
- `contract.health-fast-under-load` — **[PARTIAL]** (#5843) `/api/health` answers from held state in under a second while a model loads and a page is read: it is served on the event loop, its provisioned-runtime versions are held for 30 s rather than read from disk each poll, and model loads and reads run in threads or the model server's own process. A loop held up for over a second (a blocking call in an `async def`, or a thread holding the GIL, like Kraken's first `import torch`) is logged with the loop thread's stack (`loop_lag.py`), so the log names the cause; the watcher also re-arms faulthandler's one process-wide dump timer each heartbeat, ONE-SHOT, so a loop held over 30 s gets one stack dump of every thread per stall (a repeating dump kept walking live frames at 99% CPU and spun the gate's api part; #6008, found in #6007; `fichero-server/tests/unit/core/test_no_test_arms_a_repeating_dump_6007.py::test_the_watchers_dump_is_one_shot_per_stall`), unless `FICHERO_LOOP_DUMP=0`, which the test suite sets so the engine never replaces the suite's own hang dump (#6007; `fichero-server/tests/unit/api/test_previous_stall_in_health_5843.py::test_the_loop_watcher_leaves_the_suites_hang_dump_alone_when_told_to`) and the lifespan runs its WHOLE shutdown in a `finally`, however the server ends (a body that raises, a cancelled lifespan at a forced shutdown): the watcher and its dump timer, live runs paused at a checkpoint, the event streams, then the projects and the app database checkpointed and closed (first, as a normal quit always did), then Bonjour, Tailscale and local models, each step guarded so one failure does not skip the rest and leave a WAL to replay (#6007, ## 990; `fichero-server/tests/unit/api/test_lifespan_stops_its_loop_watcher_6007.py`); the in-process Kraken import is suspected, not proven, and a child process is barred (Decision 4); Step 1.4 measures which import holds the loop. Pinned by `test_health_while_the_loop_is_busy_5843.py`.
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

## Decisions

Engineering questions decided in the 2026-12-27 grooming (#8649); the product rulings are the three above.

1. **Waves.** Wave 1 holds the steps that touch no common file; a step that names a file another step of its wave names carries `After:`; wave N+1 starts when wave N has landed.
2. **The docs allowlist is a shrinking baseline.** `path_allowlist.json` is edited only to remove paths (a path comes out when its family is documented); a reason may not be repeated beyond a limit the guard names. The families are written in the waves below, by path family; the rest is Step 4.2.
3. **Typed operations before the guard.** The raw-path guard (Step 3.2) arrives after the three service files are typed, so its baseline starts at zero; no interim baseline is raised or kept.
4. **No re-exec child and no `fork()` for the Kraken import** (Step 1.4). `kraken_runtime.py` records both as tried and proven broken (a second-level sandbox-inherit child hangs in `_libsecinit_appsandbox`, #4555; torch is already loaded here through pykeen, so `fork()` is unsafe), and no unit test can catch that hang: it shows only in a signed build. The stall is measured first (Step 1.4), because the first `import torch` is suspected, not proven. A later fix may host the import in the existing model-server process only if that is a first-level child, and its Done when must include a signed-sandbox smoke run.
5. **The lane preflight is a builder subcommand** (`builder lane-preflight`, module `lane_preflight` in fichero_builder), built in three small steps on one file (so each `After:` the one before), and wired to run at step start last (ruling 3: report only, never repair).
6. **`test_committed_contract_matches_the_code` needs the canonical venv.** Run in a venv whose fastapi/pydantic differ from the pinned ones it fails on `format: binary` in two multipart schemas; that is the environment, not drift, so it stays [OK] and the sync is run with `FICHERO_PYTHON_BIN` set to the current install.
7. **Issues the spec does not own moved out (2026-12-27):** #6299 to `sharing-two-macs` (owned by `sharing.multiuser-switch-says-the-refusal`), #5453, #5704 and #2884 to `automation` (MCP and CLI surfaces); #1406 closed as the duplicate of #4526.
8. **A typed-operation step converts a service completely and carefully.** Each service step writes its own new test file (never `EntityServiceTransportTests.swift`, which three parallel steps would share). A converted function returns the generated type: no re-encoding to `Data`, which drops fields the schema does not name and can change key and date encoding. The step names the callers that change, and one round-trip test per converted write route (PATCH/PUT bodies sent back) proves nothing is lost. Done means no `"/api/` literal in the file, not "no `endpointData(path:` call", so moving `path:` to the next line cannot satisfy it.
9. **`ToolInfo` retires in stages, and the older-engine rule is explicit.** The hand type keeps `parallelism`, `anchorsAt` and `modelKind` optional so older engines decode. Under ruling 1 a mismatched engine is refused, so strict decoding of the generated type is acceptable only after the contract check has run; the parity test (Step 1.6) pins which fields are optional, the typealias (Step 2.8) comes next, and callers move by folder (Steps 3.6 to 3.9) because the type is named in 41 files.
10. **Docs coverage.** "Documented" means an exact path plus its method on a heading or table row (Step 2.7), the allowlist is cleaned of its stale and already-documented entries first (Step 1.13), each family gets its own page so steps never share `index.md`, and the long tail is generated from the contract's operation summaries with a guard that every operation has one (Step 4.2), not hand-written in about 15 steps by cheap models that would invent endpoint behaviour.
11. **Fable review of 2026-12-27 (findings 1 to 9), all confirmed in the code and acted on; none rejected.** (1) Step 1.4 measures instead of moving the import. (2) the raw `/api/` count is about 112, not 46; four steps added, the guard matches any literal. (3) the tool-prompt route is called by `WorkflowService.swift` with a JSON body, so it keeps POST (Step 1.10) and only `update-access` changes verb (Step 1.1); the file paths are corrected. (4) `ToolInfo` is split (Decision 9). (5) the docs chain is re-ordered (Decision 10). (6) and (7) Decision 8, with `After:` lines for the shared files. (8) Steps 2.5 and 2.6. (9) Step 4.1 names `start_tool.py`, since `build.py` builds the DMG and is not where a step starts; Step 1.5 is split from the venv check (Step 1.16, reusing `dev_venv_preflight.py`); the header no longer says DRAFT. `scripts/check_spec_milestones_known.json` holds no entry for this spec, so there was nothing to remove.

## Open questions

None for the owner: every question here was an engineering one and is decided above.

## Plan steps

Wave N is the steps numbered N.x. Each cites its behaviours, its tests and its issue.

### Wave 1

#### Step 1.2 — one test pins an owner for registry, debug and the workflow stream (#8859)
- Behaviours: `contract.endpoint-ownership-decided`
- Files: `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Done when: `test_registry_debug_and_stream_each_have_an_owner` passes (each of the three is Swift-reached or has a ledger entry with a class) and fails when the entry is removed
- Size: S

#### Step 1.3 — the docs-coverage guard refuses a pasted reason (#8860)
- Behaviours: `contract.docs-allowlist-reasons-are-distinct`
- Files: `fichero-server/tests/contracts/test_docs_coverage.py`, `docs/contributor_manual/api-reference/allowlist_baseline.json` (new: `max_paths`, `max_repeat`)
- After: Step 1.13
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: `test_a_reason_pasted_on_many_paths_is_refused` passes on a synthesised allowlist (not on the live tree), the live tree is held to the committed `max_paths` and `max_repeat`, which may only fall, `test_the_allowlist_count_only_falls` passes, and no live reason is rewritten into filler
- Size: S

#### Step 1.4 — measure which import holds the loop while Kraken first loads (#5843)
- Behaviours: `contract.health-fast-under-load`
- Files: `fichero-server/src/fichero_server/core/loop_lag.py` (read), `fichero-server/tests/unit/api/test_event_loop_not_held_5843.py`, this spec's Decisions (the finding)
- Tests: fichero-server/tests/unit/api/test_health_while_the_loop_is_busy_5843.py, fichero-server/tests/unit/api/test_event_loop_not_held_5843.py
- Done when: the stall is reproduced, the `loop_lag` stack names the import that holds the loop, that finding is written under this spec's Decisions, and a test pins that `loop_lag` logs the holding stack; the manager writes the fix step from the finding (Decision 4 bars a re-exec child and `fork()`)
- Size: S

#### Step 1.5 — a lane preflight reports the branch and the contract version (#8861)
- Behaviours: `lane.preflight.branch-venv-contract`
- Files: `lane_preflight.py (in fichero-builder/fichero_builder)` (new), `fichero-builder/fichero_builder/__main__.py` (the `lane-preflight` subcommand)
- Tests: test_lane_preflight.py (in fichero-builder/tests) (new)
- Done when: `test_the_worktree_and_branch_are_reported`, `test_a_stale_contract_version_is_reported` and `test_unreadable_input_is_a_failure_not_a_pass` pass; it calls `check_openapi_version_current.py`, it does not reimplement it
- Size: S

#### Step 1.6 — a test pins `ToolInfo` against the generated tool type (#4608)
- Behaviours: `contract.toolinfo-parity-pinned`
- Files: `ToolInfoParityTests.swift (in fichero/Tests/Unit/general/Models)` (new)
- Tests: ToolInfoParityTests.swift (in fichero/Tests/Unit/general/Models)
- Done when: `ToolInfoParityTests` pass and fail when a field is added to the schema or an optional field (`parallelism`, `anchorsAt`, `modelKind`) is made required
- Size: S

#### Step 1.7 — the claims service calls generated operations, first half (#8862)
- Behaviours: `contract.claims-service-uses-typed-operations`
- Files: fichero/fichero/Services/EntityService+Claims.swift (the first 18 `"/api/` literals by line)
- Tests: ClaimsTypedOperationsTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: those 18 literals are gone, each converted function returns the generated type with no re-encoding to `Data`, its callers are named in the commit, and `ClaimsTypedOperationsTests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.8 — the knowledge-graph service calls generated operations, first third (#8863)
- Behaviours: `contract.kg-service-uses-typed-operations`
- Files: fichero/fichero/Services/EntityService+KnowledgeGraph.swift (the first 16 `"/api/` literals by line)
- Tests: KnowledgeGraphTypedOperationsATests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: those 16 literals are gone, each converted function returns the generated type with no re-encoding to `Data`, and `KnowledgeGraphTypedOperationsATests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.9 — the taxonomy service calls generated operations (#8864)
- Behaviours: `contract.taxonomy-service-uses-typed-operations`
- Files: fichero/fichero/Services/Taxonomy/EntityService+SwiftUI.swift
- Tests: TaxonomyTypedOperationsTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: the file contains no `"/api/` literal, each converted function returns the generated type with no re-encoding to `Data`, and `TaxonomyTypedOperationsTests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.10 — the tool-prompt route keeps POST and says why (#8894)
- Behaviours: `contract.rest-convention-offenders-fixed`
- Files: `scripts/check_rest_conventions.py` (`KNOWN_VIOLATIONS`, `RULE_IS_WRONG`)
- Tests: test_check_rest_conventions.py (in fichero-server/tests/unit/scripts)
- Done when: `get_tool_prompt_api_workflows_tools__tool_name__prompt_post` is in `RULE_IS_WRONG` with the reason that it carries a JSON `config` body (a GET cannot), `KNOWN_VIOLATIONS` holds no entry but update-access (which `source/libraries-and-registry.md` Step 2.1 deletes with its route) and `test_no_known_violations_remain` passes on the regenerated contract with that one exception, and with none once Step 2.1 has landed
- Size: S

#### Step 1.11 — the 12 paths that are neither documented nor allowlisted are documented (#8895)
- Behaviours: `contract.docs-red-paths-documented`
- Files: `docs/contributor_manual/api-reference/taxonomy.md` (new), `docs/contributor_manual/api-reference/signs.md` (new), `docs/contributor_manual/api-reference/mcp-servers.md` (new), `docs/contributor_manual/api-reference/documents.md` (new)
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: the 8 `/api/taxonomy/*`, 2 `/api/signs/sequences/*` and 2 `/api/mcp-servers/*secrets*` paths are each on their own page with method and purpose read from the route, and `test_every_public_openapi_path_is_documented_or_allowlisted` passes
- Size: S

#### Step 1.12 — the claims service calls generated operations, second half (#8896)
- Behaviours: `contract.claims-service-uses-typed-operations-rest`
- Files: fichero/fichero/Services/EntityService+Claims.swift (the remaining `"/api/` literals)
- After: Step 1.7
- Tests: ClaimsTypedOperationsRestTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: the file contains no `"/api/` literal, each converted function returns the generated type with no re-encoding to `Data`, and `ClaimsTypedOperationsRestTests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.13 — the allowlist drops its stale and already-documented entries, and a stale entry fails (#8897)
- Behaviours: `contract.docs-allowlist-has-no-stale-entries`
- Files: `docs/contributor_manual/api-reference/path_allowlist.json` (remove only), `fichero-server/tests/contracts/test_docs_coverage.py`
- After: Step 1.11
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: the 31 entries naming paths no longer in the contract and the 46 for paths already documented are gone, `test_an_allowlist_entry_for_a_gone_path_fails` and `test_an_allowlist_entry_for_a_documented_path_fails` pass, and `test_docs_coverage` is green
- Size: S

#### Step 1.14 — the bibliography service calls generated operations (#8898)
- Behaviours: `contract.bibliography-service-uses-typed-operations`
- Files: fichero/fichero/Services/EntityService+Bibliography.swift
- Tests: BibliographyTypedOperationsTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: the file contains no `"/api/` literal (15 today), each converted function returns the generated type with no re-encoding to `Data`, and `BibliographyTypedOperationsTests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.15 — the entity-curation and enrichment services call generated operations (#8899)
- Behaviours: `contract.curation-enrichment-use-typed-operations`
- Files: fichero/fichero/Services/EntityService+EntityCuration.swift, fichero/fichero/Services/EntityService+Enrichment.swift
- Tests: CurationEnrichmentTypedOperationsTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: neither file contains a `"/api/` literal (3 and 2 today), each converted function returns the generated type with no re-encoding to `Data`, and `CurationEnrichmentTypedOperationsTests` pass with one round-trip test per converted write route
- Size: S

#### Step 1.16 — the lane preflight reports whether the venv can run the OpenAPI sync (#8900)
- Behaviours: `lane.preflight.venv`
- Files: `lane_preflight.py (in fichero-builder/fichero_builder)`
- After: Step 1.5
- Tests: test_lane_preflight.py (in fichero-builder/tests)
- Done when: `test_a_venv_that_cannot_run_the_sync_is_reported` passes; it calls `fichero-server/scripts/dev_venv_preflight.py`, it does not write a second venv check
- Size: S

### Wave 2

#### Step 2.1 — the preflight reports the Swift test path and stale test hosts (#8865)
- Behaviours: `lane.preflight.swift-path-and-stale-hosts`
- Files: `lane_preflight.py (in fichero-builder/fichero_builder)`
- After: Step 1.16
- Tests: test_lane_preflight.py (in fichero-builder/tests)
- Done when: `test_a_missing_swift_path_is_reported` and `test_stale_test_host_registrations_are_counted` pass
- Size: S

#### Step 2.2 — the knowledge-graph service calls generated operations, second third (#8866)
- Behaviours: `contract.kg-service-uses-typed-operations-rest`
- Files: fichero/fichero/Services/EntityService+KnowledgeGraph.swift (the next 15 `"/api/` literals by line)
- After: Step 1.8
- Tests: KnowledgeGraphTypedOperationsBTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: those 15 literals are gone, each converted function returns the generated type with no re-encoding to `Data`, and `KnowledgeGraphTypedOperationsBTests` pass with one round-trip test per converted write route
- Size: S

#### Step 2.3 — the first 36 `/api/kg/*` paths are in the API reference (#8867)
- Behaviours: `contract.api-reference-covers-kg`
- Files: `docs/contributor_manual/api-reference/kg.md` (new), `docs/contributor_manual/api-reference/path_allowlist.json` (remove only)
- After: Step 2.7
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: the first 36 still-allowlisted `/api/kg/*` paths (sorted) are on `kg.md` with method and purpose, out of `path_allowlist.json`, `test_docs_coverage` passes and the allowlist count has fallen by 36
- Size: M

#### Step 2.4 — the other `/api/kg/*` paths are in the API reference (#8868)
- Behaviours: `contract.api-reference-covers-kg-rest`
- Files: `docs/contributor_manual/api-reference/kg-more.md` (new), `docs/contributor_manual/api-reference/path_allowlist.json` (remove only)
- After: Step 2.3
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: no `/api/kg/` path is in `path_allowlist.json` and `test_docs_coverage` passes
- Size: M

#### Step 2.5 — the `storage/debug` route is removed (#8901)
- Behaviours: `contract.storage-debug-route-removed`
- Files: `fichero-server/src/fichero_server/api/routes/system/storage.py` (`GET /debug/{doc_id}`, line 536), `scripts/check_endpoint_coverage_matrix_known_gaps.json` (its entry; a manager-pinned file, so the manager lands this step), the OpenAPI regen
- After: Step 1.2
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Done when: `GET /api/storage/debug/{doc_id}` is gone from the code and the contract, its ledger entry is gone with it, and the matrix guard passes
- Size: S

#### Step 2.6 — the workflow-execution stream is merged into the activity stream (#8902)
- Behaviours: `contract.workflow-stream-merged-into-activity`
- Files: `fichero-server/src/fichero_server/api/routes/workflow_execution/core.py` (`GET /stream/{thread_id}`, line 229), `scripts/check_endpoint_coverage_matrix_known_gaps.json` (its entry; manager-pinned), the OpenAPI regen
- After: Step 1.2
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Done when: its events are served by `GET /api/activity/stream`, `GET /api/workflow-execution/stream/{thread_id}` is gone from the code and the contract with its ledger entry, and the matrix guard passes
- Size: S

#### Step 2.7 — "documented" means an exact path and its method on a heading or table row (#8903)
- Behaviours: `contract.api-reference-documented-means-exact`
- Files: `fichero-server/tests/contracts/test_docs_coverage.py`, `docs/contributor_manual/api-reference/index.md`
- After: Step 1.3
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: `test_a_path_inside_a_longer_path_is_not_documented` and `test_a_bare_path_list_is_not_documentation` pass, the 24 paths that counted only as a substring of a longer path each have their own row, and `test_docs_coverage` is green
- Size: M

#### Step 2.8 — `ToolInfo` becomes the generated tool type and `convertToToolInfo` goes (#8904)
- Behaviours: `contract.no-hand-maintained-mirror-models`
- Files: `fichero/fichero-core/Sources/FicheroCore/Actions/Tools/ToolInfo.swift`, fichero/fichero/Services/WorkflowService.swift (`convertToToolInfo`)
- After: Step 1.6
- Tests: WorkflowToolTypesTests.swift (in fichero/Tests/Unit/general/Models)
- Done when: `ToolInfo` is a typealias of the generated type (Decision 9 holds), `convertToToolInfo` is gone, the app builds with no call-site edit, and `WorkflowToolTypesTests` and `ToolInfoParityTests` pass
- Size: S

### Wave 3

#### Step 3.1 — the preflight reports stale spec tags as a note (#8869)
- Behaviours: `lane.preflight.stale-spec-tags`
- Files: `lane_preflight.py (in fichero-builder/fichero_builder)`
- After: Step 2.1
- Tests: test_lane_preflight.py (in fichero-builder/tests)
- Done when: `test_a_stale_tag_is_a_note_not_a_blocker` and `test_no_network_is_said_not_passed` pass; it calls `spec_pipeline check`, it does not reimplement it
- Size: S

#### Step 3.2 — a guard refuses any `"/api/` literal in hand-written Swift, baseline zero (#4526)
- Behaviours: `contract.no-interpolated-api-paths`
- Files: `check_no_raw_api_paths.py (in scripts)` (new), `harness.toml` (the guard entry), fichero/fichero/Services/EntityService.swift (delete `endpointData` if no caller is left)
- After: Step 1.7, Step 1.8, Step 1.9, Step 1.12, Step 1.14, Step 1.15, Step 2.2, Step 3.5
- Tests: test_check_no_raw_api_paths.py (in fichero-server/tests/unit/scripts) (new)
- Done when: `test_a_raw_api_call_fails`, `test_a_multi_line_call_fails`, `test_a_helper_wrapped_call_fails` and `test_the_tree_has_none` pass, the guard matches any `"/api/` literal outside generated code (one named exemption: the `ImageEditingService` preview URL, which is an image URL, not a JSON call) and has a `--self-test` that plants the multi-line and the helper-wrapped call
- Size: S

#### Step 3.3 — the `/api/documents/*` paths are in the API reference (#8870)
- Behaviours: `contract.api-reference-covers-documents`
- Files: `docs/contributor_manual/api-reference/documents.md` (new), `docs/contributor_manual/api-reference/path_allowlist.json` (remove only)
- After: Step 2.4
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: no `/api/documents/` path is in `path_allowlist.json` and `test_docs_coverage` passes
- Size: M

#### Step 3.4 — the `/api/research/*` paths are in the API reference (#8871)
- Behaviours: `contract.api-reference-covers-research`
- Files: `docs/contributor_manual/api-reference/research.md` (new), `docs/contributor_manual/api-reference/path_allowlist.json` (remove only)
- After: Step 3.3
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: no `/api/research/` path is in `path_allowlist.json` and `test_docs_coverage` passes
- Size: M

#### Step 3.5 — the knowledge-graph service calls generated operations, last third (#8905)
- Behaviours: `contract.kg-service-uses-typed-operations-last`
- Files: fichero/fichero/Services/EntityService+KnowledgeGraph.swift (the rest)
- After: Step 2.2
- Tests: KnowledgeGraphTypedOperationsCTests.swift (in fichero/Tests/Unit/general/Transport) (new)
- Done when: the file contains no `"/api/` literal, each converted function returns the generated type with no re-encoding to `Data`, and `KnowledgeGraphTypedOperationsCTests` pass with one round-trip test per converted write route
- Size: S

#### Step 3.6 — the `ToolInfo` callers in Workflow/Nodes use the generated type (#8906)
- Behaviours: `contract.toolinfo-callers-use-generated-type`
- Files: `fichero/fichero/Views/Workflow/Nodes` (with `NodeConfigs`)
- After: Step 2.8
- Tests: WorkflowToolTypeCallersTests.swift (in fichero/Tests/Unit/general/Views/Workflow) (new)
- Done when: no file in these folders names `ToolInfo` and `WorkflowToolTypeCallersTests` pass
- Size: S

#### Step 3.7 — the `ToolInfo` callers in Workflow/Library and Workflow/Inspector use the generated type (#8907)
- Behaviours: `contract.toolinfo-callers-use-generated-type`
- Files: `fichero/fichero/Views/Workflow/Library`, `fichero/fichero/Views/Workflow/Inspector`
- After: Step 2.8
- Tests: WorkflowToolLibraryCallersTests.swift (in fichero/Tests/Unit/general/Views/Workflow) (new)
- Done when: no file in these folders names `ToolInfo` and `WorkflowToolLibraryCallersTests` pass
- Size: S

#### Step 3.8 — the `ToolInfo` callers in Workflow/Canvas, Shell, Settings/MCP and Library use the generated type (#8908)
- Behaviours: `contract.toolinfo-callers-use-generated-type`
- Files: `fichero/fichero/Views/Workflow` (Canvas and the folder's own files), `fichero/fichero/Views/Shell`, `fichero/fichero/Views/Settings/MCP`, `fichero/fichero/Views/Library`
- After: Step 2.8
- Tests: ToolTypeShellCallersTests.swift (in fichero/Tests/Unit/general/Views/Shell) (new)
- Done when: no file in these folders names `ToolInfo` and `ToolTypeShellCallersTests` pass
- Size: S

#### Step 3.9 — the `ToolInfo` callers in RecipesWindow, Models and Services use the generated type, and `ToolInfo` goes (#8909)
- Behaviours: `contract.no-hand-maintained-mirror-models`
- Files: `fichero/fichero/Views/RecipesWindow`, `fichero/fichero/Models`, `fichero/fichero/Services`
- After: Step 2.8
- Tests: WorkflowToolTypesTests.swift (in fichero/Tests/Unit/general/Models)
- Done when: no file in the app names `ToolInfo`, its typealias is deleted, and `WorkflowToolTypesTests` pass
- Size: S

### Wave 4

#### Step 4.1 — the lane preflight runs before a step starts (#7687)
- Behaviours: `lane.preflight-deterministic`
- Files: `fichero-builder/fichero_builder/start_tool.py` (the worker start path; `build.py` builds the DMG and is not it), `lane_preflight.py (in fichero-builder/fichero_builder)`
- After: Step 3.1
- Tests: test_lane_preflight.py (in fichero-builder/tests)
- Done when: `test_a_step_start_prints_the_preflight_and_never_repairs` passes and `lane.preflight-deterministic` can be tagged [OK]
- Size: S

#### Step 4.2 — the API reference is generated from the contract's operation summaries (#5095)
- Behaviours: `contract.api-reference-generated`
- Files: `generate_api_reference.py (in scripts)` (new), `docs/contributor_manual/api-reference/generated.md` (new, generated, never hand-edited), `fichero-server/tests/contracts/test_docs_coverage.py`
- After: Step 3.4
- Tests: test_generate_api_reference.py (in fichero-server/tests/unit/scripts) (new)
- Done when: every operation in the contract has a non-empty summary or description (a guard fails the build when one has none), `generated.md` holds one row per remaining allowlisted operation, and regenerating gives byte-identical output
- Size: M

#### Step 4.3 — the allowlist is empty (#8910)
- Behaviours: `contract.every-route-in-the-api-reference`
- Files: `docs/contributor_manual/api-reference/path_allowlist.json` (remove only)
- After: Step 4.2
- Tests: fichero-server/tests/contracts/test_docs_coverage.py
- Done when: `path_allowlist.json` holds no path and `test_docs_coverage` passes
- Size: S

## Future (ideas, not scheduled)
