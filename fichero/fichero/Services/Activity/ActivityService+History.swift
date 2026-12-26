import FicheroAPIClient
import Foundation

extension ActivityService {
    /// The Activity Monitor's graphs (`GET /api/activity/history`, `activity.window.bottom-panel`, #6588): per minute over the
    /// last `minutes`, pages done and failed, dollars and tokens; pages by where they ran; today's spend by provider.
    func history(minutes: Int = 60) async throws -> ActivityHistoryFigures {
        let response = try await client.api.getActivityHistoryApiActivityHistoryGet(query: .init(minutes: minutes))
        switch response {
        case .ok(let okResponse):
            return ActivityHistoryFigures(try okResponse.body.json)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ActivityServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ActivityServiceError.failure(statusCode: statusCode, payload: payload)
        }
    }
}

/// One project's history, as the panel reads it: the engine's answer without its generated types.
struct ActivityHistoryFigures: Equatable {
    struct Minute: Equatable, Identifiable {
        let start: Date
        var pagesDone = 0
        var pagesFailed = 0
        var spendUsd = 0.0
        var tokens = 0
        var id: Date { start }
    }

    /// One recipe's or one model's own counts, minute by minute, aligned with `minutes`
    /// (`activity.window.graph-on-every-view`); a model's key is its id in the Models tree.
    struct Series: Equatable {
        let key: String
        var pages: [Int]
        var calls: [Int] = []
    }

    var minutes: [Minute] = []
    var byRecipe: [Series] = []
    var byModel: [Series] = []
    /// Pages done in the window by where they ran: "this-mac", "other-mac", "cloud", "cluster".
    var byRuntime: [String: Int] = [:]
    var todaySpendUsd = 0.0
    var todaySpendByProvider: [String: Double] = [:]

    init(minutes: [Minute] = [], byRuntime: [String: Int] = [:], todaySpendUsd: Double = 0,
         todaySpendByProvider: [String: Double] = [:]) {
        self.minutes = minutes
        self.byRuntime = byRuntime
        self.todaySpendUsd = todaySpendUsd
        self.todaySpendByProvider = todaySpendByProvider
    }

    init(_ answer: Components.Schemas.ActivityHistory) {
        minutes = answer.buckets.map {
            Minute(start: $0.start, pagesDone: $0.pagesDone ?? 0, pagesFailed: $0.pagesFailed ?? 0,
                   spendUsd: $0.spendUsd ?? 0, tokens: $0.tokens ?? 0)
        }
        byRuntime = answer.byRuntime?.additionalProperties ?? [:]
        todaySpendUsd = answer.todaySpendUsd ?? 0
        todaySpendByProvider = answer.todaySpendByProvider?.additionalProperties ?? [:]
        byRecipe = (answer.byRecipe ?? []).map { Series(key: $0.key, pages: $0.pages, calls: $0.calls ?? []) }
        byModel = (answer.byModel ?? []).map { Series(key: $0.key, pages: $0.pages, calls: $0.calls ?? []) }
    }
}

extension ActivityService {
    /// The Models tree (`GET /api/activity/models`, `activity.window.models-tree`, #6588): every model used
    /// today, held now or installed on this Mac, and every place set up.
    func models() async throws -> ActivityModelsAnswer {
        switch try await client.api.activityModelsApiActivityModelsGet() {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let trained = body.trained?.map(ActivityModelEntry.Trained.init) ?? []
            return ActivityModelsAnswer(models: (body.models?.map(ActivityModelEntry.init) ?? []) + trained.map(\.row),
                                        places: body.places?.map(ActivityModelEntry.SetUp.init) ?? [],
                                        thisMac: body.thisMac.map(ActivityThisMac.init),
                                        trained: trained)
        case .undocumented(let statusCode, let payload):
            throw await ActivityServiceError.failure(statusCode: statusCode, payload: payload)
        }
    }
}

extension ActivityService {
    /// The Recipes view (`GET /api/activity/recipes`, `activity.window.recipes`, #6588): each recipe with its runs and steps.
    func recipes(days: Int = 30) async throws -> [Components.Schemas.RecipeRow] {
        switch try await client.api.activityRecipesApiActivityRecipesGet(query: .init(days: days)) {
        case .ok(let okResponse):
            return try okResponse.body.json.recipes ?? []
        case .unprocessableContent(let error):
            throw ActivityServiceError.validationError((try? error.body.json)?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ActivityServiceError.failure(statusCode: statusCode, payload: payload)
        }
    }
}

extension ActivityService {
    /// The page in view (`PUT /api/activity/foreground`, `activity.foreground.rank-on-the-row-and-the-pick`, #6442):
    /// this window's set replaces its last one; its pages' waiting jobs go first. Returns how many the engine ranked.
    @discardableResult
    func setForeground(client clientId: String, items: [PageInView.Item]) async throws -> Int {
        let body = Components.Schemas.ForegroundRequest(
            client: clientId, items: items.map { .init(subject: $0.subject, rank: $0.rank) })
        switch try await client.api.putForegroundApiActivityForegroundPut(body: .json(body)) {
        case .ok(let okResponse):
            return try okResponse.body.json.ranked
        case .unprocessableContent(let error):
            throw ActivityServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await ActivityServiceError.failure(statusCode: statusCode, payload: payload)
        }
    }
}

extension ActivityService {
    /// Which documents have work running or failed now (`GET /api/activity/item-states`,
    /// `activity.indicators.one-source`, #7119): document id → "running" or "failed", a folder rolled up from its contents.
    /// Every working indicator reads this one answer.
    func itemStates() async throws -> [String: String] {
        switch try await client.api.getItemStatesApiActivityItemStatesGet() {
        case .ok(let okResponse):
            return try okResponse.body.json.items.additionalProperties.mapValues { $0.rawValue }
        case .undocumented(let statusCode, let payload):
            throw await ActivityServiceError.failure(statusCode: statusCode, payload: payload)
        }
    }
}
