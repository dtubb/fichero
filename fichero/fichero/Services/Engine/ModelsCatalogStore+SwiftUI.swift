import FicheroAPIClient
import FicheroCore
import Foundation
import OpenAPIRuntime

/// The engine's card routes and the undo steps of an edit (#6588): the calls, kept in the app with the window's undo stack.
extension ModelsCatalogStore {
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
    func put(_ cardId: String, _ fields: [String: Any]) async -> String? {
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

    func revertNow(_ cardId: String) async -> String? {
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
}
