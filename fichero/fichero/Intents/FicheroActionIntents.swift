import AppIntents
import FicheroAPIClient
import Foundation

enum FicheroIntentError: LocalizedError {
    case noOpenLibrary
    case noSelectedDocuments

    var errorDescription: String? {
        switch self {
        case .noOpenLibrary:
            return "Open a project before running an action."
        case .noSelectedDocuments:
            return "Select at least one document first."
        }
    }
}

enum FicheroIntentSupport {
    @MainActor
    static func activeActionsService() throws -> ActionsService {
        let manager = LibraryManager.shared
        if let currentLibraryId = manager.currentLibraryId,
           let currentLibrary = manager.getLibrary(id: currentLibraryId) {
            return currentLibrary.actionsService
        }
        if let globalLibrary = manager.globalLibrary {
            return globalLibrary.actionsService
        }
        throw FicheroIntentError.noOpenLibrary
    }
}

enum FicheroNoteKindChoice: String, AppEnum {
    case zettel
    case reference
    case hub
    case inbox
    case fleeting
    case permanent

    static let typeDisplayRepresentation = TypeDisplayRepresentation(name: "Note Kind")

    static let caseDisplayRepresentations: [Self: DisplayRepresentation] = [
        FicheroNoteKindChoice.zettel: "Zettel",
        FicheroNoteKindChoice.reference: "Reference",
        FicheroNoteKindChoice.hub: "Hub",
        FicheroNoteKindChoice.inbox: "Inbox",
        FicheroNoteKindChoice.fleeting: "Fleeting",
        FicheroNoteKindChoice.permanent: "Permanent"
    ]
}

enum FicheroAnnotationKindChoice: String, AppEnum {
    case highlight
    case note
    case rating
    case bookmark
    case comment

    static let typeDisplayRepresentation = TypeDisplayRepresentation(name: "Annotation Kind")

    static let caseDisplayRepresentations: [Self: DisplayRepresentation] = [
        FicheroAnnotationKindChoice.highlight: "Highlight",
        FicheroAnnotationKindChoice.note: "Note",
        FicheroAnnotationKindChoice.rating: "Rating",
        FicheroAnnotationKindChoice.bookmark: "Bookmark",
        FicheroAnnotationKindChoice.comment: "Comment"
    ]
}

private struct WorkflowRunItemPayload: Encodable {
    let documentId: String

    enum CodingKeys: String, CodingKey {
        case documentId = "document_id"
    }
}

private struct WorkflowRunActionPayload: Encodable {
    let workflowId: String
    let items: [WorkflowRunItemPayload]
    // Optional so an unspecified value is omitted (encodeIfPresent) and the
    // backend applies its own default — the FE shouldn't re-decide it (#3304).
    let maxConcurrent: Int?

    enum CodingKeys: String, CodingKey {
        case workflowId = "workflow_id"
        case items
        case maxConcurrent = "max_concurrent"
    }
}

private func invokeAuditedAction<Params: Encodable & Sendable>(
    _ name: String,
    params: Params
) async throws -> ActionInvokeResult {
    let service = try await FicheroIntentSupport.activeActionsService()
    return try await service.invokeAction(name: name, params: params)
}

struct MergeEntitiesIntent: AppIntent {
    static let title: LocalizedStringResource = "Merge Entities"
    static let description = IntentDescription(
        "Merge one or more entities into a survivor through the audited action registry."
    )
    static let openAppWhenRun = true

    @Parameter(title: "Absorbing Entity")
    var absorbingEntity: EntityAppEntity

    @Parameter(title: "Absorbed Entities")
    var absorbedEntities: [EntityAppEntity]

    @Parameter(title: "Merged Aliases")
    var mergedAliases: [String]?

    @Parameter(title: "Merged Description")
    var mergedDescription: String?

    static var parameterSummary: some ParameterSummary {
        Summary("Merge entities into \(\.$absorbingEntity)")
    }

    func perform() async throws -> some IntentResult {
        let params = Components.Schemas.EntityMergeRequest(
            absorbingEntityId: absorbingEntity.id,
            absorbedEntityIds: absorbedEntities.map(\.id),
            mergedAliases: mergedAliases ?? [],
            mergedDescription: mergedDescription?.isEmpty == false ? mergedDescription : nil
        )
        _ = try await invokeAuditedAction("entity.merge", params: params)
        return .result(dialog: "Merged \(absorbedEntities.count) entities.")
    }
}

struct CreateNoteIntent: AppIntent {
    static let title: LocalizedStringResource = "Create Note"
    static let description = IntentDescription(
        "Create a free note through the audited action registry."
    )
    static let openAppWhenRun = true

    @Parameter(title: "Body")
    var body: String

    @Parameter(title: "Kind")
    var kind: FicheroNoteKindChoice?

    static var parameterSummary: some ParameterSummary {
        Summary("Create a note")
    }

    func perform() async throws -> some IntentResult {
        let payload = Components.Schemas.FicheroServerApiRoutesDocumentNotesNoteCreateRequest(
            title: nil,
            body: body,
            kind: Components.Schemas.NoteKind(rawValue: (kind ?? FicheroNoteKindChoice.zettel).rawValue)
                ?? Components.Schemas.NoteKind.zettel,
            tags: [],
            linkedNoteIds: [],
            linkedEntityIds: [],
            linkedClaimIds: [],
            linkedDocumentIds: nil,
            pageId: nil,
            folderId: nil,
            linkedStructureNodeId: nil,
            address: nil,
            parentAddress: nil
        )
        _ = try await invokeAuditedAction("note.create", params: payload)
        return .result(dialog: "Created note.")
    }
}

struct DeleteDocumentIntent: AppIntent {
    static let title: LocalizedStringResource = "Delete Document"
    static let description = IntentDescription(
        "Delete a document through the audited action registry."
    )
    static let openAppWhenRun = true

    @Parameter(title: "Document")
    var document: DocumentAppEntity

    static var parameterSummary: some ParameterSummary {
        Summary("Delete document \(\.$document)")
    }

    func perform() async throws -> some IntentResult {
        // Deleting is destructive: ask before the action runs (#3304).
        try await requestConfirmation(
            result: .result(dialog: "Delete \(document.name)?")
        )
        let payload = DocumentDeleteActionParams(docId: document.id)
        _ = try await invokeAuditedAction("document.delete", params: payload)
        return .result(dialog: "Deleted document.")
    }
}

struct RunWorkflowIntent: AppIntent {
    static let title: LocalizedStringResource = "Run Workflow"
    static let description = IntentDescription(
        "Run a workflow over selected documents through the audited action registry."
    )
    static let openAppWhenRun = true

    @Parameter(title: "Workflow")
    var workflow: WorkflowAppEntity

    @Parameter(title: "Selected Documents")
    var selectedDocuments: [DocumentAppEntity]

    @Parameter(title: "Max Concurrent")
    var maxConcurrent: Int?

    static var parameterSummary: some ParameterSummary {
        Summary("Run workflow \(\.$workflow)")
    }

    func perform() async throws -> some IntentResult {
        guard !selectedDocuments.isEmpty else {
            throw FicheroIntentError.noSelectedDocuments
        }
        let payload = WorkflowRunActionPayload(
            workflowId: workflow.id,
            items: selectedDocuments.map { WorkflowRunItemPayload(documentId: $0.id) },
            maxConcurrent: maxConcurrent
        )
        _ = try await invokeAuditedAction("workflow.run", params: payload)
        return .result(dialog: "Started workflow on \(selectedDocuments.count) documents.")
    }
}

struct CreateAnnotationIntent: AppIntent {
    static let title: LocalizedStringResource = "Create Annotation"
    static let description = IntentDescription(
        "Create a document annotation through the audited action registry."
    )
    static let openAppWhenRun = true

    @Parameter(title: "Document")
    var document: DocumentAppEntity

    @Parameter(title: "Text")
    var text: String?

    @Parameter(title: "Kind")
    var kind: FicheroAnnotationKindChoice?

    @Parameter(title: "Page Label")
    var pageLabel: String?

    static var parameterSummary: some ParameterSummary {
        Summary("Create annotation on \(\.$document)")
    }

    func perform() async throws -> some IntentResult {
        let payload = Components.Schemas.AnnotationCreateRequest(
            documentId: document.id,
            pageId: nil,
            folderId: nil,
            kind: Components.Schemas.AnnotationKind(rawValue: (kind ?? FicheroAnnotationKindChoice.note).rawValue)
                ?? Components.Schemas.AnnotationKind.note,
            pageIndex: nil,
            pageLabel: pageLabel,
            charStart: nil,
            charEnd: nil,
            text: text?.isEmpty == false ? text : nil,
            rating: nil,
            color: nil,
            tags: [],
            linkedClaimIds: [],
            linkedEntityIds: [],
            linkedNoteIds: []
        )
        _ = try await invokeAuditedAction("annotation.create", params: payload)
        return .result(dialog: "Created annotation.")
    }
}
