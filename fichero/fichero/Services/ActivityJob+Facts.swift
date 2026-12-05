//
//  ActivityJob+Facts.swift
//  Fichero
//
//  What a row says beyond its state (`activity.pane.row-says-what-ran-on-what`, `activity.pane.failure-with-its-fix-in-the-row`,
//  #6441, #6354): its stages, what it ran on, and its failure with the fix, as the engine's list row carries them.
//

import Foundation

extension ActivityJob {
    struct Failure: Equatable {
        let kind: String
        let words: String
        let fix: String
        /// The actions' kinds in the order to offer them: resume, retry, open-settings, choose-model, report-bug, reconnect.
        let actions: [String]
        /// The table row's words, at most eight (`run.fail.kinds-table`'s column); empty from an engine before them.
        var rowWords: String = ""
        /// The kept export a Choose Folder… is for (the `choose-folder` action's control, #6588).
        var folderFor: String?
        /// The provider a `no-credit` pause names, by display name (`recipes-run.credit.out-of-credit-pauses-and-asks`, #6675).
        var provider: String?
        /// The control the `open-settings` action names (`settings.ai.providers`): Settings opens on the tab that holds it.
        var settingsControl: String?
        var primaryAction: String? { actions.first }
    }

    /// A failed row's line: the failure's `words` first and its `fix` under them; the row's `reason` for a row with no `failure`
    /// (an engine from before it); nil when it has neither (`run.fail.activity-says-the-kind`).
    var failureLine: String? {
        if let failure { return FailureAlertPrompt.message(why: failure.words, fix: failure.fix) }
        guard let reason, !reason.isEmpty else { return nil }
        return reason
    }

    /// One of a recipe run's stages, as the engine counts it: Set Up's order, its state and its pages.
    struct Stage: Equatable {
        let title: String
        let state: String
        let done: Int
        let total: Int
        /// The files an import's stage is on now, by name (`activity.pane.names-what-it-works-on`).
        var inFlight: [String] = []
    }

    struct RanOver: Equatable {
        let kind: String
        let count: Int
        let name: String?

        /// "Register 3 · 120 pages", "14 pages": what it ran over, never an id (`activity.pane.row-says-what-ran-on-what`).
        var words: String {
            let unit = kind == "folder" ? (count == 1 ? "file" : "files") : (count == 1 ? "page" : "pages")
            let counted = count >= 1 ? "\(count) \(unit)" : ""
            return [name ?? "", counted].filter { !$0.isEmpty }.joined(separator: " · ")
        }
    }
}
