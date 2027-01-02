import Foundation

/// How a workflow folder presents in the capability bar, as the engine
/// describes it (`GET /api/workflows/folders`). Order and glyph are DATA —
/// a folder the engine has not described still appears, after the known
/// route and with a fallback glyph.
public struct WorkflowFolderInfo: Codable, Identifiable, Hashable, Sendable {
    public init(path: String, displayName: String, sortOrder: Int, icon: String) {
        self.path = path
        self.displayName = displayName
        self.sortOrder = sortOrder
        self.icon = icon
    }

    public var id: String { path }
    public let path: String
    public let displayName: String
    public let sortOrder: Int
    public let icon: String

    /// The bar groups by top-level folder name, so that is the key.
    public var familyKey: String {
        let trimmed = path.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        return trimmed.split(separator: "/").first.map(String.init) ?? trimmed
    }
}
