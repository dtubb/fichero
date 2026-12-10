import Foundation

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
