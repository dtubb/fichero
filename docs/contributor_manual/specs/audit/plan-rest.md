# Milestone audit, the rest — plan decisions (lane milestone-audit-rest)

> Scope: the specs under harness/, compute/, transport/, testing/, export/, ai/, release/ and docs/, and the milestones
> Builder, workflows, workflow-node-config, recipe-designer, remote-compute, export-pipeline,
> historical-text-normalization, ui-testing-strategy, ui-test-harness, release-and-versioning, test-environment-contract,
> Next release, cand 16 and code-organization. The milestone-audit lane merges the lines below into the build order (the GitHub Project's milestones; snapshot `milestones.txt`).
> Read from the exported milestone and issue lists of 2026-12-03 and the code on `integration`. The builder queue's lanes
> are not in the exported data, so every row below says "no lane known" unless the build order names one.

## Proposed In-order lines (build-order format)

Counts are the `[GAP]` and `[BROKEN]` bullets of the named files on 2026-12-03 (`issue_reconcile.parse_bullets`).
`[MISSING]` bullets are not counted; each such spec turns them into `[GAP]` when it is converted.

- `version-and-contract-integrity` — tier 7 · GAP 5 · BROKEN 0 · Spec: harness/version-and-contract-integrity.md — one truth about the version and the contract; the runtime check and the version guard are built, the guards that excuse and the app's hand-built paths are left
- `code-organization` — track builder-speed · GAP 13 · BROKEN 0 · Spec: harness/code-organization.md — folders, names, dead code and size limits, worked beside the one-path removals
- `xcode-build-configs` — tier 7 · GAP 6 · BROKEN 0 · Spec: testing/xcode-build-configs.md — build, test and run config invariants (to convert: no Build order)
- `ui-testing-strategy` — tier 7 · GAP 9 · BROKEN 0 · Spec: testing/ui-testing-strategy.md — (existing line 46 gains its Spec; to convert)
- `ui-test-harness` — tier 7 · GAP 8 · BROKEN 1 · Spec: testing/ui-test-harness.md — (existing line 47 gains its Spec; product, not harness; to convert)
- `release-and-versioning` — tier 7 · GAP 16 · BROKEN 0 · Spec: harness/release-and-versioning.md · Also: release/platform-floor-and-ci.md — (existing line 48 gains its Spec and its Also; converted, 14 steps)
- `release-channels` — tier 7 · GAP 3 · BROKEN 0 · Spec: harness/release-channels-and-feature-tiers.md — one app, channels and feature tiers (27 [MISSING] to retag; to convert)
- `docs-citations-bibliography` — tier 7 · GAP 1 · BROKEN 0 · Spec: docs/docs-citations-bibliography.md — one bibliography crediting what Fichero builds on (8 [MISSING] to retag; to convert)
- `ai-settings` — tier 7 · GAP 59 · BROKEN 13 · Spec: ai/ai-settings.md · Also: ai/local-runtimes.md, ai/where-models-run.md — (existing line 42 gains its specs; ai-settings.md and where-models-run.md to convert)
- `remote-compute` — tier 7 · GAP 213 · BROKEN 1 · Spec: compute/remote-compute.md · Also: compute/jobs-and-fine-tuning.md, compute/targets-and-connection.md, compute/transfer-and-results.md, compute/training-and-evaluation.md, compute/distillation.md, compute/hpc-runner-acenet.md, compute/linux-server-image.md, compute/recipe-steps-at-scale.md — (existing line 43 gains its specs; the umbrella's Build order has no steps yet, and four slices have none)
- `export-pipeline` — tier 7 · GAP 53 · BROKEN 0 · Spec: export/open-standards-profile.md · Also: export/public-site.md — (existing line 44 gains its specs; public-site's milestone line moves here, as no public-site milestone exists)
- `historical-text-normalization` — tier 7 · GAP 13 · BROKEN 0 · Spec: source/historical-text-normalization.md — (existing line 45 gains its Spec; to convert)

## Milestones in this lane's scope

| Milestone | Open/closed | the build order (the GitHub Project's milestones; snapshot `milestones.txt`) | Spec | Lane | Decision |
|---|---|---|---|---|---|
| Builder | 94/78 | standing, line 50 | harness/building-fichero-locally.md (builder format) | builder-speed track | stays |
| test-environment-contract | 27/11 | standing, line 49 | testing/test-environment-contract.md (no Build order) | builder-speed track | convert |
| code-organization | 2/4 | not in it | harness/code-organization.md (builder format) | no lane known | place: track builder-speed |
| version-and-contract-integrity | 3/6 | not in it | harness/version-and-contract-integrity.md (converted this landing) | no lane known | place: tier 7 |
| release-and-versioning | 12/2 | in order, line 48, no Spec | harness/release-and-versioning.md (converted this landing; platform-floor-and-ci folded in) | no lane known | add Spec |
| release-channels | 6/0 | not in it | harness/release-channels-and-feature-tiers.md (no Build order) | no lane known | place: tier 7, convert |
| xcode-build-configs | 4/0 | not in it | testing/xcode-build-configs.md (no Build order) | no lane known | place: tier 7, convert |
| ui-testing-strategy | 22/0 | in order, line 46, no Spec | testing/ui-testing-strategy.md (no Build order) | no lane known | add Spec, convert |
| ui-test-harness | 16/8 | in order, line 47, no Spec | testing/ui-test-harness.md (no Build order) | no lane known | add Spec, convert |
| docs-citations-bibliography | 6/0 | not in it | docs/docs-citations-bibliography.md (no Build order) | no lane known | place: tier 7, convert |
| ai-settings | 46/32 | in order, line 42, no Spec | ai/ai-settings.md (no Build order) | no lane known | add Spec, convert |
| remote-compute | 47/13 | in order, line 43, no Spec | compute/remote-compute.md (Build order without steps) | no lane known | add Spec, convert |
| export-pipeline | 15/6 | in order, line 44, no Spec | export/open-standards-profile.md (builder format) | no lane known | add Spec |
| historical-text-normalization | 19/8 | in order, line 45, no Spec | source/historical-text-normalization.md (no Build order) | no lane known | add Spec, convert |
| workflows | 53/349 | in order, line 16 | ui/workflows.md (builder format) | no lane known | stays |
| workflow-node-config | 12/0 | in order, line 15 | ui/workflow-node-config.md (no Build order) | no lane known | convert |
| recipe-designer | 93/26 | in order, line 14 | line says source/wide-onboarding.md; the milestone says source/recipe-designer.md | no lane known | to settle in its landing |
| Next release | 64/49 | parked | none | none | retire: each issue to its owning milestone, then close |
| cand 16 | 12/11 | parked | none | none | retire: each issue to its owning milestone, then close |
| github-hygiene | 0/0 | not in it | none (AGENTS.md and the template) | none | retire: Builder § E0 owns it; close with that comment |

## Spec decisions (the specs in scope that the build order (the GitHub Project's milestones; snapshot `milestones.txt`) does not name)

| Spec | Decision |
|---|---|
| harness/agent-profiles.md, builder-console.md, builder-mac-app.md, deterministic-conductor.md, dev-orchestration-harness.md, dev-workflows.md, git-worktree-workflow.md, performance-sweep-REVIEW.md, spec-pipeline.md | old: SUPERSEDED 2026-11-18 by harness/building-fichero-locally.md, behaviours already moved (each file's own header) |
| harness/code-organization.md | in the plan: code-organization |
| harness/version-and-contract-integrity.md | in the plan: version-and-contract-integrity (converted) |
| harness/surfaces-from-openapi.md | in the plan: the spec for the generated MCP and CLI; its milestone (the parked bucket `SwiftUI/Engine - OpenAPI`) moves to version-and-contract-integrity as an Also, when it is converted |
| harness/github-ci.md | in the plan: its milestone `harness` does not exist; it goes to Builder as an Also, when it is converted |
| harness/release-and-versioning.md, harness/release-channels-and-feature-tiers.md | in the plan: their own milestones |
| release/platform-floor-and-ci.md | in the plan: its milestone `platform-floor-and-ci` does not exist; it goes to release-and-versioning as an Also (builder format already) |
| testing/ui-test-harness.md, testing/ui-testing-strategy.md, testing/xcode-build-configs.md | in the plan: their own milestones |
| transport/ios-sign-in.md, transport/multiuser-always-on.md | in the plan: Also on the `Sharing & Pairing — Dead-Simple UX` line (their milestone line); multiuser-always-on to convert |
| transport/library-sharing.md | folded: a pointer to its new home since 2026-12-01 |
| compute/* (9 files) | in the plan: remote-compute (ACENet and HF were folded into it, owner 2026-11-18) |
| ai/ai-settings.md, ai/local-runtimes.md, ai/where-models-run.md | in the plan: ai-settings |
| export/open-standards-profile.md, export/public-site.md | in the plan: export-pipeline |
| docs/docs-citations-bibliography.md | in the plan: docs-citations-bibliography |

## Landings

1. (this one) version-and-contract-integrity converted and triaged (`issue-verdicts-rest-1.jsonl`); this file.
2. next: release-and-versioning with release/platform-floor-and-ci; then the testing three; then ai-settings; then
   remote-compute; then export-pipeline; then Next release and cand 16 retired, issue by issue.
