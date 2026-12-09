@testable import Fichero
import Foundation
import Testing

/// `models.window.is-activitys-shape`, `models.window.needs-you-badge`, `models.window.columns-and-verbs-are-activitys`
/// (#6588): the sidebar's three sections over the one list, the rows needing you first and counted, the row's one button.
struct ModelsWindowLayoutTests {
    private let kraken = ActivityModelEntry(id: "this-mac|Kraken|blla", name: "blla", place: .thisMac, provider: "Kraken",
                                            loaded: true, active: true, usingNow: ["kraken-lines"])
    private let broken = ActivityModelEntry(id: "this-mac|MLX|chandra", name: "chandra", place: .thisMac, provider: "MLX",
                                            lastFailed: .init(words: "Model failed to load", kind: "model-broken",
                                                              button: "retry"))
    private let idle = ActivityModelEntry(id: "this-mac|MLX|small", name: "small", place: .thisMac, provider: "MLX")
    private let keyless = ActivityModelEntry(id: "cloud|Anthropic|claude", name: "claude", place: .cloud,
                                             provider: "Anthropic", account: .needsKey)

    @Test("the sidebar has Models, Providers, Setup, Places, Work and Clusters, each item in its section")
    func sections() {
        // Providers and Clusters are drawn from lists
        #expect(ModelsWindowModel.items.map(\.section) == [.models, .setup, .places, .work])
        let titles = ["Models", "Providers", "Setup", "Places", "Work", "Clusters"]
        #expect(ModelsWindowModel.Section.allCases.map(\.title) == titles)
        for entry in ModelsWindowModel.items {
            #expect(entry.items.allSatisfy { $0.section == entry.section })
        }
    }

    @Test("Places lists This Mac, Remote, Cloud, then each other Mac; there is no separate This Mac section")
    func placesOrder() {
        let sidebar = ModelsWindowModel.sidebar([], otherMacs: ["Studio", "Lab Mac"])
        #expect(!sidebar.map(\.section).contains { $0.rawValue == "thisMac" })
        let places = sidebar.first { $0.section == .places }?.entries.map(\.title)
        #expect(places == ["This Mac", "Remote", "Cloud", "Studio", "Lab Mac"])
        let studio = ActivityModelEntry(id: "remote|Studio|llama", name: "llama", place: .remote, provider: "Studio")
        #expect(ModelsWindowModel.rows(.otherMac("Studio"), in: [studio, kraken]).map(\.name) == ["llama"])
    }

    @Test("an item groups the one list; Work lists what is running and what failed")
    func grouping() {
        let all = [kraken, idle, broken, keyless]
        #expect(ModelsWindowModel.rows(.place(.thisMac), in: all).map(\.name) == ["chandra", "blla", "small"])
        #expect(ModelsWindowModel.rows(.place(.cloud), in: all).map(\.name) == ["claude"])
        #expect(ModelsWindowModel.rows(.runningNow, in: all).map(\.name) == ["blla"])
        #expect(ModelsWindowModel.rows(.failedToday, in: all).map(\.name) == ["chandra"])
    }

    @Test("the badge counts the rows needing you: a failure today, a missing key, a place not reachable")
    func badge() {
        let down = ActivityModelEntry(id: "remote|studio|llama", name: "llama", place: .remote, provider: "studio",
                                      account: .notReachable)
        let all = [kraken, idle, broken, keyless, down]
        #expect(ModelsWindowModel.badge(.place(.thisMac), in: all) == 1)
        #expect(ModelsWindowModel.badge(.place(.cloud), in: all) == 1)
        #expect(ModelsWindowModel.badge(.place(.remote), in: all) == 1)
        #expect(ModelsWindowModel.badge(.runningNow, in: all) == 0)
    }

    @Test("the one button is the fix of the newest failure, else Add Key… on a keyless place, else Unload on a loaded model")
    func button() {
        #expect(ModelsWindowModel.button(for: broken) == "Retry")
        #expect(ModelsWindowModel.button(for: keyless) == "Add Key…")
        #expect(ModelsWindowModel.button(for: kraken) == "Unload")
        #expect(ModelsWindowModel.button(for: idle) == nil)
        let installed = ActivityModelEntry(id: "this-mac|MLX|small", name: "small", place: .thisMac, provider: "MLX",
                                           modelType: "omlx", modelId: "small")
        #expect(ModelsWindowModel.button(for: installed) == "Delete")
    }

    @Test("several rows selected: a verb is offered when any row takes it and applies to those rows only (the Mail rule)")
    func verbsOverSeveralRows() {
        let installed = ActivityModelEntry(id: "this-mac|MLX|tiny", name: "tiny", place: .thisMac, provider: "MLX",
                                           modelType: "omlx", modelId: "tiny")
        let picked = [kraken, idle, installed, keyless]
        #expect(ModelsWindowModel.rowVerbs == ["Unload", "Delete"])
        #expect(ModelsWindowModel.targets(of: "Unload", in: picked).map(\.name) == ["blla"])
        #expect(ModelsWindowModel.targets(of: "Delete", in: picked).map(\.name) == ["tiny"])
        #expect(ModelsWindowModel.targets(of: "Delete", in: [idle, keyless]).isEmpty)
        // A group's row picks no model of its own; its models' ids pick them.
        let nodes = ModelsTreeNode.nodes(picked)
        #expect(ModelsTreeNode.models([ModelsTreeNode.groupID("MLX")], in: nodes).isEmpty)
        #expect(ModelsTreeNode.models([idle.id, installed.id], in: nodes).map(\.name) == ["small", "tiny"])
    }

    @Test("the columns the engine now answers read in words, and \"—\" for what nothing measures")
    func columns() {
        #expect(idle.sizeWords == "—" && idle.fitsWords == "—" && idle.accountWords == "—")
        let sized = ActivityModelEntry(id: "x", name: "x", place: .thisMac, provider: "MLX", sizeBytes: 2_000_000_000,
                                       fitsHere: .wontFit, unloadToFit: ["nomic"], account: .ready)
        #expect(sized.sizeWords == "2 GB")
        #expect(sized.fitsWords == "No (unload nomic)")
        #expect(sized.accountWords == "Ready")
    }

    @Test("a place's dot is its probe's answer, never the key alone; a place nobody probed is unknown, not green")
    func placeStatusIsProbed() {
        let down = ActivityModelEntry(id: "remote|studio|llama", name: "llama", place: .remote, provider: "studio",
                                      account: .notReachable)
        let ready = ActivityModelEntry(id: "cloud|OpenAI|gpt", name: "gpt", place: .cloud, provider: "OpenAI", account: .ready)
        let all = [down, ready, keyless, idle]
        #expect(ModelsWindowModel.placeStatus(provider: "studio", in: all) == .notReachable)
        #expect(ModelsWindowModel.placeStatus(provider: "OpenAI", in: all) == .ready)
        #expect(ModelsWindowModel.placeStatus(provider: "Anthropic", in: all) == .needsKey)
        #expect(ModelsWindowModel.placeStatus(provider: "MLX", in: all) == .unknown)
        #expect(ModelsWindowModel.placeStatus(provider: "nowhere", in: all) == .unknown)
    }

    @Test("the Inspector says a model's size, fits-here, account, what is using it and its newest failure; '—' where nothing measures")
    func inspectorLines() {
        let lines = ModelsWindowModel.inspectorLines(for: broken)
        #expect(lines.map(\.label) == ["Name", "Where", "Runs on", "Cost", "Size", "Memory", "Fits here", "Licence", "Account",
                                        "Using now", "Today", "Last failed"])
        #expect(lines.first { $0.label == "Size" }?.value == "—")
        #expect(lines.first { $0.label == "Licence" }?.value == "—")
        #expect(lines.first { $0.label == "Today" }?.value == "—")
        let busy = ActivityModelEntry(id: "b", name: "b", place: .thisMac, provider: "MLX", pagesToday: 12, callsToday: 3,
                                      licence: "MIT", fitsHere: .wontFit, fitsNote: "needs 9 GB")
        let busyLines = ModelsWindowModel.inspectorLines(for: busy)
        #expect(busyLines.first { $0.label == "Today" }?.value == "12 pages · 3 calls")
        #expect(busyLines.first { $0.label == "Licence" }?.value == "MIT")
        #expect(busyLines.first { $0.label == "Fits here" }?.value == "\(busy.fitsWords): needs 9 GB")
        #expect(lines.first { $0.label == "Last failed" }?.value == "Model failed to load")
        #expect(ModelsWindowModel.inspectorLines(for: kraken).first { $0.label == "Using now" }?.value == "kraken-lines")
    }

    @Test("the Models section holds All Models, Usable now, Bookmarked and Found; the last three are drawn from the candidates")
    func modelsSection() {
        let items: [ModelsWindowModel.Item] = [.usableNow, .bookmarked, .found]
        #expect(ModelsWindowModel.items.first?.items == [.allModels] + items)
        #expect(items.map(\.candidateList) == [.usableNow, .bookmarked, .found])
        #expect(items.allSatisfy { ModelsWindowModel.rows($0, in: [kraken, idle]).isEmpty && $0.section == .models })
        #expect(ModelsWindowModel.Item.place(.thisMac).candidateList == nil)
    }

    private let apple = ActivityModelEntry(id: "this-mac|Apple Intelligence|Foundation Models", name: "Foundation Models",
                                           place: .thisMac, provider: "Apple Intelligence", licence: "Apple")

    @Test("Providers lists every provider the list names, This Mac's first then cloud, each once, with its rows' badge")
    func providersSection() {
        let all = [keyless, kraken, apple, broken, idle]
        #expect(ModelsWindowModel.providers(in: all) == ["Apple Intelligence", "Kraken", "MLX", "Anthropic"])
        let sidebar = ModelsWindowModel.sidebar(all)
        #expect(sidebar.map(\.section) == [.models, .providers, .setup, .places, .work])
        let providers = sidebar[1].entries
        #expect(providers.map(\.title) == ["Apple Intelligence", "Kraken", "MLX", "Anthropic"])
        #expect(providers.first { $0.title == "MLX" }?.badge == 1)
        #expect(providers.first { $0.title == "Anthropic" }?.badge == 1)
        #expect(ModelsWindowModel.sidebar([]).map(\.entries.count) == [4, 0, 2, 3, 2])
    }

    @Test("All Models lists every model, local and cloud; a provider item lists its own, needing-you first")
    func allModelsAndProviderRows() {
        let all = [kraken, idle, broken, keyless, apple]
        #expect(ModelsWindowModel.rows(.allModels, in: all).count == 5)
        #expect(ModelsWindowModel.rows(.provider("MLX"), in: all).map(\.name) == ["chandra", "small"])
        #expect(ModelsWindowModel.rows(.provider("Apple Intelligence"), in: all).map(\.name) == ["Foundation Models"])
        #expect(ModelsWindowModel.Item.provider("MLX").section == .providers)
        #expect(ModelsWindowModel.Item.provider("MLX").identifier == "provider.MLX")
    }

    @Test("the search field finds a model by name, provider, place or licence, every word needed, ignoring case; empty finds all")
    func searchOverTheList() {
        let all = [kraken, idle, broken, keyless, apple]
        #expect(ModelsWindowModel.search(all, query: "").count == 5)
        #expect(ModelsWindowModel.search(all, query: "FOUNDATION").map(\.name) == ["Foundation Models"])
        #expect(ModelsWindowModel.search(all, query: "mlx small").map(\.name) == ["small"])
        #expect(ModelsWindowModel.search(all, query: "cloud").map(\.name) == ["claude"])
        #expect(ModelsWindowModel.search(all, query: "apple").map(\.name) == ["Foundation Models"])
        #expect(ModelsWindowModel.search(all, query: "nothing like this").isEmpty)
    }

    @Test("the Inspector says where a model runs and what it costs: a Mac model costs nothing, a cloud price is a dash")
    func inspectorSaysRunsOnAndCost() {
        func line(_ row: ActivityModelEntry, _ label: String) -> String? {
            ModelsWindowModel.inspectorLines(for: row).first { $0.label == label }?.value
        }
        #expect(line(apple, "Runs on") == "This Mac" && line(apple, "Cost") == "None (runs on this Mac)")
        #expect(line(keyless, "Runs on") == "Cloud" && line(keyless, "Cost") == "—")
    }
}
