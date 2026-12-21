//
//  CloudRefusedBodyTests.swift
//  FicheroTests
//
//  The 400 of POST /execute is declared as ErrorDetail (a sentence or an object), so the app reads the cloud refusal
//  out of the object itself (ai.cloud.hand-run-refused-before-it-starts, #5094).
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

struct CloudRefusedBodyTests {
    private func decode(_ json: String) throws -> CloudRefusedBody {
        try JSONDecoder().decode(CloudRefusedBody.self, from: Data(json.utf8))
    }

    @Test func anObjectDetailCarriesTheMessageAndTheTypedRefusal() throws {
        let body = try decode("""
        {"detail": {"message": "Over the project cap",
                    "refusal": {"kind": "cap-project", "scope": "project", "words": "Over the project cap", "fixes": []}}}
        """)
        #expect(body.detail?.message == "Over the project cap")
        #expect(body.detail?.refusal?.scope == .project)
    }

    @Test func aSentenceDetailLeavesNoRefusalAndDoesNotThrow() throws {
        let body = try decode(#"{"detail": "Workflow validation failed: X"}"#)
        #expect(body.detail == nil)
    }

    /// `/execute` and `/run-tool` read their 400 through this one mapping, so a run alone refused for a cloud rule reaches
    /// `CloudRefusalAlert` with its fixes, as a refused recipe run does.
    @Test func aRefusalBodyBecomesCloudRefusedAndASentenceAServerError() throws {
        let refused = try JSONDecoder().decode(Components.Schemas.ErrorDetail.self, from: Data("""
        {"detail": {"message": "Over the project cap",
                    "refusal": {"kind": "cap-project", "scope": "project", "words": "Over the project cap", "fixes": []}}}
        """.utf8))
        guard case let .cloudRefused(refusal) = WorkflowExecutionError.refusedAtTheDoor(refused, fallback: "x") else {
            Issue.record("a typed refusal was not read as one")
            return
        }
        #expect(refusal.scope == .project)
        let sentence = try JSONDecoder().decode(
            Components.Schemas.ErrorDetail.self, from: Data(#"{"detail": "Workflow validation failed: X"}"#.utf8)
        )
        #expect(WorkflowExecutionError.refusedAtTheDoor(sentence, fallback: "x")
            == .serverError(400, "Workflow validation failed: X"))
        #expect(WorkflowExecutionError.refusedAtTheDoor(nil, fallback: "Run alone was refused")
            == .serverError(400, "Run alone was refused"))
    }
}
