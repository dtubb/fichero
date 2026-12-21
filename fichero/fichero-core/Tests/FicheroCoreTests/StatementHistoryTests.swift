//
//  StatementHistoryTests.swift
//  FicheroTests
//
//  A statement's History in the Inspector (#7972, `etp.screen.a-statements-history-is-seen-and-reverted`):
//  its versions in order with the old and the new value, who made each change (a model as a machine, a person
//  by name), the verdict, the reason and the time; the version a person may go back to; and the mark on a
//  statement whose evidence changed.
//

import FicheroAPIClient
@testable import FicheroCore
import XCTest

final class StatementHistoryTests: XCTestCase {
    private typealias History = StatementHistory

    /// The engine's answer as the generated client reads it, then through the mapping the app ships.
    private func answer(_ json: String) throws -> [History.Revision] {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let listed = try decoder.decode(Components.Schemas.StatementRevisionList.self, from: Data(json.utf8))
        return try listed.items.map(History.Revision.init)
    }

    /// A statement as the generated client reads it (only `text` is required), then as the app takes its fields.
    private func statement(_ json: String) throws -> [String: History.JSONValue] {
        let claim = try JSONDecoder().decode(Components.Schemas.KnowledgeClaim.self, from: Data(json.utf8))
        return try History.JSONValue.fields(of: claim)
    }

    private let twoRevisions = """
    {"items":[
     {"id":"r1","claim_id":"c","kind":"review","before":{"text":"3,501","updated_at":"a"},
      "changed_by":"review-model","changed_by_kind":"model","model":"m-1","prompt_version":"p-7",
      "verdict":"corrected","reason_code":"figures_agree","reason_text":"the figures and the total agree",
      "created_at":"2026-12-17T10:00:00Z"},
     {"id":"r2","claim_id":"c","kind":"edit","before":{"text":"3,051","updated_at":"b"},
      "changed_by":"Ana","changed_by_kind":"person","created_at":"2026-12-17T11:00:00Z"}],"count":2}
    """

    func testVersionsComeInOrderWithTheOldAndTheNewValue() throws {
        let versions = History.versions(revisions: try answer(twoRevisions),
                                   current: try statement(#"{"text":"3,051 pesos"}"#))
        XCTAssertEqual(versions.map(\.number), [1, 2, 3])
        XCTAssertEqual(versions[1].changes, [.init(field: "text", oldValue: "3,501", newValue: "3,051")])
        XCTAssertEqual(versions[2].changes, [.init(field: "text", oldValue: "3,051", newValue: "3,051 pesos")])
        XCTAssertTrue(versions[0].changes.isEmpty)
    }

    func testAModelIsDrawnAsAMachineAndAPersonByName() throws {
        let versions = History.versions(revisions: try answer(twoRevisions), current: try statement(#"{"text":"x"}"#))
        XCTAssertEqual(versions[1].actor, .model("review-model"))
        XCTAssertEqual(versions[1].actor?.symbol, "cpu")
        XCTAssertEqual(versions[2].actor, .person("Ana"))
        XCTAssertEqual(versions[2].actor?.name, "Ana")
        XCTAssertEqual(versions[1].verdict, "corrected")
        XCTAssertEqual(versions[1].reason, "the figures and the total agree")
    }

    func testOnlyEarlierVersionsCanBeRevertedToAndTheCurrentOneIsMarked() throws {
        let versions = History.versions(revisions: try answer(twoRevisions), current: try statement(#"{"text":"x"}"#))
        XCTAssertEqual(versions.map(\.revertRevisionId), ["r1", "r2", nil])
        XCTAssertEqual(versions.map(\.isCurrent), [false, false, true])
        XCTAssertEqual(versions[1].rowIdentifier, "inspector.statement.history.version.2")
        XCTAssertEqual(History.historyIdentifier, "inspector.statement.history")
        XCTAssertEqual(History.revertIdentifier, "inspector.statement.history.revert")
    }

    func testAStatementWithNoRevisionIsItsOwnCurrentVersion() throws {
        let versions = History.versions(revisions: [], current: try statement(#"{"text":"x"}"#))
        XCTAssertEqual(versions.count, 1)
        XCTAssertTrue(versions[0].isCurrent)
    }

    func testCountsAndClocksAreNotChanges() throws {
        let old = try statement(#"{"text":"a","mention_count":1}"#)
        let new = try statement(#"{"text":"a","mention_count":2}"#)
        XCTAssertTrue(History.changes(from: old, to: new).isEmpty)
    }

    func testANullInsideAnObjectIsNotAChange() {
        // An earlier version keeps `source_char_start: null`; the generated client leaves the nil field out.
        let step = History.JSONValue.object(["source_char_start": .null, "text": .string("a")])
        let bare = History.JSONValue.object(["text": .string("a")])
        let old: [String: History.JSONValue] = ["attribution": .array([step]), "place": .object(["name": .null])]
        let new: [String: History.JSONValue] = ["attribution": .array([bare]), "place": .object([:])]
        XCTAssertTrue(History.changes(from: old, to: new).isEmpty)
        let moved: [String: History.JSONValue] = ["attribution": .array([.object(["text": .string("b")])])]
        XCTAssertEqual(History.changes(from: old, to: moved).map(\.field), ["attribution", "place"])
    }

    func testTheWordsOfAnyScriptAreShownAsWritten() throws {
        for (old, new) in [("باع يوحنا", "باع يوحنا المنجم"), ("Ο Ιωάννης", "Ο Ιωάννης πούλησε"), ("Juan vendio", "Juan vendió")] {
            let changes = History.changes(from: ["text": .string(old)], to: ["text": .string(new)])
            XCTAssertEqual(changes, [.init(field: "text", oldValue: old, newValue: new)])
        }
    }

    func testAChangeNobodyRecordedSaysSo() throws {
        let json = #"{"items":[{"id":"r","claim_id":"c","kind":"edit","before":{"text":"a"},"#
            + #""created_at":"2026-12-17T10:00:00Z"}],"count":1}"#
        let revisions = try answer(json)
        XCTAssertEqual(History.versions(revisions: revisions, current: ["text": .string("b")])[1].actor, .unrecorded)
    }

    func testTheEngineGivenReasonsAreInTheReadersLanguage() {
        XCTAssertEqual(History.reason(code: "reverted", text: "went back"), String(localized: "Went back to an earlier version"))
        XCTAssertEqual(History.reason(code: "figures_agree", text: "the figures agree"), "the figures agree")
    }

    func testAStatementWhoseEvidenceChangedIsMarked() throws {
        XCTAssertTrue(History.evidenceChanged(try statement(#"{"text":"x","evidence_changed":true}"#)))
        XCTAssertFalse(History.evidenceChanged(try statement(#"{"text":"x","evidence_changed":false}"#)))
        XCTAssertFalse(History.evidenceChanged(try statement(#"{"text":"x"}"#)))
    }

    func testTheTimeIsShownForAReaderAndAnUnreadableOneAsGiven() {
        XCTAssertNotEqual(History.shownTime("2026-12-17T10:00:00Z"), "2026-12-17T10:00:00Z")
        XCTAssertEqual(History.shownTime("not a time"), "not a time")
    }
}
