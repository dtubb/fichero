# Cryptography policy: which algorithms Fichero uses, and how each is replaced — Design Spec (#7192)

> Milestone: Security and dependencies
> Manual: TBD — "How Fichero protects a shared library": what is encrypted between two devices, what a device checks
> before it trusts a Mac, how an update is checked before it installs, and what the person does when a key is replaced.
>
> Design-led (Testing Constitution). **Status: DRAFT, 2026-12-04** (design only; no app, engine or project file is
> changed by this spec). Written from the manager's brief of 2026-12-03 and a read of the code on integration at
> c60fcb98ea. Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven · **[GAP]** intended, not built.
> The worker that wrote this has no GitHub access: each open line cites the open issue it continues (#7192, the
> security review findings, where there is no closer one) until the manager files its own issue; the list of issues
> to file is in the step's report, and each number replaces the provisional one here when it exists.
> Companions, each owning its own behaviours (this spec links, it does not repeat them): `source/sharing-two-macs.md`
> (pairing and the pinned certificate), `transport/multiuser-always-on.md` (sign-in by key),
> `compute/targets-and-connection.md` (the cluster key), `harness/release-and-versioning.md` (the update signature),
> `release/platform-floor-and-ci.md` (the engine bundle), `harness/dependencies.md` (keeping packages current).

## Purpose

One place says every algorithm Fichero uses, where, and who can change it; and for each key Fichero makes, how it is
replaced without the person losing access. Today the algorithms are constants spread over the engine, the app, the
release scripts and the build machines, and no key Fichero makes can be replaced except by pairing or signing in
again from nothing.

What the person observes when this is built: Settings › Sharing says, for each connected device, whether the
connection used the post-quantum hybrid key exchange; a Mac that starts sharing for the first time gets a stronger
certificate with no question asked; a certificate, a sign-in key or a cluster key can be replaced from the app, and
the other devices keep working through the change or are told in words to pair again; an update that fails either of
its two checks does not install.

## What this answers (as reported)

Two public documents of December 2026 prompted the review: a post-quantum advisory of 2026-12-01 from the United
States' signals intelligence agency, and a joint statement of 2026-12-02 from that country's cybersecurity agency.
Neither was read by the worker that wrote this spec: a web search on 2026-12-04 did not reach either text. Everything
in this section is **as reported** in the manager's brief, and no document number, RFC number or SSH key type name is
taken from them here.

- As reported, the advisory flags P-256, Ed25519 and EdDSA, DSA, the old Diffie-Hellman groups and pairing-based
  cryptography; asks for ML-KEM and ML-DSA; allows a hybrid key exchange (X25519MLKEM768); and gives RSA 3072 or P-384
  as the interim for roots.
- As reported, the joint statement names no algorithm and says there is no immediate, widespread threat.
- As reported, neither speaks about hashes or symmetric ciphers. The hash lines below are Fichero's own hygiene, not
  an answer to either document.

The order of work follows from that: what is recorded today and decrypted later (the key exchange) comes first; what
only matters once a forgery is possible (signatures on certificates, sign-in and updates) is made replaceable next;
nothing is switched off before its replacement has shipped and been seen working.

## Prior art (adopt, do not invent)

- **TLS 1.3 hybrid key exchange, from the platform.** The app's `URLSession` and an engine on OpenSSL 3.5 or newer
  negotiate X25519MLKEM768 with no code of ours (measured, below). Fichero writes no key exchange.
- **`cryptography` and CryptoKit for signatures.** `cryptography` 50 has ML-DSA-44, 65 and 87 and ML-KEM-768 and 1024;
  CryptoKit has `MLDSA65`, `MLDSA87`, `MLKEM768` and `MLKEM1024` from macOS 26 and iOS 26. Fichero calls these; it
  implements no algorithm.
- **Algorithm agility as a recorded field.** A stored key says which algorithm it is and a signed message says which
  version it follows, as JOSE's `alg` and X.509's algorithm identifier do. A fixed constant is what makes today's keys
  irreplaceable.
- **Pin rollover with an announced next pin.** A host announces its next key's pin over a connection the device
  already trusts, and the device accepts either for a window: the backup-pin practice of HTTP public key pinning,
  without its header.
- **Sparkle's two checks.** Sparkle verifies an EdDSA signature and, for a code-signed app, that the update is signed
  by the same Developer ID team. Fichero keeps both and tests both.
- **OpenSSH's own hybrid key exchange.** By the OpenSSH project's post-quantum page
  (https://www.openssh.com/pq.html, read through a search summary on 2026-12-04, the page itself not opened), the
  hybrid exchange `mlkem768x25519-sha256` arrived in 9.9 and is the default from 10.0. Fichero runs the system `ssh`,
  so it reports what that `ssh` negotiated and configures no exchange of its own.

## Existing behaviour (measured on integration)

| Use | Algorithm today | Where | Who controls it |
|---|---|---|---|
| Engine TLS, as server and as client, in the shipped app | classical only: the bundle is Python 3.12 with OpenSSL 3.0.16, which has no ML-KEM | the Briefcase support package named by `fichero-server/pyproject.toml` (`python_version = "3.12"`) | the support package's builder; Fichero chooses the package |
| Engine TLS in the development environment | X25519MLKEM768 as client and as server, with no code change (OpenSSL 3.5.5) | the development venv | the Python build installed |
| The cached support packages for Python 3.13 and 3.14 | OpenSSL 3.0.18: no ML-KEM either | the Briefcase cache | the support package's builder |
| App TLS (`URLSession`) | X25519MLKEM768 offered already | the operating system | the platform |
| Sharing certificate | self-signed P-256, signed with SHA-256, valid 10 years; the key file is reused for ever | `fichero-server/src/fichero_server/security/remote_access_tls.py:37` (the age) and `:250-264` (the key and the signature) | Fichero |
| The app's pin check | reads RSA and EC keys of 256, 384 and 521 bits | `fichero/fichero-api-client/Sources/FicheroAPIClient/RemoteCertificatePinning.swift:376-397` | Fichero |
| Sign-in keys (owner, person, client) | P-256 with ECDSA and SHA-256, enforced on both sides | `fichero-server/src/fichero_server/api/routes/auth/accounts.py:978-988` (verify) and `:1162-1180` (the P-256 guard); `fichero/fichero/Services/Auth/OwnerKeyStore.swift:45-70` | Fichero |
| Cluster key | `ssh-keygen -t ed25519`; the file name `id_ed25519` is a constant | `fichero-server/src/fichero_server/remote_read/ssh_prompts.py:187` (the name) and `:207-232` (the making) | Fichero makes it; the system `ssh` and the cluster accept it |
| Cluster connection | whatever the system `ssh` and the cluster's server agree | the system `ssh` | the platform and the cluster |
| Update signature | Sparkle 2.9.6, Ed25519 (`SUPublicEDKey`) | `fichero/fichero/Info.plist:49-52`; `scripts/create-github-release.sh` signs | Fichero holds the key; Sparkle verifies |
| Passwords | scrypt | `fichero-server/src/fichero_server/security/accounts.py:44-52` | Fichero |
| Session and device tokens at rest | SHA-256 of the token | `fichero-server/src/fichero_server/security/accounts.py:99-102` | Fichero |
| Audit chain | HMAC with SHA-256 | `fichero-server/src/fichero_server/actions/audit_chain.py:26-27` | Fichero |
| SHA-1 and MD5 | 57 `hashlib.sha1(` or `hashlib.md5(` calls in the engine, CLI, MCP, builder and scripts (tests left out), 1 of them passing `usedforsecurity=False`; 1 `Insecure.MD5` call in the app (`fichero/fichero/Models/PaneList.swift:14`) | counted with `git grep` on 2026-12-04 | Fichero |
| Code signing and notarization | the platform's | Apple's tools | the platform |

The table above is written by hand. `crypto.inventory.one-table` replaces it with one that a check keeps true.

## Behaviours

Every open line names its test, and none of the test files exists yet unless the line says so. A line marked
*needs-your-decision* or *needs-your-test* waits on the owner for that one thing and says which.

### The inventory and the policy check

- `crypto.inventory.one-table` [GAP] (#7192) — one table lists every algorithm in use, where it is used (file and
  line) and who controls it (Fichero, a dependency, the platform), and it is the only such list: this spec's table
  becomes a link to it. A use in the code that the table lacks, or a row whose file and line no longer hold that use,
  fails the check. Test (to write): `test_check_crypto_policy.py`, with the other script tests in
  `fichero-server/tests/unit/scripts/`.
- `crypto.policy.new-weak-use-fails` [OK] (#7192) — a new use of P-256, Ed25519, a key exchange limited to X25519,
  SHA-1 or MD5 outside the allowlist fails a builder check that names the file and the line. The allowlist is the
  inventory's rows, each with its reason; it only shrinks, and adding a row is a spec change. Test:
  `fichero-server/tests/unit/scripts/test_check_crypto_policy.py`. Built: `scripts/check_crypto_policy.py` with
  `docs/contributor_manual/specs/transport/crypto-policy-allowlist.json`.

### Transport

- `crypto.tls.engine-openssl-floor` [GAP] (#7192) — the embedded engine's OpenSSL is 3.5 or newer, and the release
  check refuses a bundle below it, naming the version it found. The floor lives here; `deps.weekly.support-package-and-openssl`
  (`harness/dependencies.md`) watches for a support package that meets it. Open question 2 says what is asked if no
  Python 3.12 package carries it. Test (to write): `test_check_engine_openssl_floor.py` in
  `fichero-server/tests/unit/scripts/`.
- `crypto.tls.engine-negotiates-hybrid` [GAP] (#7192) — the engine, as server and as client, completes a TLS 1.3
  handshake when both ends are limited to X25519MLKEM768. On an OpenSSL without it the test fails; it is never
  skipped. Test (to write): `test_tls_hybrid_key_exchange.py` in `fichero-server/tests/integration/`.
- `crypto.tls.sharing-reports-key-exchange` [GAP] (#5049) — the sharing report and Settings › Sharing say, for each
  connected device, whether its connection used the hybrid exchange, in words ("post-quantum key exchange" or
  "classical key exchange"), from what the TLS layer negotiated, never from a version guess. Test (to write):
  `test_sharing_report_key_exchange.py` in `fichero-server/tests/unit/security/`.
- `crypto.tls.sharing-requires-hybrid` [GAP] (#5049) — staged, after the floor has shipped and the report has shown
  hybrid connections in use: a sharing connection that does not use the hybrid exchange is refused, and the device
  shows why in words and what to update. *needs-your-decision:* the date it turns on (open question 1). Until that
  date nothing is refused. Test (to write): `test_sharing_requires_hybrid.py` in `fichero-server/tests/unit/security/`.

### The sharing certificate

- `crypto.cert.new-hosts-p384` [GAP] (#5049) — a sharing certificate made for a host that has none is P-384, signed
  with SHA-384. A host that already has P-256 material keeps working unchanged until it is rotated
  (`crypto.cert.rotation-with-pin-rollover`); nothing is regenerated on upgrade, because that would break every
  recorded pin (`sharing.certificate-pinned`, `source/sharing-two-macs.md`). Test (to write):
  `test_remote_access_tls_p384.py` in `fichero-server/tests/unit/security/`.
- `crypto.cert.rotation-with-pin-rollover` [GAP] (#5049) — the host replaces its certificate key on request. Before
  it does, it announces the next pin over the signed-in connection; for a stated window a device accepts the old pin
  or the next one, and after the window only the new one. A device that was away for the whole window is told to
  pair again, in words, and is never connected on an unknown pin. Tests (to write): an engine unit test
  `test_certificate_rotation_pin_rollover.py` in `fichero-server/tests/unit/security/`; Swift cases beside the
  existing pin tests (`fichero/Tests/Unit/general/Transport/RemoteCertificatePinningTests.swift`); a CLI test
  `test_pin_rollover.py` in `fichero-cli/tests/`.

### Sign-in keys

- `crypto.signin.algorithm-per-key` [GAP] (#2403) — every registered key records its algorithm. The engine accepts
  P-256 (the existing keys), P-384 and ML-DSA-65, and refuses any other with a 422 that names the accepted ones. The
  signed message carries a version that names the algorithm, so a signature made for one algorithm is never checked
  as another. An existing key with no recorded algorithm is P-256. Test (to write):
  `test_sign_in_key_algorithms.py` in `fichero-server/tests/unit/security/`.
- `crypto.signin.rekey-over-a-session` [GAP] (#2403) — a signed-in client registers a new key by proving both: the
  request is signed by the old key and by the new one. The old key is then retired and no longer signs in. Revoking a
  person or a client (`multiuser.revoke-a-person-or-a-client`, `transport/multiuser-always-on.md`) works before,
  during and after. Test (to write): the same `test_sign_in_key_algorithms.py`.
- `crypto.signin.new-keys-are-strongest-common` [GAP] (#2403) — a new owner or client key is ML-DSA-65 when the
  engine it registers with accepts it, else P-384; the app asks the engine which it accepts and never guesses from a
  version. Test (to write): a Swift test `SignInKeyAlgorithmTests.swift` in `fichero/Tests/Unit/general/Services/`.

### The cluster key

- `crypto.ssh.key-type-by-capability` [GAP] (#5238) — a new cluster key's type is chosen from what the system
  `ssh-keygen` can make and the cluster accepts, strongest first, and the key's file records its type: the name
  `id_ed25519` stops being a constant. Today the choice is Ed25519 everywhere; this spec names no post-quantum SSH
  key type, because neither the advisory nor the OpenSSH release notes were read. Test (to write):
  `test_cluster_key_type.py` in `fichero-server/tests/unit/remote_read/`.
- `crypto.ssh.replace-key` [GAP] (#5238) — the person replaces a cluster's key: Fichero makes the new pair, shows
  the public half to add at the cluster, tests the connection with it, and only then removes the old pair. A failed
  test leaves the old key in use and says so. Test (to write): the same `test_cluster_key_type.py`.
- `crypto.ssh.test-connection-says-the-exchange` [GAP] (#5238) — Test Connection reports the key exchange the system
  `ssh` negotiated with the cluster and whether it is a post-quantum hybrid, read from `ssh`'s own output. Test (to
  write): the same `test_cluster_key_type.py`.

### The update path

- `crypto.update.two-checks` [GAP] (#4901) — an update installs only when the Ed25519 signature verifies and the
  Developer ID team of the downloaded app matches the running app's. Either check failing alone refuses the update.
  It stands beside `release.update.signature-made-after-stapling` (`harness/release-and-versioning.md`), which owns
  the order of signing.
  The test file exists and gains the two cases: `fichero-server/tests/unit/scripts/test_check_sparkle_update_ready.py`.
- `crypto.update.key-rotation-rehearsed` [GAP] (#4901) — the procedure for replacing the Sparkle signing key is
  written (a release signed by the old key that carries the new public key, then releases signed by the new one) and
  has been run once against a test feed, with the record of that run kept. *needs-your-test:* the owner runs the
  rehearsal, since it needs the signing key. Test (to write): a case in the same file that the procedure's document
  exists and names the test feed's run.

### Operations

- `crypto.ops.runner-ssh-keys-rotated` [GAP] (#7192) — the SSH keys of the build and runner Macs follow
  `crypto.ssh.key-type-by-capability` and have a written rotation; the transport and platform public key
  infrastructure Fichero does not control are named beside it (`crypto.outside-our-control`). *needs-your-decision:*
  how often the keys rotate and who runs it. Test (to write): `test_runner_ssh_key_rotation.py` in
  `fichero-builder/tests/`.

### Hashes

- `crypto.hashes.sha256-for-anything-that-matters` [OK] — passwords are scrypt, stored tokens are SHA-256, and the
  audit chain is HMAC with SHA-256: `fichero-server/src/fichero_server/security/accounts.py:44-52` and `:99-102`,
  `fichero-server/src/fichero_server/actions/audit_chain.py:26-27`. Tests:
  `fichero-server/tests/unit/security/test_accounts.py`, `fichero-server/tests/unit/actions/test_audit_chain_primitives.py`.
- `crypto.hashes.weak-ones-are-marked` [PARTIAL] (#7192) — every SHA-1 and MD5 call passes `usedforsecurity=False`
  (Python) or carries a one-line reason (Swift), so a reader and a scanner can tell a cache key from a mistake.
  Counted 2026-12-04: 1 of the 57 Python calls is marked. Test:
  `fichero-server/tests/unit/core/test_weak_hashes_marked.py`. Built: the engine files named in #7192 are marked; the rest are not yet.

### Outside our control

`crypto.outside-our-control`, a statement and not a behaviour (it has no tag, because the guards read a tag as a
claim a test proves): four things protect Fichero that Fichero cannot change, and each is a watched dependency: the
platform's code signing and notarization, the algorithm of the App Store Connect API token, the tailnet's transport,
and the system keychain. When one of them changes its algorithms, the inventory (`crypto.inventory.one-table`) gains
or loses a row; nothing here is tested.

## What the person sees

Most of this spec has no screen: it is the engine, the release scripts and the builder. Three places show it.

- **Where it opens.** The Settings window, Sharing pane: each connected device's row gains one line, "post-quantum
  key exchange" or "classical key exchange" (`crypto.tls.sharing-reports-key-exchange`), and the pane gains Replace
  Certificate (`crypto.cert.rotation-with-pin-rollover`). The Models & Cluster window's cluster row gains Replace Key
  beside Test Connection (`crypto.ssh.replace-key`, `crypto.ssh.test-connection-says-the-exchange`). Replacing a
  sign-in key has no control: the app does it when the engine accepts a stronger algorithm
  (`crypto.signin.rekey-over-a-session`).
- **Empty.** With no device connected the Sharing pane shows its existing empty state and no key exchange line. A
  cluster that has never been tested shows no exchange, never a guessed one.
- **Loading.** While a connection is being made the row shows its existing loading state; the key exchange line
  appears only once the handshake has finished.
- **Error.** A device refused for lacking the hybrid exchange (`crypto.tls.sharing-requires-hybrid`), a device that
  missed a certificate rotation, a failed key replacement and a refused update are each an alert on the window that
  says what happened and what to do (update the other device, pair again, the old key is still in use, the update was
  not installed), shown once for its cause; none is a raw error string and none is silent.
- **Acceptance.** On two Macs of the owner's, after Stage 1: the Sharing pane of the host names the key exchange of the
  connected Mac; after Stage 3: Replace Certificate on the host leaves the connected Mac connected with no question
  asked, and a Mac that was off for the whole window is told to pair again.

## Umbrella issues (linked, never closed by a step)

These stay open as the places the work is discussed, and no build-order step names them: #4901 and #6726 (the update
path), #5049 (sharing across machines), #2403 and #3284 (every connection a signed-in person), #5238 (cluster targets),
#7192 (the security review's findings), #6600 (profile and scan every batch), #3290 (the device client's security
pass), #5973 (no MCP tool returns a token). `builder milestone` asks about each, as it does for any issue under no
step; the answer is that it stays.

## Build order

The milestone holds three kinds of work, in the risk order `build-order.md` gives the track: the open security
issues filed before this spec (Stage 0, by risk class), this spec's own behaviours (Stages 1 to 5), and the
dependency behaviours of `harness/dependencies.md` (Stages 6 and 8) with the scanner baselines between them (Stage 7).
A Stage 0 or Stage 7 step is placed by the issue numbers in its heading; its behaviours and tests are the ones those
issues' spec lines name, in the spec given.

### Stage 0 — open security work filed before this spec, by risk class

#### Step 0.1 — code execution from a received project; a trained model file that is unpickled (#5983)
- Behaviours: `source.onboard.model-search-adapters-name-their-base`
- Tests: named in the issue
- Size: M

#### Step 0.2 — keys in the keychain and in logs (#5882, #6374, #5369, #4821)
- Behaviours: `multiuser.owner-key-kept-locally-without-keychain-entitlement`, `keys.add-provider-uses-the-one-store`, `keys.status-sees-supplied-keys`, `keys.key-never-in-logs`
- Tests: named on those lines of transport/multiuser-always-on.md and ai/ai-settings.md
- Size: M

#### Step 0.3 — device tokens: migration shown, the iOS client's storage (#5799)
- Behaviours: `multiuser.migrate-device-tokens`, `sharing.ios-device-token-hygiene`
- Tests: named on those lines of transport/multiuser-always-on.md and source/sharing-two-macs.md
- Size: M

#### Step 0.4 — nothing leaves the Mac without consent (#5368, #5810, #2063)
- Behaviours: `source.egress.every-call-site`, `source.egress.no-silent-cloud-fallback`, `source.onboard.places-cap-projects`, `settings.local-only-mode`
- Tests: named on those lines of source/models-chains-and-projects.md and ai/ai-settings.md
- Size: M

#### Step 0.5 — every connection is a signed-in person (#6568, #6754, #5898, #5351)
- Behaviours: `sharing.multiuser-shares-by-address`, `sharing.guest-addresses-the-hosts-library`, `sharing.synced-device-registers`, `sharing.revoke-cascades`
- Tests: named on those lines of source/sharing-two-macs.md
- Size: M

#### Step 0.6 — access per library, and an actor that cannot be forged (#5181, #3129, #2980, #4820)
- Behaviours: `source.rights.engine-wide-stores-follow-the-library`, `audit.actor-cannot-be-forged`, `audit.request-without-user-is-refused`, `keys.remote-engine-not-app-business`
- Tests: named on those lines of source/rights-and-access.md, harness/audited-action-layer.md and ai/ai-settings.md
- Size: M

#### Step 0.7 — every write through the audited layer (#4831, #2888, #4161)
- Behaviours: `audit.every-mutating-route-uses-the-registry`, `audit.write-policy-durable`
- Tests: named on those lines of harness/audited-action-layer.md
- Size: M

#### Step 0.8 — where the engine listens and how a client dials it (#2603, #4037, #4083, #5311, #5320)
- Behaviours: `sharing.hand-started-engine-stays-on-loopback`, `transport.lan-listener-only-when-checked`, `connection.cli-transport-fails-closed`, `sharing.tailscale-serve`, `sharing.tailscale-never-funnel`
- Tests: named on those lines of source/sharing-two-macs.md, transport/transport-http-uds.md and compute/targets-and-connection.md
- Size: M

#### Step 0.9 — the updater is in the builds that update and out of the ones that do not (#7106, #5121, #3340, #2582)
- Behaviours: `config.mas-has-no-sparkle`, `channel.app-store-has-no-channel`, `release.mas.sandboxed-build`, `release.update.an-update-is-proven-to-install-before-publishing`
- Tests: named on those lines of testing/xcode-build-configs.md, harness/release-channels-and-feature-tiers.md and harness/release-and-versioning.md
- Size: M

#### Step 0.10 — signing: the engine's entitlements, the disk image, the local identity, the certificates (#5741, #4704, #4333, #2581)
- Behaviours: `signing.dmg-engine-sandboxed-entitlements`, `release.dmg-container-signed`, `release.verify-embedded-launch-local-signing`
- Tests: named on those lines of testing/xcode-build-configs.md and harness/release-and-versioning.md
- Size: M

### Stage 1 — the floor, the hybrid handshake, P-384 for new hosts, the report

#### Step 1.1 — the embedded engine's OpenSSL is 3.5 or newer
- Behaviours: `crypto.tls.engine-openssl-floor`
- Tests: fichero-server/tests/unit/scripts/ test_check_engine_openssl_floor (to write)
- Size: M

#### Step 1.2 — the engine completes a handshake limited to the hybrid exchange
- Behaviours: `crypto.tls.engine-negotiates-hybrid`
- Tests: fichero-server/tests/integration/ test_tls_hybrid_key_exchange (to write)
- Depends on: 1.1
- Size: S

#### Step 1.3 — a new host's certificate is P-384
- Behaviours: `crypto.cert.new-hosts-p384`
- Tests: fichero-server/tests/unit/security/ test_remote_access_tls_p384 (to write)
- Size: S

#### Step 1.4 — the sharing report says which exchange each device used
- Behaviours: `crypto.tls.sharing-reports-key-exchange`
- Tests: fichero-server/tests/unit/security/ test_sharing_report_key_exchange (to write)
- Depends on: 1.2
- Size: M

### Stage 2 — the update path's checks, the policy check, hygiene

#### Step 2.1 — an update needs both checks; the key rotation is written and rehearsed
- Behaviours: `crypto.update.two-checks`, `crypto.update.key-rotation-rehearsed`
- Tests: the check_sparkle_update_ready tests in fichero-server/tests/unit/scripts/
- Size: M

#### Step 2.2 — one inventory table, and a check that refuses a new weak use
- Behaviours: `crypto.inventory.one-table`, `crypto.policy.new-weak-use-fails`
- Tests: fichero-server/tests/unit/scripts/ test_check_crypto_policy (to write)
- Size: M

#### Step 2.3 — every SHA-1 and MD5 call is marked
- Behaviours: `crypto.hashes.weak-ones-are-marked`
- Tests: fichero-server/tests/unit/scripts/ test_check_crypto_policy (to write)
- Depends on: 2.2
- Size: S

### Stage 3 — sign-in keys of more than one algorithm; certificate rotation

#### Step 3.1 — every key records its algorithm; the engine accepts three
- Behaviours: `crypto.signin.algorithm-per-key`
- Tests: fichero-server/tests/unit/security/ test_sign_in_key_algorithms (to write)
- Size: M

#### Step 3.2 — a signed-in client replaces its key
- Behaviours: `crypto.signin.rekey-over-a-session`
- Tests: fichero-server/tests/unit/security/ test_sign_in_key_algorithms (to write)
- Depends on: 3.1
- Size: M

#### Step 3.3 — the app makes the strongest key the engine accepts
- Behaviours: `crypto.signin.new-keys-are-strongest-common`
- Tests: fichero/Tests/Unit/general/Services/ SignInKeyAlgorithmTests (to write)
- Depends on: 3.1
- Size: S

#### Step 3.4 — the host rotates its certificate and devices follow the announced pin
- Behaviours: `crypto.cert.rotation-with-pin-rollover`
- Tests: an engine unit test, Swift cases beside the pin tests, a CLI test (to write)
- Depends on: 1.3
- Size: M

### Stage 4 — cluster keys

#### Step 4.1 — the cluster key's type, its replacement, and what Test Connection reports
- Behaviours: `crypto.ssh.key-type-by-capability`, `crypto.ssh.replace-key`, `crypto.ssh.test-connection-says-the-exchange`
- Tests: fichero-server/tests/unit/remote_read/ test_cluster_key_type (to write)
- Size: M

#### Step 4.2 — the build and runner Macs' SSH keys have a written rotation
- Behaviours: `crypto.ops.runner-ssh-keys-rotated`
- Tests: fichero-builder/tests/ test_runner_ssh_key_rotation (to write)
- Depends on: 4.1
- Size: S

### Stage 5 — sharing requires the hybrid exchange (the owner's date)

#### Step 5.1 — a sharing connection without the hybrid exchange is refused in words
- Behaviours: `crypto.tls.sharing-requires-hybrid`
- Tests: fichero-server/tests/unit/security/ test_sharing_requires_hybrid (to write)
- Depends on: 1.1, 1.4
- Size: S

### Stage 6 — dependency vulnerabilities

#### Step 6.1 — a weekly audit, and a known vulnerability is a step that day
- Behaviours: `deps.scan.vulnerabilities-weekly`, `deps.scan.known-vulnerability-is-a-step-that-day`
- Tests: fichero-builder/tests/ test_deps_scan (to write)
- Size: M

### Stage 7 — scanner baselines

#### Step 7.1 — the first-run baselines worked down, and the false positives waived in writing (#7100, #6618, #6619, #6620, #6621)
- Behaviours: `dev-workflows.quality.security-scan-rung`, `dev-workflows.quality.scan-thresholds-and-waivers`
- Tests: named on those lines of harness/building-fichero-locally.md
- Size: M

### Stage 8 — routine updates

#### Step 8.1 — held versions live in one list
- Behaviours: `deps.exceptions.one-list`
- Tests: fichero-server/tests/unit/scripts/ test_check_dependency_exceptions (to write)
- Size: S

#### Step 8.2 — the weekly Python pass, majors one step each, no pull request older than 7 days
- Behaviours: `deps.weekly.python-patch-and-minor`, `deps.weekly.majors-one-step-each`, `deps.backlog.no-pr-older-than-7-days`
- Tests: the existing builder deps tests in fichero-builder/tests/, with new cases
- Depends on: 8.1
- Size: M

#### Step 8.3 — what Dependabot does not read: Swift pins, the support package and its OpenSSL, Xcode per runner
- Behaviours: `deps.weekly.swift-pins-report`, `deps.weekly.support-package-and-openssl`, `deps.weekly.xcode-per-runner`
- Tests: fichero-builder/tests/ test_deps_coverage (to write)
- Size: M

#### Step 8.4 — the runners carry the locked versions
- Behaviours: `deps.runners.same-lock`
- Tests: fichero-builder/tests/ test_deps_runners_same_lock (to write)
- Size: S

#### Step 8.5 — the dry run lists every part; the console shows the panel
- Behaviours: `deps.command.dry-run`, `deps.console.panel`
- Tests: the existing builder deps tests in fichero-builder/tests/, with new cases
- Depends on: 8.2, 8.3
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | pin rollover; the key algorithm the app makes | Swift cases beside the pin tests; `SignInKeyAlgorithmTests` (to write) |
| Availability (Swift) | y | Settings › Sharing shows the exchange per device | to write with Step 1.4 |
| Backend (pytest) | y | the handshake, the certificate, sign-in algorithms, the cluster key | the files each behaviour names |
| MCP | n | no new tool | — |
| CLI | y | the CLI follows an announced pin | `test_pin_rollover` (to write) |
| Click-around (XCUITest, Mac) | n | — | — |
| iPhone (iOS) | y | the pin rollover on a paired iPhone | to write with Step 3.4 |
| iPad | n | the iPhone path covers it | — |
| Load | n | — | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y | the maintainer's manual; the facts are this spec's Purpose |
| Contributor | developer docs | y | `docs/contributor_manual/security-model.md`, "Algorithms and rotation" |
| AI / agent | MCP tool description | n | — |
| Scripter | CLI `--help` | y | the CLI's pairing commands, when Step 3.4 lands |
| Reference | capability reference | n | — |

## Open questions for the owner (collected, not waited on)

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **The date `crypto.tls.sharing-requires-hybrid` turns on.** Recommended: one release after the first release whose
   bundle meets `crypto.tls.engine-openssl-floor`, and only when the sharing report has shown hybrid connections on
   the owner's own devices. Until answered, Step 5.1 is not started.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a rebuilt 3.12 package first. **If no Python 3.12 support package carries OpenSSL 3.5:** may the engine move to a newer Python line, or to a
   support package rebuilt with a newer OpenSSL? The cached 3.13 and 3.14 packages carry 3.0.18, so a newer line
   alone does not answer it today. Recommended: a rebuilt 3.12 package first (the engine's wheels are pinned to 3.12,
   `release/platform-floor-and-ci.md`), a newer line only when its wheels exist.
3. **How often the build and runner Macs' SSH keys rotate, and who runs it** (`crypto.ops.runner-ssh-keys-rotated`).
4. **Ruled** (manager 2026-11-30; the owner may change it): 30 days, shown in the app. **The pin rollover window** (`crypto.cert.rotation-with-pin-rollover`). Recommended: 30 days, shown in the app.
