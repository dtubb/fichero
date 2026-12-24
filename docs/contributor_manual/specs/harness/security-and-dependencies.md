# Security and dependencies: the open weaknesses, ranked by risk, each pinned by a test — Design Spec (burn-1)

> Milestone: security-and-dependencies
> Manual: TBD — a contributor surface; `docs/contributor_manual/security-model.md` describes the model.

> **Status: DRAFT** (builder step burn-1). This spec owns the work list of the milestone `Security and dependencies`:
> the open issues that are a weakness, a signing or update-path gap, or a dependency floor. It copies no rule. The
> threat surfaces and the weekly review are `harness/security-review.md`; the weekly dependency pass is
> `harness/dependencies.md`; the egress and key rules are `ai/provider-keys.md` and `ai/ai-settings.md`; the TLS floor is
> `transport/cryptography-policy.md`; sharing is `transport/library-sharing.md`. A behaviour below is the line this
> milestone adds or tracks, and names the spec that owns its rule.

## Intent (the design)

The track works by risk, in this order: remote code execution and secret exposure; authentication and authorisation;
transport; update path and signing; dependency vulnerabilities; algorithm agility; scanner baselines; routine updates
(the build order (the GitHub Project's milestones; snapshot `milestones.txt`), track security-deps). A weakness is cheapest the week it is found.

## Behaviours

### Update path and signing

- `secdeps.release.dmg-container-is-signed` [OK] (#4704) — the final DMG is signed with the Developer ID identity
  (`--timestamp`) after the last `hdiutil convert`, verified with `codesign --verify --strict`, and the manifest is
  written only after that. An unset or empty `FICHERO_DEV_IDENTITY` stops the script with a message naming the variable and the state (`is unset`, `is empty`); `release-all.sh` passes it explicitly. Test:
  `fichero-server/tests/unit/scripts/test_dmg_container_signed_4704.py`.
- `secdeps.release.dmg-passes-spctl-in-preflight` [GAP] (#4704) — the release preflight runs
  `spctl -a -t open --context context:primary-signature` on the built DMG so the signature stays true.
- `secdeps.release.engine-signed-with-sandboxed-entitlements` [GAP] (#5741) — the embedded engine is signed with the
  combined sandboxed entitlements file, not `FicheroEngine.entitlements`.
- `secdeps.release.sparkle-round-trip` [GAP] (#2582) — a signed build sees and applies an appcast update.
- `secdeps.release.signing-identities-documented` [GAP] (#2581) — which certificate signs what is written down.
- `secdeps.release.verify-launch-signs-ad-hoc` [GAP] (#4333) — `verify_embedded_launch.sh` passes an explicit identity or
  `--adhoc-sign` to `briefcase package`.

### Keys and egress

- #4820 (the remote-engine key guard) is owned and pinned by `keys.remote-engine-not-app-business` in `ai/ai-settings.md`;
  this milestone holds no line of its own.
- `secdeps.keys.status-reads-app-supplied-keys` [GAP] (#5369) — `has_api_key` counts the in-memory keys; Add Provider
  never writes the engine keychain.
- `secdeps.keys.deleted-key-reads-missing-at-once` [PARTIAL] (#5882) — the lookup cache is 30 s today, not 0; a deleted or
  unreadable key must read missing or unreadable at once, in words.
- `secdeps.egress.setup-asks-and-cards-say` [GAP] (#5810, #5368, #2063) — Set Up asks whether pages may leave this Mac,
  default no, audited, changeable; chat never falls back silently to a cloud model.
- `secdeps.keys.owner-key-stored-or-explained` [GAP] (#6374) — -34018 on an Embedded build is said plainly.

### Transport, sharing and access

- `secdeps.share.second-device-registers-by-sync` [GAP] (#5898); `secdeps.share.multiuser-address-and-account` [GAP]
  (#6568); `secdeps.share.revoke-cascade-question` [GAP] (#5351).
- `secdeps.transport.uds-default` [GAP] (#4037); `secdeps.transport.cli-pinned-https` [GAP] (#4083);
  `secdeps.transport.engine-openssl-floor` [GAP] (#7213, owned by `crypto.tls.engine-openssl-floor`).
- `secdeps.access.remote-library-survives-restart` [GAP] (#6754); `secdeps.access.engine-wide-stores` [GAP] (#5181);
  `secdeps.access.no-ambient-owner` [GAP] (#2403); `secdeps.device.ios-security-pass` [GAP] (#3290);
  `secdeps.health.token-migration-visible` [GAP] (#5799).

### Scanners and findings

- `secdeps.scan.false-positives-waived` [GAP] (#7100); `secdeps.scan.gitleaks-allowlist` [GAP] (#6621);
  `secdeps.review.findings-per-surface` [GAP] (#7192, split per finding when built).

### Remote compute slices

- `secdeps.compute.slices-tracked` [GAP] (#5238, #5240, #5241) — tracked by the specs under `compute/`; this milestone
  holds no line of their own.

## Build order

### Stage 1 — Signing

#### Step 1.1 — the DMG container is signed before notarization (#4704)
- Behaviours: `secdeps.release.dmg-container-is-signed`
- Tests: fichero-server/tests/unit/scripts/test_dmg_container_signed_4704.py
- Size: S

#### Step 1.2 — the preflight checks the DMG with spctl (#4704)
- Behaviours: `secdeps.release.dmg-passes-spctl-in-preflight`
- Tests: fichero-server/tests/unit/scripts/test_dmg_container_signed_4704.py (new case)
- Size: S

#### Step 1.3 — the engine is signed with the sandboxed entitlements (#5741)
- Behaviours: `secdeps.release.engine-signed-with-sandboxed-entitlements`
- Tests: fichero-server/tests/unit/scripts (new)
- Size: M

### Stage 2 — Keys and egress

#### Step 2.1 — key status reads the app-supplied keys; a deleted key reads missing at once (#5369, #5882)
- Behaviours: `secdeps.keys.status-reads-app-supplied-keys`, `secdeps.keys.deleted-key-reads-missing-at-once`
- Tests: fichero-server/tests/unit/security (new)
- Size: M

#### Step 2.2 — Set Up asks about cloud models; chat refuses instead of falling back (#5810, #5368, #2063)
- Behaviours: `secdeps.egress.setup-asks-and-cards-say`
- Tests: fichero-server/tests/unit/recipes, fichero-server/tests/unit/llm (new)
- Size: L

### Stage 3 — Transport, sharing and access

#### Step 3.1 — the access and sharing lines above, one issue at a time
- Behaviours: the `secdeps.share.*`, `secdeps.transport.*`, `secdeps.access.*` lines
- Tests: named when each is built
- Size: L

### Stage 4 — Scanners

#### Step 4.1 — waive or fix the existing findings; the gitleaks allowlist (#7100, #6621)
- Behaviours: `secdeps.scan.false-positives-waived`, `secdeps.scan.gitleaks-allowlist`
- Tests: fichero-builder/tests (the security rung's baseline tests)
- Size: M

## Decisions

- undated owner: Phase `security-deps` (beside every phase, 1 lane) exit: no open issue in the milestone older than 30 days; no known vulnerability open more than 1 day. (moved from the old roadmap data, §phase security-deps, #8514)
