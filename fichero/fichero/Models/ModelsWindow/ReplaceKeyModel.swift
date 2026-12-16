import FicheroAPIClient
import Foundation
import Observation

/// Replace Key on a cluster's page (`crypto.ssh.replace-key`, #5238): the engine makes a second pair and returns its
/// public half; the person adds it at the cluster; then the engine logs in with it and only then removes the old pair.
/// A refusal at either step leaves the old key in use and is said in the engine's words.
@MainActor
@Observable
final class ReplaceKeyModel {
    enum Phase: Equatable {
        case idle
        case making
        case addAtCluster
        case loggingIn
        case replaced(keyType: String)
        case failed(String)
    }

    private(set) var phase: Phase = .idle
    /// The new public half, kept after a failed login so the person can add it and try again.
    private(set) var newKey: HpcSignInService.NewKey?
    private let start: @MainActor () async throws -> HpcSignInService.NewKey
    private let confirmLogin: @MainActor () async throws -> String

    init(start: @escaping @MainActor () async throws -> HpcSignInService.NewKey,
         confirm: @escaping @MainActor () async throws -> String) {
        self.start = start
        self.confirmLogin = confirm
    }

    convenience init(service: HpcSignInService, clusterId: String) {
        self.init(start: { try await service.startReplaceKey(clusterId: clusterId) },
                  confirm: { try await service.confirmReplaceKey(clusterId: clusterId) })
    }

    /// Step 1: make the new pair. The old key stays in use.
    func makeNewKey() async {
        phase = .making
        do {
            newKey = try await start()
            phase = .addAtCluster
        } catch {
            if error.isCancellationError { return }
            phase = .failed(error.localizedDescription)
        }
    }

    /// Step 2: log in with the new key; on success the engine has removed the old pair.
    func confirm() async {
        guard newKey != nil else { return }
        phase = .loggingIn
        do {
            phase = .replaced(keyType: try await confirmLogin())
        } catch {
            if error.isCancellationError { return }
            phase = .failed(error.localizedDescription)
        }
    }

    /// The engine's key type, as the person reads it.
    nonisolated static func typeWords(_ keyType: String) -> String {
        switch keyType {
        case "mldsa": "ML-DSA hybrid (post-quantum)"
        case "ecdsa-p384": "ECDSA P-384"
        case "rsa-3072": "RSA 3072"
        case "ed25519": "Ed25519"
        default: keyType
        }
    }
}
