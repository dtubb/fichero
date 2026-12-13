//
//  CloudCapFormatTests.swift
//  FicheroTests
//
//  #7099: one format for a cloud cap wherever it is shown or typed (Set Up, Settings, the Models window, the paused-at-cap
//  notice): "$10", never "10" in one place and "$10.00" in another; and the key-save refusal that names status and path.
//

@testable import Fichero
import Testing

@Suite("The cloud cap format")
struct CloudCapFormatTests {
    @Test("whole dollars carry no cents, others two")
    func formats() {
        #expect(CloudCapFix.usd(10) == "$10")
        #expect(CloudCapFix.usd(0) == "$0")
        #expect(CloudCapFix.usd(10.5) == "$10.50")
        #expect(CloudCapFix.usd(1000) == "$1,000")
    }

    @Test("the engine's default monthly cap reads $10 as the prompt")
    func defaultCap() {
        #expect(CloudCapFix.usd(CloudCapsStore.engineDefaultMonthlyUsd) == "$10")
    }

    @Test("the field's format is the same one")
    func fieldFormat() {
        #expect(10.0.formatted(CloudCapFix.usdFormat) == CloudCapFix.usd(10))
    }

    @Test("a key refusal without the engine's reason names the status and the request")
    func keyRefusalWords() {
        let words = ProviderAPIServiceError.refusedAt(404, ProviderAPIService.apiKeyPath("openrouter")).errorDescription ?? ""
        #expect(words.contains("404"))
        #expect(words.contains("POST /api/providers/openrouter/api-key"))
    }
}
