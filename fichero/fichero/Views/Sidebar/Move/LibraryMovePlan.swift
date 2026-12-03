import Foundation

/// What a drop of `draggedIds` onto a folder will move, and what it refuses and why. Pure, so the
/// whole-selection rule (a folder and a PDF together) and the refusals are testable without a drag.
/// Ids already in the folder are left out: a move that moves nothing writes nothing.
struct LibraryMovePlan: Equatable {
    var ids: [String] = []
    var skips = SidebarDropSkipSummary()
}

func libraryMovePlan(draggedIds: [String], intoFolderId: String, documents: [Document]) -> LibraryMovePlan {
    var plan = LibraryMovePlan()
    var seen = Set<String>()
    let parentById = Dictionary(documents.map { ($0.id, $0.parentId) }, uniquingKeysWith: { first, _ in first })
    for id in draggedIds where !id.isEmpty && seen.insert(id).inserted {
        if sidebarDropIsSelfTarget(draggedId: id, targetId: intoFolderId) {
            plan.skips.selfDrop += 1
        } else if !SidebarMovePolicy.isValidTarget(sourceId: id, targetId: intoFolderId, documents: documents) {
            plan.skips.circular += 1
        } else if let parent = parentById[id], parent == intoFolderId {
            continue
        } else {
            plan.ids.append(id)
        }
    }
    return plan
}
