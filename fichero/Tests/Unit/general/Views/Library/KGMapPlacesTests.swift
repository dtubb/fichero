@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The map draws only places the sources name until Show Inferred is on; a pin
/// holds every statement at its point; a folder or the project scopes the map
/// (#6776, #5037).
@Suite(.tags(.knowledgeGraph))
struct KGMapPlacesTests {
    private func claim(
        _ id: String, lat: Double?, lon: Double = 1, place: String? = nil, source: String? = nil
    ) -> Components.Schemas.KnowledgeClaim {
        var row = Components.Schemas.KnowledgeClaim(id: id, text: "statement \(id)")
        row.claimGeo = lat.map { Components.Schemas.GeoPoint(lat: $0, lon: lon) }
        row.claimLocation = place
        row.confidenceSource = source
        return row
    }

    @Test("inferred points are hidden by default, counted, and shown when asked")
    func inferredHiddenByDefault() {
        let claims = [
            claim("a", lat: 2, place: "Quibdó"),
            claim("b", lat: 3, place: "Istmina", source: "heuristic")
        ]
        let off = KGMapPlaces(claims: claims, showInferred: false)
        #expect(off.places.map(\.label) == ["Quibdó"])
        #expect(off.hiddenInferredCount == 1)
        let shown = KGMapPlaces(claims: claims, showInferred: true)
        #expect(shown.places.count == 2)
        #expect(shown.hiddenInferredCount == 0)
        #expect(shown.places.last?.provenance == .inferred)
    }

    @Test("statements at one point share a pin, each reachable from it")
    func samePointOnePin() {
        let places = KGMapPlaces(
            claims: [claim("a", lat: 2, place: "Quibdó"), claim("b", lat: 2, place: "Quibdó")],
            showInferred: false
        )
        #expect(places.places.count == 1)
        #expect(places.places.first?.claims.map(\.id) == ["a", "b"])
    }

    @Test("a name with no coordinate is listed once, never pinned")
    func unplacedStaysListed() {
        let places = KGMapPlaces(
            claims: [claim("a", lat: nil, place: "Condoto"), claim("b", lat: nil, place: "Condoto")],
            showInferred: false
        )
        #expect(places.places.isEmpty)
        #expect(places.unplaced == ["Condoto"])
    }

    @Test("a folder scopes the map to its id; the project to none")
    func scopes() {
        #expect(KGMapPlaces.scopeId(folderId: "f1", projectWide: false) == "f1")
        #expect(KGMapPlaces.scopeId(folderId: "f1", projectWide: true) == nil)
        #expect(KGMapPlaces.scopeId(folderId: nil, projectWide: false) == nil)
    }
}
