import Foundation

/// Ett kalenderdatum utan klockslag (som java.time.LocalDate). Datafilens datum gäller husets lokala tid.
struct Day: Hashable, Comparable, Sendable, Codable {
    let y: Int
    let m: Int
    let d: Int

    var key: Int { y * 10000 + m * 100 + d }
    static func < (a: Day, b: Day) -> Bool { a.key < b.key }

    init(y: Int, m: Int, d: Int) {
        self.y = y
        self.m = m
        self.d = d
    }

    /// "2026-12-24"
    init?(iso: String) {
        let p = iso.split(separator: "-")
        guard p.count == 3, let y = Int(p[0]), let m = Int(p[1]), let d = Int(p[2]),
              (1...12).contains(m), (1...31).contains(d) else { return nil }
        self.init(y: y, m: m, d: d)
    }

    init(date: Date, in tz: TimeZone) {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = tz
        let c = cal.dateComponents([.year, .month, .day], from: date)
        self.init(y: c.year ?? 1970, m: c.month ?? 1, d: c.day ?? 1)
    }

    /// Dagens datum i en viss tidszon (telefonens om inget anges).
    static func today(in tz: TimeZone = .current) -> Day { Day(date: Date(), in: tz) }

    static let utc = TimeZone(identifier: "UTC")!

    /// Midnatt UTC samma dag – används för att formatera datumet (formateraren får då också UTC).
    var utcDate: Date {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = Day.utc
        return cal.date(from: DateComponents(year: y, month: m, day: d)) ?? Date(timeIntervalSince1970: 0)
    }

    func adding(days: Int) -> Day { Day(date: utcDate.addingTimeInterval(Double(days) * 86_400), in: Day.utc) }

    /// Tidpunkten "HH:mm" den här dagen i en viss tidszon; nil om klockslaget saknas eller är felaktigt.
    func date(at hhmm: String, in tz: TimeZone) -> Date? {
        let p = hhmm.split(separator: ":")
        guard p.count >= 2, let h = Int(p[0]), let min = Int(p[1]), (0...23).contains(h), (0...59).contains(min) else {
            return nil
        }
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = tz
        return cal.date(from: DateComponents(year: y, month: m, day: d, hour: h, minute: min))
    }
}
