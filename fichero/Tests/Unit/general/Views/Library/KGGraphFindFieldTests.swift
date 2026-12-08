@testable import Fichero
import Testing

struct KGGraphFindFieldTests {
    private let names = [(id: "e1", name: "Hernán Cortés"), (id: "e2", name: "Pedro de Alvarado"), (id: "e3", name: "Cortés's Letters")]

    @Test("find ignores case and accents and lists prefix matches first")
    func caseAccentsPrefix() {
        #expect(KGGraphFindBar.matches("cortes", in: names).map(\.id) == ["e3", "e1"])
    }

    @Test("a blank query finds nothing")
    func blank() {
        #expect(KGGraphFindBar.matches("  ", in: names).isEmpty)
    }

    @Test("the limit caps the list")
    func limit() {
        #expect(KGGraphFindBar.matches("e", in: names, limit: 1).count == 1)
    }
}
