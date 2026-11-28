import FicheroAPIClient
import Foundation
import OpenAPIRuntime
import OSLog

private let logger = Logger(subsystem: "app.fichero.fichero", category: "RenditionEditStates")

/// The original and the edited image are two ways the SAME page looks, which
/// is the definition of a rendition — so they belong on the up/down flip the
/// reader already has (Daniel, 2026-09-03: "these should be a rendition so we
/// can easily go back and forth"). Nothing about the node changes, no box
/// moves, and the reader needs no new gesture.
///
/// They are not rows in the `renditions` table: an edit chain is a RECIPE, and
/// the engine renders it on demand at `/api/images/{id}/preview?apply_edits=`.
/// These entries carry an id that says which state they are, and
/// `RenditionService.contentData` renders through that endpoint instead of the
/// rendition-bytes route. Registering a materialised `edited` row server-side
/// is the follow-up; this
/// is the same sequence, sourced from the recipe.
extension DocumentRendition {
    static let editedRole = "edited"
    static let originalRole = "original"
    /// Marks an id as an edit STATE rather than a stored rendition row.
    static let editStatePrefix = "edit:"

    /// `edit:<role>:<documentId>[:<version>]` — document-scoped on purpose: the content
    /// cache is keyed by rendition id alone, so a constant sentinel would
    /// serve one document's edited pixels for another's. The edited state also
    /// carries the chain's version (its `updated_at`, the key the engine's
    /// thumbnail and display are cut by), so every edit is a new id and no
    /// cached bytes of an earlier chain can stand in for it (owner bug 2026-11-28).
    static func editStateId(role: String, documentId: String, version: String? = nil) -> String {
        "\(editStatePrefix)\(role):\(documentId)" + (version.map { ":\($0)" } ?? "")
    }

    /// The chain's version as an id part: its `updated_at` in seconds; nil for a chain that has none.
    static func chainVersion(_ updatedAt: Date?) -> String? {
        updatedAt.map { String($0.timeIntervalSince1970) }
    }

    /// The role encoded in an edit-state id; nil for a real rendition row.
    static func editStateRole(of id: String) -> String? {
        guard id.hasPrefix(editStatePrefix) else { return nil }
        let rest = id.dropFirst(editStatePrefix.count)
        guard let role = rest.split(separator: ":", maxSplits: 1).first, !role.isEmpty else {
            return nil
        }
        return String(role)
    }

    var isEditState: Bool { Self.editStateRole(of: id) != nil }

    /// The two states, given a document's saved operations. Empty when the
    /// document has no edits — there is only one way it looks, and a
    /// one-entry flip strip is noise.
    ///
    /// `existingCount` is how many REAL renditions the engine returned: those
    /// already start at the untouched pixels, so the synthetic "Original" is
    /// added only when it would otherwise be unreachable.
    static func editStates(
        documentId: String,
        operationKinds: [String],
        existingCount: Int,
        version: String? = nil
    ) -> [DocumentRendition] {
        guard !operationKinds.isEmpty else { return [] }
        var states: [DocumentRendition] = []
        if existingCount == 0 {
            states.append(
                DocumentRendition(
                    id: editStateId(role: originalRole, documentId: documentId),
                    documentId: documentId,
                    role: originalRole,
                    path: "",
                    isPrimary: false,
                    pixelWidth: nil,
                    pixelHeight: nil,
                    isMaterialized: true,
                    hasOwnFrame: false,
                    note: "The file as imported, before any edits"
                )
            )
        }
        states.append(
            DocumentRendition(
                id: editStateId(role: editedRole, documentId: documentId, version: version),
                documentId: documentId,
                role: editedRole,
                path: "",
                isPrimary: false,
                pixelWidth: nil,
                pixelHeight: nil,
                isMaterialized: true,
                // Only a step that moves pixels around gives the render a
                // frame of its own; an enhance leaves every box valid. Stated
                // per chain rather than assumed, so OCR overlays stay drawn
                // when they are still true and skip when they are not.
                hasOwnFrame: operationKinds.contains { frameChangingOps.contains($0) },
                note: "\(operationKinds.count) edit step(s) applied"
            )
        )
        return states
    }

    /// Ops that re-frame the image, so a box normalised to the node's frame no
    /// longer lands where it did. This MUST mirror every pixel-moving op the engine
    /// defines (`fichero-server/.../ingest/image_editing.py`): if one is missing,
    /// an edited page built from only that op computes `hasOwnFrame: false`, the
    /// overlay frame-gate opens, and highlights / region boxes / OCR readings all
    /// draw over re-framed pixels — "the boxes end up in the wrong spot" (CD
    /// 2026-09-16). Flips and auto-crop were missing; a flip mirrors x→1−x−w so
    /// edge words are maximally wrong while centred ones look fine.
    /// Tracked (#4681): make the ENGINE stamp `frame_status` per rendition and read
    /// that one field instead of hand-maintaining this list, which is a client-side
    /// copy of engine knowledge that goes stale silently
    /// (spec reader-overlay-frame-identity).
    static let frameChangingOps: Set<String> = [
        "crop", "auto_crop_border",
        "rotate", "straighten",
        "flip_horizontal", "flip_vertical",
        // auto_deskew rotates by a detected angle through the SAME dispatch
        // branch as rotate/straighten (media/image_ops.py:253-254) — it is
        // produced by workflows/tools/deskew_images.py and was missing here,
        // the flip bug (CD 2026-09-16) one op over: a deskewed page reported
        // hasOwnFrame:false and overlays drew on the rotated pixels.
        "auto_deskew"
    ]
}

extension RenditionService {
    /// `items` plus this document's edit states, if it has a saved chain.
    func appendingEditStates(
        to items: [DocumentRendition],
        documentId: String
    ) async -> [DocumentRendition] {
        let (kinds, version) = await savedOperations(documentId: documentId)
        let states = DocumentRendition.editStates(
            documentId: documentId,
            operationKinds: kinds,
            existingCount: items.count,
            version: version
        )
        guard !states.isEmpty else { return items }
        // Original first, then whatever the engine staged, then Edited last:
        // the flip runs from least to most processed, and `preferredRendition`
        // lands the reader on Edited.
        let original = states.filter { $0.role == DocumentRendition.originalRole }
        let edited = states.filter { $0.role == DocumentRendition.editedRole }
        return original + items + edited
    }

    /// The `op` names in the document's saved edit chain, in order, and the chain's version.
    private func savedOperations(documentId: String) async -> ([String], String?) {
        do {
            let response = try await client.api
                .getEditChainApiImagesDocumentIdEditsGet(path: .init(documentId: documentId))
                .ok.body.json
            // The same decode the editor uses — one bridge from the free-form
            // op payload to typed ops, not a second hand-rolled one.
            let chain = try ImageEditingService.chain(from: response)
            return (chain.operations.map(\.opKind), DocumentRendition.chainVersion(chain.updatedAt))
        } catch {
            // A document with no chain is the common case and the endpoint
            // answers it with an empty chain, so anything thrown here is a
            // real fault worth naming — not a state to guess at.
            logger.error(
                "Edit chain unavailable for \(documentId); flipping original↔edited is off: \(String(describing: error))"
            )
            return ([], nil)
        }
    }

    /// One edit state's pixels, rendered from the chain by the engine.
    func editStateContent(documentId: String, role: String) async throws -> Data {
        let response = try await client.api.previewImageApiImagesDocumentIdPreviewGet(.init(
            path: .init(documentId: documentId),
            query: .init(applyEdits: role == DocumentRendition.editedRole, page: 1)
        ))
        switch response {
        case .ok(let okResponse):
            let body: OpenAPIRuntime.HTTPBody
            switch okResponse.body {
            case .png(let png): body = png
            case .jpeg(let jpeg): body = jpeg
            }
            return try await Data(collecting: body, upTo: 128 * 1024 * 1024)
        default:
            throw RenditionServiceError.contentUnavailable(
                renditionId: DocumentRendition.editStateId(role: role, documentId: documentId)
            )
        }
    }
}
