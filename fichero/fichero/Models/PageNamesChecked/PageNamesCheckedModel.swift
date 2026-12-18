import Foundation
import Observation

/// The open page's state, read from the engine; the Page menu and the reader line both read it.
@MainActor
@Observable
final class PageNamesCheckedModel {
    private(set) var state: PageNamesChecked.State?
    private(set) var documentId: String?

    func load(_ documentId: String?, using service: DocumentService?) async {
        self.documentId = documentId
        guard let documentId, let service else { state = nil; return }
        let answer = await service.checkedState(documentId)
        if self.documentId == documentId { state = answer }
    }
}
