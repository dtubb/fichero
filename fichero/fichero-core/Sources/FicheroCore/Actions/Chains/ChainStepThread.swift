import Foundation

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
