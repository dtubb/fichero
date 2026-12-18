import FicheroAPIClient
import SwiftUI

/// Edit and Revert for the card in the Inspector (`models.card.editable`, #6588): the person corrects the card's fields; the
/// engine keeps the edit as theirs beside the published card, and the runner and the recipe designer read the edited card.
/// Edit and Revert are undoable (⌘Z).
struct ModelsCardEditSection: View {
    let cardId: String
    let store: ModelsCatalogStore
    /// The project's service and the window's steps: an edit or a revert is one ⌘Z step (`UndoableChange`).
    var undo: (any UndoSetEngine)?
    @Environment(WindowSteps.self) private var steps: WindowSteps?
    @State private var editing = false

    /// The editable fields, in the order the sheet shows them: engine field name, label, and whether it is a list or a number.
    private static let fields: [(key: String, label: String)] = [
        ("short_name", "Name"), ("note", "Note"), ("languages", "Languages"), ("scripts", "Scripts"),
        ("handwriting_scripts", "Hands"), ("material", "Material"), ("licence", "Licence"),
        ("cer_published", "Measured CER"), ("memory_gb", "Memory (GB)")
    ]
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

    var body: some View {
        let view = store.edits[cardId]
        Group {
            Button("Edit Card…") { editing = true }
                .accessibilityIdentifier("models.inspector.card.edit")
            if let view, !view.edit.isEmpty {
                Text("Edited by you. The published card stays beside it.").font(.caption).foregroundStyle(.secondary)
                Button("Revert to the Published Card") { Task { await store.revert(cardId, undo: undo, steps: steps) } }
                    .accessibilityIdentifier("models.inspector.card.revert")
            }
            if let message = store.errorMessage { Text(message).foregroundStyle(.red) }
        }
        .task(id: cardId) { await store.load(cardId) }
        .sheet(isPresented: $editing) { sheet }
    }

    private var sheet: some View {
        EditForm(cardId: cardId, start: store.edits[cardId]?.card ?? [:], fields: Self.fields) { typed in
            var changes: [String: Any] = [:]
            for (key, text) in typed {
                if let value = Self.value(key, typed: text), (store.edits[cardId]?.card[key] ?? "") != text { changes[key] = value }
            }
            editing = false
            guard !changes.isEmpty else { return }
            Task { await store.save(cardId, fields: changes, undo: undo, steps: steps) }
        } cancel: { editing = false }
    }

    private struct EditForm: View {
        let cardId: String
        let fields: [(key: String, label: String)]
        let save: ([String: String]) -> Void
        let cancel: () -> Void
        @State private var typed: [String: String]

        init(cardId: String, start: [String: String], fields: [(key: String, label: String)],
             save: @escaping ([String: String]) -> Void, cancel: @escaping () -> Void) {
            self.cardId = cardId
            self.fields = fields
            self.save = save
            self.cancel = cancel
            _typed = State(initialValue: start)
        }

        var body: some View {
            Form {
                ForEach(fields, id: \.key) { field in
                    TextField(field.label, text: Binding(get: { typed[field.key] ?? "" }, set: { typed[field.key] = $0 }))
                }
                HStack {
                    Spacer()
                    Button("Cancel", role: .cancel, action: cancel)
                    Button("Save") { save(typed) }.keyboardShortcut(.defaultAction)
                }
            }
            .formStyle(.grouped)
            .frame(minWidth: 420, minHeight: 380)
            .accessibilityIdentifier("models.card.edit.sheet")
        }
    }
}

#Preview("Edit and Revert for a card") {
    let store = ModelsCatalogStore(client: FicheroClient(libraryPath: nil))
    Form { ModelsCardEditSection(cardId: "kraken:builtin/blla@bundled", store: store) }
        .formStyle(.grouped)
        .frame(width: 300, height: 200)
}
