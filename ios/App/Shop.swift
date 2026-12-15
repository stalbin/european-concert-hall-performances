import Foundation
import Observation
import StoreKit

/// Engångsköpet via App Store (StoreKit 2). Produkterna skapas i App Store Connect under appen → Köp inom appen:
///  - `eu_concerts_unlock_app`: icke förbrukningsbar, priset sätts där (ca 1 € plus moms)
///  - `eu_concerts_3_day_trial`: icke förbrukningsbar med priset 0, namn "3-day Trial". Så vill Apple att en tidsbegränsad
///    provperiod för en app med engångsköp ska se ut (App Review Guidelines 3.1.1). Namnet ska stämma med provperiodens
///    längd i appen (tre dygn). Den äldre `eu_concerts_trial_14_days` räknas fortfarande om någon redan har den.
@MainActor
@Observable
final class Shop {
    // Produkt-id:n är unika för hela utvecklarkontot i App Store, därför prefixet (eu_concerts_): unlock_app används av Arena.
    static let unlockID = "eu_concerts_unlock_app"
    static let trialID = "eu_concerts_3_day_trial"
    static let oldTrialID = "eu_concerts_trial_14_days"
    static func isTrial(_ id: String) -> Bool { id == trialID || id == oldTrialID }

    enum Message { case thanks, pending, unavailable, nothingToRestore }

    private(set) var purchased: Bool
    private(set) var price: String?
    /// Priset som visas: från App Store, eller i byggflödets skärmbilder ett exempelpris (`-screenshots -shotPrice "$0.99"`),
    /// eftersom simulatorn inte har några produkter.
    var shownPrice: String? {
        price ?? (screenshotMode ? screenshotSetting("shotPrice") : nil)
    }
    private(set) var trialAvailable = false
    /// Dygn kvar av provperioden; visas i listan och på sidan Lås upp appen.
    private(set) var daysLeft: Int
    var message: Message?

    private let store: TrialStore
    @ObservationIgnored private var unlock: Product?
    @ObservationIgnored private var trial: Product?
    @ObservationIgnored private var updates: Task<Void, Never>?

    init(store: TrialStore) {
        self.store = store
        purchased = store.purchased
        daysLeft = store.daysLeft()
        updates = Task { [weak self] in
            for await result in Transaction.updates {
                await self?.handle(result, fromPurchase: false)
            }
        }
    }

    /// Läs pris och tidigare köp. Anropas när appen kommer fram.
    func refresh() async {
        if let products = try? await Product.products(for: [Shop.unlockID, Shop.trialID]) {
            unlock = products.first { $0.id == Shop.unlockID }
            trial = products.first { $0.id == Shop.trialID }
            price = unlock?.displayPrice
            trialAvailable = trial != nil
        }
        var owned = false
        for await result in Transaction.currentEntitlements {
            guard case .verified(let t) = result, t.revocationDate == nil else { continue }
            if t.productID == Shop.unlockID { owned = true }
            if Shop.isTrial(t.productID) { store.adoptStart(Int64(t.originalPurchaseDate.timeIntervalSince1970 * 1000)) }
        }
        daysLeft = store.daysLeft()
        // Inget giltigt köp hos App Store (t.ex. återbetalt): appen räknas som oköpt igen.
        setPurchased(owned)
    }

    func buy() async {
        guard let unlock else {
            message = .unavailable
            await refresh()
            return
        }
        do {
            switch try await unlock.purchase() {
            case .success(let result): await handle(result, fromPurchase: true)
            case .pending: message = .pending
            case .userCancelled: break
            @unknown default: break
            }
        } catch {
            message = .unavailable
        }
    }

    /// Startar provperioden hos App Store (produkten med priset 0). Avbryter användaren gäller ändå provperioden
    /// som räknas från första öppningen.
    func startTrial() async {
        guard let trial else { return }
        if case .success(let result)? = try? await trial.purchase() { await handle(result, fromPurchase: false) }
    }

    /// "Återställ köp" – krävs av Apple; hämtar köp gjorda med samma Apple-ID på andra enheter.
    func restore() async {
        try? await AppStore.sync()
        await refresh()
        if !purchased { message = .nothingToRestore }
    }

    private func handle(_ result: VerificationResult<Transaction>, fromPurchase: Bool) async {
        guard case .verified(let t) = result else { return }
        if t.productID == Shop.unlockID {
            if t.revocationDate == nil {
                if fromPurchase && !purchased { message = .thanks }
                setPurchased(true)
            } else {
                setPurchased(false)
            }
        } else if Shop.isTrial(t.productID) {
            store.adoptStart(Int64(t.originalPurchaseDate.timeIntervalSince1970 * 1000))
        }
        await t.finish()
    }

    private func setPurchased(_ v: Bool) {
        store.purchased = v
        purchased = v
    }
}


// MARK: - Skärmbildsläget för App Store-bilderna
// Byggflödet tar butiksbilderna med testbygget (Debug) och startar appen med -screenshots.
// I App Store-versionen (Release) finns läget inte alls: det är alltid av och läser inga inställningar.
#if DEBUG
let screenshotMode = ProcessInfo.processInfo.arguments.contains("-screenshots")
func screenshotSetting(_ key: String) -> String? { screenshotMode ? UserDefaults.standard.string(forKey: key) : nil }
#else
let screenshotMode = false
func screenshotSetting(_ key: String) -> String? { nil }
#endif
