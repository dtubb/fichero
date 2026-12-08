import FicheroAPIClient
import SwiftUI

// The graph as a list for keyboard and VoiceOver (#6779).
extension ForceDirectedGraphView {
    var accessibleList: some View {
        List(GraphAccessibleList.rows(nodes: sim.nodes, edges: sim.edges, degrees: sim.nodeDegrees)) { row in
            Button(row.label) { open(row) }
                .buttonStyle(.plain)
        }
        .accessibilityLabel("Graph as a list")
    }

    func open(_ row: GraphAccessibleList.Row) {
        switch row.target {
        case .name(let id):
            guard GraphSimulation.entityFocusId(forTapped: id) != nil else { return }
            selectedEntityId = id
            kgFocusState.focusEntity(entityId: id)
        case .statement(let claimId, let entityId):
            guard let edge = sim.edges.first(where: { $0.claimId == claimId }) else { return }
            kgFocusState.focusClaim(
                claimId: claimId,
                entityId: entityId,
                sourceDocumentId: edge.sourceDocumentId,
                sourcePageLabel: edge.pageLabel
            )
        }
    }
}
