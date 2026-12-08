import Foundation
import SwiftUI

/// Appens språk ("sv", "nb", "de" …) – det språk iOS valt bland appens översättningar.
let appLang: String = {
    let l = Bundle.main.preferredLocalizations.first ?? "en"
    return String(l.split(separator: "-").first ?? "en")
}()

let appLocale = Locale(identifier: appLang)

/// Text ur Localizable.strings (genererad ur Android-appens strings.xml).
func L(_ key: String) -> String { Bundle.main.localizedString(forKey: key, value: nil, table: nil) }

func L(_ key: String, _ args: CVarArg...) -> String { String(format: L(key), locale: appLocale, arguments: args) }

/// Pluralform ur Localizable.stringsdict, t.ex. P("n_houses", 3) → "3 hus".
func P(_ key: String, _ n: Int) -> String { String(format: L(key), locale: appLocale, n) }

/// Text om den finns för appen, annars `fallback` (operaappen och konserthusappen har olika genrer).
private func optionalL(_ key: String, _ fallback: String) -> String {
    let marker = "\u{1}missing"
    let v = Bundle.main.localizedString(forKey: key, value: marker, table: nil)
    return v == marker ? fallback : v
}

/// Datafilen använder svenska genrenamn som nycklar; här visas de på appens språk.
func genreLabel(_ key: String) -> String {
    let keys: [String: String] = [
        "Orkester": "genre_orchestra", "Kammarmusik": "genre_chamber", "Recital": "genre_recital",
        "Kör & vokal": "genre_choral", "Opera": "genre_opera", "Jazz": "genre_jazz", "Barn & familj": "genre_family",
        "Operett": "genre_operetta", "Balett/dans": "genre_dance", "Musikal": "genre_musical", "Konsert": "genre_concert",
        "Barn & unga": "genre_children", "Övrigt": "genre_other",
    ]
    guard let k = keys[key] else { return key }
    return optionalL(k, key)
}

/// Anteckningar med kända nycklar översätts; fri text från husen visas som den är.
func noteLabel(_ note: String) -> String {
    let n = note.lowercased()
    if n == "premiere" || n == "premiär" { return L("note_premiere") }
    if note.hasPrefix("period:") { return L("note_period", String(note.dropFirst("period:".count))) }
    if note == "other-organizer" { return L("note_other_organizer") }
    return note
}

/// Landets namn på appens språk. Ryssland visas med sitt officiella namn, Ryska federationen.
func countryLabel(_ code: String) -> String {
    if code == "RU" { return L("country_ru") }
    return countryName(code)
}

func countryName(_ code: String) -> String {
    let name = appLocale.localizedString(forRegionCode: code) ?? (code == "FO" ? "Faroe Islands" : code)
    return name.prefix(1).uppercased(with: appLocale) + name.dropFirst()
}

func cityLabel(_ raw: String) -> String { Cities.shared.label(raw, appLang) }

// MARK: - Datum och tid

private var formatters: [String: DateFormatter] = [:]

/// Datum med ett mönster ur översättningarna ("EEEE d MMMM" m.fl., samma som i Android-appen).
func formatDay(_ day: Day, patternKey: String) -> String {
    let pattern = L(patternKey)
    let f: DateFormatter
    if let cached = formatters[pattern] {
        f = cached
    } else {
        f = DateFormatter()
        f.locale = appLocale
        f.timeZone = Day.utc
        f.calendar = Calendar(identifier: .gregorian)
        f.dateFormat = pattern
        formatters[pattern] = f
    }
    return f.string(from: day.utcDate)
}

func capitalizedFirst(_ s: String) -> String { s.prefix(1).uppercased(with: appLocale) + s.dropFirst() }

/// "Uppdaterad …": datafilens tidsstämpel i telefonens tid.
func formatUpdated(_ iso: String) -> String? {
    let parser = ISO8601DateFormatter()
    guard let date = parser.date(from: iso) else { return nil }
    let f = DateFormatter()
    f.locale = appLocale
    f.dateStyle = .medium
    f.timeStyle = .short
    return f.string(from: date)
}

/// true om telefonen visar 24-timmarsklocka.
var uses24h: Bool {
    let fmt = DateFormatter.dateFormat(fromTemplate: "j", options: 0, locale: Locale.current) ?? "HH"
    return !fmt.contains("a")
}

/// Klockslaget som telefonen vill ha det: "7:30 PM" med 12-timmarsklocka, annars "19:30".
func formatTime(_ hhmm: String) -> String {
    if uses24h { return hhmm }
    guard let d = Day(y: 2000, m: 1, d: 1).date(at: hhmm, in: Day.utc) else { return hhmm }
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.timeZone = Day.utc
    f.dateFormat = "h:mm a"
    return f.string(from: d)
}

/// Tidszonen för en föreställning ("GMT", "CET" …) – bara när huset ligger i en annan tidszon än telefonen just då.
func zoneCode(_ tz: String, _ day: Day, _ hhmm: String) -> String {
    guard let zone = TimeZone(identifier: tz), let at = day.date(at: hhmm, in: zone) else { return "" }
    if zone.secondsFromGMT(for: at) == TimeZone.current.secondsFromGMT(for: at) { return "" }
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_GB")
    f.timeZone = zone
    f.dateFormat = "zzz"
    return f.string(from: at)
}
