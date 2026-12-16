@testable import Fichero
import Foundation
import Testing

/// `crypto.ssh.replace-key`: the new key's public half is shown first, the login with it comes only when asked, and a
/// refusal at either step says the engine's reason and leaves the old key in use.
@MainActor
struct ReplaceKeyModelTests {
    private let made = HpcSignInService.NewKey(publicKey: "ssh-ecdsa AAAA new", keyType: "ecdsa-p384", note: "")

    @Test func makingTheKeyShowsItsPublicHalfAndDoesNotLogIn() async {
        var logins = 0
        let model = ReplaceKeyModel(start: { made }, confirm: { logins += 1; return "ecdsa-p384" })
        await model.makeNewKey()
        #expect(model.phase == .addAtCluster)
        #expect(model.newKey == made)
        #expect(logins == 0)
    }

    @Test func aLoginWithTheNewKeyReplacesIt() async {
        let model = ReplaceKeyModel(start: { made }, confirm: { "ecdsa-p384" })
        await model.makeNewKey()
        await model.confirm()
        #expect(model.phase == .replaced(keyType: "ecdsa-p384"))
    }

    @Test func aFailedLoginSaysWhyAndKeepsTheNewKeyToTryAgain() async {
        let refusal = HpcSignInService.KeyRefusal(words: "the new key could not log in, so the old key stays in use: denied")
        var tries = 0
        let model = ReplaceKeyModel(start: { made }, confirm: {
            tries += 1
            if tries == 1 { throw refusal }
            return "ecdsa-p384"
        })
        await model.makeNewKey()
        await model.confirm()
        #expect(model.phase == .failed(refusal.words))
        #expect(model.newKey == made)
        await model.confirm()
        #expect(model.phase == .replaced(keyType: "ecdsa-p384"))
    }

    @Test func aRefusedStartNeverLogsIn() async {
        var logins = 0
        let model = ReplaceKeyModel(start: { throw HpcSignInService.KeyRefusal(words: "rorqual has no key to replace") },
                                    confirm: { logins += 1; return "" })
        await model.makeNewKey()
        await model.confirm()
        #expect(model.phase == .failed("rorqual has no key to replace"))
        #expect(model.newKey == nil && logins == 0)
    }

    @Test func eachKeyTypeReadsInWords() {
        #expect(ReplaceKeyModel.typeWords("mldsa") == "ML-DSA hybrid (post-quantum)")
        #expect(ReplaceKeyModel.typeWords("ecdsa-p384") == "ECDSA P-384")
        #expect(ReplaceKeyModel.typeWords("rsa-3072") == "RSA 3072")
        #expect(ReplaceKeyModel.typeWords("ed25519") == "Ed25519")
    }
}
