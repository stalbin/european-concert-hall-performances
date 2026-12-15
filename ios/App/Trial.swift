import Foundation
import Security

/// Provperiod och engångsköp på iPhone: tre dygn (App Store kräver minst tre dagar; Android har kvar två veckor tills vidare).
/// Räknat från första gången appen öppnas:
///  - första och andra dygnet: appen fungerar som vanligt (välkomstrutan visas första gången)
///  - tredje dygnet: påminnelse när appen öppnas ("provperioden slutar om 1 dag")
///  - från och med fjärde dygnet: bara låssidan med köpknappen (ingen respit, lockDay = trialDays)
/// Ett köp (App Store, engångsköp) låser upp appen för alltid.
enum TrialPolicy {
    static let remindFromDay = 2
    static let trialDays = 3
    static let lockDay = 3
    private static let dayMs: Int64 = 24 * 60 * 60 * 1000

    enum Phase: Equatable {
        case unlocked
        case quiet
        case reminder(trialDaysLeft: Int)
        case grace(daysUntilLock: Int)
        case locked

        var nags: Bool {
            switch self {
            case .reminder, .grace: return true
            default: return false
            }
        }
    }

    /// Dygn kvar av provperioden (0 när den är slut).
    static func daysLeft(firstOpenMs: Int64, nowMs: Int64) -> Int {
        max(0, trialDays - Int(max(0, nowMs - firstOpenMs) / dayMs))
    }

    static func phase(purchased: Bool, firstOpenMs: Int64, nowMs: Int64) -> Phase {
        if purchased { return .unlocked }
        let days = Int(max(0, nowMs - firstOpenMs) / dayMs)
        if days < remindFromDay { return .quiet }
        if days < trialDays { return .reminder(trialDaysLeft: trialDays - days) }
        if days < lockDay { return .grace(daysUntilLock: lockDay - days) }
        return .locked
    }
}

/// Sparar första öppningen. Den sparas också i nyckelringen (Keychain), som finns kvar om appen tas bort och
/// installeras igen, så provperioden börjar inte om. Klockan räknas aldrig bakåt: om telefonens klocka ställs
/// tillbaka används den senaste tid appen har sett.
final class TrialStore {
    private let defaults: UserDefaults
    private let useKeychain: Bool

    init(defaults: UserDefaults = .standard, useKeychain: Bool = true) {
        self.defaults = defaults
        self.useKeychain = useKeychain
    }

    static func nowMs() -> Int64 { Int64(Date().timeIntervalSince1970 * 1000) }

    func now() -> Int64 {
        let last = max(Int64(defaults.integer(forKey: "licens.last_seen")), keychainInt("last_seen") ?? 0)
        let effective = max(TrialStore.nowMs(), last)
        if effective > last {
            defaults.set(Int(effective), forKey: "licens.last_seen")
            // Nyckelringen skrivs högst en gång i timmen
            if effective - last > 3_600_000 || keychainInt("last_seen") == nil { setKeychainInt("last_seen", effective) }
        }
        return effective
    }

    func firstOpen() -> Int64 {
        let stored = [Int64(defaults.integer(forKey: "licens.first_open")), keychainInt("first_open") ?? 0]
            .filter { $0 > 0 }.min()
        if let stored {
            defaults.set(Int(stored), forKey: "licens.first_open")
            if keychainInt("first_open") != stored { setKeychainInt("first_open", stored) }
            return stored
        }
        let n = now()
        defaults.set(Int(n), forKey: "licens.first_open")
        setKeychainInt("first_open", n)
        return n
    }

    /// Provperiodens start från App Store (köpet av provperioden) gäller om den är tidigare.
    func adoptStart(_ ms: Int64) {
        if ms > 0 && ms < firstOpen() {
            defaults.set(Int(ms), forKey: "licens.first_open")
            setKeychainInt("first_open", ms)
        }
    }

    var purchased: Bool {
        get { defaults.bool(forKey: "licens.purchased") }
        set { defaults.set(newValue, forKey: "licens.purchased") }
    }

    /// Välkomstrutan om provperioden visas bara första gången appen öppnas.
    var welcomeShown: Bool {
        get { defaults.bool(forKey: "licens.welcome_shown") }
        set { defaults.set(newValue, forKey: "licens.welcome_shown") }
    }

    var lastReminderMs: Int64 {
        get { Int64(defaults.integer(forKey: "licens.last_reminder")) }
        set { defaults.set(Int(newValue), forKey: "licens.last_reminder") }
    }

    func daysLeft() -> Int { TrialPolicy.daysLeft(firstOpenMs: firstOpen(), nowMs: now()) }

    func phase() -> TrialPolicy.Phase { TrialPolicy.phase(purchased: purchased, firstOpenMs: firstOpen(), nowMs: now()) }

    // MARK: - Nyckelringen

    private func query(_ key: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: (Bundle.main.bundleIdentifier ?? "app") + ".licens",
         kSecAttrAccount as String: key]
    }

    private func keychainInt(_ key: String) -> Int64? {
        guard useKeychain else { return nil }
        var q = query(key)
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let data = out as? Data,
              let s = String(data: data, encoding: .utf8) else { return nil }
        return Int64(s)
    }

    private func setKeychainInt(_ key: String, _ value: Int64) {
        guard useKeychain else { return }
        let data = Data(String(value).utf8)
        let q = query(key)
        if SecItemUpdate(q as CFDictionary, [kSecValueData as String: data] as CFDictionary) == errSecItemNotFound {
            var add = q
            add[kSecValueData as String] = data
            add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
            SecItemAdd(add as CFDictionary, nil)
        }
    }
}
