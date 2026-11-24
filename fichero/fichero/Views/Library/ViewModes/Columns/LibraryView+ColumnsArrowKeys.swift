import FicheroAPIClient
import SwiftUI

extension LibraryView {
    /// Land the columns cursor on one row of the newly-active column.
    ///
    /// ←/→ are DELIBERATELY not `SelectionGrammar.click`: they change which
    /// column is active, which changes the ordered list itself, so there is no
    /// list for a ⇧-range to span — a range across two columns has no meaning,
    /// the same reason `click` degrades to a single selection for an id it
    /// cannot find. What they must still do is move all three fields together,
    /// which is what this goes through `apply` for (#4436).
    private func selectColumnRow(_ id: String) {
        apply(SelectionGrammar.select(id))
        listScrollTarget = id
    }

    /// Columns-mode arrow handling: ↑/↓/Home/End run the SHARED cursor logic
    /// over the active column's ids; → descends into the selected folder,
    /// ← re-activates the parent column (path preserved, Finder semantics).
    func handleColumnsArrowKey(direction: ArrowDirection) -> KeyPress.Result {
        let path = columnsLivePath
        let depth = MillerColumnModel.clampActiveDepth(columnsActiveDepth, pathCount: path.count)
        switch direction {
        case .right:
            guard let primaryId = orderedPrimarySelectionId,
                  let doc = columnsActiveDocuments.first(where: { $0.id == primaryId }),
                  doc.isFolderLike else { return .handled }
            columnsPath = MillerColumnModel.descend(path: path, atDepth: depth, into: doc.id)
            columnsActiveDepth = depth + 1
            if let firstChild = columnsChildren[doc.id]?.first {
                selectColumnRow(firstChild.id)
            } else {
                // Children not fetched yet — the column opens empty and the
                // .task fills it; selection stays on the folder until then.
                // This branch used to write ONLY `selection`, leaving the
                // anchor and cursor pointing at the row you came from, so the
                // next ⇧-click extended from a different column (#4436).
                selectColumnRow(doc.id)
            }
            return .handled
        case .left:
            guard depth > 0 else { return .handled }
            columnsActiveDepth = depth - 1
            // The parent column's cursor is the path segment that opened us.
            selectColumnRow(path[depth - 1])
            return .handled
        default:
            return .ignored   // ↑/↓/page/home/end fall through to the shared handler
        }
    }
}
