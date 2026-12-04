@testable import Fichero
import Foundation
import Testing

@MainActor
struct KGFocusHistoryTests {

    @Test("Back and Forward walk the entities focused so far")
    func backAndForward() {
        let state = KGFocusState()
        state.focusEntity(entityId: "a")
        state.focusEntity(entityId: "b")
        state.focusEntity(entityId: "c")
        state.goBack()
        #expect(state.focusedEntityId == "b")
        state.goBack()
        #expect(state.focusedEntityId == "a")
        #expect(!state.canGoBack)
        state.goForward()
        #expect(state.focusedEntityId == "b")
        #expect(state.canGoForward)
    }

    @Test("a new focus after Back drops what was ahead")
    func newFocusDropsForward() {
        let state = KGFocusState()
        state.focusEntity(entityId: "a")
        state.focusEntity(entityId: "b")
        state.goBack()
        state.focusEntity(entityId: "c")
        #expect(!state.canGoForward)
        state.goBack()
        #expect(state.focusedEntityId == "a")
    }

    @Test("focusing the entity already shown adds no entry; Back at the start does nothing")
    func noDuplicates() {
        let state = KGFocusState()
        state.focusEntity(entityId: "a")
        state.focusEntity(entityId: "a", sourceDocumentId: "d")
        #expect(!state.canGoBack)
        state.goBack()
        #expect(state.focusedEntityId == "a")
    }
}
