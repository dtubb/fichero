import FicheroAPIClient
import Foundation
import SwiftUI

/// `hands.calib.four-bands-in-the-reader` (#6972): the Reader's tint of each word of a reading by one of four bands
/// of calibrated probability, as the engine's readings list gives them (`bands` on a reading). The engine owns the
/// bounds (one table in `training/calibration.py`) and sends them with the reading; this type only maps a band to
/// how it is drawn. A tint is never the only signal: each band also has an underline mark and a name.
struct ReaderConfidenceBands: Equatable {
    enum Band: String, CaseIterable, Equatable {
        case trusted, likely, unsure, notRead = "not read"

        /// A band name this build does not know is drawn as not read: no tint is a claim the build cannot make.
        init(engineName: String) { self = Band(rawValue: engineName) ?? .notRead }

        var label: String {
            switch self {
            case .trusted: String(localized: "Trusted", comment: "Confidence band of a word: read right nearly every time")
            case .likely: String(localized: "Likely", comment: "Confidence band of a word: probably read right")
            case .unsure: String(localized: "Unsure", comment: "Confidence band of a word: often read wrong")
            case .notRead: String(localized: "Not read", comment: "Confidence band of a word the reader gave no figure for")
            }
        }

        /// The tint behind a word; nil for trusted, which carries no tint (it is the reading as it should be).
        var tint: Color? {
            switch self {
            case .trusted: nil
            case .likely: .yellow.opacity(0.25)
            case .unsure: .orange.opacity(0.4)
            case .notRead: .gray.opacity(0.35)
            }
        }

        /// The underline that marks the band beside its tint, so a tint is never the only signal.
        var underline: Text.LineStyle? {
            switch self {
            case .trusted: nil
            case .likely: Text.LineStyle(pattern: .dot)
            case .unsure: Text.LineStyle(pattern: .solid)
            case .notRead: Text.LineStyle(pattern: .dash)
            }
        }
    }

    struct Word: Equatable {
        let text: String
        let start: Int
        let end: Int
        let band: Band
    }

    /// A band and the lowest calibrated probability in it.
    struct Bound: Equatable {
        let band: Band
        let lowest: Double
    }

    /// The engine's reason a reading has no bands, as a code the app words.
    enum Reason: Equatable {
        case notCalibrated, noCharacterConfidences

        init(code: String?) { self = code == "no_character_confidences" ? .noCharacterConfidences : .notCalibrated }

        var text: String {
            switch self {
            case .notCalibrated: String(localized: "not calibrated yet", comment: "Why a reading's words have no confidence tint")
            case .noCharacterConfidences:
                String(localized: "no confidence for each character", comment: "Why a reading's words have no confidence tint")
            }
        }
    }

    /// Why there are no words to tint; nil when there are.
    let why: Reason?
    let words: [Word]
    /// The band bounds, highest first, for the legend.
    let bounds: [Bound]
    /// When the calibration was fitted, and its error on the report half.
    let fittedAt: Date?
    let ece: Double?

    var isCalibrated: Bool { why == nil }

    init(_ generated: Components.Schemas.ReadingBands) {
        let calibrated = generated.calibrated
        why = calibrated ? nil : Reason(code: generated.why)
        words = calibrated
            ? (generated.words ?? []).map { Word(text: $0.text, start: $0.start, end: $0.end, band: Band(engineName: $0.band.rawValue)) }
            : []
        bounds = (generated.bounds ?? []).map { Bound(band: Band(engineName: $0.band.rawValue), lowest: $0.lowest) }
        fittedAt = generated.fittedAt.flatMap(Self.date)
        ece = generated.ece
    }

    init(why: Reason?, words: [Word], bounds: [Bound], fittedAt: Date?, ece: Double?) {
        self.why = why
        self.words = words
        self.bounds = bounds
        self.fittedAt = fittedAt
        self.ece = ece
    }

    /// The engine's ISO stamp (with or without fractional seconds); nil when it is neither.
    private static func date(_ stamp: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return fractional.date(from: stamp) ?? ISO8601DateFormatter().date(from: stamp)
    }

    /// The legend: the bands with their bounds, then the calibration's date and error; or why there is none.
    var legend: String {
        if let why { return why.text }
        let parts = bounds.map { bound in
            bound.lowest > 0
                ? String(localized: "\(bound.band.label) \(bound.lowest.formatted(.percent.precision(.fractionLength(0))))+",
                         comment: "A confidence band and the lowest probability in it")
                : bound.band.label
        } + [Band.notRead.label]
        let list = parts.formatted(.list(type: .and, width: .narrow))
        guard let fittedAt, let ece else { return list }
        let day = fittedAt.formatted(date: .abbreviated, time: .omitted)
        let error = ece.formatted(.percent.precision(.fractionLength(0)))
        return String(
            localized: "\(list) — calibrated \(day), error \(error)",
            comment: "The confidence bands, the day the calibration was fitted, and its error")
    }

    /// What VoiceOver says for the tinted reading: each word with its band.
    var spoken: String {
        words.map { String(localized: "\($0.text), \($0.band.label)", comment: "A word and its confidence band, spoken") }
            .formatted(.list(type: .and, width: .narrow))
    }

    /// The reading with each word tinted and underlined by its band, spaces and untouched ranges left plain.
    func attributed(_ content: String) -> AttributedString {
        var result = AttributedString(content)
        let count = content.count
        for word in words where word.start >= 0 && word.end <= count && word.start < word.end {
            let start = result.index(result.startIndex, offsetByCharacters: word.start)
            let end = result.index(result.startIndex, offsetByCharacters: word.end)
            result[start..<end].backgroundColor = word.band.tint
            result[start..<end].underlineStyle = word.band.underline
        }
        return result
    }
}
