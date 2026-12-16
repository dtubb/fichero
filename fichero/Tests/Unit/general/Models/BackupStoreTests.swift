@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Answers the one restore route, so no other suite's requests race it.
private final class RestoreMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var status = 200
    override static func canInit(with request: URLRequest) -> Bool {
        (request.url?.path ?? "").hasPrefix("/api/storage/snapshots/")
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let json = """
        {"snapshot_id": "s1", "library_path": "/tmp/Restored.fichero", "duckdb_restored_path": null,
         "lance_restored_path": null, "before_restore_snapshot_id": "b1", "note": "Restored."}
        """
        let response = HTTPURLResponse(
            url: request.url!, statusCode: Self.status, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

@MainActor
private final class RestoreFakeEngine: UndoSetEngine {
    let projectPath: String?
    init(_ path: String) { projectPath = path }
    func undoSet(auditIds: [String]) async throws -> [String] { [] }
}

@MainActor
@Suite("BackupStore", .serialized)
struct BackupStoreTests {

    private func restoringStore(status: Int) -> BackupStore {
        RestoreMockURLProtocol.status = status
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RestoreMockURLProtocol.self]
        return BackupStore(client: FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/Restored.fichero",
            session: URLSession(configuration: configuration)
        ))
    }

    @Test("undo.steps-end: a restore ends the windows' steps for that project, and only that project's")
    func aRestoreEndsThatProjectsSteps() async {
        // WHY: after a restore the audit rows a step names are the snapshot's, not the ones the step
        // wrote; ⌘Z would be refused or take back something else.
        let steps = WindowSteps()
        steps.register(["other"], named: "Move", engine: RestoreFakeEngine("/tmp/Other.fichero"))
        steps.register(["mine"], named: "Rename", engine: RestoreFakeEngine("/tmp/Restored.fichero"))

        let restored = await restoringStore(status: 200).restore("s1")

        #expect(restored)
        #expect(steps.undoName == "Move", "the restored project's step is gone, the other project's is next")
    }

    @Test("undo.steps-end: a refused restore leaves the steps where they were")
    func aRefusedRestoreKeepsTheSteps() async {
        let steps = WindowSteps()
        steps.register(["mine"], named: "Rename", engine: RestoreFakeEngine("/tmp/Restored.fichero"))

        let restored = await restoringStore(status: 500).restore("s1")

        #expect(!restored)
        #expect(steps.undoName == "Rename")
    }

    @Test("create refuses to issue a snapshot request when no library is open")
    func createRequiresLibraryPath() async {
        let store = BackupStore(client: FicheroClient(libraryPath: nil))

        let created = await store.create(reason: "before migration")

        #expect(!created)
        #expect(store.statusMessage == "No project open")
        #expect(!store.isCreating)
        #expect(store.snapshots.isEmpty)
    }

    @Test("a snapshot's reason says why it was taken")
    func originNamesTheReason() {
        #expect(BackupStore.origin(ofReason: "scheduled periodic snapshot") == "Daily")
        #expect(BackupStore.origin(ofReason: "Before emptying the Trash") == "Before a destructive step")
        #expect(BackupStore.origin(ofReason: "Before deleting document subtree x") == "Before a destructive step")
        #expect(BackupStore.origin(ofReason: "Before cleanup of 3 orphan document(s)") == "Before a destructive step")
        #expect(BackupStore.origin(ofReason: "before restoring") == "Before restoring")
        #expect(BackupStore.origin(ofReason: "") == "By hand")
        #expect(BackupStore.origin(ofReason: "before migration") == "By hand")
    }

    @Test("the next daily snapshot is due a day after the newest one")
    func nextDailyDue() {
        let newest = Date(timeIntervalSince1970: 1_000_000)
        #expect(BackupStore.nextDailyDue(newestSnapshot: newest) == newest.addingTimeInterval(86_400))
        #expect(BackupStore.nextDailyDue(newestSnapshot: nil) == nil)
    }
}
