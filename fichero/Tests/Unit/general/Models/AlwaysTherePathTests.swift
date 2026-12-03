@testable import Fichero
import Testing

/// The always-there project is never unregistered: it was never registered, and the engine logged a failed DELETE for it.
@MainActor
struct AlwaysTherePathTests {
    @Test("the global package is recognised by its own path and by its engine name; a project is not")
    func recognisesTheAlwaysTherePackage() {
        #expect(LibraryManager.isAlwaysTherePath("/a/state/global.fichero", globalPath: nil))
        #expect(LibraryManager.isAlwaysTherePath("/b/x.fichero", globalPath: "/b/x.fichero"))
        #expect(!LibraryManager.isAlwaysTherePath("/b/Marshall.fichero", globalPath: "/a/state/global.fichero"))
    }
}
