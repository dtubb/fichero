import FicheroCore
import Foundation

/// The window's half of the card edit (#6588): the steps go on the window's undo stack, which is app code.
extension ModelsCatalogStore {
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
}
