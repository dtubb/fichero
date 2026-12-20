import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime

/// The Models & Providers window's verbs over the engine's routes (`models.manage.*`, `models.search.is-the-finder`,
/// `models.bookmark.kept-not-added`, #6588): the found cards (the project's `ModelFinderStore`: load, online search,
/// download), Bookmark and Remove Bookmark, Delete with its confirmation, and Unload. It works out nothing: a card's
/// verb and words are `ModelCandidateRules`, a row's button is `ModelsWindowModel`.
@MainActor
@Observable
final class ModelsWindowStore {
    let finder: ModelFinderStore
    /// The installed row Delete was pressed on, waiting for the person's yes.
    var pendingDelete: ActivityModelEntry?
    /// Several rows Delete was pressed on: one confirmation for all (Activity's rule for several rows).
    var pendingDeletes: [ActivityModelEntry] = []
    /// The engine's 409 words naming the steps that use the row Delete was pressed on; set, the next yes deletes anyway.
    var deleteWarning: String?
    var errorMessage: String?
    /// What the last Unload gave back, in the Fichero Server's names (`models.row.what-unloading-gives-back`).
    var notice: String?

    private let client: FicheroClient

    init(client: FicheroClient, finder: ModelFinderStore) {
        self.client = client
        self.finder = finder
    }

    /// What the rules need of a candidate, taken from the engine's card.
    static func facts(_ candidate: Components.Schemas.ModelCandidate, downloading: Bool) -> ModelCandidateRules.Facts {
        ModelCandidateRules.Facts(
            availability: ModelCandidateRules.Availability(rawValue: candidate.availability.rawValue) ?? .notHere,
            bookmarked: candidate.bookmarked ?? false,
            bookmarkKey: candidate.bookmarkKey,
            refused: candidate.refused,
            downloading: downloading,
            size: candidate.size
        )
    }

    /// The card's facts, with its download's state read from the one download path.
    func facts(_ candidate: Components.Schemas.ModelCandidate) -> ModelCandidateRules.Facts {
        let downloading = ModelFinderStore.downloadKey(candidate).map(finder.downloads.isActive) ?? false
        return Self.facts(candidate, downloading: downloading)
    }

    /// A card with its facts, worked out once.
    struct Entry: Identifiable {
        let card: Components.Schemas.ModelCandidate
        let facts: ModelCandidateRules.Facts
        var id: String { card.id }
    }

    /// The cards of a list with their facts, the engine's order kept; each card's facts are worked out once.
    func cards(_ list: ModelCandidateRules.List, matching text: String) -> [Entry] {
        finder.candidates.compactMap { card in
            let facts = facts(card)
            return ModelCandidateRules.rows(list, in: [facts]).count == 1 && ModelCandidateRules.matches(card.name, text)
                ? Entry(card: card, facts: facts) : nil
        }
    }

    /// Press a card's one verb: Download through the one download path; Bookmark and Remove Bookmark through the routes.
    func press(_ candidate: Components.Schemas.ModelCandidate) async {
        switch ModelCandidateRules.verb(facts(candidate)) {
        case "Download": await finder.download(candidate)
        case "Bookmark": await setBookmark(candidate, kept: true)
        case "Remove Bookmark": await setBookmark(candidate, kept: false)
        default: break
        }
    }

    /// Add a model by its Hugging Face id or address (`models.manage.add-by-id-or-url`): the engine keeps it as a bookmarked card
    /// filled in from its source and answers its key; that one card is read and spliced into the finder's list. True when it
    /// was added; else `errorMessage` has the engine's words.
    @discardableResult
    func addByAddress(_ typed: String) async -> Bool {
        guard let address = ModelsWindowModel.addAddress(typed) else { return false }
        do {
            let response = try await client.api.addCandidateByAddressApiRecipesCandidatesAddPost(
                body: .json(.init(address: address)))
            switch response {
            case .ok(let done):
                guard let key = try done.body.json.additionalProperties["key"] else {
                    errorMessage = "Could not add \(address): the engine did not name the card it added."
                    return false
                }
                errorMessage = nil
                await finder.splice(bookmarkKey: key)
                return true
            case .unprocessableContent:
                errorMessage = ModelsWindowModel.addRefusal(code: 422, engineWords: nil)
            case .undocumented(let code, let payload):
                errorMessage = ModelsWindowModel.addRefusal(code: code, engineWords: await Self.engineWords(payload.body))
            }
        } catch {
            if let clientError = error as? ClientError, let body = clientError.responseBody {
                errorMessage = ModelsWindowModel.addRefusal(
                    code: clientError.response?.status.code ?? 0, engineWords: await Self.engineWords(body))
            } else {
                errorMessage = "Could not add \(address): \(error.localizedDescription)"
            }
        }
        return false
    }

    /// Press a row's one button: Unload frees the idle models; Delete asks first.
    func press(_ row: ActivityModelEntry) async {
        switch ModelsWindowModel.button(for: row) {
        case "Unload": await unloadIdle()
        case "Delete":
            deleteWarning = nil
            pendingDelete = row
        default: break
        }
    }

    /// A verb pressed on the rows it applies to (`ModelsWindowModel.targets`): Unload once for them all; Delete asks once,
    /// for one row or several.
    func press(_ verb: String, rows: [ActivityModelEntry]) async {
        switch verb {
        case "Unload": if !rows.isEmpty { await unloadIdle() }
        case "Download again": if let row = rows.first { await downloadAgain(row) }
        case "Delete" where rows.count == 1: await press(rows[0])
        case "Delete": deleteWarning = nil; pendingDeletes.removeAll(); pendingDeletes.append(contentsOf: rows)
        default: break
        }
    }

    /// The person said yes to deleting several rows: each in turn. A row a step of the open project uses stops there with
    /// its alert naming the steps (`confirmDelete`); the rows after it are not deleted.
    func confirmDeleteMany() async {
        let rows = pendingDeletes
        pendingDeletes.removeAll()
        for row in rows {
            await confirmDelete(row)
            if pendingDelete != nil { return }
        }
    }

    /// The person said yes to Delete. The first call carries no `confirm`: a model a step of the open project uses comes back 409
    /// naming the steps, which the alert then shows; the second yes sends `confirm=true`.
    func confirmDelete(_ row: ActivityModelEntry) async {
        guard let type = row.modelType, let id = row.modelId else { return }
        let anyway = deleteWarning != nil
        pendingDelete = nil
        deleteWarning = nil
        do {
            let response = try await client.api.deleteModelApiLocalModelsModelTypeModelIdDelete(
                path: .init(modelType: type, modelId: id), query: .init(confirm: anyway ? true : nil))
            switch response {
            case .ok: errorMessage = nil
            case .unprocessableContent: errorMessage = "The Fichero Server would not delete \(row.name)."
            case .undocumented(let code, let payload):
                if code == 409, !anyway, let words = await Self.engineWords(payload.body) {
                    deleteWarning = words
                    pendingDelete = row
                } else {
                    errorMessage = "\(row.name) was not deleted (HTTP \(code))."
                }
            }
        } catch {
            errorMessage = "Could not delete \(row.name): \(error.localizedDescription)"
        }
    }

    private static func engineWords(_ body: HTTPBody?) async -> String? {
        guard let body, let data = try? await Data(collecting: body, upTo: 1 << 16) else { return nil }
        return EngineErrorDetail.message(from: data)
    }

    /// The buttons this store acts on; the window draws no other.
    static func handles(_ button: String) -> Bool { button == "Unload" || button == "Delete" || button == "Download again" }

    /// Unload the models nothing is using. ponytail: the engine has no per-model unload (`models.manage.load-and-unload`).
    private func unloadIdle() async {
        do {
            let freed = try await client.api.unloadIdleModelsApiActivityModelsUnloadIdlePost().ok.body.json.freed ?? []
            notice = ModelsWindowModel.unloadWords(freed: freed)
            errorMessage = nil
        } catch {
            errorMessage = "Could not unload: \(error.localizedDescription)"
        }
    }

    /// An installed model that will not load is fetched again through the one download path, from the card that names it; with
    /// no such card in the last search, the person is told to search for it.
    private func downloadAgain(_ row: ActivityModelEntry) async {
        guard let card = finder.candidates.first(where: { $0.name == row.name }) else {
            errorMessage = "Search for \(row.name) to download it again."
            return
        }
        errorMessage = nil
        await finder.download(card)
    }

    private func setBookmark(_ candidate: Components.Schemas.ModelCandidate, kept: Bool) async {
        guard let key = candidate.bookmarkKey else { return }
        let body = Components.Schemas.BookmarkRequest(key: key)
        do {
            if kept {
                _ = try await client.api.bookmarkCandidateApiRecipesCandidatesBookmarkPost(body: .json(body)).ok
            } else {
                _ = try await client.api.removeCandidateBookmarkApiRecipesCandidatesBookmarkDelete(body: .json(body)).ok
            }
            errorMessage = nil
            await finder.reload()
        } catch {
            errorMessage = "Could not \(kept ? "bookmark" : "remove the bookmark of") \(candidate.name): \(error.localizedDescription)"
        }
    }

    // MARK: - Load, Unload and Run Settings of one model (`models.manage.load-and-unload`, `models.run-settings.per-model`, #6588)

    /// Load one model into memory (`POST /api/activity/models/load`). True once it is held; else `errorMessage` has the engine's words.
    @discardableResult
    func load(_ row: ActivityModelEntry) async -> Bool {
        let body = Components.Schemas.ModelHoldBody(id: row.id)
        do {
            switch try await client.api.loadModelApiActivityModelsLoadPost(.init(body: .json(body))) {
            case .ok(let held): return finishHold(held: try held.body.json.loaded, words: nil, row: row, verb: "load")
            case .notFound(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "load")
            case .conflict(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "load")
            case .unprocessableContent(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "load")
            case .undocumented(let code, _): return finishHold(held: false, words: "HTTP \(code)", row: row, verb: "load")
            }
        } catch {
            return finishHold(held: false, words: error.localizedDescription, row: row, verb: "load")
        }
    }

    /// Unload one model (`POST /api/activity/models/unload`). True once it is let go; else `errorMessage` has the engine's words.
    @discardableResult
    func unload(_ row: ActivityModelEntry) async -> Bool {
        let body = Components.Schemas.ModelHoldBody(id: row.id)
        do {
            switch try await client.api.unloadModelApiActivityModelsUnloadPost(.init(body: .json(body))) {
            case .ok(let held): return finishHold(held: !(try held.body.json.loaded), words: nil, row: row, verb: "unload")
            case .notFound(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "unload")
            case .conflict(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "unload")
            case .unprocessableContent(let refusal):
                return finishHold(held: false, words: try refusal.body.json.detail.sentence, row: row, verb: "unload")
            case .undocumented(let code, _): return finishHold(held: false, words: "HTTP \(code)", row: row, verb: "unload")
            }
        } catch {
            return finishHold(held: false, words: error.localizedDescription, row: row, verb: "unload")
        }
    }

    private func finishHold(held: Bool, words: String?, row: ActivityModelEntry, verb: String) -> Bool {
        errorMessage = held ? nil : "Could not \(verb) \(row.name): \(words ?? "the model is not \(verb == "load" ? "held" : "let go")")"
        return held
    }

    /// One model's run settings, each knob of its kind with its bounds (`GET /api/activity/models/run-settings`); nil with
    /// `errorMessage` set when the engine refuses.
    func runSettings(of row: ActivityModelEntry) async -> Components.Schemas.ModelRunSettingsResponse? {
        do {
            switch try await client.api.getModelRunSettingsApiActivityModelsRunSettingsGet(query: .init(id: row.id)) {
            case .ok(let answer): errorMessage = nil; return try answer.body.json
            case .notFound(let refusal): errorMessage = try refusal.body.json.detail.sentence
            case .unprocessableContent(let refusal): errorMessage = (try? refusal.body.json)?.detail?.description ?? "Validation error"
            case .undocumented(let code, _): errorMessage = "Could not read the run settings (HTTP \(code))"
            }
        } catch {
            errorMessage = "Could not read the run settings of \(row.name): \(error.localizedDescription)"
        }
        return nil
    }

    /// Keep a model's run settings (`PUT /api/activity/models/run-settings`); a null value puts that knob on Auto, so Reset to Auto
    /// sends every knob null. The answer is the settings now kept; nil with `errorMessage` set when the engine refuses.
    func setRunSettings(
        of row: ActivityModelEntry, values: [String: (any Sendable)?]
    ) async -> Components.Schemas.ModelRunSettingsResponse? {
        do {
            let body = Components.Schemas.ModelRunSettingsBody(
                id: row.id, values: .init(additionalProperties: try OpenAPIObjectContainer(unvalidatedValue: values)))
            switch try await client.api.putModelRunSettingsApiActivityModelsRunSettingsPut(.init(body: .json(body))) {
            case .ok(let answer): errorMessage = nil; return try answer.body.json
            case .notFound(let refusal): errorMessage = try refusal.body.json.detail.sentence
            case .unprocessableContent(let refusal): errorMessage = try refusal.body.json.detail.sentence
            case .undocumented(let code, _): errorMessage = "Could not keep the run settings (HTTP \(code))"
            }
        } catch {
            errorMessage = "Could not keep the run settings of \(row.name): \(error.localizedDescription)"
        }
        return nil
    }
}
