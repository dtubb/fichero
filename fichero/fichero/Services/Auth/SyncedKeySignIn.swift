import CryptoKit
import Foundation

actor SyncedKeySignIn {
    private let transport: KeySignInTransport
    private let signer: MLDSA65.PrivateKey

    /// `signer` is the synced key as loaded (`OwnerKeyStore.loadExisting`): a device without one has nothing to sign with,
    /// and a key made here would be one no engine knows.
    init(transport: KeySignInTransport, signer: MLDSA65.PrivateKey) {
        self.transport = transport
        self.signer = signer
    }

    /// Challenge, sign, sign in: no password and no pairing code. A refusal (an unknown or revoked key) is thrown as it came.
    func signIn(deviceName: String, host: String) async throws -> String {
        let pem = signer.publicKey.pemRepresentation
        let challenge = try await transport.challenge(publicKeyPEM: pem)
        let message = KeySignInMessage.bytes(
            engineID: challenge.engineID, keyHash: KeySignInMessage.keyHash(publicKeyPEM: pem),
            nonce: challenge.nonce, expiresAt: challenge.expiresAt)
        return try await transport.signIn(
            publicKeyPEM: pem, nonce: challenge.nonce, signature: try signer.signatureBase64(for: message),
            deviceName: deviceName, host: host)
    }
}
