package se.operaappen.app.data

/**
 * Translitterering av kyrilliska och grekiska bokstäver till latinska, för titlar och namn som operahusen
 * bara publicerar på sitt eget skriftsystem ("Лебединое озеро" → "Lebedinoe ozero").
 * Används när appens språk skrivs med latinska bokstäver; ryska, ukrainska, bulgariska, serbiska,
 * makedonska, vitryska och grekiska användare ser originalet.
 */
private val CYRILLIC = mapOf(
    'а' to "a", 'б' to "b", 'в' to "v", 'г' to "g", 'д' to "d", 'е' to "e", 'ё' to "jo", 'ж' to "zj",
    'з' to "z", 'и' to "i", 'й' to "j", 'к' to "k", 'л' to "l", 'м' to "m", 'н' to "n", 'о' to "o",
    'п' to "p", 'р' to "r", 'с' to "s", 'т' to "t", 'у' to "u", 'ф' to "f", 'х' to "ch", 'ц' to "ts",
    'ч' to "tj", 'ш' to "sj", 'щ' to "sjtj", 'ъ' to "", 'ы' to "y", 'ь' to "", 'э' to "e", 'ю' to "ju",
    'я' to "ja",
    // ukrainska, vitryska
    'і' to "i", 'ї' to "ji", 'є' to "je", 'ґ' to "g", 'ў' to "u",
    // serbiska, makedonska
    'ђ' to "đ", 'ј' to "j", 'љ' to "lj", 'њ' to "nj", 'ћ' to "ć", 'џ' to "dž", 'ѓ' to "gj", 'ќ' to "kj",
    'ѕ' to "dz",
)

private val GREEK = mapOf(
    'α' to "a", 'β' to "v", 'γ' to "g", 'δ' to "d", 'ε' to "e", 'ζ' to "z", 'η' to "i", 'θ' to "th",
    'ι' to "i", 'κ' to "k", 'λ' to "l", 'μ' to "m", 'ν' to "n", 'ξ' to "x", 'ο' to "o", 'π' to "p",
    'ρ' to "r", 'σ' to "s", 'ς' to "s", 'τ' to "t", 'υ' to "y", 'φ' to "f", 'χ' to "ch", 'ψ' to "ps",
    'ω' to "o",
    'ά' to "a", 'έ' to "e", 'ή' to "i", 'ί' to "i", 'ό' to "o", 'ύ' to "y", 'ώ' to "o", 'ϊ' to "i",
    'ϋ' to "y", 'ΐ' to "i", 'ΰ' to "y",
)

/** Engelsk stil för övriga språk med latinska bokstäver ("Shchelkunchik", "Mikhaylovsky"). */
private val CYRILLIC_EN = CYRILLIC + mapOf(
    'ё' to "yo", 'ж' to "zh", 'й' to "y", 'х' to "kh", 'ч' to "ch", 'ш' to "sh", 'щ' to "shch",
    'ю' to "yu", 'я' to "ya", 'ї' to "yi", 'є' to "ye",
)

/** Nordiska språk får svensk/nordisk transkribering ("Sjtjelkuntjik", "Michajlovskij"). */
private val NORDIC_LANGS = setOf("sv", "nb", "nn", "no", "da", "fi", "is")

/** Språk som själva skrivs med kyrilliska eller grekiska bokstäver: de får originalet. */
private val NON_LATIN_LANGS = setOf("ru", "uk", "be", "bg", "sr", "mk", "el", "kk", "ky", "tg", "mn")

fun hasNonLatin(text: String): Boolean = text.any { it in 'Ͱ'..'Ͽ' || it in 'Ѐ'..'ӿ' }

/** Texten med latinska bokstäver. Versaler behålls som versaler ("Щ" → "Sjtj", i versaltext "SJTJ"). */
fun toLatin(text: String, lang: String = "sv"): String {
    if (!hasNonLatin(text)) return text
    val cyr = if (lang in NORDIC_LANGS) CYRILLIC else CYRILLIC_EN
    val sb = StringBuilder(text.length + 8)
    for ((i, ch) in text.withIndex()) {
        val lower = ch.lowercaseChar()
        val rep = cyr[lower] ?: GREEK[lower]
        if (rep == null) {
            sb.append(ch)
            continue
        }
        if (ch == lower || rep.isEmpty()) {
            sb.append(rep)
        } else {
            // Versal: hela ersättningen i versaler om grannen också är versal, annars bara första bokstaven
            val next = text.getOrNull(i + 1)
            val prev = text.getOrNull(i - 1)
            val allCaps = (next?.isUpperCase() == true) || (next?.isLetter() != true && prev?.isUpperCase() == true)
            sb.append(if (allCaps) rep.uppercase() else rep.replaceFirstChar { it.uppercaseChar() })
        }
    }
    return sb.toString()
}

/** Originalet för användare vars språk skrivs med samma sorts bokstäver, annars latinska bokstäver. */
fun latinIfNeeded(text: String, lang: String): String =
    if (lang in NON_LATIN_LANGS || !hasNonLatin(text)) text else toLatin(text, lang)
