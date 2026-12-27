//
//  ActivityStore+Archive.swift
//  Fichero
//
//  Archive, Show Archived and Put Back (`activity.pane.archive-old-runs`, #6583): the engine's `job.archive` /
//  `job.unarchive`, the archived list read on request.
//

import Foundation

extension ActivityStore {
    /// Archive job rows of their own (`activity.pane.archive-old-runs`, #6583): the engine's `job.archive`; each archived
    /// row leaves `backgroundJobs` in place and is kept for Show Archived and Put Back. Skipped ids (still going) are returned.
    @discardableResult
    func archiveJobs(ids: [String], states: [String]? = nil) async -> RunDeleteOutcome {
        do {
            let answer = try await activityService.archiveJobs(ids: ids, states: states)
            let gone = Set(answer.deletedIds)
            backgroundJobs.removeAll { gone.contains($0.id) }
            return RunDeleteOutcome(deletedIds: answer.deletedIds, skippedIds: answer.skippedIds)
        } catch {
            log.error("ActivityStore: archiveJobs failed \(error.localizedDescription, privacy: .public)")
            return RunDeleteOutcome(deletedIds: [], skippedIds: ids, failure: error.localizedDescription)
        }
    }

    /// Show Archived: the archived rows of this project, read once per request (`activity.pane.archive-old-runs`).
    func refreshArchivedJobs() async {
        do {
            archivedJobs = try await activityService.getBackgroundJobs(archived: true).jobs
            if let library {
                archivedRuns = try await activityService.listWorkflowRuns(limit: 200, archived: true).items
                    .map { historicalRun(from: $0, library: library) }
            }
        } catch {
            log.error("ActivityStore: archived jobs read failed \(error.localizedDescription, privacy: .public)")
        }
    }
}

extension ActivityStore {
    /// One person's Delete of this project's runs and jobs as ONE step on the window's stack (`activity.pane.one-undo-per-action`,
    /// #6599): the runs' `workflow_run.delete` (tried again while a run just stopped still reads running, `settling`) and the
    /// jobs' `job.delete`, filed together, so Edit › Undo puts every row back, the runs as they were (`workflow_run.undelete`).
    func deleteAsOneStep(ids: (threads: [String], jobs: [String]), stopRunning: Bool, settling: Bool,
                         actions: ActionsService, steps: WindowSteps?) async -> ActivityJobsOutcome {
        let (threadIds, jobIds) = ids
        var outcome = ActivityJobsOutcome()
        var removedRuns: [String] = []
        let total = threadIds.count + jobIds.count
        let parts: [(action: String, ids: [String])] = [("workflow_run.delete", threadIds), ("job.delete", jobIds)]
            .filter { !$0.ids.isEmpty }
        do {
            try await UndoableChange.batch(
                parts, named: { _ in UndoableChange.named("Delete", count: total, one: "Row", many: "Rows") },
                service: actions, steps: steps,
                afterEach: { [weak self] in
                    guard let self else { return }
                    runs.removeAll { !$0.isLive }
                    historicalRunsFetched = 0
                    await refreshBackgroundJobs()
                    refreshToken += 1
                },
                change: { part in
                    guard part.action == "workflow_run.delete" else {
                        let result = try await actions.invokeAction(
                            name: part.action, params: ActivityJobIdsParams(ids: part.ids, stopRunning: stopRunning ? true : nil))
                        outcome.done += result.resultListCounts["deleted_ids"] ?? 0
                        outcome.skipped += result.resultListCounts["skipped_ids"] ?? 0
                        return [result.auditId]
                    }
                    var written: [String] = [], pending = part.ids, tries = 0
                    repeat {
                        if tries > 0 { try? await Task.sleep(for: .seconds(1)) }
                        let result = try await actions.invokeAction(name: part.action, params: ActivityJobIdsParams(threadIds: pending))
                        written.append(result.auditId)
                        let deleted = Set(result.resultListStrings["deleted_ids"] ?? [])
                        removedRuns += pending.filter(deleted.contains)
                        pending = pending.filter { !deleted.contains($0) }
                        tries += 1
                    } while settling && !pending.isEmpty && tries < 10
                    outcome.done += part.ids.count - pending.count
                    outcome.skipped += pending.count
                    return written.filter { !$0.isEmpty }
            })
        } catch {
            log.error("ActivityStore: delete failed \(error.localizedDescription, privacy: .public)")
            outcome.failure = error.localizedDescription
        }
        runs.removeAll { removedRuns.contains($0.runId) }
        await refreshBackgroundJobs()
        refreshToken += 1
        return outcome
    }
}

extension ActivityStore {
    /// Archive Finished… and Archive Failed as ONE step (`activity.pane.one-undo-per-action`, #6599): the jobs of their own
    /// in `states` (`job.archive`) and the ended runs (`workflow_run.archive`) filed together, so Edit › Undo puts every row
    /// back (`job.unarchive`).
    func archiveAsOneStep(states: [String], threadIds: [String], actions: ActionsService, steps: WindowSteps?) async
        -> ActivityJobsOutcome {
        var outcome = ActivityJobsOutcome()
        var parts: [(action: String, params: ActivityJobIdsParams)] = [("job.archive", ActivityJobIdsParams(ids: [], states: states))]
        if !threadIds.isEmpty { parts.append(("workflow_run.archive", ActivityJobIdsParams(threadIds: threadIds))) }
        do {
            try await UndoableChange.batch(
                parts, named: { _ in outcome.done == 1 ? "Archive Row" : "Archive \(outcome.done) Rows" },
                service: actions, steps: steps,
                afterEach: { [weak self] in
                    guard let self else { return }
                    runs.removeAll { !$0.isLive }
                    historicalRunsFetched = 0
                    await refreshBackgroundJobs()
                    if !archivedJobs.isEmpty { await refreshArchivedJobs() }
                    refreshToken += 1
                },
                change: { part in
                    let result = try await actions.invokeAction(name: part.action, params: part.params)
                    outcome.done += result.resultListCounts["archived_ids"] ?? 0
                    outcome.skipped += result.resultListCounts["skipped_ids"] ?? 0
                    return (result.resultListCounts["archived_ids"] ?? 0) > 0 ? [result.auditId] : []
            })
        } catch {
            log.error("ActivityStore: archive failed \(error.localizedDescription, privacy: .public)")
            outcome.failure = error.localizedDescription
        }
        runs.removeAll { threadIds.contains($0.runId) }
        await refreshBackgroundJobs()
        refreshToken += 1
        return outcome
    }
}

/// What a job verb a person started did: how many rows it reached, how many it skipped, and the failure in words.
struct ActivityJobsOutcome: Equatable {
    var done = 0
    var skipped = 0
    var failure: String?
}

/// The parameters `job.delete`, `job.archive` and `job.unarchive` share: the rows, and Stop then Delete for a running one;
/// `workflow_run.archive` names its runs as `thread_ids`.
struct ActivityJobIdsParams: Encodable, Equatable {
    var ids: [String]?
    var threadIds: [String]?
    var stopRunning: Bool?
    /// `job.archive`: also every ended job of its own in these states (Archive Finished…, Archive Failed).
    var states: [String]?

    enum CodingKeys: String, CodingKey { case ids, threadIds = "thread_ids", stopRunning = "stop_running", states }
}

extension ActivityStore {
    /// Delete, Archive and Put Back as a person's change in a window (`undo.one-path`, #6583): the audited `job.delete` /
    /// `job.archive` / `job.unarchive` through the actions route, its row one step on the window's stack, so Edit › Undo
    /// takes it back through the engine's inverse (`job.undelete`, `job.unarchive`, `job.archive`). The jobs list, and
    /// the archived one, are read again after it and after each undo and redo.
    func performUndoable(_ action: String, ids: [String], stopRunning: Bool = false, named: String,
                         actions: ActionsService, steps: WindowSteps?) async -> ActivityJobsOutcome {
        let params = action == "workflow_run.archive"
            ? ActivityJobIdsParams(threadIds: ids)
            : ActivityJobIdsParams(ids: ids, stopRunning: stopRunning ? true : nil)
        do {
            let result = try await AuditedAction.run(
                action, params: params, actionName: named, actionsService: actions, steps: steps,
                afterChange: { [weak self] in
                    guard let self else { return }
                    await refreshBackgroundJobs()
                    if !archivedJobs.isEmpty || action != "job.delete" { await refreshArchivedJobs() }
                    if action != "job.delete" {
                        // An archived run leaves the runs list, a put-back one returns: the first page is read again.
                        runs.removeAll { !$0.isLive }
                        historicalRunsFetched = 0
                    }
                    refreshToken += 1
                })
            let counts = result.resultListCounts
            return ActivityJobsOutcome(done: counts["deleted_ids"] ?? counts["archived_ids"] ?? counts["ids"] ?? 0,
                                       skipped: counts["skipped_ids"] ?? 0)
        } catch {
            log.error("ActivityStore: \(action, privacy: .public) failed \(error.localizedDescription, privacy: .public)")
            return ActivityJobsOutcome(skipped: ids.count, failure: error.localizedDescription)
        }
    }

    /// Pause or resume all background work (the audited `background.pause`); the summary is read again at once so the
    /// controls turn. Returns the engine's refusal, in its words, or nil.
    func setBackgroundPaused(_ paused: Bool) async -> String? {
        do {
            _ = try await activityService.setBackgroundPaused(paused)
            await refreshBackgroundJobs()
            return nil
        } catch {
            return error.localizedDescription
        }
    }
}
