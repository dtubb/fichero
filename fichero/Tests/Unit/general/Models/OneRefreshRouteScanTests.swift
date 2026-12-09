import Foundation
import Testing

/// observable.one-refresh-route (#7232): a change reaches a store by the engine's change stream and by no second
/// route. The two notification names and the observer that listened on them stay deleted.
struct OneRefreshRouteScanTests {
    private static let gone = ["SegmentEditRunner.didChange", "SourceDirection.didChange", "SegmentChangeObserver"]

    @Test("no app source names the two segment notifications or SegmentChangeObserver")
    func theSecondRouteStaysDeleted() throws {
        let root = try AppSource.root()
        let files = try #require(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var scanned = 0
        var found: [String] = []
        for case let url as URL in files where url.pathExtension == "swift" {
            scanned += 1
            let text = try String(contentsOf: url, encoding: .utf8)
            for name in Self.gone where text.range(of: name) != nil { found.append("\(url.lastPathComponent): \(name)") }
        }
        #expect(scanned > 100, "the scan read the app source")
        #expect(found.isEmpty, "a second refresh route came back: \(found)")
    }
}
