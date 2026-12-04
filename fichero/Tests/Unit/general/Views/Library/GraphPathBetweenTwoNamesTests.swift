@testable import Fichero
import Foundation
import Testing

struct GraphPathBetweenTwoNamesTests {

    @Test("the path request names the engine's own query parameters")
    func queryNamesMatchTheRoute() {
        let items = EntityService.graphPathQuery(from: "a", to: "b")
        #expect(items == [URLQueryItem(name: "source", value: "a"), URLQueryItem(name: "target", value: "b")])
    }
}

struct KGPathChainDecodeTests {
    @Test("the chain decodes the route's path of entity ids")
    func decodesTheRoutePath() throws {
        let json = #"{"source_id":"a","target_id":"c","path":["a","b","c"],"length":2}"#
        #expect(try KGPathChain.decode(Data(json.utf8)).path == ["a", "b", "c"])
    }
}
