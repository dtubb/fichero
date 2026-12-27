# Engine Transport: HTTPS / UDS / in-memory — Design Spec (#4486)

> Milestone: transport-http-uds
> Manual: docs/contributor_manual/guide/16-the-embedded-engine.md

> Design-led (Testing Constitution). **Status: APPROVED — 2026-09-09.** Rewritten into
> template format from the UDS harness note of 2026-08-04 (#4437; a working note, since deleted) and the code contract
> in Services/EngineConfig+Launch.swift. Tags: [OK] built · [PARTIAL] built/unproven · [GAP] not built.

## Intent (the design)

The app dials its local engine over exactly one of three transports, chosen once at client
construction, and every transport delivers the SAME result for the same request — reads, writes,
and change-stream events. A developer or a test can redirect the local transport by env var
without code changes; a hermetic UI test's explicit transport wins even over a saved remote host.
The contract lives in `EngineConfig.transportMode` / `localDebugTransportOverride`
(`fichero/fichero/Services/EngineConfig+Launch.swift`) and the engine side in
`fichero-server/src/fichero_server/api/uds_transport.py`.

## The three transports (verified in code)

| Transport | Selector | Trust | Use |
|-----------|----------|-------|-----|
| `.https` (default) | none — URLSession, cert-pinned where configured | TLS / token | normal launch, remote host |
| `.uds(path:)` | `FICHERO_FORCE_UDS_PATH=/path` or `FICHERO_FORCE_UDS=1` (app-computed socket) | owner-trusted, no TLS | Dev Local, the UI-test harness |

**Cross-reference, not restated here**: WHICH transport a client dials is this spec's own
territory (the table above). WHETHER the engine's own at-rest listen socket should default to
UDS (removing the `portConflict` failure class entirely at the source, TCP+TLS brought up only
when a sharing toggle is on) is a startup-lifecycle decision, not a client-dial decision — owned
by this spec's `transport.lan-listener-only-when-checked` (#4037; `harness/engine-startup-lifecycle.md` no longer restates it). Today `.https`
is this spec's own documented default (table above), so the two specs currently agree; if that
default ever changes, it changes there, not here.

Rules: a configured remote host keeps `.https` EXCEPT
under `--uitesting`, where the test's explicit transport owns the launch (so a developer's saved
remote host can't redirect a hermetic test).

## Behaviors

- `transport.default-https` [OK] — no override → `.https`, cert-pinned where configured.
  Pinned: `EngineTransportModeTests.noOverrideReturnsNil`.
- `transport.uds-path` [OK] — `FICHERO_FORCE_UDS_PATH` → `.uds(path:)`; owner-trusted, no token.
  Pinned: `EngineTransportModeTests.forceUDSPathDialsUDSLocally`.
- `transport.uds-computed` [OK] — `FICHERO_FORCE_UDS=1` → app-computed container socket.
  Pinned: `EngineTransportModeTests.forceUDSFlagUsesComputedPath`.
- `transport.uitest-owns` [OK] — `--uitesting` transport beats a saved remote host.
  Pinned: `EngineTransportModeTests.uiTestUDSOverrideWinsOverRemoteHost`.
- `transport.same-result` [OK] (#4789, → #2383) — engine gives identical read/write results across transports.
  Verified 2026-09-09: the gated suite's **equivalence sweep only parametrizes `uds_engine` +
  `https_engine`** (`test_transport_round_trips.py:179-200`); **in-memory is NOT in the sweep**. So
  the cross-transport invariant is proven for UDS+HTTPS but NOT extended to in-memory. → #2383:
  a THIRD gap in the same family — `WKWebView` (the KG web panes) does not participate in
  Fichero's pinned remote transport at all, so remote KG panes are disabled fail-closed rather
  than routed through the same pinned transport every other surface uses.
  Was: true from 2026-09-09 until 2026-12-01. The text above is kept word for word because a
  behaviour's text changes only with a `Spec-change:` ruling (`scripts/check_spec_acceptance.py`); it
  no longer describes the sweep, and the lines below do.
  Built 2026-12-01: the gated suite's equivalence sweep covers UDS, HTTPS and the in-process ASGI app:
  the action registry is the same over all three. Pinned: `fichero-server/tests/integration/test_transport_round_trips.py::test_registry_is_identical_across_uds_https_and_in_memory`
  (ASGI level; the Swift in-memory transport was deleted in #7309). Still open (#2383): remote KG panes.
  Not built: #2383.
  Re-checked 2026-12-27: `test_transport_round_trips.py` passes (9 tests, in-process ASGI included). Remote KG panes are their own behaviour, `transport.remote-kg-pane-through-pinned-transport`.
- `transport.event-delivery` [PARTIAL] — a `claim.updated` change-stream event reaches the **Swift**
  client over each transport; the engine round-trip proves the engine, not the Swift client's
  stream. **Corrected citation (2026-09-18): the tracking issue is #4511** ("no Swift test executes
  here: the FicheroTests host dials a live engine at launch"), replacing a previous mis-citation to
  an unrelated, already-closed ClaimStore-write-path survey (caught by `spec_pipeline.py`'s rule
  b). #4511 is still OPEN, so this remains blocked until it lands.
  Re-checked 2026-12-27: built in part. `ClaimChangeDeliveryTests` (`fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift`) drives a decoded `claim.updated` through `LibraryChangeStream` to a registered `ClaimStore` and moves its token, and `LibraryChangeStreamTransportTests` covers framing, but both use a stub `ChangeStreamTransport`. Not built: the same event over the real UDS and HTTPS client transports (Step 1.2). Test (to write): ChangeStreamOverEachTransportTests.swift.

- `transport.listen-port-is-chosen-in-dev-and-test-only` — **[PARTIAL]** (#5895, 2026-10-20; rule inverted to fail closed, item 237) the engine's TCP listener, its start-up check that the port is free, its log lines, the Bonjour advert, the Tailscale forward and the remote-backend status all take ONE port from `security/bind_host.listen_port()`: 8765, the shipped port, unless `FICHERO_TCP_PORT` names another AND the environment says dev or test explicitly (`FICHERO_ENV` is `development` or `test`). A Release app, which sets nothing, keeps 8765 whatever else is in its environment: the rule fails closed, and no Swift change is owed. A value that is not a port number refuses to start, in words. So a second engine for the pairs check can run beside the owner's app. The app still pins 8765 for its own engine: a dev engine on another port is dialled by the CLI and a second Mac, not by Dev Local. *Test:* `fichero-server/tests/unit/transport/test_listen_port_5895.py`. Owed: a real run of two engines side by side (M4).
- `transport.lan-listener-only-when-checked` — **[GAP]** (→ #5736) the app dials its own engine over the Unix socket always. A network listener exists only while Sharing is on AND "This network" is checked: bound to the host's `.local` address, never `0.0.0.0`, TLS and a pairing token required. A `.ts.net` host is dialled over HTTPS with the system certificate (Tailscale terminates TLS); a `.local` host keeps its SPKI pin. Detail in `source/sharing-two-macs.md` §12 (`sharing.share-on-choice`, `sharing.tailscale-serve`). Test: (not yet written: test_share_on_listeners_to_spec.py).

### Acceptance (end to end)

Audit 2026-12-03: this section and the Build order below put the behaviours above into the builder's format; no
behaviour's text changed.

1. The gated round-trip suite passes over UDS, HTTPS and the in-process app, and a `claim.updated` event reaches the
   Swift client over each transport the build includes.
2. Two engines run side by side on one Mac in a dev build, each on its own port, and the CLI dials each with its own
   key on the first request.
3. A paired remote host's KG pane shows its graph with no remote URL loaded into WebKit.
4. An iPhone captures offline, is killed, relaunches, and the capture reaches the host once.

## Build order

Waves: Step N.x is wave N; no step depends on a later wave. Wave 1 is the Mac's transports (steps 1.1, 1.4 and 1.7
are built and closed; 1.2, 1.3, 1.5 and 1.6 are open and touch different files, so they run in parallel). Wave 2 is a
remote host's panes. Wave 3 is iPhone and iPad.

### Wave 1 — The Mac's transports agree

#### Step 1.1 — the in-process transport is in the equivalence sweep, or retired with the compile flag (#4790)
- Behaviours: `transport.same-result`
- Files: `fichero-server/tests/integration/test_transport_round_trips.py`
- Done when: test_registry_is_identical_across_uds_https_and_in_memory (built; closed with evidence)
- Tests: fichero-server/tests/integration/test_transport_round_trips.py
- Size: S

#### Step 1.2 — a change-stream event reaches the Swift client over each transport
- Behaviours: `transport.event-delivery`
- Files: ChangeStreamOverEachTransportTests.swift
- Done when: a `claim.updated` event served over a Unix socket and over pinned HTTPS reaches a registered `ClaimStore` and moves its token (ChangeStreamOverEachTransportTests)
- Tests: fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift
- Size: M

#### Step 1.3 — two engines run side by side on their own ports (#5895)
- Behaviours: `transport.listen-port-is-chosen-in-dev-and-test-only`
- Files: test_two_engines_side_by_side.py
- Done when: two dev engines on two ports each answer `/api/health` at once (test_two_engines_side_by_side); test_listen_port_5895 still passes
- Tests: fichero-server/tests/unit/transport/test_listen_port_5895.py
- Size: S

#### Step 1.4 — the CLI picks the dialled engine's key before the first request (#5419)
- Behaviours: `transport.cli-key-file-belongs-to-the-engine-it-dials`
- Files: `fichero-cli/tests/test_cli_key_follows_engine_5419.py`
- Done when: test_the_first_request_carries_the_dialed_engines_key (built; closed)
- Tests: fichero-cli/tests/test_cli_key_follows_engine_5419.py
- Size: S

#### Step 1.5 — the orphan sweep reports a sandbox denial as a denial (#4570)
- Behaviours: `transport.port-sweep-reports-denial`
- Files: `fichero/fichero/Services/EmbeddedBackendService+Ports.swift`, `fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`
- Done when: a process table the sandbox denies is reported as a denial, never as "found nothing" (EngineSocketConflictTests.deniedProcessTableIsReported)
- Tests: fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift
- Size: S

#### Step 1.6 — a network listener only while Sharing is on (#5736, #4037)
- Behaviours: `transport.lan-listener-only-when-checked`
- Files: `fichero-server/tests/unit/transport/test_share_on_listeners_to_spec.py`
- Done when: with Sharing off the engine binds the Unix socket only; with Sharing on it binds the host's `.local` address, never `0.0.0.0` (test_share_on_listeners_to_spec); the owner's answer on retiring the line for `sharing.listener` is in
- Tests: to write: test_share_on_listeners_to_spec.py (see For the owner: the line may be retired for `sharing.listener`)
- Size: S

#### Step 1.7 — the CLI dials over the Unix socket or pinned HTTPS, never unverified HTTP (#4083)
- Behaviours: `connection.cli-transport-fails-closed`
- Files: `fichero-cli/tests/test_cli_refuses_plain_http_7681.py`
- Done when: test_cli_refuses_plain_http_7681 passes (built; closed)
- Tests: fichero-cli/tests/test_cli_refuses_plain_http_7681.py
- Size: S

The behaviour line is in `compute/targets-and-connection.md`, which has no build order; the step is here because this
spec owns how a client dials the engine.

### Wave 2 — A remote host's panes

#### Step 2.1 — a remote KG pane is fetched through the pinned app transport (#2383)
- Behaviours: `transport.remote-kg-pane-through-pinned-transport`
- Files: RemoteKGPaneLoaderTests.swift
- Done when: the pane's loader, given a remote host, uses the pinned client and no remote URL reaches WebKit (RemoteKGPaneLoaderTests); the paired-iPad smoke gate is run
- Tests: to write: the pane's loader uses the pinned client and never a remote URL
- Size: M

### Wave 3 — iPhone and iPad (tier 7 work in this milestone)

#### Step 3.1 — iPhone and iPad are thin remote clients (#3278)
- Behaviours: `transport.ios-is-a-thin-remote-client`
- Files: `fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift`
- Done when: EngineTransportModeTests.iosCompanionIsHTTPS and test_check_ios_remote_client_target pass (built; closed)
- Tests: fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift
- Size: M

#### Step 3.2 — one capability probe answers what a platform cannot do (#3279)
- Behaviours: `transport.platform-capability-probe`
- Files: capabilities.py, test_capabilities_route.py
- Done when: an authenticated `GET /api/capabilities` returns the `supports_*` fields and an unauthenticated call is refused (test_capabilities_route)
- After: Step 3.1
- Tests: to write: an authenticated capabilities route and a typed refusal
- Depends on: 3.1
- Size: M

#### Step 3.3 — the iOS capture outbox never drops a capture (#3281)
- Behaviours: `transport.ios-outbox-never-drops`
- Files: `fichero/fichero/Models/MobileCaptureQueue.swift`, MobileCaptureOutboxSurvivesTerminationTests.swift
- Done when: the outbox posts its bytes to `import-batch` under the item's file name, and a capture in flight survives termination and reaches the host once (MobileCaptureOutboxSurvivesTerminationTests)
- After: Step 3.1
- Tests: to write: a capture survives termination and is deduplicated by content hash
- Depends on: 3.1
- Size: M

#### Step 3.4 — iOS import copies, never links (#3282)
- Behaviours: `transport.ios-import-is-copy-only`
- Files: test_link_of_remote_path_refused.py
- Done when: LINK of a path not on the engine's filesystem is refused with a typed error (test_link_of_remote_path_refused)
- After: Step 3.2
- Tests: to write: LINK of a path not on the engine's filesystem is refused, typed
- Depends on: 3.2
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | `localDebugTransportOverride` precedence table | `fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift` (corrected 2026-09-18 — the file was renamed since this row was written) |
| Backend (pytest) | y | same read/write result across UDS/HTTPS/in-memory | `fichero-server/tests/integration/test_transport_round_trips.py` (exists, 7 passed) |
| Swift event-delivery | y | change-stream event arrives at the Swift client per transport | fichero/Tests/Unit/**/…StreamTests.swift (#4511) |

Hard-gate: `transport.same-result` (the cross-transport invariant) + `transport.uitest-owns`
(the harness depends on it).

## Housekeeping (from the agent-work source)

- The superseded standalone `transport-tests/` duplicate is **already removed** (after
  `f915441f7`), so there is no dead copy to delete — the gated
  `fichero-server/tests/integration/test_transport_round_trips.py` is the one that runs.

## Open questions

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Re-verify once, then write the test. `transport.event-delivery` (#4511): write the Swift change-stream test — is the MainActor
   default-isolation fix (landed for `FicheroTests`, MEMORY
   `test-target-needs-mainactor-default-isolation`) enough to unblock #4511, or does #4511 need
   its own re-verification first? (Tracked; not this pass.)

## Rulings

- **2026-10-04 (maintainer, #3278): Substrate C.** iPhone and iPad are thin remote clients plus a
  Swift-native local layer limited to a cache, the capture outbox and on-device Apple frameworks;
  that layer is never a second source of truth (`transport.ios-is-a-thin-remote-client`). A full
  Python engine on iPad is rejected. The slim embedded engine (#2865) stays parked as research
  (with #2579 and #3291 below).

## Future (ideas, not scheduled)
- (#4180) Device connect by PIN or QR on the same network and a shareable login link for others; builds on pairing design and multiuser accounts.
- (#2579) Spike: build missing iOS wheels (lancedb via mobile-forge) for an in-process engine; parked substrate-B research, not scheduled (see #3291).
- (#3291) Time-boxed unscheduled spike: in-process CPython (PEP 730) engine-slim on iOS with go/no-go gate; parked substrate-B.

## Triaged from the backlog (2026-10-04)
- `transport.ios-is-a-thin-remote-client` — **[OK]** (#3278) iPhone/iPad dials a remote engine over HTTPS only and never embeds the Python engine; any local layer is cache, outbox and on-device Apple frameworks, never a second source of truth. (Substrate C, ruled 2026-10-04; a full Python engine on iPad is rejected.) Re-checked 2026-12-27: `EngineTransportModeTests.iosCompanionIsHTTPS` and `fichero-server/tests/unit/scripts/test_check_ios_remote_client_target.py` (passes) pin it.
- `transport.platform-capability-probe` — **[GAP]** (#3279) one engine capability probe (supports_external_bookmarks, supports_apple_vision_pyobjc, supports_python_mlx_runtime, supports_vector_store) lets mobile clients discover unsupported features by a typed error, not a 500. Not built: needs a decision on the probe route and its fields; no `supports_*` capability exists in the engine.
- `transport.ios-outbox-never-drops` — **[PARTIAL]** (#3281, #7685) each iOS capture carries its target library and host, retries until acked with engine-side content-hash dedupe, survives termination, and surfaces failure with a retry affordance. Built 2026-12-15: the engine half of the dedupe. An upload (`POST /api/documents/import-batch`, the `import.upload_file` action) that arrives again with the same name, the same content hash and the same parent is the live document it already made: no second document, and nothing of its own for Undo to delete; other bytes, another name, another folder or a document in the Trash make a new one (`fichero-server/tests/unit/importers/test_upload_resent_is_one_document_7685.py`). Built earlier: each item carries its target library and host, a retry count and an explicit-retry flag, and the queue is persisted (`fichero/fichero/Models/MobileCaptureQueue.swift`). Not built: the outbox does not send its bytes to that route. Since the one-file upload was deleted (#5220, 2026-12-07) `MobileCaptureBackendUploadClient.upload` goes through `ImportService.importFiles`, which posts the file's path on the phone to `POST /api/ingest/file`, a path a remote engine cannot read; the uploader has to post the bytes to `import-batch` under the item's own file name for the dedupe to apply. Also not built: a Swift test that a capture in flight survives termination and reaches the host once.
- `transport.ios-import-is-copy-only` — **[GAP]** (#3282) iOS ingest offers upload/copy only, never LINK; the engine rejects LINK from a mobile client with a typed error. Not built: needs a mobile-client identity the engine can trust; `X-Fichero-Client` is attribution only, never authz (api/auth.py).
- `transport.cli-key-file-belongs-to-the-engine-it-dials` — **[PARTIAL]** (#5419) the CLI never keeps sending a key the engine it dials refused: on 401 it moves to the other key file (plain path / app container), so two engines on one Mac no longer lock each other out. Pinned: `fichero-cli/tests/test_cli_key_follows_engine_5419.py` (passes 2026-12-27). Still open: choosing the file by engine (port/state root) up front, so the first request is right. Built 2026-12-01: the part named as still open: with two key files the CLI asks the dialed engine which key is its own before the first request (`GET /api/health?nonce=` answers HMAC(the engine's key, nonce) with no credential) and sends only the key that makes the same proof; one key file asks nothing; no proof, or one neither key makes, leaves the 401 fallback above (`fichero-cli/tests/test_cli_key_follows_engine_5419.py`: `test_the_first_request_carries_the_dialed_engines_key`, `test_one_key_file_asks_for_no_proof`). The tag stays PARTIAL until a ruling lets the line's own text change.
- `transport.starting-is-not-unreachable` — **[OK]** (#4560) on a normal launch the content pane shows a distinct STARTING state until the first readiness attempt has failed its grace window; "Can't Reach the Server" is shown only for a connection that existed and dropped. Built 2026-12-01, found already on integration: while the engine phase is `.starting` the pane shows the starting words and never reaches the outage branch (`LibraryView.libraryFailureOrRows`); the outage pane needs a failure phase or a load that failed as unreachable. Pinned: `LibraryLoadingIsNotAnOutageUITests.testHealthyLaunchNeverClaimsTheEngineIsUnreachable` (`fichero/Tests/UI/general/Library/LibraryLoadingIsNotAnOutageUITests.swift`, a real embedded launch polled from the first frame) and `ConnectionPresentationTests.startingNarratesNothing` (`fichero/Tests/Unit/general/Views/Components/ConnectionPresentationTests.swift`).
- `transport.foreign-engine-stops-respawn` — **[OK]** (#4561) after the first `identityMismatch` the spawn supervisor stops respawning, surfaces "Another copy of Fichero Server is already running (PID n). Quit it and try again.", and retries only on a user action or when the socket is observed free. Built 2026-12-01: at launch the socket pre-flight raises the conflict choice before any spawn (`EmbeddedBackendService.resolveLiveSocket`) and the heartbeat leaves a conflict alone; mid-session, the supervised auto-restart loop returns after the first attempt that ends in a conflict or an `identityMismatch` (`EngineLifecycleController.foreignEngineEndsAutoRestart`), so the next attempt is the person's. Pinned: `BackendDropAutoRestartTests.foreignEngineEndsAutoRestart` (`fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift`), `EngineSocketConflictTests.preflightRefusesToSpawn` and `.heartbeatLeavesAConflictAlone` (`fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`). The loop itself is not run under test: the decision it reads is.
- `transport.port-sweep-reports-denial` — **[GAP]** (#4570) `resolvePortConflict`'s orphan sweep (pgrep/ps/lsof/kill) reports a sandbox denial instead of reading it as "found nothing". Decided 2026-12-27 (see Decisions): manage only our own child everywhere and report a denial. Test (to write): `fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`, a denied process table is reported, not read as empty.
- `transport.remote-kg-pane-through-pinned-transport` — **[PARTIAL]** (#2383) a paired remote host's KG pane works: Swift fetches the server-rendered HTML/data through the pinned app transport and hands LOCAL HTML to WebKit; WebKit never loads an authenticated remote URL or runs a token-bearing fetch, and the UI shows no token/SPKI internals. The current fail-closed remote block stays until this lands. Re-checked 2026-12-27: built. The pane's availability gate is retired and every load goes through `EngineWebViewSchemeHandler` to `FicheroClient.requestData`, which pins (`DocumentKGWebPane+Route.swift`); `DocumentKGPaneRouteTests.testAvailabilityGateIsRetiredAndPinningLivesInTheClient` and `.testGlobalKGRequestUsesEngineSchemeAndDelegatesAuth` read that source. Not built: a test that runs the loader against a remote host and shows no remote URL reaches WebKit, and the manual smoke gate on a paired iPad (Step 2.1). Test (to write): RemoteKGPaneLoaderTests.swift.

## Decisions

- 2026-12-27 (groom): #3279 capability probe is an authenticated `/api/capabilities` (option b in For the owner); #3282 refuses LINK when the path is not on the engine's filesystem (option b); #4570 manages only our own child and reports a denial (option a); #3281 splits the read-cache design into its own issue. Engineering calls, recorded here.
- 2026-12-27 (groom): the issue chain `Depends on` between steps 1.1-1.7 was an artefact of filing order; the wave-1 steps touch different files and run in parallel.

## For the owner

- #3279: the capability probe needs a route and field names. Options: (a) fields on `/api/health`, which is unauthenticated, so any caller learns the platform; (b) a new authenticated `/api/capabilities`. Pick (b): a typed, versioned surface and nothing new leaks before auth.
- #3282: the engine cannot trust `X-Fichero-Client` (attribution only), so "reject LINK from a mobile client" has no identity to key on. Options: (a) bind the client kind to the pairing token at pairing time; (b) the engine refuses LINK whenever the path is not on its own filesystem, with no client identity. Pick (b) first, it needs no new trust, then (a) if mobile-only policy is wanted.
- #4570: runtime verification in a sandboxed Dev Embedded app is owed. Options: (a) manage only our own child everywhere (the MAS strategy); (b) keep the sweep and add an entitlement. Pick (a), and report a sandbox denial as a denial, never as "found nothing".
- #3281: iOS outbox hardening and the read-cache design are one issue with several behaviours. Options: split the cache design into its own issue, or keep it whole. Pick split.
- #4789: the 2026-09-09 paragraph of `transport.same-result` ("in-memory is NOT in the sweep", "a THIRD gap") is out of date since the sweep gained the in-process ASGI app, and the acceptance check refuses its removal without a ruling. Options: (a) rule the replacement, so a commit with a `Spec-change:` trailer swaps it for the 2026-12-01 wording; (b) keep it under the `Was:` note. Pick (a).
- The line `transport.lan-listener-only-when-checked` (2026-12-03 audit): its issue #5736 is closed, and the owner's ruling of
  2026-10-20 in `source/sharing-two-macs.md` removed the "This network" check (`sharing.share-on-choice`, superseded
  by `sharing.listener`). Options: (a) rule the line retired, with a `Spec-change:` trailer, and point at
  `sharing.listener`; (b) keep it and reword it to Sharing on alone. Pick (a): `sharing.listener` owns the listener.
- The line `transport.event-delivery` (2026-12-03 audit): it cited #4511, which closed on 2026-11-29 for the test host, not for
  this test; a new issue is filed for Step 1.2.
