//
//  CrashPathsUITests.swift
//  FicheroUITests
//
//  The 2026.12.17 crashes (#8041, #8042, #8043) passed every test because nothing ran the
//  real app over a realistic library. These tests do: the REAL embedded engine over a
//  synthetic library of many PDFs whose fonts are not embedded
//  (test-fixtures/build_unembedded_pdf_library.py, #8044), then the paths that crashed:
//  scroll the thumbnail grid, open several PDFs quickly, sit three minutes with the
//  derivative backlog running, quit and relaunch, and kill -9 the engine and relaunch.
//
//  Requires an EMBEDDED scheme (same precondition as every Launch/ suite) and the
//  fichero-ux Aqua session; scripts/ux_gate.sh runs it nightly and before a release.
//

import XCTest

@MainActor
final class CrashPathsUITests: XCTestCase {
    private var app: XCUIApplication!
    private var tempHome: URL!
    private var libraryPath: String!

    private let readyTimeout: TimeInterval = 120
    /// The derivative backlog (thumbnails, text layers) runs for this long with the library open.
    private let backlogWindow: TimeInterval = 180

    override func setUp() async throws {
        try RequiresEngine.requireEmbeddedEngine()
        continueAfterFailure = false
        tempHome = FileManager.default.temporaryDirectory
            .appendingPathComponent("fichero-crashpaths-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: tempHome, withIntermediateDirectories: true)
        libraryPath = try buildFixtureLibrary(into: tempHome)
    }

    override func tearDown() async throws {
        app?.terminate()
        if let tempHome { try? FileManager.default.removeItem(at: tempHome) }
    }

    // MARK: - Tests

    /// Scroll the grid, open several PDFs in quick succession, then leave the app alone with the
    /// backlog running. The app must still be in the foreground, on the library, at the end.
    func testManyUnembeddedPDFsScrollOpenAndBacklogSurvive() throws {
        launchApp()
        for _ in 0..<8 {
            scrollLibrary(by: -900)
        }
        for _ in 0..<4 {
            scrollLibrary(by: 900)
        }
        openFirstPDFs(count: 6)

        XCTAssertFalse(
            app.wait(for: .notRunning, timeout: backlogWindow),
            "The app stopped running within the \(Int(backlogWindow))s backlog window: it crashed with the derivative backlog running."
        )
        XCTAssertTrue(
            app.descendants(matching: .any).matching(identifier: "library.content.ready").firstMatch.exists,
            "The library was gone after \(Int(backlogWindow))s with the derivative backlog running."
        )
    }

    /// Quit with the library open, relaunch: must reach the library.
    func testQuitAndRelaunchReachesLibrary() throws {
        launchApp()
        app.terminate()
        XCTAssertEqual(app.state, .notRunning, "The app did not quit.")
        launchApp()
    }

    /// kill -9 the embedded engine, quit, relaunch: must reach the library (no stale engine,
    /// socket or lock may block the next launch).
    func testKillNineEngineAndRelaunchReachesLibrary() throws {
        launchApp()
        let pids = engineChildPIDs()
        XCTAssertFalse(pids.isEmpty, "No \"Fichero Server\" process found while the library was open: nothing to kill.")
        for pid in pids { kill(pid, SIGKILL) }
        app.terminate()
        XCTAssertEqual(app.state, .notRunning, "The app did not quit after its engine was killed.")
        launchApp()
    }

    // MARK: - Helpers

    private func launchApp() {
        app = XCUIApplication()
        app.launchArguments = ["--uitesting", "--uitesting-embedded"]
        app.launchEnvironment = [
            "FICHERO_UITEST_HOME": tempHome.appendingPathComponent("AppHome").path,
            "FICHERO_UITEST_LIBRARY": libraryPath,
            "FICHERO_ALL_FEATURES": "1"
        ]
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 30), "The app did not reach the foreground.")
        LaunchReadiness.waitUntilReady(app, timeout: readyTimeout)
    }

    private func scrollLibrary(by deltaY: CGFloat) {
        app.windows.firstMatch.scroll(byDeltaX: 0, deltaY: deltaY)
    }

    /// Opens up to `count` documents with no wait between them. Thumbnail tiles first, rows otherwise.
    private func openFirstPDFs(count: Int) {
        let tiles = app.descendants(matching: .any)
            .matching(NSPredicate(format: "identifier BEGINSWITH 'libraryTile.' OR identifier BEGINSWITH 'libraryRow.'"))
        XCTAssertTrue(
            tiles.firstMatch.waitForExistence(timeout: 30),
            "No library tile or row appeared: the fixture library did not load."
        )
        for index in 0..<min(count, tiles.count) {
            tiles.element(boundBy: index).doubleClick()
        }
    }

    /// Only the engine this test's app launched: a child of the app process, never another engine of the user.
    private func engineChildPIDs() -> [pid_t] {
        // XCUIApplication exposes no public pid; its `processID` key is the one XCTest itself reads.
        guard let appPID = app.value(forKey: "processID") as? Int, appPID > 0 else {
            XCTFail("Cannot read the app's process id, so the engine child cannot be told from another engine.")
            return []
        }
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep")
        proc.arguments = ["-x", "-P", String(appPID), "Fichero Server"]
        let out = Pipe()
        proc.standardOutput = out
        try? proc.run()
        proc.waitUntilExit()
        let text = String(data: out.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
        return text.split(separator: "\n").compactMap { pid_t($0) }
    }

    /// Runs test-fixtures/build_unembedded_pdf_library.py with the project venv; throws when it cannot.
    private func buildFixtureLibrary(into dir: URL) throws -> String {
        guard let repo = UITestEngineHarness.repoRoot() else { throw UITestEngineHarness.HarnessError.repoRootNotFound }
        guard let python = UITestEngineHarness.venvPython(for: repo) else { throw UITestEngineHarness.HarnessError.venvNotFound }
        let library = dir.appendingPathComponent("Crash.fichero").path
        let proc = Process()
        proc.executableURL = python
        proc.arguments = [repo.appendingPathComponent("test-fixtures/build_unembedded_pdf_library.py").path, library]
        var env = ProcessInfo.processInfo.environment
        env["PYTHONPATH"] = repo.appendingPathComponent("fichero-server/src").path
        proc.environment = env
        let logFile = dir.appendingPathComponent("fixture-builder.log")
        FileManager.default.createFile(atPath: logFile.path, contents: nil)
        let logHandle = try FileHandle(forWritingTo: logFile)
        proc.standardError = logHandle
        proc.standardOutput = logHandle
        try proc.run()
        proc.waitUntilExit()
        try? logHandle.close()
        guard proc.terminationStatus == 0 else {
            let text = (try? String(contentsOf: logFile, encoding: .utf8)) ?? ""
            throw UITestEngineHarness.HarnessError.seedFailed("fixture builder exited \(proc.terminationStatus): \(text)")
        }
        return library
    }
}
