import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

// x/y/z/w/h/d mirror the geometry schema field names.
// swiftlint:disable identifier_name

/// One item's saved position on a folder's 2D / 3D canvas.
///
/// Small display model mirroring the generated `Components.Schemas.CanvasLayout`
/// schema. The store is the only thing that maps this to/from the generated
/// schemas; Slice 3 (2D wiring) and Slice 4 (RealityKit) read these values and
/// never touch the OpenAPI types directly.
struct CanvasItemLayout: Identifiable, Hashable, Codable {
    /// The library item (document / entity / node) this position belongs to.
    var itemId: String
    var x: Double
    var y: Double
    var z: Double
    var w: Double?
    var h: Double?
    var d: Double?
    var angle: Double
    var zIndex: Int
    var style: String?

    /// Stable identity for SwiftUI: one layout row per item per folder.
    var id: String { itemId }

    init(
        itemId: String,
        x: Double = 0,
        y: Double = 0,
        z: Double = 0,
        w: Double? = nil,
        h: Double? = nil,
        d: Double? = nil,
        angle: Double = 0,
        zIndex: Int = 0,
        style: String? = nil
    ) {
        self.itemId = itemId
        self.x = x
        self.y = y
        self.z = z
        self.w = w
        self.h = h
        self.d = d
        self.angle = angle
        self.zIndex = zIndex
        self.style = style
    }
}
// swiftlint:enable identifier_name

extension CanvasItemLayout {
    /// Map a generated `CanvasLayout` (typed PUT response row) onto the display
    /// model, defaulting the schema's optional-with-default numerics.
    init(schema: Components.Schemas.CanvasLayout) {
        self.init(
            itemId: schema.itemId,
            x: schema.x ?? 0,
            y: schema.y ?? 0,
            z: schema.z ?? 0,
            w: schema.w,
            h: schema.h,
            d: schema.d,
            angle: schema.angle ?? 0,
            zIndex: schema.zIndex ?? 0,
            style: schema.style
        )
    }

    /// Project the display model onto a `CanvasLayoutItem` for the save body.
    var asSaveItem: Components.Schemas.CanvasLayoutItem {
        Components.Schemas.CanvasLayoutItem(
            itemId: itemId,
            x: x,
            y: y,
            z: z,
            w: w,
            h: h,
            d: d,
            angle: angle,
            zIndex: zIndex,
            style: style
        )
    }
}

/// Observable domain store for per-folder canvas layouts (#2293 / #3082).
///
/// The single endpoint accessor for canvas item-position data. A view never
/// holds raw `@State` position arrays or calls the generated client directly:
/// it observes `layout(for:)`, `isLoading`, `isSaving`, and `loadError`, and
/// dispatches the named actions below. Mirrors `SearchStore` (#1903) — the
/// `@MainActor @Observable` domain-store shape — and the live untyped-envelope
/// decode idiom used by the existing OpenAPI service wrappers.
///
/// **One instance per library** (owned by `LibraryReference`), shared across
/// that library's windows AND both the 2D and future 3D renderers — so moving
/// an item in one window moves it in the other. Rows are cached **per
/// `scopeId`** (`layouts[scopeId]`, the folder id or `wholeLibraryRoomId`) so
/// two windows on different folders never clobber each other's layout (#3082).
@MainActor
@Observable
final class CanvasLayoutStore {
    // ─── Published domain state (views read these via `layout(for:)`) ───
    /// scopeId → its saved layout rows. Not `private(set)`: the change-stream
    /// extension and tests splice rows in place (mirrors `DocumentStore`'s
    /// internal collections). Views MUST read through `layout(for:)`.
    var layouts: [String: [CanvasItemLayout]] = [:]
    private(set) var isLoading = false
    private(set) var isSaving = false
    private(set) var loadError: String?

    /// Scopes with an in-flight load — makes `loadLayout` idempotent per scope
    /// so a re-appear / resync doesn't stack duplicate fetches (#3082).
    private var loadingScopes: Set<String> = []

    /// Trailing-reload coalescer for the `ObservableDomainStore` substrate
    /// (#1995): a burst of `canvas.*` events fires one reload, not one-per-event.
    let reloadDebouncer = ReloadDebouncer()

    // ─── Transport: the EXISTING generated client, unchanged ───
    let client: FicheroClient
    /// The actions door a step's save goes through (`saveLayout(folderId:items:step:)`); nil where no
    /// window can undo (previews, tests of the plain save).
    let actions: ActionsService?
    private let log = Logger(subsystem: "app.fichero.fichero", category: "CanvasLayoutStore")

    init(client: FicheroClient, actions: ActionsService? = nil) {
        self.client = client
        self.actions = actions
    }

    /// The saved layout rows for `scopeId` (empty until loaded). The one read
    /// path for views — reading `layouts` here makes SwiftUI observe it.
    func layout(for scopeId: String) -> [CanvasItemLayout] {
        layouts[scopeId] ?? []
    }

    /// Whether `scopeId`'s layout has loaded (an empty layout counts). A canvas waits for this
    /// before drawing, so its first frame shows the saved places (#5629).
    func hasLoaded(_ scopeId: String) -> Bool {
        layouts[scopeId] != nil
    }

    /// JSON decoder mapping backend snake_case keys onto the camelCase
    /// `CanvasItemLayout` properties.
    private static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return decoder
    }()

    private static let encoder = JSONEncoder()

    // MARK: - Named actions

    /// Load the saved layout for `folderId` into `layouts[folderId]`. Idempotent
    /// per scope: a concurrent load of the same scope is skipped.
    func loadLayout(folderId: String) async {
        guard !loadingScopes.contains(folderId) else { return }
        loadingScopes.insert(folderId)
        isLoading = true
        loadError = nil
        defer {
            loadingScopes.remove(folderId)
            isLoading = !loadingScopes.isEmpty
        }
        do {
            let response = try await client.api
                .getFolderCanvasLayoutApiCanvasFoldersFolderIdCanvasLayoutGet(
                    path: .init(folderId: folderId)
                )
            switch response {
            case .ok(let okResponse):
                let items = try okResponse.body.json.items
                layouts[folderId] = items.compactMap(Self.decode)
                log.info("Loaded \(self.layouts[folderId]?.count ?? 0, privacy: .public) canvas items")
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                loadError = detail?.detail?.description ?? "Validation error"
                layouts[folderId] = []
            case .undocumented(let code, _):
                loadError = "Unexpected response (\(code))"
                layouts[folderId] = []
            }
        } catch {
            if error.isCancellationError { return }   // superseded — keep current layout, no log
            loadError = error.localizedDescription
            layouts[folderId] = []
            log.error("Canvas layout load failed: \(error.localizedDescription)")
        }
    }

    /// Monotonic save counter per folder, so a slow response cannot overwrite a
    /// newer local value (#4410).
    ///
    /// Two quick drags produce two in-flight saves. Without this the FIRST
    /// server echo to arrive wins, and the later position — the one the user
    /// ended on — loses. Each save records its number and applies its echo only
    /// while it is still the newest.
    private var saveSequence: [String: Int] = [:]

    /// Persist `items` as `folderId`'s layout. Returns `true` on success.
    ///
    /// **Publishes optimistically** (#4410). `layouts[folderId]` takes the local
    /// value BEFORE the network call, not after the response.
    ///
    /// It used to assign only from the server echo, which left the store
    /// holding the PRE-DRAG position for the whole round trip. Every reader in
    /// that window saw a stale layout; the one that showed was a reconcile
    /// triggered by an unrelated `@State` change, which repainted a just-moved
    /// card back where it started. Fixing that reader's ordering would have
    /// left the store lying to the others — the write went out and the local
    /// model never heard about it.
    ///
    /// The echo still RECONCILES when it lands: the server may legitimately
    /// return something different (clamping, snapping, another client's edit),
    /// so it is applied rather than assumed to match.
    @discardableResult
    func saveLayout(folderId: String, items: [CanvasItemLayout]) async -> Bool {
        isSaving = true
        loadError = nil
        defer { isSaving = false }

        let sequence = (saveSequence[folderId] ?? 0) + 1
        saveSequence[folderId] = sequence
        let previous = layouts[folderId]
        // The invariant: after this line the store reads the NEW position, and
        // it happens before any `await`. A reconcile at any moment from here on
        // sees where the item actually is.
        layouts[folderId] = items

        let body = Components.Schemas.CanvasLayoutSaveRequest(items: items.map(\.asSaveItem))
        do {
            let response = try await client.api
                .saveFolderCanvasLayoutApiCanvasFoldersFolderIdCanvasLayoutPut(
                    path: .init(folderId: folderId),
                    body: .json(body)
                )
            switch response {
            case .ok(let okResponse):
                // Reconcile, but only while this is still the newest save — a
                // slower earlier response must not overwrite a later drag.
                let json = try okResponse.body.json
                let echoed = json.items.map(CanvasItemLayout.init(schema:))
                if saveSequence[folderId] == sequence {
                    layouts[folderId] = echoed
                }
                // A 200 can still leave cards unsaved: the engine skips an id it cannot place. That
                // was read as success, so every card snapped back with no word said (#5301).
                if let skipped = json.skipped, !skipped.isEmpty {
                    loadError = skipped.count == 1
                        ? "A card could not be placed."
                        : "\(skipped.count) cards could not be placed."
                    log.error("Canvas layout skipped \(skipped.map(\.itemId).joined(separator: ", "), privacy: .public)")
                    return false
                }
                log.info("Saved \(echoed.count, privacy: .public) canvas items")
                return true
            case .unprocessableContent(let error):
                let detail = try? error.body.json
                rollBack(folderId: folderId, to: previous, sequence: sequence)
                loadError = detail?.detail?.description ?? "Validation error"
                return false
            case .undocumented(let code, _):
                rollBack(folderId: folderId, to: previous, sequence: sequence)
                loadError = "Unexpected response (\(code))"
                return false
            }
        } catch {
            // Superseded by a newer save: do NOT roll back. A newer optimistic
            // value is already in the store and rolling back would fight it.
            if error.isCancellationError { return false }
            rollBack(folderId: folderId, to: previous, sequence: sequence)
            loadError = error.localizedDescription
            log.error("Canvas layout save failed: \(error.localizedDescription)")
            return false
        }
    }

    /// The same save as `saveLayout(folderId:items:)`, sent as the audited `canvas.layout.save` and registered
    /// as ONE step on the window's stack named `step.name` (`undo.one-path.no-local-closures`, #7254). Undo and
    /// Redo take the audit row back through the engine and read the board's rows again. Publishes optimistically
    /// and rolls back on a failure, as the plain save does.
    @discardableResult
    func saveLayout(folderId: String, items: [CanvasItemLayout], step: CanvasLayoutStep) async -> Bool {
        guard let actions else {
            loadError = "This board cannot record a step: no actions service."
            return false
        }
        isSaving = true
        loadError = nil
        defer { isSaving = false }

        let sequence = (saveSequence[folderId] ?? 0) + 1
        saveSequence[folderId] = sequence
        let previous = layouts[folderId]
        layouts[folderId] = items
        do {
            let result = try await UndoableChange.invoke(
                CanvasLayoutSaveAction.name,
                params: CanvasLayoutSaveAction(folderId: folderId, items: items.map(\.asSaveItem)),
                named: step.name, service: actions, steps: step.steps,
                afterEach: { [weak self] in await self?.loadLayout(folderId: folderId) }
            )
            if let skipped = result.resultListCounts["skipped"], skipped > 0 {
                loadError = skipped == 1 ? "A card could not be placed." : "\(skipped) cards could not be placed."
                log.error("Canvas layout skipped \(skipped, privacy: .public) card(s)")
                rollBack(folderId: folderId, to: previous, sequence: sequence)
                return false
            }
            return true
        } catch {
            if error.isCancellationError { return false }
            rollBack(folderId: folderId, to: previous, sequence: sequence)
            loadError = error.localizedDescription
            log.error("Canvas layout step save failed: \(error.localizedDescription)")
            return false
        }
    }

    /// Undo an optimistic publish that did not persist (#4410).
    ///
    /// LOUD by construction: every caller sets `loadError` alongside, so the
    /// item visibly returns AND the reason is on screen. An optimistic value
    /// left sitting there would look saved and silently disagree with the
    /// server — the silent-fallback rule, applied to layout.
    ///
    /// Skipped when a newer save has started: that save owns the store now, and
    /// restoring this one's `previous` would drag the card back from under it.
    private func rollBack(folderId: String, to previous: [CanvasItemLayout]?, sequence: Int) {
        guard saveSequence[folderId] == sequence else { return }
        if let previous {
            layouts[folderId] = previous
        } else {
            layouts[folderId] = nil
        }
    }

    /// Decode a single untyped envelope item into a `CanvasItemLayout`. Returns
    /// `nil` for any malformed row so one bad item can't drop the whole layout.
    private static func decode(_ container: OpenAPIValueContainer) -> CanvasItemLayout? {
        guard let data = try? encoder.encode(container) else { return nil }
        return try? decoder.decode(CanvasItemLayout.self, from: data)
    }
}

/// Swift 6 requires this (main-actor-isolated) Sendable conformance to live in
/// the type's own file; the +ChangeStream extension's `ObservableDomainStore`
/// conformance implies it. The class's `@MainActor` isolation is what makes it
/// true — nothing is unchecked here.
extension CanvasLayoutStore: Sendable {}

/// How a board's save is named on the window's undo stack: "Move", "Move 3 Cards", "Resize".
struct CanvasLayoutStep {
    let name: String
    let steps: WindowSteps?

    /// A move of one card is "Move"; of several, "Move 3 Cards".
    static func moveName(cards: Int) -> String { cards == 1 ? "Move" : "Move \(cards) Cards" }
}
