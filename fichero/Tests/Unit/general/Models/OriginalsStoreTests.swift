@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

private final class OriginalsMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var replies: [String: String] = [:]
    nonisolated(unsafe) static var bodies: [String: [String: Any]] = [:]
    /// Every request's "METHOD path", in order.
    nonisolated(unsafe) static var requests: [String] = []
    override static func canInit(with request: URLRequest) -> Bool {
        let path = request.url?.path ?? ""
        return path.hasPrefix("/api/documents/") || path == "/api/actions/invoke"
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let key = "\(request.httpMethod ?? "GET") \(request.url?.path ?? "")"
        Self.requests.append(key)
        // The shared reader: a `hasBytesAvailable` loop could read an open stream as empty, so the body went missing.
        if request.httpBodyStream != nil || request.httpBody != nil {
            Self.bodies[key] = (try? JSONSerialization.jsonObject(with: request.bodyOrStream())) as? [String: Any]
        }
        let json = Self.replies[key] ?? "null"
        let response = HTTPURLResponse(
            url: request.url!, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

/// Locate Originals (#5672): Daniel moved his files to "~/Fichero Test Corpus/Colombia". The missing originals are
/// said plainly, the folder chosen gets the engine's plan in words, and Relink is the audited, undoable action.
@MainActor
@Suite(.serialized)
struct OriginalsStoreTests {
    private static let missing = """
    {"pages": 92, "folders": ["/Volumes/Archive/Colombia/CACIQUES"], "ids": ["p1", "p2"], "linked_not_a_file": [],
     "sentence": "92 pages' originals are not where the project says."}
    """
    private static let noneMissing = """
    {"pages": 0, "folders": [], "ids": [], "linked_not_a_file": [], "sentence": "All originals were found."}
    """
    private static let plan = """
    {"new_root": "/Volumes/Archive/Colombia",
     "matched": [{"id": "p1", "name": "f. 1r.jpg", "from": "/old/f. 1r.jpg", "to": "/new/f. 1r.jpg", "by": "path"}],
     "not_found": [{"id": "p3", "name": "f. 3r.jpg", "from": "/old/f. 3r.jpg"}],
     "ambiguous": [{"id": "p2", "name": "f. 2r.jpg", "from": "/old/f. 2r.jpg", "why": "two files of that name and size",
                    "candidates": ["/new/a/f. 2r.jpg", "/new/b/f. 2r.jpg"]}],
     "folders": [{"id": "caciques", "name": "CACIQUES", "from": "/old"}],
     "sentence": "1 matched, 1 not found, 1 ambiguous."}
    """

    private func store() -> OriginalsStore {
        OriginalsMockURLProtocol.bodies = [:]
        OriginalsMockURLProtocol.replies = [
            "GET /api/documents/missing-originals": Self.missing,
            "POST /api/documents/relink-originals/plan": Self.plan,
            "POST /api/actions/invoke": #"{"ok": true, "result": {}, "audit_id": "audit-1", "changed_domains": ["document"]}"#
        ]
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [OriginalsMockURLProtocol.self]
        let client = FicheroClient(baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero",
                                   session: URLSession(configuration: configuration))
        let store = OriginalsStore(client: client)
        store.grant = { _ in }
        store.rememberRoot = { _ in }
        store.recallRoot = { nil }
        return store
    }

    @Test("the missing originals are read, and a page knows its own is missing")
    func missingIsSaid() async {
        let store = store()
        await store.loadMissing()
        #expect(store.missing?.pages == 92)
        #expect(store.isMissing("p1") && !store.isMissing("p9"))
    }

    @Test("importer.originals.one-is-it-there-test: an empty answer reads \"No missing originals\", never a decoding error (#8609)")
    func anEmptyAnswerSaysNoMissingOriginals() async {
        let store = store()
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = """
        {"pages": 0, "folders": [], "ids": [], "linked_not_a_file": [], "sentence": "No missing originals"}
        """
        await store.loadMissing()
        #expect(store.sheetSentence == "No missing originals")
        #expect(store.refusal == nil)
    }

    @Test("importer.originals.one-is-it-there-test: the sheet's sentence is the engine's, and with no answer it says nothing")
    func theSheetPrintsTheEnginesSentence() async {
        let store = store()
        #expect(store.sheetSentence == nil, "not read yet: nothing is claimed")
        await store.loadMissing()
        #expect(store.sheetSentence == "92 pages' originals are not where the project says.")
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = """
        {"pages": 0, "folders": [], "ids": [], "linked_not_a_file": [], "sentence": "All 214 originals were found."}
        """
        await store.loadMissing()
        #expect(store.sheetSentence == "All 214 originals were found.")
    }

    @Test("importer.originals.missing-check-is-bounded: the project's missing originals are asked once per open, not per folder")
    func askedOncePerOpen() async {
        OriginalsMockURLProtocol.requests = []
        let store = store()
        await store.loadMissingOnce()
        await store.loadMissingOnce()
        #expect(OriginalsMockURLProtocol.requests.filter { $0 == "GET /api/documents/missing-originals" }.count == 1)
        #expect(store.isMissing("p1") && !store.isMissing("p9"))
    }

    @Test("the folder chosen gets the engine's plan in words, and nothing is written")
    func planInWords() async throws {
        let store = store()
        await store.choose(URL(fileURLWithPath: "/Volumes/Archive/Colombia"))
        let plan = try #require(store.plan)
        #expect(OriginalsStore.lines(of: plan) == [
            "1 matched, 1 not found, 1 ambiguous.",
            "Relinked to the new place: 1.",
            "Not found there, left as they are: 1.",
            "More than one file matches, left for you: 1.",
            "Folders that move with them: 1."
        ])
        #expect(OriginalsMockURLProtocol.bodies["POST /api/documents/relink-originals/plan"]?["new_root"] as? String
                == "/Volumes/Archive/Colombia")
        #expect(OriginalsMockURLProtocol.bodies["POST /api/actions/invoke"] == nil, "a plan writes nothing")
    }

    @Test("Relink is the audited, undoable document.relink_originals action, and the missing are read again")
    func relinkIsTheAction() async throws {
        let store = store()
        await store.choose(URL(fileURLWithPath: "/Volumes/Archive/Colombia"))
        let actions = ActionsService(client: store.client)
        #expect(await store.relink(actionsService: actions, steps: nil))
        let body = try #require(OriginalsMockURLProtocol.bodies["POST /api/actions/invoke"])
        #expect(body["name"] as? String == "document.relink_originals")
        #expect((body["params"] as? [String: Any])?["new_root"] as? String == "/Volumes/Archive/Colombia")
        #expect(store.plan == nil, "the plan is spent")
        #expect(store.missing != nil, "read again after the relink")
    }

    @Test("transfer.machine.originals-relinked-from-one-grant: a relink is said in one sentence and its folder is kept")
    func relinkSummaryAndRememberedFolder() async {
        let store = store()
        var kept: URL?
        store.rememberRoot = { kept = $0 }
        let folder = URL(fileURLWithPath: "/Volumes/Archive/Colombia")
        await store.choose(folder)
        #expect(await store.relink(actionsService: ActionsService(client: store.client), steps: nil))
        #expect(store.summarySentence == "Relinked 1. Still missing: 2.")
        #expect(kept == folder)
        #expect(OriginalsStore.summary(relinked: 214, of: 216) == "Relinked 214. Still missing: 2.")
        #expect(OriginalsStore.summary(relinked: 3, of: 3) == "Relinked 3.")
    }

    @Test("#6733: a refused folder grant says so, and the engine is never asked for a plan")
    func refusedGrantIsNamed() async {
        struct Refused: LocalizedError { var errorDescription: String? { "403 outside every allowed root" } }
        let store = store()
        store.grant = { _ in throw Refused() }
        await store.choose(URL(fileURLWithPath: "/Volumes/Historical Archives/Fichero"))
        #expect(store.plan == nil)
        #expect(store.refusal?.contains("could not get access to Fichero") == true)
        #expect(store.refusal?.contains("403 outside every allowed root") == true)
        #expect(OriginalsMockURLProtocol.bodies["POST /api/documents/relink-originals/plan"] == nil)
    }

    @Test("transfer.machine.originals-relinked-from-one-grant: a moved original asks for the project's once a run")
    func asksOnce() {
        let store = store()
        #expect(store.askOnce())
        #expect(store.isChoosing)
        store.isChoosing = false
        #expect(!store.askOnce(), "the next missing page does not ask again")
        #expect(!store.isChoosing)
        #expect(store.askOnce(force: true), "a person's own Retry still asks")
    }

    @Test("importer.originals.missing-asks-in-an-alert: missing originals are offered once per open, in an alert")
    func offersOncePerOpen() async {
        let store = store()
        #expect(!store.offerOnce(), "nothing read yet, nothing to offer")
        await store.loadMissing()
        #expect(store.offerOnce())
        #expect(store.isOffering && !store.isChoosing)
        store.declineOffer()
        #expect(!store.isOffering)
        #expect(!store.offerOnce(), "Not Now is not asked again this open")
        store.begin()
        #expect(store.isChoosing, "File > Locate Originals… still opens the sheet")
    }

    @Test("importer.originals.missing-asks-in-an-alert: Locate… in the alert opens the sheet")
    func locateFromTheAlert() async {
        let store = store()
        await store.loadMissing()
        store.offerOnce()
        store.locateFromOffer()
        #expect(!store.isOffering && store.isChoosing)
    }

    @Test("importer.originals.missing-check-is-bounded: a folder's answer leaves each page's own answer the project's")
    func aFoldersReadLeavesThePagesAnswer() async {
        let store = store()
        await store.loadMissing()
        // Locate Originals opened on a folder with nothing missing: its answer is the sheet's, not the cells'.
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = Self.noneMissing
        await store.loadMissing(folderId: "caciques")
        #expect(store.missing?.pages == 0)
        #expect(store.isMissing("p1") && store.isMissing("p2") && !store.isMissing("p9"))
    }

    @Test("importer.originals.missing-check-is-bounded: a folder's relink reads the project's answer again")
    func aFoldersRelinkReadsTheProjectAgain() async throws {
        let store = store()
        let actions = ActionsService(client: store.client)
        await store.loadMissing()
        await store.choose(URL(fileURLWithPath: "/Volumes/Archive/Colombia"), folderId: "caciques")
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = Self.noneMissing
        #expect(await store.relink(actionsService: actions, steps: nil))
        #expect(store.projectMissing?.pages == 0, "the count below the rows is the project's after the relink")
        #expect(!store.isMissing("p1"))
    }

    @Test("importer.originals.missing-asks-in-an-alert: a folder's read landing before the offer does not decide it")
    func folderReadDoesNotDecideTheOffer() async {
        let store = store()
        await store.loadMissing()
        // The shown folder has nothing missing, and its answer arrives after the project's.
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = Self.noneMissing
        await store.loadMissing(folderId: "caciques")
        #expect(store.missing?.pages == 0)
        #expect(store.offerOnce(), "the project still has missing originals")
        #expect(store.projectMissing?.pages == 92, "the alert's sentence is the project's, not the folder's")
    }

    @Test("transfer.machine.originals-relinked-from-one-grant: a folder's read does not stop the relink at launch")
    func folderReadDoesNotStopTheLaunchRelink() async {
        let store = store()
        store.recallRoot = { URL(fileURLWithPath: "/Volumes/Archive/Colombia") }
        await store.loadMissing()
        OriginalsMockURLProtocol.replies["GET /api/documents/missing-originals"] = Self.noneMissing
        await store.loadMissing(folderId: "caciques")
        #expect(await store.relinkFromRememberedRoot(actionsService: ActionsService(client: store.client), steps: nil))
    }

    @Test("transfer.machine.originals-relinked-from-one-grant: the next launch relinks from the kept folder, no panel")
    func launchRelinksWithNoSecondPrompt() async throws {
        let store = store()
        store.recallRoot = { URL(fileURLWithPath: "/Volumes/Archive/Colombia") }
        await store.loadMissing()
        let actions = ActionsService(client: store.client)
        #expect(await store.relinkFromRememberedRoot(actionsService: actions, steps: nil))
        #expect(!store.isChoosing, "no Locate Originals sheet")
        let body = try #require(OriginalsMockURLProtocol.bodies["POST /api/actions/invoke"])
        #expect(body["name"] as? String == "document.relink_originals")
        #expect((body["params"] as? [String: Any])?["new_root"] as? String == "/Volumes/Archive/Colombia")
        #expect(!(await store.relinkFromRememberedRoot(actionsService: actions, steps: nil)), "once a run")
    }

    @Test("transfer.machine.originals-relinked-from-one-grant: with no kept folder, nothing is relinked at launch")
    func launchWithNothingKept() async {
        let store = store()
        store.recallRoot = { nil }
        await store.loadMissing()
        let actions = ActionsService(client: store.client)
        #expect(!(await store.relinkFromRememberedRoot(actionsService: actions, steps: nil)))
        #expect(OriginalsMockURLProtocol.bodies["POST /api/actions/invoke"] == nil)
    }

    @Test("importer.originals.missing-asks-in-an-alert: the count is still known after Not Now")
    func theCountOutlivesNotNow() async {
        let store = store()
        await store.loadMissing()
        #expect(store.offerOnce())
        store.declineOffer()
        #expect(store.missing?.pages == 92, "the count is still known after Not Now")
    }

    @Test("importer.originals.missing-asks-in-an-alert: the sheet being open offers nothing, and is not this open's offer")
    func theAlertWaitsForTheSheet() async {
        let store = store()
        await store.loadMissing()
        store.begin()
        #expect(!store.offerOnce(), "Locate Originals is already open")
        #expect(!store.isOffering)
        store.isChoosing = false
        #expect(store.offerOnce(), "an offer that did not show is not counted as this open's offer")
    }

    @Test("Relink waits for a plan with something matched")
    func relinkNeedsAMatch() async {
        let store = store()
        #expect(!(await store.relink(actionsService: ActionsService(client: store.client), steps: nil)))
    }
}
