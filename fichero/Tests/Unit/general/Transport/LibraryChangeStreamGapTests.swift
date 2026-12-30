@testable import Fichero
import Foundation
import Testing

/// `observable.stream-gap-resyncs` (#8811): a `stream.gap` frame (the engine dropped events for a slow subscriber)
/// makes every registered consumer re-read what it holds, once, whatever its change domains.
@MainActor
@Suite("LibraryChangeStream gap")
struct LibraryChangeStreamGapTests {
    private struct StubTransport: ChangeStreamTransport {
        var frames: [String]

        func connect(_ request: URLRequest) async throws
            -> (status: Int, lines: AsyncThrowingStream<String, any Error>) {
            let frames = frames
            let lines = AsyncThrowingStream<String, any Error> { continuation in
                for frame in frames { continuation.yield(frame) }
                continuation.finish()
            }
            return (200, lines)
        }
    }

    private final class SpyConsumer: ChangeEventConsumer {
        nonisolated let changeDomains: Set<String>
        var applied: [ChangeEvent] = []
        var resyncCount = 0

        init(domains: Set<String>) { changeDomains = domains }
        func apply(_ event: ChangeEvent) { applied.append(event) }
        func resync() async { resyncCount += 1 }
    }

    private func makeStream(frames: [String]) -> LibraryChangeStream {
        LibraryChangeStream(
            baseURL: URL(string: "https://example.test:8765")!,
            libraryPath: "/lib",
            windowId: "self-window",
            transport: StubTransport(frames: frames)
        )
    }

    @Test("a stream.gap frame calls every consumer's resync once and applies nothing")
    func testAStreamGapFrameCallsEveryConsumersResync() async throws {
        let entity = SpyConsumer(domains: ["entity"])
        let claim = SpyConsumer(domains: ["claim"])
        let stream = makeStream(frames: ["data:{\"type\":\"stream.gap\"}"])
        stream.register(entity)
        stream.register(claim)

        try await stream.subscribeOnce(resyncOnConnect: false)

        #expect(entity.resyncCount == 1)
        #expect(claim.resyncCount == 1)
        #expect(entity.applied.isEmpty)
        #expect(claim.applied.isEmpty)
    }

    @Test("an ordinary event resyncs no consumer")
    func testAnOrdinaryEventDoesNotResync() async throws {
        let entity = SpyConsumer(domains: ["entity"])
        let stream = makeStream(frames: ["data:{\"type\":\"entity.updated\"}"])
        stream.register(entity)

        try await stream.subscribeOnce(resyncOnConnect: false)

        #expect(entity.resyncCount == 0)
        #expect(entity.applied.count == 1)
    }
}
