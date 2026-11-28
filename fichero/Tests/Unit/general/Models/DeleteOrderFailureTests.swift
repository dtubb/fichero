@testable import Fichero
import Foundation
import Testing

/// `affordances.failure.delete-order-alerts` (#7109): each failing branch of an order's delete returns the alert.
@Suite("Delete order failure")
@MainActor
struct DeleteOrderFailureTests {
    struct Boom: LocalizedError { var errorDescription: String? { "the engine said no" } }

    @Test("a delete that works returns no alert and re-reads the list")
    func works() async {
        var reloaded = false
        let prompt = await OrderDeletion.run(orderName: "Draft", delete: {}, reload: { reloaded = true })
        #expect(prompt == nil)
        #expect(reloaded)
    }

    @Test("a missing service is a failure naming the order, not a silent return")
    func missingService() async {
        let prompt = await OrderDeletion.run(orderName: "Draft", delete: nil, reload: {})
        #expect(prompt?.title == "The order could not be deleted")
        #expect(prompt?.message.contains("Draft") == true)
    }

    @Test("a failed delete shows the engine's reason and the order's name, and does not re-read")
    func failedDelete() async {
        var reloaded = false
        let prompt = await OrderDeletion.run(orderName: "Draft", delete: { throw Boom() }, reload: { reloaded = true })
        #expect(prompt?.title == "The order could not be deleted")
        #expect(prompt?.message.contains("the engine said no") == true)
        #expect(prompt?.message.contains("Draft") == true)
        #expect(!reloaded)
    }

    @Test("a failed re-read is reported, so a deleted order is not left listed in silence")
    func failedReload() async {
        let prompt = await OrderDeletion.run(orderName: "Draft", delete: {}, reload: { throw Boom() })
        #expect(prompt?.title == "The order could not be deleted")
        #expect(prompt?.message.contains("the engine said no") == true)
        #expect(prompt?.message.contains("Draft") == true)
    }
}
