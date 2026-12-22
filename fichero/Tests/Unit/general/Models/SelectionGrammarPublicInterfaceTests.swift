import Fichero
import Foundation
import Testing

/// code-org.core.first-leaf: `SelectionGrammar` is used from outside its module through its public interface alone.
/// This file imports the module WITHOUT `@testable`, so an access word missing from a nested type, an option or an
/// initialiser is a compile error here. It stays in the hosted target when the grammar moves into `FicheroCore`, and then
/// proves a remaining hosted consumer sees the moved type through the app's one re-export.
struct SelectionGrammarPublicInterfaceTests {
    @Test func aConsumerBuildsModifiersAndResultsAndRunsEveryEntryPoint() {
        let mods: SelectionGrammar.Modifiers = [.shift, .command, .option]
        #expect(mods.rawValue == 7 && mods.togglesOneRow)
        let made = SelectionGrammar.Result(selection: ["a"], anchor: "a", cursor: "a")
        #expect(made == SelectionGrammar.select("a"))
        let ids = ["a", "b", "c"]
        let range = SelectionGrammar.click(id: "c", in: ids, selection: ["a"], anchor: "a", modifiers: .shift)
        #expect(range.selection == ["a", "b", "c"] && range.anchor == "a" && range.cursor == "c")
        #expect(SelectionGrammar.toggle(id: "a", in: ["a"]).selection.isEmpty)
        #expect(SelectionGrammar.extend(to: "b", in: ids, selection: ["a"], anchor: "a", extendingRange: true).selection == ["a", "b"])
        #expect(SelectionGrammar.selectAll(in: ids).cursor == "c")
        #expect(SelectionGrammar.clear().selection.isEmpty)
        #expect(SelectionGrammar.marquee(ids: ["b"], selection: ["a"], modifiers: .shift).selection == ["a", "b"])
        #expect(SelectionGrammar.resolvedAnchor(anchor: nil, selection: ["b"], ids: ids, fallingBackTo: "c") == "b")
        let rec = SelectionGrammar.reconcile(from: ["a"], to: ["a", "b"], anchor: "a", in: ids, modifiers: [])
        #expect(rec.selection == ["a", "b"])
    }
}
