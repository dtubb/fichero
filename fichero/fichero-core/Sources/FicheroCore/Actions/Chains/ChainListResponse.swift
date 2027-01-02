import Foundation

/// Response from list chains endpoint
public struct ChainListResponse: Codable {
    public init(chains: [WorkflowChain], total: Int) {
        self.chains = chains
        self.total = total
    }

    public let chains: [WorkflowChain]
    public let total: Int
}
