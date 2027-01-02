import Foundation

/// Request to execute a chain
public struct ExecuteChainRequest: Codable {
    public init(inputs: [String: AnyCodableValue], inputFiles: [String]) {
        self.inputs = inputs
        self.inputFiles = inputFiles
    }

    public let inputs: [String: AnyCodableValue]
    public let inputFiles: [String]

    public enum CodingKeys: String, CodingKey {
        case inputs
        case inputFiles = "input_files"
    }
}
