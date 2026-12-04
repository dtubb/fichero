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
