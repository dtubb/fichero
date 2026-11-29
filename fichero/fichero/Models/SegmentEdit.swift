import Foundation

/// The Source view's edit verbs on a pass with NO artifact behind it -- every imported page (#5152)
/// -- as the audited segment actions, sent through `ActionsService.invokeAction`.
///
/// The artifact path (`PUT /api/artifacts/{id}/regions`) needs an artifact, and an imported pass has
/// none, so its boxes could be selected (ba9557474) but not moved, deleted or joined. Each call
/// carries the version the app READ (`expected_version`): an edit made against a copy somebody else
/// has since changed is refused by the engine rather than overwriting theirs. Pure: the rules live
/// where a test can reach them; `SegmentEditRunner` sends them.
enum SegmentEdit {
    /// One action to invoke: its registered name and its typed params.
    struct Call: Equatable {
        let action: String
        let params: Params
    }

    enum Params: Encodable, Equatable {
        case update(SegmentUpdateRequest)
        case delete(SegmentDeleteRequest)
        case merge(SegmentMergeRequest)
        /// Join Lines in the Same Row (`segment.join_rows`).
        case joinRows(SegmentJoinRowsRequest)
        case updateMany(SegmentUpdateManyRequest)
        /// Move into a region, or out to the page (`segment.reparent`).
        case reparent(SegmentReparentRequest)
        /// Reshape's baseline edit (`SegmentShapes.reshape`).
        case baseline(SegmentBaselineRequest)
        /// The Shape tool's polygon or baseline (`SegmentShapes.create`).
        case create(SegmentCreateRequest)
        /// Redraw Outline from Baseline (`segment.regenerate_outline`).
        case regenerateOutline(SegmentRegenerateOutlineRequest)
        /// The Knife's stroke (`segment.split` with `cut_path`).
        case knife(SegmentKnifeRequest)
        /// Simplify (`segment.simplify`).
        case simplify(SegmentSimplifyRequest)
        /// Cut Words (`segment.cut_words`).
        case cutWords(SegmentCutWordsRequest)
        /// Add Baseline (`segment.add_baseline`).
        case addBaseline(SegmentCutWordsRequest)
        /// Cut Characters (`segment.cut_characters`).
        case cutCharacters(SegmentCutWordsRequest)
        /// Convert to Box (`segment.convert_to_box`).
        case convertToBox(SegmentCutWordsRequest)
        /// Convert to Line / Convert to Region (`segment.convert_level`).
        case convertLevel(SegmentConvertLevelRequest)
        /// Make Region from Lines (`segment.group_lines`) and Ungroup Region (`segment.ungroup_region`).
        case groupLines(SegmentCutWordsRequest)
        case ungroupRegion(SegmentUngroupRegionRequest)
        /// Order by clicking (`reading_order.sequence`).
        case sequence(ReadingOrderSequenceRequest)
        /// Rows dropped between rows of the segment list (`reading_order.move`).
        case moveInOrder(ReadingOrderMoveRequest)
        /// The selection moved by one offset (`segment.translate`).
        case translate(SegmentTranslateRequest)
        /// A cut mark moved (`segment.move_cut`).
        case moveCut(SegmentMoveCutRequest)

        func encode(to encoder: any Encoder) throws {
            try payload.encode(to: encoder)
        }
        /// The request body each kind sends (the tools' half is `toolPayload`, SegmentEdit+Tools.swift).
        var payload: any Encodable {
            switch self {
            case .update(let params): params
            case .baseline(let params): params
            case .create(let params): params
            case .delete(let params): params
            case .merge(let params): params
            case .updateMany(let params): params
            default: toolPayload
            }
        }
    }

    /// A fact set on every selected segment at once -- the Segment menu (#5157;
    /// `source.editor.set-kind`, `set-direction`, `set-language-script`).
    enum Attribute: Equatable {
        case kind(String)
        case furniture(Bool)
        case direction(String)
        case language(String)
        case script(String)
        /// The region type a person chose, written to `kind_raw` (`source.editor.region-type-is-seen-and-set`).
        case type(String)
        /// A region's line progression (ltr, rtl, ttb, btt).
        case lineProgression(String)
        /// The degrees clockwise a line's or region's text is turned from upright (`source.segment.text-orientation`).
        case orientation(Double)
    }

    /// The directions the engine accepts (`language_policy.DIRECTIONS`), in the menu's order.
    static let directions = ["ltr", "rtl", "ttb", "btt", "alternating", "follows-baseline"]

    /// A direction as people say it -- the Segment menu and the Inspector use the same words.
    static func directionName(_ direction: String) -> String {
        switch direction {
        case "ltr": "Left to Right"
        case "rtl": "Right to Left"
        case "ttb": "Top to Bottom"
        case "btt": "Bottom to Top"
        case "alternating": "Alternating (Boustrophedon)"
        case "follows-baseline": "Follows the Baseline"
        default: direction
        }
    }

    /// Why nothing is sent. Each is said, never guessed around.
    enum Refusal: Error, Equatable {
        /// A segment the list gave no version for (a provisional one): an edit could not be checked
        /// against a newer change, so it is not sent.
        case versionUnknown
        /// Join needs two or more; delete needs one.
        case tooFew
        /// A line with no baseline has nothing to redraw its outline from (`segment-editor.edge.no-baseline`).
        case noBaseline
        /// The page has no `as-written` order for the Order tool to set (`segment-editor.order-by-clicking`).
        case noOrder
    }

    /// MOVE: the box goes to `rect`, and its outline and every extra shape move by the same offset, so
    /// they all agree (before, a segment with extra shapes was refused a move rather than leave them).
    /// MOVE or RESIZE a box to `rect` (#5215): every point of its outline and shapes is carried from the
    /// old box to the new one -- shifted when only the place changes, scaled with the frame when its size
    /// does -- so the shapes are sent back whole and none is dropped.
    static func move(_ segment: Segment, to rect: [Double]) -> Result<Call, Refusal> {
        guard let version = segment.version else { return .failure(.versionUnknown) }
        let old = segment.anchor.rect ?? rect
        let polygon: [[Double]]? = segment.anchor.polygon.map { points in
            points.map { point in mapped(point, from: old, to: rect) }
        }
        let shapes = segment.anchor.shapes?.map { shape in
            AnchorShapeParams(
                kind: shape.kind.rawValue, points: shape.points?.map { mapped($0, from: old, to: rect) },
                tStart: shape.tStart, tEnd: shape.tEnd
            )
        }
        let anchor = SegmentAnchorParams(
            documentId: segment.anchor.documentId, pageId: segment.anchor.pageId,
            renditionId: segment.anchor.renditionId, space: segment.anchor.space, rect: rect,
            polygon: polygon, rotation: segment.anchor.rotation, granularity: segment.anchor.granularity, shapes: shapes
        )
        return .success(Call(
            action: "segment.update",
            params: .update(SegmentUpdateRequest(segmentId: segment.id, expectedVersion: version, anchor: anchor))
        ))
    }

    /// SET one fact on every segment picked: ONE audited `segment.update_many`, so one ⌘Z undoes the
    /// whole selection's change.
    static func set(_ attribute: Attribute, on segments: [Segment]) -> Result<Call, Refusal> {
        guard !segments.isEmpty else { return .failure(.tooFew) }
        var updates: [SegmentAttributeUpdateParams] = []
        for segment in segments {
            guard let version = segment.version else { return .failure(.versionUnknown) }
            var update = SegmentAttributeUpdateParams(segmentId: segment.id, expectedVersion: version)
            switch attribute {
            case .kind(let kind): update.kind = kind
            case .furniture(let isFurniture): update.isFurniture = isFurniture
            case .direction(let direction): update.direction = direction
            case .language(let language): update.language = language
            case .script(let script): update.script = script
            case .type(let type): update.kindRaw = type
            case .lineProgression(let progression): update.lineProgression = progression
            case .orientation(let degrees): update.orientation = degrees
            }
            updates.append(update)
        }
        return .success(Call(
            action: "segment.update_many", params: .updateMany(SegmentUpdateManyRequest(updates: updates))
        ))
    }

    /// Rotate 90°: each line picked is set to its own stated orientation plus 90, modulo 360 -- ONE
    /// `segment.update_many`, so one ⌘Z undoes it. A line that states none starts from the `inherited` value
    /// (its region's, from the engine's `effective_orientation`), 0 when none is given.
    static func rotate(_ segments: [Segment], inherited: [String: Double] = [:]) -> Result<Call, Refusal> {
        guard !segments.isEmpty else { return .failure(.tooFew) }
        var updates: [SegmentAttributeUpdateParams] = []
        for segment in segments {
            guard let version = segment.version else { return .failure(.versionUnknown) }
            var update = SegmentAttributeUpdateParams(segmentId: segment.id, expectedVersion: version)
            let turn = (segment.orientation ?? inherited[segment.id] ?? 0) + 90
            update.orientation = turn.truncatingRemainder(dividingBy: 360)
            updates.append(update)
        }
        return .success(Call(
            action: "segment.update_many", params: .updateMany(SegmentUpdateManyRequest(updates: updates))
        ))
    }

    /// DELETE the segments picked.
    static func delete(_ segments: [Segment]) -> Result<Call, Refusal> {
        guard !segments.isEmpty else { return .failure(.tooFew) }
        guard let versions = versions(of: segments) else { return .failure(.versionUnknown) }
        return .success(Call(
            action: "segment.delete",
            params: .delete(SegmentDeleteRequest(segmentIds: segments.map(\.id), expectedVersions: versions))
        ))
    }

    /// MOVE the segments picked into `parent` (a line into a region), or out to the page when `parent` is nil.
    /// One audited action, one ⌘Z. The engine refuses a parent in another pass and a move into itself.
    static func reparent(_ segments: [Segment], into parent: String?) -> Result<Call, Refusal> {
        guard !segments.isEmpty else { return .failure(.tooFew) }
        guard let versions = versions(of: segments) else { return .failure(.versionUnknown) }
        return .success(Call(
            action: "segment.reparent",
            params: .reparent(SegmentReparentRequest(
                segments: segments.map { SegmentReparentRequest.Item(segmentId: $0.id, expectedVersion: versions[$0.id] ?? 0) },
                parentSegmentId: parent
            ))
        ))
    }

    /// JOIN the segments picked; the first picked is the one kept. `asLines` is the segment editor's
    /// Merge (`segment-editor.merge-lines`): the engine joins the outlines and baselines in reading order
    /// and moves lines from other regions into the kept one's. Without it (the Reader's backspace join)
    /// the kept shape stays and a join across regions is refused.
    static func join(_ segments: [Segment], asLines: Bool = false) -> Result<Call, Refusal> {
        guard segments.count >= 2, let keep = segments.first else { return .failure(.tooFew) }
        guard let versions = versions(of: segments) else { return .failure(.versionUnknown) }
        return .success(Call(
            action: "segment.merge",
            params: .merge(SegmentMergeRequest(
                segmentIds: segments.map(\.id), keepId: keep.id, expectedVersions: versions,
                joinGeometry: asLines ? true : nil, moveIntoRegion: asLines ? true : nil
            ))
        ))
    }

    /// The ids a Join leaves selected, given the ids it joined (the first kept) and the ids the store holds after a
    /// re-read: the kept one alone once the others are gone, all of them once an undo has brought them back.
    static func selectionAfterJoin(joined: [String], live: Set<String>) -> [String] {
        joined.allSatisfy(live.contains) ? joined : Array(joined.prefix(1))
    }

    /// The ids a Move leaves selected (`segment-editor.move-keeps-selection`): the moved ones the store still holds after
    /// the re-read, in the order they were picked; after the move's undo or redo the same ids are all still there.
    static func selectionAfterMove(moved: [String], live: Set<String>) -> [String] {
        moved.filter(live.contains)
    }

    /// The ids Make Region from Lines leaves selected: the new region the engine answered (`region_id`), or none when it
    /// answered none (the selection stays as it was).
    static func selectionAfterGroup(regionId: String?) -> [String] {
        regionId.map { [$0] } ?? []
    }

    /// Whether a Join merges regions (so their lines move into the kept one and the order is shown after).
    static func joinsRegions(_ segments: [Segment]) -> Bool {
        segments.count >= 2 && segments.allSatisfy { $0.kind.lowercased() == "region" }
    }

    /// One outline point moved; anything past x and y is kept as it was.
    /// A point carried from one box `[x, y, w, h]` to another: its place in the old box kept in the new.
    /// A box with no width or height keeps that axis's scale at one, so a flat baseline shifts cleanly.
    static func mapped(_ point: [Double], from old: [Double], to new: [Double]) -> [Double] {
        guard point.count >= 2, old.count >= 4, new.count >= 4 else { return point }
        let scaleX = old[2] > 0 ? new[2] / old[2] : 1
        let scaleY = old[3] > 0 ? new[3] / old[3] : 1
        var moved = point
        moved[0] = new[0] + (point[0] - old[0]) * scaleX
        moved[1] = new[1] + (point[1] - old[1]) * scaleY
        return moved
    }

    static func versions(of segments: [Segment]) -> [String: Int]? {
        var versions: [String: Int] = [:]
        for segment in segments {
            guard let version = segment.version else { return nil }
            versions[segment.id] = version
        }
        return versions
    }
}

/// `segment.update`: the segment's anchor, moved.
struct SegmentUpdateRequest: Encodable, Equatable {
    let segmentId: String
    let expectedVersion: Int
    let anchor: SegmentAnchorParams

    enum CodingKeys: String, CodingKey {
        case segmentId = "segment_id", expectedVersion = "expected_version", anchor
    }
}

/// The anchor fields a move rewrites or must keep; the rest are the segment's as read.
struct SegmentAnchorParams: Encodable, Equatable {
    let documentId: String?
    let pageId: String?
    let renditionId: String?
    let space: String?
    /// Absent when the shapes enclose no area (a flat line): the engine works the box out itself.
    let rect: [Double]?
    let polygon: [[Double]]?
    let rotation: Double?
    let granularity: String?
    /// The anchor's extra shapes, sent back whole so a rewrite never drops one (Reshape).
    var shapes: [AnchorShapeParams]?

    enum CodingKeys: String, CodingKey {
        case documentId = "document_id", pageId = "page_id", renditionId = "rendition_id"
        case space, rect, polygon, rotation, granularity, shapes
    }
}

/// `segment.delete`: soft and undoable, every id with the version it was read at.
struct SegmentDeleteRequest: Encodable, Equatable {
    let segmentIds: [String]
    let expectedVersions: [String: Int]

    enum CodingKeys: String, CodingKey {
        case segmentIds = "segment_ids", expectedVersions = "expected_versions"
    }
}

private enum ReparentItemKeys: String, CodingKey {
    case segmentId = "segment_id", expectedVersion = "expected_version"
}

/// `segment.reparent`: move segments under another segment, each with the version it was read at.
struct SegmentReparentRequest: Encodable, Equatable {
    struct Item: Encodable, Equatable {
        let segmentId: String
        let expectedVersion: Int

        func encode(to encoder: any Encoder) throws {
            var container = encoder.container(keyedBy: ReparentItemKeys.self)
            try container.encode(segmentId, forKey: .segmentId)
            try container.encode(expectedVersion, forKey: .expectedVersion)
        }
    }

    let segments: [Item]
    let parentSegmentId: String?

    enum CodingKeys: String, CodingKey { case segments, parentSegmentId = "parent_segment_id" }

    func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(segments, forKey: .segments)
        try container.encodeIfPresent(parentSegmentId, forKey: .parentSegmentId)
    }
}

/// `segment.merge`: Join. The first segment picked is kept; the engine orders the text.
struct SegmentMergeRequest: Encodable, Equatable {
    let segmentIds: [String]
    let keepId: String
    let expectedVersions: [String: Int]
    /// Absent unless set, so every other join sends what it always sent.
    var joinGeometry: Bool?
    var moveIntoRegion: Bool?
    /// A word broken at a line's end joined as one word with both pieces' shapes (`segment-editor.edge.word-across-lines`).
    var keepShapes: Bool?

    enum CodingKeys: String, CodingKey {
        case segmentIds = "segment_ids", keepId = "keep_id", expectedVersions = "expected_versions"
        case joinGeometry = "join_geometry", moveIntoRegion = "move_into_region", keepShapes = "keep_shapes"
    }
}

/// `segment.update_many`: one row's part of a selection-wide attribute change. Only the fact being
/// set is sent; the others stay absent, which the engine reads as "unchanged".
struct SegmentAttributeUpdateParams: Encodable, Equatable {
    let segmentId: String
    let expectedVersion: Int
    var kind: String?
    var isFurniture: Bool?
    var direction: String?
    var language: String?
    var script: String?
    /// The region type a person chose; the engine keeps the model's label in the version history.
    var kindRaw: String?
    /// A region's line progression (ltr, rtl, ttb, btt).
    var lineProgression: String?
    /// Degrees clockwise the text is turned from upright; the engine takes it modulo 360.
    var orientation: Double?

    enum CodingKeys: String, CodingKey {
        case segmentId = "segment_id", expectedVersion = "expected_version", kind
        case isFurniture = "is_furniture", direction, language, script, lineProgression = "line_progression"
        case orientation, kindRaw = "kind_raw"
    }

    func encode(to encoder: any Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(segmentId, forKey: .segmentId)
        try container.encode(expectedVersion, forKey: .expectedVersion)
        try container.encodeIfPresent(kind, forKey: .kind)
        try container.encodeIfPresent(kindRaw, forKey: .kindRaw)
        try container.encodeIfPresent(lineProgression, forKey: .lineProgression)
        try container.encodeIfPresent(orientation, forKey: .orientation)
        try container.encodeIfPresent(isFurniture, forKey: .isFurniture)
        try container.encodeIfPresent(direction, forKey: .direction)
        try container.encodeIfPresent(language, forKey: .language)
        try container.encodeIfPresent(script, forKey: .script)
    }
}

struct SegmentUpdateManyRequest: Encodable, Equatable {
    let updates: [SegmentAttributeUpdateParams]
}
