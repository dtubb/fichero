# Platform floor and CI — Design Spec (#5730, #6600)

> Milestone: platform-floor-and-ci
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

1. **Which Intel MacBook Airs are the audience?** Apple's list for Sequoia has one Intel MacBook Air, the 2020 one;
   the 2018 and 2019 Intel Airs stop at Sonoma 14 (Sources, A2 and A3). A floor of 15 reaches the 2020 Air and not the two
   before it. *Recommendation:* keep 15 for both apps now. The full app cannot go lower (the engine's own bundle is
   built for 15.0 and one of its wheels needs 15.0, `floor.engine-bundle-is-15`). Ask again for the client alone once
   it exists: Step 1.2's probe run with 14.0 gives the count in one run.
2. **The iOS floor: 26 or 18.** By reading: iOS 26 needs 2 APIs gated at 6 places in one file; iOS 18 needs 10 APIs
   at 26 places in 16 files, and the Liquid Glass fallbacks of the Mac work are shared (`floor.ios-cost`).
   *Recommendation:* iOS 26, in Stage 5, after the Mac floor: it is 2 steps. iOS 18 is 4 steps and adds a second look to
   keep working on the phone. Hosted CI cannot run either old iOS (`hosted.no-old-ios-anywhere`): it would be tested
   by hand on a device.
3. **Sequoia looks different.** Liquid Glass does not exist before macOS 26. The fallback is the system material in
   the same shape, and toolbars without the glass grouping. *Recommendation:* accept it, with one fallback file
   (`floor.glass-falls-back-to-material`); no attempt to imitate glass.
4. **Apple Intelligence on Sequoia.** The on-device model (Foundation Models) needs macOS 26. *Recommendation:* on 15
   the feature is listed and says "needs macOS 26" (`floor.apple-intelligence-says-needs-26`), as
   `platform.needs-27-said-plainly` already asks for 27.
5. **Is the client its own app?** A client installed beside the full app, or updated into it by mistake, is the
   risk: a full build is arm64 only and would not start on an Intel Mac. *Recommendation:* its own name ("Fichero
   Client" is a placeholder), its own bundle identifier and its own update feed, built as one more configuration of
   the one target (`thin.is-a-configuration`), as the Mac App Store build is.
6. **Build the Intel standalone at all?** Costed in "Intel standalone" below: about 14 steps in 3 stages, a second
   set of pinned dependencies that can no longer take security fixes (8 locked packages have no Intel wheel), and a
   third artifact to test at every release. Tahoe is the last macOS for Intel. *Recommendation:* no. The client covers
   Intel Macs; a person with no Apple silicon Mac to connect to is served by an engine on a server
   (`compute/linux-server-image.md`). If yes, it starts only after Stage 4.
7. **Dev Embedded on Xcode Cloud.** It can be made to run and it is a poor use of the hours: a from-source engine
   build is the longest thing we build (over 2 hours for the DMG on the Pro, by the owner's report), an Xcode Cloud
   action is cancelled at 120 minutes, and the free 25 hours a month would buy about ten such builds and nothing
   else (`hosted.xcode-cloud-budget`). *Recommendation:* Xcode Cloud archives and uploads to TestFlight (iPhone, iPad
   and Mac) on release tags only, and takes the engine as a prebuilt bundle; every test runs on GitHub Actions, which
   is free and has a 6 hour limit; the Macs keep what needs a real Mac. The one plan is under "How the Mac app is
   tested".
8. **When does a hosted check become required?** *Recommendation:* as `local.ci.train-lands-on-green-checks` already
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
| The engine bundle | `min_os_version = "15.0"`, `universal_build = false`, Python 3.12 | `fichero-server/pyproject.toml` lines 207 to 209 |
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

- `floor.probe-compile-counts-the-gap` [GAP] (#5730) — one command compiles the Mac app and the client package at a
  named floor without committing any change and prints the availability errors: how many, and each as file, line and
  API. It sets the deployment target on the build command and, in its own checkout only, the package's `platforms`.
  It runs for macOS 15.0 (and 14.0 on request), and for the iOS Simulator at 26.0 and 18.0. Acceptance: on the tree
  of this spec the macOS 15.0 run lists the 17 places of section 2 or says which of them the reading got wrong; on a
  tree where every place has its fallback it prints 0 and exits 0. Test: `test_floor_probe.py` under
  `fichero-server/tests/unit/scripts/` (the parser, over a saved build log) (not yet written); the run itself is job
  `floor-probe` of `hosted.floor-probe-job`.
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

**The cost of the Mac floor, in steps:** 9 (Stage 1's probe, then Stage 2 and Stage 3 of the build order), of which
the code changes are 4 small ones (17 places in 9 files, and the helper). The risk is not the count: it is what only
shows when running on Sequoia.
