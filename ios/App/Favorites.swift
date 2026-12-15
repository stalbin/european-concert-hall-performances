import Foundation
import Observation
import UserNotifications

/// När påminnelsen om en sparad föreställning kommer.
enum ReminderChoice: String, CaseIterable, Identifiable {
    case off, eveningBefore, twoHours, both
    var id: String { rawValue }

    var label: String {
        switch self {
        case .off: L("reminder_off")
        case .eveningBefore: L("reminder_evening")
        case .twoHours: L("reminder_two_hours")
        case .both: L("reminder_both")
        }
    }
}

/// En sparad föreställning med det som behövs även om huset senare försvinner ur datafilen.
struct SavedPerformance: Codable, Identifiable, Hashable {
    var performance: Performance
    var houseName: String
    var tz: String
    var id: String { performance.id }

    var zone: TimeZone { TimeZone(identifier: tz) ?? .current }
    /// Starten i husets tidszon; utan klockslag: midnatt.
    var start: Date? {
        performance.date.date(at: performance.time.isEmpty ? "00:00" : performance.time, in: zone)
    }
    /// Datumet i husets tidszon har inte passerat.
    var isUpcoming: Bool { performance.date >= Day.today(in: zone) }
}

/// Sparade föreställningar ("stjärnmärkta"), med påminnelser som notiser i telefonen.
/// Allt sparas bara i telefonen: föreställningarna i Application Support/sparade.json, valet av påminnelse i UserDefaults.
/// Påminnelserna läggs som lokala notiser (inga servrar, ingen push).
@MainActor
@Observable
final class Favorites {
    private(set) var items: [SavedPerformance] = []
    private(set) var notificationsDenied = false
    var reminder: ReminderChoice {
        didSet {
            UserDefaults.standard.set(reminder.rawValue, forKey: "reminder")
            Task { await reschedule(ask: true) }
        }
    }

    @ObservationIgnored private let center = UNUserNotificationCenter.current()
    @ObservationIgnored private let fileURL: URL = FileManager.default
        .urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("sparade.json")
    /// iOS tillåter högst 64 väntande notiser per app
    private static let maxScheduled = 60

    init() {
        reminder = ReminderChoice(rawValue: UserDefaults.standard.string(forKey: "reminder") ?? "") ?? .eveningBefore
        if let d = try? Data(contentsOf: fileURL), let list = try? JSONDecoder().decode([SavedPerformance].self, from: d) {
            items = list
        }
    }

    /// Skärmbilder till App Store: `-shotSaved 4` visar fyra kommande föreställningar som sparade (sparas inte).
    func screenshotFill(from s: Schedule) {
        guard screenshotMode, let n = Int(screenshotSetting("shotSaved") ?? ""), n > 0, items.isEmpty else { return }
        let pick = s.performances.filter { !$0.time.isEmpty && s.houseById[$0.houseId]?.lat != nil }
        items = stride(from: 0, to: min(pick.count, n * 60), by: 60).prefix(n).compactMap { i in
            let p = pick[i]
            guard let h = s.houseById[p.houseId] else { return nil }
            return SavedPerformance(performance: p, houseName: h.name(for: appLang), tz: h.tz)
        }
    }

    /// Kommande sparade föreställningar, närmast först.
    var upcoming: [SavedPerformance] {
        items.filter(\.isUpcoming).sorted { ($0.start ?? .distantFuture) < ($1.start ?? .distantFuture) }
    }

    var past: [SavedPerformance] {
        items.filter { !$0.isUpcoming }.sorted { ($0.start ?? .distantPast) > ($1.start ?? .distantPast) }
    }

    func contains(_ p: Performance) -> Bool { items.contains { $0.id == p.id } }

    func toggle(_ p: Performance, house: House?) {
        if contains(p) {
            items.removeAll { $0.id == p.id }
        } else {
            items.append(SavedPerformance(performance: p, houseName: house?.name(for: appLang) ?? "",
                                          tz: house?.tz ?? TimeZone.current.identifier))
        }
        save()
        Task { await reschedule(ask: true) }
    }

    func remove(_ id: String) {
        items.removeAll { $0.id == id }
        save()
        Task { await reschedule(ask: false) }
    }

    func removePast() {
        items.removeAll { !$0.isUpcoming }
        save()
    }

    /// Ny data från natten: sparade föreställningar får ändrade tider, status (t.ex. inställd) och platser.
    /// Föreställningar som försvunnit ur datafilen ligger kvar som de var.
    func update(from schedule: Schedule) {
        guard !items.isEmpty, !screenshotMode else { return }
        var byID: [String: Performance] = [:]
        for p in schedule.performances { byID[p.id] = p }
        let updated = items.map { s -> SavedPerformance in
            guard let p = byID[s.id] else { return s }
            var n = s
            n.performance = p
            if let h = schedule.houseById[p.houseId] { n.houseName = h.name(for: appLang); n.tz = h.tz }
            return n
        }
        if updated != items {
            items = updated
            save()
        }
        Task { await reschedule(ask: false) }
    }

    private func save() {
        guard !screenshotMode else { return }
        try? FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
        if let d = try? JSONEncoder().encode(items) { try? d.write(to: fileURL, options: .atomic) }
    }

    /// Lägger om alla påminnelser. Frågar om lov för notiser första gången något sparas (om `ask`).
    func reschedule(ask: Bool) async {
        guard !screenshotMode else { return }
        let ours = await center.pendingNotificationRequests().map(\.identifier).filter { $0.hasPrefix("fst.") }
        center.removePendingNotificationRequests(withIdentifiers: ours)
        let list = upcoming.filter { $0.performance.status != "installt" }
        guard reminder != .off, !list.isEmpty else { return }

        var status = await center.notificationSettings().authorizationStatus
        if status == .notDetermined && ask {
            _ = try? await center.requestAuthorization(options: [.alert, .sound])
            status = await center.notificationSettings().authorizationStatus
        }
        notificationsDenied = status == .denied
        guard status == .authorized || status == .provisional || status == .ephemeral else { return }

        var requests: [UNNotificationRequest] = []
        let now = Date()
        for s in list {
            guard let start = s.start else { continue }
            let p = s.performance
            let title = p.title(for: appLang)
            let place = [s.houseName, p.venue(for: appLang)].filter { !$0.isEmpty }.uniqued().joined(separator: " · ")
            let time = p.time.isEmpty ? "" : formatTime(p.time)
            if reminder == .eveningBefore || reminder == .both {
                // Kl. 18 kvällen före, i husets tidszon
                var cal = Calendar(identifier: .gregorian)
                cal.timeZone = s.zone
                if let eve = cal.date(byAdding: .day, value: -1, to: cal.startOfDay(for: start))
                    .flatMap({ cal.date(bySettingHour: 18, minute: 0, second: 0, of: $0) }), eve > now {
                    let when = time.isEmpty ? L("reminder_tomorrow") : L("reminder_tomorrow_at", time)
                    requests.append(request("fst.\(s.id).kvall", at: eve, title: title, body: "\(when) · \(place)"))
                }
            }
            if (reminder == .twoHours || reminder == .both) && !p.time.isEmpty {
                let soon = start.addingTimeInterval(-2 * 3600)
                if soon > now {
                    requests.append(request("fst.\(s.id).snart", at: soon, title: title,
                                            body: L("reminder_starts_at", time, place)))
                }
            }
        }
        for r in requests.sorted(by: { trigger($0) < trigger($1) }).prefix(Self.maxScheduled) {
            try? await center.add(r)
        }
    }

    private func request(_ id: String, at date: Date, title: String, body: String) -> UNNotificationRequest {
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = body
        content.sound = .default
        content.userInfo = ["tab": "saved"]
        // Tidpunkten som absolut tid (oberoende av telefonens tidszon)
        let secs = max(1, date.timeIntervalSinceNow)
        return UNNotificationRequest(identifier: id, content: content,
                                     trigger: UNTimeIntervalNotificationTrigger(timeInterval: secs, repeats: false))
    }

    private func trigger(_ r: UNNotificationRequest) -> Date {
        (r.trigger as? UNTimeIntervalNotificationTrigger)?.nextTriggerDate() ?? .distantFuture
    }
}

extension Array where Element: Hashable {
    /// Utan dubbletter, i ursprunglig ordning.
    func uniqued() -> [Element] {
        var seen = Set<Element>()
        return filter { seen.insert($0).inserted }
    }
}

/// Påminnelserna visas även när appen är öppen, och ett tryck på en påminnelse öppnar fliken Sparade.
final class NotificationDelegate: NSObject, UNUserNotificationCenterDelegate {
    static let shared = NotificationDelegate()

    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) {
        done([.banner, .sound])
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                withCompletionHandler done: @escaping () -> Void) {
        DispatchQueue.main.async { NotificationCenter.default.post(name: .openSavedTab, object: nil) }
        done()
    }
}
