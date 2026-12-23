@testable import Fichero
import FicheroCore
import Testing

/// `models.card.editable` (#6588): what the person types becomes the engine's value for that field.
struct ModelsCardEditTests {
    @Test("a list field is the words between commas, a number field a number, a text field its text")
    func values() {
        #expect(ModelsCatalogStore.value("languages", typed: " es, pt ,") as? [String] == ["es", "pt"])
        #expect(ModelsCatalogStore.value("memory_gb", typed: "5.5") as? Double == 5.5)
        #expect(ModelsCatalogStore.value("memory_gb", typed: "lots") == nil)
        #expect(ModelsCatalogStore.value("note", typed: "Mine") as? String == "Mine")
    }

    @Test("the words an edit is read back as go to the engine as lists and numbers, so Undo's PUT is accepted")
    func undoSendsTheEnginesKinds() {
        let sent = ModelsCatalogStore.fields(["languages": "es, pt", "memory_gb": "5.0", "note": "Mine"])
        #expect(sent["languages"] as? [String] == ["es", "pt"])
        #expect(sent["memory_gb"] as? Double == 5.0)
        #expect(sent["note"] as? String == "Mine")
    }
}
