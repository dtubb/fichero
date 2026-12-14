import SwiftUI

/// The reader's line about the mark, where the page's status is shown.
struct PageNamesCheckedLine: View {
    let document: Document?

    var body: some View {
        if let line = PageNamesChecked.readerLine(for: document) {
            Text(line)
                .font(.caption)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 12).padding(.vertical, 4)
                .accessibilityIdentifier("reader.namesChecked")
        }
    }
}
