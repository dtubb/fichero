import Foundation

/// An entity's readable paragraph as the engine writes it (`GET /api/kg/entities/{id}/readable`, no model in the
/// path, #4852). The app draws what it is given: one sentence per engine sentence, each followed by a numbered
/// citation per statement behind it; a citation, and the clause text itself, is a door to that statement's page.
struct ReadableEntry: Decodable, Equatable {
    /// A stretch of the paragraph (code-point offsets, as the engine counts them) and the statements behind it.
    struct Clause: Decodable, Equatable {
        let start: Int
        let end: Int
        let claimIds: [String]
    }

    struct Sentence: Decodable, Equatable {
        let text: String
        let claimIds: [String]
        let start: Int
        let clauses: [Clause]

        init(text: String, claimIds: [String], start: Int = 0, clauses: [Clause] = []) {
            self.text = text
            self.claimIds = claimIds
            self.start = start
            self.clauses = clauses
        }

        init(from decoder: Decoder) throws {
            let fields = try decoder.container(keyedBy: CodingKeys.self)
            text = try fields.decode(String.self, forKey: .text)
            claimIds = try fields.decode([String].self, forKey: .claimIds)
            start = try fields.decodeIfPresent(Int.self, forKey: .start) ?? 0
            clauses = try fields.decodeIfPresent([Clause].self, forKey: .clauses) ?? []
        }

        private enum CodingKeys: String, CodingKey { case text, claimIds, start, clauses }

        /// The sentence text cut at its clauses: each piece with the first statement of the clause it is, nil for
        /// text outside any clause. A clause that does not sit inside the sentence is ignored.
        var pieces: [(text: String, claimId: String?)] {
            let scalars = Array(text.unicodeScalars)
            var out: [(text: String, claimId: String?)] = []
            var cursor = 0
            let ordered = clauses.sorted { $0.start < $1.start }
            for clause in ordered {
                let lower = clause.start - start
                let upper = clause.end - start
                guard let claimId = clause.claimIds.first, lower >= cursor, upper > lower, upper <= scalars.count
                else { continue }
                if lower > cursor { out.append((Self.string(scalars[cursor..<lower]), nil)) }
                out.append((Self.string(scalars[lower..<upper]), claimId))
                cursor = upper
            }
            if cursor < scalars.count { out.append((Self.string(scalars[cursor...]), nil)) }
            return out
        }

        private static func string(_ slice: ArraySlice<Unicode.Scalar>) -> String {
            var view = String.UnicodeScalarView()
            view.append(contentsOf: slice)
            return String(view)
        }
    }

    let entityId: String
    let paragraph: String
    let sentences: [Sentence]

    /// Decodes the engine's snake_case body.
    static func decode(_ data: Data) throws -> ReadableEntry {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(ReadableEntry.self, from: data)
    }

    /// The statement ids a citation link names, in the order the sentences cite them.
    var citedClaimIds: [String] { sentences.flatMap(\.claimIds) }

    /// The citation link for one statement: the same internal scheme the biography's sentence links use.
    static func citationURL(claimId: String) -> URL? {
        var parts = URLComponents()
        parts.scheme = EntityDigestContent.claimLinkScheme
        parts.host = claimId
        return parts.url
    }

    /// The paragraph with a `[n]` citation after each sentence for every statement behind it. `n` counts statements
    /// across the whole paragraph, so two citations never share a number. A sentence with no statement behind it
    /// stays plain text: a link that goes nowhere is worse than none.
    var attributed: AttributedString {
        var prose = AttributedString()
        var number = 0
        for (index, sentence) in sentences.enumerated() {
            if index > 0 { prose += AttributedString(" ") }
            for piece in sentence.pieces {
                var run = AttributedString(piece.text)
                if let claimId = piece.claimId, let url = Self.citationURL(claimId: claimId) { run.link = url }
                prose += run
            }
            for claimId in sentence.claimIds {
                number += 1
                var marker = AttributedString("[\(number)]")
                if let url = Self.citationURL(claimId: claimId) {
                    marker.link = url
                }
                prose += marker
            }
        }
        return prose
    }

    /// The statement id a tapped citation link names, nil for any other link.
    static func claimId(fromCitation url: URL) -> String? {
        guard url.scheme == EntityDigestContent.claimLinkScheme else { return nil }
        return url.host
    }
}
