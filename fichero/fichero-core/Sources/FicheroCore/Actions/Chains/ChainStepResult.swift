import Foundation

/// Result of executing a single chain step
public struct ChainStepResult: Identifiable, Codable {
    public init(
        stepId: String,
        workflowId: String,
        status: ChainStepStatus,
        inputs: [String: AnyCodableValue],
        outputs: [String: AnyCodableValue],
        outputFiles: [String],
        error: String?,
        durationMs: Double
    ) {
        self.stepId = stepId
        self.workflowId = workflowId
        self.status = status
        self.inputs = inputs
        self.outputs = outputs
        self.outputFiles = outputFiles
        self.error = error
        self.durationMs = durationMs
    }

    public var id: String { stepId }
    public let stepId: String
    public let workflowId: String
    public let status: ChainStepStatus
    public let inputs: [String: AnyCodableValue]
    public let outputs: [String: AnyCodableValue]
    public let outputFiles: [String]
    public let error: String?
    public let durationMs: Double

    public enum CodingKeys: String, CodingKey {
        case stepId = "step_id"
        case workflowId = "workflow_id"
        case status, inputs, outputs, error
        case outputFiles = "output_files"
        case durationMs = "duration_ms"
    }
}
