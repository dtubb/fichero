import Foundation

/// One entity's readable entry as the engine's entry composer returns it
/// (`GET /api/kg/entities/{id}/readable`, #4832/#4838). The app draws
/// `sentences` and composes no prose of its own: a sentence's text is the
/// engine's, its `claimIds` are the claims it says.
struct EntityReadableEntry: Decodable, Equatable {
    struct Sentence: Decodable, Equatable {
        let text: String
        let claimIds: [String]
    }

    let entityId: String
    let paragraph: String
    let sentences: [Sentence]

    static func decode(_ data: Data) throws -> EntityReadableEntry {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(EntityReadableEntry.self, from: data)
    }

    /// The Inspector's one summary line: the engine's first sentence.
    var summaryLine: String? { sentences.first?.text }
}
