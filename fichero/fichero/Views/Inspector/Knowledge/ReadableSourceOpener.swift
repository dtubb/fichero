import FicheroAPIClient
import Foundation

/// Opens the source of one readable-paragraph statement (#4852). The statement comes from the digest's loaded
/// claims, else is fetched by id (the page also shows statements where the entity is the object). It opens on the
/// shared source cursor with both highlight channels, as a biography sentence does. A failure comes back as the
/// sentence the card shows; nothing is silent.
@MainActor
enum ReadableSourceOpener {
    /// Returns nil when the request was made, else why it was not.
    static func open(
        claimId: String,
        loaded: [Components.Schemas.KnowledgeClaim],
        fetch: (String) async throws -> Components.Schemas.KnowledgeClaim,
        navigate: (ClaimSourceNavigationRequest) -> Void
    ) async -> String? {
        let claim: Components.Schemas.KnowledgeClaim
        if let known = loaded.first(where: { $0.id == claimId }) {
            claim = known
        } else {
            do {
                claim = try await fetch(claimId)
            } catch {
                return "The statement could not be loaded to open its source: \(error.localizedDescription)"
            }
        }
        guard let request = ClaimSourceRequest.request(for: claim, destination: .both) else {
            return "This statement has no source document to open."
        }
        navigate(request)
        return nil
    }
}
