# Release Channels & Feature Tiers — Design Spec (#5299)

> Milestone: release-channels
> Manual: TBD — the user manual must explain the Update channel choice in Settings › General: what
> each channel shows, what it receives, and that a channel change never installs an older build.
>
> Design-led. **Status: DRAFT — awaiting the design lead's rulings before tests or code.**
> Written 2026-09-30 from the files themselves (every claim in "How it works today" was read from
> the cited file that day). Companion to [`release-and-versioning.md`](release-and-versioning.md),
> which owns version stamps, the release lane's steps and `release.update.*`. This spec owns
> WHICH build a person runs, WHICH features it shows, and WHICH updates it is offered.
> SPEC issue #5299. Behaviors cite #5287, the defect that started this, until each gets its own.

## Intent (the design)

Today Fichero is built once per feature tier: a Dev build, an Alpha build, a Beta build, a Release
build, each a separate Xcode configuration, and two of them leave the lane as separate disk images.
The tier a person sees is decided when the binary is compiled. A tier nobody runs rots unseen:
#5287 is a Release build that shows a workflow bar and can never load a workflow.

The direction (design lead, 2026-09-30): **one app, and a choice inside it.** Settings › General
carries "Check for updates automatically" and an **Update channel** popup (Release, Beta, Alpha,
Dev), the way Jetty Pro and most Sparkle apps offer Release and Beta. The channel decides two
things together: which features the app shows, and which published builds it is offered. There is
one disk image to build, sign, notarize, test and publish.

The surface lives in `features.yaml` (the tier of each feature), `FeatureManager` (the rule),
`SparkleUpdater` (the channel), `GeneralSettingsView` (the control), the engine's tiered route
registration in `api/main.py`, and `scripts/release-all.sh` with its helpers.

## Prior art / best practices (don't invent from scratch)

- **Sparkle channels** are the established mechanism and are already in use here. An appcast item
  with no `<sparkle:channel>` is offered to everyone; an item tagged with a channel is offered only
  to apps whose `SPUUpdaterDelegate.allowedChannels(for:)` contains it. One feed, many channels.
  We adopt this unchanged and widen it from two channels to four.
- **Sparkle never installs an older build.** It compares `CFBundleVersion` and offers only a
  higher one. Moving to a more stable channel therefore waits for that channel to catch up. Every
  app with a Release/Beta popup behaves this way (Jetty Pro, Transmit, BBEdit previews, iTerm2
  "beta updates"). We adopt it, and it is also what protects a library: an older binary never
  opens a library a newer one has migrated.
- **Feature flags resolved at run time from one binary** is the ordinary practice (Chrome and
  Firefox channels ship one code base; Xcode and Safari Technology Preview are the counter-example
  of separate binaries). The Swift side here is already run-time: every feature's code is in every
  configuration; the tier is one string read from `Info.plist` at launch.
- **The Mac App Store and TestFlight are Apple's channels.** An App Store build may not carry a
  self-updater and cannot change where its updates come from. TestFlight is the App Store's beta.
  We do not reinvent a channel switch there.
- What we deliberately do differently: the channel also selects the visible feature set. Most
  apps' channels differ only in build freshness. Here the same build serves every channel, so
  the feature set is the main thing a channel changes.

## How it works today (2026-09-30)

### Builds

- One Mac app target, `Fichero`, bundle id `app.fichero.fichero` in every configuration. Five
  build configurations, each baking a tier into `Info.plist` key `FicheroFeatureTier`
  (`fichero/fichero/Info.plist:33`, from build setting `FICHERO_FEATURE_TIER`):

  | Scheme | Configuration | Tier | Sandbox | Engine | Optimised |
  |---|---|---|---|---|---|
  | Fichero (Dev Local) | Debug | dev | no | external (the app starts it when none answers, #7104) | no |
  | Fichero (Dev Embedded) | Dev Embedded | dev | yes | embedded | no (`-Onone`) |
  | Fichero (Alpha Embedded) | Alpha Embedded | alpha | yes | embedded | yes |
  | Fichero (Beta Embedded) | Beta Embedded | beta | yes | embedded | yes |
  | Fichero (Release Embedded) | Release | release | yes | embedded | yes |

  The release scripts override optimisation for whatever they package (`scripts/build-release.sh`),
  so a shipped Dev disk image is optimised even though the Dev Embedded configuration is not.
- A sixth scheme, `Fichero (App Store)`, points at a target that is not in the project (#5121,
  #4912). `FicheroAppStore.entitlements` and `FicheroEngineAppStore.entitlements` exist and are
  referenced by nothing.
- No iOS scheme is checked in. `scripts/tier_build_map.sh` names iOS schemes and configurations
  (`Fichero (Release Local iOS)`, `Release Local`, `Beta`, `Alpha`) that do not exist in the project.

### Feature tiers

- `features.yaml` lists 54 features, each with one tier: dev (1), alpha (2), beta (3),
  release (4). `scripts/gen_feature_tiers.py` writes the Swift map, the Python map and
  `docs/reference_manual/features.md`. `scripts/check_features_freshness.py` holds them equal.
- **The rule:** a feature is visible when its tier's rank is at or above the build's
  (`FeatureManager.isVisible`, `FeatureManager+Accessors.swift:96`). A Dev build sees all 54; a
  Release build sees only the release-tier ones.
- **The build's tier is resolved once at launch:** `Info.plist`, then the environment variable
  `FICHERO_FEATURE_TIER` only if the plist value is unusable, then `release` (fail closed).
  `testTierOverride` is the only other seam and nothing in the app sets it.
- **There is no run-time or user-facing switch.** `allFeaturesEnabled` and the per-feature
  `fichero.features.*` defaults are ANDed with the tier and cannot raise it; no Settings control
  binds to either.
- **The engine has the same tiers.** The app passes its tier to the engine it spawns
  (`EmbeddedBackendService+Spawn.swift:331`). The engine registers its 21 gated route groups once,
  at import, for that tier, and answers a hidden group with 404 `feature_tier_gated`
  (`api/main.py`, `feature_tiers_generated.py`). Unset, the engine defaults to `release`; the
  developer start script defaults to `dev`.
- **What a Release build lacks.** The release tier holds library, reader, ingest, search,
  run-on-selection and the two canvas renderers. It does not hold workflows, providers, activity,
  batches, the workflow file tools, the knowledge graph, curation, or the Settings General tab.
  A Release build therefore cannot transcribe a page, and cannot show the pane this spec puts the
  channel control in.

### Updates

- Sparkle is linked into the one app target, so every configuration carries it. One feed:
  `https://tubb.ca/apps/fichero/appcast.xml`. One signing key.
- **One feed, two channels** (ruling of 2026-08-25): public items carry no channel; dev items carry
  `<sparkle:channel>dev</sparkle:channel>`. A Dev-tier build allows the `dev` channel; Alpha, Beta
  and Release builds allow none and see only the public items (`SparkleUpdater.swift:32`). The
  channel is captured once at launch from the baked tier.
- Settings › General already has a Software Update section: two toggles (check automatically,
  download and install automatically), the version, and Check Now. The File menu has Check for
  Updates. There is no channel control.

### The release lane

- `scripts/release-all.sh` with no flag is a **dev release** (owner 2026-11-17: only push dev by
  default): one dev-tier disk image, built as `Fichero.dmg` and posted as `Fichero-dev.dmg` (owner 2026-11-18:
  only the dev build is posted; the appcast, the release text and the site's download links name it), on the `dev` channel only
  (`FICHERO_RELEASE_CHANNEL=dev`, never the channel-less public item) as a GitHub **pre-release**,
  never Latest, with no site deploy. TestFlight archives the dev tier.
- `--public` publishes that **same dev image** as the public download (owner 2026-11-17: there is no
  public non-dev DMG): GitHub Latest, the public appcast item and the site deploy. It changes how the
  image is published, never what is built. `scripts/publish-release.sh` passes its arguments on, so
  `publish-release.sh --public` is the hand route for the same. `--tier <t>` builds one image of that
  tier; no default run builds the alpha image.
- `scripts/tier_build_map.sh` maps a tier to a scheme and configuration. Each image is built,
  re-signed, notarized and stapled separately.
- `--github` publishes: the GitHub release, the Sparkle signature, the appcast items (public, and
  `dev` when the dev image exists) through `scripts/appcast_upsert.py`, then the site deploy.
- No default run builds a Beta or a Release image. Nothing anyone installs is at those tiers.

## Where the code and the write-ups disagree

Read from the files on 2026-09-30. Each line is a defect of its own; the ones this design
removes are marked (design).

**The tiers and what ships**
1. Workflows are `beta`; the Release configuration is `release`; the workflow bar is not gated, so
   a Release build shows an empty bar that blames the selection (#5287). (design)
2. `FeatureManager.resetToV001()` turns on 22 features that the tier then hides in a Release
   build (nine beta, twelve alpha, one dev). `AGENTS.md` says what ships is decided by
   `resetToV001()`; the code ANDs it with the tier. `FeatureManagerTests
   .testV001DefaultsDisableOffTierSurfaces` is skipped on exactly this (#3917, #252), and its skip
   message calls five surfaces beta when only one of them (batches) is. (design)
3. `docs/contributor_manual/feature-tiers.md` defines alpha as the maintainer's review queue, beta
   as tester-facing and release as publicly shipped. The lane's public download is alpha, and
   TestFlight is dev. The same page says the app defaults to `.dev` when the tier is
   unresolvable; the code returns `.release`. Its two line references are stale.
4. `scripts/release-all.sh` calls the public image alpha in three places and beta in three others;
   `build-release-dmg.sh` says beta; `create-github-release.sh` says alpha.
5. The release-size ratchet runs only when a beta or release image was built
   (`release-all.sh:496`). The default run builds dev and alpha, so the ratchet never runs in the
   lane. (design)
6. Comments in `api/main.py` say the knowledge-graph routes were promoted to core and that
   research, integrations, MCP servers, schedules, triggers and IIIF were promoted to release. The
   generated map has them at beta, dev and alpha.
7. `architecture/fichero-server/overview.md` and `architecture-overview.md` describe two tiers.
   There are four.

**Targets, schemes, scripts**
8. The App Store scheme has no target (#5121). `tier_build_map.sh` and `release-all.sh` depend on
   it for Mac TestFlight, and `tier_build_map.sh` picks Dev/Alpha/Beta Embedded configurations for
   a scheme whose every action uses Release.
9. The iOS schemes and configurations `tier_build_map.sh` names do not exist.
10. `release-all.sh` calls `scripts/wait-testflight-processing.py`; the file does not exist.
11. Two names for one compile flag: `FicheroApp.swift` hides Check for Updates behind
    `!APP_STORE`; the engine code and both guards use `FICHERO_APP_STORE`. The project defines
    neither.
12. `create-github-release.sh`, `nightly-release.sh` and `smoke-release-embedded-backend.sh`
    hard-code `Products/Release/Fichero.app`; the default lane builds under `Dev Embedded` and
    `Alpha Embedded`. (design)
13. `create-github-release.sh` says the appcast step only commits and that pushing the site is the
    maintainer's step; `release-all.sh --github` then runs `deploy-site.sh`, which pushes.
    `release-and-versioning.md` says the lane does not self-publish.

**Sparkle**
14. `SparkleUpdater.swift` and `GeneralSettingsView.swift` say Xcode runs carry no feed. Debug and
    Dev Embedded both set the feed URL, so the Software Update section shows in them.
15. `SparkleLinkageTests` is titled as proving Sparkle is linked only where it should be; it does
    not check the App Store exclusion the guard requires.

**Docs of the lane**
16. `release/release-lane.md` and `AGENTS.md` describe one disk image and never mention the second
    image, `--dev` or `--tier`. (design)
17. `AGENTS.md` and `guide/17-the-release-lane.md` say the image build stamps a `-beta` version;
    it does so only when `FICHERO_RELEASE_BETA=1`.
18. `specs/testing/xcode-build-configs.md` (APPROVED) lists three scheme rows; there are five Mac
    schemes. `check_xcode_config_invariants.py` says it checks App Store configurations and
    does not.
19. Three entitlements files carry comments that are no longer true of the files they describe.

## Behaviors (the proposal)

Tags: [OK] built · [PARTIAL] partly built · [MISSING] not built. Nothing below is approved.

### One app

- `channel.one-shipping-binary` [MISSING] (#5287) — the lane builds ONE Mac disk image,
  `Fichero.dmg`. It is optimised, sandboxed and signed the same way whatever channel it is
  published to. While only the dev build ships it is posted as `Fichero-dev.dmg` (owner 2026-11-18); a separate
  Fichero-dev build and the per-tier Embedded configurations retire; `Debug`
  (Dev Local) stays for development and is never shipped.
- `channel.the-build-carries-a-default-channel` [PARTIAL] (#5287) — the binary's `Info.plist`
  names the channel a fresh install starts on. Today that key is the whole tier; it becomes only
  the default. The public download's default is Alpha until the design lead moves it.
- `channel.the-choice-is-in-settings` [MISSING] (#5287) — Settings › General › Software Update
  has an **Update channel** popup: Release, Beta, Alpha, Dev, in that order, under "Check for
  updates automatically". One line beneath says what the chosen channel is in plain words.
- `channel.the-choice-persists` [MISSING] (#5287) — the chosen channel is stored per user and
  survives updates. A stored value that is not one of the four falls back to the binary's default.
- `channel.the-settings-pane-is-in-every-channel` [MISSING] (#5287) — the General pane and the
  Software Update section are visible on every channel. A person on Release can always reach the
  control that changes it. (Today the General tab is a beta feature.)

### What a channel shows

- `channel.features-follow-the-channel` [MISSING] (#5287) — the visible feature set is
  `features.yaml` read against the chosen channel, by the existing rank rule. No second rule.
- `channel.a-change-takes-effect-on-relaunch` [MISSING] (#5287) — changing the channel does not
  re-draw the running app or restart a running engine. The pane says the change applies when
  Fichero next opens and offers Relaunch Now. Running work is never interrupted by a channel
  change. (Why: the tier is read on hot paths and resolved once; the engine registers its routes
  once at start.)
- `channel.the-engine-runs-at-the-apps-channel` [OK] — the app hands its tier to the engine it
  spawns. Unchanged, except that the value now comes from the chosen channel.
- `channel.release-is-a-whole-app` [MISSING] (#5287, #3917) — on the Release channel a person can
  import, transcribe, search and read, and can reach Settings. `features.yaml` is re-graded so
  that holds: workflows, providers, activity, batches, the workflow file tools, the Settings
  General tab and the library and search advanced views move to Release; the knowledge graph,
  curation and workflow chains stay at Beta (ruled 2026-10-04).
- `channel.an-empty-surface-names-the-channel` [PARTIAL] (#5287) — a surface that is present but
  empty because of the channel says so and names the channel that has it. The workflow bar's
  interim text is "Workflows are not in this build" (in the working tree, uncommitted).
- `channel.a-client-hides-what-the-host-does-not-serve` [GAP] (#5299) — an iPhone or a second Mac
  connected to another Mac's engine asks that engine which features it serves and hides the
  rest, even when its own channel is less stable; it never shows a surface that then reports a
  404. (Ruled 2026-10-04, open question 7.)
- `channel.feature-switches-are-internal` [GAP] (#5299) — the per-feature switches
  (`resetToV001`, `fichero.features.*`) stay as an internal gate with no UI; the chosen channel
  sets their defaults. (Ruled 2026-10-04, open question 8.)

### What a channel receives

- `channel.one-feed-four-channels` [PARTIAL] (#5287) — one appcast. A published build's item
  carries the least stable channel it has reached: `dev`, `alpha`, `beta`, or no tag for Release.
  Today only `dev` and no-tag exist.
- `channel.each-channel-sees-itself-and-the-more-stable` [MISSING] (#5287) — Release allows no
  channel; Beta allows `beta`; Alpha allows `alpha` and `beta`; Dev allows `dev`, `alpha` and
  `beta`. Everyone sees untagged (Release) builds.
- `channel.a-build-is-promoted-not-rebuilt` [MISSING] (#5287) — moving a build to a more stable
  channel re-tags its one appcast item. The bytes, the build number and the signature do not
  change. A build has one item, never one per channel.
- `channel.no-downgrade` [OK] — a channel change never installs a lower build number. Moving to a
  more stable channel keeps the installed build and hides the features; the next update is the
  first build on that channel with a higher number. (Sparkle's own rule; the spec relies on it
  and the pane says it.)
- `channel.a-less-stable-channel-checks-at-once` [MISSING] (#5287) — after a move to a less
  stable channel, the next update check uses the new channel without a relaunch.
- `channel.installed-builds-carry-over` [MISSING] (#5287) — the alpha and dev builds already
  installed only see untagged and `dev` items. The first single build is published once untagged
  so both can reach it; after that update each install is on its binary's default channel.

### The channel in the app (master plan 2026-11-28, section 2.3)

Six lines the plan found missing here. They join the popup, Relaunch Now, the empty surface that names its channel
and the client that hides what its host does not serve, above.

- `channel.ux.about-shows-the-channel` [MISSING] (#5299) — the About window shows the channel and the build beside
  the version, as "2026.12.20 (812) — Beta", with a link that opens Settings › General at the Update channel popup.
- `channel.ux.a-badge-below-release` [MISSING] (#5299) — a feature below Release that is shown because the person
  chose a wider channel carries a small "Alpha" or "Beta" capsule: on its window title, its sidebar section, its
  Settings tab, its menu item, and on a step's or a tool's row in a recipe. It is one shared view with one
  accessibility id. A Release feature carries none, on any channel.
- `channel.ux.whats-in-this-channel` [MISSING] (#5299) — under the popup, "What's in this channel…" opens the
  generated feature list (`docs/reference_manual/features.md`'s source) filtered to the channel chosen in the popup,
  so a person sees what a switch adds before making it.
- `channel.ux.opting-in-is-one-alert` [MISSING] (#5299) — the first time a person chooses Alpha or Dev, one alert
  says what may break, that a library is never opened by an older build, and that moving back waits for the more
  stable channel to catch up (`channel.no-downgrade`). Cancel leaves the channel as it was. It is not shown again
  for a channel already accepted.
- `channel.ux.feature-tiers-for-developers` [MISSING] (#5299) — on the Dev channel only, the Debug menu has "Feature
  Tiers…": every feature with its tier, its internal switch, and the engine's answer for its route, and an override
  that runs this launch as another channel ("as Release") for testing. The override lasts one launch and is never
  stored.
- `channel.ux.a-hidden-feature-reached-by-a-link` [MISSING] (#5299) — a feature the channel hides that is reached
  anyway (a saved pane, a recipe step, an MCP call) says which channel has it. It is never a blank pane and never a
  raw 404 shown to the person.

### Steps and tools carry tiers (roadmap question 13, answered yes 2026-11-28; master plan section 2.2)

Today neither registry carries a tier: `recipes/jobs.py` (`Job`) has `since` and `needs_a_model`; `workflows/types.py`
(`ToolDef`) has `category`; tools are gated only in groups, by `features.yaml` rows such as "Workflow tools audio"
read in Swift, so the engine and the MCP list every tool whatever the channel.

- `channel.steps.a-job-carries-a-tier` [MISSING] (#5299) — every recipe job is registered with a tier, read from a
  `steps:` section of `features.yaml`. Registering a job with no tier is refused, the way a job with no
  `needs_a_model` is refused today.
- `channel.tools.a-tool-carries-a-tier` [MISSING] (#5299) — every tool definition carries a tier, read from a
  `tools:` section of `features.yaml`. The generated Swift map, Python map and feature page list steps and tools
  from that one file.
- `channel.steps.one-filter-for-every-list` [MISSING] (#5299) — the job registry's list (`all_jobs()`) and the tool
  registry's reads take the running tier and leave out what is below it. Set Up, the Recipes window, the run sheets,
  the Run Step menus and the MCP's tool list all read through that one filter, so they show the same set.
- `channel.steps.shown-with-a-badge-on-wider-channels` [MISSING] (#5299) — on a channel that shows a step or a tool
  below Release, its row carries the badge of `channel.ux.a-badge-below-release`.
- `channel.steps.check-recipe-reports-and-never-rewrites` [MISSING] (#5299) — `check_recipe` never deletes or
  rewrites a recipe because of a tier. For a step whose job is below the channel it adds one sentence, in the style
  it uses for an unknown job: "step 4 (Find Words) is an Alpha step; this copy is on Beta. Choose Alpha in Settings
  › General, or remove the step."
- `channel.steps.start-skips-a-hidden-step` [MISSING] (#5299) — Start skips a step whose job is below the channel,
  with the reason on its row (as it skips a step that has no model), and the unmet-inputs check then names any later
  step that needed its output. Results a hidden step made earlier stay visible.

First tiers (the plan's 2.2, with roadmap question 23: Find Words Beta at 1.0, characters Alpha, strokes after 1.0):

| Tier when the sections are first written | Steps and tools |
|---|---|
| Beta-bound (Alpha at Alpha 1, with their areas) | `find-regions`, `find-lines`, `read-a-line`, `read-a-page`, `correct`, `put-in-order`, `leave-out`, `prepare-the-image`, `export` |
| Alpha | Find Words (when it becomes a step, Phase 2) |
| Dev | `find-signs`, `identify-signs`, `trace-a-drawing`, `transcribe-speech`, `find-a-tables-cells`, `refine-shapes`, the character and stroke cuts |

The plan's 2.2 also proposes grading a model by measurement ("measured on your pages", "measured by its maker",
"unmeasured"), with Release proposing only the first two as a default. That is not a tier and was not part of the
answer to question 13; it is not specified here.

### The `features.yaml` moves to make in Phase 1 (roadmap question 12, answered yes 2026-11-28)

`features.yaml` has 56 rows on 2026-11-29 (7 release, 11 beta, 23 alpha, 15 dev). The Phase 1 `channels` lane makes
these changes, regenerates with `scripts/gen_feature_tiers.py`, and `scripts/check_features_freshness.py` holds the
outputs equal.

1. **The 2026-10-04 moves, never applied** (`channel.release-is-a-whole-app`). Beta to Release: `workflows`,
   `providers`, `activity`, `batches`, `workflowToolsFiles`, `settingsGeneralTab`, `libraryAdvancedViews`,
   `searchAdvancedViews`. Staying at Beta: `knowledgeGraph`, `curation`, `workflowChains`.
2. **New rows for the areas that have none**, each at the tier the master plan's section 2 gives it at Alpha 1:

   | Area (new row) | Tier at Alpha 1 | Then |
   |---|---|---|
   | Source pane and segment editor (regions, lines) | alpha | Beta at Beta 1, Release at 1.0 |
   | Recipe runner (run, stop, resume, one step on a selection) | alpha | Beta at Beta 1, Release at 1.0 |
   | Cloud permission and caps | alpha | Beta at Beta 1, Release at 1.0 |
   | Image enhancement / prepare | dev | Alpha at Beta 1 |
   | Recipes window | dev | Alpha at Beta 1 |
   | Models & Cluster window, the finder | dev | Alpha at Beta 1 |
   | Compare on your pages (Set Up's is `wideSetUp`, which stays dev) | dev | Alpha at Beta 1 |
   | Export and round trip | dev | Alpha at Beta 2 |
   | Training on this Mac | dev | Alpha at Beta 2, Beta at Beta 3 |
   | Training on Hugging Face Jobs (roadmap question 25) | dev | Alpha at Beta 2, Beta at Beta 3 (proposed) |
   | Training on a cluster (roadmap question 25) | dev | Alpha at Beta 3 (proposed) |
   | Sharing two Macs (roadmap question 27) | dev | Alpha at Beta 2, Beta at Beta 3 |
   | Find Words | dev | Alpha at Beta 1, Beta at Beta 3 |
   | Character boxes | dev | Alpha at Beta 3 |
   | Canvas organise | dev | after 1.0 |

   The Research window has a row already (`research`, dev); it stays dev until Phase 5 makes it alpha (roadmap
   question 28).
3. **Not in Phase 1:** the `steps:` and `tools:` sections (above) are written in Phase 2 with the vocabulary step,
   when Find Words becomes a step.

One conflict for the owner, not settled here: move 1 puts `activity`, `workflows` and `batches` at Release, as ruled
on 2026-10-04 so that a Release build is a whole app, while the master plan's section 2 has Activity and the runner
climb from Alpha at Alpha 1 to Release only at 1.0. Recommended: the ruled moves stand for the existing rows, and
the ladder governs the new rows; the graduation guard (the plan's section 10, step 7) then applies to every later
raise.

### App Store, TestFlight, iOS

- `channel.app-store-has-no-channel` [MISSING] (#5121) — the Mac App Store build links no Sparkle,
  shows no Software Update section and no channel popup, and ignores a stored channel. Its
  features are its baked tier (Release, fixed; ruled 2026-10-04). Apple delivers its updates;
  TestFlight is its beta.
- `channel.app-store-target-builds` [GAP] (#4988, #5068) — the Mac App Store target is back in
  the project: the `Fichero (App Store)` scheme builds, and `check_mac_app_store_target` and the
  App Store entitlements guardrails stay and pass. (Ruled 2026-10-04; answers #4912.)
- `channel.ios-is-baked` [PARTIAL] (#5287) — iPhone and iPad builds have no updater and no popup.
  Their tier is the one baked at archive time.

### The lane

- `channel.the-lane-publishes-to-a-channel` [MISSING] (#5287) — `release-all.sh` builds the one
  image and, when told to publish, takes the channel to publish to. The standing rule holds: the
  notarized image goes to the maintainer first, and publishing is a separate step after his verdict.
- `channel.promotion-is-one-command` [MISSING] (#5287) — promoting a published build to a more
  stable channel is one script that edits the appcast item and nothing else.
- `channel.the-size-ratchet-runs-on-the-one-image` [MISSING] (#5287) — the release-size ratchet
  measures the image the lane built, on every run.

## Release notes

Behaviour of `scripts/release_guard.py auto-notes`, which `release-all.sh` runs before the docs gate (owner 2026-11-18: the
hand-written notes of v2026.11.17 read far better than the commit-subject list of v2026.11.18).

- `release-notes.range` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_notes_are_made_from_the_record_grouped_by_milestone`) — the range is the previous release tag up to the release commit.
- `release-notes.read-the-record` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_notes_are_made_from_the_record_grouped_by_milestone`) — each commit in the range gives its subject, the issue numbers (`#N`) in its subject
  and body, and its `Behaviour: <id>` and `Spec-change:` trailers.
- `release-notes.issues-from-github` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_issue_reader_batches_one_query_caches_closed_issues_and_offline_is_none` and `test_offline_the_notes_say_the_issues_were_not_read_and_keep_the_commits`) — each issue's title, milestone, state and labels are read on the release machine
  through GitHub's CLI in one batched query, cached by issue. Offline, the notes say "issues not read" and the release goes on.
- `release-notes.grouped-by-milestone` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_milestones_without_a_build_order_go_by_commit_count_and_the_order_is_read_from_the_list`) — one `###` section per milestone (the milestone's title, in the order of
  the build order (the GitHub Project's milestones; snapshot `milestones.txt`) when it names the milestone, else by commit count), inside the version's `##` section so the section parsers
  keep reading one version section. One plain line per closed issue: the issue title and its number, no state suffix. A commit with no
  issue goes under "Other changes" as one plain line, "Fixed:" (fix), "New:" (feat), "Improved:" (perf), "Changed:" otherwise.
- `release-notes.only-landed` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_builder_work_is_one_count_line_and_an_open_milestone_is_progress_not_a_change`) — an issue still open is never listed as a change; it counts toward its milestone's progress only.
- `release-notes.still-being-worked-on` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_builder_work_is_one_count_line_and_an_open_milestone_is_progress_not_a_change`) — a "Still being worked on" section at the end has one line per milestone with open issues in the range, `N of M done`, never one line per issue.
- `release-notes.builder-count` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_builder_work_is_one_count_line_and_an_open_milestone_is_progress_not_a_change`) — builder, harness, CI and tests-only work (commit type `test` or `ci`, scope `builder`, `harness`, `ci`, `test` or `tests`; closed issues in the "Dev & Build Harness" milestone) is one line, "Builder and test improvements: N changes", not one line each.
- `release-notes.specs-section` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_notes_are_made_from_the_record_grouped_by_milestone`) — a "Specs" section lists each spec file changed in the range with the behaviours that
  became [OK] (the `Behaviour:` trailer ids whose line in that spec file is tagged [OK]) and the `Spec-change:` lines.
- `release-notes.whats-new` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_notes_are_made_from_the_record_grouped_by_milestone`) — on top, a "What's new" of up to five lines, one per milestone, written from the milestones with the most closed issues,
  with no model call and no ids, in plain words.
- `release-notes.test-this` [OK] (test: `tests/unit/scripts/test_release_guard.py::test_the_notes_are_made_from_the_record_grouped_by_milestone`) — a "Test this" list names the closed issues in the range that carry the `needs-your-test` label.
- `release-notes.one-text` [PARTIAL] (#6590, `tests/unit/scripts/test_release_guard.py::test_the_same_body_goes_to_the_notes_and_the_changelog_and_satisfies_the_docs_gate` and `test_hand_written_sections_are_never_touched`) — the same text goes to RELEASE_NOTES.md, CHANGELOG.md and the GitHub release body (which is
  rendered from RELEASE_NOTES.md). Hand-written text for the version in RELEASE_NOTES.md wins and is never touched.

## Alternative considered: a binary per channel behind one feed

Keep separate builds (today's shape) and let the popup choose which one Sparkle fetches.

- For: a Release binary cannot be switched to show unfinished features; each binary could differ
  in more than features.
- Against: four builds to notarize and test where there is time for one; on the 8 GB development
  Mac one clean build took 21 minutes. A channel change would replace the binary, which is a
  downgrade whenever the target channel is behind, and Sparkle does not do that. The tier
  nobody runs rots, which is how #5287 happened. The binaries do not in fact differ: all feature
  code is in all of them.

Recommendation: one binary.

## Test matrix

Tests are written after the rulings. This is what would pin the design.

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | stored channel beats the binary's default; an unknown value falls back; App Store ignores it; fail closed is still Release | `fichero/Tests/Unit/general/Models/UpdateChannelTests.swift` |
| Pure rule (Swift) | y | the allowed Sparkle channels for each of the four | same |
| Pure rule (Swift) | y | Release is a whole app: the named core features are visible on Release | `FeatureManagerTests.swift` (un-skip `testV001DefaultsDisableOffTierSurfaces`) |
| Availability (Swift) | y | the popup exists when Sparkle is available and not otherwise; General is reachable on every channel | `fichero/Tests/Unit/general/Views/Settings/…` hosting the real pane |
| Backend (pytest) | y | the engine's route set per tier after the re-grade | `fichero-server/tests/unit/api/test_feature_tier_routing.py` |
| Backend (pytest) | y | appcast promotion re-tags one item; four channels are not duplicates; build numbers stay monotonic | `tests/unit/scripts/test_appcast_upsert.py`, `test_check_sparkle_update_ready.py` |
| Backend (pytest) | y | the lane builds one image; the ratchet runs on it | `tests/unit/scripts/test_release_scripts.py` |
| Pure rule (Swift) | y | the badge a feature carries on each channel; none for a Release feature; About's channel text | UpdateChannelTests, the first row's file |
| Availability (Swift) | y | the opting-in alert shows once per channel; "Feature Tiers…" is in the Debug menu on Dev only; a hidden feature reached by a link names its channel | `fichero/Tests/Unit/general/Views/Settings/…` |
| Backend (pytest) | y | a job or a tool with no tier is refused; the one filter leaves out what is below the tier; `check_recipe`'s sentence; Start skips a hidden step and keeps its earlier results | a new engine unit test beside the recipes tests (to write) |
| MCP | y | the tool list leaves out a tool below the engine's tier; a call to one names the channel that has it | a new engine unit test beside the MCP tests (to write) |
| CLI | n | | |
| Click-around (XCUITest, Mac) | y | choose a channel, relaunch, a gated feature appears with its badge | `fichero/Tests/UI/…` |
| iPhone (iOS) | n | no control on iOS | |
| iPad | n | no control on iPad | |
| Load (#4634) | n | | |

Guards to change with it: `check_xcode_config_invariants.py` (one shipping configuration),
`check_mac_app_store_target.py` (unchanged in intent, still red until #5121),
`check_features_freshness.py` (unchanged).

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual: Settings › General, Update channel |
| Contributor | developer docs | y | `feature-tiers.md`, `guide/03-feature-tiers.md`, `guide/17-the-release-lane.md`, `release/release-lane.md`, `AGENTS.md`, this spec |
| AI / agent | MCP tool description | n | |
| Scripter | CLI `--help` | n | |
| Reference | capability/endpoint reference | y | `docs/reference_manual/features.md` (generated) |

## Preview harness

`UpdateChannelSettingsPreview`, beside the pure channel model: the Software Update section drawn
for each of the four channels and for the App Store case (section absent), from data, with no
updater running.

## Accessibility identifiers

- `settings.general.updateChannel` — the popup
- `settings.general.updateChannel.<release|beta|alpha|dev>` — each choice
- `settings.general.updateChannel.relaunch` — Relaunch Now
- `settings.general.checkForUpdatesAutomatically` — the existing toggle
- `settings.general.updateChannel.whatsInThisChannel` — "What's in this channel…"
- `feature.tierBadge` — the one badge view, wherever it is drawn
- `about.channelAndBuild` — the channel and build text in About
- `debug.featureTiers` — the Debug menu's "Feature Tiers…"

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `settings.general.updateChannel` | Update channel | Which builds Fichero is offered, and which features it shows | [MISSING] | [MISSING] |
| `settings.general.updateChannel.relaunch` | Relaunch Now | Reopen Fichero on the chosen channel | [MISSING] | [MISSING] |

## Decisions

- 2026-11-28 owner: q.8 Is 1.0 as defined in section 1, with teaching as badged Beta inside it? Answer: yes: 1.0 as section 1 defines it, teaching inside it as badged Beta. (moved from the questions list, #8514)
- 2026-11-28 owner: q.9 A public beta at Beta 1 (17 January)? Answer: yes: a public beta at Beta 1, announced on the site only; no wider notice until Beta 2. (moved from the questions list, #8514)
- 2026-11-28 owner: q.10 What does the public download default to from Alpha 1? Answer: follow the channel: Alpha until Beta 1, then Beta, then Release at 1.0 (the site stays on Dev until channels are switched on). (moved from the questions list, #8514)
- 2026-11-28 owner: q.12 Apply the 2026-10-04 tier moves and add the missing areas to `features.yaml` now? Answer: yes, in Phase 1. (moved from the questions list, #8514)
- 2026-11-28 owner: q.13 Do recipe steps and tools carry tiers, with `check_recipe` reporting and Start skipping a hidden step? Answer: yes (2.2): recipe steps and tools carry tiers; check_recipe reports them and Start skips a hidden step. (moved from the questions list, #8514)
- 2026-11-28 owner: q.30 The public roadmap on the site: themes and quarters, no dates? Answer: no public roadmap; it stays in the repo. (moved from the questions list, #8514)
- 2026-11-28 owner: q.site site Answer: the website keeps offering the Dev build for now, and changes once channels are switched on. (moved from the questions list, #8514)
- 2026-12-15 owner (#7819): Alpha 1 no longer stays on 20 December: it has no fixed date and ships when the first taxonomy and knowledge screens land. (moved from the master plan of 2026-11-28, §header, #8514)
- 2026-11-28 manager: 'In 1.0 as Beta' or 'as Alpha' means the area has passed that rung of the ladder by the 1.0 date and is in the 1.0 build, shown with its badge to a person who has chosen that channel; the Release channel of 1.0 shows the Release areas only. (moved from the master plan of 2026-11-28, §0 (note), #8514)
- 2026-10-04 owner (#5299): The ladder is Dev > Alpha > Beta > Release. Alpha: every behaviour in its 1.0 scope is built and the owner has done its end-to-end test once. Beta: spec lines in scope are [OK] with tests, no open P0/P1, manual chapter drafted, two weeks in Alpha without a data-loss bug. Release: two weeks in Beta with no new P1, manual chapter and one video published. (moved from the master plan of 2026-11-28, §1.1, #8514)
- 2026-11-28 owner: What 1.0 is: five workflows polished end to end (bring material in and organise it; set up and run a recipe locally first, cloud only with permission and a cap; correct the reading by segment; watch, stop and resume; find text and export in open formats), plus teaching (Beta, this Mac or Hugging Face Jobs; cluster Alpha), sharing two Macs (Beta) and the Research window (Alpha). Mac floor macOS 15, iOS floor 26. (moved from the master plan of 2026-11-28, §1.1, #8514)
- 2026-11-28 owner: Explicitly not in 1.0 (kept, hidden from Release, badged elsewhere): knowledge graph and its paragraph, people and lives, concepts and terms, reconstruct-the-record, research operations beyond the Research window, canvas organise, iPhone and iPad (TestFlight beta only), IIIF, recipe steps at scale on a cluster, App Store build, stroke boxes, audio and video tools, agents and automation, an Intel standalone build, a public roadmap, the builder as a product. (Knowledge graph, people and things superseded by the 2026-12-15 ruling.) (moved from the master plan of 2026-11-28, §1.1, #8514)
- 2026-11-28 manager: First step tiers: find-regions, find-lines, read-a-line, read-a-page, correct, put-in-order, leave-out, prepare-the-image, export Beta-bound; Find Words Alpha; find-signs, identify-signs, trace-a-drawing, transcribe-speech, find-a-tables-cells, refine-shapes, character and stroke cuts Dev. (moved from the master plan of 2026-11-28, §2.2, #8514)
- 2026-11-28 manager: Graduation guard: features.yaml may not raise an area to Beta while its spec has GAP or BROKEN lines in its declared 1.0 scope or an open P0/P1 in its milestone, nor to Release without two weeks at Beta. Release notes gain 'Graduated in this build' per channel. (moved from the master plan of 2026-11-28, §10, #8514)
- 2026-11-29 owner: Owner's answers of 2026-11-28 (questions 25, 27, 28): sharing between two Macs ships in 1.0 as Beta (question 27); the Research window as Alpha (28); training on this Mac, Hugging Face Jobs and a cluster (25). (moved from the old roadmap data, §header, #8514)
- 2026-11-29 owner: Question 30 (answered 2026-11-28): there is no public roadmap view (no `public:` key). (moved from the old roadmap data, §header, #8514)
- 2026-12-15 owner: Release Alpha 1 (Solid ground) exit: Open a folder of page photos, run Find Regions, Find Lines and Read on 200 pages, quit and relaunch mid-run and it resumes; watch Run, Step, File and Tool in Activity with no wrong spinner; fix lines in the segment editor and the edited lines re-read; pick Alpha in Settings and get the Alpha build. Alpha 1 ships when this exit holds AND the first taxonomy and knowledge screens are in the app; it has no date. (moved from the old roadmap data, §phase phase-1, #8514)
- 2026-12-15 owner (#7819): Release Alpha (Entities, things and places, beside the Alpha phases) exit: For Alpha 1 (no fixed date): open an entity and read its kinds in whose words, read and edit its card, read its paragraph, and decide a suggestion. For Alpha, on four of the six worked examples of kg/entities-things-and-places.md (a devotional image, a candlestick, a house, a person; the book and the archaeological find follow with their stages): open an entity of any kind and read its kinds in whose words, its categories and its card, every value one click from its segment; read its life and its chain with the gaps; see it on the map; find it from the search field and open the search as SPARQL; mark it sensitive, be asked before it leaves, and export it as RDF with its rights applied and the export audited. Also (the phase `things`, folded in): cut a run of inventory pages into entries, see each entry as a row of the kind's columns with its lines cited, export the table as a spreadsheet, and open an entity card for a person, a thing or a place whose fields the project's attributes define. (moved from the old roadmap data, §phase knowledge, #8514)
- undated owner: Release Beta 1 (One vocabulary, one loop) exit: Open the Recipes window, see this project's recipe as Steps, open a Step and see its Tool, change the Tool's model, run that one Step on a selection and see it in Activity under the same names; no screen says workflow or chain. (moved from the old roadmap data, §phase phase-2, #8514)
- undated owner: Release Beta 2 (Choose and compare) exit: On a new project Set Up proposes a recipe with a reason for each model; Compare on your pages runs two readers on five pages and shows CER where lines are corrected and says agreement, not accuracy, where not; Use This changes the step; the finder searches online for every model-running step's models and lists only those this Mac can run, measured or unmeasured; a library shared from one Mac opens on a second on the Alpha channel. (moved from the old roadmap data, §phase phase-3, #8514)
- 2026-12-19 owner: Release Beta 3 (Teach) exit: Correct 100 lines, press Fine-tune on Read in the Recipes window, a Kraken reader trains on this Mac and comes back as a card with held-out CER beside the reader it replaces, Use This swaps it and Undo swaps it back; the same training runs on Hugging Face Jobs, and on a cluster on the Alpha channel, and lands as the same card; press Distil on Names and on Modernize, pick a teacher, and a small local model comes back with its score beside the teacher's, taken by the same Use This and Undo; every other step that runs a model shows its measure and either its Distil or the one piece it still lacks; two Macs share a library on the Beta channel; search finds what it says; an export re-imports unchanged. The two added sentences (distil, every other step) follow question 54's recommended answer: entities and modernization at Beta 3, the other steps as each passes its gate. (moved from the old roadmap data, §phase phase-4, #8514)
- undated owner: Release 1.0 RC (A whole app) exit: On a clean Mac running macOS 15, download from the site on the Release channel and do Phases 1 to 4's exits with nothing badged, nothing empty and no Dev surface visible; on the Alpha channel the Research window opens, searches a library online and the owner has done its end-to-end test once. (moved from the old roadmap data, §phase phase-5, #8514)
- undated owner: After 1.0 exit: each area gets its own Beta. (moved from the old roadmap data, §phase after-1.0, #8514)
- undated owner: Documents each phase ships with: phase-1 manual your-first-project and correcting-a-page, video core-loop-private; phase-2 manual recipes-steps-and-tools and activity, article what-fichero-is, video core-loop; phase-3 manual setting-up-a-project and choosing-a-model, video compare; phase-4 manual teaching-a-reader, finding and exporting, video teach; phase-5 book 1.0, manual mkdocs, page features-and-channels, article launch, video five-minutes. (moved from the old roadmap data, §phase documents, #8514)

## Open questions for the creative director

All eight answered by the maintainer 2026-10-04 (#5299): each takes the recommendation written
below; 7 and 8 now have answers of their own. See Rulings. Kept for the reasoning.

1. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): Workflows, providers, activity, batches etc. move to release; KG, curation, chains stay beta (as recommended). **What is in Release?** Recommended: move workflows, providers, activity, batches, the
   workflow file tools, the Settings General tab and the library and search advanced views to
   release; leave the knowledge graph, curation and workflow chains at beta. (#3917 is this
   question.)
2. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): Alpha now, moved when the first build is called a release. **The public download's default channel.** Recommended: Alpha now, as today; move it when the
   first build is called a release.
3. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): All four channels offered. **Is Dev offered to everyone?** The direction names all four. The alternative is to show Dev
   only when the binary's default is Dev or a hidden default is set. Recommended: all four.
4. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): Never forced; applies at next launch with a Relaunch Now button. **Relaunch.** Recommended: never forced; the change applies at the next launch, with a
   Relaunch Now button.
5. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): One popup sets both features and updates. **Two things or one?** One popup sets both features and updates. The alternative is a second
   control so a person can take early builds without early features. Recommended: one.
6. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): App Store fixed at Release; TestFlight keeps its archive tier, no switch. **App Store and TestFlight tiers.** Recommended: App Store is Release, fixed; TestFlight
   stays at the tier baked at archive (Dev today), with no switch.
7. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): A client hides features the host's channel does not serve. **A shared or remote engine.** An iPhone, or a second Mac, connected to another Mac's engine
   gets that engine's routes. Should a client on a less stable channel hide what the host's
   channel does not serve, or show it and report the 404? Not designed here.
8. **Answered** (maintainer 2026-10-04: release channels all as recommended; client hides unserved features; feature flags internal): Per-feature flags stay as an internal gate only. **The per-feature defaults** (`resetToV001`, `fichero.features.*`). With the channel as the
   one gate a person sees, do these stay as an internal second gate, or go?

## Rulings (design lead)

- 2026-09-30 — Workflows are part of the public release; a release without them is not the
  product. The builds handed out today are alpha, and testing is on the Dev build.
- 2026-09-30 — Direction: one release with the channel chosen in Settings, rather than a build
  per tier. To be designed in this spec before anything is built.
- 2026-10-04 (maintainer, #5299) — The eight open questions take the recommended answers: (1)
  workflows, providers, activity, batches, the workflow file tools, the Settings General tab and
  the library and search advanced views move to Release; the knowledge graph, curation and
  workflow chains stay at Beta; (2) the public download defaults to Alpha until the first build
  is called a release; (3) all four channels are offered to everyone; (4) a channel change is
  never forced to relaunch: it applies at the next launch, with Relaunch Now; (5) one popup sets
  both features and updates; (6) the App Store build is Release, fixed, and TestFlight stays at
  the tier baked at archive, with no switch; (7) a client on a less stable channel connected to a
  host's engine asks that engine what it serves and hides what it does not, so no surface shows
  a 404 (`channel.a-client-hides-what-the-host-does-not-serve`); (8) the per-feature switches
  (`resetToV001`, `fichero.features.*`) stay as an internal gate with no UI, and the channel sets
  their defaults (`channel.feature-switches-are-internal`).
- 2026-10-04 (maintainer, #4912, #4988, #5068) — The Mac App Store target is restored: the
  `Fichero (App Store)` scheme builds again and its guardrails (`check_mac_app_store_target`)
  stay. This answers #4912's former Future item (`channel.app-store-target-builds`).

- 2026-11-28 (owner, roadmap questions 12 and 13, the questions list (folded into the specs' Decisions, #8514)) — (12) the 2026-10-04 tier moves
  are applied and the missing areas added to `features.yaml` in Phase 1 ("The `features.yaml` moves to make in
  Phase 1"); (13) recipe steps and tools carry tiers, `check_recipe` reports them and Start skips a hidden step
  (`channel.steps.*`, `channel.tools.*`). The same day's answers to roadmap questions 9, 10, 11 and 30 (the public
  beta, what the download defaults to, nightlies to Dev with Alpha about weekly, no public roadmap) are in the
  master plan's section 0 and are not yet written into the lines above.

## Future (ideas, not scheduled)
- (#256) Promote approved AI surfaces to release once the AI acceptance gate passes; a release-tier decision, not current work.
- (#1873) Fichero+ subscription screen, StoreKit 2, only if ever monetized; revisit post-1.0
- (#1160) visionOS and iPad annotation clients; vision, no target exists
