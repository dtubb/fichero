import FicheroCore
import SwiftUI

/// One statement's History in the Inspector (#7972): its versions in order, each with what changed, who or what
/// made it, the verdict, the reason and the time, and Revert to This Version (undoable in the engine).
struct StatementHistoryView: View {
    let claimId: String
    /// Sends a revert and re-reads the statements; the failure is shown here.
    let onReverted: () -> Void

    @Environment(SegmentService.self) private var segmentService: SegmentService?
    @Environment(ActionStore.self) private var actionStore: ActionStore?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @State private var versions: [StatementHistory.Version] = []
    @State private var evidenceChanged = false
    @State private var failure: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if evidenceChanged {
                Label("Its evidence changed", systemImage: "exclamationmark.triangle")
                    .font(.caption).foregroundStyle(.orange)
                    .accessibilityIdentifier("inspector.statement.history.evidence-changed")
            }
            if versions.count <= 1 {
                Text("No earlier versions").font(.caption).foregroundStyle(.secondary)
            }
            ForEach(versions.reversed()) { version in
                versionRow(version)
            }
            if let failure { Text(failure).font(.caption).foregroundStyle(.red) }
        }
        .padding(.leading, 8)
        .accessibilityIdentifier(StatementHistory.historyIdentifier)
        .task(id: claimId) { await load() }
    }

    private func versionRow(_ version: StatementHistory.Version) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 4) {
                Text("Version \(version.number)").font(.caption.bold())
                if version.isCurrent { Text("current").font(.caption2).foregroundStyle(.secondary) }
                if let actor = version.actor {
                    Label(actor.name, systemImage: actor.symbol).font(.caption2).foregroundStyle(.secondary)
                }
                if let time = version.time {
                    Text(StatementHistory.shownTime(time)).font(.caption2).foregroundStyle(.secondary)
                }
            }
            ForEach(version.changes, id: \.field) { change in
                Text("\(change.field): \(change.oldValue) → \(change.newValue)")
                    .font(.caption).lineLimit(3)
            }
            if let verdict = version.verdict {
                Text(verdict).font(.caption2).foregroundStyle(.secondary)
            }
            if let reason = version.reason {
                Text(reason).font(.caption2).foregroundStyle(.secondary)
            }
            if let revisionId = version.revertRevisionId {
                Button("Revert to This Version") { Task { await revert(revisionId) } }
                    .font(.caption)
                    .accessibilityIdentifier(StatementHistory.revertIdentifier)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(version.rowIdentifier)
    }

    private func load() async {
        guard let segmentService else { return }
        do {
            let (revisions, current) = try await StatementService(client: segmentService.client).history(claimId: claimId)
            versions = StatementHistory.versions(revisions: revisions, current: current)
            evidenceChanged = StatementHistory.evidenceChanged(current)
            failure = nil
        } catch {
            failure = error.localizedDescription
        }
    }

    private func revert(_ revisionId: String) async {
        guard let segmentService else { return }
        do {
            let auditId = try await StatementService(client: segmentService.client)
                .revert(claimId: claimId, revisionId: revisionId)
            UndoableChange.register(
                [auditId].compactMap { $0 }, named: "Revert Statement",
                service: actionStore?.actionsService, steps: windowSteps,
                afterEach: { [onReverted] in onReverted() })
            onReverted()
        } catch {
            failure = error.localizedDescription
        }
        await load()
    }
}

#Preview("Statement history") {
    StatementHistoryView(claimId: "claim-1", onReverted: {})
        .padding()
        .frame(width: 320)
}
