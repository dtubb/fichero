import CryptoKit
import Foundation

/// The sign-in key algorithm the engine accepts, as it names it (`crypto.signin.algorithm-per-key`). One value, so a
/// future algorithm is a change here and in the engine, not a migration.
nonisolated enum SignInAlgorithm {
    static let mlDSA65 = "ml-dsa-65"
}

extension MLDSA65.PublicKey {
    /// The key as a PEM `SubjectPublicKeyInfo`, the form the engine registers: the ML-DSA-65 algorithm identifier
    /// (OID 2.16.840.1.101.3.4.3.18, no parameters) and the 1952 raw bytes in a BIT STRING.
    nonisolated var pemRepresentation: String {
        let raw = rawRepresentation
        precondition(raw.count == 1952, "an ML-DSA-65 public key is 1952 bytes")
        let algorithm: [UInt8] = [0x30, 0x0B, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x03, 0x12]
        let bitString: [UInt8] = [0x03, 0x82, 0x07, 0xA1, 0x00]  // 1953 bytes: the unused-bits byte and the key
        let body = algorithm + bitString + raw
        let der = Data([0x30, 0x82, UInt8(body.count >> 8), UInt8(body.count & 0xFF)] + body)
        let base64 = der.base64EncodedString(options: [.lineLength64Characters, .endLineWithLineFeed])
        return "-----BEGIN PUBLIC KEY-----\n\(base64)\n-----END PUBLIC KEY-----\n"
    }
}

extension MLDSA65.PrivateKey {
    /// The base64 signature the engine verifies.
    nonisolated func signatureBase64(for message: Data) throws -> String {
        try signature(for: message).base64EncodedString()
    }
}
