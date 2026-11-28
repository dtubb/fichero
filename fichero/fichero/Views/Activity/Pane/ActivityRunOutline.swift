//
//  ActivityRunOutline.swift
//  Fichero
//
//  The outline model of an opened run: Run → Step → File/page → Tool (`activity.run.tree-steps-pages-tools`, #7118).
//  Pure functions over the job tree's rows: which rows show, which one is current, which done rows fold under a count.
//

import Foundation

enum ActivityRunOutline {
    /// One line of the opened outline.
    enum Line: Equatable {
        case row(id: String, depth: Int, isCurrent: Bool)
        /// Done rows folded under a count ("12 done") that opens on click; `parent` is the row whose done children they are.
        case doneFold(parent: String, count: Int, depth: Int)
    }

    /// The row working NOW: the deepest running row along the first running child of each level; nil when nothing runs.
    static func current(in row: ActivityMonitorRow) -> ActivityMonitorRow? {
        guard row.phase == .running else { return nil }
        for child in row.children ?? [] {
            if let deeper = current(in: child) { return deeper }
        }
        return row
    }

    /// The ids to expand so the current row shows: its ancestors, the root included. Empty when nothing runs or the person
    /// has scrolled away (the reveal waits until they select the run again).
    static func revealing(_ root: ActivityMonitorRow, scrolledAway: Bool) -> Set<String> {
        guard !scrolledAway, let now = current(in: root) else { return [] }
        var path: [String] = []
        func find(_ row: ActivityMonitorRow) -> Bool {
            if row.id == now.id { return true }
            for child in row.children ?? [] where find(child) {
                path.append(row.id)
                return true
            }
            return false
        }
        _ = find(root)
        return Set(path)
    }

    /// The lines of `root`'s outline: an expanded row lists its children, the done ones folded into one count line unless the
    /// fold is in `openFolds`; failed, running and waiting rows are never folded.
    static func lines(of root: ActivityMonitorRow, expanded: Set<String>, openFolds: Set<String> = []) -> [Line] {
        let now = current(in: root)?.id
        var out: [Line] = []
        func walk(_ row: ActivityMonitorRow, depth: Int) {
            out.append(.row(id: row.id, depth: depth, isCurrent: row.id == now))
            guard expanded.contains(row.id), let children = row.children else { return }
            let done = children.filter { $0.phase == .done }
            let folded = done.count > 1 && !openFolds.contains(row.id)
            if folded { out.append(.doneFold(parent: row.id, count: done.count, depth: depth + 1)) }
            for child in children where !(folded && child.phase == .done) { walk(child, depth: depth + 1) }
        }
        walk(root, depth: 0)
        return out
    }

    /// The verbs a selected page row offers: a failed page Retry and Show Page; any other none from here.
    static func verbs(of row: ActivityMonitorRow) -> [String] {
        row.kind == .page && row.phase == .failed ? ["Retry", "Show Page"] : []
    }
}
