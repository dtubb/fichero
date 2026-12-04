import CryptoKit
@testable import FicheroAPIClient
import Security
import XCTest

/// New sharing certificates are P-384 (`crypto.cert.new-hosts-p384`): the pin the app computes for a P-384 key is the
/// SubjectPublicKeyInfo of that key, the same bytes the engine hashes.
final class RemoteCertificatePinningP384Tests: XCTestCase {
    func testPinsAP384PublicKeyAsItsSubjectPublicKeyInfo() throws {
        let attributes: [CFString: Any] = [
            kSecAttrKeyType: kSecAttrKeyTypeECSECPrimeRandom,
            kSecAttrKeySizeInBits: 384
        ]
        var error: Unmanaged<CFError>?
        let privateKey = try XCTUnwrap(SecKeyCreateRandomKey(attributes as CFDictionary, &error))
        let publicKey = try XCTUnwrap(SecKeyCopyPublicKey(privateKey))
        let point = try XCTUnwrap(SecKeyCopyExternalRepresentation(publicKey, &error) as Data?)
        XCTAssertEqual(point.count, 97)  // 0x04 || X(48) || Y(48)

        // SPKI header for id-ecPublicKey + secp384r1, then the BIT STRING of the point.
        let header = Data([
            0x30, 0x76, 0x30, 0x10,
            0x06, 0x07, 0x2A, 0x86, 0x48, 0xCE, 0x3D, 0x02, 0x01,
            0x06, 0x05, 0x2B, 0x81, 0x04, 0x00, 0x22,
            0x03, 0x62, 0x00
        ])
        let expected = header + point
        XCTAssertEqual(try RemoteCertificatePinning.spkiPin(for: publicKey), expected.base64EncodedString())
        XCTAssertEqual(
            try RemoteCertificatePinning.sha256Pin(for: publicKey),
            "sha256/\(Data(SHA256.hash(data: expected)).base64EncodedString())"
        )
    }
}
