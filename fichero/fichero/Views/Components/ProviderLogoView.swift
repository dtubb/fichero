import FicheroAPIClient
import SwiftUI

/// Displays provider logo - uses bundled image if available, SF Symbol as fallback
struct ProviderLogoView: View {
    let logo: ProviderLogo
    let color: Color
    let size: CGFloat

    init(entry: Components.Schemas.ProviderCatalogResponse, size: CGFloat) {
        self.init(logo: ProviderLogo(asset: entry.logoAsset, symbol: entry.icon), color: entry.swiftUIColor, size: size)
    }

    init(logo: ProviderLogo, color: Color, size: CGFloat) {
        self.logo = logo
        self.color = color
        self.size = size
    }

    var body: some View {
        Group {
            switch logo {
            case .asset(let name):
                // Use bundled logo image (SwiftUI loads directly from asset catalog)
                Image(name)
                    .resizable()
                    .aspectRatio(contentMode: .fit)
            case .symbol(let name):
                // Fallback to the catalog's SF Symbol
                Image(systemName: name)
                    .font(.system(size: size * 0.7))
                    .foregroundColor(color)
            }
        }
        .frame(width: size, height: size)
    }
}

/// What a provider is drawn with: the catalog's bundled logo when it has one, else the catalog's own SF Symbol.
enum ProviderLogo: Equatable, Sendable {
    case asset(String)
    case symbol(String)

    init(asset: String?, symbol: String) {
        if let asset, !asset.isEmpty { self = .asset(asset) } else { self = .symbol(symbol) }
    }
}
