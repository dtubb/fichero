# Security review — the threat surface, its rules, and a regular review that reads it — Design Spec (security-1)

> Milestone: security-review
> Manual: TBD — the contributor manual's `security-model.md` describes the model; no user-manual section covers what the review checks, and none is planned (this is a contributor surface).

> **Status: DRAFT** (manager 2026-11-30, brief security-1). This spec owns two things and nothing else: the map of
> Fichero's security surfaces (each surface's threat, its rule, the spec line that owns the rule, and the test that
> pins it), and the regular review that reads those surfaces on a schedule. It copies no rule: each row points at the
> spec line that owns its behaviour. The per-batch scanners are owned by `building-fichero-locally.md`
> (`dev-workflows.quality.security-scan-rung`, `dev-workflows.quality.scan-thresholds-and-waivers`,
> `local.train.security-and-perf-once`); the nightly module pass by `dev-workflows.quality.perf-security-sweep`; the
> review step kind by `local.review.*`; the per-diff lens text by `fichero-builder/fichero_builder/review_lenses.py`
> (`SECURITY`). The model itself is described in `docs/contributor_manual/security-model.md`.

## Intent (the design)

Scanners run on every merge train (bandit, semgrep, osv-scanner and gitleaks, through
`fichero-builder/fichero_builder/security_rung.py`), and each diff's reviewer reads it through the Security lens. Neither
reads the threat surface as a whole: a route that was safe when written and became reachable from a paired device, a
parser that a new import path now feeds, a fallback that turns a refusal into a quiet default. This spec names every
surface where an outsider's input or an outsider's process reaches Fichero, says what must hold there and which test
holds it, and adds one review a week (and one after each change to auth, sharing, transport or import code) that reads
the surfaces with named lenses and files what it finds as ranked issues on the `security-review` milestone.

## Prior art / best practices (don't invent from scratch)

- The surfaces table is a lightweight threat model in the STRIDE sense (OWASP Threat Modeling Cheat Sheet): one row per
  trust boundary, the threat across it, the control, and the evidence. It is not a new method.
- The lenses are the OWASP ASVS chapters that apply to a local engine with paired remote clients: V4 access control
  (authz on every route), V5 validation and encoding (traversal, injection, deserialisation), V7 logging (secrets in
  logs), V10 malicious code and V14 configuration (dependencies, sandbox).
- The scanners are used through their own baseline and waiver features (bandit `-b`, semgrep `--baseline-commit`,
  osv-scanner `[[IgnoredVulns]]`, gitleaks baseline); this spec adds no wrapper.
- The review is the existing `builder review` step kind (`local.review.*`) and its report headings; scheduling rides
  the recurring-review step (#7179) and the sweep's filer, never a second scheduler.

## Surfaces

Each row: the surface, the threat across it, the rule, the spec line that owns the rule, the test that pins it today.
"none" in the test column is a finding: it is a tagged line below with its issue.

| Surface | Threat | Rule | Owning spec line | Test |
|---|---|---|---|---|
| Engine HTTP API | another local process or a LAN host calls a route | loopback bind, wildcard refused; bearer token from `.api-key` (0600) on every route but the exempt list; a non-loopback bind only with `FICHERO_ALLOW_NON_LOOPBACK_BIND=I_UNDERSTAND_SHARED_SECRET_RISK` | `transport.lan-listener-only-when-checked` (`transport/transport-http-uds.md`), `sharing.listener` (`transport/library-sharing.md`) | `fichero-server/tests/unit/security/test_bind_host.py`, `test_transport_bind_guard.py`, `test_security_guardrails.py`; `/docs`, `/redoc`, `/openapi.json` open on a LAN listener, and `FICHERO_DISABLE_AUTH=1` outside tests: none (`security-review.finding.api-docs-need-the-token-off-loopback`, `security-review.finding.disable-auth-only-under-tests`) |
| Engine Unix socket | another user's process connects to the socket | socket file owned by the engine's user; the peer's uid checked; owner-trusted, no token | `transport.uds-path` (`transport/transport-http-uds.md`) | `fichero-server/tests/unit/security/test_uds_peer_to_spec.py`, `test_keychain_write_and_socket_mode_6704.py` |
| Writes and reads by a signed-in person | one person reads or changes another's library; a client forges the actor | every write through `registry.invoke`; the actor only from `request.state.user`, a body actor refused; the read path asserts `security/authz.py` (fail closed) | `audit.registry-is-the-one-write-choke-point`, `audit.actor-cannot-be-forged` (`harness/audited-action-layer.md`), `multiuser.*` (`transport/multiuser-always-on.md`) | `fichero-server/tests/unit/security/test_authz_*.py`, `test_mutation_authz.py`, `fichero-server/tests/unit/scripts/test_route_write_authz_guardrail.py`; the integrations routes, the snapshot list and a client-named audit actor on owner routes: none (`security-review.finding.integrations-routes-ask-authz`, `security-review.finding.snapshots-list-only-what-the-caller-may-read`, `security-review.finding.owner-routes-audit-the-signed-in-actor`) |
| MCP and CLI | an MCP host or a script acts with the owner's key against the wrong engine, or over plain HTTP | the CLI dials HTTPS with the engine's pin or the socket, never unverified; the key file belongs to the engine it dials | `transport.default-https`, `transport.cli-key-file-belongs-to-the-engine-it-dials` (`transport/transport-http-uds.md`) | `fichero-server/tests/unit/mcp/test_integration_security.py`; a stdio MCP program named by basename only: `/bin/sh` only (`security-review.finding.mcp-stdio-allowlist-matches-the-full-path`) |
| Sharing, pairing and remote callers | a revoked or never-paired device keeps access; a pairing code is guessed or replayed | enrollment secret minted, stored hashed, single use; certificate pinned; revoke cascades to sessions and streams; Tailscale `serve`, never `funnel` | `sharing.certificate-pinned`, `sharing.revoke`, `sharing.revoke-cascades`, `sharing.revoke-closes-the-stream` (`transport/library-sharing.md`) | `fichero-server/tests/unit/security/test_enrollment_secret_is_minted_hashed_and_revoked_to_spec.py`, `test_pairing_auth_fork_adversarial.py`, `test_a_device_revokes_its_own_pairing_6133.py`, `fichero-server/tests/integration/test_device_pairing_e2e.py`; the Swift client trusting any certificate on loopback: none (`security-review.finding.client-loopback-trusts-only-the-engine-key`) |
| File access grants and the sandbox | a request names a path outside the library or the granted folders; a symlink escapes | every path resolved under a granted root; security-scoped bookmarks held only while used | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_path_security_roots.py`, `test_security_scoped_access.py`, `fichero-server/tests/unit/api/test_routes_sandbox_access.py`, `fichero-server/tests/unit/transfer/test_incoming_copy_security.py`; an export's output path: none (`security-review.finding.export-output-path-is-contained`) |
| Imports and parsers (PDF, images, ZIP, tar, XML) | a crafted file exhausts memory, expands an entity, or writes outside its folder | XML through `defusedxml` or lxml with `resolve_entities=False`; images capped at 200 MP (`loaders/image_loader.py`); tar extracted with `filter="data"`; zip members checked for `..`, absolute paths and links | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_path_security_xml_security_adversarial.py`, `fichero-server/tests/unit/loaders/test_ingest_limit_200mp.py` |
| Web fetches (research tools) | a fetched URL reaches the engine, the LAN or cloud metadata (SSRF), by redirect or DNS rebinding | scheme allowlist; every resolved address checked, redirects re-checked | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_url_security.py`, `test_url_security_dns.py`, `fichero-server/tests/unit/llm/test_research_ssrf_security.py`, `test_research_tools_ssrf.py`; DNS rebinding (the `TestSSRFDNSRebinding` class is empty and skipped) and the CGNAT and IPv6 blocks: none (`security-review.finding.fetch-blocks-cgnat-and-ipv6-special-ranges`, `security-review.finding.fetch-connects-to-the-address-it-checked`) |
| Model downloads | a swapped or tampered model file runs code or reads wrong | Hugging Face models pinned by revision; `torch.load(..., weights_only=True)`; no `trust_remote_code` | `ai/local-runtimes.md` (`runtime.spacy.pin-is-honoured` and the MLX store) | `fichero-server/tests/unit/llm/test_mlx_model_store.py`; the embedding and tokenizer downloads and the spaCy wheel digest: none (`security-review.finding.downloads-pinned-by-revision-or-digest`) |
| Secrets and keys (Keychain, tokens) | a key or token leaks into a log, an error body, a fixture or a commit | Keychain for provider keys; no key in logs; the launch secret handed over once; token directory per engine | `security-model.md`; per-batch gitleaks (`dev-workflows.quality.security-scan-rung`) | `fichero-server/tests/unit/security/test_keychain_logs_never_leak_to_spec.py`, `test_launch_secret_handover_to_spec.py`, `test_token_dir_isolation.py` |
| The in-app chat agent | the model is talked into a destructive write | reads plus `CHAT_WRITE_ALLOWLIST` only (`actions/chat_tools.py`), each through `registry.invoke`; `FICHERO_CHAT_TOOLS=0` turns tools off | `audit.registry-is-the-one-write-choke-point` (`harness/audited-action-layer.md`) | `fichero-server/tests/unit/actions/test_chat_tools_loop.py::test_off_allowlist_mutation_still_refused_when_reads_enabled` |
| The builder's worker jail and pushes | a worker (or text it read) writes outside its worktree, reads a token, or pushes | separate worker account; policy hook refuses `git push`, `git stash`, writes outside the worktree; only the land step pushes, after the boundary grep | `local.worker-sandboxed`, `dev-workflows.run.policy-hook`, `dev-workflows.run.jail-home`, `local.land.boundary-new-commits-only` (`harness/building-fichero-locally.md`) | `fichero-builder/tests/test_jail_git.py`, `test_jail_home.py`, `test_client_unjailed.py`, `test_pi_policy_extension.py` |

## What the scanners cover, and what only a review finds

The per-train scanners (`dev-workflows.quality.security-scan-rung`, thresholds in
`dev-workflows.quality.scan-thresholds-and-waivers`) find patterns in a line: `shell=True`, `yaml.load`, `pickle`,
a hard-coded secret, an f-string in `execute`, a known-vulnerable dependency version, `NSAllowsArbitraryLoads`. They
judge only what a batch adds against a baseline.

They do not find, and only a reader of the whole surface finds:

- a route that has the auth dependency but never asks `authz` on its read path, or takes a library or user id from the
  body (authz on every route);
- a path joined from a client string through two helpers, which no single line shows (the fourth repo semgrep rule is
  unwritten for this reason, see `security-scan-rung`);
- a refusal that became a fallback (a check that logs and continues);
- a redirect or a resolved address re-checked in one fetch path and not in another;
- an archive or a model download that is checked for paths but not for its digest;
- a spec or a document that says a guard is on when the code has it off.

## Behaviors

- `security-review.weekly` [GAP] (#NEW-1, → #7192) — once a week the builder queues one `builder review start security-<yyyy>-w<nn>`
  review (the `local.review.*` step kind) through the recurring-review step (#7179); this spec adds no scheduler, timer
  or job of its own. A week that already has a queued or running security review queues none. Test (not yet written):
  `test_the_recurring_review_queues_one_security_review_a_week_and_none_while_one_is_open`, in the builder's
  `test_review_verb.py`.
- `security-review.after-a-surface-change` [GAP] (#NEW-1, through #7179, → #7192) — a landed batch that changes auth, sharing, transport or
  import code (`api/auth.py`, `security/`, `api/routes/auth/`, `transfer/`, `api/routes/ingest/`, `importers/`,
  `loaders/`, an `.entitlements` file or an `Info.plist`) queues one security review of that area through the same
  recurring-review step, unless one is already queued for it. The paths are one list, `review_lenses._SURFACE`
  extended, not a second list. Test (not yet written):
  `test_a_landed_change_to_auth_or_import_code_queues_one_security_review_of_its_area`, in the builder's
  `test_review_verb.py`.
- `security-review.lenses` [GAP] (#NEW-1, through #7179, → #7192) — the review brief carries `review_lenses.SECURITY` and, for the scheduled
  review only, the whole-surface lenses: authz on every route (each route's auth dependency, its authz assert on the
  read path, `registry.invoke` on the write path, ids taken from the client), path traversal, SQL and subprocess
  injection, SSRF (redirects, DNS rebinding, IPv6, schemes), unsafe deserialisation, secrets in logs and error bodies,
  sandbox escapes (entitlements, bookmarks, the worker jail), and dependency CVEs read from the latest `osv-scanner`
  output. The text lives in `review_lenses.py` as one more constant beside `SECURITY`, never a copy of it. Test (not
  yet written): `test_the_scheduled_security_review_brief_carries_the_security_lens_and_the_surface_lenses_once`, in the
  engine's script tests `test_harness_review_lenses.py`.
- `security-review.findings-ranked-and-filed` [GAP] (#NEW-1, through #7179, → #7192) — the report has the `local.review` headings (What exists,
  Measured, Ranked fixes, Issues to file, Open questions); each finding names `file:line`, a failure scenario, a
  severity and the test that would hold the fix; `builder review approve` files them on the `security-review`
  milestone in the `Security - <area>` bucket through the watcher's filer with its dedupe, so a finding the nightly
  sweep (`dev-workflows.quality.perf-security-sweep`) already filed gains a count, not a second issue. Test (not yet
  written): `test_a_security_review_files_on_its_milestone_and_a_finding_the_sweep_filed_gains_a_count`, in the builder's
  `test_review_verb.py`.
- `security-review.paths-have-an-owning-line` [GAP] (#NEW-2, → #7192) — file paths and grants, imports and parsers, and web
  fetches each get a behaviour line in the spec that owns the code (today only `security-model.md` prose and the tests
  above say what holds), so the surfaces table points at a line, not at prose. Test: the tests in the table rows;
  this line is done when each row's "Owning spec line" names a behaviour id (not yet written:
  `test_every_surface_row_names_a_behaviour_id_and_an_existing_test`, in a new engine script test
  `test_security_review_surfaces.py`).

## Findings carried

The first review (2026-11-30, brief security-1) read the surfaces above. Each line below is a finding still true in the
code, with the place it was read and the test that would hold the fix. Paths are under
`fichero-server/src/fichero_server/` unless shown.

- `security-review.finding.integrations-routes-ask-authz` [GAP] (#NEW-3, → #7192) — every route on the integrations router
  (`api/routes/mcp/integrations.py`: listing and opening DEVONthink and Bookends items, writing Tinderbox notes and
  attributes) refuses a caller who is not the owner or a holder of the owner's token. Today the router carries no auth
  check of its own, so a signed-in viewer or a paired device reads the owner's DEVONthink and Bookends records and writes
  Tinderbox notes through AppleScript; the mutating routes sit OPEN in `NO_CALLER_CLEARED` (#6325) and the reads are
  exempted in the page-deny test. Test (not yet written):
  `test_a_viewer_and_a_paired_device_are_refused_every_integrations_route`, in `test_every_id_param_reaches_its_document.py`.
- `security-review.finding.export-output-path-is-contained` [GAP] (#NEW-4, → #7192) — an export that writes a file
  (`/export/training` in `api/routes/ingest/export.py`, and the jsonl, parquet, docx, xlsx and eleventy writers in
  `export_service.py`) writes only under a folder the rule in the open question below names; with `overwrite=true` it
  never replaces an engine file such as `.api-key`. Who may export is ruled (an editor may, 2026-11-01, pinned in
  `test_holds_close_6320.py`); where the file may land is not. Test (not yet written):
  `test_an_export_refuses_an_output_path_outside_its_folder`, in `test_holds_close_6320.py`.
- `security-review.finding.snapshots-list-only-what-the-caller-may-read` [GAP] (#NEW-5, → #7192) — the snapshot list and
  snapshot read (`api/routes/system/storage.py`) return only the libraries the caller may read. Today any signed-in
  person lists every library's snapshot names and paths; the routes are exempted as application-level in the page-deny test.
  Test (not yet written): `test_a_viewer_lists_only_the_snapshots_of_libraries_they_may_read`, in
  `test_a_page_deny_reaches_every_read.py`.
- `security-review.finding.owner-routes-audit-the-signed-in-actor` [GAP] (#NEW-6, → #7192) — the owner-only storage and workflow
  routes audit the signed-in person (`request.state.user`), never an `initiator` query parameter or an `approved_by`
  body field (`api/routes/system/storage.py`, `api/routes/workflow/orchestration.py`), and the storage route's
  `library_path` query passes the allowed-library check (#6588) like every other. Test (not yet written):
  `test_owner_storage_and_workflow_routes_audit_the_signed_in_actor_and_check_the_library_path`, in
  `test_every_id_param_reaches_its_document.py`.
- `security-review.finding.disable-auth-only-under-tests` [GAP] (#NEW-7, → #7192) — `FICHERO_DISABLE_AUTH=1` removes the auth
  middleware (`api/main.py`) only under the test runner; an engine started for use with it set refuses to start and
  says why. Today nothing guards it. Test (not yet written):
  `test_the_engine_refuses_to_start_with_auth_disabled_outside_tests`, in `test_security_guardrails.py`.
- `security-review.finding.api-docs-need-the-token-off-loopback` [GAP] (#NEW-8, → #7192) — `/docs`, `/redoc` and
  `/openapi.json` are exempt from the token only on the loopback and socket listeners; on the LAN listener that
  Sharing opens they need the token like every other route (`api/auth.py` exempt list). Test (not yet written):
  `test_the_api_docs_need_the_token_on_the_lan_listener`, in `test_security_guardrails.py`.
- `security-review.finding.fetch-blocks-cgnat-and-ipv6-special-ranges` [GAP] (#NEW-9, → #7192) — the fetch block list refuses
  100.64.0.0/10 (the Tailscale address range the engine binds with Sharing on), `::`, 64:ff9b::/96 and 2002::/16, and it
  is one list: `security/url_security.py` holds it and the hand copy in `api/routes/research/tools.py` is deleted. Test
  (not yet written): `test_the_block_list_refuses_cgnat_and_the_ipv6_special_ranges_and_has_one_copy`, in
  `test_url_security.py`.
- `security-review.finding.fetch-connects-to-the-address-it-checked` [GAP] (#NEW-10, → #7192) — a research fetch connects to the
  address `url_security` resolved and checked, never to a second resolution (`workflows/tools/research.py`,
  `api/routes/research/tools.py`), so a DNS answer that changes between check and connect reaches nothing. The empty
  skipped `TestSSRFDNSRebinding` class is replaced by a test. Test (not yet written):
  `test_a_rebinding_answer_after_the_check_is_never_connected`, in `test_research_ssrf_security.py`.
- `security-review.finding.client-loopback-trusts-only-the-engine-key` [GAP] (#NEW-11, → #7192) — on loopback the Swift API client's certificate
  handler (`fichero/fichero-api-client/Sources/FicheroAPIClient/RemoteCertificatePinning.swift`) trusts only the
  engine's key learned through the socket or the launch handover, and a differing key is refused, not saved as the new
  pin. Today it trusts any certificate on loopback and the bootstrap saves a differing key, while socket-only mode leaves
  127.0.0.1:8765 free for another local process. Whether the bearer token goes out on that path is not confirmed. Test
  (not yet written): `testLoopbackRefusesACertificateThatIsNotTheEngines`, in `RemoteCertificatePinningSessionTests.swift`.
- `security-review.finding.mcp-stdio-allowlist-matches-the-full-path` [GAP] (#NEW-12, → #7192) — a stdio MCP server's program is
  allowed by its full resolved path, never by its basename (`mcp/manager.py`), so `/tmp/x/python` does not pass as
  `python`. Owner or shared-token holder only (`api/routes/mcp/servers.py`). Test (not yet written):
  `test_a_program_outside_the_allowed_paths_is_refused_whatever_its_basename`, in `test_mcp_manager.py`.
- `security-review.finding.downloads-pinned-by-revision-or-digest` [GAP] (#NEW-13, → #7192) — the embedding model files
  (`llm/local_models.py`) and the script-coverage tokenizer (`llm/script_coverage.py`) are fetched at a pinned Hugging
  Face revision, and the spaCy wheel is checked against a sha256 digest before it is unpacked. Test (not yet written):
  `test_model_and_wheel_downloads_name_a_revision_or_a_digest`, in `test_local_models_pins.py`.

Read and found sound (no line owed): no `shell=True`, `pickle`, `yaml.load` or `eval`; `torch.load(weights_only=True)`;
lxml with a safe parser and `defusedxml`; images capped at 200 MP; f-string SQL only with constants; tokens logged as a
6-hex hash prefix and compared with `compare_digest`; no forwarded-header trust; the bind check, the socket mode set
before listen, the 0600 token file; first run needs the socket, the launch secret and a P-256 key; pairing codes 40 bits
for 10 minutes, five a minute, then locked; scrypt passwords; redirects re-checked and `file://` refused; transfer to
`https://*.ts.net` only; no ATS exceptions; Keychain `AfterFirstUnlock`; the chat agent's four allowlisted writes.

## Build order

#### Step 1.1 — the scheduled security review rides the recurring-review step
- Behaviours: `security-review.weekly`, `security-review.after-a-surface-change`
- Tests: fichero-builder/tests/test_review_verb.py
- Depends on: #7179
- Size: M

#### Step 1.2 — the surface lenses and the filing on the security milestone
- Behaviours: `security-review.lenses`, `security-review.findings-ranked-and-filed`
- Tests: fichero-server/tests/unit/scripts/test_harness_review_lenses.py, fichero-builder/tests/test_review_verb.py
- Depends on: 1.1
- Size: M

#### Step 1.3 — every surface points at a behaviour line
- Behaviours: `security-review.paths-have-an-owning-line`
- Tests: test_security_review_surfaces (to write, in the engine script tests)
- Size: S

#### Step 2.1 — engine routes ask authz and audit the signed-in actor
- Behaviours: `security-review.finding.integrations-routes-ask-authz`, `security-review.finding.snapshots-list-only-what-the-caller-may-read`, `security-review.finding.owner-routes-audit-the-signed-in-actor`
- Tests: fichero-server/tests/unit/security/test_every_id_param_reaches_its_document.py, fichero-server/tests/unit/security/test_a_page_deny_reaches_every_read.py
- Size: M

#### Step 2.2 — the token holds on every listener
- Behaviours: `security-review.finding.disable-auth-only-under-tests`, `security-review.finding.api-docs-need-the-token-off-loopback`
- Tests: fichero-server/tests/unit/security/test_security_guardrails.py
- Size: S

#### Step 2.3 — a fetch reaches only the address it checked
- Behaviours: `security-review.finding.fetch-blocks-cgnat-and-ipv6-special-ranges`, `security-review.finding.fetch-connects-to-the-address-it-checked`
- Tests: fichero-server/tests/unit/security/test_url_security.py, fichero-server/tests/unit/llm/test_research_ssrf_security.py
- Size: M

#### Step 2.4 — the Swift client trusts only the engine's key on loopback
- Behaviours: `security-review.finding.client-loopback-trusts-only-the-engine-key`
- Tests: fichero/Tests/Unit/general/Transport/RemoteCertificatePinningSessionTests.swift
- Size: M

#### Step 2.5 — what the engine runs, downloads and writes is pinned
- Behaviours: `security-review.finding.mcp-stdio-allowlist-matches-the-full-path`, `security-review.finding.downloads-pinned-by-revision-or-digest`, `security-review.finding.export-output-path-is-contained`
- Tests: fichero-server/tests/unit/mcp/test_mcp_manager.py, fichero-server/tests/unit/api/test_local_models_pins.py, fichero-server/tests/unit/security/test_holds_close_6320.py
- Depends on: an answer to the export question below
- Size: M

## Open questions

- Export containment (`security-review.finding.export-output-path-is-contained`): the owner ruled an editor may export
  (2026-11-01). Which folder an export may write to is not ruled: the library's export folder only, any folder the
  person granted, or any path with `overwrite` refused for engine files.
- **Answered** (manager 2026-11-30): not an owner question; the step that owns #6325 makes the test change. `NO_CALLER_CLEARED` (`test_every_id_param_reaches_its_document.py`) lists as OPEN routes that now check their caller:
  revoke invite and the local-clients routes (`_signed_in_owner`), revoke device (`_can_manage_device`), the entity-types
  routes (`_get_library_db(write=True)`). Clearing them is a test change for the step that owns #6325.
