//
//  EngineTransportModeTests.swift
//  FicheroTests
//
//  Transport selection for the embedded engine: the app client's transport is
//  derived ONCE from the provisioning strategy. Only `.releaseEmbedded` (the
//  bundled-engine spawn) binds an AF_UNIX socket, so only it dials UDS; every
//  other strategy keeps the existing HTTPS path unchanged. Pairs with the
//  engine's Lane E, which binds UDS-only when FICHERO_UDS_PATH is set.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// spec: transport-http-uds — the transport-selection precedence table
/// (`localDebugTransportOverride`) and the strategy→mode mapping.
@Suite("Engine transport mode", .tags(.transport))
struct EngineTransportModeTests {

    private typealias Strategy = EngineConfig.EngineProvisioningStrategy

    @Test("releaseEmbedded dials UDS at the shared socket path")
    func releaseEmbeddedIsUDS() {
        let mode = EngineConfig.transportMode(for: .releaseEmbedded)
        #expect(mode == .uds(path: EngineConfig.udsSocketPath))
    }

    @Test("debugExternal stays HTTPS")
    func debugExternalIsHTTPS() {
        #expect(EngineConfig.transportMode(for: .debugExternal) == .https)
    }

    @Test("configuredRemote stays HTTPS")
    func configuredRemoteIsHTTPS() {
        #expect(EngineConfig.transportMode(for: .configuredRemote) == .https)
    }

    @Test("iosCompanion stays HTTPS")
    func iosCompanionIsHTTPS() {
        #expect(EngineConfig.transportMode(for: .iosCompanion) == .https)
    }

    @Test("inert stays HTTPS")
    func inertIsHTTPS() {
        #expect(EngineConfig.transportMode(for: .inert) == .https)
    }

    @Test("UI-test UDS override wins over a saved remote host")
    func uiTestUDSOverrideWinsOverRemoteHost() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: ["FICHERO_FORCE_UDS_PATH": "/tmp/test.sock"],
            hostRequiresRemoteConnection: true,
            uiTesting: true
        )

        #expect(mode == .uds(path: "/tmp/test.sock"))
    }

    @Test("FICHERO_FORCE_UDS_PATH dials UDS for a local engine (not UI testing)")
    func forceUDSPathDialsUDSLocally() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: ["FICHERO_FORCE_UDS_PATH": "/tmp/local.sock"],
            hostRequiresRemoteConnection: false,
            uiTesting: false
        )
        #expect(mode == .uds(path: "/tmp/local.sock"))
    }

    @Test("FICHERO_FORCE_UDS=1 dials the app-computed socket path")
    func forceUDSFlagUsesComputedPath() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: ["FICHERO_FORCE_UDS": "1"],
            hostRequiresRemoteConnection: false,
            uiTesting: false
        )
        #expect(mode == .uds(path: EngineConfig.udsSocketPath))
    }

    /// With the transport built in, the in-memory flag outranks UDS. It is off by default
    /// (#5271), and then the flag is ignored: a build without PythonKit must never select a
    /// transport it cannot make.
    @Test("in-memory wins over UDS only when the transport is built in")
    func inMemoryWinsOverUDS() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: [
                "FICHERO_FORCE_INMEMORY": "1",
                "FICHERO_FORCE_UDS_PATH": "/tmp/ignored.sock",
            ],
            hostRequiresRemoteConnection: false,
            uiTesting: false
        )
        #expect(mode == (TransportMode.inMemoryTransportAvailable ? .inMemory : .uds(path: "/tmp/ignored.sock")))
    }

    @Test("a saved remote host is not redirected to a local override outside UI testing")
    func remoteHostKeepsHTTPSOutsideUITesting() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: ["FICHERO_FORCE_UDS_PATH": "/tmp/local.sock"],
            hostRequiresRemoteConnection: true,
            uiTesting: false
        )
        #expect(mode == nil)  // nil => fall through to the strategy's transport (HTTPS)
    }

    @Test("no override env returns nil (default path stays HTTPS)")
    func noOverrideReturnsNil() {
        let mode = EngineConfig.localDebugTransportOverride(
            environment: [:],
            hostRequiresRemoteConnection: false,
            uiTesting: false
        )
        #expect(mode == nil)
    }

    /// The Dev Local app (unsandboxed) dialled /var/folders/…/T/fichero.sock, which no engine binds; it reached the dev
    /// engine only through a hand-made symlink (2026-11-28). Unsandboxed, it is the container path the engine binds.
    @Test("unsandboxed, the socket is the container tmp the dev engine binds; sandboxed, the sandbox's tmp")
    func socketPathFollowsTheSandbox() {
        #expect(EngineConfig.udsSocketPath(
            sandboxed: false, temporaryDirectory: "/var/folders/xx/T/", home: "/Users/Shared/test-home", bundleId: "app.fichero.fichero"
        ) == "/Users/Shared/test-home/Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock")
        #expect(EngineConfig.udsSocketPath(
            sandboxed: true, temporaryDirectory: "/Users/Shared/test-home/Library/Containers/app.fichero.fichero/Data/tmp/",
            home: "/Users/Shared/test-home/Library/Containers/app.fichero.fichero/Data", bundleId: "app.fichero.fichero"
        ) == "/Users/Shared/test-home/Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock")
    }

    @Test("a long home (over 104 bytes) falls back to a short /tmp path instead of overflowing sun_path")
    func longHomeFallsBack() {
        let home = "/Volumes/Fichero Dev Disk/home/fichero-tester/with/a/very/long/extra/prefix/to/overflow"
        for sandboxed in [false, true] {
            let path = EngineConfig.udsSocketPath(
                sandboxed: sandboxed, temporaryDirectory: home + "/Library/Containers/app.fichero.fichero/Data/tmp/",
                home: home, bundleId: "app.fichero.fichero", uid: 501
            )
            #expect(path == "/tmp/fichero-501/fichero.sock")
            #expect(path.utf8.count <= EngineConfig.udsSocketPathLimit)
        }
    }

    @Test("the fallback depends on the uid only, so a sandboxed app and the CLI (which see different homes) agree")
    func fallbackIgnoresHome() {
        let tmp = "/Volumes/Fichero Dev Disk/home/fichero-tester/Library/Containers/app.fichero.fichero/Data/tmp/"
        let app = EngineConfig.udsSocketPath(sandboxed: true, temporaryDirectory: tmp, home: "/container/Data", bundleId: nil, uid: 501)
        let cli = EngineConfig.udsSocketPath(sandboxed: true, temporaryDirectory: tmp, home: "/Volumes/other", bundleId: nil, uid: 501)
        #expect(app == cli)
    }

    @Test("a fallback directory that belongs to another uid is refused, and any other path is ignored")
    func fallbackDirectoryOwnerIsChecked() throws {
        let otherUID: uid_t = 4_242_426  // the directory made below is ours, so for this uid it is someone else's
        let dir = "/tmp/fichero-\(otherUID)"
        defer { rmdir(dir) }
        let socket = dir + "/fichero.sock"
        #expect(EngineConfig.udsDirectoryTrusted(socketPath: socket, uid: otherUID))  // not made yet: nothing to dial
        #expect(throws: EngineConfig.UDSDirectoryError.self) { try EngineConfig.prepareUDSDirectory(socketPath: socket, uid: otherUID) }
        #expect(!EngineConfig.udsDirectoryTrusted(socketPath: socket, uid: otherUID))
        try EngineConfig.prepareUDSDirectory(socketPath: "/var/empty/not-ours/fichero.sock", uid: otherUID)
        #expect(EngineConfig.udsDirectoryTrusted(socketPath: "/var/empty/not-ours/fichero.sock", uid: otherUID))
    }

    @Test("our own fallback directory is made 0700 and then trusted")
    func ownFallbackDirectoryIsPrepared() throws {
        let uid = getuid()
        let socket = "/tmp/fichero-\(uid)/fichero.sock"
        try EngineConfig.prepareUDSDirectory(socketPath: socket, uid: uid)
        #expect(EngineConfig.udsDirectoryTrusted(socketPath: socket, uid: uid))
        var info = stat()
        #expect(lstat("/tmp/fichero-\(uid)", &info) == 0 && info.st_mode & 0o077 == 0 && info.st_uid == uid)
    }

    @Test("socket path stays well under the ~104-byte sun_path limit")
    func socketPathIsShortEnough() {
        // AF_UNIX `sun_path` is ~104 bytes; a path at/over that fails to bind.
        #expect(EngineConfig.udsSocketPath.utf8.count <= 104)
        // The socket moved to NSTemporaryDirectory()/fichero.sock: the old
        // Application Support "/Fichero/engine.sock" overflowed sun_path
        // inside the App Store container (see udsSocketPath's doc comment).
        #expect(EngineConfig.udsSocketPath.hasSuffix(".sock"))
    }
}
