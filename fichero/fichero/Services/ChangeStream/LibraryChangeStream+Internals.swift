import FicheroAPIClient
import Foundation
import Observation
import OSLog

private let changeStreamLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "LibraryChangeStream"
)

extension LibraryChangeStream {

    // MARK: - Internals

    /// Distinguishes an authorization failure (terminal — don't retry) from a
    /// transient drop (retry with backoff).
    private enum StreamError: Error { case accessDenied(String?), outsideAllowedLocations(String?) }

    func runLoop() async {
        var backoffNanos = Self.initialBackoffNanos
        var hasConnectedBefore = false
        var consecutiveUnavailableCycles = 0
        while !Task.isCancelled && !sharingStopped {
            do {
                if hasConnectedBefore, let beforeReconnect {
                    await beforeReconnect()
                }
                try await subscribeOnce(resyncOnConnect: hasConnectedBefore)
                hasConnectedBefore = true
                consecutiveUnavailableCycles = 0
                backoffNanos = Self.initialBackoffNanos  // clean end → reset backoff
            } catch StreamError.outsideAllowedLocations(let detail) {
                // 403 "outside every allowed root": the project's folder grant has not reached the engine yet (#7092). Not
                // a role refusal: never terminal, tried again with backoff, and the pill offers Reconnect meanwhile.
                if !Task.isCancelled {
                    changeStreamLogger.info(
                        "change-stream asked before the grant landed, trying again — \(detail ?? "no reason", privacy: .public)")
                    consecutiveUnavailableCycles += 1
                    liveUpdatesUnavailable = consecutiveUnavailableCycles >= 2
                }
            } catch StreamError.accessDenied(let detail) {
                // 403: terminal, retrying cannot change an authorization answer
                // (#2479). It no longer NAMES the cause: this logged "no role on
                // library", a guess, and usually the wrong one — the denial that
                // actually fires is the library-path allowlist (#4532).
                if !Task.isCancelled {
                    let reason = detail ?? "engine gave no reason"
                    changeStreamLogger.error("change-stream denied (403), not retrying — \(reason, privacy: .public)")
                    accessDeniedMessage = detail
                    accessDenied = true
                    liveUpdatesUnavailable = true
                    armRevivalOnAccessChange()
                }
                isConnected = false
                return
            } catch {
                if !Task.isCancelled {
                    // ponytail: require a second consecutive miss before surfacing
                    // the paused pill; one dropped cycle often self-heals on the
                    // next backoff tick and should stay invisible to the user.
                    changeStreamLogger.error(
                        "change-stream dropped: \(error.localizedDescription, privacy: .public)"
                    )
                    consecutiveUnavailableCycles += 1
                    // Surface the paused pill only for a drop AFTER a successful
                    // connect; during the initial connect window the app-level
                    // BackendConnectionView owns "not connected yet", so the pill
                    // stays hidden and doesn't flash on launch (#3874).
                    liveUpdatesUnavailable = Self.shouldSurfaceAfterDrop(
                        failureCount: consecutiveUnavailableCycles,
                        hasConnectedBefore: hasConnectedBefore
                    )
                }
            }
            isConnected = false
            // A CLEAN end (subscribeOnce returned without throwing) is a healthy
            // server-side connection rotation, NOT a failure (#3351): the loop
            // reconnects on the next tick, and `liveUpdatesUnavailable` was already
            // cleared to false on connect. Counting it as an unavailable cycle made
            // a normal rotation followed by a single transient error surface the
            // reconnect pill prematurely — the spurious "Reconnect" prompt while the
            // backend is healthy. Only genuine errors (the catch above) count.
            if Task.isCancelled { break }
            try? await Task.sleep(nanoseconds: backoffNanos)
            backoffNanos = Self.nextBackoffNanos(after: backoffNanos)
        }
    }

    /// Open one SSE subscription and classify frames until it ends. `internal`
    /// (not `private`) so `@testable` tests can drive it directly with a stub
    /// transport, skipping the reconnect loop.
    func subscribeOnce(resyncOnConnect: Bool) async throws {
        let request = engineEventStreamRequest(
            baseURL: baseURL,
            pathComponents: ["changes", "stream"],
            libraryPath: libraryPath
        )

        let (status, lines) = try await transport.connect(request)
        if status == 403 {
            // 403: no role on this library — terminal, don't retry (#2479).
            // The engine's explanation is right here in `lines` (#4532).
            let denial = await AccessError.denial(fromBodyLines: lines)
            if denial.outsideAllowedLocations { throw StreamError.outsideAllowedLocations(denial.message) }
            throw StreamError.accessDenied(denial.message)
        }
        guard status == 200 else {
            throw URLError(.badServerResponse)
        }

        isConnected = true
        accessDenied = false
        liveUpdatesUnavailable = false  // (re)connected — live updates flowing (#2518)
        // On a *re*connect we may have missed events while down — resync stores.
        if resyncOnConnect {
            await resyncConsumers()
        }

        for try await line in lines {
            guard !Task.isCancelled else { break }
            if line.isEmpty || line.hasPrefix(":") || line.hasPrefix("event:") {
                continue  // keepalive comment / blank / event-type line
            }
            if sharingStopped { break }
            if line.hasPrefix("data:") {
                let json = String(line.dropFirst(5)).trimmingCharacters(in: .whitespaces)
                if let event = decode(json) {
                    route(event)
                }
            }
        }
    }

    private func decode(_ json: String) -> ChangeEvent? {
        guard let data = json.data(using: .utf8) else { return nil }
        do {
            return try JSONDecoder().decode(ChangeEvent.self, from: data)
        } catch {
            changeStreamLogger.debug(
                "change-stream undecodable frame: \(error.localizedDescription, privacy: .public)"
            )
            return nil
        }
    }

    func route(_ event: ChangeEvent) {
        if event.type == SharingStopped.eventType {
            guard !sharingStopped else { return }
            sharingStopped = true
            onSharingStopped?()
            return
        }
        // Self-echo de-dup seam (spec §3.5): drop events this window initiated.
        if let origin = event.originWindow, origin == windowId { return }
        let domain = event.domain
        for box in consumers {
            guard let consumer = box.value else { continue }
            if consumer.changeDomains.contains(domain) {
                consumer.apply(event)
            }
        }
    }

    private func resyncConsumers() async {
        for box in consumers {
            await box.value?.resync()
        }
    }
}
