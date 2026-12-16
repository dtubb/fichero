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
                        guard let claimId = ReadableEntry.claimId(fromCitation: url),
                              let claim = claims.first(where: { $0.id == claimId }),
                              let request = ClaimSourceRequest.request(for: claim, destination: .both)
                        else { return .discarded }
                        claimSourceNavigationState?.request(request)
                        return .handled
                    })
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
