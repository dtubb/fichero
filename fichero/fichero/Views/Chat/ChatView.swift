import SwiftUI

/// The chat's two views, chosen in its pane menu's View As ▸ (`research.ux.chat-has-two-views`):
/// Conversation (the messages) and Scope (what the chat is grounded on: pinned, cited, and
/// the one-line count of knowledge references).
enum ChatSurfaceTab: String, CaseIterable, Identifiable, SurfaceTab {
    case conversation
    case scope

    var id: String { rawValue }
    var title: String {
        switch self {
        case .conversation: return "Conversation"
        case .scope: return "Scope"
        }
    }
    var icon: String {
        switch self {
        case .conversation: return "bubble.left.and.bubble.right"
        case .scope: return "doc.on.doc"
        }
    }
    var help: String {
        switch self {
        case .conversation: return "Conversation — the chat messages"
        case .scope: return "Scope — what this chat is grounded on: pinned documents, the sources it cited"
        }
    }
}

/// RAG-style chat view for conversing with documents
struct ChatView: View {
    let conversation: Conversation?
    @Binding var selectedDocuments: Set<String>
    var onConversationUpdated: (() -> Void)?
    /// Host-supplied attach targets for the composer paperclip (#2449 step 2).
    /// Defaults to empty, so a host without library context still gets the sheet.
    var attachContext: ChatAttachContext = .empty
    /// Optional conversation folder filter for hosts that scope chat threads
    /// to one workspace instead of the whole library.
    var conversationFolderPath: String?
    /// The research-kind workspace this chat belongs to, when it has one. A change of its id starts a fresh conversation. Defaults
    /// nil so a plain chat host stays a plain chat.
    var researchProject: ResearchProject?

    @State var currentConversation: Conversation
    // Tracks the backend-confirmed conversation ID. Nil until the first
    // successful response — the backend creates the conversation on first POST
    // and returns its ID. We must NOT send a client-generated UUID as
    // conversation_id or the backend returns 404.
    @State var backendConversationId: String?
    @State var inputText: String = ""
    @State var isLoading: Bool = false
    @State var errorMessage: String?
    @State var isDropTargeted: Bool = false
    /// Document-scope sheet, presented from the composer pin menu's "Pin
    /// documents…" item (#3015 / #2449 hybrid step 3).
    @State var showAttachSheet: Bool = false

    /// The text default's model, named in the bottom bar; the engine picks the model itself.
    @State var defaultModelName: String = ""
    @Environment(AppState.self) var appState: AppState?
    @Environment(\.scenePhase) var scenePhase

    @Environment(ChatService.self) var chatService
    @Environment(ConversationService.self) var conversationService
    /// Saved-workspace store (#3533) — a chat is ephemeral until saved on-demand.
    @Environment(WorkspaceStore.self) var workspaceStore

    /// Pin = stay on THIS conversation (Daniel, 2026-08-23): switching and
    /// new-chat are refused while pinned.
    @State var isConversationPinned = false
    /// Hides the chat pane — the host's seam; nil hides the X.
    var onClosePane: (() -> Void)?

    /// Per-window chat tab (#3532), like the document inspector's @SceneStorage.
    @SceneStorage("chat.surfaceTab") private var chatTabRaw = ChatSurfaceTab.conversation.rawValue
    private var chatTab: ChatSurfaceTab { ChatSurfaceTab(rawValue: chatTabRaw) ?? .conversation }
    var chatTabBinding: Binding<ChatSurfaceTab> {
        Binding(get: { chatTab }, set: { chatTabRaw = $0.rawValue })
    }

    init(
        conversation: Conversation?,
        selectedDocuments: Binding<Set<String>>,
        attachContext: ChatAttachContext = .empty,
        conversationFolderPath: String? = nil,
        researchProject: ResearchProject? = nil,
        onConversationUpdated: (() -> Void)? = nil,
        onClosePane: (() -> Void)? = nil
    ) {
        self.conversation = conversation
        self._selectedDocuments = selectedDocuments
        self.attachContext = attachContext
        self.conversationFolderPath = conversationFolderPath
        self.researchProject = researchProject
        self.onConversationUpdated = onConversationUpdated
        self.onClosePane = onClosePane
        self._currentConversation = State(initialValue: conversation ?? Conversation())
    }

    var body: some View {
        VStack(spacing: 0) {
            // View-specific toolbar at top (conversation switcher / provider).
            // The old top toolbar row is GONE (Daniel, 2026-08-23): the head
            // is first. New-chat + model live in the bottom mini toolbar;
            // conversation switching is the crumb's jump-bar menu.
            // The tab bar is GONE (Daniel, 2026-08-23): the chat's surfaces
            // are lenses in the shared PaneHead, floating over the content —
            // the same grammar as the reader and the library.
            Group {
                switch chatTab {
                case .conversation: conversationTabContent
                case .scope: scopeTabContent
                }
            }
            .safeAreaInset(edge: .top, spacing: 0) { chatPaneHead }

            // No hairline above the bottom bar (CD 2026-09-16): the bar's own Liquid Glass defines
            // its edge, matching the clean Preview pane — one consistent, line-free head/bar look.
            chatBottomBar
        }
        .sheet(isPresented: $showAttachSheet) {
            chatAttachSheet
        }
        .onDrop(of: [.ficheroDragItem, .text, .plainText], isTargeted: $isDropTargeted) { providers in
            handleDrop(providers: providers)
        }
        .overlay {
            if isDropTargeted {
                ChatDropOverlay()
            }
        }
        .task {
            // Load full conversation if we have an ID but no messages
            if let conv = conversation, conv.messages.isEmpty {
                await loadConversation(conv.id)
            }
            // The recent-conversation list for the title menu (#2449)
            await loadConversations()
        }
        // #4817: the dock mount (`PaneSpec.swift`'s `chatSurface`) is ONE
        // long-lived `ChatView` re-rendered with a new `conversation` param
        // on every sidebar selection, never remounted (no `.id(…)`) —
        // `currentConversation`/`backendConversationId` are `@State`, seeded
        // ONLY at first mount, so without this bridge a sidebar-driven
        // switch left the PREVIOUS conversation's content showing (and
        // sending into). Reuses the EXISTING `switchConversation` — the
        // same reset/reload the title menu's own switch already does — and
        // the SAME pin guard that switch honors (`isConversationPinned`:
        // "stay on THIS conversation", the same UX rule either switch path
        // must respect).
        .onChange(of: conversation?.id) { _, _ in
            guard !isConversationPinned, let conversation else { return }
            switchConversation(conversation)
        }
        // #4705 "5b" seam (planned, not yet wired by a caller — `researchProject`
        // has no setter that changes it today) / #4817: a research-scoped chat
        // always passes `conversation: nil`, so the bridge above never fires
        // for it — its re-scoping signal is `researchProject` changing, and
        // there is no EXISTING `Conversation` to switch to, only a fresh
        // scope. Same pin guard.
        .onChange(of: researchProject?.id) { _, _ in
            guard !isConversationPinned else { return }
            resetToFreshConversation()
        }
    }

    var visibleConversations: [Conversation] {
        Self.visibleConversations(
            conversationService.conversations,
            folderPath: conversationFolderPath
        )
    }

    /// Conversation tab — the messages plus the composer (#3532).
    private var conversationTabContent: some View {
        VStack(spacing: 0) {
            ChatMessagesList(
                conversation: currentConversation,
                isLoading: isLoading,
                errorMessage: errorMessage,
                inputText: $inputText
            )
            Divider()
            ChatInputView(
                inputText: $inputText,
                isLoading: isLoading,
                onSend: sendMessage
            ) {
                composerAttachMenu
            }
        }
    }

    /// Scope view — the scoped-documents surface, reusing the existing
    /// `ChatInspector` inline (previously only shown in the attach sheet), bound
    /// to the same `selectedDocuments` so scope stays in one place (#3532).
    private var scopeTabContent: some View {
        VStack(spacing: 0) {
            // Pinned scope — what the user gave the chat (editable).
            ChatInspector(
                selectedDocuments: $selectedDocuments,
                suggestedDocumentIDs: [],
                onAddSuggestedDocuments: nil
            )
            // Cited ledger — what the conversation actually used (read-only).
            let ledger = SourceLedgerEntry.ledger(for: currentConversation)
            if !ledger.isEmpty {
                Divider()
                ScrollView {
                    SourcesLedgerView(entries: ledger)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(maxHeight: 180)
            }
            // The knowledge counts, one quiet line until the engine returns identities.
            let knowledge = ConversationKnowledgeSummary.summarize(currentConversation)
            if !knowledge.isEmpty {
                Text("Drew on \(knowledge.entityReferences) entity and \(knowledge.claimReferences) claim references")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .padding(.vertical, 6)
            }
        }
    }

    /// Shared bottom mini-toolbar (#3532) — a per-tab status line plus the
    /// on-demand "Keep in Research Folder…" action (#3533): a chat is ephemeral until
    /// the user saves it as a persistent workspace node (#3547 backend).

    /// Persist the current conversation as a workspace via the store (#3533).
    func saveAsWorkspace() {
        guard let conversationId = backendConversationId else { return }
        let title = currentConversation.title
        Task {
            await workspaceStore.save(
                conversationId: conversationId,
                title: title.isEmpty ? nil : title
            )
        }
    }

    /// Composer pin menu (#2449 hybrid step 3): the chat is already grounded on
    /// the current view implicitly, so this menu PINS a scope that persists as you
    /// navigate away — the open document, the current library view, or documents
    /// found via search. Every target routes through the same `attachScopedDocuments`
    /// path as drag-drop. Always present, so every width can pin context.
    @ViewBuilder
    private var composerAttachMenu: some View {
        Menu {
            if let docId = attachContext.openDocumentId {
                Button {
                    attachScopedDocuments([docId])
                } label: {
                    Label(
                        attachContext.openDocumentName.map { "Pin document — \($0)" } ?? "Pin this document",
                        systemImage: "doc"
                    )
                }
            }
            if attachContext.hasCurrentView {
                Button {
                    attachScopedDocuments(attachContext.currentViewDocumentIds)
                } label: {
                    Label(attachContext.currentViewLabel.map { "Pin — \($0)" } ?? "Pin current view", systemImage: "folder")
                }
            }
            if attachContext.hasHostTargets {
                Divider()
            }
            Button {
                showAttachSheet = true
            } label: {
                Label("Pin documents…", systemImage: "plus.magnifyingglass")
            }
        } label: {
            Image(systemName: "pin")
                .font(.title3)
                .foregroundColor(.secondary)
        }
        .menuIndicator(.hidden)
        .help("Pin documents to keep them in this chat as you navigate")
        .accessibilityLabel("Pin documents")
    }

    /// The document-scope surface, presented as a sheet on compact width so a
    /// phone can add documents without the side inspector or drag-drop. Reuses
    /// the existing `ChatInspector` (search + add) bound to the same
    /// `selectedDocuments`, so adds route through the same scope — no parallel
    /// picker (#3015). Suggestions need library context ChatView lacks, so the
    /// sheet is search-driven (empty suggestions).
    @ViewBuilder
    private var chatAttachSheet: some View {
        NavigationStack {
            ChatInspector(
                selectedDocuments: $selectedDocuments,
                suggestedDocumentIDs: [],
                onAddSuggestedDocuments: nil
            )
            .navigationTitle("Pin Documents")
            #if !os(macOS)
            .navigationBarTitleDisplayMode(.inline)
            #endif
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { showAttachSheet = false }
                }
            }
        }
    }
}

// MARK: - Preview

#Preview {
    ChatView(
        conversation: nil,
        selectedDocuments: .constant([])
    )
    .frame(width: 600, height: 500)
}
