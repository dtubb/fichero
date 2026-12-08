//
//  ActivityPane+Row.swift
//  Fichero
//
//  The Activity pane's row pieces, split from ActivityPane.swift for length: the one state glyph
//  (`activity.pane.one-glyph-per-state`), the one column table (`activity.pane.default-columns`) and the row's words
//  (`activity.pane.text-budget`).
//

import Foundation
import SwiftUI

extension ActivityPane {
    // MARK: - One glyph per state

    /// The state's ONE glyph (nil symbol = the system spinner), its word for the tooltip and VoiceOver, and whether it is
    /// drawn red (a failure) or green (done, `activity.pane.done-is-green`); everything else is secondary.
    struct Glyph: Equatable {
        let symbol: String?
        let word: String
        let isFailure: Bool
        var isSuccess = false

        /// Red for a failure, green for done, secondary for the rest: the table and the Inspector draw it alike.
        var tint: AnyShapeStyle {
            isFailure ? AnyShapeStyle(.red) : isSuccess ? AnyShapeStyle(.green) : AnyShapeStyle(.secondary)
        }
    }

    static func glyph(_ row: ActivityMonitorRow) -> Glyph {
        if let transient = row.transientState { return Glyph(symbol: nil, word: transient, isFailure: false) }
        switch row.phase {
        case .running: return Glyph(symbol: nil, word: "Running", isFailure: false)
        // Blocked, not waiting: the lock, the blocker named in the tooltip only (`activity.pane.blocked-under-its-blocker`).
        case .waiting:
            return row.blockedBy != nil ? Glyph(symbol: "lock.circle", word: "Blocked", isFailure: false)
                : Glyph(symbol: "circle", word: "Waiting", isFailure: false)
        case .paused, .interrupted: return Glyph(symbol: "pause.circle", word: "Paused", isFailure: false)
        case .cancelled: return Glyph(symbol: "stop.circle", word: "Stopped", isFailure: false)
        case .done: return Glyph(symbol: "checkmark.circle.fill", word: "Done", isFailure: false, isSuccess: true)
        case .partial: return Glyph(symbol: "checkmark.circle", word: "Done, some failed", isFailure: false, isSuccess: true)
        case .failed: return Glyph(symbol: "xmark.circle.fill", word: "Failed", isFailure: true)
        case .notRun: return Glyph(symbol: "minus", word: "Skipped", isFailure: false)
        case .unknown: return Glyph(symbol: "questionmark.circle", word: row.stateText, isFailure: false)
        }
    }

    // MARK: - The page in view

    /// The tooltip and VoiceOver words of the eye (#6442); the row itself says nothing more.
    static let inViewWord = "Next: the page in view"

    /// A waiting row whose jobs go next because the person has their page open.
    static func isNextForThePageInView(_ row: ActivityMonitorRow) -> Bool {
        row.inView > 0 && row.phase == .waiting
    }

    /// The pages done by the runs the table lists, as their own rows read (80 of 90 reads 80): the footer's figure
    /// (`activity.run.footer-counts-its-runs`, #7224), never the history's finished-job count, which can read 0 beside them.
    static func pagesDoneByRuns(_ rows: [ActivityMonitorRow]) -> Int {
        rows.filter { $0.kind == .run }.reduce(0) { $0 + $1.done }
    }

    /// The status bar's figures for it: "3 for the page in view · 212 more"; nil when nothing is in view.
    static func inViewFigures(_ rows: [ActivityMonitorRow]) -> String? {
        let waiting = rows.filter { $0.phase == .waiting && $0.blockedBy == nil }
        let inView = waiting.reduce(0) { $0 + $1.inView }
        guard inView > 0 else { return nil }
        let more = waiting.reduce(0) { $0 + max($1.total, 1) } - inView
        return more > 0 ? "\(inView) for the page in view · \(more) more" : "\(inView) for the page in view"
    }

    // MARK: - Blocked under its blocker

    /// The rows with blocked work listed UNDER what blocks it (`activity.pane.blocked-under-its-blocker`, #6593): under
    /// the row of the job that blocks it, else under one row for the need ("Search model bge-m3") when no listed job
    /// supplies it. The blocker's words are said once, on the blocker; a blocked row is never a top-level row of its
    /// own.
    static func underBlockers(_ rows: [ActivityMonitorRow]) -> [ActivityMonitorRow] {
        let blocked = rows.filter { $0.blockedBy != nil && $0.phase == .waiting }
        guard !blocked.isEmpty else { return rows }
        var out = rows.filter { !($0.blockedBy != nil && $0.phase == .waiting) }
        var needs: [String: Int] = [:]
        for row in blocked {
            let blocker = row.blockedBy ?? ""
            if let index = out.firstIndex(where: { ($0.ownJobId ?? $0.jobId) == blocker }) {
                out[index].children = (out[index].children ?? []) + [row]
            } else if let index = needs[blocker] {
                out[index].children?.append(row)
            } else {
                var need = ActivityMonitorRow(
                    id: "\(row.libraryId?.uuidString ?? "")|need:\(blocker)", kind: .job, libraryId: row.libraryId,
                    runRowID: nil, runThreadId: nil, jobId: nil, name: needName(blocker), projectName: row.projectName,
                    phase: .waiting, reason: row.reason, workingOn: nil, done: 0, total: 0, started: nil, seconds: nil,
                    costUsd: nil, tokens: 0, errors: 0, model: nil, isLive: false, children: [row])
                need.engineKind = "need"
                needs[blocker] = out.count
                out.append(need)
            }
        }
        return out
    }

    /// A typed need in words: "model:embeddings:bge-m3" is "Search model bge-m3", another runtime's model "Model
    /// <name>", a key "Key for <provider>", a folder "Folder <name>"; anything else as it is.
    static func needName(_ blocker: String) -> String {
        let parts = blocker.split(separator: ":", maxSplits: 2).map(String.init)
        switch (parts.first, parts.count) {
        case ("model", 3): return parts[1] == "embeddings" ? "Search model \(parts[2])" : "Model \(parts[2])"
        case ("model", 2): return "Model \(parts[1])"
        case ("key", 2): return "Key for \(parts[1])"
        case ("folder", 2): return "Folder \((parts[1] as NSString).lastPathComponent)"
        default: return blocker
        }
    }

    // MARK: - The one column table

    /// The table's columns, and no others (`activity.pane.default-columns`): the six on by default, the four a person
    /// turns on from the header's menu. The raw value is the column's customization id, remembered per pane.
    enum Column: String, CaseIterable {
        case source, name, state, trail, time, cost, model, startedBy, started, kind, tokens, toFinish, runsOn, lane

        var isOnByDefault: Bool { Tab.runs.columns.contains(self) }

        /// The State column's least width: its glyph, the eye and one small control (the row's button and the words draw
        /// only in what is left, cut with a tooltip), and the Steps column's: it never needs to be drawn over (#7330).
        static let glyphWidth = 16.0, controlWidth = 22.0, cellSpacing = 6.0
        static let stateMinWidth = glyphWidth + 2 * (controlWidth + cellSpacing) + 2 * cellSpacing
        static let trailMinWidth = 80.0

        /// The column's title on a tab (decision 23): the Files tab names its rows File and its date Last Run, the Cost tab
        /// its dollars Spent; every other title is the column's own.
        func title(in tab: Tab) -> String {
            switch (self, tab) {
            case (.name, .files): "File"
            case (.started, .files): "Last Run"
            case (.cost, .cost): "Spent"
            default: title
            }
        }

        var title: String {
            switch self {
            case .source: ""
            case .name: "Name"
            case .state: "State"
            case .trail: "Steps"
            case .time: "Time"
            case .cost: "Cost"
            case .model: "Model"
            case .startedBy: "Started By"
            case .started: "Started"
            case .kind: "Kind"
            case .tokens: "Tokens"
            case .toFinish: "To Finish"
            case .runsOn: "Runs On"
            case .lane: "Lane"
            }
        }
    }

    // MARK: - The row's words (the text budget, `activity.pane.text-budget`)

    /// The State cell's words: none for a row its glyph says alone; a failed or held row its line of at most eight words
    /// (the failure kind's own row words, never a sentence cut short).
    /// Pages that failed for the same reason collapse into the one line with their count ("No credit left · 12 pages").
    static func stateLine(_ row: ActivityMonitorRow) -> String {
        guard row.phase == .failed || row.phase == .partial || row.phase == .paused || row.phase == .interrupted else {
            return ""
        }
        let failedPages = row.kind == .page ? [] : leaves(of: row).filter { $0.phase == .failed }
        let pageLines = Set(failedPages.map(ownLine))
        let line = ownLine(row).isEmpty ? (pageLines.count == 1 ? pageLines.first ?? "" : "") : ownLine(row)
        guard !line.isEmpty else { return "" }
        if failedPages.count > 1, pageLines == [line], words(line) + 3 <= wordBudget {
            return "\(line) · \(failedPages.count) pages"
        }
        return line
    }

    /// A row's own line: its failure kind's row words, else a reason short enough to be one.
    private static func ownLine(_ row: ActivityMonitorRow) -> String {
        if let words = row.failure?.rowWords, !words.isEmpty { return trimmed(words) }
        guard let reason = row.reason, !reason.isEmpty else { return "" }
        return words(reason) <= wordBudget ? trimmed(reason) : ""
    }

    /// The Steps cell: the trail of a recipe run, else "12 of 40" while it has counts.
    static func progressLine(_ row: ActivityMonitorRow) -> String {
        if !row.trail.isEmpty { return row.trail }
        // A run says its progress in Steps (`activity.run.outline-current-row`, #7224, #7118).
        if row.kind == .run, row.stepsTotal > 0 { return "\(row.stepsDone) of \(row.stepsTotal) steps" }
        // One item counts nothing: "0 of 1" and "1 of 1" only repeat the state glyph (#6588).
        guard row.total > 1, !row.looksWaiting else { return row.ranOnText ?? "" }
        return "\(row.done) of \(row.total)"
    }

    /// The Time cell: the time left while it runs, its duration once ended; never a clock time and never both.
    static func timeLine(_ row: ActivityMonitorRow) -> String {
        if row.phase == .running, let left = row.remainingSeconds { return "\(ActivityMonitorRow.duration(left)) left" }
        return row.secondsText
    }

    /// The Cost cell: "$0.42 · ~$1.10 more" while it runs, "$0.42" once ended; blank for local work (the engine's null);
    /// "Free" for cloud calls priced at $0 (the engine's 0.0, #6598); "Not priced" when a call under it had no price;
    /// never "$0.00" (`activity.pane.row-and-inspector-agree`).
    static func costLine(_ row: ActivityMonitorRow) -> String {
        let text = ActivityTrail.cost(spentUsd: row.costUsd, estimateUsd: row.phase.isLive ? row.costEstimateUsd : nil)
        if !text.isEmpty { return text }
        if row.costUsd == 0 { return "Free" }
        return row.costUsd == nil && row.tokens > 0 ? "Not priced" : ""
    }

    /// The Started By cell (`activity.window.started-by`, #5354): who or what started the row, in words; nothing for a run's own rows.
    static func startedByLine(_ row: ActivityMonitorRow) -> String {
        ActivityDetails.startedByWords(row.startedBy) ?? ""
    }

    /// Every cell's words a row draws, the name aside (exempt: a name is cut with a middle ellipsis).
    static func cellWords(_ row: ActivityMonitorRow) -> [String] {
        [stateLine(row), timeLine(row), costLine(row)].filter { !$0.isEmpty }
    }

    /// The columns whose cell is empty for every row, however deep: the table hides them (#7330). Source, Name, State and
    /// Kind are never listed: they draw a glyph or the row's own name.
    static func emptyColumns(in rows: [ActivityMonitorRow]) -> Set<Column> {
        func flat(_ rows: [ActivityMonitorRow]) -> [ActivityMonitorRow] { rows.flatMap { [$0] + flat($0.children ?? []) } }
        let all = flat(rows)
        let cells: [(Column, (ActivityMonitorRow) -> String)] = [
            (.trail, progressLine), (.time, timeLine), (.cost, costLine), (.model, { $0.model ?? "" }),
            (.startedBy, startedByLine), (.started, { $0.started.map { _ in "x" } ?? "" }),
            (.tokens, { $0.tokens > 0 ? "x" : "" }), (.toFinish, toFinishLine), (.runsOn, whereLine), (.lane, { $0.lane ?? "" })
        ]
        return Set(cells.filter { column, text in !all.contains { !text($0).isEmpty } }.map(\.0))
    }

    static let wordBudget = 8

    /// Whitespace tokens, the budget's unit.
    static func words(_ text: String) -> Int { text.split(whereSeparator: \.isWhitespace).count }

    /// A line holds no sentence: a closing full stop is dropped.
    private static func trimmed(_ text: String) -> String {
        var text = text.trimmingCharacters(in: .whitespaces)
        while text.hasSuffix(".") { text.removeLast() }
        return text
    }
}
