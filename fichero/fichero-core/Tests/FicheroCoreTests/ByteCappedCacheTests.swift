@testable import FicheroCore
import Foundation
import Testing

@Suite("ByteCappedCache (#8261)")
struct ByteCappedCacheTests {
    @Test("a stored value is read back and removed")
    func roundTrip() {
        let cache = ByteCappedCache<CachedBytes>(byteLimit: 1024)
        cache.set(CachedBytes(Data(count: 10)), for: "a", cost: 10)
        #expect(cache["a"]?.data.count == 10)
        cache.remove("a")
        #expect(cache["a"] == nil)
    }

    @Test("removeAll empties the cache, as a memory-pressure event does")
    func removeAllEmpties() {
        let cache = ByteCappedCache<CachedBytes>(byteLimit: 1024)
        cache.set(CachedBytes(Data(count: 10)), for: "a", cost: 10)
        cache.removeAll()
        #expect(cache["a"] == nil)
    }

    @Test("the byte cap evicts: 100 entries of 1 MB never all stay under a 4 MB cap")
    func capEvicts() {
        let cache = ByteCappedCache<CachedBytes>(byteLimit: 4 * 1024 * 1024)
        for index in 0..<100 {
            cache.set(CachedBytes(Data(count: 1_048_576)), for: "k\(index)", cost: 1_048_576)
        }
        let kept = (0..<100).filter { cache["k\($0)"] != nil }.count
        #expect(kept <= 4)
    }
}
