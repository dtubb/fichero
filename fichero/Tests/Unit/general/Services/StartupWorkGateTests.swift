@testable import Fichero
import Foundation
import Testing

/// Launch-cost regressions are silent: every one this week (#3928, #3936, #3945)
/// shipped without an error, a log line, or a failing test, and was found by hand.
/// #3946's fix is to **assert on the WORK, not the clock** — a wall-clock budget on
/// a dev Mac flakes and gets `@skip`ed, but the deterministic shape of the launch
/// path does not. Each assertion here names a real regression the codebase already
/// paid for, and costs nothing: it reads source, needs no engine, cannot flake.
///
/// Source-level (mirroring `LaunchPathNoModalTests`) because these invariants are
/// structural. Watching them at runtime would mean launching the real app and the
/// 1 GB engine — the exact thing #3968 shows the UI harness cannot reliably do.
struct StartupWorkGateTests {
    private static func appSource(_ relativePath: String) throws -> String {
        let url = try AppSource.root()
            .appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    // #4024: EmbeddedBackendService.swift was split into
    // EmbeddedBackendService.swift (core) + +Lifecycle/+Ports/+Readiness/
    // +Spawn/+TLS/+Tokens.swift. The TLS-prep function (nonisolated,
    // Task.detached, waitUntilExit()) now lives in
    // EmbeddedBackendService+TLS.swift, so read core + that extension.
    private static func embeddedBackendServiceSource() throws -> String {
        try [
            "Services/EmbeddedBackendService.swift",
            "Services/EmbeddedBackendService+Lifecycle.swift",
            "Services/EmbeddedBackendService+Ports.swift",
            "Services/EmbeddedBackendService+TLS.swift"
        ]
        .map { try Self.appSource($0) }
        .joined(separator: "\n")
    }

    /// Assert `needle` appears within `window` characters *before* the first
    /// occurrence of `anchor` — i.e. `anchor` is lexically enclosed by `needle`.
    /// A cheap "B is wrapped by A" check that survives whitespace/formatting churn.
    private static func expectEnclosedBy(
        _ source: String,
        anchor: String,
        by needle: String,
        within window: Int = 400,
        _ comment: Comment
    ) throws {
        let anchorRange = try #require(
            source.range(of: anchor), "expected to find \(anchor) in source"
        )
        let start = source.index(
            anchorRange.lowerBound,
            offsetBy: -window,
            limitedBy: source.startIndex
        ) ?? source.startIndex
        let preface = source[start..<anchorRange.lowerBound]
        #expect(preface.contains(needle), comment)
    }

    /// Return the brace-balanced body of the first function whose declaration
    /// contains `declaration`. Lets a test assert "X happens *inside* this
    /// function" without a fragile character window that breaks as the body grows.
    private static func functionBody(containing declaration: String, in source: String) throws -> Substring {
        let declRange = try #require(
            source.range(of: declaration), "expected to find \(declaration) in source"
        )
        let openBrace = try #require(
            source.range(of: "{", range: declRange.upperBound..<source.endIndex),
            "expected an opening brace after \(declaration)"
        )
        var depth = 0
        var index = openBrace.lowerBound
        while index < source.endIndex {
            let character = source[index]
            if character == "{" { depth += 1 }
            if character == "}" {
                depth -= 1
                if depth == 0 {
                    return source[openBrace.upperBound..<index]
                }
            }
            index = source.index(after: index)
        }
        Issue.record("unbalanced braces after \(declaration)")
        return source[openBrace.upperBound..<source.endIndex]
    }

    @Test("iOS main window injects FeatureManager before mounting the workspace")
    func iosMainWindowInjectsFeatureManager() throws {
        let source = try Self.appSource("FicheroApp_iOS.swift")
        let detailScene = try #require(source.range(of: "WindowGroup(\"Document\""))

        #expect(source[..<detailScene.lowerBound].contains(".environment(FeatureManager.shared)"))
    }

    /// #3945: the engine spawn is an APP event, owned by the AppDelegate's
    /// `applicationWillFinishLaunching` (moved from DidFinish by #5228 so the engine starts
    /// before the first window is built), not a window's `.task`. A window is not an
    /// engine, so opening one must not be what starts (or fails to start) it — the
    /// symptom behind #3968, where no window materialised and nothing ever spawned.
    @Test("engine spawn is triggered from the AppDelegate, not a window .task")
    func engineSpawnIsAppScoped() throws {
        let source = try Self.appSource("FicheroApp.swift")
        #expect(
            source.contains("func applicationWillFinishLaunching"),
            "the app-level launch hook must exist to own the spawn"
        )
        try Self.expectEnclosedBy(
            source,
            anchor: "controller.start()",
            by: "applicationWillFinishLaunching",
            within: 600,
            "the engine start must live in applicationWillFinishLaunching (#3945, #5228)"
        )
        // The pre-#3945 shape hung the spawn off a window's `.task { await
        // backendService.start() }`. If that call reappears in the App/Scene
        // source, the spawn is window-gated again.
        #expect(
            !source.contains("backendService.start"),
            "the window must not start the engine; the app-scoped controller does (#3945)"
        )
    }

    /// #3362/#3945: a macOS window is an observation surface, not an engine
    /// lifecycle trigger. Mounting another window or tab must compose the shared
    /// UI root only; its Scene closure cannot start or reconnect the backend.
    @Test("main WindowGroup observes UI without owning backend lifecycle")
    func mainWindowDoesNotOwnBackendLifecycle() throws {
        let source = try Self.appSource("FicheroApp.swift")
        let mainWindow = try Self.functionBody(
            containing: "WindowGroup(\"Fichero\", id: \"main\")", in: source
        )

        #expect(
            mainWindow.contains("libraryWindowRoot(seed: nil)"),
            "the main WindowGroup should compose the shared UI root (#3362)"
        )
        for forbiddenWork in [
            ".task",
            "controller.start()",
            "controller.retry()",
            "backendService.start()",
            "connectBackend(",
            "shouldReuseExistingConnection("
        ] {
            #expect(
                !mainWindow.contains(forbiddenWork),
                "the main WindowGroup must not invoke \(forbiddenWork) (#3362)"
            )
        }

        try Self.expectEnclosedBy(
            source,
            anchor: "controller.start()",
            by: "applicationWillFinishLaunching",
            within: 600,
            "the AppDelegate retains startup ownership (#3362)"
        )
    }

    /// #3936: the TLS-prep subprocess spawns the ~1 GB engine and blocks on
    /// `waitUntilExit()` for ~2.7s on every first/dev launch. It must run OFF the
    /// main actor — the cache lookup stays on main, the subprocess is `Task.detached`.
    @Test("the TLS-prep subprocess is dispatched off the main actor")
    func tlsPrepRunsOffMainActor() throws {
        let source = try Self.embeddedBackendServiceSource()
        try Self.expectEnclosedBy(
            source,
            anchor: "runEngineTLSPrep(",
            by: "Task.detached",
            "the TLS subprocess must be spawned in a detached task, not on @MainActor (#3936)"
        )
    }

    /// #3936/#3928: the blocking `process.waitUntilExit()` on the TLS path is only
    /// safe because its owner is `nonisolated` — a plain method on this @MainActor
    /// class would run the 2.7s wait on the main actor and freeze first frame.
    /// This pins the isolation, so demoting it back to main-actor fails loudly.
    @Test("the launch TLS-prep function is nonisolated, keeping its blocking wait off-main")
    func tlsPrepBlockingWaitIsOffMain() throws {
        let source = try Self.embeddedBackendServiceSource()
        #expect(
            source.contains("nonisolated private static func runEngineTLSPrep"),
            "runEngineTLSPrep must stay nonisolated so its waitUntilExit() cannot run on @MainActor (#3936)"
        )
        // The blocking wait must live INSIDE that nonisolated function — not have
        // been hoisted onto a @MainActor caller. `EmbeddedBackendService` is a
        // @MainActor class, so any waitUntilExit() outside a nonisolated member
        // blocks first frame.
        let body = try Self.functionBody(
            containing: "nonisolated private static func runEngineTLSPrep", in: source
        )
        #expect(
            body.contains("process.waitUntilExit()"),
            "the TLS subprocess wait must stay inside the nonisolated function (#3928/#3936)"
        )
    }

    /// #3928: Release embedded launch enters `spawnAndAdoptEmbeddedEngine` on the
    /// main actor before a first frame, then preflights :8765 via `resolvePortConflict`.
    /// The helpers shell out to pgrep/ps/lsof and wait for ports to clear, so the
    /// caller must await async/off-main work rather than doing synchronous sleeps or
    /// `waitUntilExit()` on the main actor.
    @Test("launch port preflight is async and keeps blocking probes off main")
    func portPreflightBlockingWorkIsOffMain() throws {
        let source = try Self.embeddedBackendServiceSource()
        let spawnBody = try Self.functionBody(
            containing: "private func spawnAndAdoptEmbeddedEngine", in: source
        )
        #expect(
            spawnBody.contains("try await resolvePortConflict()"),
            "releaseEmbedded launch must await async port preflight instead of blocking @MainActor (#3928)"
        )

        // #4902: `resolvePortConflict` gained two defaulted params (#4896's
        // testability seam) — match by name, not the old no-args signature.
        #expect(
            source.contains("func resolvePortConflict("),
            "resolvePortConflict is reached from the main-actor launch path and must remain async (#3928)"
        )
        #expect(
            source.contains(") async throws -> PortResolution {"),
            "resolvePortConflict is reached from the main-actor launch path and must remain async (#3928)"
        )
        // The declaration's own default-parameter closures contain `{` (the
        // production `sweep` default), so bounding on "func resolvePortConflict("
        // would hand functionBody a closure's brace instead of the function's
        // own — anchor on the signature's END instead, right before its real
        // opening brace.
        let preflightBody = try Self.functionBody(
            containing: ") async throws -> PortResolution", in: source
        )
        // #4896/#4902: the sweep itself moved to its own named seam
        // (`awaitedOrphanSweep`), called from here via the injected `sweep`
        // parameter — so THIS body no longer shells out directly. Check the
        // off-main claim against where the detached task actually lives now.
        #expect(
            preflightBody.contains("await sweep()"),
            "resolvePortConflict must await the orphan sweep before deciding, not shell out directly (#3928/#4896)"
        )
        // `awaitedOrphanSweep`'s OWN default parameter is `terminate: ... = {
        // EmbeddedBackendService.terminateOrphanEngines() }` — another `{`
        // ahead of the real body, the identical trap `functionBody` hit above.
        // Bound on the function's own closing brace instead (the "\n    }"
        // body-boundary pattern, as elsewhere this delivery).
        let declStart = try #require(source.range(of: "func awaitedOrphanSweep("))
        let signatureEnd = try #require(
            source.range(of: ") async {", range: declStart.upperBound..<source.endIndex)
        )
        let sweepBodyEnd = try #require(
            source.range(of: "\n    }", range: signatureEnd.upperBound..<source.endIndex)
        )
        let sweepBody = source[signatureEnd.upperBound..<sweepBodyEnd.lowerBound]
        #expect(
            sweepBody.contains("Task.detached") && sweepBody.contains("terminate()"),
            "the orphan sweep shells out and must run off the main actor (#3928)"
        )
        #expect(
            preflightBody.contains("await Self.waitForPortToClear"),
            "port-clear waits must suspend instead of sleeping the main actor (#3928)"
        )
    }

    @Test("launch port wait uses Task.sleep, not Thread.sleep")
    func portWaitDoesNotThreadSleepOnLaunchPath() throws {
        let source = try Self.embeddedBackendServiceSource()
        let body = try Self.functionBody(
            containing: "nonisolated static func waitForPortToClear", in: source
        )
        #expect(!body.contains("Thread.sleep"), "launch port wait must not block a thread (#3928)")
        #expect(body.contains("Task.sleep"), "launch port wait should suspend cooperatively (#3928)")
    }

    @Test("the reused-TLS launch path sweeps orphans inside a detached task")
    func reusedTLSLaunchSweepIsOffMain() throws {
        let source = try Self.appSource("Services/EmbeddedBackendService+Spawn.swift")
        let call = try #require(source.range(of: "Self.sweepOrphanEnginesIfAllowed()"))
        let preface = source[source.startIndex..<call.lowerBound]
        let detached = try #require(preface.range(of: "Task.detached", options: .backwards))
        #expect(
            !preface[detached.upperBound...].contains("\n    }\n"),
            "the orphan sweep (pgrep, ps, Thread.sleep) must sit inside the detached task, not on the main actor (#3928)"
        )
    }

    @Test("quit waits for the engine with stopAndAwaitExit, never the blocking stop()")
    func quitTeardownDoesNotBlockMain() throws {
        let source = try Self.appSource("FicheroApp.swift")
        let body = try Self.functionBody(
            containing: "func applicationShouldTerminate", in: source
        )
        #expect(body.contains("stopAndAwaitExit"), "quit must reap the engine through the awaiting path (#3979)")
        #expect(
            !body.contains("controller.stop()"),
            "quit must not call the blocking stop() (Thread.sleep poll) on the main thread (#3979)"
        )
        let lifecycle = try Self.appSource("Services/EmbeddedBackendService+Lifecycle.swift")
        let reap = try Self.functionBody(containing: "static func reapChild", in: lifecycle)
        #expect(!reap.contains("Thread.sleep"), "the quit reap loop must suspend with Task.sleep (#3979)")
    }
}
