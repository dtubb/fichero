import FicheroAPIClient
import Foundation

// MARK: - Generated schema → app model
//
// ONE mapping (2026-09-03). There used to be three ways an annotation could
// become a `DocumentAnnotation`:
//
//   1. an `annotation(from:)` overload taking the generated loose value
//      container, which serialized a loose
//      container back to JSON and ran it through the hand-written
//      `DocumentAnnotation.init(from:)`. It had NO callers.
//   2. `annotation(from:)` taking the generated row.
//   3. `folderAnnotation(from:)` — a verbatim copy of (2) with one guard
//      changed.
//
// That shape is what shipped the 2026-08-23 regression `AnnotationService`
// still carries a comment about: the engine moved to a typed anchor and the
// hand-written decoder, invisible to the OpenAPI regen, kept reading the
// retired field. Annotations were written with anchors and read back without
// them, and every symptom was a valid nil.
//
// The copy-paste pair had already drifted the same way, quietly: `pageIndex`
// was mapped in (2) and dropped in (3), so a folder-scoped annotation lost
// its page index on every read.
//
// Now the scope guard is the ONLY difference between the two entry points,
// and every field is mapped in one place. A new field on the generated schema
// is added there or not at all.
//
// #4990 adds a SECOND generated shape for the same row: reads answer
// `AnnotationRead` (the annotation plus where its anchor points now) while
// create and delete still answer the plain `Annotation`. That is two wire
// types for one mapping, and the whole point of this file is that there is
// only ever one mapping. So both conform to `AnnotationWireRow` below and
// `mapped` takes the protocol: the field list stays in one place, and a new
// field is still added there or not at all.

/// The fields an annotation arrives with, whichever read shape carried it.
///
/// `AnnotationRead` is `Annotation` plus `resolvedAnchor`, so it satisfies
/// this as generated. The plain `Annotation` has no such field and answers
/// nil for it below: create and delete return a row and nothing has resolved
/// it, which is exactly what nil means on `DocumentAnnotation.resolvedAnchor`.
protocol AnnotationWireRow {
    var id: String? { get }
    var documentId: String? { get }
    var pageId: String? { get }
    var folderId: String? { get }
    var pageIndex: Int? { get }
    var pageLabel: String? { get }
    var charStart: Int? { get }
    var charEnd: Int? { get }
    var anchor: Components.Schemas.SourceAnchorOutput? { get }
    var kind: Components.Schemas.AnnotationKind { get }
    var text: String? { get }
    var rating: Int? { get }
    var color: String? { get }
    var tags: [String]? { get }
    var linkedClaimIds: [String]? { get }
    var linkedEntityIds: [String]? { get }
    var linkedNoteIds: [String]? { get }
    var createdBy: String? { get }
    var createdAt: Date? { get }
    var updatedAt: Date? { get }
    /// Where `anchor` points now (#4990); nil on the shapes that never carry it.
    var resolvedAnchor: Components.Schemas.ResolvedAnchor? { get }
    /// True when the engine flagged the mark's offsets as stale (`metadata.reanchor`, #8405).
    var reanchorFlagged: Bool { get }
}

extension Components.Schemas.Annotation: AnnotationWireRow {
    var resolvedAnchor: Components.Schemas.ResolvedAnchor? { nil }
    var reanchorFlagged: Bool { metadata?.additionalProperties.value.keys.contains("reanchor") ?? false }
}
extension Components.Schemas.AnnotationRead: AnnotationWireRow {
    var reanchorFlagged: Bool { metadata?.additionalProperties.value.keys.contains("reanchor") ?? false }
}

extension AnnotationService {
    /// A document-scoped annotation, or nil when the row is not one.
    ///
    /// `documentId` is optional on the wire since #1759 — folder-scoped
    /// annotations carry `folder_id` instead — so this converter surfaces
    /// only annotations bound to a document.
    func annotation(from generated: some AnnotationWireRow) -> DocumentAnnotation? {
        Self.documentScopedAnnotation(from: generated)
    }

    /// A folder-scoped annotation, or nil when the row is not one.
    func folderAnnotation(from generated: some AnnotationWireRow) -> DocumentAnnotation? {
        Self.folderScopedAnnotation(from: generated)
    }

    /// The document-scope decision, free of the service so the mapping can be
    /// exercised without standing up a client (the instance methods above are
    /// forwarders; the call sites keep their existing spelling).
    static func documentScopedAnnotation(
        from generated: some AnnotationWireRow
    ) -> DocumentAnnotation? {
        guard let id = generated.id, generated.documentId != nil else { return nil }
        return mapped(generated, id: id)
    }

    /// The folder-scope decision, likewise.
    static func folderScopedAnnotation(
        from generated: some AnnotationWireRow
    ) -> DocumentAnnotation? {
        guard let id = generated.id, generated.folderId != nil else { return nil }
        return mapped(generated, id: id)
    }

    /// Every field, once. The guards above decide WHETHER a row maps; this
    /// decides WHAT it maps to, and there is only one answer.
    ///
    /// `static` so the mapping can be exercised without a live service — the
    /// field-completeness guardrail is the point of having one copy.
    static func mapped(
        _ generated: some AnnotationWireRow, id: String
    ) -> DocumentAnnotation {
        DocumentAnnotation(
            id: id,
            documentId: generated.documentId,
            pageId: generated.pageId,
            folderId: generated.folderId,
            pageIndex: generated.pageIndex,
            pageLabel: generated.pageLabel,
            charStart: generated.charStart,
            charEnd: generated.charEnd,
            // `bbox` is the retired pre-anchor field: the wire no longer
            // carries it and nothing may reintroduce it here. It survives on
            // the model as read-compat for rows written before the rename.
            bbox: nil,
            // The anchor as the app reads it. Deliberately partial, and the
            // omissions are named so they stay decisions rather than
            // oversights: `document_id`/`page_id` duplicate the annotation's
            // own scope, and `polygon`, `rotation`, `granularity` and
            // `refines` have no consumer on any surface yet.
            anchor: generated.anchor.map { anchor in
                AnnotationAnchor(
                    rect: anchor.rect,
                    space: anchor.space?.rawValue,
                    renditionId: anchor.renditionId,
                    charStart: anchor.charStart,
                    charEnd: anchor.charEnd
                )
            },
            // Where that anchor points NOW (#4990). Mapped through the same
            // partial anchor shape, so a resolved rect and a stored one are
            // read by exactly the same rules -- if one is drawable as
            // fractions, so is the other.
            resolvedAnchor: generated.resolvedAnchor.map { resolved in
                ResolvedAnnotationAnchor(
                    anchor: AnnotationAnchor(
                        rect: resolved.anchor.rect,
                        space: resolved.anchor.space?.rawValue,
                        renditionId: resolved.anchor.renditionId,
                        charStart: resolved.anchor.charStart,
                        charEnd: resolved.anchor.charEnd
                    ),
                    basis: resolved.basis.rawValue,
                    segmentId: resolved.segmentId
                )
            },
            kind: AnnotationKind(rawValue: generated.kind.rawValue) ?? .unknown,
            text: generated.text,
            rating: generated.rating,
            color: generated.color,
            tags: generated.tags ?? [],
            linkedClaimIds: generated.linkedClaimIds ?? [],
            linkedEntityIds: generated.linkedEntityIds ?? [],
            linkedNoteIds: generated.linkedNoteIds ?? [],
            createdBy: generated.createdBy,
            createdAt: generated.createdAt?.ISO8601Format(),
            updatedAt: generated.updatedAt?.ISO8601Format(),
            needsReanchor: generated.reanchorFlagged
        )
    }
}
