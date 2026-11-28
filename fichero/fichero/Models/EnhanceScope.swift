import Foundation

/// Where the Edit pane's Enhance runs (#6436, `prep.enhance-lives-in-the-edit-pane-and-runs-on-the-selection`,
/// `prep.enhance-default-scope-is-this-image`): the page in view by default; the selected pages or the folder one menu choice
/// away. The page in view and the selection go through the one `image.enhance` action, several pages registered as one ⌘Z
/// step; the folder is the Clean up sheet's `batch-apply`, three pages previewed before anything is written.
enum EnhanceScope: Hashable {
    case thisImage
    case selection
    case folder

    /// The menu's choices: the selection only when more than one page is selected, the folder only for a page in one.
    static func offered(selectionCount: Int, inFolder: Bool) -> [EnhanceScope] {
        [.thisImage] + (selectionCount > 1 ? [.selection] : []) + (inFolder ? [.folder] : [])
    }

    /// The scope Enhance runs on: the one chosen this session while the menu still offers it, else the page in view.
    static func effective(chosen: EnhanceScope?, selectionCount: Int, inFolder: Bool) -> EnhanceScope {
        guard let chosen, offered(selectionCount: selectionCount, inFolder: inFolder).contains(chosen) else { return .thisImage }
        return chosen
    }

    /// The button's words: the scope it will run on.
    func buttonTitle(selectionCount: Int) -> String {
        switch self {
        case .thisImage: "Enhance This Image"
        case .selection: "Enhance \(selectionCount) Pages"
        case .folder: "Enhance the Folder…"
        }
    }

    func menuTitle(selectionCount: Int, folderCount: Int) -> String {
        switch self {
        case .thisImage: "This Image"
        case .selection: "Selection (\(selectionCount) Pages)"
        case .folder: "This Folder (\(folderCount) Pages)…"
        }
    }

    /// Enhance several pages: one `image.enhance` per page through `invoke` (which answers the audit row it wrote), the rows
    /// registered as ONE step named by how many it holds. A failure stops the run; what was written is still one step.
    @MainActor
    static func enhance(
        pages: [String], service: (any UndoSetEngine)?, steps: WindowSteps?,
        afterChange: @escaping @MainActor () async -> Void = {},
        invoke: @MainActor (ImageEnhanceRequest) async throws -> String
    ) async throws {
        do {
            try await UndoableChange.batch(
                pages, named: { UndoableChange.named("Enhance", count: $0, one: "Page", many: "Pages") },
                service: service, steps: steps, afterEach: afterChange,
                change: { page in [try await invoke(ImageEnhanceRequest(documentId: page))] })
        } catch {
            await afterChange()
            throw error
        }
        await afterChange()
    }
}
