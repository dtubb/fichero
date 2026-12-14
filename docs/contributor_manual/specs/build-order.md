# Build order — which milestone the harness works, top to bottom

> Read by `builder milestone` and `builder queue` (spec `harness/issues-and-labels.md`). The harness briefs only the
> first milestone here that still has open issues, unless a person passes `--milestone`. The owner edits this file;
> `builder triage --order` proposes changes as a diff, never writes it.
>
> **Status: PROPOSED 2026-11-01 — the first four lines are tonight's order; everything below "Then" is the
> manager's guess for the owner to reorder.**

## In order

1. `dev-workflows` — the harness itself; runs beside the product lane, built by hand by the harness builder. Its next items, after the Monday 2026-11-09 build: the iOS simulator build guard (#6390: the iOS app and the Swift test target, with build-for-testing, build once a day or every N landings, never per item; the owner tests the phone), the digest (status-digest.md), then #6389 (enforce do-not-invent-APIs: review rule, brief line, presubmit list of new routes/actions/schemas), then the per-item ledger #6379, then #6387 (daily usage and cost per role and model, priced per plan and provider, on that ledger and digest), then #6388 (the console on a phone over Tailscale: tailnet-only via `tailscale serve`, READ-ONLY (owner 2026-11-07 21:30: no alert actions from the page), clearer status and the cost view; loopback stays the default, no funnel, no public bind). Spec: harness/dev-workflows.md
2. `image-enhancement` — the one product lane tonight (Step 1.1 landed first). Spec: source/image-enhancement.md
3. `Sharing & Pairing — Dead-Simple UX` — spec APPROVED with 27 steps; rename the milestone to `sharing-two-macs` when triage runs. Spec: source/sharing-two-macs.md
4. `recipe-designer` — wide onboarding; the recipe phases R1–R5 go into its build order first. Spec: source/wide-onboarding.md
5. `HF` — remote compute, part 1 (manager 2026-11-07 20:13 for the owner): after the four above, never beside them. Hugging Face Jobs runs a whole workflow or any one step remotely (#6173, a recipe-designer issue built here) and fine-tunes (#5398; #5717, #5976). Build the approved scale spec's steps 1–3 first (multi-step stage, cloud batch, HF Jobs); the fine-tune slice (#5240) is spec-writer work after the Recipe Designer specs. Its acceptance: label a sample with Gemini, distil a small model on HF Jobs from those labels, run the rest of the corpus on it, never rerunning a pass. First targets: distil Kraken, then YOLO trained on enhanced images. Spec: compute/recipe-steps-at-scale.md
6. `ACENet` — remote compute, part 2, after `HF`: the Slurm route on Rorqual (#5457) and Activity's far side (#5740); the scale spec's step 4 with hpc-runner-acenet.md. Spec: compute/recipe-steps-at-scale.md

## Then (unordered until the owner orders them)

- `recipes-run`, `activity`, `workflows`, `workflow-node-config` — running things and watching them
- `source-model`, `importer`, `undo-trash-rollback` — the data model and getting material in
- `panes-workspaces`, `modes-to-panes`, `library-view-modes`, `sidebar-crud`, `menus-and-commands`, `preview-surface`, `reader-view` — the shell
- `kg-tables`, `kg-readable-representation`, `kg-entity-inspector`, `kg-enrichment`, `search`, `explore`, `research` — knowledge and finding
- `ai-settings`, `remote-compute` (its rest, after `HF` and `ACENet`), `transport-http-uds`, `engine-startup-lifecycle`, `audited-action-layer`, `observable-data-layer` — engine and providers
- `export-pipeline`, `historical-text-normalization` — output
- `test-environment-contract`, `ui-testing-strategy`, `ui-test-harness`, `release-and-versioning` — testing and release

## Parked

- `Next release` (98 issues) and `cand 16` (18) — grab-bags, not specs: triage files each issue into its spec's milestone and these close.
- `Bugs - Testing - Lint - *`, `Performance - *`, `Lint - Structural Debt - *` — ops buckets, worked by bug and priority, never as a lane.
