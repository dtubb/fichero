import FicheroAPIClient
import SwiftUI

// The engine's readable paragraph (#4852): each sentence followed by a numbered citation per statement; a citation
// opens that statement's page on the shared source cursor, as a biography sentence does. Dev tier only.
extension EntityDigestContent {
    /// Whether this build shows the readable paragraph: the Dev tier.
    static var showsReadableParagraph: Bool { FeatureManager.shared.activeBuildTier == .dev }

    var readableSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Readable paragraph")
                .font(.headline)
            if let readable, !readable.sentences.isEmpty {
                Text(readable.attributed)
                    .font(.body)
                    .lineSpacing(6)
                    .textSelection(.enabled)
                    .environment(\.openURL, OpenURLAction { url in
                        guard let claimId = ReadableEntry.claimId(fromCitation: url) else { return .discarded }
                        let loaded = claims
                        let service = entityService
                        let navigation = claimSourceNavigationState
                        Task { @MainActor in
                            readableOpenFailure = await ReadableSourceOpener.open(
                                claimId: claimId,
                                loaded: loaded,
                                fetch: { try await service.getClaim($0) },
                                navigate: { navigation?.request($0) }
                            )
                        }
                        return .handled
                    })
                if let readableOpenFailure {
                    Text(readableOpenFailure).font(.callout).foregroundStyle(.red)
                }
            } else {
                Text(readableFailure ?? "The engine wrote no paragraph for this entity.")
                    .foregroundStyle(.secondary)
                    .italic()
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    func loadReadable() async {
        guard Self.showsReadableParagraph, let entityId = entity.id else { return }
        do {
            readable = try await entityService.entityReadable(entityId)
            readableFailure = nil
        } catch {
            readable = nil
            readableFailure = "The readable paragraph could not be loaded: \(error.localizedDescription)"
        }
    }
}
