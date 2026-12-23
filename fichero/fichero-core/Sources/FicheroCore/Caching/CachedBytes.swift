import Foundation

/// `Data` as a class, so `NSCache` can hold it.
public final class CachedBytes: Sendable {
    public let data: Data
    public init(_ data: Data) { self.data = data }
}
