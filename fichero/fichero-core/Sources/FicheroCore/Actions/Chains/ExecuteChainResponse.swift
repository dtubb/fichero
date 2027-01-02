import Foundation

/// Response from execute chain endpoint
public struct ExecuteChainResponse: Codable {
    public init(executionId: String, chainId: String, status: String, message: String) {
        self.executionId = executionId
        self.chainId = chainId
        self.status = status
        self.message = message
    }

    public let executionId: String
    public let chainId: String
    public let status: String
    public let message: String

    public enum CodingKeys: String, CodingKey {
        case executionId = "execution_id"
        case chainId = "chain_id"
        case status, message
    }
}
