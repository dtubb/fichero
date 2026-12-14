import FicheroAPIClient
import Foundation

extension ModelsCardRules {
    /// A search result (the finder's candidate) as a card (`models.search.reaches-online-for-the-words`, #6588): its state
    /// from where it is, and the facts that say how far to trust it for the project's pages: what it reads, its years, its
    /// published accuracy, what is measured here, and why it is offered.
    static func card(_ candidate: Components.Schemas.ModelCandidate) -> ModelsCard {
        let state: ModelsCard.State = switch candidate.availability {
        case .ships: .builtIn
        case .installed: .onThisMac
        case .download: .download(candidate.size)
        case .elsewhere: .elsewhere(candidate.availabilityWords)
        case .notHere: .unavailable(candidate.refused ?? candidate.availabilityWords)
        }
        var card = ModelsCard(
            id: "found|\(candidate.id)", title: candidate.shortName.flatMap { $0.isEmpty ? nil : $0 } ?? candidate.name,
            madeBy: candidate.madeBy, note: candidate.name, capabilities: [], size: candidate.size, price: nil,
            licence: candidate.licence.flatMap { $0.isEmpty ? nil : $0 }, link: candidate.link.flatMap(URL.init(string:)),
            state: state, removal: nil)
        card.candidateId = candidate.id
        card.extraLines = readsLines(candidate)
        return card
    }

    private static func readsLines(_ candidate: Components.Schemas.ModelCandidate) -> [ModelsWindowModel.InspectorLine] {
        let reads = [candidate.material?.joined(separator: ", "), candidate.languages?.joined(separator: ", "),
                     candidate.scripts?.joined(separator: ", ")].compactMap { $0 }.filter { !$0.isEmpty }
        let lines: [(String, String?)] = [
            ("Reads", reads.isEmpty ? nil : reads.joined(separator: " · ")),
            ("Years", candidate.period),
            ("Published accuracy", candidate.cerPublished.map { String(format: "%.1f%% characters wrong", $0 * 100) }),
            ("Measured here", candidate.measured.isEmpty ? nil : candidate.measured),
            ("Why it is offered", candidate.offeredBecause),
            ("Cost", candidate.cost.flatMap { $0.isEmpty ? nil : $0 })
        ]
        return lines.compactMap { label, value in value.map { ModelsWindowModel.InspectorLine(label: label, value: $0) } }
    }
}
