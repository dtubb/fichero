import FicheroAPIClient
import Foundation

extension WorkflowExecutionService {
    /// Run one tool alone on the picked documents (`POST /api/workflow-execution/run-tool`): the engine builds a
    /// one-tool recipe and starts it, so the run shows in Activity like any other.
    func runToolAlone(toolName: String, documentIds: [String]) async throws -> ExecuteAcceptedResponse {
        guard let selection = WorkflowRunScope.documents(documentIds) else {
            throw WorkflowExecutionError.serverError(400, RunAToolAlone.nothingSelected)
        }
        let request = Components.Schemas.RunToolAloneRequest(toolName: toolName, selection: selection)
        let response = try await client.longRunningAPI.runToolAloneApiWorkflowExecutionRunToolPost(body: .json(request))
        switch response {
        case .accepted(let accepted):
            let payload = try accepted.body.json
            return ExecuteAcceptedResponse(
                threadId: payload.threadId,
                workflowId: payload.workflowId,
                workflowName: payload.workflowName,
                status: (payload.status ?? .accepted).rawValue,
                streamUrl: payload.streamUrl
            )
        case .badRequest(let refused):
            let body = (try? refused.body.json).flatMap { try? JSONEncoder().encode($0) }
            throw WorkflowExecutionError.serverError(400, EngineErrorDetail.message(from: body) ?? "Run alone was refused")
        case .unprocessableContent:
            throw WorkflowExecutionError.serverError(422, "Validation error")
        case .undocumented(let statusCode, let payload):
            let detail = await EngineErrorDetail.message(from: payload)
            throw WorkflowExecutionError.serverError(statusCode, detail ?? "Run alone failed")
        }
    }
}
