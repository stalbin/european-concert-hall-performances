import AppIntents
import CoreLocation
import SwiftUI
import WidgetKit

// Widget för hemskärmen: konserterna inom 50 km från där telefonen är (om appen fått tillgång till positionen via
// Nära mig), annars de närmaste konserterna i ett valt land.
// Datan är en liten fil per land som hämtaren skriver varje natt (data/widget/<land>.json bredvid datafilen) och en
// lista över husens positioner (data/widget/_houses.json), så widgeten behöver inte ladda hela spelschemat.
// Senast hämtade filer sparas, så widgeten visar något även utan nät. Positionen används bara i telefonen.

/// Radien för konserterna nära telefonen (samma som Nära mig i appen).
private let widgetNearKm: Double = 50

/// Länderna som har konserthus i appen (landskoder som i datafilen).
private let countryCodes = ["AD", "AT", "BA", "BE", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FO", "FR", "GB", "GR",
                            "HR", "HU", "IE", "IS", "IT", "LT", "LU", "LV", "MC", "MD", "MK", "MT", "NL", "NO", "PL", "PT",
                            "RO", "RS", "SE", "SI", "SK", "UA"]

private func W(_ key: String) -> String { Bundle.main.localizedString(forKey: key, value: nil, table: nil) }

private func countryName(_ code: String) -> String { Locale.current.localizedString(forRegionCode: code) ?? code }

/// Telefonens land om det finns i appen, annars Tyskland (flest hus).
private var defaultCountry: String {
    let r = Locale.current.region?.identifier ?? ""
    return countryCodes.contains(r) ? r : "DE"
}

struct CountryEntity: AppEntity {
    let id: String
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Country"
    static let defaultQuery = CountryQuery()
    var displayRepresentation: DisplayRepresentation { DisplayRepresentation(title: "\(countryName(id))") }
}

struct CountryQuery: EntityQuery {
    func entities(for identifiers: [String]) async throws -> [CountryEntity] {
        identifiers.filter(countryCodes.contains).map { CountryEntity(id: $0) }
    }

    func suggestedEntities() async throws -> [CountryEntity] {
        countryCodes.sorted { countryName($0) < countryName($1) }.map { CountryEntity(id: $0) }
    }

    func defaultResult() async -> CountryEntity? { CountryEntity(id: defaultCountry) }
}

struct SelectCountry: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Country"
    static let description = IntentDescription("The next concerts in a country you choose.")

    @Parameter(title: "Country")
    var country: CountryEntity?

    /// Visa konserterna nära där telefonen är, när positionen finns; annars landet ovan.
    @Parameter(title: "Near me", default: true)
    var nearMe: Bool
}

/// Telefonens position för widgeten. Kräver att appen har fått tillgång till positionen (Nära mig); frågar aldrig själv.
@MainActor
final class WidgetLocator: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var waiting: CheckedContinuation<CLLocation?, Never>?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyKilometer
    }

    /// Skapar en hämtare på huvudtråden (där platstjänstens svar kommer) och väntar på positionen.
    static func current() async -> CLLocation? {
        await WidgetLocator().locate()
    }

    func locate() async -> CLLocation? {
        guard manager.isAuthorizedForWidgetUpdates else { return nil }
        if let l = manager.location, -l.timestamp.timeIntervalSinceNow < 30 * 60 { return l }
        let fresh: CLLocation? = await withCheckedContinuation { c in
            waiting = c
            manager.requestLocation()
            Task { @MainActor in
                try? await Task.sleep(nanoseconds: 10_000_000_000)
                self.finish(nil)
            }
        }
        return fresh ?? manager.location
    }

    private func finish(_ l: CLLocation?) {
        waiting?.resume(returning: l)
        waiting = nil
    }

    nonisolated func locationManager(_ m: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        let l = locations.last
        Task { @MainActor in self.finish(l) }
    }

    nonisolated func locationManager(_ m: CLLocationManager, didFailWithError error: Error) {
        Task { @MainActor in self.finish(nil) }
    }
}

private struct HousePlace: Codable {
    let c: String
    let lat: Double
    let lon: Double
}

private struct HousesFile: Codable {
    let houses: [HousePlace]
}

struct WidgetPerformance: Codable, Hashable {
    let id: String
    let title: String
    let date: String
    let time: String?
    let house: String?
    let city: String?
    let tz: String?
    let lat: Double?
    let lon: Double?

    func km(from l: CLLocation) -> Double? {
        guard let lat, let lon else { return nil }
        return CLLocation(latitude: lat, longitude: lon).distance(from: l) / 1000
    }

    /// Starten i husets tidszon; utan klockslag: midnatt.
    var start: Date? {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone(identifier: tz ?? "") ?? .current
        let t = time ?? ""
        f.dateFormat = t.isEmpty ? "yyyy-MM-dd" : "yyyy-MM-dd HH:mm"
        return f.date(from: t.isEmpty ? date : date + " " + t)
    }
}

private struct WidgetFile: Codable {
    let generated: String
    let events: [WidgetPerformance]
}

struct PerformanceEntry: TimelineEntry {
    let date: Date
    let country: String
    /// true = konserterna nära telefonen, false = konserterna i landet
    let near: Bool
    let items: [WidgetPerformance]
}

struct Provider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> PerformanceEntry {
        PerformanceEntry(date: Date(), country: defaultCountry, near: false, items: Self.sample)
    }

    func snapshot(for configuration: SelectCountry, in context: Context) async -> PerformanceEntry {
        let c = configuration.country?.id ?? defaultCountry
        if context.isPreview {
            return PerformanceEntry(date: Date(), country: c, near: false, items: upcoming(cached(c) ?? Self.sample))
        }
        let (near, list) = await choose(configuration)
        return PerformanceEntry(date: Date(), country: c, near: near, items: upcoming(list))
    }

    func timeline(for configuration: SelectCountry, in context: Context) async -> Timeline<PerformanceEntry> {
        let c = configuration.country?.id ?? defaultCountry
        let (near, list) = await choose(configuration)
        let now = Date()
        // Ett läge nu och ett när var och en av de närmaste föreställningarna har börjat, så att den försvinner
        var entries = [PerformanceEntry(date: now, country: c, near: near, items: upcoming(list, at: now))]
        for p in upcoming(list, at: now).prefix(4) {
            if let s = p.start, s > now {
                let t = s.addingTimeInterval(60)
                entries.append(PerformanceEntry(date: t, country: c, near: near, items: upcoming(list, at: t)))
            }
        }
        // Nära mig: titta efter oftare, så att widgeten följer med när man reser
        return Timeline(entries: entries, policy: .after(now.addingTimeInterval((near || configuration.nearMe ? 1 : 4) * 3600)))
    }

    /// Konserterna nära telefonen om det går och det finns några, annars konserterna i det valda landet.
    private func choose(_ configuration: SelectCountry) async -> (Bool, [WidgetPerformance]) {
        if configuration.nearMe, let here = await WidgetLocator.current() {
            let list = await loadNear(here)
            if !upcoming(list).isEmpty { return (true, list) }
        }
        return (false, await load(configuration.country?.id ?? defaultCountry))
    }

    /// Konserterna inom widgetNearKm: husen i närheten ger vilka länders filer som behövs (även över gränsen).
    private func loadNear(_ here: CLLocation) async -> [WidgetPerformance] {
        let places = await loadHouses()
        let countries = Set(places.filter {
            CLLocation(latitude: $0.lat, longitude: $0.lon).distance(from: here) <= widgetNearKm * 1000
        }.map(\.c))
        var all: [WidgetPerformance] = []
        for c in countries.sorted() { all += await load(c) }
        return all.filter { ($0.km(from: here) ?? .infinity) <= widgetNearKm }
            .sorted { ($0.start ?? .distantFuture) < ($1.start ?? .distantFuture) }
    }

    private func loadHouses() async -> [HousePlace] {
        let key = "widget._houses"
        if let url = url("_houses"),
           case let (data, resp)? = try? await URLSession.shared.data(for: URLRequest(url: url, timeoutInterval: 15)),
           (resp as? HTTPURLResponse)?.statusCode == 200,
           let file = try? JSONDecoder().decode(HousesFile.self, from: data) {
            UserDefaults.standard.set(data, forKey: key)
            return file.houses
        }
        guard let d = UserDefaults.standard.data(forKey: key) else { return [] }
        return (try? JSONDecoder().decode(HousesFile.self, from: d))?.houses ?? []
    }

    /// Filen ligger bredvid appens datafil: .../data/forestallningar.json → .../data/widget/DE.json
    private func url(_ country: String) -> URL? {
        let base = (Bundle.main.object(forInfoDictionaryKey: "DataURL") as? String) ?? ""
        return URL(string: base.replacingOccurrences(of: "forestallningar.json", with: "widget/\(country).json"))
    }

    private func load(_ country: String) async -> [WidgetPerformance] {
        if let url = url(country),
           case let (data, resp)? = try? await URLSession.shared.data(for: URLRequest(url: url, timeoutInterval: 15)),
           (resp as? HTTPURLResponse)?.statusCode == 200,
           let file = try? JSONDecoder().decode(WidgetFile.self, from: data) {
            UserDefaults.standard.set(data, forKey: "widget." + country)
            return file.events
        }
        return cached(country) ?? []
    }

    private func cached(_ country: String) -> [WidgetPerformance]? {
        guard let d = UserDefaults.standard.data(forKey: "widget." + country) else { return nil }
        return (try? JSONDecoder().decode(WidgetFile.self, from: d))?.events
    }

    private func upcoming(_ list: [WidgetPerformance], at now: Date = Date()) -> [WidgetPerformance] {
        list.filter { p in
            guard let s = p.start else { return false }
            return (p.time ?? "").isEmpty ? Calendar.current.isDate(s, inSameDayAs: now) || s > now : s > now
        }
    }

    static let sample = [
        WidgetPerformance(id: "1", title: "La traviata", date: day(0), time: "19:30", house: "Wiener Staatsoper",
                          city: "Wien", tz: "Europe/Vienna", lat: nil, lon: nil),
        WidgetPerformance(id: "2", title: "Der Rosenkavalier", date: day(1), time: "18:00", house: "Bayerische Staatsoper",
                          city: "München", tz: "Europe/Berlin", lat: nil, lon: nil),
        WidgetPerformance(id: "3", title: "Swan Lake", date: day(2), time: "19:00", house: "Semperoper", city: "Dresden",
                          tz: "Europe/Berlin", lat: nil, lon: nil),
    ]

    private static func day(_ n: Int) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: Date().addingTimeInterval(Double(n) * 86400))
    }
}

/// "Idag", "Imorgon", "lör 20 dec" (på telefonens språk)
private func dayText(_ p: WidgetPerformance) -> String {
    guard let s = p.start else { return p.date }
    let cal = Calendar.current
    if cal.isDateInToday(s) { return W("today") }
    if cal.isDateInTomorrow(s) { return W("tomorrow") }
    return s.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
}

struct OperaWidgetView: View {
    let entry: PerformanceEntry
    @Environment(\.widgetFamily) private var family

    var body: some View {
        let rows = entry.items.prefix(family == .systemSmall ? 1 : family == .systemMedium ? 3 : 7)
        VStack(alignment: .leading, spacing: family == .systemSmall ? 4 : 6) {
            HStack(spacing: 4) {
                Image(systemName: entry.near ? "location.fill" : "music.note")
                Text(entry.near ? W("widget_near") : countryName(entry.country)).lineLimit(1)
            }
            .font(.caption.weight(.semibold))
            .foregroundStyle(.white.opacity(0.9))

            if rows.isEmpty {
                Spacer()
                Text(W("widget_none")).font(.footnote).foregroundStyle(.white.opacity(0.8))
                Spacer()
            } else if family == .systemSmall, let p = rows.first {
                Text(dayText(p) + ((p.time ?? "").isEmpty ? "" : " " + (p.time ?? "")))
                    .font(.caption.weight(.medium)).foregroundStyle(.white.opacity(0.85))
                Text(p.title).font(.subheadline.weight(.semibold)).foregroundStyle(.white).lineLimit(3)
                Spacer(minLength: 0)
                Text(p.house ?? p.city ?? "").font(.caption2).foregroundStyle(.white.opacity(0.75)).lineLimit(2)
            } else {
                ForEach(Array(rows), id: \.id) { p in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        VStack(alignment: .leading, spacing: 0) {
                            Text(dayText(p)).font(.caption2.weight(.semibold))
                            Text(p.time ?? "").font(.caption2)
                        }
                        .foregroundStyle(.white.opacity(0.9))
                        .frame(width: 66, alignment: .leading)
                        VStack(alignment: .leading, spacing: 0) {
                            Text(p.title).font(.caption.weight(.semibold)).foregroundStyle(.white).lineLimit(1)
                            Text([p.house, p.city].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: ", "))
                                .font(.caption2).foregroundStyle(.white.opacity(0.75)).lineLimit(1)
                        }
                    }
                }
                Spacer(minLength: 0)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .containerBackground(Color.appBar, for: .widget)
    }
}

struct OperaWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "NextPerformances", intent: SelectCountry.self, provider: Provider()) { entry in
            OperaWidgetView(entry: entry)
        }
        .configurationDisplayName(W("widget_next"))
        .description(W("widget_description"))
        .supportedFamilies([.systemSmall, .systemMedium, .systemLarge])
    }
}

@main
struct OperaWidgets: WidgetBundle {
    var body: some Widget { OperaWidget() }
}
