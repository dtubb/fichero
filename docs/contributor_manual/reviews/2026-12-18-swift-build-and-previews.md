# Swift builds and previews: why they are slow (#swift-build-profile-1218)

Owner, 2026-12-18: why are SwiftUI previews and Swift builds slow? This note reads the code and the project settings;
it fixes nothing.

## What could not be measured

**The build profile (item 1) was not taken: the slowest 20 functions and expressions are missing.** The profile needs
`-Xfrontend -warn-long-function-bodies=150 -Xfrontend -warn-long-expression-type-checking=150` on a real compile.
`builder-try --compile` takes no flags, the build step in `.github/workflows/swift.yml` passes none and pipes
`xcodebuild` through `tail -n 200`, which drops the warnings. A worker may not run `xcodebuild`. Getting the profile
needs a workflow change (step 1 below), which is a fix, not a measurement. No millisecond figure in this note is
measured; the estimates in the ranked steps are labelled as such.

## The 20 largest Swift files (lines, `git ls-files`, 3,499 Swift files)

App sources only (tests excluded, they are not compiled for a preview). The app target is 2,010 files and 306,380 lines.

| Lines | File |
|---|---|
| 1170 | `fichero/fichero/Views/Library/ViewModes/Canvas/3D/SpaceSceneView.swift` |
| 994 | `fichero/fichero/FicheroApp.swift` |
| 939 | `fichero/fichero/Services/DocumentService.swift` |
| 910 | `fichero/fichero/Models/RecipeSetupStore.swift` |
| 904 | `fichero-server/bin/fm-bridge/FmBridge.swift` (separate tool, not the app target) |
| 819 | `fichero/fichero/Models/LibraryManager.swift` |
| 792 | `fichero/fichero/Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift` |
| 751 | `fichero/fichero/Views/Library/ViewModes/Canvas/2D/CanvasSceneView.swift` |
| 736 | `fichero/fichero/Views/Shell/ContentView/Layout/ContentView+DetailLayout.swift` |
| 736 | `fichero/fichero/Views/Shell/ContentView/ContentView.swift` |
| 729 | `fichero/fichero/Views/Shell/ContentView/Layout/ContentView+RootLayout.swift` |
| 728 | `fichero/fichero/Models/LibraryManager+Helpers.swift` |
| 715 | `fichero/fichero/Models/DocumentStore.swift` |

The next largest files are tests (the largest is 2,805 lines, `ImportedPageDrawsItsBoxesTests.swift`); the remaining app
files in the top 20 are under 715 lines. File size is a weak proxy: the compiler's cost is in single expressions, which
only the profile shows. No file is large enough that splitting it alone would change build time much.

## Previews: what one compiles and starts

- **Everything in the app target compiles for a preview.** The app is one target of 2,010 files and about 306,000 lines;
  349 files carry a `#Preview` or `PreviewProvider` (checked with `git grep`), and every preview, including a sidebar
  row (`Views/Sidebar/ItemRow/SidebarItemRow.swift`), is built inside that target. Xcode builds the target's module
  and its package dependencies to render one view, so a preview of a small row costs a build of the changed module,
  not of that row. `ENABLE_PREVIEWS = YES` is set in the app's configurations; the Debug/Dev configurations use
  `-Onone` and `dwarf` (incremental), and whole-module mode is set only in the Release and Beta configurations, so
  preview builds are not forced into whole-module.
- **The App init runs, but is cut short.** The preview host runs `FicheroApp.init()` (`FicheroApp.swift:199`). With
  `XCODE_RUNNING_FOR_PREVIEWS=1` it does not close the engine-ready gate (`interactiveLaunch` is false), and returns
  before the installer prompt and `LibraryManager.shared.restoreSavedLibraries()` (`FicheroApp.swift:232-238`), so no
  DuckDB file is opened. `EngineConfig+Launch.swift:192` also reads the flag. `EngineConfig.migrateLegacyHostKeyIfNeeded()`
  runs first (a defaults read and write), and `FicheroApp.swift:42` and `:68` skip their work under previews. So the
  engine, database and network are not started by a preview. The cost of a preview is the compile, not the start.
- Not measured: how long a preview takes after an edit, and whether package dependencies (14 package references in the
  project) rebuild on each preview. Needs Xcode on the maintainer's Mac.

## Caching

- `COMPILATION_CACHE_ENABLE_CACHING=YES` is passed on the command line in CI only: `swift.yml` (both modes),
  `swift-shards.yml` and `tests.yml`. It is **not** in `project.pbxproj`, so a local Xcode build and a preview do not use
  the compilation cache; the gates (if they build locally with their own command) get it only if they pass it.
- `SWIFT_ENABLE_EXPLICIT_MODULES` is set nowhere in the project or the workflows. Whether Xcode 27 turns it on by
  default is not checked here (no Xcode on a worker): say so and verify with `xcodebuild -showBuildSettings` on the
  gate before relying on it.
- What turning the project-level setting on would change: local and preview builds would share the compiler's content
  cache, so a rebuild of unchanged files, and a switch between branches, would reuse object code instead of
  recompiling. The `swift.yml` run already has it on for its own cache, so its speed would not change; the gains are on
  the Macs that build by hand and on the gates if they do not pass the flag. Explicit modules would make module builds
  a separate, cacheable step and are a precondition for the compilation cache to hit well; they can break a build that
  imports a module implicitly, so try them on `swift.yml` first.
- The Release and Beta configurations are whole-module, which cannot use incremental compilation: a Release build
  always recompiles the 306,000 lines.

## Proposed steps, ranked by minutes saved per build (estimates, to be confirmed by step 1)

1. **Take the profile.** Add a manual `workflow_dispatch` input to `swift.yml` that appends the two `-warn-long-*`
   flags and stops piping the build through `tail -n 200` into a log artifact; then read the 20 worst functions. Saves
   nothing itself; every later step depends on it. 0 min, unblocks the rest.
2. **Put `COMPILATION_CACHE_ENABLE_CACHING=YES` in the project's Debug and Dev configurations**, so local builds and
   previews use it, and check `-showBuildSettings` for `SWIFT_ENABLE_EXPLICIT_MODULES`. Estimate: a warm rebuild after
   a branch switch drops from a full recompile to the changed files; minutes per switch on a 306,000-line target.
3. **Fix the worst expressions the profile names.** Typical cause in SwiftUI is a large `body` or a chained literal
   expression; split it or give the intermediate a type. Estimate: each expression over 1 s is 1 s off every full
   build; the sum is for the profile to say.
4. **Split the app target into modules** (Models, Services, Views) so a preview recompiles one module, not 2,010 files.
   Largest win for previews (estimate: from a build of the whole target to the changed module, minutes to seconds),
   and the largest change; do it after steps 1 to 3 show where the time is.
5. **Give previews a lean scheme or configuration** that builds only the app target with `-Onone`, no dSYM and no
   embedded engine, if the profile shows the Dev Embedded configuration building more than a preview needs. Estimate:
   unknown until the profile of a preview build is taken on the maintainer's Mac.
