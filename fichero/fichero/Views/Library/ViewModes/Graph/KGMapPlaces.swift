import CoreLocation
import FicheroAPIClient
import Foundation

/// What the map draws from a list of claims, as plain values (#6776, #5037).
///
/// Pins come only from places the sources name: a geocoded, coarse or
/// low-trust point is inferred (`KGSpatial.provenance`) and stays off the map
/// until the person turns Show Inferred on. Hidden ones are counted, never
/// dropped without a word, and a name with no coordinate stays in `unplaced`.
struct KGMapPlaces {
    /// One spot on the map and the statements behind it (#6776). Claims that carry
    /// the same coordinate share a pin, so a click can open every statement there.
    struct Place: Identifiable {
        let id: String
        let label: String
        let coordinate: CLLocationCoordinate2D
        let claims: [Components.Schemas.KnowledgeClaim]
        /// Asserted when any statement here gives the point itself.
        let provenance: KGProvenance
    }

    let places: [Place]
    let hiddenInferredCount: Int
    let unplaced: [String]

    init(claims: [Components.Schemas.KnowledgeClaim], showInferred: Bool) {
        var order: [String] = []
        var grouped: [String: [Components.Schemas.KnowledgeClaim]] = [:]
        var hidden = 0
        var seen = Set<String>()
        var names: [String] = []
        for claim in claims {
            guard let geo = claim.claimGeo else {
                if let place = claim.claimLocation?.trimmingCharacters(in: .whitespacesAndNewlines),
                   !place.isEmpty, seen.insert(place).inserted {
                    names.append(place)
                }
                continue
            }
            guard CLLocationCoordinate2DIsValid(CLLocationCoordinate2D(latitude: geo.lat, longitude: geo.lon)) else {
                continue
            }
            if !showInferred, KGSpatial.provenance(for: claim) == .inferred {
                hidden += 1
                continue
            }
            let key = String(format: "%.5f,%.5f", geo.lat, geo.lon)
            if grouped[key] == nil { order.append(key) }
            grouped[key, default: []].append(claim)
        }
        places = order.compactMap { key in
            guard let group = grouped[key], let geo = group.first?.claimGeo else { return nil }
            let label = group.lazy.compactMap { $0.claimLocation ?? $0.claimGeo?.placeName }.first
                ?? group.first?.subjectCanonical ?? "Place"
            let asserted = group.contains { KGSpatial.provenance(for: $0) == .asserted }
            return Place(
                id: key, label: label,
                coordinate: CLLocationCoordinate2D(latitude: geo.lat, longitude: geo.lon),
                claims: group, provenance: asserted ? .asserted : .inferred
            )
        }
        hiddenInferredCount = hidden
        unplaced = names
    }

    /// The claim scope a surface asks the engine for: a folder's own id (with
    /// its descendants), or nil for the whole project.
    static func scopeId(folderId: String?, projectWide: Bool) -> String? {
        projectWide ? nil : folderId
    }
}
