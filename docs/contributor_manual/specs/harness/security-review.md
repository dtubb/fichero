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
| Engine HTTP API | another local process or a LAN host calls a route | loopback bind, wildcard refused; bearer token from `.api-key` (0600) on every route but the exempt list; a non-loopback bind only with `FICHERO_ALLOW_NON_LOOPBACK_BIND=I_UNDERSTAND_SHARED_SECRET_RISK` | `transport.lan-listener-only-when-checked` (`transport/transport-http-uds.md`), `sharing.listener` (`transport/library-sharing.md`) | `fichero-server/tests/unit/security/test_bind_host.py`, `test_transport_bind_guard.py`, `test_security_guardrails.py` |
| Engine Unix socket | another user's process connects to the socket | socket file owned by the engine's user; the peer's uid checked; owner-trusted, no token | `transport.uds-path` (`transport/transport-http-uds.md`) | `fichero-server/tests/unit/security/test_uds_peer_to_spec.py`, `test_keychain_write_and_socket_mode_6704.py` |
| Writes and reads by a signed-in person | one person reads or changes another's library; a client forges the actor | every write through `registry.invoke`; the actor only from `request.state.user`, a body actor refused; the read path asserts `security/authz.py` (fail closed) | `audit.registry-is-the-one-write-choke-point`, `audit.actor-cannot-be-forged` (`harness/audited-action-layer.md`), `multiuser.*` (`transport/multiuser-always-on.md`) | `fichero-server/tests/unit/security/test_authz_*.py`, `test_mutation_authz.py`, `fichero-server/tests/unit/scripts/test_route_write_authz_guardrail.py` |
| MCP and CLI | an MCP host or a script acts with the owner's key against the wrong engine, or over plain HTTP | the CLI dials HTTPS with the engine's pin or the socket, never unverified; the key file belongs to the engine it dials | `transport.default-https`, `transport.cli-key-file-belongs-to-the-engine-it-dials` (`transport/transport-http-uds.md`) | `fichero-server/tests/unit/mcp/test_integration_security.py` |
| Sharing, pairing and remote callers | a revoked or never-paired device keeps access; a pairing code is guessed or replayed | enrollment secret minted, stored hashed, single use; certificate pinned; revoke cascades to sessions and streams; Tailscale `serve`, never `funnel` | `sharing.certificate-pinned`, `sharing.revoke`, `sharing.revoke-cascades`, `sharing.revoke-closes-the-stream` (`transport/library-sharing.md`) | `fichero-server/tests/unit/security/test_enrollment_secret_is_minted_hashed_and_revoked_to_spec.py`, `test_pairing_auth_fork_adversarial.py`, `test_a_device_revokes_its_own_pairing_6133.py`, `fichero-server/tests/integration/test_device_pairing_e2e.py` |
| File access grants and the sandbox | a request names a path outside the library or the granted folders; a symlink escapes | every path resolved under a granted root; security-scoped bookmarks held only while used | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_path_security_roots.py`, `test_security_scoped_access.py`, `fichero-server/tests/unit/api/test_routes_sandbox_access.py`, `fichero-server/tests/unit/transfer/test_incoming_copy_security.py` |
| Imports and parsers (PDF, images, ZIP, tar, XML) | a crafted file exhausts memory, expands an entity, or writes outside its folder | XML through `defusedxml` or lxml with `resolve_entities=False`; images capped at 200 MP (`loaders/image_loader.py`); tar extracted with `filter="data"`; zip members checked for `..`, absolute paths and links | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_path_security_xml_security_adversarial.py`, `fichero-server/tests/unit/loaders/test_ingest_limit_200mp.py` |
| Web fetches (research tools) | a fetched URL reaches the engine, the LAN or cloud metadata (SSRF), by redirect or DNS rebinding | scheme allowlist; every resolved address checked, redirects re-checked | `security-model.md` (no behaviour line: see `security-review.paths-have-an-owning-line`) | `fichero-server/tests/unit/security/test_url_security.py`, `test_url_security_dns.py`, `fichero-server/tests/unit/llm/test_research_ssrf_security.py`, `test_research_tools_ssrf.py` |
| Model downloads | a swapped or tampered model file runs code or reads wrong | Hugging Face models pinned by revision; `torch.load(..., weights_only=True)`; no `trust_remote_code` | `ai/local-runtimes.md` (`runtime.spacy.pin-is-honoured` and the MLX store) | `fichero-server/tests/unit/llm/test_mlx_model_store.py` |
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

- `security-review.weekly` [GAP] (#NEW-1) — once a week the builder queues one `builder review start security-<yyyy>-w<nn>`
  review (the `local.review.*` step kind) through the recurring-review step (#7179); this spec adds no scheduler, timer
  or job of its own. A week that already has a queued or running security review queues none. Test (not yet written):
  `fichero-builder/tests/test_review_verb.py::test_the_recurring_review_queues_one_security_review_a_week_and_none_while_one_is_open`.
- `security-review.after-a-surface-change` [GAP] (#NEW-1) — a landed batch that changes auth, sharing, transport or
  import code (`api/auth.py`, `security/`, `api/routes/auth/`, `transfer/`, `api/routes/ingest/`, `importers/`,
  `loaders/`, an `.entitlements` file or an `Info.plist`) queues one security review of that area through the same
  recurring-review step, unless one is already queued for it. The paths are one list, `review_lenses._SURFACE`
  extended, not a second list. Test (not yet written):
  `fichero-builder/tests/test_review_verb.py::test_a_landed_change_to_auth_or_import_code_queues_one_security_review_of_its_area`.
- `security-review.lenses` [GAP] (#NEW-1) — the review brief carries `review_lenses.SECURITY` and, for the scheduled
  review only, the whole-surface lenses: authz on every route (each route's auth dependency, its authz assert on the
  read path, `registry.invoke` on the write path, ids taken from the client), path traversal, SQL and subprocess
  injection, SSRF (redirects, DNS rebinding, IPv6, schemes), unsafe deserialisation, secrets in logs and error bodies,
  sandbox escapes (entitlements, bookmarks, the worker jail), and dependency CVEs read from the latest `osv-scanner`
  output. The text lives in `review_lenses.py` as one more constant beside `SECURITY`, never a copy of it. Test (not
  yet written): `fichero-server/tests/unit/scripts/test_harness_review_lenses.py::test_the_scheduled_security_review_brief_carries_the_security_lens_and_the_surface_lenses_once`.
- `security-review.findings-ranked-and-filed` [GAP] (#NEW-1) — the report has the `local.review` headings (What exists,
  Measured, Ranked fixes, Issues to file, Open questions); each finding names `file:line`, a failure scenario, a
  severity and the test that would hold the fix; `builder review approve` files them on the `security-review`
  milestone in the `Security - <area>` bucket through the watcher's filer with its dedupe, so a finding the nightly
  sweep (`dev-workflows.quality.perf-security-sweep`) already filed gains a count, not a second issue. Test (not yet
  written): `fichero-builder/tests/test_review_verb.py::test_a_security_review_files_on_its_milestone_and_a_finding_the_sweep_filed_gains_a_count`.
- `security-review.paths-have-an-owning-line` [GAP] (#NEW-2) — file paths and grants, imports and parsers, and web
  fetches each get a behaviour line in the spec that owns the code (today only `security-model.md` prose and the tests
  above say what holds), so the surfaces table points at a line, not at prose. Test: the tests in the table rows;
  this line is done when each row's "Owning spec line" names a behaviour id (not yet written:
  `fichero-server/tests/unit/scripts/test_security_review_surfaces.py::test_every_surface_row_names_a_behaviour_id_and_an_existing_test`).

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
- Tests: fichero-server/tests/unit/scripts/test_security_review_surfaces.py
- Size: S

## Open questions

- none
