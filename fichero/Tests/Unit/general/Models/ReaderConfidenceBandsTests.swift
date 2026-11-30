@testable import Fichero
import Foundation
import Testing

/// `hands.calib.four-bands-in-the-reader` (#6972): how the engine's bands for a reading's words are drawn. The tint
/// and the underline mark are a function of the band; a reading with no fit has no tint and says "not calibrated yet".
struct ReaderConfidenceBandsTests {
    private func calibrated() -> ReaderConfidenceBands {
        ReaderConfidenceBands(
            why: nil,
            words: [
                .init(text: "uno", start: 0, end: 3, band: .init(engineName: "trusted")),
                .init(text: "dos", start: 4, end: 7, band: .init(engineName: "likely")),
                .init(text: "tres", start: 8, end: 12, band: .init(engineName: "unsure"))
            ],
            bounds: [.init(band: .trusted, lowest: 0.95), .init(band: .likely, lowest: 0.80), .init(band: .unsure, lowest: 0)],
            fittedAt: Date(timeIntervalSince1970: 1_795_000_000), ece: 0.04
        )
    }

    @Test("each band has its own tint or none, and a mark besides the tint")
    func eachBandIsDrawnApart() {
        #expect(ReaderConfidenceBands.Band.trusted.tint == nil)
        #expect(ReaderConfidenceBands.Band.trusted.underline == nil)
        for band in [ReaderConfidenceBands.Band.likely, .unsure, .notRead] {
            #expect(band.tint != nil && band.underline != nil)
        }
        let tints = [ReaderConfidenceBands.Band.likely, .unsure, .notRead].map { String(describing: $0.tint) }
        #expect(Set(tints).count == 3)
        #expect(Set(ReaderConfidenceBands.Band.allCases.map(\.label)).count == 4)
    }

    @Test("the engine's band names map to the four bands, and an unknown name is not read")
    func engineNames() {
        #expect(["trusted", "likely", "unsure", "not read"].map { ReaderConfidenceBands.Band(engineName: $0) }
            == [.trusted, .likely, .unsure, .notRead])
        #expect(ReaderConfidenceBands.Band(engineName: "excellent") == .notRead)
    }

    @Test("the attributed reading tints each word by its band and leaves the spaces and the trusted word plain")
    func attributedReading() {
        let text = calibrated().attributed("uno dos tres")
        let runs = text.runs.map { (String(text[$0.range].characters), $0.backgroundColor != nil) }
        #expect(runs.map(\.0) == ["uno ", "dos", " ", "tres"])
        #expect(runs.map(\.1) == [false, true, false, true])
    }

    @Test("the legend names the bands with their bounds, then the calibration's date and its error")
    func legend() {
        let legend = calibrated().legend
        for expected in ["Trusted 95%+", "Likely 80%+", "Unsure", "Not read", "4%"] { #expect(legend.contains(expected)) }
        #expect(legend.contains(Date(timeIntervalSince1970: 1_795_000_000).formatted(date: .abbreviated, time: .omitted)))
    }

    @Test("no fit: no tint, and the legend says not calibrated yet")
    func noFit() {
        let none = ReaderConfidenceBands(why: .init(code: "not_calibrated"), words: [], bounds: [], fittedAt: nil, ece: nil)
        #expect(!none.isCalibrated)
        #expect(none.legend == "not calibrated yet")
        #expect(none.attributed("uno dos").runs.allSatisfy { $0.backgroundColor == nil })
    }

    @Test("a reason code the app does not know reads as not calibrated yet")
    func reasonCodes() {
        #expect(ReaderConfidenceBands.Reason(code: "no_character_confidences") == .noCharacterConfidences)
        #expect(ReaderConfidenceBands.Reason(code: "something else") == .notCalibrated)
        #expect(ReaderConfidenceBands.Reason(code: nil) == .notCalibrated)
    }
}
