@testable import Fichero
import SwiftUI
import XCTest

/// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.expand-one-axis` (#6735). With an Expand tool
/// chosen, a press inside the selection and a short drag moves the edge by the drag amount, not to the pointer. What breaks
/// without this: the nearest edge jumps to the pointer on the first drag and crops every selected box.
#if os(macOS)
@MainActor
final class ExpandToolsPointerTests: XCTestCase {
    private let size = CGSize(width: 400, height: 300)
    private let line = OCRGeometryBox(text: "a", bbox: [0.2, 0.3, 0.4, 0.2], level: "line", confidence: nil)

    private final class Commits {
        var moves: [(Int, [Double])] = []
    }

    private func drag(tool: SegmentFlagTool, from start: (Double, Double), to end: (Double, Double)) async throws -> [Double] {
        let commits = Commits()
        let selection = RegionSelection()
        selection.select(0, artifactId: "art", documentId: "page", in: [line])
        let feed = PreviewPointerFeed()
        let layer = RegionInteractionLayer(
            boxes: [(index: 0, box: line)], allBoxes: [line], visible: CGRect(x: 0, y: 0, width: 1, height: 1),
            artifactId: "art", documentId: "page", marquees: nil, imagePixelSize: nil, isAddingRegion: false,
            drawsSelection: false, pointer: feed,
            onMoveCommit: { commits.moves.append(($0, $1)) }, onPromote: { _, _ in }, onOpenRegion: { _ in },
            selection: selection
        )
        let state = WindowState(libraryId: UUID())
        state.isEditingSegments = true
        state.chooseSegmentTool(tool)
        let window = NSWindow(contentRect: CGRect(origin: CGPoint(x: 100, y: 100), size: size),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        let host = NSHostingView(rootView: layer.environment(state).frame(width: size.width, height: size.height))
        window.contentView = host
        defer { window.contentView = nil }
        host.layoutSubtreeIfNeeded()
        try await Task.sleep(nanoseconds: 50_000_000)
        let events = [
            PreviewPointerEvent(phase: .pressed, point: CGPoint(x: start.0, y: start.1), shift: false, clickCount: 1),
            PreviewPointerEvent(phase: .dragged, point: CGPoint(x: end.0, y: end.1), shift: false, clickCount: 1),
            PreviewPointerEvent(phase: .released, point: CGPoint(x: end.0, y: end.1), shift: false, clickCount: 1)
        ]
        for event in events {
            feed.publish(event)
            for _ in 0..<5 {
                host.layoutSubtreeIfNeeded()
                try await Task.sleep(nanoseconds: 10_000_000)
            }
        }
        XCTAssertEqual(commits.moves.count, 1, "one move, one undo")
        return try XCTUnwrap(commits.moves.first).1
    }

    func testAShortVerticalDragFromInsideMovesTheBottomEdgeByTheDragOnly() async throws {
        let box = try await drag(tool: .expandVertical, from: (0.4, 0.4), to: (0.4, 0.42))
        XCTAssertEqual(box[1], 0.3, accuracy: 0.001)
        XCTAssertEqual(box[3], 0.22, accuracy: 0.001, "the bottom edge moved 0.02, not to the pointer")
        XCTAssertEqual(box[0], 0.2, accuracy: 0.001)
        XCTAssertEqual(box[2], 0.4, accuracy: 0.001)
    }

    func testAShortHorizontalDragFromInsideMovesTheRightEdgeByTheDragOnly() async throws {
        let box = try await drag(tool: .expandHorizontal, from: (0.5, 0.4), to: (0.52, 0.4))
        XCTAssertEqual(box[0], 0.2, accuracy: 0.001)
        XCTAssertEqual(box[2], 0.42, accuracy: 0.001, "the right edge moved 0.02, not to the pointer")
        XCTAssertEqual(box[1], 0.3, accuracy: 0.001)
        XCTAssertEqual(box[3], 0.2, accuracy: 0.001)
    }
}
#endif
