import Foundation

/// Ortnamn på appens språk och alternativa namn för ortssökningen. Listorna genereras ur Android-appens
/// CityNames.kt och OperaViewModel.kt (se gen_ios.py) och ligger i cities.json.
final class Cities: @unchecked Sendable {
    static let shared = Cities()

    struct City {
        let canonical: String
        let names: [String: String]
        let variants: Set<String>
    }

    let cities: [City]
    private let byVariant: [String: Int]
    /// Grupper av namn på samma ort (vikta), t.ex. ["wien", "vienna", "vienne", …].
    let aliases: [[String]]

    /// Ord i ortnamn som är för korta eller allmänna för att söka på.
    private let generic: Set<String> = ["st", "san", "saint", "sankt", "santa", "nad", "am", "main", "na"]

    private struct File: Decodable {
        let cities: [[String]]
        let aliases: [String]
    }

    init(data: Data? = Bundle.main.url(forResource: "cities", withExtension: "json").flatMap { try? Data(contentsOf: $0) }) {
        let file = data.flatMap { try? JSONDecoder().decode(File.self, from: $0) } ?? File(cities: [], aliases: [])
        var list: [City] = []
        for row in file.cities where !row.isEmpty {
            var names: [String: String] = [:]
            for part in row.dropFirst() {
                guard let eq = part.firstIndex(of: "=") else { continue }
                names[String(part[..<eq])] = String(part[part.index(after: eq)...])
            }
            let variants = Set((Array(names.values) + [row[0]]).map { $0.folded })
            list.append(City(canonical: row[0], names: names, variants: variants))
        }
        cities = list
        var idx: [String: Int] = [:]
        for (i, c) in list.enumerated() { for v in c.variants where idx[v] == nil { idx[v] = i } }
        byVariant = idx
        aliases = file.aliases.map { $0.split(separator: " ").map { String($0).folded } }
    }

    private func langKey(_ lang: String) -> String { ["nb", "nn", "no"].contains(lang) ? "no" : lang }

    /// Ortens namn på appens språk, t.ex. "Göteborg" → "Gothenburg" på engelska. Okända orter visas som de är.
    func label(_ raw: String, _ lang: String) -> String {
        if raw.trimmingCharacters(in: .whitespaces).isEmpty { return raw }
        guard let i = byVariant[raw.folded] else { return raw }
        return cities[i].names[langKey(lang)] ?? cities[i].canonical
    }

    /// Alla namnformer för orten (vikta), för sökningen. Tom mängd om orten är okänd.
    func variants(_ name: String) -> Set<String> {
        let t = name.folded
        if let i = byVariant[t] { return cities[i].variants }
        if t.count < 3 { return [] }
        return cities.first { c in c.variants.contains { $0.hasPrefix(t) } }?.variants ?? []
    }

    /// Namnen som det skrivna ska matcha i ortsfiltret, så att "Vienna" hittar Wien och "Москва" hittar Moskva.
    func searchNames(_ typed: String) -> [String] {
        let t = typed.folded
        if t.count < 3 { return [t] }
        func usable(_ a: String) -> Bool { a.count >= 4 && !generic.contains(a) }
        let group = aliases.first { g in
            g.contains { a in !generic.contains(a) && (a.hasPrefix(t) || (usable(a) && t.hasPrefix(a))) }
        } ?? []
        var out: [String] = []
        for n in group.filter({ usable($0) || $0 == t }) + Array(variants(typed)).sorted() + [t] where !out.contains(n) {
            out.append(n)
        }
        return out
    }
}
