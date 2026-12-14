import FicheroAPIClient
import Foundation

/// The rules of a cluster's models (`models.cluster.add-a-model`, #6588), apart from any view: which of the finder's
/// candidates can run on a cluster (the engine's own `places` answer says so), and the cluster's chosen models as cards.
enum ModelsClusterRules {
    /// The candidates the engine says can run on this cluster, by its name; the ones already chosen are left out.
    static func runnable(_ candidates: [Components.Schemas.ModelCandidate], on cluster: String, chosen: [String])
        -> [Components.Schemas.ModelCandidate] {
        candidates.filter { candidate in
            !chosen.contains(candidate.id)
                && (candidate.places ?? []).contains { $0.place == "cluster" && $0.name == cluster && $0.can }
        }
    }

    /// The cluster's chosen models as cards, each Added and removable from its list; one the finder no longer lists keeps
    /// its card id as its name rather than disappearing.
    static func cards(_ chosen: [String], candidates: [Components.Schemas.ModelCandidate]) -> [ModelsCard] {
        chosen.map { id in
            let found = candidates.first { $0.id == id }.map(ModelsCardRules.card)
            return ModelsCard(
                id: "cluster|\(id)", title: found?.title ?? id, madeBy: found?.madeBy, note: found?.note,
                capabilities: found?.capabilities ?? [], size: found?.size, price: nil, licence: found?.licence,
                link: found?.link, state: .added, removal: .chosen(id), extraLines: found?.extraLines ?? [])
        }
    }
}
