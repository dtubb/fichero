import SwiftUI

/// The page's display switches, as the mounted canvas (an image or a PDF page) publishes them to the pane head
/// (`PreviewPaneChrome.showSwitches`). Nil switch: the canvas has no such layer, so the menu leaves it out.
struct SourceShowSwitches {
    var image: Binding<Bool>?
    var annotations: Binding<Bool>?
    var wordBoxes: Binding<Bool>?
    var regions: Binding<Bool>?
    var lines: Binding<Bool>?
    var inlineText: Binding<Bool>?
    var orderNumbers: Binding<Bool>?
    var boundingBoxes: Binding<Bool>?
    var shadeByOrder: Binding<Bool>?
    /// Each region's hue, first to last (#5426).
    var regionLegend: [Int] = []

    /// Whether Show ▸ has anything to switch: false for a page still loading or whose original failed to load, where
    /// the menu stays in place and says so (`source.preview.what-to-show-always-there`, #6010).
    var hasSwitches: Bool { wordBoxes != nil || annotations != nil || image != nil }
}

/// Pane Options ▸ Show ▸ in a Source pane's menu (`panes.head.one-menu-button`, #6741): the ONE owner of the page's
/// display switches -- the image on or off, and the layers over it. It was the quiet bar's What to show menu.
struct SourceShowMenuItems: View {
    let switches: SourceShowSwitches

    var body: some View {
        if !switches.hasSwitches { Text("Nothing to display yet") }
        if let image = switches.image {
            Toggle("Show Image", isOn: image)
                .help("Off, only the overlays are drawn -- boxes, lines and marks on a blank page")
                .accessibilityIdentifier("previewShowImage")
            Divider()
        }
        if let annotations = switches.annotations {
            Toggle("Show Annotations", isOn: annotations)
        }
        if let wordBoxes = switches.wordBoxes {
            Toggle("Show Word Bounding Boxes", isOn: wordBoxes)
        }
        if let regions = switches.regions {
            Toggle("Show Regions", isOn: regions)
        }
        if let lines = switches.lines {
            Toggle("Show Lines", isOn: lines)
                .accessibilityIdentifier("previewShowLines")
        }
        if let inlineText = switches.inlineText {
            Toggle("Show Text Inline", isOn: inlineText)
        }
        if let boundingBoxes = switches.boundingBoxes {
            Toggle("Show Bounding Box", isOn: boundingBoxes)
                .accessibilityIdentifier("previewShowBoundingBoxes")
        }
        if switches.wordBoxes != nil || switches.regions != nil { TextReadoutToggles() }
        if let orderNumbers = switches.orderNumbers {
            Toggle("Show Order Numbers", isOn: orderNumbers)
                .accessibilityIdentifier("previewShowOrderNumbers")
        }
        if !switches.regionLegend.isEmpty {
            Divider()
            // The legend (#5426): each region's hue, its gradient from first line to last.
            Section("Region Colours") {
                ForEach(Array(switches.regionLegend.enumerated()), id: \.offset) { position, hue in
                    Label {
                        Text("Region \(position + 1)")
                    } icon: {
                        SelectionStyle.regionLegendSwatch(hue: hue)
                    }
                }
                if let shadeByOrder = switches.shadeByOrder {
                    Toggle("Shade by Reading Order", isOn: shadeByOrder)
                        .accessibilityIdentifier("previewShadeByOrder")
                }
            }
        }
    }
}
