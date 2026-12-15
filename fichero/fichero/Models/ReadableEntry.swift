import Foundation

/// An entity's readable paragraph as the engine writes it (`GET /api/kg/entities/{id}/readable`, no model in the
/// path, #4852). The app draws what it is given: one sentence per engine sentence, each followed by a numbered
/// citation per statement behind it; a citation is a door to that statement's page.
struct ReadableEntry: Decodable, Equatable {
    struct Sentence: Decodable, Equatable {
        let text: String
        let claimIds: [String]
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
            prose += AttributedString(sentence.text)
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
