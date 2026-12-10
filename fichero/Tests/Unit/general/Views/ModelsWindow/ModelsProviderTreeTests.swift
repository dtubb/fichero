@testable import Fichero
import Testing

/// `models.window.list-is-a-tree`: the list groups its models under their provider, with totals on the provider's row, every
/// group starting open and each sidebar item remembering what was closed.
struct ModelsProviderTreeTests {
    private let apple = ActivityModelEntry(id: "a", name: "Foundation Models", place: .thisMac, provider: "Apple Intelligence")
    private let small = ActivityModelEntry(id: "s", name: "small", place: .thisMac, provider: "MLX", memoryBytes: 1_000_000_000,
                                           sizeBytes: 2_000_000_000)
    private let big = ActivityModelEntry(id: "b", name: "big", place: .thisMac, provider: "MLX", memoryBytes: 3_000_000_000,
                                         sizeBytes: 6_000_000_000)
    private let blla = ActivityModelEntry(id: "k", name: "blla", place: .thisMac, provider: "Kraken", sizeBytes: 1_000_000)

    @Test("one group per provider in the order they first appear, its models nested under it")
    func groups() {
        let groups = ModelsProviderTree.groups([apple, small, blla, big])
        #expect(groups.map(\.provider) == ["Apple Intelligence", "MLX", "Kraken"])
        #expect(groups[1].models.map(\.name) == ["small", "big"])
        #expect(ModelsProviderTree.groups([]).isEmpty)
    }

    @Test("a group's row shows the totals the engine measured, and a dash where it measured none")
    func totals() {
        let groups = ModelsProviderTree.groups([apple, small, big])
        #expect(groups[0].sizeWords == "—" && groups[0].memoryWords == "—")
        #expect(groups[1].sizeWords == ModelsProviderTree.Group(provider: "x", models: [
            ActivityModelEntry(id: "t", name: "t", place: .thisMac, provider: "x", sizeBytes: 8_000_000_000)]).sizeWords)
        #expect(groups[1].memoryWords != "—")
    }

    @Test("groups start open, and each sidebar item remembers its own closed groups")
    func expansion() {
        var memory = ModelsProviderTree.Expansion()
        #expect(memory.isOpen("MLX", in: .usableNow))
        memory.set("MLX", open: false, in: .usableNow)
        #expect(!memory.isOpen("MLX", in: .usableNow))
        #expect(memory.isOpen("MLX", in: .allModels), "another item keeps its own state")
        memory.set("MLX", open: true, in: .usableNow)
        #expect(memory.isOpen("MLX", in: .usableNow))
    }
}
