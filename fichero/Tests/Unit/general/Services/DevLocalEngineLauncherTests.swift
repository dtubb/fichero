#if os(macOS)
@testable import Fichero
import Foundation
import Testing

/// `engine.dev-local-starts-its-engine` (#7104, docs/contributor_manual/specs/harness/engine-startup-lifecycle.md):
/// the Dev Local build runs the checkout's start_dev_local_engine.sh when nothing answers on the socket, with
/// FICHERO_PARENT_PID set to its own pid, and starts nothing when an engine answers.
struct DevLocalEngineLauncherTests {

    private let checkout = "/Volumes/Dev/checkout"

    @Test("no engine on the socket runs the checkout's script with the app's pid as parent")
    func noSocketSpawnsTheScript() {
        let launch = DevLocalEngineLauncher.launch(
            liveness: .absent, checkout: checkout, parentPID: 4242, environment: ["PATH": "/usr/bin"]
        )

        #expect(launch == DevLocalEngineLauncher.Launch(
            executable: "/bin/zsh",
            arguments: ["/Volumes/Dev/checkout/scripts/start_dev_local_engine.sh"],
            environment: ["PATH": "/usr/bin", "FICHERO_PARENT_PID": "4242"]
        ))
    }

    @Test("FICHERO_LIBRARY_ALLOWED_ROOTS from the scheme or xcconfig reaches the script")
    func allowedRootsAreForwarded() {
        let launch = DevLocalEngineLauncher.launch(
            liveness: .absent, checkout: checkout, parentPID: 7,
            environment: ["FICHERO_LIBRARY_ALLOWED_ROOTS": "/Volumes/Archive:/tmp/extra"]
        )
        #expect(launch?.environment["FICHERO_LIBRARY_ALLOWED_ROOTS"] == "/Volumes/Archive:/tmp/extra")
    }

    @Test("the app's own debugging variables are not handed to the script")
    func dyldIsNotForwarded() {
        let launch = DevLocalEngineLauncher.launch(
            liveness: .absent, checkout: checkout, parentPID: 7,
            environment: ["DYLD_INSERT_LIBRARIES": "/x/libMainThreadChecker.dylib", "__XPC_DYLD_LIBRARY_PATH": "/x", "HOME": "/h"]
        )
        #expect(launch?.environment == ["HOME": "/h", "FICHERO_PARENT_PID": "7"])
    }

    @Test("allowing a folder writes it to the roots file once")
    func allowWritesTheFolderOnce() throws {
        let rootsFile = FileManager.default.temporaryDirectory
            .appending(path: "fichero-roots-\(UUID().uuidString)/allowed_library_roots")
        defer { try? FileManager.default.removeItem(at: rootsFile.deletingLastPathComponent()) }

        try DevLocalEngineLauncher.allow(folder: URL(fileURLWithPath: "/Volumes/Archive/Projects"), rootsFile: rootsFile)
        try DevLocalEngineLauncher.allow(folder: URL(fileURLWithPath: "/Volumes/Archive/Projects"), rootsFile: rootsFile)
        try DevLocalEngineLauncher.allow(folder: URL(fileURLWithPath: "/Volumes/Other"), rootsFile: rootsFile)

        #expect(try String(contentsOf: rootsFile, encoding: .utf8) == "/Volumes/Archive/Projects\n/Volumes/Other\n")
    }

    @Test("a socket file nobody serves also runs the script")
    func staleSocketSpawns() {
        let launch = DevLocalEngineLauncher.launch(liveness: .stale, checkout: checkout, parentPID: 1, environment: [:])
        #expect(launch?.environment["FICHERO_PARENT_PID"] == "1")
    }

    @Test("an engine that answers is adopted, never restarted")
    func answeringSocketDoesNotSpawn() {
        #expect(DevLocalEngineLauncher.launch(
            liveness: .listening, checkout: checkout, parentPID: 1, environment: [:]
        ) == nil)
    }

    @Test("a socket that cannot be probed starts nothing (#4400)")
    func unusableSocketDoesNotSpawn() {
        #expect(DevLocalEngineLauncher.launch(
            liveness: .unusable(errno: EACCES), checkout: checkout, parentPID: 1, environment: [:]
        ) == nil)
    }

    @Test("a build with no checkout path (every configuration but Debug) starts nothing")
    func noCheckoutDoesNotSpawn() {
        #expect(DevLocalEngineLauncher.launch(liveness: .absent, checkout: nil, parentPID: 1, environment: [:]) == nil)
        #expect(DevLocalEngineLauncher.launch(liveness: .absent, checkout: "", parentPID: 1, environment: [:]) == nil)
    }
}
#endif
