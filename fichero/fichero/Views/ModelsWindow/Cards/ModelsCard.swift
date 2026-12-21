import Foundation

/// One model as a card (`models.cards.one-card-view`, #6588, owner 2026-12-13): the tile a provider's page and the search
/// results draw, and the fuller card the Inspector draws for the selected one. The rules that make a card from what the
/// engine answers are here, apart from any view; a card says one state, never a state and a verb side by side.
struct ModelsCard: Identifiable, Equatable {
    enum State: Equatable {
        /// Downloaded to this Mac.
        case onThisMac
        /// Ships inside Fichero: nothing to download or delete.
        case builtIn
        /// Chosen at a cloud provider.
        case added
        /// Not on this Mac yet: the words of its size.
        case download(String)
        /// It cannot run here, and why.
        case unavailable(String)
        /// It runs somewhere else (a cloud provider, another Mac), in the finder's words.
        case elsewhere(String)

        var words: String {
            switch self {
            case .onThisMac: "On this Mac"
            case .builtIn: "Built in"
            case .added: "Added"
            case .download(let size): size.isEmpty ? "Download" : "Download \(size)"
            case .unavailable(let why), .elsewhere(let why): why
            }
        }
    }

    /// What − removes for this card: a downloaded model's files, or a model chosen at a cloud provider.
    enum Removal: Equatable {
        case localModel(String)
        case chosen(String)
    }

    let id: String
    let title: String
    let madeBy: String?
    let note: String?
    /// The catalog's capability words ("vision", "segmentation", …), drawn as Settings' chips.
    let capabilities: [String]
    let size: String?
    let price: String?
    let licence: String?
    let link: URL?
    let state: State
    let removal: Removal?
    /// A local runtime's model id: the Inspector offers its download through the catalog entry with this id.
    var localModelId: String?
    /// A search result's candidate id: the Inspector offers its download through the finder.
    var candidateId: String?
    /// What only a search result states: what it reads, its years, its published and measured accuracy, why it is offered.
    var extraLines: [ModelsWindowModel.InspectorLine] = []
    /// What it ran today here: pages, calls and the newest failure, from the models answer.
    var today: String?
    var lastFailed: String?
    /// The saved step (its id) a trained model was made for. Open item (#7704, recipes-window.way-in.models-card): no models route
    /// returns it yet, so nothing fills it; the Inspector shows Show Step once it is set.
    var trainedForStep: String?

    /// The Inspector's lines, in order, each only when something states it.
    var lines: [ModelsWindowModel.InspectorLine] {
        [("By", madeBy), ("Size", size), ("Price", price), ("Licence", licence), ("Here today", today),
         ("Last failed", lastFailed), ("State", state.words)]
            .compactMap { label, value in value.map { ModelsWindowModel.InspectorLine(label: label, value: $0) } }
            .reduce(into: [ModelsWindowModel.InspectorLine]()) { lines, line in
                if line.label == "State" { lines += extraLines }
                lines.append(line)
            }
    }
}
