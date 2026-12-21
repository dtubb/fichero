@testable import Fichero
import Testing

// #145 (2026-08-09): ⇧/⌘ clicks on a draggable row's NAME never reach
// List(selection:), so the tap fallback builds the proposal itself — same
// Finder semantics, same one commit seam. These pin the pure builder.
@Suite("sidebarFallbackProposal — Finder semantics for label clicks")
struct SidebarFallbackProposalTests {
    private let rows: [SidebarDestination] = [
        .document("a"), .document("b"), .document("c"), .document("d")
    ]

    @Test("plain click selects the clicked row alone")
    func plainClick() {
        let out = sidebarFallbackProposal(
            clicked: .document("c"), current: [.document("a")],
            anchor: .document("a"), orderedSiblings: rows,
            modifiers: (shift: false, command: false)
        )
        #expect(out == [.document("c")])
    }

    @Test("shift extends the contiguous range from the anchor, both directions")
    func shiftRange() {
        let down = sidebarFallbackProposal(
            clicked: .document("c"), current: [.document("a")],
            anchor: .document("a"), orderedSiblings: rows,
            modifiers: (shift: true, command: false)
        )
        #expect(down == [.document("a"), .document("b"), .document("c")])
        let up = sidebarFallbackProposal(
            clicked: .document("a"), current: [.document("c")],
            anchor: .document("c"), orderedSiblings: rows,
            modifiers: (shift: true, command: false)
        )
        #expect(up == [.document("a"), .document("b"), .document("c")])
    }

    @Test("shift with an anchor outside the sibling list still ADDS the row")
    func shiftCrossSectionUnions() {
        let out = sidebarFallbackProposal(
            clicked: .document("d"), current: [.search("s1")],
            anchor: .search("s1"), orderedSiblings: rows,
            modifiers: (shift: true, command: false)
        )
        #expect(out == [.search("s1"), .document("d")])
    }

    @Test("command toggles membership without touching the rest")
    func commandToggles() {
        let added = sidebarFallbackProposal(
            clicked: .document("b"), current: [.document("a")],
            anchor: .document("a"), orderedSiblings: rows,
            modifiers: (shift: false, command: true)
        )
        #expect(added == [.document("a"), .document("b")])
        let removed = sidebarFallbackProposal(
            clicked: .document("a"), current: [.document("a"), .document("b")],
            anchor: .document("a"), orderedSiblings: rows,
            modifiers: (shift: false, command: true)
        )
        #expect(removed == [.document("b")])
    }

    /// #8206: a PDF's page rows are `.document` destinations like list items, so the same clicks give the same
    /// selection over either (by position).
    @Test("the same clicks over a PDF's page rows and over item rows select the same positions")
    func pagesAndItemsSelectAlike() {
        let items: [SidebarDestination] = [.document("i1"), .document("i2"), .document("i3"), .document("i4")]
        let pages: [SidebarDestination] = [.document("p1"), .document("p2"), .document("p3"), .document("p4")]
        struct Click { let index: Int; let shift: Bool; let command: Bool }
        let clicks = [
            Click(index: 0, shift: false, command: false), Click(index: 2, shift: true, command: false),
            Click(index: 3, shift: false, command: true), Click(index: 1, shift: false, command: true),
            Click(index: 0, shift: true, command: false)
        ]
        func run(_ rows: [SidebarDestination]) -> [Set<Int>] {
            var current: Set<SidebarDestination> = []
            var anchor: SidebarDestination?
            return clicks.map { click in
                current = sidebarFallbackProposal(
                    clicked: rows[click.index], current: current, anchor: anchor, orderedSiblings: rows,
                    modifiers: (shift: click.shift, command: click.command)
                )
                if !click.shift { anchor = rows[click.index] }
                return Set(current.compactMap(rows.firstIndex(of:)))
            }
        }
        #expect(run(pages) == run(items))
    }
}
