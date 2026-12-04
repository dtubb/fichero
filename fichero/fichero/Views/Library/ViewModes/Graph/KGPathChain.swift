import Foundation

/// The shortest chain between two names, as `/api/kg/graph/path` returns it:
/// `{source_id, target_id, path: [entity ids], length}`. An empty `path` means no chain.
struct KGPathChain: Decodable, Equatable {
    let path: [String]

    static func decode(_ data: Data) throws -> KGPathChain {
        try JSONDecoder().decode(KGPathChain.self, from: data)
    }
}
