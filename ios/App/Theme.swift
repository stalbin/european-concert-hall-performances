import SwiftUI
import UIKit

extension UIColor {
    convenience init(hex: UInt32) {
        self.init(red: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
                  blue: CGFloat(hex & 0xFF) / 255, alpha: 1)
    }
}

extension Color {
    /// En färg för ljust och en för mörkt läge. Färgerna kommer från Android-appens Theme.kt (se AppTheme.swift).
    init(light: UInt32, dark: UInt32) {
        self.init(uiColor: UIColor { $0.userInterfaceStyle == .dark ? UIColor(hex: dark) : UIColor(hex: light) })
    }

    static let appDim = Color(uiColor: .secondaryLabel)
    static let appErrorContainer = Color(light: 0xFFDAD6, dark: 0x93000A)
    static let appOnErrorContainer = Color(light: 0x410002, dark: 0xFFDAD6)
}
