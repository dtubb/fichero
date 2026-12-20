//
//  ActivityPaneOutlineTests.swift — `activity.pane.one-outline-table` (#6441): ONE flat table, sorted by state then start,
//  no section rows, TWO levels (a run and its files). Breaks if sections, steps or a third level come back.
//

@testable import Fichero
import Foundation
import Testing

struct ActivityPaneOutlineTests {
    typealias Fix = ActivityPaneFixture

    /// `activity.pane.needs-you-first` (#6599, supersedes the plain state-then-start order): what needs the person first.
    @Test("rows sort by what needs you first: failed and paused for a cause, then running, then waiting, then done, newest first")
    func flatOrder() {
        var mine = Fix.row("paused-by-you", .paused, started: Fix.day.addingTimeInterval(30))
        mine.reason = "Paused by you"
        let rows = ActivityPane.outline([
            Fix.row("done-old", .done, started: Fix.day), Fix.row("failed", .failed, started: Fix.day),
            Fix.row("running", .running), Fix.row("done-new", .done, started: Fix.day.addingTimeInterval(60)),
            Fix.row("paused", .paused, started: Fix.day.addingTimeInterval(10)), Fix.row("waiting", .waiting), mine
        ])
        #expect(rows.map(\.id) == ["paused", "failed", "running", "paused-by-you", "waiting", "done-new", "done-old"])
    }

    @Test("a run opens to its files, one per document, never to its steps; a file holds its pages' worst state")
    func twoLevels() throws {
        let run = try #require(ActivityPane.outline([Fix.letters]).first)
        let files = try #require(run.children)
        #expect(files.map(\.documentId) == ["p1", "p2"])
        #expect(files.allSatisfy { $0.kind == .page && $0.children == nil }, "two levels: a file has no rows under it")
        #expect(files[1].phase == .failed, "p2 failed once: the failure shows over the done reads")
        #expect(files[1].total == 3, "p2's three page runs: Segment, Read, Read again")
        #expect(!files.contains { $0.kind == .step })
    }

    @Test("a run over three documents opens to three file rows; a register's pages are one file row that opens to its pages")
    func aMultiPageFileIsOneRowOverItsPages() throws {
        var lost = Fix.page("read-r2", .failed, doc: "r2", of: "register", named: "register.pdf")
        lost.reason = "no lines found"
        let pages = [Fix.page("seg-r1", .done, doc: "r1", of: "register", named: "register.pdf"),
                     Fix.page("seg-r2", .done, doc: "r2", of: "register", named: "register.pdf"),
                     Fix.page("read-r1", .done, doc: "r1", of: "register", named: "register.pdf"), lost,
                     Fix.page("read-r3", .running, doc: "r3", of: "register", named: "register.pdf")]
        let singles = [Fix.page("read-a", .done, doc: "a"), Fix.page("read-b", .done, doc: "b"), Fix.page("read-c", .done, doc: "c")]
        let run = Fix.row("recipe", .running, kind: .run, name: "Registers", children: [
            Fix.row("read", .running, kind: .step, name: "Read", children: singles + pages)
        ])

        let files = try #require(ActivityPane.outline([run]).first?.children)

        #expect(files.map(\.documentId) == ["a", "b", "c", "register"], "three documents, then the register once")
        #expect(files.prefix(3).allSatisfy { $0.children == nil }, "a document of one page has no further disclosure")
        let register = try #require(files.last)
        #expect(register.name == "register.pdf" && register.id == "recipe|file:register")
        #expect(register.done == 1 && register.total == 3, "its count is its pages, not their runs")
        #expect(register.phase == .failed, "the failure shows over the page still running")
        let under = try #require(register.children)
        #expect(under.map(\.documentId) == ["r1", "r2", "r3"], "one row per page, in the tree's order")
        #expect(under.map(\.phase) == [.done, .failed, .running] && under.allSatisfy { $0.kind == .page && $0.children == nil })
        #expect(under[1].reason == "no lines found", "the failed page's reason reads on its row")
        var shown = run
        shown.children = files
        #expect(ActivityPane.row("recipe|file:register|page:r2", in: [shown])?.documentId == "r2", "a page row is found by its id")
    }

    /// `activity.pane.children-are-what-it-works-on` (#6599): a job of its own opens to the files in flight, by name.
    @Test("a thumbnails queue with two pages in flight opens to those two files by name; none in flight, no disclosure")
    func queueOpensToItsFilesInFlight() throws {
        let queue = Fix.row("waiting:thumbnail", .waiting, kind: .job, total: 14)
        let items = [ActivityQueuedItem(id: "q1", subject: "d1", state: "running", name: "IMG_0412.jpg"),
                     ActivityQueuedItem(id: "q2", subject: "d2", state: "running", name: "IMG_0413.jpg"),
                     ActivityQueuedItem(id: "q3", subject: "d3", state: "waiting", name: "IMG_0414.jpg")]
        let row = try #require(ActivityPane.outline(ActivityPane.withQueuedFiles([queue], queued: ["thumbnail": items])).first)
        #expect(row.children?.map(\.name) == ["IMG_0412.jpg", "IMG_0413.jpg"])
        #expect(row.children?.allSatisfy { $0.kind == .page && $0.children == nil } == true)
        let idle = ActivityPane.withQueuedFiles([queue], queued: ["thumbnail": [items[2]]])
        #expect(ActivityPane.outline(idle).first?.children == nil)
    }

    @Test("a job with no tree has no disclosure")
    func noTreeNoDisclosure() {
        #expect(ActivityPane.outline([Fix.row("thumbs", .waiting)]).first?.children == nil)
    }

    @Test("the disclosure state is remembered per pane, and survives a relaunch through the stored prefs")
    func rememberedDisclosure() {
        let data = ActivityPanePrefs.store(Data(), key: "pane-a") { $0.expanded.insert("letters") }
        #expect(ActivityPanePrefs.load(data, key: "pane-a").expanded == ["letters"])
        #expect(ActivityPanePrefs.load(data, key: "pane-b").expanded.isEmpty, "another pane keeps its own")
    }

    @Test("a column header sorts the top-level rows and keeps each run's files in tree order; no sort keeps the outline's")
    func sortedByAColumn() {
        let outline = ActivityPane.outline([ActivityPaneFixture.letters, ActivityPaneFixture.names])
        #expect(ActivityPane.sorted(outline, by: []).map(\.id) == outline.map(\.id))
        let byName = ActivityPane.sorted(outline, by: [KeyPathComparator(\.name)])
        #expect(byName.map(\.name) == ["Letters", "Names"])
        #expect(ActivityPane.sorted(outline, by: [KeyPathComparator(\.name, order: .reverse)]).map(\.name) == ["Names", "Letters"])
        #expect(byName.first?.children?.map(\.id) == outline.first { $0.id == "letters" }?.children?.map(\.id))
        #expect(ActivityPane.sorted(outline, by: [KeyPathComparator(\.stateRankKey)]).first?.id == "names", "running sorts first")
    }

    /// #8189: sorting a column header quit the app; not reproduced, hardened to a total order.
    @Test("every column sorts rows with missing and non-finite values both ways, without trapping, in a stable order")
    func sortsEveryColumnWithMissingValues() {
        let kinds: [ActivityMonitorRow.Kind] = [.run, .job, .page, .step]
        let rows: [ActivityMonitorRow] = (0..<300).map { idx in
            var row = Fix.row("r\(idx)", [.done, .running, .failed, .waiting, .paused][idx % 5], kind: kinds[idx % 4],
                              name: idx % 7 == 0 ? "" : "Run \(idx % 11)", model: idx % 3 == 0 ? nil : "Kraken \(idx % 4)",
                              started: idx % 4 == 0 ? nil : Fix.day.addingTimeInterval(Double(idx % 9)),
                              costUsd: idx % 5 == 0 ? nil : (idx % 13 == 0 ? .nan : Double(idx % 6)))
            row.seconds = idx % 6 == 0 ? nil : (idx % 17 == 0 ? .infinity : (idx % 19 == 0 ? .nan : Double(idx % 8)))
            return row
        }
        let columns: [KeyPathComparator<ActivityMonitorRow>] = [
            KeyPathComparator(\.name), KeyPathComparator(\.stateRankKey), KeyPathComparator(\.secondsKey),
            KeyPathComparator(\.costKey), KeyPathComparator(\.modelKey), KeyPathComparator(\.startedKey)
        ]
        for column in columns {
            for order in [SortOrder.forward, .reverse] {
                var comparator = column
                comparator.order = order
                let sorted = ActivityPane.sorted(rows, by: [comparator])
                #expect(Set(sorted.map(\.id)) == Set(rows.map(\.id)) && sorted.count == rows.count)
                #expect(ActivityPane.sorted(rows.reversed(), by: [comparator]).map(\.id) == sorted.map(\.id), "ties break by id")
            }
        }
    }

    @Test("a time that is not a finite number reads as empty; it never traps Int()")
    func nonFiniteDuration() {
        #expect(ActivityMonitorRow.duration(.nan) == "" && ActivityMonitorRow.duration(.infinity) == "")
    }

    /// `activity.window.acts-on` (#5839, ruled 2026-11-23): the pane's file rows under a run row ARE the list; the counts are the Trail.
    @Test("a running recipe run says its trail and opens to its files, each with its state and a failed page's reason")
    func runRowOpensToItsFilesWithStateAndReason() throws {
        var failed = Fix.page("r-p2", .failed, doc: "p2", model: "Kraken")
        failed.reason = "no lines found"
        var run = Fix.row("recipe", .running, kind: .run, name: "Letters", children: [
            Fix.row("read", .running, kind: .step, name: "Read", model: "Kraken",
                    children: [Fix.page("r-p1", .done, doc: "p1", model: "Kraken"), failed,
                               Fix.page("r-p3", .running, doc: "p3", model: "Kraken")])
        ])
        run.trail = "Segment ✓ → Read ▶ 1/3"
        let row = try #require(ActivityPane.outline([run]).first)
        #expect(ActivityPane.progressLine(row) == "Segment ✓ → Read ▶ 1/3", "the Trail is the count")
        let files = try #require(row.children)
        #expect(files.map(\.documentId) == ["p1", "p2", "p3"])
        #expect(files.map(\.phase) == [.done, .failed, .running])
        #expect(files[1].reason == "no lines found", "the failed page's reason is on its row")
    }
}

/// `activity.run.outline-current-row` (#7224, #7118): a run opens to its steps, a step to its files.
struct ActivityPaneStepOutlineRunTests {
    typealias Fix = ActivityPaneFixture

    private func threeFileRun(_ phases: [ActivityMonitorRow.Phase], runPhase: ActivityMonitorRow.Phase) -> ActivityMonitorRow {
        let files = zip(["a", "b", "c"], phases).map { Fix.page("read-\($0)", $1, doc: $0) }
        var run = Fix.row("run", runPhase, kind: .run, name: "Read letters", children: [
            Fix.row("read", runPhase, kind: .step, name: "Read", children: files, done: phases.filter { $0 == .done }.count, total: 3)
        ])
        run.stepsDone = runPhase == .done ? 1 : 0
        run.stepsTotal = 1
        return run
    }

    @Test("mid-step: the run says 0 of 1 steps, the step opens to a folded '1 done' and the two files left; the working one is current")
    func midStep() throws {
        let rows = ActivityPane.stepOutline([threeFileRun([.done, .running, .waiting], runPhase: .running)])
        let run = try #require(rows.first)
        #expect(ActivityPane.progressLine(run) == "0 of 1 steps")
        let step = try #require(run.children?.first)
        #expect(step.kind == .step && step.done == 1 && step.total == 3)
        let shown = try #require(step.children)
        #expect(shown.map(\.name) == ["1 done", "Page b", "Page c"])
        #expect(shown[0].isFoldOfDone && shown[0].children?.map(\.documentId) == ["a"])
        #expect(ActivityPane.currentRowId(in: rows) == "read|file:b")
        #expect(ActivityPane.ancestors(of: "read|file:b", in: rows) == ["run", "read"])
    }

    @Test("at the end: 1 of 1 steps, the three files listed with nothing folded, nothing current")
    func atTheEnd() throws {
        let rows = ActivityPane.stepOutline([threeFileRun([.done, .done, .done], runPhase: .done)])
        let run = try #require(rows.first)
        #expect(ActivityPane.progressLine(run) == "1 of 1 steps")
        let files = try #require(run.children?.first?.children)
        #expect(files.map(\.documentId) == ["a", "b", "c"] && files.allSatisfy { !$0.isFoldOfDone })
        #expect(ActivityPane.currentRowId(in: rows) == nil)
    }

    @Test("a failed file keeps its reason on its row and stays out of the fold")
    func failedStaysVisible() throws {
        var run = threeFileRun([.done, .failed, .running], runPhase: .running)
        run.children?[0].children?[1].reason = "no lines found"
        let shown = try #require(ActivityPane.stepOutline([run]).first?.children?.first?.children)
        let failed = try #require(shown.first { $0.phase == .failed })
        #expect(failed.reason == "no lines found")
    }
}

/// `activity.run.outline-current-row` (#7330): a recipe run's steps are the runs it started, listed under it, never beside it.
struct ActivityPaneRecipeStepsTests {
    typealias Fix = ActivityPaneFixture

    private func run(_ id: String, thread: String, children: [ActivityMonitorRow]? = nil) -> ActivityMonitorRow {
        var row = Fix.row(id, .running, kind: .run, name: id, children: children)
        row.runThreadId = thread
        return row
    }

    private func stage(_ thread: String, name: String) -> ActivityMonitorRow {
        Fix.row("lib|\(thread)", .running, kind: .step, name: name, jobId: thread)
    }

    @Test("a recipe run discloses its step rows from the engine tree, a step its file rows; the stage runs leave the top level")
    func recipeRunDisclosesItsStepsAndTheirFiles() throws {
        let recipe = run("recipe", thread: "t-recipe", children: [stage("t-read", name: "Transcribe (Kraken)"),
                                                                  stage("t-review", name: "Review the Reading")])
        let transcribe = run("transcribe", thread: "t-read", children: [
            Fix.row("t-read-step", .running, kind: .step, name: "Read",
                    children: [Fix.page("p-a", .running, doc: "a"), Fix.page("p-b", .running, doc: "b")])])
        let alone = run("alone", thread: "t-alone")
        let listed = ActivityPane.underRecipeRuns([recipe, transcribe, run("review", thread: "t-review"), alone])
        let shown = ActivityPane.stepOutline(listed)
        #expect(Set(shown.map(\.id)) == ["recipe", "alone"], "a run on its own stays top level; a stage run is not a row beside its recipe")
        let steps = try #require(shown.first { $0.id == "recipe" }?.children)
        #expect(steps.map(\.name) == ["Transcribe (Kraken)", "Review the Reading"], "the tree's order")
        #expect(steps[0].children?.compactMap(\.documentId).sorted() == ["a", "b"], "a step opens to its files")
    }
}
