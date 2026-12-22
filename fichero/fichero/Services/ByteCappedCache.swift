import Foundation

/// A string-keyed cache bounded by total bytes (`NSCache.totalCostLimit`) that empties itself on a
/// system memory-pressure warning. One type for the app's large byte caches (`StorageService`
/// source/display bytes, `RenditionService` content), so none of them is an unbounded dictionary (#8261).
///
/// Not thread-safe by itself beyond `NSCache`'s own guarantees; every owner is actor-isolated.
final class ByteCappedCache<Value: AnyObject>: @unchecked Sendable {
    private let cache = NSCache<NSString, Value>()
    private var pressureSource: DispatchSourceMemoryPressure?

    init(byteLimit: Int) {
        cache.totalCostLimit = byteLimit
        let source = DispatchSource.makeMemoryPressureSource(eventMask: [.warning, .critical], queue: .main)
        source.setEventHandler { [weak self] in self?.cache.removeAllObjects() }
        source.resume()
        pressureSource = source
    }

    deinit { pressureSource?.cancel() }

    subscript(key: String) -> Value? { cache.object(forKey: key as NSString) }

    func set(_ value: Value, for key: String, cost: Int) {
        cache.setObject(value, forKey: key as NSString, cost: cost)
    }

    func remove(_ key: String) { cache.removeObject(forKey: key as NSString) }

    func removeAll() { cache.removeAllObjects() }
}

/// `Data` as a class, so `NSCache` can hold it.
final class CachedBytes: Sendable {
    let data: Data
    init(_ data: Data) { self.data = data }
}
