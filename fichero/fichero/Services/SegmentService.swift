import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime

/// SegmentService using the generated OpenAPI client (source-model App slice A,
/// #4954). A plain transport wrapper, shaped like `EntityService`/
/// `ArtifactService.getArtifact` — exhaustive switch on the typed response,
/// map to an app model, no hand-rolled URL. Holds NO cache: `SegmentStore` is
/// the single owner (`source.app.one-segment-store`) and the only caller of
/// this service.
@MainActor
@Observable
final class SegmentService {
    // internal (not private), matching `EntityService.client`: a future
    // `SegmentService+*.swift` concern extension can reach it directly.
    let client: FicheroClient

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    /// The segments (and their passes) of one source page, whether they
    /// still live in today's `Artifact.ocr_geometry` blocks or, once slice 3
    /// lands, real `Segment` records — the caller cannot tell which
    /// (`source.seam.read-either-store`).
    func listDocumentSegments(
        documentId: String,
        artifactId: String? = nil,
        passId: String? = nil,
        kind: String? = nil
    ) async throws -> (passes: [SegmentPassValue], segments: [Segment]) {
        let response = try await client.api.listDocumentSegmentsApiSegmentsDocumentDocIdGet(
            path: .init(docId: documentId),
            query: .init(artifactId: artifactId, passId: passId, kind: kind)
        )

        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return (
                passes: body.passes.map { SegmentPassValue(generated: $0) },
                segments: body.segments.map { Segment(generated: $0) }
            )
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw SegmentServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The page's live segments' boxes in a rendition's pixels (#6420), for the Preview to draw on the rendition it shows.
    /// `followed` false means the engine does not know where the rendition sits on the photograph: no boxes, and `note` says why.
    func segmentBoxes(documentId: String, renditionId: String) async throws -> SegmentBoxesOnRendition {
        let response = try await client.api.segmentsOnARenditionApiSegmentsDocumentDocIdOnRenditionRenditionIdGet(
            path: .init(docId: documentId, renditionId: renditionId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return SegmentBoxesOnRendition(
                followed: body.followed, note: body.note, size: body.imageWidth.flatMap { width in
                    body.imageHeight.map { CGSize(width: width, height: $0) }
                }, boxes: body.boxes?.additionalProperties ?? [:]
            )
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw SegmentServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// ONE segment as it is now, resolved through forwarding (merge, split, or
    /// deleted-then-restored) when the id is no longer live
    /// (`source.segment.forwarding`).
    ///
    /// Added for `source.app.segment-events-patch-in-place`: a change event names
    /// the segments that changed, and replacing exactly those rows needs a
    /// per-segment read. Re-reading the whole document instead is the wholesale
    /// reload that behaviour exists to forbid.
    ///
    /// Returns nil for 422 — the id named something this build cannot resolve
    /// (a provisional id, or a row that is gone with no forwarding trail). A
    /// missing row is not an error the caller can act on: the store drops that
    /// segment rather than holding a stale copy.
    func segment(id: String) async throws -> Segment? {
        let response = try await client.api.getSegmentApiSegmentsSegmentIdGet(
            path: .init(segmentId: id)
        )

        switch response {
        case .ok(let okResponse):
            return Segment(generated: try okResponse.body.json.segment)
        case .unprocessableContent:
            return nil
        case .undocumented(404, _):
            return nil  // the engine answers a deleted segment with 404
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}

extension SegmentService {
    /// Each segment's RESOLVED direction on one page, from the page text's blocks (#5199): what the
    /// on-image labels lay out in. Empty when the page has no text of its own.
    func lineDirections(documentId: String) async throws -> [String: String] {
        let response = try await client.api.getDocumentTextApiSegmentsDocumentDocumentIdTextGet(
            path: .init(documentId: documentId)
        )
        guard case .ok(let okResponse) = response else { return [:] }
        return SegmentLabel.directions(from: try okResponse.body.json)
    }

    /// Every reading of one segment and which counts per kind, WITH its basis (the Inspector's Text
    /// section). Nil for 422: an id this build cannot resolve has no readings to show.
    func readings(segmentId: String) async throws -> InspectorText? {
        let response = try await client.api.listSegmentReadingsApiSegmentsSegmentIdReadingsGet(
            path: .init(segmentId: segmentId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let all = body.items.map {
                InspectorText.Reading(
                    id: $0.id, kind: $0.kind, content: $0.content, maker: $0.provenanceKind.rawValue,
                    author: $0.createdBy, guideline: $0.guideline, pairId: $0.pairId, pairRole: $0.pairRole,
                    correctsId: $0.correctsRepresentationId, level: $0.level,
                    machineConfidence: $0.machineConfidence, readFromRenditionId: $0.readFromRenditionId,
                    producerModel: $0.producerModel, producerProvider: $0.producerProvider,
                    producerRunId: $0.producerRunId, producerStep: $0.producerStep, createdAt: $0.createdAt,
                    provisional: $0.provisional, derivedFromArtifactId: $0.derivedFromArtifactId,
                    derivedFromId: $0.derivedFromRepresentationId,
                    bands: $0.bands.map(ReaderConfidenceBands.init)
                )
            }
            let counting = body.counting.additionalProperties.mapValues {
                InspectorText.Counting(readingId: $0.representationId, why: .init(basis: $0.basis?.rawValue))
            }
            let readings = InspectorText.hidingProvisionalTwins(
                all, keeping: Set(counting.values.compactMap(\.readingId))
            )
            return InspectorText(
                readings: readings,
                retracted: Set(body.items.filter { $0.retracted == true }.map(\.id)),
                counting: counting
            )
        case .unprocessableContent:
            return nil
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Correct This Line (#5499, `source.reading.correct-a-line`): the line and its new text, nothing more. The
    /// engine works out the reading it corrects and records a person's reading. `expectedCountingId` is the
    /// reading the person saw; when another counts now the engine refuses (409) and nothing is written.
    /// Returns the new reading's id.
    func correctLine(segmentId: String, text: String, expectedCountingId: String?) async throws -> String? {
        try await correctLine(segmentId: segmentId, text: text, expectedCountingId: expectedCountingId, proposedBy: nil).readingId
    }

    /// The new reading and the audit rows the correction wrote (`X-Fichero-Audit-Ids`), for ⌘Z.
    struct CorrectedLine: Equatable {
        let readingId: String?
        let auditIds: [String]
    }

    /// A correction with its origin (#8492): `proposedBy` names the readers whose candidate the person chose from the
    /// disagreement popover (nil: typed). Answers the audit rows too, so the pick is one undo step.
    func correctLine(
        segmentId: String, text: String, expectedCountingId: String?, proposedBy: [String]?
    ) async throws -> CorrectedLine {
        let response = try await client.api.correctSegmentLineApiSegmentsSegmentIdCorrectPost(
            path: .init(segmentId: segmentId),
            body: .json(.init(text: text, expectedCountingId: expectedCountingId, proposedBy: proposedBy))
        )
        switch response {
        case .ok(let okResponse):
            let ids = (okResponse.headers.xFicheroAuditIds ?? "").split(separator: ",").map(String.init)
            return CorrectedLine(readingId: try okResponse.body.json.id, auditIds: ids)
        case .unprocessableContent:
            throw SegmentServiceError.serverError("Fichero Server could not take that text for this line.")
        case .undocumented(let statusCode, let payload):
            if statusCode == 409 { throw SegmentServiceError.serverError("Another reading of this line counts now.") }
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}

extension SegmentService {
    /// The file an imported pass was read from, exactly as it arrived (#5149, the Making section's
    /// Show Original). Nil for 404 -- a pass not made from a kept file.
    func original(passId: String) async throws -> PassOriginal? {
        let response = try await client.api.getPassOriginalApiSegmentsPassesPassIdOriginalGet(
            path: .init(passId: passId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            guard let bytes = Data(base64Encoded: body.contentBase64) else {
                throw SegmentServiceError.serverError("the original's bytes did not decode")
            }
            return PassOriginal(
                fileName: body.fileName, importFormat: body.importFormat, mediaType: body.mediaType, bytes: bytes
            )
        case .undocumented(404, _):
            return nil
        case .unprocessableContent:
            return nil
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}

extension SegmentService {
    /// What is wrong with a page's segments before an export (`segment-editor.validate-before-export`): a read, nothing
    /// written; empty when there is nothing to fix.
    func problems(documentId: String) async throws -> [Components.Schemas.SegmentProblem] {
        let response = try await client.api.validateDocumentSegmentsApiSegmentsDocumentDocIdValidateGet(
            path: .init(docId: documentId)
        )
        switch response {
        case .ok(let okResponse): return try okResponse.body.json.problems
        case .unprocessableContent: throw SegmentServiceError.serverError("the page could not be checked")
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The page's doubtful lines, least sure first (`segment-editor.low-confidence-lens`): the ids of the lines something
    /// measured or found wrong, in the engine's order. A read.
    func doubtfulLines(documentId: String) async throws -> [String] {
        let response = try await client.api.doubtfulLinesApiSegmentsDocumentDocIdDoubtfulGet(path: .init(docId: documentId))
        switch response {
        case .ok(let okResponse): return try okResponse.body.json.lines.filter { $0.confidence != nil }.map(\.segmentId)
        case .unprocessableContent: throw SegmentServiceError.serverError("the page's lines could not be read")
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// What Simplify would make of `segmentIds` at `tolerance` image pixels, written nowhere (`segment-editor.vertices`):
    /// the paths the Shape popover's slider draws live. A shape the tolerance would not change is left out.
    func simplifyPreview(documentId: String, segmentIds: [String], tolerance: Double) async throws -> [[[Double]]] {
        let response = try await client.api.previewSimplifySegmentsApiSegmentsDocumentDocIdSimplifyPreviewGet(
            path: .init(docId: documentId), query: .init(segmentIds: segmentIds, tolerance: tolerance)
        )
        switch response {
        case .ok(let okResponse):
            let shapes = try okResponse.body.json.shapes
            return SimplifyRelease.paths(polygons: shapes.map(\.polygon), baselines: shapes.map(\.baseline))
        case .unprocessableContent: throw SegmentServiceError.serverError("the shapes could not be simplified")
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The rows Join Lines in the Same Row would join, written nowhere (`segment-editor.join-rows-says-what-it-will-do`):
    /// each row's line ids (the kept line first) and how many lines no row holds. `segmentIds` nil: the whole page.
    func joinRowsPreview(documentId: String, segmentIds: [String]?) async throws -> (rows: [[String]], leftAlone: Int) {
        let response = try await client.api.previewJoinRowsApiSegmentsDocumentDocIdJoinRowsPreviewGet(
            path: .init(docId: documentId), query: .init(segmentIds: segmentIds)
        )
        switch response {
        case .ok(let okResponse):
            let preview = try okResponse.body.json
            return (preview.groups.map(\.segmentIds), preview.leftAlone.count)
        case .unprocessableContent: throw SegmentServiceError.serverError("the rows could not be found")
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The language, script, direction and encoding the engine resolves for ONE segment, each with
    /// where it came from (#5158; `GET /api/source-settings/resolve`). Empty for an id it cannot find.
    func resolvedSettings(segmentId: String) async throws -> [InspectorLanguage.Setting] {
        try await resolvedSettings(query: .init(segmentId: segmentId))
    }

    /// Every selected line's resolved settings in ONE read (`POST /api/source-settings/resolve-many`, #6082), in the order
    /// asked; a line the engine could not find has none. One request, not one per line.
    func resolvedSettings(segmentIds: [String]) async throws -> [[InspectorLanguage.Setting]] {
        guard !segmentIds.isEmpty else { return [] }
        let response = try await client.api.resolveManyApiSourceSettingsResolveManyPost(
            body: .json(.init(segmentIds: segmentIds))
        )
        switch response {
        case .ok(let okResponse):
            let bySegment = Dictionary(
                try okResponse.body.json.items.map { item in
                    (item.segmentId, item.settings.map {
                        InspectorLanguage.Setting(
                            key: $0.key, value: $0.value, status: $0.status, source: $0.source, basis: $0.basis, level: $0.level
                        )
                    })
                },
                uniquingKeysWith: { first, _ in first }
            )
            return segmentIds.map { bySegment[$0] ?? [] }
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        case .unprocessableContent:
            return segmentIds.map { _ in [] }
        }
    }

    /// The Inspector's form rows for the selection, as the engine words them (`GET /api/segments/inspect`);
    /// nil when the engine knows none of the ids.
    func inspectForm(segmentIds: [String]) async throws -> InspectorForm? {
        guard !segmentIds.isEmpty else { return nil }
        let response = try await client.api.inspectSegmentsApiSegmentsInspectGet(query: .init(segmentIds: segmentIds))
        switch response {
        case .ok(let okResponse): return InspectorForm(try okResponse.body.json)
        case .undocumented(404, _), .unprocessableContent: return nil
        case .undocumented(let statusCode, let payload): throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The same for a source -- a folder, document or page -- with no segment (the Inspector's Direction row).
    func resolvedSettings(documentId: String) async throws -> [InspectorLanguage.Setting] {
        try await resolvedSettings(query: .init(documentId: documentId))
    }

    private func resolvedSettings(
        query: Operations.ResolveSourceSettingsApiSourceSettingsResolveGet.Input.Query
    ) async throws -> [InspectorLanguage.Setting] {
        let response = try await client.api.resolveSourceSettingsApiSourceSettingsResolveGet(query: query)
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.settings.map {
                InspectorLanguage.Setting(
                    key: $0.key, value: $0.value, status: $0.status, source: $0.source, basis: $0.basis, level: $0.level
                )
            }
        case .undocumented(404, _), .unprocessableContent:
            return []
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}

/// A kept original: its bytes as they arrived, and what to call it.
struct PassOriginal: Equatable {
    let fileName: String?
    let importFormat: String?
    let mediaType: String
    let bytes: Data

    /// For reading on screen: UTF-8 when it is, else Latin-1 (which decodes any byte), so a file in
    /// another encoding is still shown rather than refused.
    var text: String {
        String(data: bytes, encoding: .utf8) ?? String(data: bytes, encoding: .isoLatin1) ?? ""
    }
}

enum SegmentServiceError: Error, LocalizedError {
    case unexpectedResponse(Int)
    case serverError(String)
    /// The engine's own sentence for a status the client did not document (#3931).
    case refused(String)

    /// The error for an undocumented status: the engine's `detail` when it gave one, else the status alone.
    /// A 404 keeps its status, so `isNotFound` still reads it.
    static func refused(_ statusCode: Int, _ payload: UndocumentedPayload) async -> SegmentServiceError {
        guard statusCode != 404, let words = await EngineErrorDetail.message(from: payload) else {
            return .unexpectedResponse(statusCode)
        }
        return .refused(words)
    }

    /// True for the engine's 404 on `segmentBoxes`: the page has no such rendition, so there is nothing to map.
    var isNotFound: Bool {
        if case .unexpectedResponse(404) = self { return true }
        return false
    }

    var errorDescription: String? {
        switch self {
        case .unexpectedResponse(let code):
            return "Unexpected response from segment service (status: \(code))"
        case .serverError(let message):
            return "Server error: \(message)"
        case .refused(let reason):
            return reason
        }
    }
}

/// What `segmentBoxes` answers: segment id to its [x, y, w, h] in the rendition's pixels.
struct SegmentBoxesOnRendition: Equatable {
    let followed: Bool
    let note: String?
    let size: CGSize?
    let boxes: [String: [Double]]
}
