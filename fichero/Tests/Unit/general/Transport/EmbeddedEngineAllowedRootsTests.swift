@testable import Fichero
import Foundation
import Testing

/// #8322 (`harness.test-app-allowed-roots`): the test app is launched with the engine's own
/// `FICHERO_LIBRARY_ALLOWED_ROOTS`, and the embedded engine must receive it, so the engine's one
/// path rule refuses any library outside those roots. Every other inherited FICHERO_* stays stripped.
@Suite("Embedded engine allowed roots")
struct EmbeddedEngineAllowedRootsTests {
    @Test("the allowed roots reach the embedded engine and nothing else FICHERO_ does")
    func allowedRootsPassThrough() {
        let inherited = [
            "FICHERO_LIBRARY_ALLOWED_ROOTS": "/Volumes/FicheroDev/test-libs",
            "FICHERO_DISABLE_AUTH": "1",
            "PATH": "/bin"
        ]
        #expect(EmbeddedBackendService.allowedRootsPassThrough(inheriting: inherited)
            == ["FICHERO_LIBRARY_ALLOWED_ROOTS": "/Volumes/FicheroDev/test-libs"])
    }

    @Test("an empty allowed-roots value is not passed on")
    func emptyIsDropped() {
        #expect(EmbeddedBackendService.allowedRootsPassThrough(inheriting: ["FICHERO_LIBRARY_ALLOWED_ROOTS": ""]).isEmpty)
    }
}
