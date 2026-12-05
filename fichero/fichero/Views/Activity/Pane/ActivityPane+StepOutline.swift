//
//  ActivityPane+StepOutline.swift
//  Fichero
//
//  A run opens to its steps, a step to its files (`activity.run.outline-current-row`, #7224, #7118; supersedes the
//  files-only reading of `activity.pane.children-are-what-it-works-on`): Run > Step > File, each row with its state and
//  its own counts, the files already done folded under a count, the row working now found for the pane to reveal.
//

import Foundation

extension ActivityPane {
    /// `outline`, with each run row's children its STEPS and under a step its files (`files(of:)`): the done ones folded under
    /// one "N done" row while the step still has work left. A job of its own keeps what `outline` gave it.
    static func stepOutline(_ rows: [ActivityMonitorRow]) -> [ActivityMonitorRow] {
        let originals = Dictionary(rows.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return outline(rows).map { listed in
            guard listed.kind == .run, let original = originals[listed.id] else { return listed }
            var row = listed
            let steps = (original.children ?? []).filter { $0.kind == .step }
            guard !steps.isEmpty else { return row }
            row.children = steps.map { step in
                var step = step
                step.children = foldingDone(files(of: step) ?? [], in: step)
                return step
            }
            return row
        }
    }

    /// A step's files with the done ones under one row, "12 done", once something is left to do; a finished step lists its files.
    static func foldingDone(_ files: [ActivityMonitorRow], in step: ActivityMonitorRow) -> [ActivityMonitorRow] {
        let done = files.filter { $0.phase == .done }
        guard !done.isEmpty, done.count < files.count else { return files }
        var folded = ActivityMonitorRow(
            id: "\(step.id)|done", kind: .page, libraryId: step.libraryId, runRowID: step.runRowID, runThreadId: step.runThreadId,
            jobId: nil, name: "\(done.count) done", projectName: nil, phase: .done, reason: nil, workingOn: nil,
            done: done.count, total: done.count, started: nil, seconds: nil, costUsd: nil, tokens: 0, errors: 0, model: nil,
            isLive: false, children: done)
        folded.isFoldOfDone = true
        return [folded] + files.filter { $0.phase != .done }
    }

    /// The row working NOW: the first running file under the first running step of the first running run, for the pane to
    /// scroll to and highlight unless the person has scrolled away; its ancestors' ids come from `ancestors(of:in:)`.
    static func currentRowId(in rows: [ActivityMonitorRow]) -> String? {
        for run in rows where run.phase == .running {
            for step in (run.children ?? []) where step.phase == .running {
                if let file = (step.children ?? []).first(where: { $0.phase == .running && !$0.isFoldOfDone }) { return file.id }
                return step.id
            }
            return run.id
        }
        return nil
    }

    /// The ids to disclose so `id` is visible: its run and its step.
    static func ancestors(of id: String, in rows: [ActivityMonitorRow]) -> [String] {
        for run in rows {
            for step in run.children ?? [] {
                if step.id == id { return [run.id] }
                if (step.children ?? []).contains(where: { $0.id == id }) { return [run.id, step.id] }
            }
        }
        return []
    }
}
