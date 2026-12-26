import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime

/// The Models window's two newer engine routes (#6588): the one search over the cloud providers' model lists
/// (`models.search.includes-provider-catalogs`, `GET /api/recipes/candidates/provider-models`) and a card's editing
/// (`models.card.editable`, `GET`/`PUT`/`DELETE /api/recipes/cards/edit`). It works out nothing: the cards, their provider,
/// price and "Usable" words are the engine's; an edit is checked by the engine, which answers a refusal in words.
@MainActor
@Observable
public final class ModelsCatalogStore {
    /// A cloud provider's model as a card line: the engine's words, shown as they came.
    public struct ProviderCard: Identifiable, Equatable {
        public let id: String
        public let name: String
        public let provider: String
        public let price: String?
        public let usableWords: String
        public let usable: Bool

        public init(id: String, name: String, provider: String, price: String?, usableWords: String, usable: Bool) {
            self.id = id
            self.name = name
            self.provider = provider
            self.price = price
            self.usableWords = usableWords
            self.usable = usable
        }
    }

    /// One card's editable fields, as published and as the person edited them.
    public struct EditView: Equatable {
        public var published: [String: String]
        public var edit: [String: String]
        public var card: [String: String]

        public init(published: [String: String], edit: [String: String], card: [String: String]) {
            self.published = published
            self.edit = edit
            self.card = card
        }
    }

    /// The engine's route, named in a failure line.
    public nonisolated static let editRoute = "/api/recipes/cards/edit"

    /// What the last search found: the cards, and why a provider did not answer, in the engine's words.
    public struct ProviderSearch: Equatable {
        public var cards: [ProviderCard] = []
        public var notes: [String] = []

        public init(cards: [ProviderCard] = [], notes: [String] = []) {
            self.cards = cards
            self.notes = notes
        }
    }

    public var providerSearch = ProviderSearch()
    public var edits: [String: EditView] = [:]
    public var errorMessage: String?

    public let client: FicheroClient

    public init(client: FicheroClient) { self.client = client }

    /// The words a card's edit answer reads back as.
    public nonisolated static func view(_ answer: Components.Schemas.CardEditView) -> EditView {
        func words(_ container: OpenAPIRuntime.OpenAPIObjectContainer) -> [String: String] {
            container.value.compactMapValues { $0 }.compactMapValues { value in
                switch value {
                case let text as String: text
                case let list as [Any?]: list.compactMap { $0 as? String }.joined(separator: ", ")
                case let number as Double: String(number)
                case let number as Int: String(number)
                default: nil
                }
            }
        }
        return EditView(published: words(answer.published.additionalProperties), edit: words(answer.edit.additionalProperties),
                        card: words(answer.card.additionalProperties))
    }
}
