import Foundation

/// Result of executing a complete chain
public struct ChainExecutionResult: Identifiable, Codable {
    public init(
        chainId: String,
        executionId: String,
        status: ChainStepStatus,
        stepResults: [ChainStepResult],
        finalOutputs: [String: AnyCodableValue],
        finalFiles: [String],
        totalDurationMs: Double
    ) {
        self.chainId = chainId
        self.executionId = executionId
        self.status = status
        self.stepResults = stepResults
        self.finalOutputs = finalOutputs
        self.finalFiles = finalFiles
        self.totalDurationMs = totalDurationMs
    }

    public var id: String { executionId }
    public let chainId: String
    public let executionId: String
    public let status: ChainStepStatus
    public let stepResults: [ChainStepResult]
    public let finalOutputs: [String: AnyCodableValue]
    public let finalFiles: [String]
    public let totalDurationMs: Double

    public enum CodingKeys: String, CodingKey {
        case chainId = "chain_id"
        case executionId = "execution_id"
        case status
        case stepResults = "step_results"
        case finalOutputs = "final_outputs"
        case finalFiles = "final_files"
        case totalDurationMs = "total_duration_ms"
    }
}
