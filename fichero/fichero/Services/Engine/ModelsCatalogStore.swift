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
final class ModelsCatalogStore {
    /// A cloud provider's model as a card line: the engine's words, shown as they came.
    struct ProviderCard: Identifiable, Equatable {
        let id: String
        let name: String
        let provider: String
        let price: String?
        let usableWords: String
        let usable: Bool
    }

    /// One card's editable fields, as published and as the person edited them.
    struct EditView: Equatable {
        var published: [String: String]
        var edit: [String: String]
        var card: [String: String]
    }

    /// The engine's route, named in a failure line.
    nonisolated static let editRoute = "/api/recipes/cards/edit"

    /// What the last search found: the cards, and why a provider did not answer, in the engine's words.
    struct ProviderSearch: Equatable {
        var cards: [ProviderCard] = []
        var notes: [String] = []
    }

    private(set) var providerSearch = ProviderSearch()
    private(set) var edits: [String: EditView] = [:]
    var errorMessage: String?

    private let client: FicheroClient

    init(client: FicheroClient) { self.client = client }

    // MARK: The search

    func searchProviders(_ words: String) async {
        do {
            let response = try await client.api.providerModelCandidatesApiRecipesCandidatesProviderModelsGet(query: .init(q: words))
            guard case .ok(let answer) = response else { providerSearch = ProviderSearch(); return }
            let found = try answer.body.json
            let foundCards = found.cards.compactMap { card -> ProviderCard? in
                let value = card.additionalProperties.value
                guard let id = value["model_id"] as? String else { return nil }
                let provider = value["provider"] as? String ?? ""
                let price = (value["price_per_page"] as? Double).map { String(format: "$%.4f per page", $0) }
                return ProviderCard(id: "\(provider)|\(id)", name: value["name"] as? String ?? id, provider: provider,
                                    price: price, usableWords: value["usable_words"] as? String ?? "",
                                    usable: value["usable"] as? Bool ?? false)
            }
            let refusals = found.sources.compactMap { source -> String? in
                let value = source.additionalProperties.value
                return (value["answered"] as? Bool) == false ? value["why"] as? String : nil
            }
            providerSearch = ProviderSearch(cards: foundCards, notes: refusals)
        } catch {
            if error.isCancellationError { return }
            providerSearch = ProviderSearch(notes: ["Could not read the providers' model lists: \(error.localizedDescription)"])
        }
    }

    // MARK: Editing a card

    func load(_ cardId: String) async {
        do {
            if case .ok(let answer) = try await client.api.getCardEditApiRecipesCardsEditGet(query: .init(id: cardId)) {
                edits[cardId] = Self.view(try answer.body.json)
            }
        } catch {
            if !error.isCancellationError { errorMessage = "Could not read this card's edits: \(error.localizedDescription)" }
        }
    }

    /// Keeps the person's corrections (`fields`: text, a list of words or a number each). The step is one ⌘Z on the window's UndoManager
    /// (`UndoableChange.register` files the audit row the engine answered): Undo puts back the corrections the card had before.
    func save(_ cardId: String, fields: [String: Any], undo: (any UndoSetEngine)?, steps: WindowSteps?) async {
        guard let auditId = await put(cardId, fields) else { return }
        register(auditId, "Edit Card", cardId, undo, steps)
    }

    /// Revert: the published card is read again. Undo puts the edit back.
    func revert(_ cardId: String, undo: (any UndoSetEngine)?, steps: WindowSteps?) async {
        guard let auditId = await revertNow(cardId) else { return }
        register(auditId, "Revert Card", cardId, undo, steps)
    }

    private func register(_ auditId: String?, _ name: String, _ cardId: String, _ undo: (any UndoSetEngine)?, _ steps: WindowSteps?) {
        UndoableChange.register(auditId.flatMap { $0.isEmpty ? nil : [$0] } ?? [], named: name, service: undo, steps: steps,
                                afterEach: { [weak self] in await self?.load(cardId) })
    }

    /// The audit row of the saved edit (empty when the engine named none); nil when it was not kept.
    private func put(_ cardId: String, _ fields: [String: Any]) async -> String? {
        do {
            let sendable: [String: (any Sendable)?] = fields.compactMapValues { value in
                switch value {
                case let text as String: text
                case let list as [String]: list
                case let number as Double: number
                default: nil
                }
            }
            let body = Components.Schemas.CardEditRequest(
                id: cardId, fields: .init(additionalProperties: try OpenAPIObjectContainer(unvalidatedValue: sendable)))
            switch try await client.api.putCardEditApiRecipesCardsEditPut(body: .json(body)) {
            case .ok(let answer):
                let kept = try answer.body.json
                edits[cardId] = Self.view(kept)
                errorMessage = nil
                return kept.auditId ?? ""
            case .unprocessableContent: errorMessage = "Fichero Server would not keep these edits; check the fields."
            case .undocumented(let code, _): errorMessage = "Could not save the edit to \(Self.editRoute) (HTTP \(code))."
            }
        } catch {
            if !error.isCancellationError { errorMessage = "Could not save the edit: \(error.localizedDescription)" }
        }
        return nil
    }

    private func revertNow(_ cardId: String) async -> String? {
        do {
            if case .ok(let answer) = try await client.api.revertCardEditApiRecipesCardsEditDelete(query: .init(id: cardId)) {
                let kept = try answer.body.json
                edits[cardId] = Self.view(kept)
                errorMessage = nil
                return kept.auditId ?? ""
            }
        } catch {
            if !error.isCancellationError { errorMessage = "Could not revert the card: \(error.localizedDescription)" }
        }
        return nil
    }

    nonisolated static let numberFields: Set<String> = ["cer_published", "memory_gb"]
    nonisolated static let listFields: Set<String> = ["languages", "scripts", "handwriting_scripts", "material"]

    /// The engine's value for what the person typed: a list of words, a number or text; nil leaves the field as it is.
    nonisolated static func value(_ key: String, typed: String) -> Any? {
        let text = typed.trimmingCharacters(in: .whitespaces)
        if listFields.contains(key) {
            return text.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        }
        if numberFields.contains(key) { return Double(text) }
        return text
    }

    /// The engine's values for the words a card's edit was read back as: a list field a list, a number field a number, so the
    /// PUT that undoes an edit is accepted (a field whose words are not a number is left out).
    nonisolated static func fields(_ words: [String: String]) -> [String: Any] {
        words.reduce(into: [:]) { result, pair in
            if let typed = Self.value(pair.key, typed: pair.value) { result[pair.key] = typed }
        }
    }

    private nonisolated static func view(_ answer: Components.Schemas.CardEditView) -> EditView {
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
