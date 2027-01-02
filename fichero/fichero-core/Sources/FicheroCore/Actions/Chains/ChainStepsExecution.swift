import Foundation

/// 202 body of POST /chains/{id}/execute-steps: the engine now owns the
/// sequential run — order, per-step overrides, stop-on-failure.
public struct ChainStepsExecution: Codable, Equatable {
    public init(executionId: String, chainId: String, status: String, steps: [ChainStepThread]) {
        self.executionId = executionId
        self.chainId = chainId
        self.status = status
        self.steps = steps
    }

    public let executionId: String
    public let chainId: String
    public let status: String
    public let steps: [ChainStepThread]

    public enum CodingKeys: String, CodingKey {
        case executionId = "execution_id"
        case chainId = "chain_id"
        case status, steps
    }
}
