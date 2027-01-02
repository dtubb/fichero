import Foundation

/// Response from chain execution status endpoint
public struct ChainExecutionStatusResponse: Codable {
    public init(
        executionId: String,
        chainId: String,
        status: String,
        stepResults: [ChainStepResult],
        finalOutputs: [String: AnyCodableValue],
        finalFiles: [String],
        totalDurationMs: Double,
        events: [ChainProgressEvent]
    ) {
        self.executionId = executionId
        self.chainId = chainId
        self.status = status
        self.stepResults = stepResults
        self.finalOutputs = finalOutputs
        self.finalFiles = finalFiles
        self.totalDurationMs = totalDurationMs
        self.events = events
    }

    public let executionId: String
    public let chainId: String
    public let status: String
    public let stepResults: [ChainStepResult]
    public let finalOutputs: [String: AnyCodableValue]
    public let finalFiles: [String]
    public let totalDurationMs: Double
    public let events: [ChainProgressEvent]

    public enum CodingKeys: String, CodingKey {
        case executionId = "execution_id"
        case chainId = "chain_id"
        case status
        case stepResults = "step_results"
        case finalOutputs = "final_outputs"
        case finalFiles = "final_files"
        case totalDurationMs = "total_duration_ms"
        case events
    }
}
