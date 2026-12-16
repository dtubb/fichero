import SwiftUI

/// Replace Key (`crypto.ssh.replace-key`, #5238): makes the new key, shows its public half to add at the cluster, then
/// logs in with it (ssh's questions are answered here, as in sign-in); only that login removes the old key. Not undone
/// by Edit › Undo: the old key is kept until the new one has logged in, and a failure says the old key is still in use.
struct ReplaceKeySheet: View {
    let clusterName: String
    let service: HpcSignInService
    @State var model: ReplaceKeyModel
    @Environment(\.dismiss) private var dismiss
    @State private var answers: [String: String] = [:]

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Replace the Key for \(clusterName)")
                .font(.headline)
                .padding()
            Divider()
            VStack(alignment: .leading, spacing: 12) {
                content
            }
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
            Divider()
            HStack {
                Button(Self.isReplaced(model.phase) ? "Done" : "Cancel") { dismiss() }
                    .keyboardShortcut(.cancelAction)
                Spacer()
                if model.phase == .loggingIn, let prompt = service.prompts.first {
                    Button("Send") { send(prompt) }
                        .buttonStyle(.borderedProminent)
                        .keyboardShortcut(.defaultAction)
                } else if model.newKey != nil, model.phase == .addAtCluster || Self.isFailed(model.phase) {
                    Button("Log In with the New Key") { Task { await model.confirm() } }
                        .buttonStyle(.borderedProminent)
                        .keyboardShortcut(.defaultAction)
                        .accessibilityIdentifier("models.cluster.replaceKey.confirm")
                }
            }
            .padding()
        }
        .frame(width: 440)
        .task { if model.phase == .idle { await model.makeNewKey() } }
    }

    @ViewBuilder private var content: some View {
        switch model.phase {
        case .idle, .making:
            ProgressView("Making the new key…")
        case .loggingIn:
            if service.prompts.isEmpty {
                ProgressView("Logging in with the new key…")
            } else {
                ForEach(service.prompts) { prompt in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(prompt.text)
                        SecureField("Answer", text: binding(for: prompt))
                            .onSubmit { send(prompt) }
                    }
                }
            }
        case .addAtCluster:
            publicHalf
        case .replaced(let keyType):
            Label("Replaced. \(clusterName) now uses the new \(ReplaceKeyModel.typeWords(keyType)) key; the old key is removed.",
                  systemImage: "checkmark.circle.fill")
                .foregroundStyle(.green)
        case .failed(let why):
            Label("Key not replaced. The old key is still in use. \(why)", systemImage: "exclamationmark.triangle.fill")
                .foregroundStyle(.orange)
            if model.newKey != nil { publicHalf }
        }
    }

    @ViewBuilder private var publicHalf: some View {
        if let key = model.newKey {
            Text("Add this public key to your account on the cluster, then log in with it. The old key stays in use until then.")
                .font(.callout)
                .help("On the Alliance: My Account › SSH Keys.")
            Text("\(ReplaceKeyModel.typeWords(key.keyType)) key").font(.callout.weight(.semibold))
            if !key.note.isEmpty {
                Text(key.note).font(.caption).foregroundStyle(.secondary)
            }
            Text(key.publicKey)
                .font(.caption.monospaced())
                .textSelection(.enabled)
                .lineLimit(3)
                .accessibilityLabel("New public key")
            Button("Copy") { PlatformPasteboard.writeString(key.publicKey) }
                .accessibilityLabel("Copy the new public key")
        }
    }

    private static func isReplaced(_ phase: ReplaceKeyModel.Phase) -> Bool {
        if case .replaced = phase { return true }
        return false
    }

    private static func isFailed(_ phase: ReplaceKeyModel.Phase) -> Bool {
        if case .failed = phase { return true }
        return false
    }

    private func binding(for prompt: HpcSignInService.Prompt) -> Binding<String> {
        Binding(get: { answers[prompt.id] ?? "" }, set: { answers[prompt.id] = $0 })
    }

    private func send(_ prompt: HpcSignInService.Prompt) {
        let text = answers[prompt.id] ?? ""
        answers[prompt.id] = nil
        Task { await service.answer(prompt, with: text) }
    }
}

#if DEBUG
#Preview("The new key, waiting to be added") {
    let made = HpcSignInService.NewKey(publicKey: "ecdsa-sha2-nistp384 AAAAE2VjZHNh new", keyType: "ecdsa-p384", note: "")
    ReplaceKeySheet(clusterName: "Rorqual", service: AppState().hpcSignInService,
                    model: ReplaceKeyModel(start: { made }, confirm: { "ecdsa-p384" }))
}
#endif
