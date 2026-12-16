import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime

/// Signs in to a Slurm cluster and answers what ssh asks on the way (`compute.connect.second-factor-passes-through`,
/// #5238). The engine runs ssh; its own prompt text (a Duo passcode, a key passphrase) comes out of
/// `GET /api/hpc/prompts` and the person's answer goes back with `POST /api/hpc/prompts/{id}`. Nothing is stored here.
@MainActor
@Observable
final class HpcSignInService {
    struct Prompt: Identifiable, Equatable {
        let id: String
        let text: String
    }

    enum Phase: Equatable {
        case idle
        case signingIn
        case signedIn
        case failed(String)
    }

    private let client: FicheroClient
    private(set) var prompts: [Prompt] = []
    private(set) var phase: Phase = .idle

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    /// Opens the one connection. Returns when it is open or the attempt ended; while it runs, `prompts` is kept fresh.
    func signIn(clusterId: String) async {
        phase = .signingIn
        do {
            let response = try await answeringPrompts {
                try await client.api.signInApiHpcClustersClusterIdSignInPost(path: .init(clusterId: clusterId))
            }
            switch response {
            case .ok:
                phase = .signedIn
            case .undocumented(let status, _):
                phase = .failed(Self.words(forStatus: status))
            default:
                phase = .failed("The cluster would not sign you in.")
            }
        } catch {
            phase = .failed("Could not reach Fichero Server to sign in: \(error.localizedDescription)")
        }
    }

    /// Runs `work` (a call during which the engine's ssh may ask something) while keeping `prompts` fresh.
    private func answeringPrompts<T>(_ work: () async throws -> T) async rethrows -> T {
        let poller = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refreshPrompts()
                try? await Task.sleep(for: .milliseconds(700))
            }
        }
        defer {
            poller.cancel()
            prompts = []
        }
        return try await work()
    }

    func refreshPrompts() async {
        guard let response = try? await client.api.listPromptsApiHpcPromptsGet(),
              case .ok(let success) = response,
              let body = try? success.body.json
        else { return }
        let fresh = body.items.map { Prompt(id: $0.id, text: $0.prompt) }
        if fresh != prompts { prompts = fresh }
    }

    /// Sends the answer on. A prompt that expired or was refused meanwhile (the engine answers 404/410) is said so,
    /// never swallowed: the sheet shows it and the person signs in again.
    func answer(_ prompt: Prompt, with text: String) async {
        do {
            let response = try await client.api.answerPromptApiHpcPromptsPromptIdPost(
                path: .init(promptId: prompt.id), body: .json(.init(answer: text)))
            if case .undocumented(let status, _) = response, status == 404 || status == 410 {
                phase = .failed(Self.words(forStatus: status))
            }
        } catch {
            phase = .failed("Could not send your answer to Fichero Server: \(error.localizedDescription)")
        }
        await refreshPrompts()
    }

    /// The clusters set up in Settings, for the Clusters section.
    func listClusters() async -> [Cluster] {
        guard let response = try? await client.api.listClustersApiHpcClustersGet(),
              case .ok(let success) = response, let body = try? success.body.json
        else { return [] }
        return body.items.map { Cluster(id: $0.clusterId, name: $0.name, host: $0.hostAlias) }
    }

    /// Saves a cluster (no secret in it: host alias, account, project path) and returns it.
    func addCluster(name: String, hostAlias: String, username: String, remoteBaseDir: String, account: String,
                    partition: String) async -> Result<Cluster, AddError> {
        do {
            let response = try await client.api.createOrUpdateClusterApiHpcClustersPost(
                body: .json(.init(
                    name: name, hostAlias: hostAlias, username: username, remoteBaseDir: remoteBaseDir,
                    partition: partition, account: account.isEmpty ? nil : account)))
            switch response {
            case .ok(let success):
                let body = try success.body.json
                return .success(Cluster(id: body.clusterId, name: body.name, host: body.hostAlias))
            case .unprocessableContent:
                return .failure(.words("Check the host and user name: letters, digits, dots, dashes and underscores only."))
            case .undocumented(let status, _):
                let words = status == 400 ? "The project folder must be an absolute path." : "Fichero Server refused (\(status))."
                return .failure(.words(words))
            }
        } catch {
            return .failure(.words("Could not reach Fichero Server: \(error.localizedDescription)"))
        }
    }

    enum AddError: Error, Equatable { case words(String) }

    // MARK: A cluster's models (`models.cluster.add-a-model`, #6588)

    /// The model cards chosen for a cluster, in the order they were added; none when it cannot be read.
    func clusterModels(clusterId: String) async -> [String] {
        guard let response = try? await client.api.listClusterModelsApiHpcClustersClusterIdModelsGet(
            path: .init(clusterId: clusterId)), case .ok(let success) = response, let body = try? success.body.json
        else { return [] }
        return body.cardIds
    }

    /// Adds a model card to a cluster's list; the list as the engine keeps it now, or nil when it refused.
    func addClusterModel(clusterId: String, cardId: String) async -> [String]? {
        guard let response = try? await client.api.addClusterModelApiHpcClustersClusterIdModelsPost(
            path: .init(clusterId: clusterId), body: .json(.init(cardId: cardId))),
              case .ok(let success) = response, let body = try? success.body.json
        else { return nil }
        return body.cardIds
    }

    /// Takes a model card off a cluster's list; the list as the engine keeps it now, or nil when it refused.
    func removeClusterModel(clusterId: String, cardId: String) async -> [String]? {
        guard let response = try? await client.api.removeClusterModelApiHpcClustersClusterIdModelsCardIdDelete(
            path: .init(clusterId: clusterId, cardId: cardId)), case .ok(let success) = response,
              let body = try? success.body.json
        else { return nil }
        return body.cardIds
    }

    /// Removes a cluster's connection (the sidebar's − or Delete); whether the engine removed it.
    func removeCluster(clusterId: String) async -> Bool {
        guard let response = try? await client.api.deleteClusterApiHpcClustersClusterIdDelete(path: .init(clusterId: clusterId)),
              case .ok = response
        else { return false }
        return true
    }

    /// Makes the cluster's key in the engine and returns its public half, to add in the cluster account (CCDB).
    func makeKey(clusterId: String) async -> String? {
        guard let response = try? await client.api.makeClusterKeyApiHpcClustersClusterIdKeyMakePost(
            path: .init(clusterId: clusterId)),
            case .ok(let success) = response, let body = try? success.body.json else { return await publicKey(clusterId: clusterId) }
        return body.publicKey
    }

    /// The public half again (never the private one).
    func publicKey(clusterId: String) async -> String? {
        guard let response = try? await client.api.getClusterPublicKeyApiHpcClustersClusterIdKeyPublicGet(
            path: .init(clusterId: clusterId)),
            case .ok(let success) = response, let body = try? success.body.json else { return nil }
        return body.publicKey
    }

    // MARK: Replace Key (`crypto.ssh.replace-key`, #5238)

    struct NewKey: Equatable {
        let publicKey: String
        let keyType: String
        let note: String
    }

    /// The engine's refusal of a key replacement, in its own words.
    struct KeyRefusal: LocalizedError, Equatable {
        let words: String
        var errorDescription: String? { words }
    }

    /// Step 1: the engine makes a second pair beside the first and returns its public half. The old key stays in use.
    func startReplaceKey(clusterId: String) async throws -> NewKey {
        let response = try await client.api.startReplaceClusterKeyApiHpcClustersClusterIdKeyReplacePost(
            path: .init(clusterId: clusterId))
        switch response {
        case .ok(let success):
            let body = try success.body.json
            return NewKey(publicKey: body.publicKey, keyType: body.keyType ?? "", note: body.note ?? "")
        case .badRequest(let refusal):
            throw KeyRefusal(words: (try? refusal.body.json)?.detail.sentence ?? "The engine refused that key type.")
        case .notFound(let refusal):
            throw KeyRefusal(words: (try? refusal.body.json)?.detail.sentence ?? "This cluster is no longer set up.")
        case .conflict(let refusal):
            throw KeyRefusal(words: (try? refusal.body.json)?.detail.sentence ?? "This cluster has no key to replace.")
        case .unprocessableContent:
            throw KeyRefusal(words: "The engine could not read the request.")
        case .undocumented(let status, _):
            throw KeyRefusal(words: "Making the new key failed (\(status)). The old key is still in use.")
        }
    }

    /// Step 2: the engine logs in with the new key (ssh's questions are answered as in sign-in) and only then removes
    /// the old pair. Returns the new key's type; a failed login throws the engine's reason and the old key stays.
    func confirmReplaceKey(clusterId: String) async throws -> String {
        let response = try await answeringPrompts {
            try await client.api.finishReplaceClusterKeyApiHpcClustersClusterIdKeyReplaceConfirmPost(
                path: .init(clusterId: clusterId))
        }
        switch response {
        case .ok(let success):
            return try success.body.json.keyType ?? ""
        case .notFound(let refusal):
            throw KeyRefusal(words: (try? refusal.body.json)?.detail.sentence ?? "This cluster is no longer set up.")
        case .conflict(let refusal):
            throw KeyRefusal(words: (try? refusal.body.json)?.detail.sentence
                             ?? "The new key could not log in, so the old key stays in use.")
        case .unprocessableContent:
            throw KeyRefusal(words: "The engine could not read the request.")
        case .undocumented(let status, _):
            throw KeyRefusal(words: "Logging in with the new key failed (\(status)). The old key is still in use.")
        }
    }

    struct CheckStep: Identifiable, Equatable {
        let name: String
        let state: String
        let answer: String
        var id: String { name }
    }

    /// The honest check: each step passed, failed with its reason, or not tried.
    func check(clusterId: String) async -> (ok: Bool, steps: [CheckStep])? {
        guard let response = try? await client.api.checkClusterLiveApiHpcClustersClusterIdCheckPost(
            path: .init(clusterId: clusterId)),
            case .ok(let success) = response, let body = try? success.body.json else { return nil }
        return (body.ok, body.steps.map { CheckStep(name: $0.name, state: $0.state, answer: $0.answer ?? "") })
    }

    struct Cluster: Identifiable, Equatable {
        let id: String
        let name: String
        let host: String
    }

    #if DEBUG
    /// Previews only: a service already in a state, without an engine.
    func showForPreview(prompts: [Prompt], phase: Phase) {
        self.prompts = prompts
        self.phase = phase
    }

    /// A previewed service already in a state: one expression for the `#Preview` body, whose result builder
    /// cannot take a statement that returns nothing.
    static func previewing(prompts: [Prompt], phase: Phase, in appState: AppState) -> HpcSignInService {
        let service = appState.hpcSignInService
        service.showForPreview(prompts: prompts, phase: phase)
        return service
    }
    #endif

    /// The engine's refusals, said plainly (the sign-in route answers 409 with no key and 502 when ssh ended).
    private static func words(forStatus status: Int) -> String {
        switch status {
        case 409: return "This cluster has no key yet. Make one in Settings, add its public half in CCDB, then try again."
        case 502: return "The cluster ended the sign-in: the answer was wrong, refused or timed out."
        case 404, 410: return "That sign-in prompt has expired or was refused. Sign in again and answer within the time."
        default: return "Signing in failed (\(status))."
        }
    }
}
