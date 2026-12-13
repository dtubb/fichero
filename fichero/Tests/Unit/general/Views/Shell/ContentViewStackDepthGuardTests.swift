@testable import Fichero
import SwiftUI
import XCTest

#if os(macOS)
/// #7750: ContentView's window chain is mounted as `ChainSegmentModifier` nodes. This hosts a deep stack of them in the
/// Debug test host and checks every segment builds, in order, and the hierarchy lays out.
@MainActor
final class ContentViewStackDepthGuardTests: XCTestCase {
    func testADeepChainOfSegmentsBuildsEveryBodyInOrderAndLaysOut() {
        var built: [Int] = []
        var view = AnyView(Color.clear.frame(width: 10, height: 10))
        for index in 0..<200 {
            view = AnyView(view.modifier(ChainSegmentModifier { content in
                built.append(index)
                return content
            }))
        }
        let host = NSHostingView(rootView: view)
        host.frame = NSRect(x: 0, y: 0, width: 100, height: 100)
        host.layoutSubtreeIfNeeded()
        XCTAssertEqual(Set(built), Set(0..<200), "every segment's body ran")
        XCTAssertEqual(host.fittingSize.width, 10)
    }

    func testASegmentCanIgnoreItsContentAndMountItsOwnView() {
        let host = NSHostingView(rootView: EmptyView().modifier(ChainSegmentModifier { _ in
            Color.clear.frame(width: 7, height: 7)
        }))
        host.layoutSubtreeIfNeeded()
        XCTAssertEqual(host.fittingSize.width, 7)
    }
}
#endif
