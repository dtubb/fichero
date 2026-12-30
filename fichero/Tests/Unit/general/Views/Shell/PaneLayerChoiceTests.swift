@testable import Fichero
import Foundation
import Testing

/// #8333, `layers.toggle.image-per-pane`: a pane's layer choices belong to the pane, not the page. Paging or
/// switching document never reads or writes them (the preview no longer adopts a value from the source), so what
/// is checked is the pane-keyed store they live in: one pane's choice holds and another pane is unaffected.
struct PaneLayerChoiceTests {
    private let paneA = UUID()
    private let paneB = UUID()

    // WHY: swiping to the next page brought a hidden image back. If this fails, a pane's choice is not kept
    // under its own id, or another pane's write reaches it.
    @Test("pane A hides the image and shows text; pane B keeps its own values; both hold across reads")
    func choicesBelongToThePane() {
        var image = "{}"
        var text = "{}"
        image = PaneScopedOption.setting(false, in: image, pane: paneA)
        text = PaneScopedOption.setting(true, in: text, pane: paneA)
        // Paging forward and back, and switching document, are reads of the same store.
        for _ in 0..<3 {
            #expect(PaneScopedOption.value(image, pane: paneA, shared: true) == false)
            #expect(PaneScopedOption.value(text, pane: paneA, shared: false) == true)
        }
        #expect(!PaneScopedOption.hasEntry(image, pane: paneB))
        #expect(PaneScopedOption.value(image, pane: paneB, shared: true, paneOnly: true) == true)
        image = PaneScopedOption.setting(true, in: image, pane: paneB)
        #expect(PaneScopedOption.value(image, pane: paneA, shared: true) == false)
    }
}
