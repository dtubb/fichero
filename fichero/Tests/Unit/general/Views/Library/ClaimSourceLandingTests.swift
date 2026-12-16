@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Clicking a statement takes you to the page it was read from (#4666).
///
/// Daniel, 2026-09-04, on the SVO browser: the statements "seem to not be
/// applying." Three separate reasons a click did nothing:
///
///   1. The plain row click called `focusClaim()`, which assigns four
///      properties on a shared focus object and navigates nowhere.
///   2. `postOpenClaimSource` refused to issue the request at all unless the
///      claim's source page happened to be in the folder currently listed —
///      which, for a claim read off page 533 of a bundle while you browse the
///      entity list, it never is.
///   3. Even when the request went through, the highlight rode
///      `claimFocusState`, whose sync is match-or-CLEAR and is not re-run when
///      the page's text arrives. Following a claim changes the document, so
///      the text always arrived after the request, and the highlight was
///      cleared before it could match. 787b624c2 solved exactly this for
///      search with a latch; claims now use the same one.
@MainActor
struct ClaimSourceLandingTests {
    /// Every `ContentView+*.swift`, joined: the handlers these scans pin move between those files as
    /// they are split (StateEvents → EventHandlers / SelectionAndDetailEvents), and a path per scan
    /// broke four of them at the last split without anything behaving differently.
    static func contentViewSources() throws -> String {
        let dir = try AppSource.root().appendingPathComponent("Views/Shell/ContentView")
        let files = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)
            .filter { $0.lastPathComponent.hasPrefix("ContentView+") && $0.pathExtension == "swift" }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
        return try files.map { try String(contentsOf: $0, encoding: .utf8) }.joined(separator: "\n")
    }


    // MARK: - The latch

    @Test("a claim with a quote latches a passage anchor before navigating")
    func aClaimWithAQuoteLatchesAnAnchor() {
        ReaderPassageFocus.reset()
        defer { ReaderPassageFocus.reset() }

        ReaderPassageFocus.record(
            ReaderPassageAnchor(
                documentId: "page-533r",
                text: "Andres xptoval Hernandez Varela cañistin",
                charStart: 61,
                charEnd: 101
            )
        )
        let latched = ReaderPassageFocus.latest
        #expect(latched?.documentId == "page-533r")
        #expect(latched?.charStart == 61)
        // The matcher's shape, shared with the search path — one definition of
        // "where does this land in the text".
        #expect(latched?.highlightInfo["excerpt"] as? String
                == "Andres xptoval Hernandez Varela cañistin")
    }

    @Test("the latch is consumed by the document that used it, not by another")
    func theLatchIsConsumedByItsOwnDocument() {
        ReaderPassageFocus.reset()
        defer { ReaderPassageFocus.reset() }

        ReaderPassageFocus.record(
            ReaderPassageAnchor(documentId: "page-533r", text: "x", charStart: 0, charEnd: 1)
        )
        ReaderPassageFocus.consume(documentId: "page-999")
        #expect(ReaderPassageFocus.latest != nil, "another page must not eat this anchor")
        ReaderPassageFocus.consume(documentId: "page-533r")
        #expect(ReaderPassageFocus.latest == nil)
    }

    // MARK: - The wiring

    /// The claim path mints and latches an anchor, the way the search path
    /// does — wired, not merely wireable.
    @Test("following a claim source records and posts a passage anchor")
    func theClaimPathUsesThePassageSeam() throws {
        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent(
                    "Views/Shell/ContentView/ContentView+ClaimPassageLanding.swift"
                ),
            encoding: .utf8
        )
        #expect(source.contains("ReaderPassageFocus.record("))
        #expect(source.contains("ReaderPassageAnchor.kindKey"))
        #expect(source.contains("ReaderPassageAnchor.searchPassageKind"))

        let handler = try Self.contentViewSources()
        let body = try #require(
            handler.components(separatedBy: "func handleOpenClaimSource() {")
                .dropFirst().first
        )
        let scope = String(body.prefix(4000))
        // Recorded BEFORE the reveal, posted after: an anchor recorded after
        // the navigation is an anchor the newly-mounted reader never sees.
        let recordIndex = try #require(scope.range(of: "recordClaimPassageAnchor(request)"))
        let revealIndex = try #require(scope.range(of: "await revealResolvedSource(request)"))
        let postIndex = try #require(scope.range(of: "postClaimPassageAnchor(documentId: docId)"))
        #expect(recordIndex.lowerBound < revealIndex.lowerBound)
        #expect(revealIndex.lowerBound < postIndex.lowerBound)
    }

    /// The plain click navigates. It used to only set focus properties.
    @Test("a plain click on a statement goes to its source")
    func aPlainClickNavigatesToTheSource() throws {
        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent(
                    "Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCardView.swift"
                ),
            encoding: .utf8
        )
        let tap = try #require(
            source.components(separatedBy: ".onTapGesture {").dropFirst().first
        )
        #expect(String(tap.prefix(1500)).contains("navigateToSource()"))
    }

    /// The source page does not have to be in the folder you are looking at.
    @Test("following a claim does not require its page to be in the listing")
    func theListingDoesNotGateTheSourceOpen() throws {
        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent(
                    "Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift"
                ),
            encoding: .utf8
        )
        let function = try #require(
            source.components(separatedBy: "func postOpenClaimSource(").dropFirst().first
        )
        // CODE only. The function's body opens with a comment explaining that
        // it used to gate on `documentStore.currentDocuments` — so a raw scan
        // matched the very sentence describing the fix, and this assertion
        // could never have passed as written. Same class as the reader's
        // passage-anchor guard, which failed on its own explanation.
        #expect(!AppSource.codeOnly(String(function.prefix(1200))).contains("currentDocuments"))
    }

    // MARK: - #4834: a knowledge-surface reveal never becomes a selection

    /// `kg.read.source-request-declares-intent` — a knowledge-surface reveal
    /// (`.preview`/`.both`) must never write the sidebar mode, the browser
    /// selection, or the inspector sidebar/pane focus. Only a `.reader`
    /// (navigational) request may still do those.
    @Test("a knowledge-surface reveal never writes sidebar mode or selection")
    func knowledgeSurfaceRevealNeverWritesSidebarModeOrSelection() throws {
        let handler = try Self.contentViewSources()
        let body = try #require(
            handler.components(separatedBy: "func handleOpenClaimSource() {")
                .dropFirst().first
        )
        let scope = AppSource.codeOnly(String(body.prefix(4000)))
        // The isKnowledgeSurface guard must wrap every write that would
        // change what's currently shown — not merely exist somewhere in
        // the function.
        let guardIndex = try #require(scope.range(of: "if !isKnowledgeSurface {"))
        let guardScope = String(scope[guardIndex.upperBound...].prefix(300))
        // #6952 (032cae1a09) removed the reveal's `sidebarMode = .library` switch with the
        // takeover mode it fed: the handler writes no sidebar mode at all, in either branch.
        #expect(!scope.contains("sidebarMode"))
        #expect(guardScope.contains("showInspectorSidebar = true"))
        #expect(guardScope.contains("focusedPane = .inspector"))
    }

    /// The scans above read a fixed window after `func handleOpenClaimSource() {`. A function placed after the
    /// handler in the same file falls inside that window: `applyUIVerb`'s `sidebarMode = .library` did, and the
    /// sidebar-mode guard went red on a handler that writes no sidebar mode (#6952).
    @Test("the claim-source handler's scan window holds no other function")
    func handlerScanWindowHoldsNoOtherFunction() throws {
        let handler = try Self.contentViewSources()
        let body = try #require(
            handler.components(separatedBy: "func handleOpenClaimSource() {")
                .dropFirst().first
        )
        let window = String(body.prefix(4000))
        let fileEnd = window.range(of: "\nimport ") ?? (window.endIndex..<window.endIndex)
        #expect(!window[..<fileEnd.lowerBound].contains("func "))
    }

    /// `kg.read.span-reuses-existing-location-resolver` — both destinations
    /// share the SAME `revealResolvedSource` call, which shares the SAME
    /// `locationService.resolve` inside it (pinned separately below) — so a
    /// `.both` request's passage and region highlights can never disagree
    /// about which location they resolved.
    @Test("both highlight channels are posted from the one resolved request")
    func bothHighlightChannelsShareTheOneResolve() throws {
        let handler = try Self.contentViewSources()
        let body = try #require(
            handler.components(separatedBy: "func handleOpenClaimSource() {")
                .dropFirst().first
        )
        let scope = AppSource.codeOnly(String(body.prefix(4000)))
        // Neither highlight post is gated on destination — one resolve,
        // both channels, every time; the ONLY thing destination gates is
        // whether the selection itself moves.
        let revealIndex = try #require(scope.range(of: "await revealResolvedSource(request)"))
        let afterReveal = String(scope[revealIndex.upperBound...])
        #expect(afterReveal.contains("postClaimPassageAnchor(documentId: docId)"))
        #expect(afterReveal.contains("name: .ficheroNavigateToPage"))

        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent("Views/Shell/ContentView/ContentView+SourceNavigation.swift"),
            encoding: .utf8
        )
        #expect(source.contains("documentStore.locationService.resolve(request.asLocation)"))
    }

    /// A `.reader` (navigational) request still ends up on the selection-
    /// changing path — the source outline, annotations and artifacts
    /// inspector keep today's behavior exactly.
    @Test("a .reader request still navigates through the selection-changing path")
    func readerDestinationStillNavigates() throws {
        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent("Views/Shell/ContentView/ContentView+SourceNavigation.swift"),
            encoding: .utf8
        )
        let body = try #require(
            source.components(separatedBy: "func revealResolvedSource(_ request: ClaimSourceNavigationRequest) async {")
                .dropFirst().first
        )
        // Scoped to the function's OWN body (up to its closing brace at the
        // extension's member indent), not a character count: a fixed
        // `prefix(900)` broke when diagnostics were added inside the function
        // (#4834) and the line it looks for moved past the window.
        let ownBody = body.components(separatedBy: "\n    }\n").first ?? body
        let scope = AppSource.codeOnly(String(ownBody))
        #expect(scope.contains("if request.destination == .reader {"))
        #expect(scope.contains("await navigateToResolvedSource(target)"))
        #expect(scope.contains("sourceRevealDocument = target"))
    }

    /// `sourceRevealDocument`'s own declaration says the Inspector never
    /// reads it — pinned here as a cross-file invariant so the two
    /// properties cannot drift back into agreement by accident.
    @Test("inspectorDocument never reads sourceRevealDocument")
    func inspectorDocumentIgnoresSourceRevealDocument() throws {
        let source = try String(
            contentsOf: AppSource.root()
                .appendingPathComponent("Views/Shell/ContentView/ContentView+StateSelection.swift"),
            encoding: .utf8
        )
        let body = try #require(
            source.components(separatedBy: "var inspectorDocument: Document? {")
                .dropFirst().first
        )
        #expect(!AppSource.codeOnly(String(body.prefix(2000))).contains("sourceRevealDocument"))
    }

    /// A real selection change always outranks a pending knowledge-surface
    /// reveal — both `.onChange` entry points clear it unconditionally,
    /// before any early-return.
    @Test("a real sidebar or browser selection change clears the reveal")
    func realSelectionChangeClearsTheReveal() throws {
        let source = try Self.contentViewSources()
        for signature in [
            "func handleSidebarSelectionChange(_ newFolderId: String?) {",
            "func handleBrowserSelectionChange(_ newSelection: Set<String>) {"
        ] {
            let body = try #require(source.components(separatedBy: signature).dropFirst().first)
            let firstStatement = AppSource.codeOnly(String(body.prefix(400)))
            #expect(firstStatement.contains("sourceRevealDocument = nil"), Comment(rawValue: signature))
        }
    }

    /// `effectiveWorkflowRunSelection` — the ONE accessor every launch
    /// surface reads — must never widen to include a document a reveal
    /// merely showed, never selected.
    @Test("a knowledge-surface reveal never reaches the workflow run selection")
    func revealNeverReachesWorkflowRunSelection() throws {
        let source = try Self.contentViewSources()
        let body = try #require(
            source.components(separatedBy: "var effectiveWorkflowRunSelection: [String] {")
                .dropFirst().first
        )
        #expect(!AppSource.codeOnly(String(body.prefix(400))).contains("sourceRevealDocument"))
    }

    // MARK: - #4834 slice E: claim cards and the graph tab move to .both

    /// Claim-card reveal (`postOpenClaimSource`, reached from the quote button,
    /// the quick-look chip's Reveal, and the card's tap gesture) — the actual
    /// navigating site — is `.both`; the two claim-card ROW builders
    /// (attestation list, corroboration list) are `.both` too.
    @Test("claim cards reveal at .both — the main site and both row lists")
    func claimCardsRevealAtBoth() throws {
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift"
            ),
            encoding: .utf8
        )
        let mainSite = try #require(
            source.components(separatedBy: "func postOpenClaimSource(").dropFirst().first
        )
        let mainScope = try #require(mainSite.components(separatedBy: "\n    }").first)
        #expect(mainScope.contains("destination: .both"))

        let attestationSite = try #require(
            source.components(separatedBy: "var attestationList: some View {").dropFirst().first
        )
        let attestationScope = try #require(attestationSite.components(separatedBy: "} label: {").first)
        #expect(attestationScope.contains("destination: .both"))

        let corroborationSite = try #require(
            source.components(separatedBy: "var corroborationSection: some View {").dropFirst().first
        )
        let corroborationScope = try #require(corroborationSite.components(separatedBy: "} label: {").first)
        #expect(corroborationScope.contains("destination: .both"))
    }

    /// The graph tab surfaces — the KG surface's graph-edge reveal, the force
    /// graph's edge click, and both web-pane coordinators — all reveal at
    /// `.both`. The KG surface's "related document" row stays `.reader` — a
    /// document pick, not a statement.
    @Test("the graph tab surfaces reveal at .both")
    func graphTabSurfacesRevealAtBoth() throws {
        let kgSurface = try AppSource.text("Views/Reader/Knowledge/DocumentKGSurface.swift")
        let graphSite = try #require(
            kgSurface.components(separatedBy: "ClaimSourceRequest.request(").dropFirst().first
        )
        let graphScope = try #require(graphSite.components(separatedBy: ") {").first)
        #expect(graphScope.contains("destination: .both"))
        #expect(kgSurface.contains("ClaimSourceNavigationRequest(documentId: relatedId, destination: .reader)"))

        let forceGraph = try AppSource.text(
            "Views/Library/ViewModes/Graph/Ontology/ForceDirectedGraphView+Render.swift"
        )
        #expect(forceGraph.contains("destination: .both"))
        #expect(!forceGraph.contains("destination: .reader"))

        let macCoordinator = try AppSource.text("Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift")
        #expect(macCoordinator.contains("destination: .both"))
        let iosCoordinator = try AppSource.text("Views/Reader/Knowledge/DocumentKGWebPaneCoordinatoriOS.swift")
        #expect(iosCoordinator.contains("destination: .both"))
    }

    // MARK: - #4834 slice E: the claims table's row selection stays a selection

    /// A single-row selection still opens the source through the SAME
    /// selection-linked path as before, unchanged — `.reader`, tied to
    /// `.onChange(of: selection)`.
    @Test("a claims-table row selection still opens source through .reader, unchanged")
    func claimsTableSelectionStillOpensAtReader() throws {
        let source = try AppSource.text("Views/Library/ViewModes/Table/ClaimsLibraryContent.swift")
        let body = try #require(
            source.components(separatedBy: "private func openSource(").dropFirst().first
        )
        let scope = try #require(body.components(separatedBy: "\n    }").first)
        #expect(scope.contains("destination: .reader"))
    }

    /// The smallest addition for "see the evidence without selecting": one
    /// context-menu item, `.both`, that never touches `selection`.
    @Test("the claims table's Reveal Source menu item is .both and does not select")
    func claimsTableRevealSourceMenuItemIsBoth() throws {
        let tableSource = try AppSource.text("Views/Library/ViewModes/Table/ClaimsTableView.swift")
        #expect(tableSource.contains("var onRevealSource: ((Components.Schemas.KnowledgeClaim) -> Void)?"))
        #expect(tableSource.contains(#"Label("Reveal Source", systemImage: "doc.text.magnifyingglass")"#))

        let contentSource = try AppSource.text("Views/Library/ViewModes/Table/ClaimsLibraryContent.swift")
        let body = try #require(
            contentSource.components(separatedBy: "private func revealSource(").dropFirst().first
        )
        let scope = try #require(body.components(separatedBy: "\n    }").first)
        #expect(scope.contains("destination: .both"))
        #expect(!scope.contains("selection ="), "revealing the source must never write the row selection")
    }
}

/// A geocoded pin is drawn as a guess, because that is what it is (#4668).
///
/// The engine now writes a coordinate onto extracted claims — which is what
/// makes the map plot anything at all — and marks each one `inferred` with
/// `created_by: "geocoder"`. Without the classifier reading that, every
/// gazetteer hit would render as a solid pin: the archive asserting a
/// precision it never had, with no way for a reader to tell.
@MainActor
struct ClaimGeoProvenanceTests {

    private func place(
        basis: Components.Schemas.EvidenceBasis,
        createdBy: String?,
        lat: Double? = 2.4448
    ) -> Components.Schemas.EvidentialPlace {
        var value = Components.Schemas.EvidentialPlace(label: "Popayán", basis: basis)
        value.lat = lat
        value.lon = -76.6147
        value.createdBy = createdBy
        return value
    }

    private func claim(
        places: [Components.Schemas.EvidentialPlace]
    ) -> Components.Schemas.KnowledgeClaim {
        var row = Components.Schemas.KnowledgeClaim(id: "c1", text: "Pedro travelled to Popayán.")
        row.claimGeo = Components.Schemas.GeoPoint(lat: 2.4448, lon: -76.6147)
        row.placeValues = places
        return row
    }

    @Test("a geocoded point renders as inferred")
    func aGeocodedPointIsInferred() {
        let row = claim(places: [place(basis: .inferred, createdBy: "geocoder")])
        #expect(KGSpatial.isGeocoded(row))
        #expect(KGSpatial.provenance(for: row) == .inferred)
    }

    @Test("a hand-placed point stays asserted")
    func aHandPlacedPointIsAsserted() {
        let row = claim(places: [place(basis: .asserted, createdBy: "extractor")])
        #expect(!KGSpatial.isGeocoded(row))
        #expect(KGSpatial.provenance(for: row) == .asserted)
    }

    @Test("a place row with no coordinate does not make the claim geocoded")
    func aPlaceWithoutACoordinateIsNotAGeocode() {
        // A source-anchored region ("the province of Popayán") is inferred and
        // carries no point; it must not demote a real fix beside it.
        let row = claim(places: [place(basis: .inferred, createdBy: "extractor", lat: nil)])
        #expect(!KGSpatial.isGeocoded(row))
    }

    @Test("a claim with no coordinate at all is inferred and unplottable")
    func aClaimWithNoPointIsInferred() {
        var row = Components.Schemas.KnowledgeClaim(id: "c2", text: "Pedro travelled.")
        row.claimGeo = nil
        #expect(KGSpatial.provenance(for: row) == .inferred)
    }
}
