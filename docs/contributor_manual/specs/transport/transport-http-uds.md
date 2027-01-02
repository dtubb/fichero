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
- `transport.same-result` [PARTIAL] (#4789, → #2383) — engine gives identical read/write results across transports.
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
  Built 2027-01-01 (#8883): a write is compared too. One note is created and read back over UDS, HTTPS and the in-process app with auth on (the in-process leg asserts a no-token 401 first). Pinned: `fichero-server/tests/integration/test_transport_round_trips.py::test_a_write_reads_back_the_same_over_each_transport`
  Built 2027-01-01 (#8884, `d3e3051392`): the in-process leg reloads `api.main` under the suite default (auth off) after it restores the caller's environment, so a preset `FICHERO_DISABLE_AUTH=0` no longer leaves auth on for later tests. Pinned: `fichero-server/tests/integration/test_transport_round_trips.py::test_in_memory_asgi_round_trip`
  (ASGI level; the Swift in-memory transport was deleted in #7309). Still open (#2383): remote KG panes.
  Not built: #2383.
  Re-checked 2026-12-27: `test_transport_round_trips.py` passes (9 tests). They compare reads only: health, the 401 and the token
  over UDS and HTTPS, and the action registry's names over all three; the in-process leg runs with `FICHERO_DISABLE_AUTH=1`. No write is
  compared across transports, so the tag is PARTIAL, not OK. Not built: one write read back with the same result over UDS, HTTPS and
  in-process (Step 1.8). The test still to be written is test_a_write_reads_back_the_same_over_each_transport, in that same file.
  Remote KG panes are their own behaviour, `transport.remote-kg-pane-through-pinned-transport`.
- `transport.same-registry` [PARTIAL] (#8957) Owner ruling 2026-12-30 (#8957): parity is checked on the engine side only and the app shows what the engine reports; no app-side test. — the engine's action registry is the same over UDS, HTTPS and the in-process ASGI app.
  Pinned: `fichero-server/tests/integration/test_transport_round_trips.py::test_registry_is_identical_across_uds_https_and_in_memory`.
  Built: engine-only by the owner ruling; `ed9fb73588` pins that the app holds no registry-parity check, so no Swift test is owed (#8957).
- `transport.event-delivery` [PARTIAL] — a `claim.updated` change-stream event reaches the **Swift**
  client over each transport; the engine round-trip proves the engine, not the Swift client's
  stream. **Corrected citation (2026-09-18): the tracking issue is #4511** ("no Swift test executes
  here: the FicheroTests host dials a live engine at launch"), replacing a previous mis-citation to
  an unrelated, already-closed ClaimStore-write-path survey (caught by `spec_pipeline.py`'s rule
  b). #4511 closed on 2026-11-29 (it was the test host, not this test); the step is #7676 (UDS) and #8884 (pinned HTTPS).
  Re-checked 2026-12-27: built in part. `ClaimChangeDeliveryTests` (`fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift`) drives a decoded `claim.updated` through `LibraryChangeStream` to a registered `ClaimStore` and moves its token, and `LibraryChangeStreamTransportTests` covers framing, but both use a stub `ChangeStreamTransport`. Not built: the same event over the real UDS and HTTPS client transports (Steps 1.2 and 1.9). The tests still to be written are ChangeStreamOverUnixSocketTests.swift and ChangeStreamOverPinnedHTTPSTests.swift, both in the Transport test folder, beside ClaimChangeDeliveryTests.

- `transport.event-delivery-over-pinned-https` [PARTIAL] (#8884) — the same `claim.updated` event reaches a registered `ClaimStore` through
  the Swift client over pinned HTTPS (the HTTPS leg of `transport.event-delivery`). Not built: Step 1.9; the tests that stand in for
  it use a stub `ChangeStreamTransport` (`fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift`).
  Built 2027-01-01 (#8884): a `claim.updated` frame served by an in-test TLS `NWListener` with a self-signed certificate reaches a `ClaimStore` and moves its token, dialled with that certificate's SPKI pin. Test: `fichero/Tests/Unit/general/Transport/ChangeStreamOverPinnedHTTPSTests.swift` (`ChangeStreamOverPinnedHTTPSTests`).

- `transport.listen-port-is-chosen-in-dev-and-test-only` — **[PARTIAL]** (#5895, 2026-10-20; rule inverted to fail closed, item 237) the engine's TCP listener, its start-up check that the port is free, its log lines, the Bonjour advert, the Tailscale forward and the remote-backend status all take ONE port from `security/bind_host.listen_port()`: 8765, the shipped port, unless `FICHERO_TCP_PORT` names another AND the environment says dev or test explicitly (`FICHERO_ENV` is `development` or `test`). A Release app, which sets nothing, keeps 8765 whatever else is in its environment: the rule fails closed, and no Swift change is owed. A value that is not a port number refuses to start, in words. So a second engine for the pairs check can run beside the owner's app. The app still pins 8765 for its own engine: a dev engine on another port is dialled by the CLI and a second Mac, not by Dev Local. *Test:* `fichero-server/tests/unit/transport/test_listen_port_5895.py`. Owed: a real run of two engines side by side, each with its own temporary data directory and socket (Step 1.3).
- `transport.lan-listener-only-when-checked` — **[OK]** **[SUPERSEDED]** by `sharing.listener` and `sharing.listener-is-lan-only-not-wildcard` (`source/sharing-two-macs.md`; owner ruling 2026-10-20, #5897: no separate "This network" switch; fichero-server/tests/unit/transport/test_share_on_listeners_to_spec.py (a new case in the existing file) pins the ruled rule) (→ #5736; built and pinned under the superseding lines) the app dials its own engine over the Unix socket always. A network listener exists only while Sharing is on AND "This network" is checked: bound to the host's `.local` address, never `0.0.0.0`, TLS and a pairing token required. A `.ts.net` host is dialled over HTTPS with the system certificate (Tailscale terminates TLS); a `.local` host keeps its SPKI pin. Detail in `source/sharing-two-macs.md` §12 (`sharing.share-on-choice`, `sharing.tailscale-serve`). Swift test (the superseding lines): fichero/Tests/Unit/general/Sharing/ShareOnChoiceTests.swift. Test: (still to extend: test_share_on_listeners_to_spec.py).

### Acceptance (end to end)

Audit 2026-12-03: this section and the Build order below put the behaviours above into the builder's format; no
behaviour's text changed.

1. The gated round-trip suite passes over UDS, HTTPS and the in-process app, and a `claim.updated` event reaches the
   Swift client over each transport the build includes, and a write reads back the same over each.
2. Two engines run side by side on one Mac in a dev build, each on its own port, and the CLI dials each with its own
   key on the first request.
3. A paired remote host's KG pane shows its graph with no remote URL loaded into WebKit.
4. An iPhone captures offline, is killed, relaunches, and the capture reaches the host once.

## Build order

Waves: Step N.x is wave N; no step depends on a later wave. Wave 1 is the Mac's transports and a remote host's KG pane
(steps 1.1, 1.4 and 1.7 are built and closed; 1.2, 1.3, 1.5, 1.8, 1.9 and 1.10 are open and touch different code files, so they
run in parallel; each lands its own edit to this spec file, so the builder lands them one after another). Wave 3 is iPhone and iPad
(wave 2 held the KG pane and is now Step 1.10).

### Wave 1 — The Mac's transports agree

#### Step 1.1 — the in-process transport is in the equivalence sweep, or retired with the compile flag (#4790)
- Behaviours: `transport.same-registry`
- Files: `fichero-server/tests/integration/test_transport_round_trips.py`
- Done when: test_registry_is_identical_across_uds_https_and_in_memory (built; closed with evidence)
- Tests: fichero-server/tests/integration/test_transport_round_trips.py
- Size: S

#### Step 1.2 — a change-stream event reaches the Swift client over a Unix socket (#7676)
- Behaviours: `transport.event-delivery`
- Files: `ChangeStreamOverUnixSocketTests.swift` (new, in `fichero/Tests/Unit/general/Transport/`)
- Done when: a `claim.updated` event served as server-sent events by an in-test `NWListener` on a temporary Unix socket reaches a registered `ClaimStore` through `FicheroClientChangeStreamTransport` and moves its token (ChangeStreamOverUnixSocketTests)
- Tests: fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift
- Size: S

#### Step 1.3 — two engines run side by side on their own ports (#5895)
- Behaviours: `transport.listen-port-is-chosen-in-dev-and-test-only`
- Files: `test_two_engines_side_by_side.py` (new, in `fichero-server/tests/integration/`)
- Done when: two engines started with `FICHERO_ENV=test`, each with its own temporary data directory and socket and neither on port 8765, answer `/api/health` at once (test_two_engines_side_by_side); test_listen_port_5895 still passes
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
- Done when: a process table the sandbox denies is reported as a denial, never as "found nothing" (EngineSocketConflictTests.deniedProcessTableIsReported); the sweep is not removed and EngineSocketConflictTests.preflightRefusesToSpawn still passes
- Tests: fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift
- Size: S

#### Step 1.7 — the CLI dials over the Unix socket or pinned HTTPS, never unverified HTTP (#4083)
- Behaviours: `connection.cli-transport-fails-closed`
- Files: `fichero-cli/tests/test_cli_refuses_plain_http_7681.py`
- Done when: test_cli_refuses_plain_http_7681 passes (built; closed)
- Tests: fichero-cli/tests/test_cli_refuses_plain_http_7681.py
- Size: S

The behaviour line is in `compute/targets-and-connection.md`, which has no build order; the step is here because this
spec owns how a client dials the engine.

#### Step 1.8 — a write reads back the same over UDS, HTTPS and in-process (#8883)
- Behaviours: `transport.same-result`
- Files: `fichero-server/tests/integration/test_transport_round_trips.py`
- Done when: one document is created over each transport and read back with the same result, with auth on for the in-process leg (test_a_write_reads_back_the_same_over_each_transport)
- Tests: to write: test_a_write_reads_back_the_same_over_each_transport
- Size: S

#### Step 1.9 — a change-stream event reaches the Swift client over pinned HTTPS (#8884)
- Behaviours: `transport.event-delivery-over-pinned-https`
- Files: `ChangeStreamOverPinnedHTTPSTests.swift` (new, in `fichero/Tests/Unit/general/Transport/`)
- Done when: a `claim.updated` event served by an in-test TLS `NWListener` with a test certificate, dialled with that certificate's SPKI pin (as `RemoteCertificatePinningTests` does), reaches a registered `ClaimStore` and moves its token (ChangeStreamOverPinnedHTTPSTests)
- Tests: fichero/Tests/Unit/general/Transport/ClaimChangeDeliveryTests.swift
- Size: M

#### Step 1.10 — a remote KG pane is fetched through the pinned app transport (#7682, #2383)
- Behaviours: `transport.remote-kg-pane-through-pinned-transport`
- Files: `RemoteKGPaneLoaderTests.swift` (new, in `fichero/Tests/Unit/general/Transport/`)
- Done when: the pane's loader, given a remote host, uses the pinned client (`EngineWebViewSchemeHandler` to `FicheroClient.requestData`) and no remote URL reaches WebKit (RemoteKGPaneLoaderTests)
- Tests: to write: the pane's loader uses the pinned client and never a remote URL
- Size: M

The paired-iPad smoke run of the KG pane is on the manager's release checklist, not a builder step.

### Wave 3 — iPhone and iPad (tier 7 work in this milestone)

#### Step 3.1 — iPhone and iPad are thin remote clients (#3278)
- Behaviours: `transport.ios-is-a-thin-remote-client`
- Files: `fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift`
- Done when: EngineTransportModeTests.iosCompanionIsHTTPS and test_check_ios_remote_client_target pass (built; closed)
- Tests: fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift
- Size: M

#### Step 3.2 — one capability probe answers what a platform cannot do (#3279)
- Behaviours: `transport.platform-capability-probe`
- Files: `capabilities.py` (new, in `fichero-server/src/fichero_server/api/routes/`), `fichero-server/src/fichero_server/api/main.py`, `test_capabilities_route.py` (new, in `fichero-server/tests/unit/api/`), `fichero-server/tests/contracts/openapi.json`, `fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json`, `CapabilitiesDecodeTests.swift` (new, in `fichero/Tests/Unit/general/Transport/`)
- Done when: an authenticated `GET /api/capabilities` returns the four `supports_*` fields (true on a macOS engine with the framework, false where it is missing) and an unauthenticated call is refused (test_capabilities_route); one unsupported call (Apple Vision on an engine without it) answers a typed error, not a 500, and the Swift client decodes both (CapabilitiesDecodeTests)
- After: Step 3.1
- Tests: to write: an authenticated capabilities route, a typed refusal and its Swift decode
- Depends on: 3.1
- Size: M

#### Step 3.3 — the iOS capture uploader posts its bytes under the item's file name (#3281)
- Behaviours: `transport.ios-outbox-never-drops`
- Files: `fichero/fichero/Models/MobileCaptureQueue.swift`, `fichero/fichero/Models/MobileCaptureQueue+Uploading.swift`, `MobileCaptureUploadBytesTests.swift` (new, in `fichero/Tests/Unit/general/Models/`)
- Done when: `MobileCaptureBackendUploadClient` posts the capture's bytes to `import-batch` under the item's stable file name, and the catalog update (name, metadata, notes) is applied only when the import made a new document, so a retry never overwrites a later edit on the host (MobileCaptureUploadBytesTests)
- After: Step 3.2
- Tests: to write: the uploader posts bytes under the item's file name; a second post leaves the catalog alone
- Depends on: 3.2
- Size: M

#### Step 3.5 — a capture cut off mid-upload reaches the host once (#8885)
- Behaviours: `transport.ios-outbox-never-drops`
- Files: `fichero/fichero/Models/MobileCaptureQueue+Persistence.swift`, `MobileCaptureOutboxSurvivesTerminationTests.swift` (new, in `fichero/Tests/Unit/general/Models/`)
- Done when: an item cut off mid-upload reloads and reaches the host once, and the spec states whether it retries by itself or waits for a tap (it reloads as `requiresExplicitRetry` today) (MobileCaptureOutboxSurvivesTerminationTests)
- After: Step 3.3
- Tests: to write: a capture survives termination and is deduplicated by content hash
- Depends on: 3.3
- Size: S

#### Step 3.4 — LINK of a path not on the engine's filesystem is a typed refusal (#3282)
- Behaviours: `transport.ios-import-is-copy-only`
- Files: `fichero-server/src/fichero_server/api/routes/ingest/core.py`, `test_link_of_remote_path_refused.py` (new, in `fichero-server/tests/unit/api/`)
- Done when: LINK of a path that does not exist on the engine's filesystem answers a typed error code, not only the 400 "File not found" text (test_link_of_remote_path_refused); the tag stays GAP, since a phone signed in as the owner can still LINK a path that exists on the host
- Tests: to write: LINK of a path not on the engine's filesystem is refused, typed
- Size: S

#### Step 3.6 — the iOS import path never sends link (#8886)
- Behaviours: `transport.ios-import-is-copy-only`
- Files: `IOSImportNeverLinksTests.swift` (new, in `fichero/Tests/Unit/general/Services/`)
- Done when: the import call made from the iOS target always carries mode copy, never link (IOSImportNeverLinksTests)
- Tests: to write: IOSImportNeverLinksTests
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | `localDebugTransportOverride` precedence table | `fichero/Tests/Unit/general/Transport/EngineTransportModeTests.swift` (corrected 2026-09-18 — the file was renamed since this row was written) |
| Backend (pytest) | y | same read/write result across UDS/HTTPS/in-memory | `fichero-server/tests/integration/test_transport_round_trips.py` (exists, 9 passed; reads only until Step 1.8) |
| Swift event-delivery | y | change-stream event arrives at the Swift client per transport | `ChangeStreamOverUnixSocketTests.swift` (new, in `fichero/Tests/Unit/general/Transport/`), `ChangeStreamOverPinnedHTTPSTests.swift` (#7676, #8884) |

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
- `transport.ios-outbox-never-drops` — **[PARTIAL]** (#3281, #7685) each iOS capture carries its target library and host, retries until acked with engine-side content-hash dedupe, survives termination, and surfaces failure with a retry affordance. Built 2026-12-15: the engine half of the dedupe. An upload (`POST /api/documents/import-batch`, the `import.upload_file` action) that arrives again with the same name, the same content hash and the same parent is the live document it already made: no second document, and nothing of its own for Undo to delete; other bytes, another name, another folder or a document in the Trash make a new one (`fichero-server/tests/unit/importers/test_upload_resent_is_one_document_7685.py`). Built earlier: each item carries its target library and host, a retry count and an explicit-retry flag, and the queue is persisted (`fichero/fichero/Models/MobileCaptureQueue.swift`). Not built: the outbox does not send its bytes to that route. Since the one-file upload was deleted (#5220, 2026-12-07) `MobileCaptureBackendUploadClient.upload` goes through `ImportService.importFiles`, which posts the file's path on the phone to `POST /api/ingest/file`, a path a remote engine cannot read; the uploader has to post the bytes to `import-batch` under the item's own file name for the dedupe to apply. Also not built: a Swift test that a capture in flight survives termination and reaches the host once (Step 3.5). A capture cut off mid-upload reloads as `requiresExplicitRetry`, so it needs a tap today.
- `transport.ios-import-is-copy-only` — **[GAP]** (#3282) iOS ingest offers upload/copy only, never LINK; the engine rejects LINK from a mobile client with a typed error. Not built: needs a mobile-client identity the engine can trust; `X-Fichero-Client` is attribution only, never authz (api/auth.py). The engine already answers 400 "File not found" for a path it lacks, and server-path ingest is owner-only; Step 3.4 types that refusal and Step 3.6 pins the app half. The tag stays GAP until the client kind is bound at pairing (For the owner).
- `transport.cli-key-file-belongs-to-the-engine-it-dials` — **[PARTIAL]** (#5419) the CLI never keeps sending a key the engine it dials refused: on 401 it moves to the other key file (plain path / app container), so two engines on one Mac no longer lock each other out. Pinned: `fichero-cli/tests/test_cli_key_follows_engine_5419.py` (passes 2026-12-27). Still open: choosing the file by engine (port/state root) up front, so the first request is right. Built 2026-12-01: the part named as still open: with two key files the CLI asks the dialed engine which key is its own before the first request (`GET /api/health?nonce=` answers HMAC(the engine's key, nonce) with no credential) and sends only the key that makes the same proof; one key file asks nothing; no proof, or one neither key makes, leaves the 401 fallback above (`fichero-cli/tests/test_cli_key_follows_engine_5419.py`: `test_the_first_request_carries_the_dialed_engines_key`, `test_one_key_file_asks_for_no_proof`). The tag stays PARTIAL until a ruling lets the line's own text change.
- `transport.starting-is-not-unreachable` — **[OK]** (#4560) on a normal launch the content pane shows a distinct STARTING state until the first readiness attempt has failed its grace window; "Can't Reach the Server" is shown only for a connection that existed and dropped. Built 2026-12-01, found already on integration: while the engine phase is `.starting` the pane shows the starting words and never reaches the outage branch (`LibraryView.libraryFailureOrRows`); the outage pane needs a failure phase or a load that failed as unreachable. Pinned: `LibraryLoadingIsNotAnOutageUITests.testHealthyLaunchNeverClaimsTheEngineIsUnreachable` (`fichero/Tests/UI/general/Library/LibraryLoadingIsNotAnOutageUITests.swift`, a real embedded launch polled from the first frame) and `ConnectionPresentationTests.startingNarratesNothing` (`fichero/Tests/Unit/general/Views/Components/ConnectionPresentationTests.swift`).
- `transport.foreign-engine-stops-respawn` — **[OK]** (#4561) after the first `identityMismatch` the spawn supervisor stops respawning, surfaces "Another copy of Fichero Server is already running (PID n). Quit it and try again.", and retries only on a user action or when the socket is observed free. Built 2026-12-01: at launch the socket pre-flight raises the conflict choice before any spawn (`EmbeddedBackendService.resolveLiveSocket`) and the heartbeat leaves a conflict alone; mid-session, the supervised auto-restart loop returns after the first attempt that ends in a conflict or an `identityMismatch` (`EngineLifecycleController.foreignEngineEndsAutoRestart`), so the next attempt is the person's. Pinned: `BackendDropAutoRestartTests.foreignEngineEndsAutoRestart` (`fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift`), `EngineSocketConflictTests.preflightRefusesToSpawn` and `.heartbeatLeavesAConflictAlone` (`fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`). The loop itself is not run under test: the decision it reads is. Unchanged by #8043: a foreign engine ends the auto-restart at once, before the crash-loop count (3 in 600 s) is consulted; `BackendDropAutoRestartTests.swift` holds both (`testARetryThePersonAsksForResetsTheCrashCount` there (#8043) covers the crash-loop reset on Retry; these two are unchanged).
- `transport.port-sweep-reports-denial` — **[PARTIAL]** (the conflict test exists; the denial report is not built) (#4570) `resolvePortConflict`'s orphan sweep (pgrep/ps/lsof/kill) reports a sandbox denial instead of reading it as "found nothing". Decided 2026-12-27 (see Decisions): keep the sweep where it works; when `pgrep`/`ps`/`lsof` fails or is denied, return a distinct denied outcome and say so. Test (a case to add): fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift (a new case in the existing file), a denied process table is reported, not read as empty.
- `transport.remote-kg-pane-through-pinned-transport` — **[PARTIAL]** (#2383) a paired remote host's KG pane works: Swift fetches the server-rendered HTML/data through the pinned app transport and hands LOCAL HTML to WebKit; WebKit never loads an authenticated remote URL or runs a token-bearing fetch, and the UI shows no token/SPKI internals. Re-checked 2026-12-27: built. The pane's availability gate is retired and every load goes through `EngineWebViewSchemeHandler` to `FicheroClient.requestData`, which pins (`DocumentKGWebPane+Route.swift`); `DocumentKGPaneRouteTests.testAvailabilityGateIsRetiredAndPinningLivesInTheClient` and `.testGlobalKGRequestUsesEngineSchemeAndDelegatesAuth` read that source. Not built: a test that runs the loader against a remote host and shows no remote URL reaches WebKit, and the manual smoke run on a paired iPad (the manager's release checklist). Step 1.10. Test (to write): RemoteKGPaneLoaderTests.swift in the Transport test folder.

## Decisions

- 2026-12-27 (groom): #3279 capability probe is an authenticated `/api/capabilities` (option b); #3282 first step is the typed refusal of a LINK path the engine lacks (option b), with the iOS import never sending `link` as the app half; #3281 splits the read-cache design into its own issue. Engineering calls, recorded here.
- 2026-12-27 (groom, Fable review): #4570 keeps the orphan sweep where it works (`EmbeddedBackendService+Ports.swift` runs it on every transport on purpose, #4400: it reaps an engine this app spawned last session, frees a stale socket and supplies the PID behind "Stop it"); only a denied `pgrep`/`ps`/`lsof` is reported as a denial. "Manage only our own child everywhere (the MAS strategy)" stays under For the owner.
- 2026-12-27 (groom, Fable review): `transport.same-result` was flipped to OK too early: no write is compared across transports and the in-process leg runs without auth. Back to PARTIAL; Step 1.8 adds the write.
- 2026-12-27 (groom, Fable review): Step 1.6 deleted (#7680 closed not planned): `test_share_on_listeners_to_spec.py` already pins the ruled `sharing.listener` rule, and a step asking for the removed "This network" switch would have rewritten it. Step 2.1 moved to Step 1.10 (nothing in wave 1 feeds it). Step 3.3 split into 3.3 and 3.5; Step 1.2 split into 1.2 and 1.9.
- 2026-12-27 (groom, Fable review): the 3.4 step no longer waits on 3.2: the typed refusal needs nothing from the probe.
- 2026-12-27 (groom): the issue chain `Depends on` between steps 1.1-1.7 was an artefact of filing order; the wave-1 steps touch different files and run in parallel.

## For the owner

- #4570: keep the orphan sweep where it works (Decisions), or manage only our own child everywhere (the MAS strategy) and drop the sweep for Dev and Developer ID builds? Recommended: keep the sweep, and report a denial.
- #3282: should the engine bind the client kind (phone or Mac) to the pairing token, so a phone signed in as the owner cannot LINK a path that exists on the host? Recommended: yes, later; the typed refusal (Step 3.4) and the iOS test (Step 3.6) first.
- #4789: the 2026-09-09 paragraph of `transport.same-result` ("in-memory is NOT in the sweep", "a THIRD gap") is out of date since the sweep gained the in-process ASGI app, and the acceptance check refuses its removal without a ruling. Options: (a) rule the replacement, so a commit with a `Spec-change:` trailer swaps it for the 2026-12-01 wording; (b) keep it under the `Was:` note. Pick (a).
- The line `transport.lan-listener-only-when-checked` (2026-12-03 audit): retired to a pointer at `sharing.listener` (owner ruling 2026-10-20); nothing to answer unless the owner wants the "This network" switch back.
