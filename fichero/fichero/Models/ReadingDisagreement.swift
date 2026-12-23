import FicheroAPIClient
import Foundation
import Observation
import SwiftUI

/// Where a page's readers disagree (#5665, `source.disagree.route`): the engine's
/// `GET /api/documents/{page_id}/disagreement`, word by word. Agreement, never accuracy: the share of readers that
/// gave each word of the line's medoid reading, after every reading was brought to one convention (`normalisedAs`).
/// The app works nothing out but the order it walks the words in and the tint it draws.
struct ReadingDisagreement: Decodable, Equatable {
    struct Reader: Decodable, Equatable {
        let id: String
        let label: String
    }

    struct Variant: Decodable, Equatable {
        let text: String
        let readers: [String]
    }

    struct Word: Decodable, Equatable {
        let text: String
        let charStart: Int
        let charEnd: Int
        /// `[x, y, width, height]` in the page image's pixels, when the reading places the word.
        let bbox: [Double]?
        /// The share of readers that gave exactly this word, 0–1.
        let agreement: Double
        let variants: [Variant]
    }

    struct Line: Decodable, Equatable {
        let segmentId: String
        let referenceReader: String?
        let text: String?
        let agreement: Double
        let words: [Word]
        /// Every compared reader with no reading of this line, and why; not counted in `agreement` (#6453).
        var absent: [Components.Schemas.AbsentReader]?
        /// A person's check of the line with its origin (#8492); nil when no person has checked it.
        var checked: Checked?
    }

    /// What a person settled a line on, who, and which readers proposed it (empty: typed) (#8492).
    struct Checked: Decodable, Equatable {
        let text: String
        var proposedBy: [String]?
    }

    /// One word's place on the page: its line, then its place in the line.
    struct WordRef: Hashable, Comparable {
        let line: Int
        let word: Int

        static func < (lhs: WordRef, rhs: WordRef) -> Bool {
            (lhs.line, lhs.word) < (rhs.line, rhs.word)
        }
    }

    /// One row of a word's popover: a variant, who gave it, and how many of how many.
    struct VariantRow: Equatable {
        let text: String
        let readers: String
        let count: String
        /// The variant as the readers gave it ("" for nothing): what choosing the row puts in the word's place (#8492).
        var choice: String = ""
        /// The readers (ids) that gave it: the pick's origin, `proposed_by`.
        var readerIds: [String] = []
    }

    let pageId: String?
    let readers: [Reader]
    let pageAgreement: Double?
    let normalisedAs: String?
    let lines: [Line]
    /// What the agreement is, in the engine's words (`1 − d / L`); never "accuracy" (#6453).
    var definition: String?
    /// The pixel size of the image the words' boxes were measured on; nil when no word has one.
    var imageWidth: Double?
    var imageHeight: Double?

    /// The engine's snake_case, read as the app's names.
    static func decode(_ data: Data) throws -> ReadingDisagreement {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(ReadingDisagreement.self, from: data)
    }

    /// Two readings or more: there is something to compare (`source.disagree.fewer-than-two`).
    var isComparable: Bool { readers.count >= 2 }

    /// Every word, in reading order: line by line, word by word.
    var wordRefs: [WordRef] {
        lines.indices.flatMap { line in lines[line].words.indices.map { WordRef(line: line, word: $0) } }
    }

    func word(_ ref: WordRef) -> Word? {
        guard lines.indices.contains(ref.line), lines[ref.line].words.indices.contains(ref.word) else { return nil }
        return lines[ref.line].words[ref.word]
    }

    /// A word below unanimous is doubtful (`source.disagree.next-doubtful`).
    static func isDoubtful(_ word: Word) -> Bool { word.agreement < 1 - 1e-9 }

    /// The doubtful words, in reading order.
    var doubtfulRefs: [WordRef] { wordRefs.filter { word($0).map(Self.isDoubtful) ?? false } }

    /// The next doubtful word after `ref` (the first with none), wrapping at the page's end; nil with none.
    func doubtful(after ref: WordRef?) -> WordRef? {
        let doubtful = doubtfulRefs
        guard let ref else { return doubtful.first }
        return doubtful.first { $0 > ref } ?? doubtful.first
    }

    /// The doubtful word before `ref` (the last with none), wrapping at the page's start; nil with none.
    func doubtful(before ref: WordRef?) -> WordRef? {
        let doubtful = doubtfulRefs
        guard let ref else { return doubtful.last }
        return doubtful.last { $0 < ref } ?? doubtful.last
    }

    /// A word's popover rows (`source.disagree.popover`): each variant, most readers first (the engine's order
    /// kept among equals), the readers by label, and how many of how many; a reader that gave nothing reads as
    /// "(nothing)".
    func variantRows(for word: Word, inLine line: Int? = nil) -> [VariantRow] {
        let total = line.map(readersOfLine) ?? readers.count
        let labels = Dictionary(readers.map { ($0.id, $0.label) }, uniquingKeysWith: { first, _ in first })
        let ordered = word.variants.enumerated().sorted { lhs, rhs in
            lhs.element.readers.count != rhs.element.readers.count
                ? lhs.element.readers.count > rhs.element.readers.count : lhs.offset < rhs.offset
        }
        return ordered.map { _, variant in
            VariantRow(text: variant.text.isEmpty ? "(nothing)" : variant.text,
                       readers: variant.readers.map { labels[$0] ?? $0 }.joined(separator: ", "),
                       count: "\(variant.readers.count) of \(total)", choice: variant.text, readerIds: variant.readers)
        }
    }

    /// The line's text with `choice` in the word's place (`source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written`,
    /// #8492): what a pick sends as the person's reading of the line. The engine's offsets count Unicode scalars; an empty
    /// choice takes the word out with one of its spaces. Nil when the line or word is not there.
    func lineText(choosing choice: String, for ref: WordRef) -> String? {
        guard let word = word(ref), let text = lines[ref.line].text else { return nil }
        var scalars = Array(text.unicodeScalars)
        guard word.charStart >= 0, word.charStart <= word.charEnd, word.charEnd <= scalars.count else { return nil }
        var start = word.charStart, end = word.charEnd
        if choice.isEmpty {
            if end < scalars.count, scalars[end] == " " { end += 1 } else if start > 0, scalars[start - 1] == " " { start -= 1 }
        }
        scalars.replaceSubrange(start..<end, with: Array(choice.unicodeScalars))
        var out = String.UnicodeScalarView()
        out.append(contentsOf: scalars)
        return String(out)
    }

    /// The quiet rows under a word's variants: each compared reader with no reading of the line, "<label>: <why>".
    func absentRows(inLine line: Int) -> [String] {
        guard lines.indices.contains(line) else { return [] }
        let labels = Dictionary(readers.map { ($0.id, $0.label) }, uniquingKeysWith: { first, _ in first })
        return (lines[line].absent ?? []).map { "\(labels[$0.reader] ?? $0.reader): \($0.why)" }
    }

    /// The N of "n of N": the readers that read the line (every compared reader less the absent ones).
    func readersOfLine(_ line: Int) -> Int {
        guard lines.indices.contains(line) else { return readers.count }
        return max(readers.count - (lines[line].absent?.count ?? 0), 0)
    }

    /// An agreement figure in words: "82% agreement".
    static func percent(_ agreement: Double) -> String {
        agreement.formatted(.percent.precision(.fractionLength(0))) + " agreement"
    }
}

/// The words' tints over the page image (`source.disagree.lens`): each word with a box, scaled from the frame the
/// boxes were measured on to the size the page is drawn at; the lines with a word that has no box stay as text.
enum DisagreementOverlay {
    struct Box: Equatable {
        let ref: ReadingDisagreement.WordRef
        let rect: CGRect
        let tint: DisagreementTint
    }

    /// The frame the boxes were measured on: the engine's image size, else the image's own.
    static func frame(of disagreement: ReadingDisagreement, imageSize: CGSize) -> CGSize {
        if let width = disagreement.imageWidth, let height = disagreement.imageHeight, width > 0, height > 0 {
            return CGSize(width: width, height: height)
        }
        return imageSize
    }

    /// Every word with a box, in reading order, placed at `drawnAt` (the size the page is drawn at).
    static func boxes(_ disagreement: ReadingDisagreement, frame: CGSize, drawnAt size: CGSize) -> [Box] {
        guard frame.width > 0, frame.height > 0 else { return [] }
        let scaleX = size.width / frame.width, scaleY = size.height / frame.height
        return disagreement.wordRefs.compactMap { ref in
            guard let word = disagreement.word(ref), let box = word.bbox, box.count == 4 else { return nil }
            let rect = CGRect(x: box[0] * scaleX, y: box[1] * scaleY, width: box[2] * scaleX, height: box[3] * scaleY)
            return Box(ref: ref, rect: rect, tint: DisagreementTint.of(word.agreement))
        }
    }

    /// Whether any word has a box: the page is drawn.
    static func hasBoxes(_ disagreement: ReadingDisagreement) -> Bool {
        disagreement.lines.contains { $0.words.contains { $0.bbox?.count == 4 } }
    }

    /// The lines listed as text: those with a word that has no box.
    static func linesAsText(_ disagreement: ReadingDisagreement) -> [Int] {
        disagreement.lines.indices.filter { disagreement.lines[$0].words.contains { $0.bbox?.count != 4 } }
    }
}

/// How a word is tinted by its agreement (`source.disagree.lens`): plain when unanimous, yellow from 0.6 up to 1,
/// red below 0.6.
enum DisagreementTint: Equatable {
    case unanimous, some, most

    /// Below this, most readers did not give the word: red.
    static let redBelow = 0.6

    static func of(_ agreement: Double) -> DisagreementTint {
        if agreement >= 1 - 1e-9 { return .unanimous }
        return agreement >= redBelow ? .some : .most
    }

    var color: Color {
        switch self {
        case .unanimous: .clear
        case .some: .yellow.opacity(0.35)
        case .most: .red.opacity(0.35)
        }
    }
}

/// The word as written, for the top of its popover (#8492): a crop of the page image around the word's box, padded,
/// in the frame the boxes were measured on; with no box for the word, the line's boxes together; with none, the line's
/// own picture from the engine (`GET /api/segments/{id}/picture`).
enum DisagreementCrop: Equatable {
    case page(CGRect)
    case line(segmentId: String)

    static func of(_ disagreement: ReadingDisagreement, _ ref: ReadingDisagreement.WordRef) -> DisagreementCrop? {
        guard disagreement.lines.indices.contains(ref.line), let word = disagreement.word(ref) else { return nil }
        let line = disagreement.lines[ref.line]
        func rect(_ box: [Double]?) -> CGRect? {
            guard let box, box.count == 4, box[2] > 0, box[3] > 0 else { return nil }
            return CGRect(x: box[0], y: box[1], width: box[2], height: box[3])
        }
        let found = rect(word.bbox) ?? line.words.compactMap { rect($0.bbox) }.reduce(nil) { $0?.union($1) ?? $1 }
        guard let found else { return .line(segmentId: line.segmentId) }
        return .page(padded(found, within: disagreement))
    }

    /// Half the word's height of room above and below, one height either side, kept inside the image.
    static func padded(_ rect: CGRect, within disagreement: ReadingDisagreement) -> CGRect {
        let grown = rect.insetBy(dx: -rect.height, dy: -rect.height / 2)
        guard let width = disagreement.imageWidth, let height = disagreement.imageHeight, width > 0, height > 0 else {
            return grown
        }
        return grown.intersection(CGRect(x: 0, y: 0, width: width, height: height))
    }
}

/// What the engine could not give, in words.
enum ReadingDisagreementUnavailable: LocalizedError, Equatable {
    /// No engine to ask (a store made without a client: previews).
    case notYetBuilt
    /// The engine refused, in its own words.
    case refused(String)

    var errorDescription: String? {
        switch self {
        case .notYetBuilt: "Fichero cannot compare this page's readers yet."
        case .refused(let words): words
        }
    }
}

/// A project's pages' disagreement, read once per page and kept, with the word selected on each
/// (`source.disagree.*`). One per project (`LibraryReference.disagreementStore`).
@MainActor
@Observable
final class ReadingDisagreementStore {
    enum State: Equatable {
        case loading
        case loaded(ReadingDisagreement)
        case unavailable(String)
    }

    /// Reads one page's disagreement.
    typealias Source = @MainActor (String) async throws -> ReadingDisagreement

    /// A store with no engine (previews): it says so.
    static let notYetBuilt: Source = { _ in throw ReadingDisagreementUnavailable.notYetBuilt }

    /// The engine's `GET /api/documents/{page_id}/disagreement`, through the generated client, read as the app's
    /// shape. A refusal is said in the engine's words.
    static func engine(_ client: FicheroClient) -> Source {
        { pageId in
            let response = try await client.api.getPageDisagreementApiDocumentsPageIdDisagreementGet(
                path: .init(pageId: pageId)
            )
            switch response {
            case .ok(let success):
                return try ReadingDisagreement.decode(try JSONEncoder().encode(try success.body.json))
            case .unprocessableContent:
                throw ReadingDisagreementUnavailable.refused("Fichero could not compare this page's readers.")
            case .undocumented(let code, let payload):
                let words = await EngineErrorDetail.message(from: payload)
                throw ReadingDisagreementUnavailable.refused(words ?? "Could not compare the readers (HTTP \(code)).")
            }
        }
    }

    private(set) var pages: [String: State] = [:]
    /// The word selected on each page, by page id.
    var selected: [String: ReadingDisagreement.WordRef] = [:]
    private let source: Source

    init(source: @escaping Source = ReadingDisagreementStore.notYetBuilt) {
        self.source = source
    }

    func disagreement(of pageId: String) -> ReadingDisagreement? {
        if case .loaded(let disagreement) = pages[pageId] { return disagreement }
        return nil
    }

    func load(pageId: String) async {
        if pages[pageId] == nil { pages[pageId] = .loading }
        do {
            let found = try await source(pageId)
            if pages[pageId] != .loaded(found) { pages[pageId] = .loaded(found) }
        } catch {
            if error.isCancellationError { return }
            pages[pageId] = .unavailable(error.localizedDescription)
        }
    }

    /// Move the selection to the next doubtful word; false with none.
    @discardableResult
    func selectNextDoubtful(on pageId: String) -> Bool {
        guard let next = disagreement(of: pageId)?.doubtful(after: selected[pageId]) else { return false }
        selected[pageId] = next
        return true
    }

    /// Move the selection to the previous doubtful word; false with none.
    @discardableResult
    func selectPreviousDoubtful(on pageId: String) -> Bool {
        guard let previous = disagreement(of: pageId)?.doubtful(before: selected[pageId]) else { return false }
        selected[pageId] = previous
        return true
    }
}
