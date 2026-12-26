@testable import Fichero
import FicheroCore
import Testing

/// The inspector half of `SelectionGrammarTests` (which runs host-less in FicheroCore): the inspector's entity list
/// names `InspectorEntityBulkSelection` and `InspectorEntitySelectionModifiers`, which live in the app target, so this
/// case runs hosted (#8548).
struct SelectionGrammarInspectorTests {
    private typealias Modifiers = SelectionGrammar.Modifiers

    /// Five rows, in visual order, as `SelectionGrammarTests` uses.
    private static let ids = ["a", "b", "c", "d", "e"]

    // MARK: - The inspector reads the same rules

    /// There must not be a second implementation of this grammar. The
    /// inspector's entity list keeps its own entry point (different modifier
    /// type, no cursor) but must produce the grammar's answer.
    @Test("the inspector entity reducer agrees with the grammar")
    func inspectorReducerAgreesWithTheGrammar() {
        let cases: [(InspectorEntitySelectionModifiers, Modifiers)] = [
            ([], []),
            ([.command], [.command]),
            ([.shift], [.shift]),
            ([.shift, .command], [.shift, .command]),
        ]
        let ids = Self.ids
        for (inspectorModifiers, grammarModifiers) in cases {
            let reduced = InspectorEntityBulkSelection.reduceTap(
                tappedId: "d",
                orderedIds: ids,
                selection: ["a", "b"],
                anchor: "b",
                modifiers: inspectorModifiers
            )
            let grammar = SelectionGrammar.click(
                id: "d",
                in: ids,
                selection: ["a", "b"],
                anchor: "b",
                modifiers: grammarModifiers
            )
            #expect(reduced.selection == grammar.selection)
            #expect(reduced.anchor == grammar.anchor)
        }
    }
}
