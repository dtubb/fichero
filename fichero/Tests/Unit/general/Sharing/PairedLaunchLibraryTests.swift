//
//  PairedLaunchLibraryTests.swift
//  FicheroTests
//
//  `ios.project.never-its-own-path` (#6754): after a relaunch a paired iPhone's first project reference was its own
//  `global.fichero`, so every request carried a path inside the phone's container and the Mac answered 403
//  `library_outside_allowed_locations` until the connected edge replaced it. The launch reads the same stores these
//  tests write, through `AlwaysThereProject.launchURL`, which `LibraryManager.loadGlobalLibrary` calls.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

@MainActor
@Suite(.serialized)
struct PairedLaunchLibraryTests {
    private let host = URL(string: "https://paired-\(UUID().uuidString.lowercased()).example:8765")!
    private let macProject = "/Volumes/Shared/Research.fichero"
    private let ownPackage = URL(
        fileURLWithPath: "/var/mobile/Containers/Data/Application/X/Library/Application Support/Fichero/global.fichero")

    /// Runs `body` with the app host and paired path cleared, and restores them after.
    private func withCleanPairing(_ body: () throws -> Void) rethrows {
        let savedHost = EngineConfig.defaults.string(forKey: EngineConfig.userDefaultsKey)
        let savedPath = EngineConfig.defaults.string(forKey: RemoteAccessConfig.pairedLibraryPathKey)
        let savedLegacyHost = EngineConfig.defaults.string(forKey: EngineConfig.legacyUserDefaultsKey)
        let savedEndpoints = PairedHostEndpointStore.stored()
        defer {
            PairedHostEndpointStore.clear()
            savedEndpoints.compactMap(URL.init(string:)).forEach(PairedHostEndpointStore.record)
            AuthTokenMiddleware.clearRemoteToken(hostString: host.absoluteString)
            RemoteCertificatePinning.clearPersistedSPKIPin(hostString: host.absoluteString)
            EngineConfig.defaults.set(savedHost, forKey: EngineConfig.userDefaultsKey)
            EngineConfig.defaults.set(savedPath, forKey: RemoteAccessConfig.pairedLibraryPathKey)
            EngineConfig.defaults.set(savedLegacyHost, forKey: EngineConfig.legacyUserDefaultsKey)
        }
        EngineConfig.defaults.removeObject(forKey: EngineConfig.userDefaultsKey)
        EngineConfig.defaults.removeObject(forKey: RemoteAccessConfig.pairedLibraryPathKey)
        EngineConfig.defaults.removeObject(forKey: EngineConfig.legacyUserDefaultsKey)
        try body()
    }

    /// The reference a launch builds now, from what pairing left in the stores.
    private func launchReference() -> URL? {
        AlwaysThereProject.launchURL(
            ownURL: ownPackage,
            requiresExternalEngine: EngineConfig.requiresExternalBackendConnection,
            pairedLibraryPath: RemoteAccessConfig.pairedLibraryPath
        )
    }

    /// Pair, quit, relaunch: the first request names the Mac's project and carries the token pairing stored.
    @Test func aPairedDeviceFirstReferenceIsTheMacsProjectWithItsCredential() throws {
        try withCleanPairing {
            let result = PairingExchangeResult(
                apiRoot: host, deviceToken: "device-token", expiresAt: Date(timeIntervalSinceNow: 86_400))
            try RemoteClientPairing.persistPairedHost(result, expectedSPKIPin: nil, libraryPath: macProject)

            let first = try #require(launchReference())
            #expect(first.path == macProject)
            #expect(!first.path.hasPrefix("/var/mobile"))
            #expect(LibraryPathMiddleware.headerValue(forLibraryPath: first.path)
                == LibraryPathMiddleware.headerValue(forLibraryPath: macProject))
            let stored = AuthTokenMiddleware.readTokenFromDisk(hostString: EngineConfig.host.absoluteString)
            #expect(stored == "device-token")
        }
    }

    /// Paired with no project named: no reference at all, so nothing is sent until the Mac names one.
    @Test func aPairedDeviceWithNoProjectHasNoReference() {
        withCleanPairing {
            RemoteClientPairing.persistAppHost(host, libraryPath: nil)
            #expect(launchReference() == nil)
        }
    }

    /// A device running its own engine keeps its own always-there package; one dialling another Mac never does.
    @Test func onlyADeviceWithItsOwnEngineAddressesItsOwnPackage() {
        let own = AlwaysThereProject.launchURL(ownURL: ownPackage, requiresExternalEngine: false, pairedLibraryPath: "")
        let remote = AlwaysThereProject.launchURL(
            ownURL: ownPackage, requiresExternalEngine: true, pairedLibraryPath: "")
        #expect(own == ownPackage)
        #expect(remote == nil)
    }
}
