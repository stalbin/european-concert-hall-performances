import SwiftUI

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
    private let screenshots = ProcessInfo.processInfo.arguments.contains("-screenshots")
    /// Skärmbilder för App Store-granskningen av köpen: `-shot locked` visar låssidan, `-shot welcome` välkomstrutan.
    private var shot: String? { screenshots ? UserDefaults.standard.string(forKey: "shot") : nil }

    var body: some View {
        ZStack {
            if phase == .locked || shot == "locked" {
                LockedView()
            } else {
                ContentView()
            }
        }
        .alert(L("welcome_title"), isPresented: $showWelcome) {
            if welcomeHasTrial {
                Button(L("start_trial")) {
                    Task {
                        await shop.startTrial()
                        phase = store.phase()
                    }
                }
            } else {
                Button(L("welcome_ok"), role: .cancel) {}
            }
        } message: {
            Text(L("welcome_text") + "\n\n" + (shop.shownPrice.map { L("welcome_price", $0) } ?? L("welcome_price_approx")))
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
        // Påminnelsen visas när appen öppnas, men inte igen om den visades för mindre än en halvtimme sedan.
        let now = store.now()
        if phase.nags && now - store.lastReminderMs > 30 * 60 * 1000 {
            store.lastReminderMs = now
            showReminder = true
        }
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
    }

    var body: some Scene {
        WindowGroup {
            RootView(store: store)
                .environment(model)
                .environment(shop)
        }
    }
}
