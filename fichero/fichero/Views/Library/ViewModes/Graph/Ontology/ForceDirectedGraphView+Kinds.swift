import FicheroAPIClient
import SwiftUI

// The kinds control and the key that re-loads the graph when it changes (#6774).
extension ForceDirectedGraphView {
    var shownKinds: Set<GraphKind> { GraphKind.decode(kindsRaw) }

    var kindsControl: some View {
        Menu("Kinds") {
            ForEach(GraphKind.allCases) { kind in
                Toggle(kind.label, isOn: Binding(
                    get: { shownKinds.contains(kind) },
                    set: { isOn in
                        var next = shownKinds
                        if isOn { next.insert(kind) } else { next.remove(kind) }
                        kindsRaw = GraphKind.encode(next)
                    }
                ))
            }
        }
        .menuStyle(.borderlessButton)
        .fixedSize()
        .accessibilityLabel("Kinds shown in the graph")
    }

    /// Re-fetch the neighborhood whenever the focus entity changes OR
    /// the upstream entities list changes (i.e. user changed search /
    /// filter). The neighborhood endpoint is bounded + cached on the
    /// backend so this is cheap (sub-100ms on warm cache per #990).
    var entitiesKey: String {
        let focus = selectedEntityId ?? GraphKind.firstFocus(among: entities, shown: shownKinds) ?? ""
        let signature = entities.count
        return "\(focus):\(signature):\(hops):\(GraphKind.encode(shownKinds))"
    }
}
