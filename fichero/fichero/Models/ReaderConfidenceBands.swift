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
            case .trusted: "Trusted"
            case .likely: "Likely"
            case .unsure: "Unsure"
            case .notRead: "Not read"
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

    /// Why there are no words to tint ("not calibrated yet"); nil when there are.
    let why: String?
    let words: [Word]
    /// The band bounds, highest first, for the legend.
    let bounds: [(band: Band, lowest: Double)]
    /// The calibration's date (the day of its ISO stamp) and its error on the report half.
    let fittedOn: String?
    let ece: Double?

    var isCalibrated: Bool { why == nil }

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.why == rhs.why && lhs.words == rhs.words && lhs.fittedOn == rhs.fittedOn && lhs.ece == rhs.ece
            && lhs.bounds.map(\.lowest) == rhs.bounds.map(\.lowest) && lhs.bounds.map(\.band) == rhs.bounds.map(\.band)
    }

    init(why: String?, words: [Word], bounds: [(band: Band, lowest: Double)], fittedOn: String?, ece: Double?) {
        self.why = why
        self.words = words
        self.bounds = bounds
        self.fittedOn = fittedOn
        self.ece = ece
    }

    init(_ generated: Components.Schemas.ReadingBands) {
        self.init(
            why: generated.calibrated ? nil : (generated.why ?? "not calibrated yet"),
            words: generated.calibrated
                ? (generated.words ?? []).map { Word(text: $0.text, start: $0.start, end: $0.end, band: Band(engineName: $0.band)) }
                : [],
            bounds: (generated.bounds ?? []).map { (Band(engineName: $0.band), $0.lowest) },
            fittedOn: generated.fittedAt.map { String($0.prefix(10)) },
            ece: generated.ece
        )
    }

    /// The legend: the bands with their bounds, then the calibration's date and error; or why there is none.
    var legend: String {
        guard isCalibrated else { return why ?? "not calibrated yet" }
        var parts = bounds.map { entry in
            entry.lowest > 0 ? "\(entry.band.label) \(Int((entry.lowest * 100).rounded()))%+" : entry.band.label
        }
        parts.append(Band.notRead.label)
        var text = parts.joined(separator: " · ")
        if let fittedOn { text += " — calibrated \(fittedOn)" }
        if let ece { text += ", error \(Int((ece * 100).rounded()))%" }
        return text
    }

    /// The reading with each word tinted and underlined by its band, spaces and untouched ranges left plain.
    func attributed(_ content: String) -> AttributedString {
        var result = AttributedString(content)
        let characters = Array(content)
        for word in words where word.start >= 0 && word.end <= characters.count && word.start < word.end {
            let start = result.index(result.startIndex, offsetByCharacters: word.start)
            let end = result.index(result.startIndex, offsetByCharacters: word.end)
            result[start..<end].backgroundColor = word.band.tint
            result[start..<end].underlineStyle = word.band.underline
        }
        return result
    }
}
