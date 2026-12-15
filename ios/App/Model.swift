import Foundation

struct House: Identifiable, Hashable, Sendable {
    let id: String
    let name: String
    let city: String
    let country: String
    let web: String
    let season: String
    let count: Int
    let status: String
    /// Husets namn på andra språk/skriftsystem, t.ex. ["en": "Mikhailovsky Theatre"].
    let names: [String: String]
    /// Husets tidszon, t.ex. "Europe/Vienna". Datum och klockslag i datafilen gäller husets lokala tid.
    let tz: String
    /// Husets position (OpenStreetMap) för kartan och "Nära mig"; approx = ortens position, inte husets.
    var lat: Double? = nil
    var lon: Double? = nil
    var approx = false

    /// Husets tidszon; okänd tidszon ger telefonens.
    var zone: TimeZone { TimeZone(identifier: tz) ?? .current }

    /// Dagens datum där huset ligger – det som "från idag" utgår från för husets föreställningar.
    func today() -> Day { Day.today(in: zone) }

    /// Namnet på appens språk; kyrilliska och grekiska namn visas med latinska bokstäver på övriga språk.
    func name(for lang: String) -> String { pickLang(names, lang) ?? latinIfNeeded(name, lang) }

    /// "Mikhailovsky Theatre, Sankt Petersburg" – orten läggs till om den inte redan står i namnet.
    func nameWithCity(_ lang: String, cityLabel: String) -> String {
        let n = name(for: lang)
        if cityLabel.trimmingCharacters(in: .whitespaces).isEmpty { return n }
        let f = n.folded
        return (f.contains(cityLabel.folded) || f.contains(city.folded)) ? n : "\(n), \(cityLabel)"
    }
}

struct Performance: Identifiable, Hashable, Sendable, Codable {
    let id: String
    let houseId: String
    let title: String
    let date: Day
    let time: String
    let genre: String
    let venue: String
    let city: String
    let url: String
    let ticketUrl: String
    let status: String
    let note: String
    let titles: [String: String]
    let urls: [String: String]
    let venues: [String: String]

    func title(for lang: String) -> String { latinIfNeeded(pickLang(titles, lang) ?? title, lang) }
    func venue(for lang: String) -> String { latinIfNeeded(pickLang(venues, lang) ?? venue, lang) }
    func url(for lang: String) -> String { pickLang(urls, lang) ?? url }
}

/// Väljer bästa språkversion: appens språk, närliggande språk, sedan engelska. nil = använd originalet.
func pickLang(_ map: [String: String], _ lang: String) -> String? {
    if map.isEmpty { return nil }
    let order: [String]
    switch lang {
    case "nb", "no": order = ["nb", "no", "nn", "da", "sv", "en"]
    case "nn": order = ["nn", "nb", "no", "da", "sv", "en"]
    case "da": order = ["da", "nb", "sv", "en"]
    case "sv": order = ["sv", "en"]
    case "fi": order = ["fi", "sv", "en"]
    case "is": order = ["is", "en"]
    default: order = [lang, "en"]
    }
    for l in order {
        if let v = map[l], !v.trimmingCharacters(in: .whitespaces).isEmpty { return v }
    }
    return nil
}

struct Schedule: Sendable {
    let generated: String
    let houses: [House]
    let genres: [String]
    let performances: [Performance]
    let houseById: [String: House]

    init(generated: String, houses: [House], genres: [String], performances: [Performance]) {
        self.generated = generated
        self.houses = houses
        self.genres = genres
        self.performances = performances
        var byId: [String: House] = [:]
        for h in houses { byId[h.id] = h }
        houseById = byId
    }

    enum ParseError: Error { case notAnObject }

    /// Läser datafilen. Saknade fält får tomma värden, poster utan giltigt datum hoppas över.
    static func parse(_ data: Data) throws -> Schedule {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { throw ParseError.notAnObject }
        func str(_ o: [String: Any], _ k: String, _ def: String = "") -> String {
            if let s = o[k] as? String { return s }
            if let n = o[k] as? NSNumber { return n.stringValue }
            return def
        }
        func map(_ o: [String: Any], _ k: String) -> [String: String] {
            guard let m = o[k] as? [String: Any] else { return [:] }
            var out: [String: String] = [:]
            for (key, v) in m { if let s = v as? String, !s.trimmingCharacters(in: .whitespaces).isEmpty { out[key] = s } }
            return out
        }
        let houses: [House] = (root["houses"] as? [[String: Any]] ?? []).compactMap { h in
            guard let id = h["id"] as? String else { return nil }
            return House(
                id: id, name: str(h, "name"), city: str(h, "city"), country: str(h, "country", "SE"), web: str(h, "web"),
                season: str(h, "season"), count: (h["count"] as? NSNumber)?.intValue ?? 0, status: str(h, "status"),
                names: map(h, "names"), tz: str(h, "tz"),
                lat: (h["lat"] as? NSNumber)?.doubleValue, lon: (h["lon"] as? NSNumber)?.doubleValue,
                approx: (h["approx"] as? Bool) ?? false
            )
        }
        let genres = (root["genres"] as? [Any] ?? []).compactMap { $0 as? String }
        var seen = Set<String>()
        var perfs: [Performance] = []
        for p in root["performances"] as? [[String: Any]] ?? [] {
            guard let day = Day(iso: str(p, "date")) else { continue }
            let id = str(p, "id")
            if seen.contains(id) { continue }
            seen.insert(id)
            perfs.append(Performance(
                id: id, houseId: str(p, "house"), title: str(p, "title"), date: day, time: str(p, "time"),
                genre: str(p, "genre", "Övrigt"), venue: str(p, "venue"), city: str(p, "city"), url: str(p, "url"),
                ticketUrl: str(p, "ticketUrl"), status: str(p, "status"), note: str(p, "note"),
                titles: map(p, "titles"), urls: map(p, "urls"), venues: map(p, "venues")
            ))
        }
        return Schedule(generated: str(root, "generated"), houses: houses, genres: genres, performances: perfs)
    }
}

/// Hämtar spelschemat från GitHub och sparar en kopia i telefonen, så att appen fungerar även utan nät.
struct Repository {
    let url: URL?

    init() {
        let s = (Bundle.main.object(forInfoDictionaryKey: "DataURL") as? String) ?? ""
        url = URL(string: s)
    }

    private var cacheURL: URL {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return dir.appendingPathComponent("forestallningar.json")
    }

    /// Korta beskrivningar till "Läs mer" ligger i en egen fil bredvid schemat.
    private var textsURL: URL? {
        url.flatMap { URL(string: $0.absoluteString.replacingOccurrences(of: "forestallningar.json", with: "beskrivningar.json")) }
    }

    private var textsCacheURL: URL { cacheURL.deletingLastPathComponent().appendingPathComponent("beskrivningar.json") }

    private static func parseTexts(_ data: Data) -> [String: String]? {
        guard let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let texts = root["texts"] as? [String: String] else { return nil }
        return texts.filter { !$0.value.isEmpty }
    }

    func cachedTexts() async -> [String: String] {
        let file = textsCacheURL
        return await Task.detached(priority: .utility) {
            (try? Data(contentsOf: file)).flatMap(Repository.parseTexts) ?? [:]
        }.value
    }

    func refreshTexts() async throws -> [String: String] {
        guard let textsURL else { throw URLError(.badURL) }
        let req = URLRequest(url: textsURL, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard (resp as? HTTPURLResponse)?.statusCode == 200,
              let texts = await Task.detached(priority: .utility, operation: { Repository.parseTexts(data) }).value
        else { throw URLError(.badServerResponse) }
        let file = textsCacheURL
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: file, options: .atomic)
        return texts
    }

    func cached() async -> Schedule? {
        let file = cacheURL
        return await Task.detached(priority: .userInitiated) {
            guard let data = try? Data(contentsOf: file) else { return nil }
            return try? Schedule.parse(data)
        }.value
    }

    /// Hämtar ny data. Kastar fel om nätet inte fungerar; cachen lämnas då orörd.
    func refresh() async throws -> Schedule {
        guard let url else { throw URLError(.badURL) }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        let (data, resp) = try await URLSession.shared.data(for: req)
        guard (resp as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        // Kontrollera att filen går att läsa innan den sparas
        let schedule = try await Task.detached(priority: .userInitiated) { try Schedule.parse(data) }.value
        let file = cacheURL
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: file, options: .atomic)
        return schedule
    }
}
