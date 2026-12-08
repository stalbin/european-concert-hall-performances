import Foundation

// Translitterering av kyrilliska och grekiska bokstäver till latinska, för titlar och namn som husen bara publicerar på
// sitt eget skriftsystem ("Лебединое озеро" → "Lebedinoe ozero"). Samma regler som i Android-appen (Translit.kt).

private let cyrillic: [Character: String] = [
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "jo", "ж": "zj",
    "з": "z", "и": "i", "й": "j", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "ch", "ц": "ts",
    "ч": "tj", "ш": "sj", "щ": "sjtj", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "ju",
    "я": "ja",
    "і": "i", "ї": "ji", "є": "je", "ґ": "g", "ў": "u",
    "ђ": "đ", "ј": "j", "љ": "lj", "њ": "nj", "ћ": "ć", "џ": "dž", "ѓ": "gj", "ќ": "kj",
    "ѕ": "dz",
]

private let greek: [Character: String] = [
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th",
    "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p",
    "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps",
    "ω": "o",
    "ά": "a", "έ": "e", "ή": "i", "ί": "i", "ό": "o", "ύ": "y", "ώ": "o", "ϊ": "i",
    "ϋ": "y", "ΐ": "i", "ΰ": "y",
]

/// Engelsk stil för övriga språk med latinska bokstäver ("Shchelkunchik").
private let cyrillicEn: [Character: String] = cyrillic.merging([
    "ё": "yo", "ж": "zh", "й": "y", "х": "kh", "ч": "ch", "ш": "sh", "щ": "shch",
    "ю": "yu", "я": "ya", "ї": "yi", "є": "ye",
]) { _, new in new }

private let nordicLangs: Set<String> = ["sv", "nb", "nn", "no", "da", "fi", "is"]
private let nonLatinLangs: Set<String> = ["ru", "uk", "be", "bg", "sr", "mk", "el", "kk", "ky", "tg", "mn"]

func hasNonLatin(_ text: String) -> Bool {
    text.unicodeScalars.contains { (0x370...0x3FF).contains($0.value) || (0x400...0x4FF).contains($0.value) }
}

/// Texten med latinska bokstäver. Versaler behålls som versaler.
func toLatin(_ text: String, lang: String = "sv") -> String {
    if !hasNonLatin(text) { return text }
    let cyr = nordicLangs.contains(lang) ? cyrillic : cyrillicEn
    let chars = Array(text)
    var out = ""
    for (i, ch) in chars.enumerated() {
        let lower = Character(ch.lowercased())
        guard let rep = cyr[lower] ?? greek[lower] else {
            out.append(ch)
            continue
        }
        if ch == lower || rep.isEmpty {
            out += rep
        } else {
            let next: Character? = i + 1 < chars.count ? chars[i + 1] : nil
            let prev: Character? = i > 0 ? chars[i - 1] : nil
            let allCaps = (next?.isUppercase == true) || (next?.isLetter != true && prev?.isUppercase == true)
            out += allCaps ? rep.uppercased() : rep.prefix(1).uppercased() + rep.dropFirst()
        }
    }
    return out
}

/// Originalet för användare vars språk skrivs med samma sorts bokstäver, annars latinska bokstäver.
func latinIfNeeded(_ text: String, _ lang: String) -> String {
    (nonLatinLangs.contains(lang) || !hasNonLatin(text)) ? text : toLatin(text, lang: lang)
}

extension String {
    /// Gemener utan accenter, så att "goteborg" hittar Göteborg och "kobenhavn" København.
    var folded: String {
        let s = lowercased()
            .replacingOccurrences(of: "ø", with: "o").replacingOccurrences(of: "æ", with: "ae")
            .replacingOccurrences(of: "ł", with: "l").replacingOccurrences(of: "ı", with: "i")
            .replacingOccurrences(of: "đ", with: "d").replacingOccurrences(of: "ß", with: "ss")
            .replacingOccurrences(of: "ё", with: "е")
        let scalars = s.decomposedStringWithCanonicalMapping.unicodeScalars
            .filter { $0.properties.generalCategory != .nonspacingMark }
        return String(String.UnicodeScalarView(scalars))
    }
}
