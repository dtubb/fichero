import SwiftUI

/// The one list of the Models and Cluster window as a tree (`models.window.list-is-a-tree`,
/// `models.window.columns-and-verbs-are-activitys`, #6588): a disclosure row per provider or runtime with its models under
/// it, in Activity's kind of table: the header's column menu shows and hides the Where, Size, Memory and Fits columns, the
/// widths are kept, and the context menu acts on every selected row by the Mail rule (`ModelsWindowModel.targets`). Picking
/// a provider's row opens its page. The words are `ModelsProviderTree`'s and the rows'.
struct ModelsTreeView: View {
    let item: ModelsWindowModel.Item
    let rows: [ActivityModelEntry]
    @Binding var selection: Set<ModelsTreeNode.ID>
    @Binding var expansion: ModelsProviderTree.Expansion
    let openProvider: (String) -> Void
    /// A verb pressed on the rows it applies to.
    let press: (String, [ActivityModelEntry]) -> Void
    /// The columns as the person set them, kept across a relaunch like Activity's (`ActivityPanePrefs.columns`).
    @AppStorage("models.pane.columns") private var columnsData = Data()

    var body: some View {
        let nodes = ModelsTreeNode.nodes(rows)
        Table(of: ModelsTreeNode.self, selection: $selection, columnCustomization: columns) {
            TableColumn("Name") { Text($0.name).fontWeight($0.isGroup ? .semibold : .regular) }
                .customizationID("name")
                .disabledCustomizationBehavior(.visibility)
            TableColumn("Where", value: \.place).customizationID("where")
            TableColumn("Size", value: \.size).customizationID("size")
            TableColumn("Memory", value: \.memory).customizationID("memory")
            TableColumn("Fits here", value: \.fits).customizationID("fits")
        } rows: {
            ForEach(nodes) { group in
                DisclosureTableRow(group, isExpanded: open(group.name)) {
                    ForEach(group.children ?? []) { TableRow($0) }
                }
            }
        }
        .contextMenu(forSelectionType: ModelsTreeNode.ID.self) { ids in
            let picked = ModelsTreeNode.models(ids, in: nodes)
            ForEach(ModelsWindowModel.rowVerbs, id: \.self) { verb in
                let targets = ModelsWindowModel.targets(of: verb, in: picked)
                Button(verb) { press(verb, targets) }.disabled(targets.isEmpty)
            }
        }
        .onChange(of: selection) { _, picked in
            if picked.count == 1, let id = picked.first, let group = nodes.first(where: { $0.id == id }) {
                openProvider(group.name)
            }
        }
        .accessibilityIdentifier("models.table")
    }

    /// The kept columns. The table hands them back unchanged while it lays out and while one is dragged: only a real change
    /// is written, the lesson of #7184 in Activity (writing the same columns again woke every view and quit the app).
    private var columns: Binding<TableColumnCustomization<ModelsTreeNode>> {
        Binding(
            get: { (try? JSONDecoder().decode(TableColumnCustomization<ModelsTreeNode>.self, from: columnsData)) ?? .init() },
            set: { value in
                guard let data = try? JSONEncoder().encode(value), data != columnsData else { return }
                columnsData = data
            })
    }

    private func open(_ provider: String) -> Binding<Bool> {
        Binding(get: { expansion.isOpen(provider, in: item) }, set: { expansion.set(provider, open: $0, in: item) })
    }
}

/// One row of the models table: a provider's group, its models as children, or one model.
struct ModelsTreeNode: Identifiable, Equatable, Sendable {
    let id: String
    let name: String
    let place: String
    let size: String
    let memory: String
    let fits: String
    let model: ActivityModelEntry?
    var children: [ModelsTreeNode]?
    var isGroup: Bool { model == nil }

    /// A group's id never meets a model's: the group's carries a prefix.
    static func groupID(_ provider: String) -> String { "group|\(provider)" }

    static func nodes(_ rows: [ActivityModelEntry]) -> [ModelsTreeNode] {
        ModelsProviderTree.groups(rows).map { group in
            ModelsTreeNode(
                id: groupID(group.provider), name: group.provider, place: "", size: group.sizeWords, memory: group.memoryWords,
                fits: "", model: nil,
                children: group.models.map {
                    ModelsTreeNode(id: $0.id, name: $0.name, place: $0.provider, size: $0.sizeWords, memory: $0.memoryWords,
                                   fits: $0.fitsWords, model: $0)
                })
        }
    }

    /// The models the ids pick; a group's id picks nothing of its own.
    static func models(_ ids: Set<ID>, in nodes: [ModelsTreeNode]) -> [ActivityModelEntry] {
        nodes.flatMap { $0.children ?? [] }.filter { ids.contains($0.id) }.compactMap(\.model)
    }
}

#Preview("The model list as a tree") {
    @Previewable @State var selection: Set<ModelsTreeNode.ID> = []
    @Previewable @State var expansion = ModelsProviderTree.Expansion()
    return ModelsTreeView(
        item: .allModels,
        rows: [ActivityModelEntry(id: "a", name: "Foundation Models", place: .thisMac, provider: "Apple Intelligence"),
               ActivityModelEntry(id: "s", name: "small", place: .thisMac, provider: "MLX", memoryBytes: 1_000_000_000)],
        selection: $selection, expansion: $expansion, openProvider: { _ in }, press: { _, _ in })
        .frame(width: 600, height: 300)
}
