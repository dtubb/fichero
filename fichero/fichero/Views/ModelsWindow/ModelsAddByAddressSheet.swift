import SwiftUI

/// One field for a Hugging Face id or address (or a Zenodo address); the engine reads it and keeps the card.
struct ModelsAddByAddressSheet: View {
    let store: ModelsWindowStore?
    /// Called after the engine kept the card, and on Cancel.
    let onDone: () -> Void
    @State private var addressText = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Add a model by id or URL").font(.headline)
            TextField("Hugging Face id or address, or a Zenodo address", text: $addressText)
                .textFieldStyle(.roundedBorder)
                .accessibilityIdentifier("models.add.address")
            if let message = store?.errorMessage { Text(message).foregroundStyle(.red) }
            HStack {
                Spacer()
                Button("Cancel", role: .cancel) { onDone() }
                Button("Add") {
                    Task {
                        if await store?.addByAddress(addressText) == true {
                            addressText = ""
                            onDone()
                        }
                    }
                }
                .keyboardShortcut(.defaultAction)
                .disabled(ModelsWindowModel.addAddress(addressText) == nil)
                .accessibilityIdentifier("models.add.confirm")
            }
        }
        .padding(20)
        .frame(width: 460)
    }
}

#Preview("Add a model by id or URL") {
    ModelsAddByAddressSheet(store: nil) {}
}
