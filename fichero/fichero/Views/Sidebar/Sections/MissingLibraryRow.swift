import SwiftUI

/// The sidebar row for a library that is not there: the same sentence as the alert, with Look Again for a drive.
struct MissingLibraryRow: View {
    let path: String

    var body: some View {
        let notice = MissingLibraryNotice.shared
        VStack(alignment: .leading, spacing: 4) {
            Label(
                URL(fileURLWithPath: path).deletingPathExtension().lastPathComponent,
                systemImage: "exclamationmark.triangle"
            )
            Text(notice.message(for: path)).font(.caption).foregroundStyle(.secondary)
            if case .driveNotConnected = notice.cause(of: path) {
                #if os(macOS)
                Button("Look Again") { notice.lookAgain() }.buttonStyle(.link)
                #else
                Button("Look Again") { notice.lookAgain() }.buttonStyle(.borderless)
                #endif
            }
        }
    }
}

#Preview("Drive not connected, then moved or deleted") {
    List {
        MissingLibraryRow(path: "/Volumes/NoSuchDrive/Libraries/Box.fichero")
        MissingLibraryRow(path: "/Libraries/Gone.fichero")
    }
}
