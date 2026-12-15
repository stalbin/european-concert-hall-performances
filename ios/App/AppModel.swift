import CoreLocation
import Foundation
import Observation

enum LoadError { case noData, offline }

/// Filtren som listan räknas fram ur (tom mängd = alla).
struct FilterInput: Sendable {
    var houses: Set<String>
    var genres: Set<String>
    var query: String
    var city: String
    /// Valt "från"-datum, eller nil för "från idag" (räknas då i varje hus egen tidszon).
    var start: Day?
    /// "Nära mig": bara föreställningar i hus inom nearKm från positionen (ersätter ortfiltret medan det är på)
    var near: NearPoint?
}

struct NearPoint: Sendable, Equatable {
    let lat: Double
    let lon: Double
    var location: CLLocation { CLLocation(latitude: lat, longitude: lon) }
}

struct DayGroup: Identifiable, Sendable {
    let day: Day
    let items: [Performance]
    var id: Int { day.key }
}

/// Förberedda söksträngar för varje föreställning. Byggs en gång per datafil i bakgrunden.
final class SearchIndex: @unchecked Sendable {
    private var city: [String: String] = [:]
    private var houseCity: [String: String] = [:]
    private var onTour = Set<String>()
    private var text: [String: String] = [:]
    let knownCities: [String]

    init(_ s: Schedule) {
        for h in s.houses { houseCity[h.id] = h.city.folded }
        for p in s.performances {
            city[p.id] = ([p.city, p.venue] + Array(p.venues.values)).map { $0.folded }.joined(separator: "\u{0}")
            if p.venue.folded.contains("turne") { onTour.insert(p.id) }
            let h = s.houseById[p.houseId]
            var parts = [p.title, toLatin(p.title), toLatin(p.title, lang: "en"), p.venue, p.city] + Array(p.titles.values)
            if let h { parts += [h.name, toLatin(h.name)] + Array(h.names.values) }
            text[p.id] = parts.map { $0.lowercased() }.joined(separator: "\u{0}")
        }
        knownCities = Array(Set((s.performances.map(\.city) + s.houses.map(\.city)).filter { !$0.isEmpty })).sorted()
    }

    func filter(_ s: Schedule, _ f: FilterInput) -> [DayGroup] {
        var houseToday: [String: Day] = [:]
        for h in s.houses { houseToday[h.id] = h.today() }
        let fallbackToday = Day.today()
        let q = f.query.trimmingCharacters(in: .whitespaces).lowercased()
        let c = f.city.trimmingCharacters(in: .whitespaces)
        let wanted = c.isEmpty || f.near != nil ? [] : Cities.shared.searchNames(c)
        var nearHouses: Set<String>?
        if let n = f.near?.location {
            nearHouses = Set(s.houses.filter { ($0.km(from: n) ?? .infinity) <= nearKm }.map(\.id))
        }

        func hitCity(_ p: Performance) -> Bool {
            let t = city[p.id] ?? ""
            if wanted.contains(where: { t.contains($0) }) { return true }
            // Saknar föreställningen egen ort gäller husets ort – utom för turnéer
            let hc = houseCity[p.houseId] ?? ""
            return p.city.isEmpty && !onTour.contains(p.id) && wanted.contains { hc.contains($0) }
        }

        var groups: [DayGroup] = []
        var current: [Performance] = []
        var currentDay: Day?
        for p in s.performances {
            let from = f.start ?? houseToday[p.houseId] ?? fallbackToday
            guard p.date >= from,
                  f.houses.isEmpty || f.houses.contains(p.houseId),
                  f.genres.isEmpty || f.genres.contains(p.genre),
                  c.isEmpty || f.near != nil || hitCity(p),
                  nearHouses.map({ set in set.contains(p.houseId) && (s.houseById[p.houseId].map(p.atHouse) ?? false) }) ?? true,
                  q.isEmpty || (text[p.id] ?? "").contains(q) else { continue }
            if p.date != currentDay {
                if let d = currentDay, !current.isEmpty { groups.append(DayGroup(day: d, items: current)) }
                currentDay = p.date
                current = []
            }
            current.append(p)
        }
        if let d = currentDay, !current.isEmpty { groups.append(DayGroup(day: d, items: current)) }
        // Datafilen är sorterad på datum, men slå ihop dagar som ändå kommer två gånger
        if Set(groups.map(\.id)).count != groups.count {
            var merged: [Day: [Performance]] = [:]
            for g in groups { merged[g.day, default: []] += g.items }
            groups = merged.keys.sorted().map { DayGroup(day: $0, items: merged[$0]!) }
        }
        return groups
    }
}

@MainActor
@Observable
final class AppModel {
    private(set) var schedule: Schedule?
    /// Korta beskrivningar till "Läs mer": föreställningens länk -> text.
    private(set) var texts: [String: String] = [:]
    private(set) var loading = true
    private(set) var refreshing = false
    var error: LoadError?
    private(set) var selectedHouses: Set<String>
    private(set) var selectedGenres: Set<String>
    private(set) var query = ""
    private(set) var city: String
    private(set) var fromDate: Day?
    /// "Nära mig" (positionen sparas inte)
    private(set) var near: CLLocation?
    /// Användaren har tryckt på Nära mig och väntar på positionen
    var nearRequested = false
    private(set) var groups: [DayGroup] = []
    private(set) var visibleCount = 0
    private(set) var filtering = false
    /// Vilken valruta ändringen kom från: "query", "city", "date", "houses", "genre:<genre>" eller "all".
    private(set) var filteringFrom: String?
    private(set) var knownCities: [String] = []
    /// Räknas upp när listan räknats om efter ett ändrat filter; listan rullar då till början.
    private(set) var resultVersion = 0

    private let repo = Repository()
    private let defaults = UserDefaults.standard
    @ObservationIgnored private var index: SearchIndex?
    @ObservationIgnored private var indexGenerated: String?
    @ObservationIgnored private var job: Task<Void, Never>?

    var filterCount: Int { selectedHouses.count + selectedGenres.count }
    var hasFilters: Bool {
        filterCount > 0 || !query.trimmingCharacters(in: .whitespaces).isEmpty || !city.isEmpty || fromDate != nil
            || near != nil
    }

    /// Alla föreställningar som filtren visar, i datumordning (för kartan).
    var visible: [Performance] { groups.flatMap(\.items) }

    /// Avstånd från positionen till föreställningens hus, när Nära mig är på (eller en position anges).
    func distance(_ p: Performance, from l: CLLocation? = nil) -> Double? {
        guard let l = l ?? near, let h = schedule?.houseById[p.houseId], p.atHouse(h) else { return nil }
        return h.km(from: l)
    }

    init() {
        selectedHouses = Set(defaults.stringArray(forKey: "filter.houses") ?? [])
        selectedGenres = Set(defaults.stringArray(forKey: "filter.genres") ?? [])
        city = defaults.string(forKey: "filter.city") ?? ""
        Task { await start() }
    }

    private func start() async {
        let cached = await repo.cached()
        schedule = cached
        texts = await repo.cachedTexts()
        loading = cached == nil
        recompute()
        await refresh(showSpinner: false)
    }

    func refresh(showSpinner: Bool = true) async {
        if showSpinner { refreshing = true }
        do {
            let fresh = try await repo.refresh()
            schedule = fresh
            Task { if let t = try? await repo.refreshTexts() { texts = t } }
            error = nil
            recompute()
        } catch {
            self.error = schedule == nil ? .noData : .offline
        }
        loading = false
        refreshing = false
    }

    private var input: FilterInput {
        let today = Day.today()
        return FilterInput(houses: selectedHouses, genres: selectedGenres, query: query, city: city,
                           start: fromDate.flatMap { $0 > today ? $0 : nil },
                           near: near.map { NearPoint(lat: $0.coordinate.latitude, lon: $0.coordinate.longitude) })
    }

    /// Räknar om listan i bakgrunden. Medan man skriver väntar den en kort stund mellan bokstäverna.
    private func recompute(from: String? = nil, typing: Bool = false) {
        job?.cancel()
        filtering = true
        filteringFrom = from
        job = Task { [weak self] in
            if typing { try? await Task.sleep(nanoseconds: 250_000_000) }
            guard let self, !Task.isCancelled else { return }
            guard let s = self.schedule else {
                self.groups = []
                self.visibleCount = 0
                self.filtering = false
                self.filteringFrom = nil
                return
            }
            let reuse = self.indexGenerated == s.generated && self.index != nil ? self.index : nil
            let input = self.input
            let (idx, result) = await Task.detached(priority: .userInitiated) {
                let idx = reuse ?? SearchIndex(s)
                return (idx, idx.filter(s, input))
            }.value
            guard !Task.isCancelled else { return }
            self.index = idx
            self.indexGenerated = s.generated
            self.groups = result
            self.visibleCount = result.reduce(0) { $0 + $1.items.count }
            self.knownCities = idx.knownCities
            self.filtering = false
            if self.filteringFrom != nil { self.resultVersion += 1 }
            self.filteringFrom = nil
        }
    }

    func toggleHouse(_ id: String) {
        if selectedHouses.contains(id) { selectedHouses.remove(id) } else { selectedHouses.insert(id) }
        defaults.set(Array(selectedHouses), forKey: "filter.houses")
        recompute(from: "houses")
    }

    /// Välj eller avmarkera alla hus i ett land på en gång.
    func setHouses(_ ids: [String], on: Bool) {
        if on { selectedHouses.formUnion(ids) } else { selectedHouses.subtract(ids) }
        defaults.set(Array(selectedHouses), forKey: "filter.houses")
        recompute(from: "houses")
    }

    func toggleGenre(_ g: String) {
        if selectedGenres.contains(g) { selectedGenres.remove(g) } else { selectedGenres.insert(g) }
        defaults.set(Array(selectedGenres), forKey: "filter.genres")
        recompute(from: "genre:\(g)")
    }

    func clearFilters() {
        selectedHouses = []
        selectedGenres = []
        city = ""
        fromDate = nil
        query = ""
        near = nil
        nearRequested = false
        defaults.removeObject(forKey: "filter.houses")
        defaults.removeObject(forKey: "filter.genres")
        defaults.removeObject(forKey: "filter.city")
        recompute(from: "all")
    }

    func setQuery(_ q: String) {
        guard q != query else { return }
        query = q
        recompute(from: "query", typing: true)
    }

    func setCity(_ c: String) {
        guard c != city else { return }
        city = c
        defaults.set(c, forKey: "filter.city")
        recompute(from: "city", typing: true)
    }

    /// Nära mig av (nil) eller på med en position.
    func setNear(_ l: CLLocation?) {
        near = l
        recompute(from: "near")
    }

    /// nil eller dagens datum = från idag.
    func setFromDate(_ d: Day?) {
        let today = Day.today()
        fromDate = d.flatMap { $0 > today ? $0 : nil }
        recompute(from: "date")
    }
}
