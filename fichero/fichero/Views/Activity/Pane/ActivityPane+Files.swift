//
//  ActivityPane+Files.swift
//  Fichero
//
//  A run's FILE rows, split from ActivityPane.swift for length (`activity.pane.one-outline-table`, #6441): one row per
//  document among the run's page nodes, a multi-page file once with its pages under it.
//

import Foundation

extension ActivityPane {
    /// A run's FILES: one row per distinct document among the page nodes of its tree, in the tree's order; its state the
    /// worst of its pages', its counts its pages; nil when the tree names no document (no disclosure). The pages of a
    /// multi-page file (the engine's `file_id`) are ONE file row, the pages under it (`multiPageFileRow`).
    static func files(of row: ActivityMonitorRow) -> [ActivityMonitorRow]? {
        var order: [String] = []
        var pages: [String: [ActivityMonitorRow]] = [:]
        for page in leaves(of: row) {
            guard let documentId = page.documentId else { continue }
            let file = page.fileId ?? documentId
            if pages[file] == nil { order.append(file) }
            pages[file, default: []].append(page)
        }
        guard !order.isEmpty else { return nil }
        return order.map { file in
            let id = "\(row.id)|file:\(file)"
            let nodes = pages[file] ?? []
            guard nodes.contains(where: { $0.fileId != nil }) else {
                return fileRow(id: id, documentId: file, pages: nodes, parent: row)
            }
            return multiPageFileRow(id: id, fileId: file, nodes: nodes, parent: row)
        }
    }

    /// A multi-page file's row: named by the file, its count its pages, its state the worst of theirs; under it one row
    /// per page (the worst of that page's runs, a failed page's reason on its row), in the tree's order.
    private static func multiPageFileRow(id: String, fileId: String, nodes: [ActivityMonitorRow],
                                         parent: ActivityMonitorRow) -> ActivityMonitorRow {
        var order: [String] = []
        var runs: [String: [ActivityMonitorRow]] = [:]
        for node in nodes {
            guard let page = node.documentId else { continue }
            if runs[page] == nil { order.append(page) }
            runs[page, default: []].append(node)
        }
        let pageRows = order.map { page in
            fileRow(id: "\(id)|page:\(page)", documentId: page, pages: runs[page] ?? [], parent: parent)
        }
        var row = fileRow(id: id, documentId: fileId, pages: pageRows, parent: parent)
        if let name = nodes.lazy.compactMap(\.fileName).first { row.name = name }
        row.children = pageRows
        return row
    }

    static func fileRow(id: String, documentId: String, pages: [ActivityMonitorRow],
                        parent: ActivityMonitorRow) -> ActivityMonitorRow {
        let first = pages.first
        var row = ActivityMonitorRow(
            id: id, kind: .page, libraryId: parent.libraryId, runRowID: parent.runRowID, runThreadId: parent.runThreadId,
            jobId: first?.jobId, name: first?.name ?? documentId, projectName: nil,
            phase: worst(pages.map(\.phase)), reason: pages.first { $0.phase == .failed }?.reason, workingOn: nil,
            done: pages.filter { $0.phase == .done }.count, total: pages.count,
            started: pages.compactMap(\.started).min(), seconds: sum(pages.compactMap(\.seconds)),
            costUsd: sum(pages.compactMap(\.costUsd)), tokens: pages.map(\.tokens).reduce(0, +),
            errors: pages.filter { $0.phase == .failed }.count, model: first?.model, isLive: false, children: nil
        )
        row.documentId = documentId
        row.engineKind = first?.engineKind
        row.ended = pages.compactMap(\.ended).max()
        return row
    }

    private static func sum(_ values: [Double]) -> Double? { values.isEmpty ? nil : values.reduce(0, +) }
}

extension ActivityPane {
    // MARK: - Run > Step > File (`activity.run.outline-current-row`, #7224, #7118)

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

    /// A recipe run's steps ARE the workflow runs it started (the engine's tree: the run's children carry `parent_id`), and the
    /// runs list names each of them as a run of its own. Those runs leave the top level and sit under their recipe run as its
    /// steps, in the tree's order; a step the tree gave no pages takes its run's (`activity.run.outline-current-row`, #7330).
    /// A run started on its own, under no recipe run, stays top level.
    static func underRecipeRuns(_ rows: [ActivityMonitorRow]) -> [ActivityMonitorRow] {
        let runs = Dictionary(rows.filter { $0.kind == .run }.compactMap { row in row.runThreadId.map { ($0, row) } },
                              uniquingKeysWith: { first, _ in first })
        var nested: Set<String> = []
        var out = rows.map { row -> ActivityMonitorRow in
            guard row.kind == .run, let steps = row.children else { return row }
            var row = row
            row.children = steps.map { step in
                guard step.kind == .step, let id = step.jobId, id != row.runThreadId, let own = runs[id] else { return step }
                nested.insert(own.id)
                var step = step
                if (step.children ?? []).isEmpty { step.children = own.children }
                return step
            }
            return row
        }
        out.removeAll { nested.contains($0.id) }
        return out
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
