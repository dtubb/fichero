@testable import Fichero
import Foundation
import Testing

/// `engine.launch.sidebar-built-once-and-no-focus-churn` (#7249): the observers that rebuild a library's sidebar
/// group are armed through `armSidebarGroupObservers`; a workflow change must call none of them.
@MainActor
@Suite(.serialized)
struct SidebarBuiltOnceTests {
    private final class Rebuilds {
        var reasons: [String] = []
    }

    private func library() -> LibraryManager.LibraryReference {
        LibraryManager.LibraryReference(
            url: URL(fileURLWithPath: "/tmp/SidebarBuiltOnceTests.fichero"), document: FicheroDocument(),
            displayName: "Letters", session: URLSession(configuration: .ephemeral))
    }

    private func settle() async {
        for _ in 0..<50 { await Task.yield() }
    }

    @Test("a workflow change rebuilds no group; a conversation change still rebuilds it once")
    func aWorkflowChangeRebuildsNothing() async {
        let library = library()
        let chains = ObserverChains()
        let rebuilds = Rebuilds()
        armSidebarGroupObservers(
            for: library, chains: chains, treeSignature: { 0 },
            rebuild: { _, reason in rebuilds.reasons.append(reason) })

        library.workflowStore.workflows = [WorkflowSidebarItem(id: "wf-1", name: "Transcribe")]
        await settle()
        #expect(rebuilds.reasons.isEmpty, "a workflow change rebuilt the group: \(rebuilds.reasons)")

        library.conversationService.conversations = [Conversation(id: "c-1", title: "Chat")]
        await settle()
        #expect(rebuilds.reasons == ["conversations"], "the armed chains must still answer a real change")
    }
}
