import CryptoKit
@testable import Fichero
import Foundation
import Security
import XCTest

/// `crypto.signin.new-keys-are-strongest-common`: the owner key is ML-DSA-65, the item records its algorithm, an item
/// from an older build (a P-256 key) is refused in words, and a replacement key never displaces the stored one before
/// the engine has confirmed it. Each case uses its own Keychain service so a run never touches the real key.
final class OwnerKeyStoreAlgorithmTests: XCTestCase {
    private var store = OwnerKeyStore()

    override func setUp() {
        super.setUp()
        store.serviceName = "app.fichero.fichero.owner-key.test-\(UUID().uuidString)"
    }

    override func tearDown() {
        for account in [OwnerKeyStore.account, OwnerKeyStore.stagedAccount] {
            var other = store
            other.account = account
            SecItemDelete(other.localQuery as CFDictionary)
            var synced = other.localQuery
            synced[kSecAttrSynchronizable as String] = kCFBooleanTrue
            SecItemDelete(synced as CFDictionary)
        }
        super.tearDown()
    }

    func testANewKeyRoundTripsWithItsAlgorithm() throws {
        let made = try store.loadOrCreate()
        let loaded = try XCTUnwrap(try store.loadExisting())
        XCTAssertEqual(loaded.publicKey.rawRepresentation, made.publicKey.rawRepresentation)
        XCTAssertEqual(OwnerKeyStore.algorithm, "ml-dsa-65")
    }

    func testAnOldP256ItemIsRefusedInWordsThatSayToSignInAgain() throws {
        var add = store.localQuery
        add[kSecValueData as String] = P256.Signing.PrivateKey().rawRepresentation
        XCTAssertEqual(SecItemAdd(add as CFDictionary, nil), errSecSuccess)
        XCTAssertThrowsError(try store.loadExisting()) { error in
            XCTAssertEqual(error as? OwnerKeyStore.KeychainError, .outdatedAlgorithm)
            XCTAssertTrue(error.localizedDescription.contains("Sign in again"))
        }
    }

    func testALostCreateRaceAdoptsTheKeyAnotherDeviceStored() throws {
        let winner = try store.loadOrCreate()
        let adopted = try store.addOrAdopt(try MLDSA65.PrivateKey())
        XCTAssertEqual(adopted.publicKey.rawRepresentation, winner.publicKey.rawRepresentation)
        XCTAssertEqual(try store.loadExisting()?.publicKey.rawRepresentation, winner.publicKey.rawRepresentation)
    }

    func testAStagedReplacementLeavesTheStoredKeyUntilConfirmed() throws {
        let old = try store.loadOrCreate()
        let staged = try store.stageReplacement()
        XCTAssertEqual(try store.loadExisting()?.publicKey.rawRepresentation, old.publicKey.rawRepresentation)
        try store.confirmReplacement()
        XCTAssertEqual(try store.loadExisting()?.publicKey.rawRepresentation, staged.publicKey.rawRepresentation)
    }

    func testAFailedReKeyLeavesTheOldKeyInPlace() throws {
        let old = try store.loadOrCreate()
        _ = try store.stageReplacement()
        store.discardReplacement()
        XCTAssertEqual(try store.loadExisting()?.publicKey.rawRepresentation, old.publicKey.rawRepresentation)
        XCTAssertThrowsError(try store.confirmReplacement()) { error in
            XCTAssertEqual(error as? OwnerKeyStore.KeychainError, .nothingStaged)
        }
    }
}
