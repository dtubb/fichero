@testable import Fichero
import Foundation
import XCTest

/// #4295, #7119 — a row is busy exactly while the engine has work running on it or on something under it
/// (`DocumentStore.engineItemStates`, from `GET /api/activity/item-states`); nothing the client holds locally
/// (a document's own status, a stream-written override) makes a row busy or idle.
@MainActor
final class DocumentStoreBusyStateTests: XCTestCase {

    private func doc(
        _ id: String, parent: String? = nil,
        docType: DocType = .file, status: Status = .completed
    ) -> Document {
        Document(id: id, parentId: parent, docType: docType, name: id, status: status)
    }

    private func makeStore() -> DocumentStore {
        DocumentStore(apiClient: APIClient())
    }

    func testEngineRunningPageIsBusyWithNoContainerCopyAtAll() {
        let store = makeStore()
        store.applyEngineItemStates(["page-1": "running"])
        XCTAssertTrue(store.isDocumentBusy("page-1"))
    }

    func testLocalGuessesDoNotMakeARowBusy() {
        let store = makeStore()
        store.childrenCache["pdf-1"] = [doc("page-1", parent: "pdf-1", docType: .page, status: .processing)]
        store.currentDocuments = [doc("g", status: .processing)]
        store.workflowStatusOverrides["o"] = .processing
        XCTAssertFalse(store.isDocumentBusy("page-1"))
        XCTAssertFalse(store.isDocumentBusy("g"))
        XCTAssertFalse(store.isDocumentBusy("o"))
    }

    func testFailedIsNotBusyAndShowsTheRedMark() {
        let store = makeStore()
        store.applyEngineItemStates(["d1": "failed"])
        XCTAssertFalse(store.isDocumentBusy("d1"))
        XCTAssertEqual(store.workflowStatusOverrides["d1"], .failed)
    }

    func testRowStopsTheMomentTheEngineStopsReportingIt() {
        let store = makeStore()
        store.applyEngineItemStates(["a": "running"])
        XCTAssertTrue(store.isDocumentBusy("a"))
        store.applyEngineItemStates([:])
        XCTAssertFalse(store.isDocumentBusy("a"))
        XCTAssertNil(store.workflowStatusOverrides["a"])
    }

    func testFolderBusyWhenTheEngineSaysAChildRuns() {
        let store = makeStore()
        store.childrenCache["folder-1"] = [doc("f1-child", parent: "folder-1")]
        store.applyEngineItemStates(["f1-child": "running", "folder-1": "running"])
        XCTAssertTrue(store.folderHasBusyChild("folder-1"))
    }

    func testFolderNotBusyWhenChildrenIdle() {
        let store = makeStore()
        store.childrenCache["folder-1"] = [doc("f1-child", parent: "folder-1")]
        XCTAssertFalse(store.folderHasBusyChild("folder-1"))
        XCTAssertFalse(store.folderHasBusyChild("unknown-folder"))
    }
}
