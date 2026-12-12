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

    init(row: ModelsProviderRules.Row, size: CGFloat) {
        self.init(logo: row.logo, color: Components.Schemas.ProviderCatalogResponse.color(named: row.colorName), size: size)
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
        .accessibilityHidden(true)
    }
}

#Preview("Provider logo, symbol") {
    ProviderLogoView(logo: .symbol("puzzlepiece.extension"), color: .blue, size: 40)
        .padding()
}
