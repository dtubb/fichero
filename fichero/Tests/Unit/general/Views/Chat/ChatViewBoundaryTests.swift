@testable import Fichero
import SwiftUI
import XCTest

final class ChatViewBoundaryTests: XCTestCase {
    func testVisibleConversationsReturnsAllWhenFolderPathIsNil() {
        let conversations = [
            Conversation(id: "c1", folderPath: "/"),
            Conversation(id: "c2", folderPath: "/research/p1")
        ]

        XCTAssertEqual(
            ChatView.visibleConversations(conversations, folderPath: nil).map(\.id),
            ["c1", "c2"]
        )
    }

    func testVisibleConversationsFiltersToRequestedFolder() {
        let conversations = [
            Conversation(id: "root", folderPath: "/"),
            Conversation(id: "p1-a", folderPath: "/research/p1"),
            Conversation(id: "p1-b", folderPath: "/research/p1"),
            Conversation(id: "p2", folderPath: "/research/p2")
        ]

        XCTAssertEqual(
            ChatView.visibleConversations(conversations, folderPath: "/research/p1").map(\.id),
            ["p1-a", "p1-b"]
        )
    }

    func testChatViewNoLongerOwnsDuplicateConversationListState() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")

        XCTAssertFalse(source.contains("@State var conversations"))
        // The old toolbar's `conversations:` argument is gone (2026-08-23) —
        // switching rides the crumb's jump-bar menu over the SAME
        // service-owned list, in the chrome split file.
        let chrome = try Self.appSource("Views/Chat/ChatView+PaneChrome.swift")
        XCTAssertTrue(chrome.contains("visibleConversations.map"))
    }

    // MARK: - #4817: the dock's stale-conversation bridge

    /// The dock mount (`PaneSpec.swift`'s `chatSurface`) re-renders `ChatView`
    /// on every sidebar selection with no `.id(…)` — `currentConversation`/
    /// `backendConversationId` are `@State`, seeded only at first mount, so
    /// without this bridge a sidebar-driven switch left the PREVIOUS
    /// conversation showing. Source-scan: a live `@State`-mutation test is
    /// awkward for SwiftUI view state without a hosting harness this suite
    /// does not have (the same limitation `ChatView`'s existing tests above
    /// already accept — they are source-scans too).
    func testChatViewObservesConversationChangesAndBridgesToSwitchConversation() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        XCTAssertTrue(source.contains(".onChange(of: conversation?.id)"))
        // The pin guard — the SAME rule the title menu's own switch already
        // honors ("stay on THIS conversation" while pinned).
        XCTAssertTrue(source.contains("guard !isConversationPinned, let conversation else { return }"))
        XCTAssertTrue(source.contains("switchConversation(conversation)"))
    }

    /// A research-scoped chat passes `conversation: nil`, so the bridge
    /// above never fires for it — its re-scoping signal is `researchProject`
    /// changing, which needs a PARALLEL observer, not the identical one.
    func testChatViewObservesResearchProjectChangesAndResetsToAFreshConversation() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        XCTAssertTrue(source.contains(".onChange(of: researchProject?.id)"))
        XCTAssertTrue(source.contains("resetToFreshConversation()"))
    }

    /// `switchConversation` and `resetToFreshConversation` must reset the
    /// SAME composer state through one shared helper, or the two can drift
    /// on what "starting to look at something else" resets (#4817).
    func testSwitchConversationAndResetToFreshConversationShareOneResetHelper() throws {
        let source = try Self.appSource("Views/Chat/ChatView+Extensions.swift")
        XCTAssertEqual(
            source.components(separatedBy: "resetComposerState()").count - 1,
            3,  // 1 definition + 2 call sites
            "switchConversation and resetToFreshConversation must both call the shared helper"
        )
    }

    // MARK: - #4798: pins for what the chat surface already is

    /// `research.one-surface-named-research`: no user-visible string in the
    /// shipped views names a separate "Researcher" or "Assistant" persona.
    /// Provenance `case "researcher"` labels (a reviewer role on a claim) are
    /// not a persona of the chat and are skipped.
    func testNoViewNamesASeparateResearcherOrAssistantPersona() throws {
        let views = try AppSource.root().appendingPathComponent("Views")
        let persona = try NSRegularExpression(pattern: "\"[^\"\\n]*\\b(researcher|assistant)\\b[^\"\\n]*\"", options: .caseInsensitive)
        var offenders: [String] = []
        let files = FileManager.default.enumerator(at: views, includingPropertiesForKeys: nil)
        while let url = files?.nextObject() as? URL {
            guard url.pathExtension == "swift" else { continue }
            let text = try String(contentsOf: url, encoding: .utf8)
            for line in text.split(separator: "\n", omittingEmptySubsequences: false) {
                let line = String(line)
                let trimmed = line.trimmingCharacters(in: .whitespaces)
                if trimmed.hasPrefix("//") || trimmed.hasPrefix("case \"") { continue }
                let range = NSRange(line.startIndex..., in: line)
                if persona.firstMatch(in: line, range: range) != nil {
                    offenders.append("\(url.lastPathComponent): \(trimmed)")
                }
            }
        }
        XCTAssertEqual(offenders, [], "no separate persona in the shipped UI")
    }

    /// `research.one-surface-named-research`: the chat is one surface with two views.
    func testChatSurfaceIsOneSurfaceWithConversationAndScope() {
        XCTAssertEqual(ChatSurfaceTab.allCases.map(\.title), ["Conversation", "Scope"])
    }

    /// `research.knowledge-tab-not-browsable` and `research.compare-folds-into-chat`:
    /// the chat view mounts no Compare or Knowledge view; knowledge shows as one
    /// line of reference counts.
    func testChatViewMountsNoCompareAndKnowledgeIsACountLine() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        XCTAssertFalse(source.contains("ModelComparisonView"))
        XCTAssertFalse(source.contains("KnowledgeTab"))
        XCTAssertTrue(source.contains("ConversationKnowledgeSummary.summarize(currentConversation)"))
        XCTAssertTrue(source.contains("claim references"))
    }

    /// `research.browser-pane-trust-boundary`: the pane's one call into the
    /// library side is the audited `browserSave`; it holds no library or graph service.
    func testResearchBrowserPaneOnlyCrossingIsBrowserSave() throws {
        let source = try Self.appSource("Views/Chat/Research/ResearchBrowserPane.swift")
        XCTAssertEqual(source.components(separatedBy: "researchService.").count - 1, 1)
        XCTAssertTrue(source.contains("researchService.browserSave("))
        for forbidden in ["documentStore", "libraryService", "knowledgeService", "ClaimStore", "EntityStore", "DocumentService"] {
            XCTAssertFalse(source.contains(forbidden), forbidden)
        }
    }

    /// `research.chat-is-lightweight-end`: `researchProject` is optional with a nil
    /// default, and a `ChatView` builds without one.
    func testChatViewWorksStandaloneWithoutAResearchProject() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        XCTAssertTrue(source.contains("var researchProject: ResearchProject?"))
        XCTAssertTrue(source.contains("researchProject: ResearchProject? = nil,"))
        _ = ChatView(conversation: nil, selectedDocuments: .constant([]))
    }

    /// `research.plan-promotes-to-workspace`: the pane's "Keep in Research Folder…"
    /// button calls `saveAsWorkspace()`, which saves the backend conversation id
    /// through the workspace store and does nothing before the first response.
    func testSaveAsWorkspacePersistsTheBackendConversation() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        let body = try XCTUnwrap(source.components(separatedBy: "func saveAsWorkspace() {").last)
        let saveBody = String(body.prefix(400))
        XCTAssertTrue(saveBody.contains("guard let conversationId = backendConversationId else { return }"))
        XCTAssertTrue(saveBody.contains("workspaceStore.save("))
        XCTAssertTrue(saveBody.contains("conversationId: conversationId"))
        let chrome = try Self.appSource("Views/Chat/ChatView+PaneChrome.swift")
        XCTAssertTrue(chrome.contains("saveAsWorkspace()"))
        XCTAssertTrue(chrome.contains("Keep in Research Folder…"))
    }

    /// `research.sources-tab-is-chat-scope`: the Scope view mounts `ChatInspector`
    /// bound to the chat's selected documents, and the cited ledger under it.
    func testScopeViewMountsInspectorAndCitedLedger() throws {
        let source = try Self.appSource("Views/Chat/ChatView.swift")
        let scope = try XCTUnwrap(source.components(separatedBy: "private var scopeTabContent").last)
        let body = String(scope.prefix(1200))
        XCTAssertTrue(body.contains("ChatInspector("))
        XCTAssertTrue(body.contains("selectedDocuments: $selectedDocuments"))
        XCTAssertTrue(body.contains("SourceLedgerEntry.ledger(for: currentConversation)"))
        XCTAssertTrue(body.contains("SourcesLedgerView(entries: ledger)"))
    }

    private static func appSource(_ relativePath: String) throws -> String {
        let url = try AppSource.root().appendingPathComponent("\(relativePath)")
        return try String(contentsOf: url, encoding: .utf8)
    }
}
