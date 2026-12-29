import Darwin
import Foundation

/// An engine process's lifetime CPU and disk use, read with `proc_pid_rusage`.
public struct EngineWorkSample: Equatable {
    public init(cpuSeconds: Double, diskBytes: UInt64) {
        self.cpuSeconds = cpuSeconds
        self.diskBytes = diskBytes
    }

    public let cpuSeconds: Double
    public let diskBytes: UInt64

    /// Gone only when no such process exists (ESRCH). EPERM, as the sandbox can give for usage reads, is alive.
    public static func isGone(pid: pid_t) -> Bool {
        kill(pid, 0) != 0 && errno == ESRCH
    }

    /// The process's usage now; nil when it can't be read (gone, or not ours to read: see `isGone`).
    public static func read(pid: pid_t) -> EngineWorkSample? {
#if os(macOS)
        var info = rusage_info_v4()
        let status = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: rusage_info_t?.self, capacity: 1) { proc_pid_rusage(pid, RUSAGE_INFO_V4, $0) }
        }
        guard status == 0 else { return nil }
        // ri_*_time are mach ticks, not nanoseconds, on Apple silicon.
        var timebase = mach_timebase_info_data_t()
        mach_timebase_info(&timebase)
        let ticks = Double(info.ri_user_time + info.ri_system_time)
        return EngineWorkSample(
            cpuSeconds: ticks * Double(timebase.numer) / Double(timebase.denom) / 1e9,
            diskBytes: info.ri_diskio_bytesread + info.ri_diskio_byteswritten)
#else
        // libproc's proc_pid_rusage does not exist on iOS/iPadOS, and there is no local engine process to sample there (#6321).
        return nil
#endif
    }
}
