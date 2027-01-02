import Foundation

// MARK: - Workflow Chain Models

/// A workflow chain connects multiple workflows together
public struct WorkflowChain: Identifiable, Codable, Equatable, Hashable {
    public let id: String
    public var name: String
    public var description: String
    public var steps: [ChainStep]
    public var entryStep: String?
    public var initialInputs: [String: AnyCodableValue]
    public var createdAt: Date
    public var updatedAt: Date
    public var folderPath: String
    public var sortOrder: Int

    public init(
        id: String = UUID().uuidString,
        name: String,
        description: String = "",
        steps: [ChainStep] = [],
        entryStep: String? = nil,
        initialInputs: [String: AnyCodableValue] = [:],
        createdAt: Date = Date(),
        updatedAt: Date = Date(),
        folderPath: String = "/",
        sortOrder: Int = 0
    ) {
        self.id = id
        self.name = name
        self.description = description
        self.steps = steps
        self.entryStep = entryStep
        self.initialInputs = initialInputs
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.folderPath = folderPath
        self.sortOrder = sortOrder
    }

    public enum CodingKeys: String, CodingKey {
        case id, name, description, steps
        case entryStep = "entry_step"
        case initialInputs = "initial_inputs"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
        case folderPath = "folder_path"
        case sortOrder = "sort_order"
    }
}

/// A single step in a workflow chain
public struct ChainStep: Identifiable, Codable, Equatable, Hashable {
    public let id: String
    public var workflowId: String
    public var name: String
    public var inputMappings: [OutputMapping]
    public var staticInputs: [String: AnyCodableValue]
    public var condition: ChainStepCondition?
    public var continueOnError: Bool
    public var timeoutSeconds: Int
    /// Per-step model routing (workflow-bar chains, 2026-08-30): each step
    /// carries its OWN pin, so a chain can transcribe with the best model and
    /// count entities with something cheap. `nil` = the workflow resolves its
    /// own alias.
    public var providerOverride: String?
    public var modelOverride: String?

    public init(
        id: String = UUID().uuidString,
        workflowId: String,
        name: String = "",
        inputMappings: [OutputMapping] = [],
        staticInputs: [String: AnyCodableValue] = [:],
        condition: ChainStepCondition? = nil,
        continueOnError: Bool = false,
        timeoutSeconds: Int = 300,
        providerOverride: String? = nil,
        modelOverride: String? = nil
    ) {
        self.id = id
        self.workflowId = workflowId
        self.name = name
        self.inputMappings = inputMappings
        self.staticInputs = staticInputs
        self.condition = condition
        self.continueOnError = continueOnError
        self.timeoutSeconds = timeoutSeconds
        self.providerOverride = providerOverride
        self.modelOverride = modelOverride
    }

    public enum CodingKeys: String, CodingKey {
        case id, name, condition
        case workflowId = "workflow_id"
        case inputMappings = "input_mappings"
        case staticInputs = "static_inputs"
        case continueOnError = "continue_on_error"
        case timeoutSeconds = "timeout_seconds"
        case providerOverride = "provider_override"
        case modelOverride = "model_override"
    }
}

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

/// Condition for executing a chain step
public struct ChainStepCondition: Codable, Equatable, Hashable {
    public var expression: String
    public var trueStep: String?
    public var falseStep: String?

    public init(expression: String, trueStep: String? = nil, falseStep: String? = nil) {
        self.expression = expression
        self.trueStep = trueStep
        self.falseStep = falseStep
    }

    public enum CodingKeys: String, CodingKey {
        case expression
        case trueStep = "true_step"
        case falseStep = "false_step"
    }
}

// MARK: - Chain Execution Models

/// Status of a chain step execution
public enum ChainStepStatus: String, Codable {
    case pending
    case running
    case completed
    case skipped
    case failed
    case cancelled
}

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

/// Progress event for chain execution
public struct ChainProgressEvent: Codable {
    public init(eventType: String, stepId: String?, message: String, progress: Double, timestamp: String) {
        self.eventType = eventType
        self.stepId = stepId
        self.message = message
        self.progress = progress
        self.timestamp = timestamp
    }

    public let eventType: String
    public let stepId: String?
    public let message: String
    public let progress: Double
    public let timestamp: String

    public enum CodingKeys: String, CodingKey {
        case eventType = "event_type"
        case stepId = "step_id"
        case message, progress, timestamp
    }
}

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

// MARK: - API Request/Response Models

/// Request to create a new chain
public struct CreateChainRequest: Codable {
    public init(name: String, description: String, steps: [ChainStep], entryStep: String?, initialInputs: [String: AnyCodableValue]) {
        self.name = name
        self.description = description
        self.steps = steps
        self.entryStep = entryStep
        self.initialInputs = initialInputs
    }

    public let name: String
    public let description: String
    public let steps: [ChainStep]
    public let entryStep: String?
    public let initialInputs: [String: AnyCodableValue]

    public enum CodingKeys: String, CodingKey {
        case name, description, steps
        case entryStep = "entry_step"
        case initialInputs = "initial_inputs"
    }
}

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

/// Response from list chains endpoint
public struct ChainListResponse: Codable {
    public init(chains: [WorkflowChain], total: Int) {
        self.chains = chains
        self.total = total
    }

    public let chains: [WorkflowChain]
    public let total: Int
}

// MARK: - Step-wise Chain Execution (workflow bar, 2026-08-30)

/// One chain step's pre-assigned workflow-run identity, from
/// POST /chains/{id}/execute-steps. The thread id exists from the moment the
/// chain is accepted, so a chip can open its step's live trace immediately.
public struct ChainStepThread: Codable, Equatable {
    public init(stepId: String, workflowId: String, name: String, threadId: String, streamUrl: String) {
        self.stepId = stepId
        self.workflowId = workflowId
        self.name = name
        self.threadId = threadId
        self.streamUrl = streamUrl
    }

    public let stepId: String
    public let workflowId: String
    public let name: String
    public let threadId: String
    public let streamUrl: String

    public enum CodingKeys: String, CodingKey {
        case stepId = "step_id"
        case workflowId = "workflow_id"
        case name
        case threadId = "thread_id"
        case streamUrl = "stream_url"
    }
}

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
