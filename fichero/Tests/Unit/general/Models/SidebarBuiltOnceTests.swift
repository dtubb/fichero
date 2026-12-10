@testable import Fichero
import XCTest

/// `engine.launch.sidebar-built-once-and-no-focus-churn` (#7249): the sidebar group reads no workflow store, so the
/// observers must not rebuild it when workflows change. Source inspection, as `SidebarWorkflowVirtualTreeTests` does:
/// `buildLibraryGroup` needs a live library reference.
final class SidebarBuiltOnceTests: XCTestCase {
    private func source(_ path: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(path), encoding: .utf8)
    }

    func testTheGroupBuilderReadsNoWorkflowStore() throws {
        let builder = try source("Models/SidebarItemBuilder.swift")
        XCTAssertFalse(builder.contains("workflowStore."), "the builder reads a workflow store")
    }

    func testNoObserverRebuildsTheGroupOnAWorkflowChange() throws {
        let observers = try source("Views/Sidebar/Components/SidebarObservers.swift")
        XCTAssertFalse(observers.contains("reason: \"workflows\""), "a workflow change rebuilds the sidebar group")
    }
}
