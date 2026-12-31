@testable import Fichero
import Foundation
import Testing

/// `sharing.share.says-why-no-link` (#9434): an engine on a local socket with no TCP+TLS listener is named at once,
/// with the setting, never `Preparing link…`.
struct ShareLibrarySheetUnavailableTests {
    private func state(networkListener: Bool?) -> SharingStateRecord {
        SharingStateRecord(tailnetURL: nil, tailnetServeCommand: nil, auditId: nil, networkListener: networkListener)
    }

    @Test func aSocketOnlyEngineGivesTheReasonAndTheSetting() throws {
        let reason = try #require(ShareLibrarySheet.noNetworkListenerReason(state(networkListener: false), hostingEnabled: true))
        #expect(reason.headline == "This engine was started without network sharing")
        #expect(reason.detail.contains("FICHERO_TCP_TLS_ALSO=1"))
    }

    @Test func anEngineWithAListenerOrAnOlderEngineGivesNoReason() {
        #expect(ShareLibrarySheet.noNetworkListenerReason(state(networkListener: true), hostingEnabled: true) == nil)
        #expect(ShareLibrarySheet.noNetworkListenerReason(state(networkListener: nil), hostingEnabled: true) == nil)
        #expect(ShareLibrarySheet.noNetworkListenerReason(nil, hostingEnabled: true) == nil)
    }

    @Test func withSharingOffTheAppsOwnSocketOnlyEngineGivesNoReason() {
        #expect(ShareLibrarySheet.noNetworkListenerReason(state(networkListener: false), hostingEnabled: false) == nil)
    }
}
