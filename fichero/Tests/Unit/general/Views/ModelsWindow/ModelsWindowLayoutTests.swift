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

    /// `models.search.is-the-finder` (#6588): the window whose job is search shows its field, at the top.
    @Test("the own window shows its search field at the top; the shell's pane keeps its bottom field")
    func searchFieldIsShown() {
        #expect(ModelsPaneView.searchFieldEdge(ownWindow: true) == .top)
        #expect(ModelsPaneView.searchFieldEdge(ownWindow: false) == .bottom)
    }

    @Test("the sidebar is Models, then by where a model runs: Local, Shared Fichero Projects, Cloud, Clusters; then Setup")
    func sections() {
        // The catalog's providers and the set-up clusters are added to their sections from lists
        // Work is no section (owner 2026-12-13): what is running or failed filters the table (`WorkFilter`).
        #expect(ModelsWindowModel.items.map(\.section) == [.models, .local, .shared, .cloud, .clusters, .setup])
        let titles = ["Models", "Local", "Shared Fichero Projects", "Cloud", "Clusters", "Setup", "Work"]
        #expect(ModelsWindowModel.Section.allCases.map(\.title) == titles)
        for entry in ModelsWindowModel.items {
            #expect(entry.items.allSatisfy { $0.section == entry.section })
        }
    }

    /// `models.window.sidebar-is-a-tree-of-places`: each place's row is its heading in the tree, named for the place.
    @Test("each where-it-runs section opens with its place's heading; Shared lists each other Mac after it; no This Mac section")
    func placesOrder() {
        let sidebar = ModelsWindowModel.sidebar([], otherMacs: ["Studio", "Lab Mac"])
        #expect(!sidebar.map(\.section).contains { $0.rawValue == "thisMac" })
        func titles(_ section: ModelsWindowModel.Section) -> [String]? {
            sidebar.first { $0.section == section }?.entries.map(\.title)
        }
        #expect(titles(.local) == ["Local"])
        #expect(titles(.shared) == ["Shared", "Studio", "Lab Mac"])
        #expect(titles(.cloud) == ["Cloud"])
        #expect(titles(.clusters) == ["Clusters", "Hugging Face Jobs"])
        #expect(ModelsWindowModel.Item.otherMac("Studio").section == .shared)
        let studio = ActivityModelEntry(id: "remote|Studio|llama", name: "llama", place: .remote, provider: "Studio")
        #expect(ModelsWindowModel.rows(.otherMac("Studio"), in: [studio, kraken]).map(\.name) == ["llama"])
    }

    /// `models.window.work-is-a-filter` (owner 2026-12-13: "'Nothing here yet' in Running makes no sense"): what is running
    /// and what failed today filter any item's table, each saying in one sentence when nothing is.
    @Test("the table's filter keeps all, what is running now, or what failed today, each with its sentence when empty")
    func workFilter() {
        let all = [kraken, idle, broken, keyless]
        typealias Filter = ModelsWindowModel.WorkFilter
        #expect(Filter.all.rows(all).count == 4 && Filter.all.emptyWords == nil)
        #expect(Filter.runningNow.rows(all).map(\.name) == ["blla"])
        #expect(Filter.failedToday.rows(all).map(\.name) == ["chandra"])
        #expect(Filter.runningNow.rows([idle]).isEmpty && Filter.runningNow.emptyWords == "Nothing is running.")
        #expect(Filter.failedToday.emptyWords == "Nothing failed today.")
        #expect(Filter.allCases.map(\.title) == ["All", "Running Now", "Failed Today"])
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

    /// Found is no row (owner 2026-12-13, one search): what a search finds is the search's Online group, still drawn from
    /// the finder's `.found` list.
    @Test("the Models section holds All Models, Usable now and Bookmarked; those two and Found are drawn from the candidates")
    func modelsSection() {
        let items: [ModelsWindowModel.Item] = [.usableNow, .bookmarked, .found]
        #expect(ModelsWindowModel.items.first?.items == [.allModels, .usableNow, .bookmarked])
        #expect(items.map(\.candidateList) == [.usableNow, .bookmarked, .found])
        #expect(items.allSatisfy { ModelsWindowModel.rows($0, in: [kraken, idle]).isEmpty && $0.section == .models })
        #expect(ModelsWindowModel.Item.place(.thisMac).candidateList == nil)
    }

    private let apple = ActivityModelEntry(id: "this-mac|Apple Intelligence|Foundation Models", name: "Foundation Models",
                                           place: .thisMac, provider: "Apple Intelligence", licence: "Apple")

    @Test("the list's providers come This Mac's first then cloud, each once; each place row carries its rows' badge")
    func providersSection() {
        let all = [keyless, kraken, apple, broken, idle]
        #expect(ModelsWindowModel.providers(in: all) == ["Apple Intelligence", "Kraken", "MLX", "Anthropic"])
        let sidebar = ModelsWindowModel.sidebar(all)
        #expect(sidebar.map(\.section) == [.models, .local, .shared, .cloud, .clusters, .setup])
        #expect(sidebar[1].entries.first?.badge == 1)  // chandra failed on this Mac
        #expect(sidebar[3].entries.first?.badge == 1)  // the Anthropic model has no key
        #expect(ModelsWindowModel.sidebar([]).map(\.entries.count) == [3, 1, 1, 1, 2, 1])
    }

    @Test("each where-it-runs section says what running there means; Shared says so when no other Mac shares")
    func sectionHints() {
        typealias Sec = ModelsWindowModel.Section
        #expect(Sec.cloud.hint == "Answers one call at a time for a step run on this Mac.")
        #expect(Sec.clusters.hint == "Runs a whole recipe there and sends the results back.")
        #expect([Sec.local, .shared].allSatisfy { $0.hint?.isEmpty == false })
        #expect([Sec.models, .setup, .work].allSatisfy { $0.hint == nil })
        #expect(Sec.shared.emptyWords != nil && Sec.local.emptyWords == nil)
        let words = Sec.allCases.compactMap(\.hint) + Sec.allCases.map(\.title) + Sec.allCases.compactMap(\.emptyWords)
        #expect(words.allSatisfy { !$0.localizedCaseInsensitiveContains("engine") })
    }

    @Test("Hugging Face Jobs is a cluster row with its own page, never a cloud provider's")
    func huggingFaceJobsIsACluster() {
        let jobs = ModelsWindowModel.Item.huggingFaceJobs
        #expect(jobs.section == .clusters)
        #expect(ModelsWindowModel.detail(for: jobs) == .huggingFaceJobs)
        #expect(ModelsWindowModel.detail(for: .cluster("acenet-1")) == .cluster("acenet-1"))
        #expect(ModelsWindowModel.rows(jobs, in: [kraken, keyless]).isEmpty)
        #expect(ModelsWindowModel.sidebar([]).first { $0.section == .cloud }?.entries.contains { $0.item == jobs } == false)
    }

    @Test("All Models lists every model, local and cloud; a provider item lists its own, needing-you first")
    func allModelsAndProviderRows() {
        let all = [kraken, idle, broken, keyless, apple]
        #expect(ModelsWindowModel.rows(.allModels, in: all).count == 5)
        #expect(ModelsWindowModel.rows(.provider("MLX"), in: all).map(\.name) == ["chandra", "small"])
        #expect(ModelsWindowModel.rows(.provider("Apple Intelligence"), in: all).map(\.name) == ["Foundation Models"])
        #expect(ModelsWindowModel.Item.provider("MLX").section == nil)  // Local or Cloud by the catalog's flag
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
