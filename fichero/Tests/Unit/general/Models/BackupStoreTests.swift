@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

@MainActor
@Suite("BackupStore")
struct BackupStoreTests {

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
