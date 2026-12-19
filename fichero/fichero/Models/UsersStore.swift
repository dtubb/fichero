import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// Observable domain store for the app-level user account list (#2083).
///
/// Surfaces `GET /api/auth/me` (current signed-in user) and `GET /api/users`
/// (all accounts, owner-only) through the generated OpenAPI client. A view
/// never calls the client directly — it reads `users` / `currentUser` and
/// calls `load()` once on appear.
///
/// One instance per app session, held on `AppState` (users are not library-scoped).
@MainActor
@Observable
final class UsersStore {
    private(set) var users: [Components.Schemas.UserResponse] = []
    private(set) var currentUser: Components.Schemas.UserResponse?
    private(set) var isLoading = false
    private(set) var loadError: String?

    /// True when `GET /api/users` came back 401/403 — the caller is signed in but
    /// isn't the library owner (the list is owner-only). Lets the view say "you
    /// don't manage accounts" instead of the misleading "No accounts" (#3287).
    private(set) var listAccessDenied = false

    /// Pending (unredeemed, unexpired) account invites, owner-only (#3157).
    private(set) var invites: [Components.Schemas.InviteResponse] = []

    /// Every person's access across every known library (`GET /api/authz/access-matrix`, owner-only; #2083). Nil until
    /// read, and after a non-owner's refusal.
    private(set) var accessMatrix: Components.Schemas.AccessMatrixResponse?

    private let client: FicheroClient
    private let log = Logger(subsystem: "app.fichero.fichero", category: "UsersStore")

    init(client: FicheroClient) {
        self.client = client
    }

    func load() async {
        guard !isLoading else { return }
        isLoading = true
        loadError = nil
        defer { isLoading = false }

        // Both requests start in parallel; /auth/me failure is non-fatal
        // (non-owner users or single-user sessions won't have a session token)
        async let meTask = client.api.meApiAuthMeGet(.init())
        async let listTask = client.api.listUsersApiUsersGet(.init())

        if let meResp = try? await meTask, case .ok(let meOk) = meResp {
            currentUser = try? meOk.body.json
        }

        do {
            let listResp = try await listTask
            switch listResp {
            case .ok(let listOk):
                users = try listOk.body.json.items
                listAccessDenied = false
            case .undocumented(let statusCode, let payload):
                // Owner-only endpoint: 401/403 for a signed-in non-owner is
                // "not permitted", not "no accounts" (#3287). Other non-2xx codes
                // are genuine load failures, shown in the engine's words (#3931).
                listAccessDenied = (statusCode == 401 || statusCode == 403)
                if listAccessDenied {
                    users = []
                } else {
                    loadError = await EngineErrorDetail.message(from: payload) ?? "Couldn't load the accounts (HTTP \(statusCode))."
                }
            }
        } catch {
            if error.isCancellationError { return }   // superseded — not a failure
            loadError = error.localizedDescription
            log.error("Failed to load users: \(error.localizedDescription)")
        }
    }

    /// Read the access matrix. A refusal (the caller is not an owner) leaves it nil: the screen then shows nothing, not an error.
    func loadAccessMatrix() async {
        do {
            let response = try await client.api.accessMatrixApiAuthzAccessMatrixGet(.init())
            if case .ok(let okResponse) = response {
                accessMatrix = try okResponse.body.json
            } else {
                accessMatrix = nil
            }
        } catch {
            if error.isCancellationError { return }
            accessMatrix = nil
            log.error("Failed to load the access matrix: \(error.localizedDescription)")
        }
    }

    /// Create an account (owner-only on the engine). Splices the returned row.
    /// Throws `UsersStoreError` with the engine's message on 4xx so the caller
    /// can surface it (e.g. 409 "username already exists").
    func createUser(
        username: String,
        displayName: String,
        password: String,
        isOwner: Bool
    ) async throws {
        let response = try await client.api.createUserApiUsersPost(
            body: .json(.init(
                username: username,
                displayName: displayName,
                password: password,
                isOwner: isOwner
            ))
        )
        guard case .ok(let okResponse) = response else {
            throw Self.error(from: response)
        }
        let created = try okResponse.body.json
        users.removeAll { $0.id == created.id }
        users.append(created)
    }

    /// Enable/disable an account (owner-only). Disabling also revokes the
    /// account's sessions server-side. Splices the returned row.
    func setActive(userId: String, active: Bool) async throws {
        let response = try await client.api.updateUserApiUsersUserIdPatch(
            .init(
                path: .init(userId: userId),
                body: .json(.init(active: active))
            )
        )
        guard case .ok(let okResponse) = response else {
            throw Self.error(from: response)
        }
        let updated = try okResponse.body.json
        if let index = users.firstIndex(where: { $0.id == updated.id }) {
            users[index] = updated
        }
        if currentUser?.id == updated.id { currentUser = updated }
    }

    /// The owner of this Mac chooses their password (`sharing.multiuser-off-says-so`: before Multi-user can be turned on),
    /// through the local-only `POST /api/auth/owner-password` (#6565): it needs neither the owner's list of people (refused
    /// while Multi-user is off) nor a key session. A refusal keeps the engine's status and words for `AccountsOnSequence`.
    func setOwnerPassword(_ password: String) async throws {
        let response = try await client.api.setOwnerPasswordApiAuthOwnerPasswordPost(body: .json(.init(password: password)))
        guard case .ok = response else {
            if case .undocumented(let status, let payload) = response {
                throw AccountsOnSequence.Refusal(status: status, detail: await EngineErrorDetail.message(from: payload))
            }
            throw AccountsOnSequence.Refusal(status: 422, detail: nil)
        }
    }

    // MARK: - Invites (#3157)

    /// Load pending account invites (owner-only). Non-fatal: a non-200 (e.g. a
    /// non-owner or multi-user off) leaves the list empty rather than erroring.
    func loadInvites() async {
        do {
            let response = try await client.api.listInvitesApiAuthInvitesGet()
            if case .ok(let okResponse) = response {
                invites = try okResponse.body.json.items
            } else {
                invites = []
            }
        } catch {
            if error.isCancellationError { return }   // superseded — keep current invites, no log
            invites = []
            log.error("Failed to load invites: \(error.localizedDescription)")
        }
    }

    /// Mint an invite (owner-only). Returns the mint payload (invite + token +
    /// `fichero://invite?token=…` redemption URL) so the caller can present the
    /// link/QR to hand over. Appends the minted invite to the pending list.
    func createInvite(username: String, displayName: String?) async throws
        -> Components.Schemas.InviteMintResponse {
        let response = try await client.api.createInviteApiAuthInvitesPost(
            body: .json(.init(username: username, displayName: displayName))
        )
        guard case .ok(let okResponse) = response else {
            throw Self.error(from: response)
        }
        let mint = try okResponse.body.json
        invites.removeAll { $0.id == mint.invite.id }
        invites.append(mint.invite)
        return mint
    }

    /// Revoke a pending invite by id (owner-only). Splices the returned row.
    func revokeInvite(id: String) async throws {
        let response = try await client.api.revokeInviteApiAuthInvitesInviteIdRevokePost(
            .init(path: .init(inviteId: id))
        )
        guard case .ok = response else {
            throw Self.error(from: response)
        }
        invites.removeAll { $0.id == id }
    }

    /// Force a reload even while a prior load is settling (mutations bypass the
    /// `isLoading` guard `load()` uses to dedupe concurrent view appearances).
    private func reload() async {
        isLoading = false
        await load()
    }

    /// Every route here is gated by Multi-user, so a 404 means accounts are off (`sharing.undocumented-never-reaches-the-person`).
    private static func error(from response: some Sendable) -> UsersStoreError {
        UsersStoreError(message: PersonFacingError.message(forResponse: response, context: .init(accountsOff: true)))
    }
}

struct UsersStoreError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}
