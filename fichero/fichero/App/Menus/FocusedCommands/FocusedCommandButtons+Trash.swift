import SwiftUI

// Put Back and Empty Trash… (#2077, #5243, `safety.trash.put-back`, `safety.trash.empty-is-one-step`).
// Each verb is ONE component that the Edit menu and the Trash's folder view (its bar and context menu) all render, so it
// has one label and one action wherever it appears (`menus.context-matches-bar`).

/// What the key window's Trash offers its verbs: that project's Trash and the items selected in it.
/// Published by the folder view while it lists a Trash (`trashFolderChrome`).
struct TrashActionsTarget: Equatable {
    let store: TrashStore
    let selection: Set<String>
    /// The key window's steps, so Put Back is one ⌘Z step there (`nil` outside a window).
    var steps: WindowSteps?

    /// The selected items, in the order the Trash lists them.
    @MainActor var selectedIds: [String] { store.entries.map(\.id).filter(selection.contains) }

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.store === rhs.store && lhs.selection == rhs.selection
    }

    /// The documents the Library pane lists: the open Trash's when one is open, else the folder's.
    @MainActor static func browsed(trash: TrashStore?, folder: [Document]) -> [Document] {
        trash?.documents ?? folder
    }

    /// What a context menu on `rightClicked` acts on: the whole selection when the row is in it, else that row.
    static func target(rightClicked: String, selection: Set<String>, store: TrashStore, steps: WindowSteps?) -> Self {
        Self(store: store, selection: selection.contains(rightClicked) ? selection : [rightClicked], steps: steps)
    }
}

extension EnvironmentValues {
    /// The Trash the Library pane is listing, or nil for a folder. Non-nil makes the pane read-only: its context
    /// menu offers Put Back and Empty Trash… and nothing that writes, and nothing can be dropped on it.
    @Entry var libraryTrash: TrashStore?
}

extension FocusedValues {
    @Entry var trashActions: TrashActionsTarget?
}

/// Put Back: the selected items go back to their folders (or Sources), and the engine's sentence
/// about where they went shows above the Trash's list.
struct PutBackButton: View {
    let target: TrashActionsTarget?

    static func isEnabled(_ target: TrashActionsTarget?) -> Bool {
        guard let target else { return false }
        return !target.selectedIds.isEmpty && !target.store.isWorking
    }

    var body: some View {
        Button("Put Back") {
            guard let target else { return }
            let ids = target.selectedIds
            Task { await target.store.putBack(ids, steps: target.steps) }
        }
        .disabled(!Self.isEnabled(target))
    }
}

/// Empty Trash…: asks first, with the engine's question and its moved-items sentences
/// (`TrashStore.askToEmpty`); `trashFolderChrome` presents the question.
struct EmptyTrashButton: View {
    let store: TrashStore?

    static func isEnabled(_ store: TrashStore?) -> Bool {
        guard let store else { return false }
        return !store.isEmpty && !store.isWorking
    }

    var body: some View {
        Button("Empty Trash…") {
            guard let store else { return }
            Task { await store.askToEmpty() }
        }
        .disabled(!Self.isEnabled(store))
    }
}

/// The Edit menu's Put Back, for the key window's Trash.
struct FocusedPutBackButton: View {
    @FocusedValue(\.trashActions) private var target

    var body: some View {
        PutBackButton(target: target)
    }
}

/// The Edit menu's Empty Trash…, for the key window's Trash.
struct FocusedEmptyTrashButton: View {
    @FocusedValue(\.trashActions) private var target

    var body: some View {
        EmptyTrashButton(store: target?.store)
    }
}

extension View {
    /// What a Trash adds to the folder view (`safety.trash.opens-like-any-folder`): a bar with the engine's sentence,
    /// Put Back and Empty Trash…, the Empty Trash question, the Trash's load, and the Edit menu's target. The list
    /// itself is the folder view's.
    func trashFolderChrome(store: TrashStore, selection: Set<String>, steps: WindowSteps?) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                if let error = store.errorMessage {
                    Text(error).foregroundStyle(.red)
                } else if let notice = store.notice {
                    Text(notice).foregroundStyle(.secondary)
                }
                Spacer()
                PutBackButton(target: TrashActionsTarget(store: store, selection: selection, steps: steps))
                EmptyTrashButton(store: store)
            }
            .font(.callout)
            .padding(.horizontal)
            .padding(.vertical, 6)
            self
        }
        .environment(\.libraryTrash, store)
        .focusedSceneValue(\.trashActions, TrashActionsTarget(store: store, selection: selection, steps: steps))
        .task { await store.load() }
        .alert(
            store.emptyQuestion?.question ?? "",
            isPresented: Binding(
                get: { store.emptyQuestion != nil },
                set: { if !$0 { store.cancelEmpty() } }
            ),
            presenting: store.emptyQuestion
        ) { _ in
            Button("Delete Permanently", role: .destructive) {
                Task { await store.confirmEmpty() }
            }
            Button("Cancel", role: .cancel) { store.cancelEmpty() }
        } message: { question in
            Text(question.message)
        }
    }
}
