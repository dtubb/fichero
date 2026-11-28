//
//  StorageThumbnailCacheTests.swift
//  FicheroTests
//
//  Bounded thumbnail-cache eviction (#719). The eager-prefetch path warms
//  StorageService.thumbnailCache for every image in a folder; this
//  verifies the cache stays bounded (FIFO, oldest-first) so a folder with
//  thousands of images can't grow it without limit.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import SwiftUI
import Testing

@MainActor
struct StorageThumbnailCacheTests {

    private func makeService() -> StorageService {
        StorageService(ficheroClient: FicheroClient(libraryPath: nil))
    }

    private let dummy = Image(systemName: "photo")

    @Test("cache count never exceeds the limit")
    func cacheStaysBounded() {
        let service = makeService()
        let limit = StorageService.thumbnailCacheLimit
        for index in 0..<(limit + 50) {
            service.cacheThumbnail(dummy, for: "doc-\(index)")
        }
        #expect(service.thumbnailCacheCount == limit)
    }

    @Test("oldest entries are evicted first; newest survive")
    func evictsOldestFirst() {
        let service = makeService()
        let limit = StorageService.thumbnailCacheLimit
        for index in 0..<(limit + 5) {
            service.cacheThumbnail(dummy, for: "doc-\(index)")
        }
        // doc-0...doc-4 were the first inserted → evicted.
        #expect(service.cachedThumbnail(for: "doc-0") == nil)
        #expect(service.cachedThumbnail(for: "doc-4") == nil)
        // doc-5 onward survive.
        #expect(service.cachedThumbnail(for: "doc-5") != nil)
        #expect(service.cachedThumbnail(for: "doc-\(limit + 4)") != nil)
    }

    @Test("re-caching an existing id does not grow order / double-evict")
    func reCachingSameIdIsStable() {
        let service = makeService()
        for _ in 0..<10 {
            service.cacheThumbnail(dummy, for: "stable")
        }
        #expect(service.thumbnailCacheCount == 1)
        #expect(service.cachedThumbnail(for: "stable") != nil)
    }

    @Test("invalidate removes the entry from cache and order")
    func invalidateClearsEntry() {
        let service = makeService()
        service.cacheThumbnail(dummy, for: "doc-a")
        service.cacheThumbnail(dummy, for: "doc-b")
        service.invalidateImageCache(for: "doc-a")
        #expect(service.cachedThumbnail(for: "doc-a") == nil)
        #expect(service.cachedThumbnail(for: "doc-b") != nil)
        #expect(service.thumbnailCacheCount == 1)
    }

    /// A thumbnail of known pixels: 8 x 6, one colour.
    private func pixelThumbnail() throws -> Image {
        let context = try #require(CGContext(
            data: nil, width: 8, height: 6, bitsPerComponent: 8, bytesPerRow: 0,
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ))
        context.setFillColor(red: 1, green: 0, blue: 0, alpha: 1)
        context.fill(CGRect(x: 0, y: 0, width: 8, height: 6))
        return Image(decorative: try #require(context.makeImage()), scale: 1.0)
    }

    @Test("a cached thumbnail answers as a platform image of the same shape, the same one each time (#7101)")
    func cachedThumbnailAnswersAsPixels() throws {
        let service = makeService()
        #expect(service.cachedThumbnailPixels(for: "doc-a") == nil)
        service.cacheThumbnail(try pixelThumbnail(), for: "doc-a")
        let pixels = try #require(service.cachedThumbnailPixels(for: "doc-a"))
        #expect(pixels.size.width / pixels.size.height == 8.0 / 6.0)
        #expect(service.cachedThumbnailPixels(for: "doc-a") === pixels)
    }

    @Test("the thumbnail's pixels go when the thumbnail goes, and follow a replaced thumbnail (#7101)")
    func thumbnailPixelsFollowTheCache() throws {
        let service = makeService()
        service.cacheThumbnail(try pixelThumbnail(), for: "doc-a")
        let first = try #require(service.cachedThumbnailPixels(for: "doc-a"))
        service.cacheThumbnail(try pixelThumbnail(), for: "doc-a")
        #expect(service.cachedThumbnailPixels(for: "doc-a") !== first)
        service.invalidateImageCache(for: "doc-a")
        #expect(service.cachedThumbnailPixels(for: "doc-a") == nil)
    }
}
