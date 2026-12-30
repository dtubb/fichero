@testable import Fichero
import FicheroAPIClient
import FicheroCore
import Foundation
import OpenAPIRuntime
import Testing

/// The app half of `AccessErrorTests` (which runs host-less in FicheroCore): how an access error is shown
/// (`AppState`, `ConnectionPresentation`, `LibraryAccessDeniedView`), Grant Access… (`LibraryAccessGrant`) and a refused
/// import (`ImportServiceError`) name types that live in the app target, so they run hosted (#8548).
struct AccessErrorAppTests {
    @Test func connectionDiagnosesExplainTheCorrectRecovery() {
        #expect(AppState.diagnosis(for: .staleBootstrapToken).contains("saved token is out of date"))
        #expect(
            AppState.diagnosis(for: .unauthenticated)
                == "Fichero connected to Fichero Server, but the saved sign-in is out of date. Reset Sign-In & Retry."
        )
        #expect(AppState.diagnosis(for: .tlsPinFailure).contains("Reset the certificate"))
    }

    // MARK: - Connection-failure title never over-claims "not running" (#3341)

    @Test func unreachableEmbeddedSaysCantConnectNotNotRunning() {
        // The engine may be running but we couldn't reach it (wrong port /
        // transient) — the actionable screen must NOT claim it's "not running".
        let title = ConnectionPresentation.failureTitle(
            accessError: .engineUnreachable,
            authBroken: false,
            ownership: .externalLocal
        )
        #expect(title == "Can't Connect to Server")
        #expect(title != "Server Not Running")
    }

    @Test func unclassifiedEmbeddedFailureStillNeverSaysNotRunning() {
        let title = ConnectionPresentation.failureTitle(
            accessError: nil,
            authBroken: false,
            ownership: .externalLocal
        )
        #expect(title == "Can't Connect to Server")
    }

    @Test func authBrokenRoutesToTheActionableAuthTitle() {
        // Health-200-but-auth-broken on a user-managed engine: connected to the
        // engine, stale sign-in → the "Can't Authenticate" screen, never "not running".
        let title = ConnectionPresentation.failureTitle(
            accessError: .unauthenticated,
            authBroken: true,
            ownership: .externalLocal
        )
        #expect(title == "Can't Authenticate to Server")
    }

    @Test func embeddedAuthBrokenUsesAppOwnedCopy() {
        let title = ConnectionPresentation.failureTitle(
            accessError: .unauthenticated,
            authBroken: true,
            ownership: .appManaged
        )
        #expect(title == "Fichero Couldn't Authenticate to Its Server")
        #expect(!title.contains("Sign-In"))
    }

    @Test func externalUnreachableReadsAsBackendNotReachable() {
        let title = ConnectionPresentation.failureTitle(
            accessError: .engineUnreachable,
            authBroken: false,
            ownership: .remote
        )
        #expect(title == "Backend Not Reachable")
    }

    // MARK: - Grant Access… (#5198)

    /// The engine's 403 for a package outside every location it may open, as the app receives it: the
    /// flat body with its code. ONLY that code offers Grant Access -- a membership denial (another
    /// person's library, `library_access_denied`) still says to ask the owner.
    @Test func aLibraryOutsideTheAllowedLocationsOffersGrantAccessAndAMembershipDenialDoesNot() {
        let detail = "'/Volumes/X/Acceptance 2026-09-27b.fichero' is a .fichero package, but it is outside "
            + "every location this engine may open (allowed roots and security-scoped grants). "
            + "Open it from the app so access can be granted, or move it into an allowed location such as Documents."
        let outside = Data(#"{"detail": "\#(detail)", "code": "library_outside_allowed_locations"}"#.utf8)
        let error = AccessError.classify(statusCode: 403, body: outside)
        #expect(error?.recovery == .grantAccess)
        #expect(LibraryAccessDeniedView.resolvePrimaryAction(
            for: error ?? .unauthenticated, isAuthenticated: true, isOwnerAccess: true
        ) == .grantAccess, "the owner of a library outside the allowed places gets Grant Access, not Try Again")

        let membership = Data(#"{"detail": "not a member", "code": "library_access_denied", "required": "read"}"#.utf8)
        let denied = AccessError.classify(statusCode: 403, body: membership)
        #expect(denied?.recovery == .requestAccess)
        #expect(LibraryAccessDeniedView.resolvePrimaryAction(
            for: denied ?? .unauthenticated, isAuthenticated: true, isOwnerAccess: false
        ) == .requestAccess, "another person's library: ask its owner, never a folder picker")
    }

    /// Grant Access… with the panel stubbed: the panel opens AT the library (selected, named in the
    /// message); a choice is granted to the engine and THEN the load is retried; a cancel does neither.
    @MainActor
    @Test func grantAccessGrantsTheChoiceThenRetriesAndACancelDoesNothing() async throws {
        let library = URL(fileURLWithPath: "/Volumes/Archive/Acceptance 2026-09-27b.fichero")
        final class Log { var steps: [String] = []; var asked: LibraryAccessGrant.Request? }
        let log = Log()
        let chosen = library.deletingLastPathComponent()
        let grant = LibraryAccessGrant(
            choose: { request in log.asked = request; return chosen },
            grant: { url in log.steps.append("grant " + url.lastPathComponent) },
            retry: { log.steps.append("retry") }
        )
        #expect(try await grant.run(for: library))
        #expect(log.steps == ["grant Archive", "retry"], "the grant lands before the load is tried again")
        #expect(log.asked?.directoryURL == library, "the panel opens at the library itself")
        #expect(log.asked?.message.hasPrefix("Fichero may not open \u{201C}Acceptance 2026-09-27b\u{201D}") == true)

        log.steps = []
        let cancelled = LibraryAccessGrant(choose: { _ in nil }, grant: { _ in log.steps.append("grant") },
                                           retry: { log.steps.append("retry") })
        #expect(try await cancelled.run(for: library) == false)
        #expect(log.steps.isEmpty, "a cancel grants nothing and retries nothing")
    }

    /// A refused import call keeps the engine's reason; with no body the status alone is kept.
    @Test func importRefusalKeepsTheEnginesReason() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"Ingest path is not in an allowed location."}"#))
        let refused = await ImportServiceError.refused(403, body)
        #expect(refused.errorDescription == "Ingest path is not in an allowed location.")
        let bare = await ImportServiceError.refused(500, UndocumentedPayload())
        #expect(bare.errorDescription == "Unexpected response from import service (status: 500)")
    }
}
