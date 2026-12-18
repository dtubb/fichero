import CryptoKit
import Foundation
import OSLog
import Security

/// The owner's sign-in key, in the Keychain and synchronised through iCloud Keychain (multiuser-always-on).
///
/// An ML-DSA-65 key stored as a synchronizable generic password, NOT a Secure Enclave key: the Enclave cannot sync, and
/// the person's other devices must answer the same challenge with the same key. The item records its algorithm
/// (`kSecAttrDescription`), so another device loads the right type and a future algorithm is one value
/// (`crypto.signin.algorithm-per-key`). `AfterFirstUnlock`, no user-presence prompt, so the owner's own Mac never
/// asks. The Keychain access group is shared by every bundle id (Dev, Alpha, Beta, App Store, iOS) so a build
/// reopens the same person.
///
/// A replacement key is staged in a second item and only moves over the first once the engine has confirmed it
/// (`crypto.signin.rekey-over-a-session`): a failed re-key leaves the old key where it was.
nonisolated struct OwnerKeyStore: OwnerKeyProviding {
    private static let logger = Logger(subsystem: "app.fichero.fichero", category: "OwnerKey")
    static let service = "app.fichero.fichero.owner-key"
    static let account = "owner-signing-key"
    static let stagedAccount = "owner-signing-key-next"
    static let algorithm = SignInAlgorithm.mlDSA65

    /// Test seam: a different service name keeps a test run away from the real key.
    var serviceName: String = OwnerKeyStore.service
    var account: String = OwnerKeyStore.account

    /// The synchronised item, in the shared access group. Needs the `keychain-access-groups` entitlement.
    private var baseQuery: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: serviceName,
            kSecAttrAccount as String: account,
            kSecAttrSynchronizable as String: kCFBooleanTrue as Any
        ]
    }

    /// The this-Mac-only item (#6374): no access group and no iCloud sync, so it needs no entitlement. A build signed
    /// without `keychain-access-groups` (the DMG's Alpha and Beta) gets -34018 on the synchronised item; this keeps
    /// the owner signed in on that Mac instead of failing.
    var localQuery: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: serviceName,
            kSecAttrAccount as String: account
        ]
    }

    private var staged: OwnerKeyStore {
        var copy = self
        copy.account = Self.stagedAccount
        return copy
    }

    /// True for the status a build without the keychain entitlement gets.
    static func needsLocalFallback(_ status: OSStatus) -> Bool { status == errSecMissingEntitlement }

    /// The stored key, or nil when this device holds none. Never creates one (`multiuser.second-device-by-synced-key`).
    /// Throws `KeychainError.outdatedAlgorithm` for an item made by an older build (a P-256 key).
    func loadExisting() throws -> MLDSA65.PrivateKey? {
        try load(baseQuery) ?? load(localQuery)
    }

    func loadOrCreate() throws -> MLDSA65.PrivateKey {
        do {
            if let existing = try loadExisting() { return existing }
        } catch KeychainError.outdatedAlgorithm {
            // The engine no longer accepts that key, so it is worth nothing: replace it in place, never beside it.
            Self.logger.warning("The stored owner key is not ML-DSA-65: replacing it")
            let identity = try MLDSA65.PrivateKey()
            try overwrite(with: identity)
            return identity
        }
        return try addOrAdopt(MLDSA65.PrivateKey())
    }

    /// Stores `identity`. When another device or process stored one first (`errSecDuplicateItem`, a simultaneous first
    /// launch or an iCloud sync race), that stored key wins and is returned instead.
    func addOrAdopt(_ identity: MLDSA65.PrivateKey) throws -> MLDSA65.PrivateKey {
        do {
            try add(identity)
            return identity
        } catch KeychainError.status(let code) where code == errSecDuplicateItem {
            guard let winner = try loadExisting() else { throw KeychainError.status(code) }
            return winner
        }
    }

    /// Makes the replacement key and keeps it in its own item; the current key is untouched.
    func stageReplacement() throws -> MLDSA65.PrivateKey {
        discardReplacement()
        let identity = try MLDSA65.PrivateKey()
        try staged.add(identity)
        return identity
    }

    /// The engine confirmed the staged key: it becomes the stored key and the staged item goes. Nothing is deleted first.
    func confirmReplacement() throws {
        guard let identity = try staged.loadExisting() else { throw KeychainError.nothingStaged }
        try overwrite(with: identity)
        discardReplacement()
    }

    /// The engine refused (or the call failed): the staged key is dropped and the stored key stays.
    func discardReplacement() {
        for query in [staged.baseQuery, staged.localQuery] { SecItemDelete(query as CFDictionary) }
    }

    private func attributes(for identity: MLDSA65.PrivateKey) -> [String: Any] {
        [
            kSecValueData as String: identity.integrityCheckedRepresentation,
            kSecAttrDescription as String: Self.algorithm,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlock
        ]
    }

    private func add(_ identity: MLDSA65.PrivateKey) throws {
        var status = SecItemAdd(baseQuery.merging(attributes(for: identity)) { $1 } as CFDictionary, nil)
        if status == errSecDuplicateItem { throw KeychainError.status(status) }  // the caller adopts the stored key
        if Self.needsLocalFallback(status) {
            Self.logger.warning("No keychain entitlement (OSStatus \(status)): the owner key is kept on this Mac only, not synced")
            status = SecItemAdd(localQuery.merging(attributes(for: identity)) { $1 } as CFDictionary, nil)
        }
        guard status == errSecSuccess else {
            Self.logger.error("Could not store the owner key: OSStatus \(status)")
            throw KeychainError.status(status)
        }
    }

    /// Replaces the stored item's key and algorithm in one update.
    private func overwrite(with identity: MLDSA65.PrivateKey) throws {
        var status = SecItemUpdate(baseQuery as CFDictionary, attributes(for: identity) as CFDictionary)
        if status == errSecItemNotFound || Self.needsLocalFallback(status) {
            status = SecItemUpdate(localQuery as CFDictionary, attributes(for: identity) as CFDictionary)
        }
        guard status == errSecSuccess else {
            Self.logger.error("Could not replace the owner key: OSStatus \(status)")
            throw KeychainError.status(status)
        }
    }

    /// nil when nothing is stored there, or when this build may not read that item (-34018): the caller tries the
    /// this-Mac-only item next.
    private func load(_ base: [String: Any]) throws -> MLDSA65.PrivateKey? {
        var query = base
        query[kSecReturnData as String] = true
        query[kSecReturnAttributes as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &item)
        switch status {
        case errSecSuccess:
            guard let found = item as? [String: Any], let data = found[kSecValueData as String] as? Data else {
                throw KeychainError.unreadable
            }
            guard found[kSecAttrDescription as String] as? String == Self.algorithm else {
                throw KeychainError.outdatedAlgorithm
            }
            return try MLDSA65.PrivateKey(integrityCheckedRepresentation: data)
        case errSecItemNotFound:
            return nil
        case _ where Self.needsLocalFallback(status):
            return nil
        default:
            // A key we own and cannot read is loud: never silently make a second one over it.
            Self.logger.error("Could not read the owner key: OSStatus \(status)")
            throw KeychainError.status(status)
        }
    }

    enum KeychainError: Error, Equatable, LocalizedError {
        case status(OSStatus)
        case unreadable
        case outdatedAlgorithm
        case nothingStaged

        var errorDescription: String? {
            switch self {
            case .outdatedAlgorithm:
                return "This device's sign-in key was made by an older version and is no longer accepted. "
                    + "Sign in again on this device to make a new one."
            case .nothingStaged:
                return "There is no replacement sign-in key to confirm. The current key is still in use."
            case .status(let code):
                return "The sign-in key could not be read or stored (Keychain error \(code)). The current key is still in use."
            case .unreadable:
                return "The stored sign-in key could not be read. The current key is still in use."
            }
        }
    }
}

/// Remembers which client this app registered with an engine, so a launch signs in without asking.
nonisolated struct UserDefaultsClientIDStore: ClientIDStoring {
    let engineKey: String

    private var key: String { "app.fichero.signin.clientID." + engineKey }
    func clientID() -> String? { UserDefaults.standard.string(forKey: key) }
    func save(clientID: String) { UserDefaults.standard.set(clientID, forKey: key) }
    func forget() { UserDefaults.standard.removeObject(forKey: key) }
}

/// Debug Dev Local only: the launch secret `dev-uds-engine.sh` left as a 0600 file next to the socket.
/// Read once and deleted. Release, Beta and App Store builds never compile this in; they only spawn their own engine.
#if DEBUG
nonisolated enum DevLaunchSecretFile {
    static func readAndDelete(at url: URL) -> String? {
        defer { try? FileManager.default.removeItem(at: url) }
        guard let text = try? String(contentsOf: url, encoding: .ascii) else { return nil }
        let secret = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return secret.isEmpty ? nil : secret
    }
}
#endif
