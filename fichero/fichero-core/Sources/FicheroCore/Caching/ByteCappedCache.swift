import Foundation

/// A string-keyed cache bounded by total bytes (`NSCache.totalCostLimit`) that empties itself on a
/// system memory-pressure warning. One type for the app's large byte caches (`StorageService`
/// source/display bytes, `RenditionService` content), so none of them is an unbounded dictionary (#8261).
public final class ByteCappedCache<Value: AnyObject>: @unchecked Sendable {
    private let cache = NSCache<NSString, Value>()
    private var pressureSource: DispatchSourceMemoryPressure?

    public init(byteLimit: Int) {
        cache.totalCostLimit = byteLimit
        let source = DispatchSource.makeMemoryPressureSource(eventMask: [.warning, .critical], queue: .main)
        source.setEventHandler { [weak self] in self?.cache.removeAllObjects() }
        source.resume()
        pressureSource = source
    }

    deinit { pressureSource?.cancel() }

    public subscript(key: String) -> Value? { cache.object(forKey: key as NSString) }

    public func set(_ value: Value, for key: String, cost: Int) {
        cache.setObject(value, forKey: key as NSString, cost: cost)
    }

    public func remove(_ key: String) { cache.removeObject(forKey: key as NSString) }

    public func removeAll() { cache.removeAllObjects() }
}
