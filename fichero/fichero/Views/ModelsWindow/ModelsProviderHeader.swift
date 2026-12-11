import SwiftUI

/// A provider's logo beside its name, at the top of its page and of the add page (`models.provider.header`).
struct ModelsProviderHeader: View {
    let row: ModelsProviderRules.Row

    var body: some View {
        HStack(spacing: 12) {
            ProviderLogoView(row: row, size: 40)
            Text(row.name).font(.title2)
        }
        .accessibilityIdentifier("models.provider.header")
    }
}
