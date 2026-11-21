//
//  GuestLibraryProblemBannerTests.swift
//  FicheroTests
//
//  `ios.project.problem-is-shown` (#6754): when the Mac refuses the project, serves none to this device, or cannot be
//  asked, the phone says which in one sentence where the items would be, with the buttons that fix it. Before this the
//  sentence was set on `LibraryManager.guestLibraryProblem` and no view read it.
//

@testable import Fichero
import Foundation
import Testing

struct GuestLibraryProblemBannerTests {
    @Test func theButtonsAreNamedAsTheSpecNamesThem() {
        #expect(GuestLibraryProblem.Action.chooseProject.title == "Choose Project…")
        #expect(GuestLibraryProblem.Action.reconnect.title == "Reconnect")
        #expect(GuestLibraryProblem.Action.pairAgain.title == "Pair Again…")
    }

    @Test func noProjectServedOffersChooseAndReconnect() {
        let problem = GuestLibraryProblem.noneServed
        #expect(problem.sentence == GuestLibraryChoice.noneServedWords)
        #expect(problem.actions == [.chooseProject, .reconnect])
    }

    @Test func aRefusedProjectOffersPairAgainAsItsSentenceSays() {
        let problem = GuestLibraryProblem.refused
        #expect(problem.sentence == GuestLibraryChoice.refusedWords)
        #expect(problem.actions == [.chooseProject, .reconnect, .pairAgain])
    }

    @Test func aMacThatNoLongerKnowsTheDeviceOffersPairAgain() {
        for status in [401, 403] {
            let error = APIError.httpError(statusCode: status, message: "")
            let problem = GuestLibraryProblem.asking(failedWith: error)
            #expect(problem.sentence == GuestLibraryChoice.problemWords(for: error))
            #expect(problem.actions == [.chooseProject, .reconnect, .pairAgain])
        }
    }

    @Test func aMacThatCannotBeAskedOffersNoPairAgain() {
        for error: Error in [URLError(.cannotConnectToHost), APIError.httpError(statusCode: 404, message: "")] {
            let problem = GuestLibraryProblem.asking(failedWith: error)
            #expect(problem.sentence == GuestLibraryChoice.problemWords(for: error))
            #expect(problem.actions == [.chooseProject, .reconnect])
        }
    }

    /// The property a view must read: the iOS window draws the bar from it, above whichever column is showing.
    @Test func theIOSWindowReadsTheProblem() throws {
        let root = try String(contentsOf: AppSource.root().appendingPathComponent("FicheroApp_iOS.swift"), encoding: .utf8)
        #expect(root.contains("libraryManager.guestLibraryProblem"))
        #expect(root.contains("GuestLibraryProblemBar("))
    }
}
