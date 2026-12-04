import SwiftUI

/// The Source bar's Metadata (owner 2026-11-28: what a page shows is Metadata): the ONE owner of the page's display
/// switches -- the image on or off, and the layers over it.
struct SourceShowMenuContent: View {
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
        if let baselines = switches.baselines {
            Toggle("Show Baselines", isOn: baselines)
                .accessibilityIdentifier("previewShowBaselines")
        }
        if let selection = switches.selection {
            Toggle("Show Selection", isOn: selection)
                .help("Off, the page does not highlight what is selected in the Reader or elsewhere")
                .accessibilityIdentifier("previewShowSelection")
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

#Preview("Source show menu") {
    @Previewable @State var image = true
    @Previewable @State var lines = false
    @Previewable @State var baselines = true
    @Previewable @State var selection = true
    Menu("Metadata") {
        SourceShowMenuContent(switches: SourceShowSwitches(
            image: $image, lines: $lines, baselines: $baselines, selection: $selection
        ))
    }
    .padding()
}
