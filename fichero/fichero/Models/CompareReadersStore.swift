import FicheroAPIClient
import Foundation
import Observation

/// Loads the engine's one compare answer for a page (`GET /api/documents/{page_id}/compare-readers`) into `CompareViewModel`, and
/// makes one line's reading the one that counts (`POST /api/segments/{id}/readings/choice`, `wide.compare.pick-per-line`). The
/// engine does the matching and the agreement; this holds the answer and the words when it cannot be had.
@MainActor @Observable
final class CompareReadersStore {
    private let client: FicheroClient
    let pageId: String
    /// The stage whose try is compared (`?try_stage=`): the compare view opens from a try's sample page, so it shows that try.
    let tryStage: String?
    private(set) var model: CompareViewModel?
    private(set) var image: (width: Int, height: Int)?
    /// The image the boxes are drawn on (`frame`): the edited image when the page has saved edits.
    private(set) var frame: Components.Schemas.CompareFrame?
    private(set) var failure: String?
    /// The engine's answer as it came, for a reader of it other than the compare view (the Segments list, #6492).
    private(set) var answer: Components.Schemas.CompareReadersResponse?

    /// The iPhone opens on Overlay, the Mac and iPad side by side.
    private let platform: CompareViewModel.Platform

    init(client: FicheroClient, pageId: String, tryStage: String? = nil, platform: CompareViewModel.Platform) {
        self.client = client
        self.tryStage = tryStage
        self.platform = platform
        self.pageId = pageId
    }

    private var loading: Task<Void, Never>?

    /// Starts the engine's answer in a task the person can stop (rule 7 of "How a score is shown": a wait has a Stop).
    func start() {
        guard loading == nil else { return }
        failure = nil
        loading = Task { await answerOnce() }
    }

    private func answerOnce() async {
        await load()
        loading = nil
    }

    /// Stops the wait: said in words, with Try Again, never a spinner that just goes.
    func stop() {
        loading?.cancel()
        loading = nil
        failure = "Stopped before the readers answered."
    }

    /// True while the first answer is awaited.
    var isWaiting: Bool { model == nil && failure == nil }

    func load() async {
        do {
            switch try await client.api.getCompareReadersApiDocumentsPageIdCompareReadersGet(
                path: .init(pageId: pageId), query: .init(tryStage: tryStage)) {
            case .ok(let success):
                let answer = try success.body.json
                self.answer = answer
                let mode = model?.mode
                model = CompareViewModel(answer: answer, platform: platform)
                if let mode { model?.mode = mode }
                frame = answer.frame
                if let width = answer.imageWidth, let height = answer.imageHeight { image = (width, height) }
                failure = nil
            default:
                failure = "Could not compare the readers on this page."
            }
        } catch {
            if error.isCancellationError { return }
            failure = "Could not compare the readers on this page: \(error.localizedDescription)"
        }
    }

    /// The line's reading by `readerId` becomes the one that counts; the answer is read again. A refusal is said, never dropped.
    func pick(readerId: String, onLine order: Int) async {
        guard let pick = model?.pick(readerId: readerId, onLine: order) else { return }
        do {
            switch try await client.api.chooseSegmentReadingApiSegmentsSegmentIdReadingsChoicePost(
                path: .init(segmentId: pick.segmentId),
                body: .json(.init(kind: "transcription", representationId: pick.representationId,
                                  expectedCountingId: pick.expectedCountingId))) {
            case .ok:
                await load()
            case .undocumented(statusCode: 409, _):
                await load()
                failure = "That line has changed since you looked at it. The readings are shown again."
            default:
                failure = "Could not use that reading."
            }
        } catch {
            if error.isCancellationError { return }
            failure = "Could not use that reading: \(error.localizedDescription)"
        }
    }

    func setOnlyDiffering(_ only: Bool) { model?.onlyDiffering = only }
    func set(mode: CompareViewModel.Mode) { model?.mode = mode }
    func toggle(reader id: String) { model?.toggle(reader: id) }
    func moveHandle(to position: Double) { model?.moveHandle(to: position) }
    func apply(_ command: CompareViewModel.Command) -> CompareViewModel.Outcome? { model?.apply(command) }
}
