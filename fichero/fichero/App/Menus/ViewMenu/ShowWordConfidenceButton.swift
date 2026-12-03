import SwiftUI

/// View › Show Word Confidence: the Reader's tint of each word by its calibrated band, and its legend
/// (`ReaderLinesView`; `hands.calib.four-bands-in-the-reader`).
struct ShowWordConfidenceButton: View {
    @AppStorage("reader.showConfidenceBands") private var shows = true

    var body: some View {
        Toggle(isOn: $shows) {
            Label("Show Word Confidence", systemImage: "highlighter")
        }
    }
}
