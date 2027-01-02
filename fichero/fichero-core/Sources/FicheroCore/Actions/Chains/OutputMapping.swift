import Foundation

/// Maps output from one workflow to input of the next
public struct OutputMapping: Codable, Equatable, Hashable {
    public var sourcePath: String
    public var targetKey: String
    public var transform: String?

    public init(sourcePath: String, targetKey: String, transform: String? = nil) {
        self.sourcePath = sourcePath
        self.targetKey = targetKey
        self.transform = transform
    }

    public enum CodingKeys: String, CodingKey {
        case sourcePath = "source_path"
        case targetKey = "target_key"
        case transform
    }
}
