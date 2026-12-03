@testable import Fichero
import Foundation
import Testing

struct KGTimelineMarkOpensItsStatementTests {

    @Test("a tap in an empty stretch chooses no mark")
    func emptyStretchChoosesNothing() {
        #expect(KGMarkHit.nearestIndex(tapX: 200, markXs: [10, 400], tolerance: 14) == nil)
        #expect(KGMarkHit.nearestIndex(tapX: 0, markXs: [], tolerance: 14) == nil)
    }

    @Test("a tap near a mark chooses the nearest one; ties go to the earlier")
    func nearestWithinTolerance() {
        #expect(KGMarkHit.nearestIndex(tapX: 105, markXs: [10, 100, 108], tolerance: 14) == 2)
        #expect(KGMarkHit.nearestIndex(tapX: 104, markXs: [100, 108], tolerance: 14) == 0)
    }

    @Test("the Graph and Map help text and the chooser name are the view's own")
    func namesAndHelp() {
        #expect(!KGSurfaceTab.graph.helpText.contains("Cytoscape"))
        #expect(!KGSurfaceTab.graph.helpText.contains("WebKit"))
        #expect(!KGSurfaceTab.map.helpText.contains("canvas"))
        #expect(ReaderLens.graph.title == KGSurfaceTab.graph.title)
        #expect(ReaderLens.map.title == KGSurfaceTab.map.title)
    }
}
