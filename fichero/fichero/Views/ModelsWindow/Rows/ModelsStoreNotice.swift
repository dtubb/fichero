import SwiftUI

/// The store's refusal in red, else what the last Unload gave back (#6588).
struct ModelsStoreNotice: View {
    let error: String?
    let notice: String?

    var body: some View {
        if let error {
            Text(error).foregroundStyle(.red).padding(6)
        } else if let notice {
            Text(notice).foregroundStyle(.secondary).padding(6)
        }
    }
}

#Preview("A refusal, then what Unload freed") {
    VStack {
        ModelsStoreNotice(error: "Could not unload: the Fichero Server did not answer.", notice: nil)
        ModelsStoreNotice(error: nil, notice: "Freed blla, small.")
    }
    .frame(width: 420)
}
