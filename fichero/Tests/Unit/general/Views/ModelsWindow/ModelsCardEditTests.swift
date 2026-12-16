@testable import Fichero
import Testing

/// `models.card.editable` (#6588): what the person types becomes the engine's value for that field.
struct ModelsCardEditTests {
    @Test("a list field is the words between commas, a number field a number, a text field its text")
    func values() {
        #expect(ModelsCardEditSection.value("languages", typed: " es, pt ,") as? [String] == ["es", "pt"])
        #expect(ModelsCardEditSection.value("memory_gb", typed: "5.5") as? Double == 5.5)
        #expect(ModelsCardEditSection.value("memory_gb", typed: "lots") == nil)
        #expect(ModelsCardEditSection.value("note", typed: "Mine") as? String == "Mine")
    }
}
