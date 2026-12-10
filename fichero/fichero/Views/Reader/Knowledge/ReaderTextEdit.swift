import Foundation
import OpenAPIRuntime

/// Typing in the Reader (#5154; `source.textedit.*`): the served page posts three messages over
/// `ficheroBridge` -- the shape the lead ruled, the page's half in `document_view.html` -- and this turns
/// each into ONE audited action.
///
/// - `readingEdit` {pageId, segmentId, text, previous, basedOn}: a run of keys on one line is a NEW
///   READING (`representation.create`, correcting `basedOn`, the reading it was typed over), never an
///   overwrite. `basedOn` is null when the line's text came from its words: there is no one reading to
///   correct. `basedOn` is also the stale check's token (#5001, `expected_counting_id`): if another
///   reading counts by the time it lands, the engine refuses with 409 and the page is told
///   (`staleScript`), the typed words kept. No `basedOn`, no check.
/// - `readingEdits` {pageId, segmentId, edits:[{segmentId, text, basedOn}], leftOut:[segmentId]}: a Reader
///   edit that reached several lines, or emptied one, as ONE `representation.create_many` (one audit id,
///   one undo). Each edit is a reading as above; each `leftOut` line is marked left out (never deleted).
///   `segmentId` is the first line it touched, for routing the answer.
/// - `lineSplit` {pageId, segmentId, offset}: Return inside a line is `segment.split {at_offset}`. The
///   ENGINE cuts the reading and the box at that character, along the line's direction (`cut:
///   estimated`) -- one implementation of the cut, not one here too. The app's job is the offset: the
///   page counts UTF-16 units, the engine counts code points.
/// - `lineJoin` {pageId, segmentId, intoSegmentId}: Backspace at a line's start is `segment.merge` into
///   the line before it in the page's text order, which is kept.
enum ReaderTextEdit {
    enum Message: Equatable {
        case edited(pageId: String, segmentId: String, text: String, basedOn: String?)
        case editedMany(pageId: String, segmentId: String, readings: [LineReading], leftOut: [LeftOutLine])
        case split(pageId: String, segmentId: String, offset: Int)
        case join(pageId: String, segmentId: String, intoSegmentId: String)

        var pageId: String {
            switch self {
            case .edited(let pageId, _, _, _), .editedMany(let pageId, _, _, _), .split(let pageId, _, _), .join(let pageId, _, _): pageId
            }
        }

        var segmentId: String {
            switch self {
            case .edited(_, let segmentId, _, _), .editedMany(_, let segmentId, _, _),
                 .split(_, let segmentId, _), .join(_, let segmentId, _):
                segmentId
            }
        }
    }

    /// The page's message, or nil when it is not a whole one of the three.
    static func message(from body: [String: Any]) -> Message? {
        guard let kind = body["kind"] as? String,
              let pageId = body["pageId"] as? String, !pageId.isEmpty,
              let segmentId = body["segmentId"] as? String, !segmentId.isEmpty else { return nil }
        switch kind {
        case "readingEdit":
            guard let text = body["text"] as? String else { return nil }
            return .edited(pageId: pageId, segmentId: segmentId, text: text, basedOn: body["basedOn"] as? String)
        case "readingEdits":
            let edits = (body["edits"] as? [[String: Any]] ?? []).compactMap { item -> Message.LineReading? in
                guard let id = item["segmentId"] as? String, let text = item["text"] as? String else { return nil }
                return .init(segmentId: id, text: text, basedOn: item["basedOn"] as? String)
            }
            // A line with no version the page saw makes no message: it could not be checked.
            let rawLeftOut = body["leftOut"] as? [[String: Any]] ?? []
            let leftOut = rawLeftOut.compactMap { item -> Message.LeftOutLine? in
                guard let id = item["segmentId"] as? String, let version = item["expectedVersion"] as? Int else { return nil }
                return .init(segmentId: id, expectedVersion: version)
            }
            guard leftOut.count == rawLeftOut.count, !edits.isEmpty || !leftOut.isEmpty else { return nil }
            return .editedMany(pageId: pageId, segmentId: segmentId, readings: edits, leftOut: leftOut)
        case "lineSplit":
            guard let offset = body["offset"] as? Int else { return nil }
            return .split(pageId: pageId, segmentId: segmentId, offset: offset)
        case "lineJoin":
            guard let into = body["intoSegmentId"] as? String, !into.isEmpty else { return nil }
            return .join(pageId: pageId, segmentId: segmentId, intoSegmentId: into)
        default:
            return nil
        }
    }

    /// The reading `readingEdit` makes: the whole line's new text, a person's, correcting `basedOn`.
    static func newReading(for message: Message) -> NewReadingParams? {
        guard case .edited(let pageId, let segmentId, let text, let basedOn) = message else { return nil }
        return NewReadingParams(
            documentId: pageId, segmentId: segmentId, kind: "transcription", content: text,
            correctsRepresentationId: basedOn, expectedCountingId: basedOn
        )
    }

    /// `readingEdits` as `representation.create_many`: the readings as `readingEdit` makes them, and each
    /// left-out line with the version THE PAGE SAW when it was drawn -- never a fresh one, so a line changed
    /// after the page was drawn refuses the whole edit (409) instead of being left out over a newer change.
    static func newReadings(for message: Message) -> NewReadingsParams? {
        guard case .editedMany(let pageId, _, let readings, let leftOut) = message else { return nil }
        return NewReadingsParams(
            readings: readings.map {
                NewReadingParams(
                    documentId: pageId, segmentId: $0.segmentId, kind: "transcription", content: $0.text,
                    correctsRepresentationId: $0.basedOn, expectedCountingId: $0.basedOn
                )
            },
            leftOut: leftOut.map { .init(segmentId: $0.segmentId, expectedVersion: $0.expectedVersion) }
        )
    }

    /// `lineSplit` as `segment.split {at_offset}`: the caret's UTF-16 offset into the line's text (what
    /// the page's JavaScript counts) as the engine's code-point offset, with the version the list said.
    /// No geometry: the engine cuts. A line with no text of its own to count in is refused here, as the
    /// engine would.
    ///
    /// `shownText` is the line's counting reading -- what the page shows, so what its offset counts in;
    /// the box's own text stands in when no reading counts.
    static func split(
        _ message: Message, of line: Segment, shownText: String?
    ) -> Result<SegmentSplitRequest, SegmentEdit.Refusal> {
        guard case .split(_, _, let utf16Offset) = message else { return .failure(.tooFew) }
        guard let version = line.version else { return .failure(.versionUnknown) }
        guard let text = shownText ?? line.text, !text.isEmpty else { return .failure(.tooFew) }
        return .success(SegmentSplitRequest(
            segmentId: line.id, atOffset: codePointOffset(utf16Offset, in: text), expectedVersion: version
        ))
    }

    /// `lineJoin` as `segment.merge`: this line into `intoSegmentId`, which is kept.
    static func join(_ message: Message, segments: [Segment]) -> Result<SegmentEdit.Call, SegmentEdit.Refusal> {
        guard case .join(_, let segmentId, let intoId) = message,
              let into = segments.first(where: { $0.id == intoId }),
              let line = segments.first(where: { $0.id == segmentId }) else { return .failure(.tooFew) }
        return SegmentEdit.join([into, line])
    }

    /// The app's answer to the page after each message: `window.fichero.lineCommitted({pageId,
    /// segmentId, ok, reason?})`, optional-chained so a page without it ignores it. The app then asks
    /// the page to re-read itself (`refreshPage`).
    /// `representationId`, on a `readingEdit` that landed, is the reading it made: the page bases the
    /// line's next run on it before its re-read arrives.
    static func committedScript(
        pageId: String, segmentId: String, reason: String?, representationId: String? = nil
    ) -> String {
        var payload: [String: Any] = ["pageId": pageId, "segmentId": segmentId, "ok": reason == nil]
        if let reason { payload["reason"] = reason }
        if reason == nil, let representationId { payload["representationId"] = representationId }
        let data = (try? JSONSerialization.data(withJSONObject: payload)) ?? Data()
        let json = String(bytes: data, encoding: .utf8) ?? "{}"
        return "window.fichero?.lineCommitted?.(\(json));"
    }

    /// The answer to a `readingEdit` the engine refused as stale (409): what the person typed (`mine`)
    /// and what counts now (`theirs`), so the page can offer Keep Mine / Take Theirs / Compare. The
    /// page is NOT refreshed after this -- that would replace the typed words. Keep Mine is the page
    /// posting `readingEdit` again with `basedOn` = `theirs.representationId`.
    static func staleScript(
        pageId: String, segmentId: String, mine: String, theirsId: String?, theirsText: String?
    ) -> String {
        var theirs: [String: Any] = [:]
        theirs["representationId"] = theirsId ?? NSNull()
        theirs["text"] = theirsText ?? NSNull()
        let payload: [String: Any] = [
            "pageId": pageId, "segmentId": segmentId, "ok": false, "stale": true,
            "reason": "another reading counts now", "mine": mine, "theirs": theirs
        ]
        let data = (try? JSONSerialization.data(withJSONObject: payload, options: .sortedKeys)) ?? Data()
        let json = String(bytes: data, encoding: .utf8) ?? "{}"
        return "window.fichero?.lineCommitted?.(\(json));"
    }

    /// Asks the page to send the line being typed now, before the page goes away: it is swapped for
    /// another or its window closes (`window.fichero.commitPending()`, the page half; idempotent, and
    /// optional-chained so an older page ignores it).
    static let commitPendingScript = "window.fichero?.commitPending?.();"

    /// The stale answer for a refused `readingEdit`: re-reads the line's readings (the 409's body is not
    /// in the contract, so the app asks what counts now) and says it with `staleScript`. Nil for the
    /// other two messages, which carry no typed words.
    @MainActor
    static func staleAnswer(to message: Message, readings: SegmentService) async -> String? {
        guard case .edited(let pageId, let segmentId, let text, _) = message else { return nil }
        let theirs = (try? await readings.readings(segmentId: segmentId))?.countingReading(ofKind: "transcription")
        return staleScript(
            pageId: pageId, segmentId: segmentId, mine: text, theirsId: theirs?.id, theirsText: theirs?.content
        )
    }

    // MARK: - Out of reach (13b `stale-keeps-your-words`: "out of reach of the engine the text is read-only")

    /// Short words for why a write did not reach the engine, or nil when it DID reach it (an HTTP refusal
    /// is an answer, not an absence). Unwraps the generated client's `ClientError` and classifies with
    /// the app's one rule (`AccessError.classify`): only `.engineUnreachable` counts.
    static func unreachableReason(_ error: Error) -> String? {
        let inner = (error as? ClientError)?.underlyingError ?? error
        guard case .engineUnreachable = AccessError.classify(inner) else { return nil }
        switch (inner as? URLError)?.code {
        case .cannotConnectToHost: return "connection refused"
        case .timedOut: return "timed out"
        case .networkConnectionLost: return "connection lost"
        case .notConnectedToInternet: return "offline"
        case .cannotFindHost, .dnsLookupFailed: return "Fichero Server not found"
        default: return "Fichero Server unreachable"
        }
    }

    /// The answer to a `readingEdit` that never reached the engine: the page puts that line's edit back
    /// to held. No `refreshPage` follows (there is no engine to re-read from).
    static func unreachableScript(pageId: String, segmentId: String, reason: String) -> String {
        script(["pageId": pageId, "segmentId": segmentId, "ok": false, "unreachable": true, "reason": reason],
               function: "lineCommitted")
    }

    /// The engine's reachability, for the page: out of reach it holds every edit and goes read-only;
    /// back in reach it posts the held edits as ordinary `readingEdit`s.
    static func engineStateScript(reachable: Bool, reason: String? = nil) -> String {
        var payload: [String: Any] = ["reachable": reachable]
        if !reachable, let reason { payload["reason"] = reason }
        return script(payload, function: "engineState")
    }

    private static func script(_ payload: [String: Any], function: String) -> String {
        let data = (try? JSONSerialization.data(withJSONObject: payload, options: .sortedKeys)) ?? Data()
        return "window.fichero?.\(function)?.(\(String(bytes: data, encoding: .utf8) ?? "{}"));"
    }

    /// A JavaScript (UTF-16) offset into `text` as a Unicode-scalar offset -- what the engine's Python
    /// strings count. They differ past any character outside the Basic Multilingual Plane.
    static func codePointOffset(_ utf16Offset: Int, in text: String) -> Int {
        let utf16 = text.utf16
        let clamped = min(max(utf16Offset, 0), utf16.count)
        let index = utf16.index(utf16.startIndex, offsetBy: clamped)
        let scalarIndex = index.samePosition(in: text.unicodeScalars) ?? text.unicodeScalars.endIndex
        return text.unicodeScalars.distance(from: text.unicodeScalars.startIndex, to: scalarIndex)
    }
}

/// `representation.create` for a reading typed in the Reader.
struct NewReadingParams: Encodable, Equatable {
    let documentId: String
    let segmentId: String
    let kind: String
    let content: String
    let correctsRepresentationId: String?
    /// The reading that counted when typing began; the engine refuses (409) if another counts now.
    var expectedCountingId: String?

    enum CodingKeys: String, CodingKey {
        case documentId = "document_id", segmentId = "segment_id", kind, content
        case correctsRepresentationId = "corrects_representation_id"
        case expectedCountingId = "expected_counting_id"
    }

    func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(documentId, forKey: .documentId)
        try container.encode(segmentId, forKey: .segmentId)
        try container.encode(kind, forKey: .kind)
        try container.encode(content, forKey: .content)
        try container.encodeIfPresent(correctsRepresentationId, forKey: .correctsRepresentationId)
        try container.encodeIfPresent(expectedCountingId, forKey: .expectedCountingId)
    }
}

/// `representation.create_many` from the Reader: the readings, and the lines whose text was deleted entirely.
struct NewReadingsParams: Encodable, Equatable {
    struct LeftOut: Encodable, Equatable {
        let segmentId: String
        let expectedVersion: Int
    }

    let readings: [NewReadingParams]
    let leftOut: [LeftOut]

    enum CodingKeys: String, CodingKey { case readings, leftOut = "left_out" }
}

/// `segment.split` from the Reader: where to cut, in the engine's code points; the engine does the rest.
/// (Named apart from the contract's `SegmentSplitParams`, whose `parts` the Inspector's split uses.)
struct SegmentSplitRequest: Encodable, Equatable {
    let segmentId: String
    let atOffset: Int
    let expectedVersion: Int

    enum CodingKeys: String, CodingKey {
        case segmentId = "segment_id", atOffset = "at_offset", expectedVersion = "expected_version"
    }
}

extension ReaderTextEdit.Message {
    /// One line's new reading inside a `readingEdits` batch.
    struct LineReading: Equatable {
        let segmentId: String
        let text: String
        let basedOn: String?
    }

    /// A line a `readingEdits` batch leaves out, with the version the PAGE saw when it was drawn.
    struct LeftOutLine: Equatable {
        let segmentId: String
        let expectedVersion: Int
    }
}

extension NewReadingsParams.LeftOut {
    enum CodingKeys: String, CodingKey { case segmentId = "segment_id", expectedVersion = "expected_version" }
}
