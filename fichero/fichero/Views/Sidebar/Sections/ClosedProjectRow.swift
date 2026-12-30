import SwiftUI

/// The sidebar row for a known project that is closed (#9097): dimmed; a click opens it.
struct ClosedProjectRow: View {
    let entry: KnownLibraryMenuEntry
    let onOpen: () -> Void

    var body: some View {
        Label(entry.displayName, systemImage: "shippingbox")
            .foregroundStyle(.secondary)
            .contentShape(Rectangle())
            .onTapGesture(perform: onOpen)
            .accessibilityIdentifier("sidebar.closedProject.\(entry.path)")
            .accessibilityHint("Closed. Opens the project.")
    }
}
