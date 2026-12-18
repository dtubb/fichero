import SwiftUI

/// The map for a folder or the whole project (#5037): the Library's Claims
/// content shown in Map mode. The folder's own id scopes it with its
/// descendants; the project is no id at all (`KGMapPlaces.scopeId`). The
/// Unplaced list and Show Inferred come with `KGMapView`.
struct KGScopeMapView: View {
    let folderId: String?
    let projectWide: Bool
    @Environment(KGFocusState.self) private var kgFocusState: KGFocusState?

    var body: some View {
        let scope = KGMapPlaces.scopeId(folderId: folderId, projectWide: projectWide)
        KGMapView(
            entities: [],
            selectedEntityId: Binding(
                get: { kgFocusState?.focusedEntityId },
                set: { if let id = $0 { kgFocusState?.focusEntity(entityId: id) } }
            ),
            sourceDocumentId: scope
        )
        .id(scope ?? "project")
    }
}

#Preview("Project map") {
    KGScopeMapView(folderId: nil, projectWide: true)
        .frame(width: 600, height: 400)
}
