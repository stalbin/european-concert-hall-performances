import SwiftUI
import UserNotifications

func buyLabel(_ price: String?) -> String { price.map { L("buy_button_price", $0) } ?? L("buy_button") }

/// Låssidan när provperioden och de två veckorna efter har gått ut.
struct LockedView: View {
    @Environment(Shop.self) private var shop

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                Spacer(minLength: 40)
                Text(L("app_name")).font(.headline).foregroundStyle(Color.appPrimary)
                Text(L("locked_title")).font(.title2.weight(.semibold)).multilineTextAlignment(.center)
                Text(L("locked_text")).multilineTextAlignment(.center)
                Button { Task { await shop.buy() } } label: {
                    Text(buyLabel(shop.shownPrice)).frame(maxWidth: .infinity).padding(.vertical, 6)
                }
                .buttonStyle(.borderedProminent)
                .padding(.top, 12)
                Button(L("check_purchase")) { Task { await shop.restore() } }
            }
            .padding(.horizontal, 32)
        }
        .background(Color.appBackground.ignoresSafeArea())
    }
}

/// Lås upp appen: provperiodens status, vad som händer när den slutar, priset, köp och återställ köp.
/// Nås hela tiden (raden överst i listan och Om appen), inte bara när provperioden är slut, så att köpet syns.
struct UnlockSheet: View {
    @Environment(Shop.self) private var shop
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if shop.purchased {
                        Text(L("purchase_thanks"))
                    } else {
                        Text(shop.daysLeft > 0 ? P("n_trial_days_left", shop.daysLeft) : L("locked_title"))
                            .font(.headline)
                        Text(L("trial_lock_note"))
                        Text(L("buy_text"))
                        Text(shop.shownPrice.map { L("welcome_price", $0) } ?? L("welcome_price_approx"))
                            .foregroundStyle(Color.appDim)
                        Button { Task { await shop.buy() } } label: {
                            Text(buyLabel(shop.shownPrice)).frame(maxWidth: .infinity).padding(.vertical, 6)
                        }
                        .buttonStyle(.borderedProminent)
                        .padding(.top, 6)
                        Button(L("restore_purchase")) { Task { await shop.restore() } }
                            .frame(maxWidth: .infinity)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .navigationTitle(L("unlock_title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(L("close")) { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
        .onChange(of: shop.purchased) { if shop.purchased { dismiss() } }
    }
}

/// Raden överst i listan under provperioden: dygn kvar och en knapp till Lås upp appen.
struct TrialBanner: View {
    @Environment(Shop.self) private var shop
    @State private var showUnlock = false

    var body: some View {
        if !shop.purchased {
            Button { showUnlock = true } label: {
                HStack(spacing: 8) {
                    Image(systemName: "clock")
                    Text(P("n_trial_days_left", max(1, shop.daysLeft))).lineLimit(2)
                    Spacer(minLength: 4)
                    Text(L("unlock_title")).fontWeight(.semibold)
                    Image(systemName: "chevron.right").font(.caption)
                }
                .font(.footnote)
                .foregroundStyle(Color.appPrimary)
                .padding(.horizontal, 16).padding(.vertical, 8)
                .frame(maxWidth: .infinity)
                .background(Color.appPrimary.opacity(0.08))
            }
            .buttonStyle(.plain)
            .sheet(isPresented: $showUnlock) { UnlockSheet() }
            // Skärmbild till granskningen: `-shot unlock` öppnar sidan Lås upp appen
            .task { if screenshotSetting("shot") == "unlock" { showUnlock = true } }
        }
    }
}

/// Appens rot: provperioden, välkomstrutan, påminnelser och meddelanden om köp och nät.
struct RootView: View {
    @Environment(\.scenePhase) private var scenePhase
    @Environment(AppModel.self) private var model
    @Environment(Shop.self) private var shop
    let store: TrialStore

    @State private var phase: TrialPolicy.Phase = .quiet
    @State private var showWelcome = false
    /// Om välkomstrutan erbjuder gratis provperiod; bestäms när rutan öppnas så att knappen inte byts medan den visas.
    @State private var welcomeHasTrial = false
    @State private var showReminder = false
    @State private var banner: String?
    /// becameActive() körs en i taget (scenePhase kan växla flera gånger medan App Store svarar).
    @State private var checking = false

    /// Byggflödet tar skärmbilder med -screenshots; då visas inga rutor om provperioden.
    private let screenshots = screenshotMode
    /// Skärmbilder för App Store-granskningen av köpen: `-shot locked` visar låssidan, `-shot welcome` välkomstrutan.
    private var shot: String? { screenshots ? screenshotSetting("shot") : nil }

    var body: some View {
        ZStack {
            if phase == .locked || shot == "locked" {
                LockedView()
            } else {
                MainTabs()
            }
        }
        .alert(L("welcome_title"), isPresented: $showWelcome) {
            if welcomeHasTrial {
                Button(L("start_trial")) {
                    Task {
                        await shop.startTrial()
                        phase = store.phase()
                        requestGuide()
                    }
                }
            } else {
                Button(L("welcome_ok"), role: .cancel) { requestGuide() }
            }
        } message: {
            Text(welcomeMessage)
        }
        .background {
            Color.clear.alert(L("trial_title"), isPresented: $showReminder) {
                Button(buyLabel(shop.shownPrice)) { Task { await shop.buy() } }
                Button(L("later"), role: .cancel) {}
            } message: {
                Text(reminderText + "\n\n" + L("buy_text"))
            }
        }
        .overlay(alignment: .bottom) {
            if let banner {
                Text(banner)
                    .font(.subheadline)
                    .foregroundStyle(Color(uiColor: .systemBackground))
                    .padding(.horizontal, 16).padding(.vertical, 12)
                    .background(RoundedRectangle(cornerRadius: 12).fill(Color(uiColor: .label).opacity(0.9)))
                    .padding(16)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                    .task(id: banner) {
                        try? await Task.sleep(nanoseconds: 4_000_000_000)
                        withAnimation { self.banner = nil }
                    }
            }
        }
        .onChange(of: scenePhase, initial: true) { _, p in
            if p == .active { Task { await becameActive() } }
        }
        .onChange(of: shop.purchased) { phase = store.phase() }
        .onChange(of: shop.message) {
            guard let m = shop.message else { return }
            let key: String
            switch m {
            case .thanks: key = "purchase_thanks"
            case .pending: key = "purchase_pending"
            case .unavailable: key = "billing_unavailable"
            case .nothingToRestore: key = "restore_none"
            }
            withAnimation { banner = L(key) }
            shop.message = nil
        }
        .onChange(of: model.error) {
            if model.error == .offline && model.schedule != nil {
                withAnimation { banner = L("error_offline") }
                model.error = nil
            }
        }
    }

    /// Välkomstrutans text: provperioden, vad som låses och priset.
    private var welcomeMessage: String {
        let price: String
        if let p = shop.shownPrice {
            price = L("welcome_price", p)
        } else {
            price = L("welcome_price_approx")
        }
        let parts: [String] = [L("welcome_text"), " ", L("trial_lock_note"), "\n\n", price]
        return parts.joined()
    }

    private var reminderText: String {
        switch phase {
        case .reminder(let n): return P("n_trial_days_left", n)
        case .grace(let n): return P("n_days_until_lock", n)
        default: return ""
        }
    }

    /// Fasen räknas om varje gång appen kommer fram (dagarna går även när appen ligger i bakgrunden).
    private func becameActive() async {
        guard !checking else { return }
        checking = true
        defer { checking = false }
        phase = store.phase()
        await shop.refresh()
        phase = store.phase()
        // En ruta som redan visas öppnas inte igen (då skulle den ritas om och inte svara på trycket).
        guard !showWelcome && !showReminder else { return }
        if screenshots {
            if shot == "welcome" { welcomeHasTrial = true; showWelcome = true }
            return
        }
        if !store.welcomeShown && phase != .unlocked {
            // Räknas som visad redan nu, så att den bara kommer en gång även om appen avslutas medan den visas.
            store.welcomeShown = true
            welcomeHasTrial = shop.trialAvailable
            showWelcome = true
            return
        }
        // Bruksanvisningen en gång för den som redan har sett välkomstrutan (före versionen med bruksanvisning)
        if !UserDefaults.standard.bool(forKey: guideShownKey) && phase != .locked {
            requestGuide()
            return
        }
        // Påminnelsen visas när appen öppnas, men inte igen om den visades för mindre än en halvtimme sedan.
        let now = store.now()
        if phase.nags && now - store.lastReminderMs > 30 * 60 * 1000 {
            store.lastReminderMs = now
            showReminder = true
        }
    }
}

// MARK: - Bruksanvisningen

/// Sparas när (i)-rutan med bruksanvisningen har visats.
let guideShownKey = "guide.shown"

extension Notification.Name {
    /// Öppnar (i)-rutan med bruksanvisningen (ContentView lyssnar).
    static let showGuide = Notification.Name("showGuide")
}

/// Öppnar bruksanvisningen strax efter att välkomstrutan har stängts (en ruta i taget).
func requestGuide() {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
        NotificationCenter.default.post(name: .showGuide, object: nil)
    }
}

@main
struct ConcertApp: App {
    private let store: TrialStore
    @State private var model: AppModel
    @State private var shop: Shop

    init() {
        let store = TrialStore()
        self.store = store
        _model = State(initialValue: AppModel())
        _shop = State(initialValue: Shop(store: store))
        UNUserNotificationCenter.current().delegate = NotificationDelegate.shared
    }

    var body: some Scene {
        WindowGroup {
            RootView(store: store)
                .environment(model)
                .environment(shop)
        }
    }
}
