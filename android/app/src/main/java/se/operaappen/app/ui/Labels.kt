package se.operaappen.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource
import se.operaappen.app.R
import java.util.Locale

/** Språket appen visas på just nu (telefonens eller det som valts för appen). */
@Composable
@ReadOnlyComposable
fun currentLocale(): Locale = LocalConfiguration.current.locales[0] ?: Locale.getDefault()

/** Datafilen använder svenska genrenamn som nycklar; här visas de på appens språk. */
@Composable
fun genreLabel(key: String): String = when (key) {
    "Orkester" -> stringResource(R.string.genre_orchestra)
    "Kammarmusik" -> stringResource(R.string.genre_chamber)
    "Recital" -> stringResource(R.string.genre_recital)
    "Kör & vokal" -> stringResource(R.string.genre_choral)
    "Opera" -> stringResource(R.string.genre_opera)
    "Jazz" -> stringResource(R.string.genre_jazz)
    "Barn & familj" -> stringResource(R.string.genre_family)
    "Övrigt" -> stringResource(R.string.genre_other)
    else -> key
}

/** Anteckningar med kända nycklar översätts; fri text från operahusen visas som den är. */
@Composable
fun noteLabel(note: String): String = when {
    note.equals("premiere", ignoreCase = true) || note.equals("premiär", ignoreCase = true) ->
        stringResource(R.string.note_premiere)
    note.startsWith("period:") -> stringResource(R.string.note_period, note.removePrefix("period:"))
    note == "other-organizer" -> stringResource(R.string.note_other_organizer)
    else -> note
}

/** Landets namn på appens språk. Ryssland visas med sitt officiella namn, Ryska federationen. */
@Composable
fun countryLabel(code: String): String =
    if (code == "RU") stringResource(R.string.country_ru) else countryName(code, currentLocale())

fun countryName(code: String, locale: Locale): String = when (code) {
    "FO" -> Locale("fo", "FO").getDisplayCountry(locale).ifBlank { "Faroe Islands" }
    else -> Locale("", code).getDisplayCountry(locale).ifBlank { code }
}.replaceFirstChar { it.titlecase(locale) }
