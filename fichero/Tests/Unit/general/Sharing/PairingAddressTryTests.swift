@testable import Fichero
import Foundation
import Testing

/// `sharing.client-tries-every-address`, `sharing.ios-link-has-one-address` (Step 2.3): in order, 5 s each, stop at the first answer,
/// and say what happened to each.
struct PairingAddressTryTests {
    private let local = "https://m.local:8765"
    private let tail = "https://m.tail1234.ts.net:8765"
    private let lan = "https://192.0.2.10:8765"

    /// One closure argument, so the attempt can trail; the clock is real (5 s) unless a test passes its own.
    private func tryAddresses(_ addresses: [String],
                              sleep: @escaping @Sendable (Double) async -> Void = PairingAddressTry.realSleep,
                              _ attempt: @escaping @Sendable (String) async -> PairingFailure?) async -> PairingAddressTry.Outcome {
        await PairingAddressTry.run(addresses: addresses, sleep: sleep, attempt: attempt)
    }

    @Test func addressOneFailsAndTwoAnswersThenTheThirdIsNeverAsked() async {
        let asked = Asked()
        let outcome = await tryAddresses([local, tail, lan]) { url in
            await asked.add(url)
            return url == local ? .nameNotFound : nil
        }
        #expect(outcome.chosen == tail)
        #expect(await asked.urls == [local, tail])
        #expect(outcome.sentence.hasPrefix("Connected through Tailscale (m.tail1234.ts.net)."))
        #expect(outcome.sentence.contains("The m.local address did not answer: this device cannot find that name"))
    }

    @Test func aHangingAddressIsCutAtTheBudgetNotWaitedOn() async {
        // The test's clock (#7172): the first address's budget runs out at once, the second's never does, and the hung attempt
        // answers only after an hour. Nothing races a real clock, so a loaded runner cannot change the outcome.
        let clock = OnlyTheFirstBudgetRunsOut()
        let sleep: @Sendable (Double) async -> Void = { _ in await clock.wait() }
        let outcome = await tryAddresses([local, lan], sleep: sleep) { url in
            if url == local { try? await Task.sleep(for: .seconds(3600)) }
            return nil
        }
        #expect(outcome.attempts.first?.failure == .noAnswer)
        #expect(outcome.chosen == lan)
    }

    @Test func whenNoneAnswersEveryAttemptIsNamedInOneSentence() async {
        let outcome = await tryAddresses([local, tail, lan]) { url in
            url == tail ? .noAnswer : (url == local ? .nameNotFound : .noAnswer)
        }
        #expect(outcome.chosen == nil)
        #expect(outcome.sentence.hasPrefix("Could not reach m.local. Tried "))
        #expect(outcome.sentence.contains("Tailscale (m.tail1234.ts.net): no answer in 5 s: is Tailscale on this device?"))
        #expect(!outcome.sentence.contains("-1001") && !outcome.sentence.lowercased().contains("timed out"))
    }

    @Test func atMostThreeAddressesAreTried() async {
        let asked = Asked()
        let many = (10..<14).map { "https://192.0.2.\($0):8765" }
        _ = await tryAddresses(many) { url in
            await asked.add(url)
            return .noAnswer
        }
        #expect(await asked.urls.count == PairingAddressTry.maxAddresses)
    }

    @Test func aPhoneLinkWithALocalNameFirstPairsOverTheTailnetAddress() async {
        let outcome = await tryAddresses([local, tail]) { url in
            url == local ? .nameNotFound : nil
        }
        #expect(outcome.chosen == tail)
    }
}

/// The first wait returns at once; every later one lasts until it is cancelled.
private actor OnlyTheFirstBudgetRunsOut {
    private var waits = 0
    func wait() async {
        waits += 1
        if waits > 1 { try? await Task.sleep(for: .seconds(3600)) }
    }
}

private actor Asked {
    private(set) var urls: [String] = []
    func add(_ url: String) { urls.append(url) }
}
