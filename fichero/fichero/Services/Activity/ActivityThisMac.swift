import FicheroAPIClient
import Foundation

/// This Mac, measured (`activity.resources.everything-measured`): nil where nothing measures it.
struct ActivityThisMac: Equatable, Sendable {
    struct Lane: Equatable, Sendable {
        let lane: String
        var busy: Int
        let width: Int
    }

    var memoryUsedBytes: Int?
    var memoryTotalBytes: Int?
    var processorPercent: Double?
    /// What the engine and its child processes hold (RSS); the app adds its own.
    var ficheroBytes: Int?
    /// The GPU as the chip names it; nil when nothing names it.
    var gpu: String?
    var lanes: [Lane] = []

    init(memoryUsedBytes: Int? = nil, memoryTotalBytes: Int? = nil, processorPercent: Double? = nil,
         ficheroBytes: Int? = nil, gpu: String? = nil, lanes: [Lane] = []) {
        self.memoryUsedBytes = memoryUsedBytes; self.memoryTotalBytes = memoryTotalBytes
        self.processorPercent = processorPercent; self.ficheroBytes = ficheroBytes; self.gpu = gpu; self.lanes = lanes
    }

    init(_ mac: Components.Schemas.ThisMac) {
        self.init(memoryUsedBytes: mac.memoryUsedBytes, memoryTotalBytes: mac.memoryTotalBytes,
                  processorPercent: mac.processorPercent, ficheroBytes: mac.ficheroBytes, gpu: mac.gpu,
                  lanes: (mac.lanes ?? []).map { Lane(lane: $0.lane, busy: $0.busy, width: $0.width) })
    }

    /// "12 of 16 GB · 25%": memory used of its total and the processor's load, "—" for what nothing measures.
    var words: String {
        let memory: String
        if let used = memoryUsedBytes, let total = memoryTotalBytes {
            let usedWords = ByteCountFormatter.string(fromByteCount: Int64(used), countStyle: .memory)
            memory = "\(usedWords) of \(ByteCountFormatter.string(fromByteCount: Int64(total), countStyle: .memory))"
        } else {
            memory = "—"
        }
        return "\(memory) · \(processorPercent.map { "\(Int($0.rounded()))%" } ?? "—")"
    }

    /// The Mac's load as a word (never a percent above 100): idle, light, busy, very busy; nil when unmeasured.
    var loadWord: String? {
        guard let percent = processorPercent else { return nil }
        switch percent {
        case ..<10: return String(localized: "idle")
        case ..<40: return String(localized: "light")
        case ..<75: return String(localized: "busy")
        default: return String(localized: "very busy")
        }
    }

    /// "Mac memory 11.8 of 16 GB used · Mac load: busy": says these are the whole Mac's figures, "—" for what nothing measures.
    var macWords: String {
        let memory: String
        if let used = memoryUsedBytes, let total = memoryTotalBytes {
            memory = String(localized: "Mac memory \(Self.gigabytes(used)) of \(Self.gigabytes(total)) GB used")
        } else {
            memory = String(localized: "Mac memory —")
        }
        return "\(memory) · \(String(localized: "Mac load")): \(loadWord ?? "—")"
    }

    /// "Fichero: 1.2 GB": the app's own resident memory plus the engine's tree; the engine's alone when the app's is unknown.
    func ficheroWords(appBytes: Int?) -> String {
        guard let engine = ficheroBytes else { return String(localized: "Fichero: —") }
        return String(localized: "Fichero: \(Self.gigabytes(engine + (appBytes ?? 0))) GB")
    }

    /// Explains the two figures: the Mac's, and Fichero's share of it.
    static let help = String(localized: """
        Mac memory and Mac load are for the whole Mac, every app on it. \
        Fichero is only what this app, its engine and their helper processes hold in memory.
        """)

    /// Gigabytes (2^30) to one decimal, "11.8".
    static func gigabytes(_ bytes: Int) -> String { String(format: "%.1f", Double(bytes) / Double(1 << 30)) }

    /// This app's own resident memory in bytes (Mach task info); nil when it cannot be read.
    static func appResidentBytes() -> Int? {
        var info = mach_task_basic_info()
        var count = mach_msg_type_number_t(MemoryLayout<mach_task_basic_info>.size / MemoryLayout<natural_t>.size)
        let status = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(MACH_TASK_BASIC_INFO), $0, &count)
            }
        }
        return status == KERN_SUCCESS ? Int(info.resident_size) : nil
    }

    /// "network 2 of 4 · local-ml 1 of 1": the lanes with work in them; "No lane busy" when none.
    var lanesWords: String {
        let busy = lanes.filter { $0.busy > 0 }.map { "\($0.lane) \($0.busy) of \($0.width)" }
        return busy.isEmpty ? "No lane busy" : busy.joined(separator: " · ")
    }

    /// Several projects' answers as one: the Mac's own figures once, each lane's work added.
    static func merged(_ macs: [ActivityThisMac]) -> ActivityThisMac? {
        guard var total = macs.first else { return nil }
        for other in macs.dropFirst() {
            for lane in other.lanes {
                if let index = total.lanes.firstIndex(where: { $0.lane == lane.lane }) {
                    total.lanes[index].busy += lane.busy
                } else {
                    total.lanes.append(lane)
                }
            }
        }
        return total
    }
}
