# Platform floor and CI — Design Spec (#5730, #6600)

> Milestone: release-and-versioning (folded in as an Also; no platform-floor-and-ci milestone exists)
> Manual: TBD — "What Fichero runs on": the Macs and macOS versions of the full app, the client app for older and Intel
> Macs, what the client cannot do without an engine of its own, and the iPhone and iPad versions.
>
> Design-led (Testing Constitution). **Status: DRAFT, 2026-11-28** (research and design; no app, engine or project
> file is changed by this spec). Written from the owner's direction of 2026-11-28 (paraphrased, never quoted), code read
> on integration at 6b86961fa5, the macOS 27.2 SDK of Xcode 27.2, the engine's `uv.lock`, and the pages listed under
> Sources. Where a number is counted by reading and not by a compile, the line says so.
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly proven or partly wired · **[GAP]** intended, not built.
> No new issue could be opened from the worker (it has no GitHub token): floor, client and Intel lines cite #5730 (the
> platform floor), CI lines cite #6600 (GitHub CI) and #6589 (hosted CI in the flow). The one issue to file for this
> spec is titled "Platform floor: Sequoia/iOS 18 support, GitHub Actions and Xcode Cloud CI"; its number replaces
> these when it exists.

## Questions for the owner (each with a recommendation)

Settled on 2026-11-28 and planned as goals below, not asked again: the Mac floor is macOS 15 Sequoia; a client app with
no engine of its own for Intel and Apple silicon; an Intel build with cloud models only, costed after the client; the
iOS floor is decided after this spec; TestFlight uploads from Xcode Cloud are wanted.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the floor stays 15 for both apps. **Which Intel MacBook Airs are the audience?** Apple's list for Sequoia has one Intel MacBook Air, the 2020 one;
   the 2018 and 2019 Intel Airs stop at Sonoma 14 (Sources, A2 and A3). A floor of 15 reaches the 2020 Air and not the two
   before it. *Recommendation:* keep 15 for both apps now. The full app cannot go lower (the engine's own bundle is
   built for 15.0 and one of its wheels needs 15.0, `floor.engine-bundle-is-15`). Ask again for the client alone once
   it exists: Step 1.2's probe run with 14.0 gives the count in one run.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: iOS 26, in Stage 5. **The iOS floor: 26 or 18.** By reading: iOS 26 needs 2 APIs gated at 6 places in one file; iOS 18 needs 10 APIs
   at 26 places in 16 files, and the Liquid Glass fallbacks of the Mac work are shared (`floor.ios-cost`).
   *Recommendation:* iOS 26, in Stage 5, after the Mac floor: it is 2 steps. iOS 18 is 4 steps and adds a second look to
   keep working on the phone. Hosted CI cannot run either old iOS (`hosted.no-old-ios-anywhere`): it would be tested
   by hand on a device.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: accepted, one fallback file. **Sequoia looks different.** Liquid Glass does not exist before macOS 26. The fallback is the system material in
   the same shape, and toolbars without the glass grouping. *Recommendation:* accept it, with one fallback file
   (`floor.glass-falls-back-to-material`); no attempt to imitate glass.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Apple Intelligence on Sequoia.** The on-device model (Foundation Models) needs macOS 26. *Recommendation:* on 15
   the feature is listed and says "needs macOS 26" (`floor.apple-intelligence-says-needs-26`), as
   `platform.needs-27-said-plainly` already asks for 27.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: its own name, bundle identifier and update feed. The name itself is the owner's (the report's open questions). **Is the client its own app?** A client installed beside the full app, or updated into it by mistake, is the
   risk: a full build is arm64 only and would not start on an Intel Mac. *Recommendation:* its own name ("Fichero
   Client" is a placeholder), its own bundle identifier and its own update feed, built as one more configuration of
   the one target (`thin.is-a-configuration`), as the Mac App Store build is.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: no. **Build the Intel standalone at all?** Costed in "Intel standalone" below: about 14 steps in 3 stages, a second
   set of pinned dependencies that can no longer take security fixes (8 locked packages have no Intel wheel), and a
   third artifact to test at every release. Tahoe is the last macOS for Intel. *Recommendation:* no. The client covers
   Intel Macs; a person with no Apple silicon Mac to connect to is served by an engine on a server
   (`compute/linux-server-image.md`). If yes, it starts only after Stage 4.
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Dev Embedded on Xcode Cloud.** It can be made to run and it is a poor use of the hours: a from-source engine
   build is the longest thing we build (over 2 hours for the DMG on the Pro, by the owner's report), an Xcode Cloud
   action is cancelled at 120 minutes, and the free 25 hours a month would buy about ten such builds and nothing
   else (`hosted.xcode-cloud-budget`). *Recommendation:* Xcode Cloud archives and uploads to TestFlight (iPhone, iPad
   and Mac) on release tags only, and takes the engine as a prebuilt bundle; every test runs on GitHub Actions, which
   is free and has a 6 hour limit; the Macs keep what needs a real Mac. The one plan is under "How the Mac app is
   tested".
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: `local.ci.train-lands-on-green-checks` already rules it. **When does a hosted check become required?** *Recommendation:* as `local.ci.train-lands-on-green-checks` already
   rules: `report` first, `required` only after seven days of report rows meet the time and agreement bars. This spec
   adds jobs, not a second rule.

## Sources

Each claim below cites one of these by its letter. Read on 2026-11-28.

| | What | Where |
|---|---|---|
| A1 | Macs that run macOS Tahoe 26 | Apple Support, "macOS Tahoe 26 is compatible with these computers", https://support.apple.com/en-us/122867 |
| A2 | Macs that run macOS Sequoia 15 | Apple Support, "macOS Sequoia is compatible with these computers", https://support.apple.com/en-us/120282 |
| A3 | Macs that run macOS Sonoma 14 | Apple Support, "macOS Sonoma is compatible with these computers", https://support.apple.com/en-us/105113 |
| A4 | Macs that run macOS 27 | Apple, "macOS 27 Golden Gate", the compatible devices list, https://www.apple.com/macos/ |
| A5 | Xcode Cloud custom scripts | Apple, "Writing custom build scripts", https://developer.apple.com/documentation/xcode/writing-custom-build-scripts |
| A6 | Xcode Cloud tools and dependencies | Apple, "Making dependencies available to Xcode Cloud", https://developer.apple.com/documentation/xcode/making-dependencies-available-to-xcode-cloud |
| A7 | Xcode Cloud actions and archive signing | Apple, "Configuring your Xcode Cloud workflow's actions", https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions |
| A8 | Xcode Cloud environment, clean builds | Apple, "Xcode Cloud workflow reference", https://developer.apple.com/documentation/xcode/xcode-cloud-workflow-reference |
| A9 | Xcode Cloud hours and prices | Apple, "Get started with Xcode Cloud", https://developer.apple.com/xcode-cloud/get-started/ |
| A10 | Xcode Cloud's 120 minute limit | Apple Developer Forums, threads quoting Xcode Cloud's own error text, https://developer.apple.com/forums/thread/761405 and https://developer.apple.com/forums/thread/765473 (not stated in A5 to A9) |
| G1 | Hosted runner images and labels | actions/runner-images, README, "Available Images", https://github.com/actions/runner-images |
| G2 | The Xcode 27 image | actions/runner-images, `images/macos/xcode-27-arm64-Readme.md` (image 20261123.0387.2) |
| G3 | The macOS 26 and macOS 15 images | actions/runner-images, `images/macos/macos-26-arm64-Readme.md`, `macos-26-Readme.md`, `macos-15-Readme.md` |
| G4 | Xcode 27 image is generally available | GitHub Changelog, 2026-10-15, https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/ |
| G5 | macOS 26 image is generally available | GitHub Changelog, 2026-02-26, https://github.blog/changelog/2026-02-26-macos-26-is-now-generally-available-for-github-hosted-runners/ |
| G6 | Runner hardware; free on public repositories | GitHub Docs, "GitHub-hosted runners", https://docs.github.com/en/actions/reference/runners/github-hosted-runners |
| G7 | Job time, concurrency, cache | GitHub Docs, "Actions limits", https://docs.github.com/en/actions/reference/limits, and "Dependency caching" |
| G8 | A GUI session on hosted Macs | actions/runner-images, `images/macos/scripts/build/configure-autologin.sh` and `configure-machine.sh` |
| P1 | MLX wheels and requirements | PyPI `mlx` 0.32.3 file names; MLX documentation, "Build and Install", https://ml-explore.github.io/mlx/build/html/install.html |
| P2 | Wheels by platform for torch, onnxruntime, lancedb, cryptography, kreuzberg, pylance, kraken | PyPI JSON for each project, https://pypi.org/pypi/NAME/json |
| P3 | PyTorch ends Intel macOS builds | pytorch/pytorch issue 114602, "macOS x86 builds / test deprecation" |
| P4 | Briefcase on macOS; the Python it embeds | Briefcase documentation, macOS platform reference, https://briefcase.beeware.org/en/stable/reference/platforms/macOS/; beeware/Python-Apple-support, branch 3.12 |
| P5 | Where the embedded OpenSSL comes from | the Briefcase support package (P4) carries its own OpenSSL build, so the engine's OpenSSL changes only with the support package; read weekly by `deps.weekly.support-package-and-openssl` (`harness/dependencies.md`); the floor is `crypto.tls.engine-openssl-floor` (`transport/cryptography-policy.md`) |
| L1 | The engine's locked wheels | `fichero-server/uv.lock` at 6b86961fa5: every package's macOS wheel names for CPython 3.12, tabulated by architecture and minimum macOS |
| L2 | The SDK | `SDKSettings.json` of the macOS 27.2 and iOS 27.2 SDKs in Xcode 27.2, and the SDK's `.swiftinterface` files |
| L3 | A measured compile | `swiftc -typecheck -parse-as-library -target arm64-apple-macos15.0 fichero-server/bin/fm-bridge/FmBridge.swift` with Xcode 27.2: 51 errors; the same with `macos26.0`: 0 |

Not measured here, and why: a compile of the whole app at a floor of 15. The worker may not run the project build,
and a type-check outside it could not finish (the package resolve alone took 22 minutes on a machine at a load
average over 170). Step 1.2 is that compile, on a hosted runner; until it has run, the app's counts below are
readings of the source against the SDK's own availability lines (L2), not compiler output.

## Intent

Fichero today needs macOS 26 on Apple silicon and iOS 27, and every Swift check runs on three of the owner's Macs.
This spec lowers the Mac floor to macOS 15 Sequoia, adds a client app with no engine for Intel and Apple silicon
Macs, costs an Intel build of the engine, and moves the checks that need no real Mac to GitHub Actions, with Xcode
Cloud used for one thing, TestFlight. The surfaces are the Xcode project (`fichero/fichero.xcodeproj`), the API client
package (`fichero/fichero-api-client/Package.swift`), the engine's bundle settings (`fichero-server/pyproject.toml`),
the workflow (`.github/workflows/tests.yml`), the Xcode Cloud scripts (`fichero/ci_scripts/`) and the guards that pin
them.

## Prior art

- **Apple's availability model** (`@available`, `if #available`, weak linking): the compiler refuses an API newer than
  the deployment target unless it is checked. We adopt it whole: the floor is proved by a compile at that floor, and
  no source scanner is written (`platform.27-only-api-gated` in `testing/xcode-build-configs.md` reached the same
  conclusion for 27).
- **One target, many configurations**: the Mac App Store build is a configuration of the one `Fichero` target
  (`config.mas-is-a-configuration`). The client app is one more.
- **The iPhone and iPad app is already a client with no engine** (`EngineProvisioningStrategy.iosCompanion`,
  `transport/ios-sign-in.md`, `transport/multiuser-always-on.md`), and the Mac already has a remote-client chooser
  behind Option at launch (`MacLaunchConnectionMode.remoteConnectionChooser`). The client app reuses both; it invents
  no discovery, sign-in or transport.
- **Hosted CI in the flow** is specified and built harness-side (`local.ci.*` in
  `harness/building-fichero-locally.md`, `ci.*` in `harness/github-ci.md`). This spec adds jobs and a plan to those;
  it does not restate their rules.
- **Build once, run on many**: a hosted job builds an artifact with the one Xcode that can, and other jobs download
  and launch it on older and Intel images. This is how the old systems get tested without an old Xcode.

## 1. The floor today, and who it leaves out

Read from the tree at 6b86961fa5:

| Setting | Value | Where |
|---|---|---|
| `MACOSX_DEPLOYMENT_TARGET` | 26.0, in all 16 places | `fichero/fichero.xcodeproj/project.pbxproj` |
| `IPHONEOS_DEPLOYMENT_TARGET` | 27.0, in all 21 places | the same file |
| `EXCLUDED_ARCHS` | `x86_64`, in 6 configurations | the same file |
| The API client package | `.macOS("26.0")`, `.iOS("27.0")` | `fichero/fichero-api-client/Package.swift` lines 15 and 16 |
| The engine bundle | `min_os_version = "15.0"`, `universal_build = false`, Python 3.12; its OpenSSL is 3.0.16 today and the floor is 3.5 (`crypto.tls.engine-openssl-floor`, `transport/cryptography-policy.md`) | `fichero-server/pyproject.toml` lines 207 to 209 |
| The Foundation Models helper | `-target arm64-apple-macos26.0` | `fichero-server/bin/fm-bridge/build.sh` line 15; pinned by `scripts/check_swiftc_floor.py` line 24 |
| The update feed | `minimumSystemVersion` 15.0 on every entry | `fichero/appcast.xml`; the default in `scripts/appcast_upsert.py` line 86 |
| The guard | Mac 26.x, iOS 27.x | `scripts/check_xcode_config_invariants.py` line 116 |

Which Macs each macOS runs on (A1 to A4):

| macOS | Intel Macs on Apple's list |
|---|---|
| 27 Golden Gate | none: every line of the list is Apple silicon |
| 26 Tahoe | four: MacBook Pro (16-inch, 2019), MacBook Pro (13-inch, 2020, Four Thunderbolt 3 ports), iMac (Retina 5K, 27-inch, 2020), Mac Pro (2019) |
| 15 Sequoia | those four, and MacBook Air (Retina, 13-inch, 2020), MacBook Pro 2018 and 2019 (13 and 15 inch), MacBook Pro (13-inch, 2020, Two Thunderbolt 3 ports), iMac 2019 (21.5 and 27 inch), iMac Pro (2017), Mac mini (2018) |
| 14 Sonoma | Sequoia's, and MacBook Air (Retina, 13-inch, 2018) and (2019) |

So Tahoe is the last macOS with any Intel Mac on its list, and macOS 27 has none (A1, A4). Apple said so in words at
its 2025 developer conference; that sentence was not read from an Apple page here (the session page did not load), so
this spec rests on the two lists. No Intel MacBook Air runs Tahoe. The one Intel MacBook Air that runs Sequoia is the
2020 model; the 2018 and 2019 Airs end at Sonoma. A floor of 15 on Apple silicon adds nothing in hardware (every Apple
silicon Mac on Sequoia's list is on Tahoe's): what it adds is Macs whose owners have not updated, and, for the client
app only, the Intel Macs in the Sequoia row.

Xcode 27.2 can build for it: the macOS 27.2 SDK lists `x86_64` beside `arm64` for the `macosx` target and accepts
deployment targets from 12.0, and the iOS SDK from 15.0 (L2).

## 2. What the Swift code needs that Sequoia does not have

Counted by reading every use against the SDK's availability lines (L2); Step 1.2's compile is the proof and replaces
these numbers. The app has no `#available` or `@available` check for any OS version today (the two `@available` in
`fichero/fichero` are a deprecation and an unavailability), because it is compiled at 26 and needs none.

**The Mac app at a floor of 15: 7 APIs, 17 places, 9 files.** Paths are under `fichero/fichero/`.

| API (needs) | Places that compile for the Mac | Fallback on 15 |
|---|---|---|
| `glassEffect(_:in:)` (26.0), Liquid Glass | 8: `Views/Components/UndoRefusalNotice.swift:23`, `Views/Inspector/Document/DocumentInspector.swift:20`, `ImageEditorView+Toolbar.swift:190`, `Views/Preview/ImageViewer/PreviewZoomMapCluster.swift:42` and `:101`, `ContentView+SidebarButtons.swift:156` and `:179`, `Views/Shell/PaneHead/PaneHead.swift:513` | `.background(.regularMaterial, in:)` with the same shape |
| `GlassEffectContainer` (26.0) | 1: `Views/Inspector/Document/DocumentInspector.swift:18` | its content, ungrouped |
| `ToolbarSpacer` (26.0) | 4: `ContentView+Toolbar.swift:105`, `:352`, `:404`, `:420` | left out: before 26 there is no shared glass capsule for it to break |
| `sharedBackgroundVisibility(_:)` (26.0) | 1: `ContentView+Toolbar.swift:103` | left out, for the same reason |
| `safeAreaBar(edge:spacing:)` (26.0) | 1: `SidebarView+ViewComponents.swift:27` | `safeAreaInset(edge:spacing:)` (macOS 12) |
| `scrollEdgeEffectStyle(_:for:)` (26.0) | 1: `SidebarView+ViewComponents.swift:42` | left out; a `Divider` above the bar gives the hard edge |
| `Observations` (26.0, the Observation library) | 1: `Models/EngineReachabilityStore.swift:61` | an `AsyncStream` fed by `withObservationTracking` (macOS 14) |

None of the following is used, by `git grep` over `fichero/fichero` and the client package: `import FoundationModels`
(the app imports neither it nor any Apple Intelligence framework; the only user is the engine's helper, below),
`isolated deinit`, `Task.immediate`, `InlineArray`, `Span`, `@Animatable`, the SwiftUI `WebView`, `Chart3D`. Observation
itself (`@Observable`, 192 files import it) is macOS 14, `Synchronization` (1 file) is 15.0, `@Entry` (88 uses) is a
macro that needs no newer OS, and `onScrollGeometryChange`, `pointerStyle` and `onModifierKeysChanged` are 15.0: all
inside the floor, and all above a floor of 14 (question 1).

Five SwiftUI modifiers the app calls have a newer overload in the SDK beside the old one (`dropDestination`,
`draggable`, `listRowInsets`, `swipeActions`, `fileExporter`). Each call was read and uses the older signature (a
`Bool`-returning drop action, `listRowInsets(EdgeInsets)`, `fileExporter(isPresented:item:contentTypes:)`); a wrong
reading here is exactly what the compile catches.

**The engine's Foundation Models helper: 51 errors, measured (L3).** `fichero-server/bin/fm-bridge/FmBridge.swift`
imports `FoundationModels` (26.0), `Translation` (15.0) and `Vision`. Compiled for 15.0 it gives 51 "only available in
macOS 26.0 or newer" errors, all Foundation Models (`DynamicGenerationSchema` 10, `SystemLanguageModel` 7,
`LanguageModelSession` 4, the rest their members), between lines 125 and 889; compiled for 26.0 it gives none. It
already has seven `@available(macOS 26.0, *)` or `#available` marks from line 404 on; the schema code above them has
none. Fallback: the 26-only types and functions are marked, the entry point checks once, and on an older macOS the
helper answers "needs macOS 26" for the model verbs and still serves translation.

**What no compile sees.** The look before Liquid Glass (toolbars, sidebars, sheets); behaviour differences of SwiftUI,
WebKit, PDFKit and RealityKit between 15 and 27; and the engine's calls into Apple frameworks through PyObjC (Vision,
Quartz, Speech), which are looked up at run time, so a class that 15 lacks is an error only when the line runs. These
are found by running on Sequoia: `hosted.launch-on-sequoia`, `hosted.engine-macos-on-sequoia` and one pass by hand on
a Sequoia Mac (`floor.sequoia-pass-by-hand`).

**iOS and iPadOS** (`floor.ios-cost`; decided after this spec):

| Floor | APIs to gate | Places | Files |
|---|---|---|---|
| iOS 26 | 2: `ToolbarOverflowMenu` (27.0) 1, `visibilityPriority(_:)` (27.0) 5 | 6 | 1: `ContentView+Toolbar.swift` (lines 172, 180, 185, 349, 395, 417) |
| iOS 18 | those 2, and 8 that are 26.0: `glassEffect` 6, `GlassEffectContainer` 2, `ToolbarSpacer` 2, `safeAreaBar` 1, `Observations` 1, `navigationSubtitle(_:)` 6 (26.0 on iOS, old on the Mac), `DefaultToolbarItem` 1, `searchToolbarBehavior(_:)` 1 | 26 | 16 |

Fallbacks for the iOS-only ones: `navigationSubtitle` left out before 26 (the library's name stays in the sidebar);
`DefaultToolbarItem(kind: .search)` and `searchToolbarBehavior(.minimize)` left out (the system places search);
`ToolbarOverflowMenu` becomes a `Menu` in a `ToolbarItem`; `visibilityPriority` left out. The SDK gives
`visibilityPriority` as 26.1 on the Mac; every use of it is inside `#if os(iOS)`.

### Behaviours: the floor

- `floor.probe-compile-counts-the-gap` [PARTIAL] (#5730) — one command compiles the Mac app and the client package at a
  named floor without committing any change and prints the availability errors: how many, and each as file, line and
  API. It sets the deployment target on the build command and, in its own checkout only, the package's `platforms`.
  It runs for macOS 15.0 (and 14.0 on request), and for the iOS Simulator at 26.0 and 18.0. Acceptance: on the tree
  of this spec the macOS 15.0 run lists the 17 places of section 2 or says which of them the reading got wrong; on a
  tree where every place has its fallback it prints 0 and exits 0. Test: `test_floor_probe.py` under
  `fichero-server/tests/unit/scripts/` (the parser, over a saved build log); the run itself is job
  `floor-probe` of `hosted.floor-probe-job`. Built: `scripts/floor_probe.py` reads a build log; the build is the job's. Not proved: no run has been read, so section 2's counts stand.
- `floor.glass-falls-back-to-material` [GAP] (#5730) — one file holds the fallbacks: `ficheroGlass(in:)` (glass on
  26, `.regularMaterial` in the same shape before), a container that groups glass on 26 and is its content before,
  and `ficheroSafeAreaBar` and the hard scroll edge. Each of the 9 `glassEffect` and 2 `GlassEffectContainer` uses in
  the app (Mac and iOS) calls them, and no view calls `glassEffect` or `GlassEffectContainer` itself. Each check
  names iOS 26 beside macOS 26, so the iOS floor reuses it. Acceptance: on macOS 26 and 27 a snapshot of each of the
  places is unchanged; at a floor of 15 those places compile. Tests: `PlatformFallbackTests.swift` under
  `fichero/Tests/Unit/general/` (the availability branch is a pure function of the OS version, tested for 15, 26 and
  27) and a source test that no other file names the two glass APIs (not yet written).
- `floor.toolbar-and-sidebar-compile-on-15` [GAP] (#5730) — the four `ToolbarSpacer`, the `sharedBackgroundVisibility`,
  the `safeAreaBar` and the `scrollEdgeEffectStyle` use their fallbacks of section 2, behind one availability check
  each. Acceptance: at a floor of 15 `ContentView+Toolbar.swift` and `SidebarView+ViewComponents.swift` compile; on
  26 and 27 the toolbar's items and their order are unchanged. Test: `ToolbarFloorTests.swift` under
  `fichero/Tests/Unit/general/` (the item ids and order, per OS version) (not yet written).
- `floor.reachability-without-observations` [GAP] (#5730) — `EngineReachabilityStore.tellEachChange` says each change
  of `reachable` once, never the steady state, on 15 as on 26, with no use of `Observations`. Acceptance: its
  existing behaviour test passes unchanged at a floor of 15. Test: `EngineReachabilityStoreTests.swift` (one case
  added that runs the fallback path) (not yet written).
- `floor.fm-helper-builds-for-15` [GAP] (#5730) — the Foundation Models helper compiles with
  `-target arm64-apple-macos15.0`, and `check_swiftc_floor.py` asks for that target. On macOS 15 to 25 it answers a
  model request with one JSON error whose reason is "needs macOS 26" and exit status 0, and still translates.
  Acceptance: the command of L3 gives 0 errors; the built helper's `LC_BUILD_VERSION` says 15.0. Test:
  `test_check_swiftc_floor.py` (the target) and `test_fm_bridge_floor.py` (the type-check at 15.0, failing where
  `swiftc` is missing) under `fichero-server/tests/unit/scripts/` (not yet written).
- `floor.apple-intelligence-says-needs-26` [GAP] (#5730) — where the engine lists the on-device model (as a reader,
  a chat model, a translator's helper) on a Mac older than 26, the entry is present, disabled, and says "needs
  macOS 26"; nothing fails silently and nothing is hidden. Acceptance: with the helper answering "needs macOS 26",
  the models answer of the engine carries that reason and the app shows it on the row. Test:
  `test_apple_intelligence_needs_26.py` under `fichero-server/tests/unit/` and `AppleIntelligenceUnavailableRowTests.swift`
  (not yet written).
- `floor.mac-target-is-15` [GAP] (#5730) — `MACOSX_DEPLOYMENT_TARGET` is 15.0 in every configuration, the client
  package says `.macOS("15.0")`, and the guard and its test ask for 15. iOS stays where it is until Stage 5. This
  replaces the floor of `config.deployment-floor-26` and the macOS half of `platform.supports-tahoe-and-golden-gate`
  in `testing/xcode-build-configs.md`; that edit is a spec change ruled by the owner on 2026-11-28 and goes in the
  same step. Acceptance: the guard passes on the tree and fails on a target left at 26.0. Test:
  `test_platform_floor_to_spec.py` (its cases renamed for 15; the present names are for 26) (not yet written).
- `floor.engine-bundle-is-15` [PARTIAL] (#5730) — the engine bundle runs on macOS 15.0 and cannot go lower. Built:
  Briefcase's `min_os_version` is 15.0; of the locked wheels for CPython 3.12 on arm64 the highest minimum is 15.0
  (`opencv-python-headless` 5.1.0.95), then 14.0 (`torch` 2.14.0, `torchvision` 0.29.0, `onnxruntime` 1.29.0,
  `kreuzberg` 4.10.4), 13.0 (`pypdfium2`), 12.0 (`pyarrow`, `scipy`, `scikit-learn`), and 11.0 or older for the rest
  (L1); MLX 0.32.3, installed at build time, has a `macosx_14_0_arm64` wheel and its documentation asks for Apple
  silicon and macOS 14.0 or later (P1); the embedded Python 3.12 supports macOS 11 (P4). Not built: a check of the
  finished bundle. Acceptance: a preflight step reads `LC_BUILD_VERSION` of every Mach-O file in the staged engine and
  fails, naming the file, when one needs more than 15.0. Test: `test_bundle_min_os.py` under
  `fichero-server/tests/unit/scripts/` (a fixture with one file at 26.0 is refused) (not yet written).
- `floor.engine-apple-calls-are-audited` [GAP] (#5730) — every call the engine makes into an Apple framework through
  PyObjC names, in one table in `docs/contributor_manual/bundling-backend.md`, the macOS that class or function needs,
  and a call that needs more than 15 is behind a version check that answers "needs macOS N". Acceptance: the table
  covers every `import Vision`, `Quartz`, `Speech` and `Cocoa` use under `fichero-server/src`, and the `macos_only`
  tests pass on a Sequoia runner (`hosted.engine-macos-on-sequoia`). Test: `test_apple_calls_table_is_complete.py`
  (not yet written).
- `floor.update-feed-matches-the-build` [PARTIAL] (#5730) — an appcast entry's `minimumSystemVersion` is the
  deployment target of the build it describes. Today the entries say 15.0 and the builds need 26.0: wrong, and
  harmless only because no Mac older than 26 can be running the app to be offered one. With the floor at 15 they
  agree. Acceptance: `appcast_upsert.py` reads the minimum from the built app's `LSMinimumSystemVersion` and refuses
  an entry that disagrees. Test: `test_appcast_minimum_is_the_builds.py` (not yet written).
- `floor.sequoia-pass-by-hand` [GAP] (#5730) — before the first release that claims macOS 15, one pass of the
  release checklist on a Mac running Sequoia, with its result recorded in the release's sign-off: launch, open a
  library, read a page with a local MLX reader, run a recipe, the toolbar and sidebar by eye. Hosted runners are
  virtual machines and prove the start, not the models. Test: a line in the release sign-off checked by
  `test_release_signoff_names_sequoia.py` (not yet written).
- `floor.ios-cost` [GAP] (#5730) — the iOS floor is lowered only after the owner chooses 26 or 18 (question 2). For
  26: the 6 places of `ContentView+Toolbar.swift` are gated and `IPHONEOS_DEPLOYMENT_TARGET` and the package say
  26.0. For 18: also the 20 further places of the table, through the fallbacks of
  `floor.glass-falls-back-to-material`. Acceptance: the probe at the chosen floor prints 0 for the iOS Simulator, and
  the guard asks for the chosen floor. Test: `test_platform_floor_to_spec.py` (the iOS cases) and
  `ToolbarFloorTests.swift` (the iOS branch) (not yet written).

**The cost of the Mac floor, in steps:** 10 (Stage 1's probe, then Stage 2 and Stage 3 of the build order), of which
the code changes are 4 small ones (17 places in 9 files, and the helper). The risk is not the count: it is what only
shows when running on Sequoia.

## 3. The client app (Intel and Apple silicon, no engine)

A second Mac product: the same app with no engine inside it, which opens a library that another Mac (or a server)
is serving, as the iPhone and iPad app does. It is the build for Intel Macs, and for any Mac whose owner wants the
models to run somewhere else.

What exists already, and is reused unchanged:

- The app decides once how it gets its engine: `EngineProvisioningStrategy` in
  `fichero/fichero/Services/EngineConfig+Launch.swift` has `configuredRemote` ("connect to it, never spawn a local
  engine") beside `releaseEmbedded`, and `MacLaunchConnectionMode.remoteConnectionChooser` shows the connect window
  when Option is held at launch.
- Finding a host: `fichero/fichero/Services/Connectivity/BonjourDiscoveryService.swift` and `NearbyHosts.swift` on
  the local network; a typed address or a `.ts.net` name otherwise
  (`fichero/fichero/Views/Settings/Sharing/Pairing/MacRemoteClientPairingSection.swift`).
- Signing in: a pairing code or link with Multi-user off, an account with it on; a `.local` host is pinned by its
  key, a `.ts.net` host is trusted by its public certificate (`transport/ios-sign-in.md`,
  `transport/multiuser-always-on.md`, `source/sharing-two-macs.md`). Every device is its own revocable session.
- Transport: HTTPS through `FicheroAPIClient` (`TransportMode.https`); the Unix socket is only for an engine on the
  same Mac.
- The engine side needs nothing new: a Mac with Sharing on is already a host.

What is new is small and is mostly subtraction: a configuration that embeds nothing and builds both architectures, a
first launch that goes straight to the connect window, and the Mac-only features that assume an engine on this Mac
turned off by one rule instead of by accident.

**The universal build.** The app's own code and the client package are Swift with no architecture-specific source;
the package's dependencies (swift-openapi, swift-nio, async-http-client) and Sparkle 2.9.6 are built from source or
shipped for both architectures. `EXCLUDED_ARCHS = x86_64` is set on the project's configurations today because the
engine is arm64 only. Not measured: an x86_64 compile of the app (Step 4.2 is that compile).

**What it can do with no engine of its own.** Everything the engine's API serves: browse, search, read, edit, mark,
run recipes and models (on the host), chat, export through the engine. What it cannot, because it assumed a local
engine or a shared disk: import by path (the host cannot read this Mac's disk, so files are sent, as the phone
sends a capture), Reveal in Finder and open-the-original for files that live on the host, a synced or watched
folder, creating or moving a library, the local runtimes and model downloads of this Mac, Apple Intelligence on
this Mac, starting, stopping or reading the log of an engine, and the local CLI and MCP socket.

### What the person sees

- **Where it opens.** The client is its own app in the Dock. With no host saved, its first window is the connect
  window: the Macs found nearby as rows, "Connect by address…", and the sign-in step the chosen host asks for. With a
  host saved, it opens that library's window and the connect window is in the app menu as "Connect to Another Mac…".
- **Empty.** No Mac found nearby: the list says "No Macs found on this network" with one line on how to turn Sharing
  on at the host, and the address field stays.
- **Loading.** While it is reaching the host or signing in, the window says "Connecting to <host>…" with Cancel, and
  gives up in the 20 seconds `multiuser.signing-in-is-bounded` rules.
- **Error.** The host is unreachable, refuses the sign-in, or runs an engine this client cannot talk to: one alert
  on the window that names which of the three, with Try Again and Choose Another Mac (never a strip across the
  window, #7077).
- **A feature that needs an engine on this Mac.** Its menu item or button is present and disabled, with the help
  text "Runs on the Mac that holds the library"; it is never missing and never an error after the click.
- Acceptance: a UI test starts the client with no saved host and an engine listening on the test's port, sees the
  connect window first, connects by address, and lands in the library window; with the engine stopped it sees the
  one alert.

### Behaviours: the client app

- `thin.is-a-configuration` [GAP] (#5730) — the client is a build configuration `Client` of the one `Fichero` target
  and a scheme `Fichero (Client)`, not a second target. It defines `FICHERO_CLIENT`, does not exclude `x86_64`, is
  sandboxed with network client and no network server, and the `Embed Fichero Server` phase stages and copies nothing
  for it. Acceptance: a guard reads the project and fails when the configuration embeds the engine, excludes an
  architecture, or another configuration defines `FICHERO_CLIENT`. Test: `test_check_client_configuration.py` under
  `fichero-server/tests/unit/scripts/` for a guard `check_client_configuration.py` (not yet written). The project file
  is edited as text, as `config.mas-is-a-configuration` was, in that step and not before.
- `thin.is-its-own-app` [GAP] (#5730) — the client has its own bundle identifier, product name and update feed, so
  it installs beside the full app and neither is ever offered the other's update (question 5). Acceptance: the
  guard above checks the identifier differs from the full app's and that the client's `SUFeedURL` is not the full
  app's. Test: the same file, its own case (not yet written).
- `thin.never-starts-an-engine` [GAP] (#5730) — in a client build the provisioning strategy is `configuredRemote`
  with a host saved and the connect window without one; `releaseEmbedded` and `debugExternal` are unreachable, and
  no code path spawns a process or probes localhost. Acceptance: the pure decision returns only those two for every
  input when `FICHERO_CLIENT` is set. Test: `ClientProvisioningTests.swift` under `fichero/Tests/Unit/general/`
  (not yet written).
- `thin.first-window-is-connect` [GAP] (#5730) — as "What the person sees": the connect window without Option, the
  nearby list, the address field, the host's own sign-in. Acceptance: the UI test of that section. Test:
  `ClientConnectUITests.swift` under `fichero/Tests/UI/mac/` (not yet written).
- `thin.local-engine-features-are-off-by-one-rule` [GAP] (#5730) — one table names every feature that assumes an
  engine on this Mac (the list above is its first draft; the step that builds it reads each of the 52 uses of
  `EmbeddedBackendService` and the `#if os(macOS)` blocks that reach the local disk), and every such control asks
  that table. Acceptance: with `FICHERO_CLIENT`, each control in the table is disabled with the help text, and a
  source test finds no use of the engine-process service outside the table's gate. Test:
  `ClientCapabilityTableTests.swift` (not yet written).
- `thin.import-sends-the-file` [GAP] (#5730) — dropping or choosing a file in the client uploads it to the host, with
  progress and the host's refusal shown as the import's own error; it never sends a path. Acceptance: an import of
  one image from the client appears in the host's library, and the request carries the bytes. Test:
  `test_client_import_uploads.py` (engine route) and `ClientImportTests.swift` (not yet written). Whether the upload
  route the phone's capture uses takes every importable type is read in that step; if not, the route comes first.
- `thin.refuses-an-engine-it-cannot-talk-to` [PARTIAL] (#5730) — a client whose API contract the host's engine does
  not accept says so in the connect error, with both versions. Built: the contract check
  (`ContractCompatibility.swift` in the client package). Not built: the alert's words in the client. Test:
  `ClientContractAlertTests.swift` (not yet written).
- `thin.universal-binary` [GAP] (#5730) — the built client's executable and every framework inside it carry both
  `x86_64` and `arm64`. Acceptance: a check over the built app runs `lipo -archs` on each Mach-O file and fails,
  naming the file, when one lacks either. Test: `test_check_universal_app.py` (a fixture app with one thin
  framework is refused) (not yet written); the run is `hosted.client-launches-on-intel`.
- `thin.release-is-a-dmg` [GAP] (#5730) — the release lane builds, signs, notarizes and smokes the client DMG beside
  the full one and writes its own feed; the smoke is the launch to the connect window. Acceptance: the release run's
  report has a `client` part with its own result. Test: `test_release_run.py` (a client stage case) (not yet
  written). The Mac App Store is not asked for here.

**The cost of the client, in steps:** 8 (Stage 4), the largest being the capability table (M). It depends on Stage 2
(the floor), because an Intel Mac is on Sequoia or Tahoe.

## 4. Intel standalone, cloud models only (costed, not planned)

An x86_64 engine with no local readers. The engine's stack on Intel, from the lock (L1) and PyPI (P1 to P3):

| Package (locked) | Intel macOS wheel at the locked version | Last version with one |
|---|---|---|
| `mlx` 0.32.3 | none; arm64 only, and the documentation says Apple silicon | never had one |
| `torch` 2.14.0, `torchvision` 0.29.0 | none | torch 2.2.2 (March 2024); Intel builds ended with 2.3 (P3) |
| Kraken 7.1.1 | pure Python, but needs torch 2.9 or newer | none usable: its torch has no Intel wheel |
| `onnxruntime` 1.29.0 (under `fastembed`) | none | not pinned down; 1.24.2 already had none |
| `kreuzberg` 4.10.4 | none | no 4.x release has one; 3.x is pure Python |
| `lancedb` 0.41.0, `pylance` 14.0.3 | none | lancedb 0.25.3 (November 2025); pylance in its 0.x line |
| `cryptography` 50.0.2 | none | 48.0.1 (universal2, June 2026) |
| `zeroconf` 0.154.0 | none; builds from its source distribution | — |
| `duckdb`, `spacy`, `PyMuPDF`, `opencv-python-headless` (15.0), `pypdfium2`, `pyarrow`, `scipy` | yes | — |

So 8 locked packages have no Intel wheel, and the embedded Python and Briefcase themselves support x86_64 and
universal builds (P4). The smallest form that could work:

- no MLX, no torch, no Kraken, no local embeddings (`fastembed`), so no local reader, no local recognition, and
  search by meaning only through a cloud embedding model;
- `kreuzberg` replaced or dropped, so PDF text comes from PyMuPDF and pdfium alone;
- the vector store pinned a year back (`lancedb` 0.25.3) or built from source with a Rust toolchain at every build;
- `cryptography` held at 48.0.1 for as long as Intel is supported, whatever is fixed after it;
- a second resolution of the lock for `platform_machine == 'x86_64'`, a second bundle, a second DMG and feed, and
  every release tested three times.

Estimate: 3 stages, about 14 steps (a dependency profile and its lock; the engine's start with every local feature
reporting "not on this Mac"; the bundle, signing, release and smoke), and then a standing cost at each dependency
update. The audience is the four Intel Macs on Tahoe's list and the Sequoia row of section 1, on an OS line that
ends at Tahoe. The client app reaches the same Macs for 8 steps and no second dependency set, so the recommendation
(question 6) is not to build this.

- `intel.standalone-is-not-built-without-a-ruling` [GAP] (#5730) — no x86_64 engine, lock profile or bundle is added
  to the tree until the owner answers question 6 with yes; the client app is the Intel product. Acceptance:
  `universal_build` stays `false` and the lock has one resolution. Test: `test_engine_bundle_is_arm64_only.py` under
  `fichero-server/tests/unit/scripts/` (not yet written).

## 5. GitHub Actions

**Which images build us.** The project is in Xcode 27's format (`LastUpgradeCheck = 2700`) and its iOS target is
27.0, so it needs Xcode 27. Both reports the owner had are confirmed from actions/runner-images:

| Label | Is | Xcode on it | Builds us |
|---|---|---|---|
| `xcode-27`, `xcode-27-xlarge` | macOS 27.0.1, arm64 only; generally available since 2026-10-15 (G1, G2, G4). There is no `macos-27` label: the image is named for its Xcode | 27.0, 27.1 (default), 27.2; iOS 27.0, 27.1 and 27.2 simulators only | **yes, the only one** |
| `macos-26`, `macos-latest` | macOS 26.7.2, arm64; generally available since 2026-02-26 (G1, G3, G5) | 26.0.1 to 26.6; no Xcode 27 | no; it can run what another job built |
| `macos-26-intel` | macOS 26, x86_64 (G1, G5) | 26.x | no; runs an x86_64 build |
| `macos-15` | macOS 15 Sequoia, arm64 (G1) | not read for this image; the Intel one below lists its Xcodes | no; runs a build on Sequoia |
| `macos-15-intel` | macOS 15.7.9, x86_64 (G1, G3) | 16.x and 26.0 to 26.3 | no; runs an x86_64 build on Sequoia |

The standard runners are free and unlimited for a public repository: arm64 macOS has 3 cores (M1), 7 GB of memory and
14 GB of disk; Intel macOS has 4 cores and 14 GB of memory (G6). A job may run 6 hours; 5 macOS jobs run at once on
the Free plan; the cache holds 10 GB a repository and drops entries unused for 7 days (G7). The `-xlarge` runners are
not in the free table. Each image logs a user in at boot with the screen unlocked, never sleeps the display, and has
UI automation enabled without a password (G8), which is the GUI session an XCUITest needs.

**What `tests.yml` and `[check].actions` do today** (`harness/github-ci.md` has the rules):

- The Python tiers run on Linux in twelve shards, the `macos_only` tests on `macos-26`, the contract tier and the
  builder's suite on Linux; every job is report-only except on a `train/` branch, where job `train-gate` is the one
  check the builder reads.
- The `swift` job runs on `xcode-27` (it ran on `macos-26` before, an image with no Xcode 27 (G3), where it printed "Swift NOT RUN"
  and skipped every step), is report-only on every branch including `train/`, and has not run yet. **No Swift has run on Actions.**
  Its first run is `hosted.swift-job-on-xcode-27`.
- In `harness.toml`, `[check] actions = ["unit"]` and `actions_timeout_s = 1500` (lines 17 and 18) let the builder take
  the engine's unit tier from the Actions run of a lane's head. It does not in this repository: no file sets
  `[check].always_tests`, so the `unit` rung is off, and there is no `[ci]` table, so the train and nightly checks of
  `local.ci.*` are off too. The comment above line 17 rules Swift out of `[check].actions` altogether.
- Missing, then: a Swift job that runs; the iOS Simulator build; any run on Sequoia or Intel; Swift results that
  spare a Mac; the UI tests; and a first real run read through `gh` (`ci.builder-reads-actions` says none has been).

**Which of our checks can run there.**

| Check | On Actions | Notes |
|---|---|---|
| Engine pytest, unit and contract tiers | yes, today, on Linux | `ci.python-tiers` |
| Engine `macos_only` tests | yes, today on `macos-26`; add `macos-15` | the cheapest real Sequoia coverage there is |
| Guards (`scripts/check_*.py`) | the `check_spec_*` ones today; the rest are file scans and would run on Linux | the builder's `guards` rung stays on the Macs against the pinned copy (`ci.builder-reads-actions`) |
| Swift build-for-testing, scheme Dev Local | yes, on `xcode-27` | 7 GB of memory is the risk: the Macs' own notes say Swift builds swapped 14 GB on the Pro and 16 GB hit the gate's ceiling (`harness.toml` lines 76 and 462). Step 1.1 measures it |
| Swift unit tests (`FicheroTests`, about 9,100 cases, run inside Fichero.app) | yes, on `xcode-27`, signing off | the same risk |
| iOS Simulator build | yes, on `xcode-27` | iOS 27 simulators only |
| Launch and smoke of a built app | yes: on `xcode-27`, and on `macos-15`, `macos-26` and the two Intel images from an artifact | no Xcode needed to launch |
| XCUITests (34 Mac cases, 15 iPhone and iPad) | probably: a GUI session exists (G8) | unproven; needs an engine on the runner; report-only (`hosted.ui-tests-report-only`) |
| The embedded engine's build and start | the start, yes; the build, to be measured | 14 GB of disk and 6 hours are the limits; no promise of a GPU, so no MLX model runs |
| DMG, notarize, the release smoke, perf, red-on-base | no | signing identities and a quiet real Mac |

### Behaviours: GitHub Actions

- `hosted.swift-job-on-xcode-27` [PARTIAL] (#6600) — job `swift` of `tests.yml` runs on `xcode-27`, selects the newest
  `/Applications/Xcode_27*.app`, builds scheme `Fichero (Dev Local)` for testing and runs `FicheroTests`, and writes its
  minutes and peak memory to the job summary. `engine-macos` stays where it is. Acceptance: the first run on
  `integration` is read, and this bullet then records its minutes, its peak memory and whether the build fit in 7 GB;
  if it did not, the bullet says so and the job stays report-only until question 7 is asked again with that number.
  Test: `test_github_ci_files.py` under `fichero-server/tests/unit/scripts/`, the Swift job's shape case with the new
  label. Built, not yet run: the job is on `xcode-27`, report-only on every branch (`continue-on-error: true`), and its summary has minutes, peak memory and peak swap.
- `hosted.floor-probe-job` [PARTIAL] (#6600) — a job `floor-probe`, started by hand with the floor and the platform as
  inputs, runs the command of `floor.probe-compile-counts-the-gap` on `xcode-27` and puts the count and the list in the
  job summary; it never fails the workflow. Acceptance: one run for macOS 15.0 is read and its list replaces the
  table of section 2. Test: the same shape-test file, a case for the job and its inputs. Built, report-only, not yet run: `tests.yml` has the job, gated on a `floor` input.
- `hosted.engine-macos-on-sequoia` [PARTIAL] (#6600) — `engine-macos` runs on `macos-15` as well as `macos-26`, one job
  each, named for its macOS. Acceptance: the `macos_only` tests have a result on Sequoia, or the job says NOT RUN with
  uv's reason as it does today. Test: the same file, the `engine-macos` matrix case. Built, not yet run: legs `macos-15` and `macos-26`; the Sequoia leg is report-only on every branch.
- `hosted.launch-on-sequoia` [GAP] (#6600) — the `swift` job uploads the built Fichero.app (ad-hoc signed) as an
  artifact; a job `launch` downloads it on `macos-15`, `macos-26` and `xcode-27`, starts it, and is green when the
  process is alive after 30 seconds, has a window, and left no crash report. Before the floor is 15 the `macos-15` leg
  is expected red and is report-only; after Step 2.5 it is part of `train-gate`. Acceptance: the three legs each have
  a result named for their macOS. Test: `test_launch_smoke.py` (the script's verdict over a fake process and a planted
  crash report) and the shape-test case for the job (not yet written).
- `hosted.engine-bundle-job` [GAP] (#6600) — a job `engine-bundle`, started by hand, by the nightly's dispatch and on
  a release tag, runs `scripts/preflight-embedded-engine.sh --rebuild` on `xcode-27`, records its minutes and the
  bundle's size, runs the check of `floor.engine-bundle-is-15`, and uploads the bundle with its SHA-256 and a build
  provenance attestation. Report-only. Acceptance: one run is read and this bullet records minutes and size, or that
  the runner's disk or memory could not hold it (then the bundle is built on a Mac and uploaded by the release lane
  instead, and Step 7.2 reads it from there). Test: the shape-test case for the job (not yet written).
- `hosted.embedded-engine-starts` [GAP] (#6600) — a job downloads that bundle on `macos-15` and on `xcode-27`, starts
  the engine with a scratch base path, and is green when `/api/health` answers within 120 seconds and the engine
  stops on request. No model is loaded. Acceptance: both legs have a result. Test: `test_engine_start_smoke.py`
  (the script against a stub server) (not yet written).
- `hosted.client-launches-on-intel` [GAP] (#6600) — once the client configuration exists, a job builds scheme
  `Fichero (Client)` on `xcode-27`, runs the check of `thin.universal-binary`, and the `launch` job starts it on
  `macos-15-intel`, `macos-26-intel`, `macos-15` and `xcode-27`, green on the connect window. Acceptance: four legs,
  each named for its macOS and architecture. Test: the shape-test case for the job (not yet written).
- `hosted.ios-simulator-build` [GAP] (#6600) — a job builds scheme `Fichero (Dev Local)` for
  `generic/platform=iOS Simulator` on `xcode-27`; the nightly dispatch runs it and the Swift unit tests in place of the
  `ios-sim` and `tests` entries of `[check.daily_builds]`, which stay as the fallback when Actions has no run.
  Acceptance: the daily-builds row names "from GitHub run" or the Mac it fell back to. Test:
  `test_daily_builds_from_actions.py` under `fichero-builder/tests/` (not yet written).
- `hosted.swift-rungs-from-train-gate` [GAP] (#6589) — with `[ci].train = "required"`, a train whose `train-gate` is
  green with the `swift` job run (not skipped) at the candidate's sha does not run its local `build` and Swift-test
  rungs; with no finished run inside `[ci].wait_min`, a skipped `swift` job on a train that touches `fichero/`, or the
  cap reached, they run on `[check].build_remote` as today (`local.ci.caps-and-fallback`). This is the change that
  frees the iMac; it needs the comment of `harness.toml` line 16 and the last row of the table in
  `ci.actions-or-local` reworded in the same step, a spec change the owner rules by approving this spec. Acceptance
  (a fake `gh`): a green `swift` job skips the two local rungs and the row says `from GitHub run <id>`; a red one is
  the train's red with the job's failing lines; no run falls back. Test: `test_ci_train.py` under
  `fichero-builder/tests/`, three cases (not yet written).
- `hosted.ui-tests-report-only` [GAP] (#6600) — a job, on the nightly dispatch only, starts an engine from the uv
  environment on the runner, runs test plan `fichero-ui-mac` on `xcode-27`, and uploads the result bundle and
  screenshots. It is never in `train-gate`. "Timed out enabling automation mode" is reported as NOT RUN, not red
  (`harness.runner-gui`). Acceptance: after 20 nightly runs this bullet records how many agreed with the Mac's run of
  the same sha; only then may a step propose moving the UI plan. Test: the shape-test case that the job is not
  needed by `train-gate` (not yet written).
- `hosted.no-old-ios-anywhere` [GAP] (#6600) — no hosted system runs our app on an iOS older than 27: the only image
  with Xcode 27 has iOS 27 simulators only (G2), the images with older simulators have an Xcode that cannot open the
  project (G3), and an Xcode Cloud workflow's destinations follow its Xcode (A7). So a lowered iOS floor is tested on
  a real device at that iOS, by hand, and the release sign-off names the device and iOS. Test:
  `test_release_signoff_names_ios_floor_device.py` (not yet written).

## 6. Xcode Cloud

**In the tree today.** `fichero/ci_scripts/ci_post_clone.sh` refuses any scheme whose name has "Embedded" or
"App Store" and trusts the packages' plugins and macros; `fichero/ci_scripts/ci_pre_xcodebuild.sh` removes one keychain
entitlement for the test build (`ci.xcode-cloud-swift-only`). There is no `xcshareddata/xcodecloud` folder:
`find . -path '*xcodecloud*'` finds nothing, and `fichero/fichero.xcodeproj/xcshareddata/` holds only `xcschemes` and
`FicheroEngineEmbedInputs.xcfilelist`. What the owner began on the M4 is not in this tree, so it was not read; Xcode
Cloud keeps workflows in App Store Connect, and nothing under `xcshareddata` is needed for the plan below. The
harness side of TestFlight from Xcode Cloud is built and off (`local.ci.testflight-from-xcode-cloud`,
`local.ci.caps-and-fallback`).

**What Apple documents.**

- Three scripts, by name, in `ci_scripts` beside the project: `ci_post_clone.sh`, `ci_pre_xcodebuild.sh`,
  `ci_post_xcodebuild.sh`. A script cannot use `sudo`. "Files you create with a custom build script aren't available
  to other custom build scripts", and Xcode Cloud deletes them (A5).
- The build machine has macOS's and Xcode's tools (Apple names Python: it is Xcode's 3.9, which
  `scripts/preflight-embedded-engine.sh` lines 7 to 9 already found too old) and Homebrew, and a script may install with
  it and fetch from the network; Apple's own example runs `pod install` in the post-clone script (A6).
- Actions are Build, Test, Analyze and Archive. An archive's Deployment Preparation is None, TestFlight (Internal
  Testing Only), or TestFlight and App Store (A7). Developer ID is not among them, so the DMG and its notarization
  cannot come from Xcode Cloud.
- Derived data is kept between builds unless the workflow is set to Clean; a build for external TestFlight testers
  must be clean (A8). The workflow picks its Xcode and macOS from the versions Apple offers (A8).
- 25 compute hours a month come with the developer membership; 100 hours are US$49.99 a month (A9). Usage is the sum of
  the actions' time, not the wall clock.
- An action is cancelled at 120 minutes. This is Xcode Cloud's own error text as developers quote it (A10); the
  reference pages do not state it.

**What a Dev Embedded build would need there.** A post-clone script that installs Python 3.12 and uv with Homebrew;
then the project's own `Embed Fichero Server` phase runs `scripts/preflight-embedded-engine.sh`, which makes the
Briefcase app, installs every locked wheel (torch among them), then Kraken, then MLX, and compiles the Foundation
Models helper. No reader weights are fetched at build time (the install scripts name no model download); the two
spaCy models come as wheels. It needs no `sudo`. So it can be written. Its time on Xcode Cloud is not measured; on
the Pro the whole DMG takes over 2 hours by the owner's report, and the limit is 120 minutes.

**Does 25 hours cover it.**

| Use | Each | A month | Fits 25 h |
|---|---|---|---|
| Dev Embedded from source, nightly | 1.5 to 2 h, if it finishes inside the limit | 45 to 60 h | no |
| Dev Embedded from source, on release tags (weekly) | the same | 6 to 10 h | yes, with little left, and one slow build is a cancelled one |
| Swift build and test on every pull request and push (`ci.xcode-cloud-swift-only`'s table) | 15 to 25 min by that spec's estimate | 60 to 100 runs use all of it | only by starving TestFlight |
| TestFlight: iPhone and iPad archive, and the Mac archive with a prebuilt engine, on release tags | about 30 min each, to be measured | 4 to 5 h for a weekly release | **yes** |

### Behaviours: Xcode Cloud

- `hosted.xcode-cloud-is-for-testflight` [GAP] (#6600) — Xcode Cloud has exactly two workflows, both started by a
  release tag or branch of `[ci].testflight_refs` and by nothing else: `TestFlight iOS` (archive `Fichero (Dev Local)`
  for iOS, TestFlight and App Store) and `TestFlight Mac` (archive `Fichero (App Store)` for macOS, TestFlight and
  App Store). No test, pull-request or integration workflow runs there: those are on Actions, free. The post-clone
  script lets `Fichero (App Store)` through only with a prebuilt engine (next bullet) and still refuses every
  `Embedded` scheme, naming it. This replaces the workflow table of `ci.xcode-cloud-swift-only`, a spec change the
  owner rules by approving this spec; the edit goes in the same step. The workflows themselves are the owner's
  clicks in App Store Connect. Acceptance: the scripts' test below; the owner's two workflows produce one TestFlight
  build each from one tag. Test: `test_github_ci_files.py`, the Xcode Cloud scripts case extended (not yet written).
- `hosted.xcode-cloud-takes-a-prebuilt-engine` [GAP] (#6600) — for `Fichero (App Store)`, `ci_post_clone.sh` downloads
  the engine bundle that `hosted.engine-bundle-job` (or the release lane) published for that same commit, checks its
  SHA-256 and its provenance attestation, and unpacks it where the embed phase looks (the Briefcase staging folder
  that `scripts/preflight-embedded-engine.sh` line 17 names); the preflight, told the engine is prebuilt, checks only that
  the bundle's version stamp is the commit's and builds nothing. A missing bundle, a wrong hash or stamp, or a failed
  attestation stops the archive with that reason. No Python starts in a script. Whether a file the post-clone script
  puts in the checkout is still there for the build (A5 reads as if not; A6's `pod install` needs it to be) is the
  first thing the first run proves, and this bullet records the answer. Acceptance: the Mac archive holds an engine
  whose stamp is the tag's commit. Test: `test_xcode_cloud_prebuilt_engine.py` (the script against a local file
  server: good, missing, wrong hash, wrong stamp) (not yet written).
- `hosted.app-store-archive-has-no-sparkle` [PARTIAL] (#7106, #5730) — the App Store archive has no Sparkle inside.
  Built: the `Remove Sparkle (App Store)` phase and its guard (`config.mas-has-no-sparkle`). Not built: on Xcode
  Cloud, `ci_post_xcodebuild.sh` looks in the archive after an archive action and fails the build when
  `Sparkle.framework` or an `SUFeedURL` key is there. Test: `test_xcode_cloud_archive_has_no_sparkle.py` (not yet
  written).
- `hosted.xcode-cloud-budget` [PARTIAL] (#6589) — Xcode Cloud's month stays under 20 of its 25 hours. Built: the cap
  `[ci].xcode_cloud_hours_month`, the sum per month, the alert at 80% and the fallback to the local archive
  (`local.ci.caps-and-fallback`). Not built: the cap set (it is unset, so train and nightly CI are refused), and a
  first measured archive of each workflow recorded here in minutes. Acceptance: `harness.toml` sets the cap to 20 and
  `[ci].xcode_cloud_on` to `["release"]`. Test: `test_ci_settings_match_the_plan.py` under `fichero-builder/tests/`
  (not yet written).

## 7. How the Mac app is tested: one plan

| What | GitHub Actions | Xcode Cloud | The owner's Macs |
|---|---|---|---|
| Swift build, scheme Dev Local | **here**: `xcode-27`, every train and integration push | not here | fallback when Actions has no run in `[ci].wait_min` |
| Swift unit tests and the tests that run inside the app (`FicheroTests`, hosted in Fichero.app) | **here**, same job | not here | fallback, as above |
| iOS Simulator build, iPhone and iPad unit plans | **here**: `xcode-27`, nightly | not here | fallback |
| XCUITests, Mac (plan `fichero-ui-mac`) | report-only, nightly, until 20 runs are compared | not here | **here**: an unlocked GUI session, a real engine |
| XCUITests, iPhone and iPad simulators | later, after the Mac plan's comparison | not here | **here** |
| Launch and smoke of the built app | **here**: `xcode-27`, `macos-26`, `macos-15`; the client also on the two Intel images | not here | the notarized DMG's smoke, before publishing |
| The embedded engine's start | report-only: the bundle started on `macos-15` and `xcode-27`, health only | not here | **here**: plan `fichero-embedded`, and the DMG smoke with a model |
| Engine bundle build | report-only, to be measured | not from source | **here** until the hosted one is measured |
| TestFlight upload, iPhone, iPad and Mac | not here (it would put signing keys in GitHub) | **here**, on release tags | fallback: the local archive |
| DMG, Developer ID signing, notarization, Sparkle feed | not here | cannot (A7) | **here** |
| Perf, red-on-base, the pass on real Sequoia hardware | not here | not here | **here** |

The limits that shape it:

| | GitHub Actions (standard, public repository) | Xcode Cloud | The owner's Macs |
|---|---|---|---|
| Cost | free, unlimited (G6) | 25 h a month free (A9) | the owner's machines and time |
| Time | 6 h a job; 5 macOS jobs at once (G7) | 120 min an action (A10) | none |
| Machine | 3 cores, 7 GB, 14 GB disk; a virtual machine | Apple's; not stated | the iMac has 24 GB (`harness.toml` line 462); real GPUs |
| GUI session | yes by the image's set-up (G8); unproven for our UI plan | Apple runs UI tests; not used here | yes, when unlocked |
| macOS | 27, 26, 15, arm64 and Intel | the versions Apple offers with Xcode 27 | what is installed |
| Secrets | none needed for the plan | Apple holds the signing | the keychain |

What this takes off the iMac and the Air: every Swift build and unit-test rung of a train
(`hosted.swift-rungs-from-train-gate`), the two daily builds (`hosted.ios-simulator-build`), and the engine's unit
tier where `[check].actions` is on. What stays: the UI plans, the embedded plan, perf, the release. What is new and
on no Mac at all: every run on Sequoia and on Intel.

## Build order

Smallest first. Stage 1 changes no app code and tells us whether the rest is as small as it reads. Every step is one
lane's work and lands alone. A step that edits `project.pbxproj` says so; no other step touches it.

### Stage 1 — Measure on hosted runners

#### Step 1.1 — The Swift job runs on the Xcode 27 image
- Behaviours: `hosted.swift-job-on-xcode-27`
- Tests: fichero-server/tests/unit/scripts/test_github_ci_files.py
- Size: S

#### Step 1.2 — The floor probe: a compile at 15 that counts what is missing
- Behaviours: `floor.probe-compile-counts-the-gap`, `hosted.floor-probe-job`
- Tests: test_floor_probe.py, fichero-server/tests/unit/scripts/test_github_ci_files.py
- Depends on: 1.1
- Size: S

#### Step 1.3 — The engine's macOS-only tests also run on Sequoia
- Behaviours: `hosted.engine-macos-on-sequoia`
- Tests: fichero-server/tests/unit/scripts/test_github_ci_files.py
- Size: S

### Stage 2 — The Mac app compiles for macOS 15

#### Step 2.1 — Liquid Glass falls back to the system material
- Behaviours: `floor.glass-falls-back-to-material`
- Tests: PlatformFallbackTests.swift
- Depends on: 1.2
- Size: S

#### Step 2.2 — The toolbar and the sidebar compile for 15
- Behaviours: `floor.toolbar-and-sidebar-compile-on-15`
- Tests: ToolbarFloorTests.swift
- Depends on: 2.1
- Size: S

#### Step 2.3 — Engine reachability without the 26-only observation sequence
- Behaviours: `floor.reachability-without-observations`
- Tests: EngineReachabilityStoreTests.swift
- Depends on: 1.2
- Size: S

#### Step 2.4 — The Foundation Models helper builds for 15 and says what it needs
- Behaviours: `floor.fm-helper-builds-for-15`, `floor.apple-intelligence-says-needs-26`
- Tests: test_fm_bridge_floor.py, test_check_swiftc_floor.py, test_apple_intelligence_needs_26.py, AppleIntelligenceUnavailableRowTests.swift
- Depends on: 1.2
- Size: M

#### Step 2.5 — The Mac deployment target is 15.0 (edits project.pbxproj, the package and the guard)
- Behaviours: `floor.mac-target-is-15`, `floor.update-feed-matches-the-build`
- Tests: fichero-server/tests/unit/scripts/test_platform_floor_to_spec.py, test_appcast_minimum_is_the_builds.py
- Depends on: 2.1, 2.2, 2.3, 2.4
- Size: M

### Stage 3 — Proved on Sequoia

#### Step 3.1 — The built app is launched on Sequoia, Tahoe and 27
- Behaviours: `hosted.launch-on-sequoia`
- Tests: test_launch_smoke.py, fichero-server/tests/unit/scripts/test_github_ci_files.py
- Depends on: 1.1
- Size: S

#### Step 3.2 — The engine bundle is checked for 15, and its Apple calls are listed
- Behaviours: `floor.engine-bundle-is-15`, `floor.engine-apple-calls-are-audited`
- Tests: test_bundle_min_os.py, test_apple_calls_table_is_complete.py
- Depends on: 1.3
- Size: M

#### Step 3.3 — The engine bundle is built and started on hosted runners
- Behaviours: `hosted.engine-bundle-job`, `hosted.embedded-engine-starts`
- Tests: test_engine_start_smoke.py, fichero-server/tests/unit/scripts/test_github_ci_files.py
- Depends on: 2.4, 3.2
- Size: M

#### Step 3.4 — One pass by hand on a Sequoia Mac before the first release that claims 15
- Behaviours: `floor.sequoia-pass-by-hand`
- Tests: test_release_signoff_names_sequoia.py
- Depends on: 2.5, 3.1
- Size: S

### Stage 4 — The client app

#### Step 4.1 — A client build never starts an engine
- Behaviours: `thin.never-starts-an-engine`
- Tests: ClientProvisioningTests.swift
- Depends on: 2.5
- Size: S

#### Step 4.2 — The Client configuration and scheme (edits project.pbxproj)
- Behaviours: `thin.is-a-configuration`, `thin.is-its-own-app`, `intel.standalone-is-not-built-without-a-ruling`
- Tests: test_check_client_configuration.py, test_engine_bundle_is_arm64_only.py
- Depends on: 4.1
- Size: M

#### Step 4.3 — The client is a universal binary
- Behaviours: `thin.universal-binary`
- Tests: test_check_universal_app.py
- Depends on: 4.2
- Size: S

#### Step 4.4 — The connect window is the first window, and a host it cannot talk to is named
- Behaviours: `thin.first-window-is-connect`, `thin.refuses-an-engine-it-cannot-talk-to`
- Tests: ClientConnectUITests.swift, ClientContractAlertTests.swift
- Depends on: 4.2
- Size: M

#### Step 4.5 — One table turns off what needs an engine on this Mac
- Behaviours: `thin.local-engine-features-are-off-by-one-rule`
- Tests: ClientCapabilityTableTests.swift
- Depends on: 4.2
- Size: M

#### Step 4.6 — Import from the client sends the file
- Behaviours: `thin.import-sends-the-file`
- Tests: test_client_import_uploads.py, ClientImportTests.swift
- Depends on: 4.5
- Size: M

#### Step 4.7 — The client is launched on Intel and Apple silicon, Sequoia to 27
- Behaviours: `hosted.client-launches-on-intel`
- Tests: fichero-server/tests/unit/scripts/test_github_ci_files.py
- Depends on: 3.1, 4.3, 4.4
- Size: S

#### Step 4.8 — The release lane ships the client DMG and its feed
- Behaviours: `thin.release-is-a-dmg`
- Tests: fichero-builder/tests/test_release_run.py
- Depends on: 4.7
- Size: M

### Stage 5 — The iOS floor (after the owner chooses 26 or 18)

#### Step 5.1 — The chosen iOS floor compiles and is the target (edits project.pbxproj)
- Behaviours: `floor.ios-cost`
- Tests: fichero-server/tests/unit/scripts/test_platform_floor_to_spec.py, ToolbarFloorTests.swift
- Depends on: 2.5
- Size: M

#### Step 5.2 — The release sign-off names the device at the floor's iOS
- Behaviours: `hosted.no-old-ios-anywhere`
- Tests: test_release_signoff_names_ios_floor_device.py
- Depends on: 5.1
- Size: S

### Stage 6 — Hosted runners take the Swift checks off the Macs

#### Step 6.1 — The iOS Simulator build and the daily builds come from Actions
- Behaviours: `hosted.ios-simulator-build`
- Tests: test_daily_builds_from_actions.py
- Depends on: 1.1
- Size: S

#### Step 6.2 — A green hosted Swift job spares the local build and Swift-test rungs
- Behaviours: `hosted.swift-rungs-from-train-gate`
- Tests: fichero-builder/tests/test_ci_train.py
- Depends on: 1.1
- Size: M

#### Step 6.3 — The Mac UI plan runs on Actions, report-only
- Behaviours: `hosted.ui-tests-report-only`
- Tests: fichero-server/tests/unit/scripts/test_github_ci_files.py
- Depends on: 1.1
- Size: M

### Stage 7 — Xcode Cloud uploads to TestFlight

#### Step 7.1 — Two TestFlight workflows and nothing else, inside the hours
- Behaviours: `hosted.xcode-cloud-is-for-testflight`, `hosted.xcode-cloud-budget`
- Tests: fichero-server/tests/unit/scripts/test_github_ci_files.py, test_ci_settings_match_the_plan.py
- Size: S

#### Step 7.2 — The Mac archive takes a prebuilt engine
- Behaviours: `hosted.xcode-cloud-takes-a-prebuilt-engine`
- Tests: test_xcode_cloud_prebuilt_engine.py
- Depends on: 3.3, 7.1
- Size: M

#### Step 7.3 — The App Store archive is checked for Sparkle on Xcode Cloud (#7106)
- Behaviours: `hosted.app-store-archive-has-no-sparkle`
- Tests: test_xcode_cloud_archive_has_no_sparkle.py
- Depends on: 7.1
- Size: S

The cost of each recommendation, in steps:

| Recommendation | Steps | Where |
|---|---|---|
| Mac floor at macOS 15 | 10 (1 to measure, 5 for the code and the target, 4 to prove it) | Steps 1.2, 2.1 to 2.5, 3.1 to 3.4 |
| The client app, universal | 8 | Stage 4 |
| iOS floor at 26 (recommended) | 2 | Stage 5 |
| iOS floor at 18 instead | 4: Stage 5, and two more for the iOS-only fallbacks and a second look to keep | Stage 5 |
| Intel standalone, cloud only (not recommended) | about 14, and a standing cost | not in this order |
| Actions takes the Swift checks | 5 | Steps 1.1, 1.3, 6.1 to 6.3 |
| Xcode Cloud for TestFlight only | 3 | Stage 7 |

## Decisions

- 2026-11-28 owner: q.26 The macOS floor: stay on 26 for 1.0? Answer: macOS 15 now (from the platform-floor spec, Q1); ask again about 14 for the client alone. (moved from the questions list, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|---|---|---|---|
| Pure rule (Swift) | y | the availability branches; the client's provisioning; the capability table | `PlatformFallbackTests.swift`, `ClientProvisioningTests.swift`, `ClientCapabilityTableTests.swift` (to write, under `fichero/Tests/Unit/general/`) |
| Availability (Swift) | y | the compile at the floor is the availability proof | job `floor-probe`, then the ordinary build once the target is 15.0 |
| Backend (pytest) | y | the helper's floor, the bundle's minimum OS, the import upload, "needs macOS 26" | `test_fm_bridge_floor.py`, `test_bundle_min_os.py`, `test_client_import_uploads.py`, `test_apple_intelligence_needs_26.py` (to write) |
| Guards and workflow shape (pytest) | y | the targets, the Client configuration, the workflow's jobs and labels, the Xcode Cloud scripts | `test_platform_floor_to_spec.py`, `test_github_ci_files.py` (both exist under `fichero-server/tests/unit/scripts/`; cases to add) |
| Builder (pytest) | y | Swift rungs from the train gate, daily builds from Actions, the client release stage | `test_ci_train.py`, `test_release_run.py` (exist under `fichero-builder/tests/`; cases to add) |
| MCP | n | | |
| CLI | n | | |
| Click-around (XCUITest, Mac) | y | the client's connect window, first launch to library | `ClientConnectUITests.swift` (to write, under `fichero/Tests/UI/mac/`) |
| iPhone (iOS) and iPad | y, Stage 5 only | the toolbar at the chosen floor, on a device by hand | `ToolbarFloorTests.swift`; the release sign-off |
| Hosted launch | y | the app starts on macOS 15, 26 and 27, and the client on Intel | jobs `launch`, `embedded-engine-starts` |
| Load (#4634) | n | | |

Hard gate: the compile at the floor, the guard on the targets, and the launch on Sequoia. The rest is tracked debt,
listed so it is not forgotten.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|---|---|---|---|
| User | what Fichero runs on; the client app | y | the user manual's requirements page (the maintainer's; this spec keeps its facts) |
| Contributor | the floor, the client configuration, where each test runs | y | this spec; `docs/contributor_manual/bundling-backend.md` (the engine's Apple calls); `testing/xcode-build-configs.md` (the matrix and the floor lines, edited in Step 2.5) |
| Contributor | hosted CI | y | `harness/github-ci.md` (the Swift job, the Xcode Cloud table, edited in Steps 1.1 and 7.1) |
| AI / agent | MCP tool description | n | |
| Scripter | CLI `--help` | n | |
| Reference | release notes: the first release for macOS 15 and the first client | y | `RELEASE_NOTES.md`, by the release lane |

## Accessibility identifiers

For `ClientConnectUITests.swift`; the nearby list and the address field already exist in
`MacRemoteClientPairingSection.swift`, and the step that builds the client window gives them these ids if they have
none:

| Id | Is |
|---|---|
| `client.connect.window` | the connect window |
| `client.connect.nearby.row.<host>` | one Mac found nearby |
| `client.connect.address` | the address field |
| `client.connect.button` | Connect |
| `client.connect.empty` | the "No Macs found on this network" line |
| `client.connect.progress` | the "Connecting to…" line |
| `client.connect.error` | the one alert |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `client.connect.address` | Connect by address… | "The host's name or address, as its Sharing settings show it" | to add in Step 4.4 | [MISSING] |
| `client.connect.button` | Connect | "Connect to this Mac" | to add in Step 4.4 | [MISSING] |
| a control that needs an engine on this Mac | its own label, unchanged | "Runs on the Mac that holds the library" | to add in Step 4.5 | [MISSING] |
| the on-device model's row before macOS 26 | its own label, unchanged | "Needs macOS 26" | to add in Step 2.4 | [MISSING] |

## What was not checked

- A compile of the whole app at a floor of 15, or of the client for x86_64 (Steps 1.2 and 4.3 are those compiles).
- The time and memory of our Swift build on a standard hosted runner, and whether our UI plan runs in its session.
- The time of any archive on Xcode Cloud, and whether a file placed by the post-clone script survives to the build.
- The size of the engine bundle and the time of its build on anything but the owner's Macs.
- The engine's PyObjC calls against macOS 15 (Step 3.2).
- Apple's sentence that Tahoe is the last macOS for Intel, from an Apple page; the two compatibility lists stand in.
- Which iPhones run iOS 18 and iOS 26 (Apple's lists were not read): question 2's recommendation rests on the step
  counts only.
- The Xcodes on the arm64 `macos-15` image, and the contents of #7106 (the brief names it for Sparkle in the App Store
  build; the tracker was not readable from the worker).
