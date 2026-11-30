package se.operaappen.app.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import android.widget.Toast
import se.operaappen.app.R
import se.operaappen.app.data.House
import se.operaappen.app.data.Performance
import java.time.Duration
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.ZonedDateTime

/** Ungefärlig längd när operahuset inte anger sluttid (datafilen har bara starttid). Användaren kan ändra i kalendern. */
private val DEFAULT_LENGTH: Duration = Duration.ofHours(3)

/**
 * Öppnar kalenderappen (t.ex. Google Kalender) med en ifylld händelse för föreställningen. Användaren sparar själv.
 * Appen läser eller skriver inte i kalendern och behöver ingen behörighet – den lämnar bara över uppgifterna.
 *
 * Starttiden gäller husets lokala tid (husets tidszon), så händelsen hamnar på rätt tidpunkt även för den som
 * befinner sig i en annan tidszon. Föreställningar utan klockslag blir heldagshändelser.
 */
fun addToCalendar(context: Context, p: Performance, house: House?, lang: String) {
    val title = p.titleFor(lang)
    val houseName = house?.nameFor(lang).orEmpty()
    val city = cityLabel(p.city.ifBlank { house?.city.orEmpty() }, lang)
    val venue = p.venueFor(lang)
    val location = listOf(venue, houseName, city).filter { it.isNotBlank() }.distinct()
        .filterIndexed { i, s -> i == 0 || !venue.contains(s, ignoreCase = true) }
        .joinToString(", ")
    val info = p.urlFor(lang)
    val description = listOf(info, p.ticketUrl.takeIf { it.isNotBlank() && it != info })
        .filterNotNull().filter { it.isNotBlank() }.joinToString("\n")

    val intent = Intent(Intent.ACTION_INSERT).setData(CalendarContract.Events.CONTENT_URI)
        .putExtra(CalendarContract.Events.TITLE, if (houseName.isNotBlank()) "$title – $houseName" else title)
        .putExtra(CalendarContract.Events.EVENT_LOCATION, location)
        .putExtra(CalendarContract.Events.DESCRIPTION, description)

    val time = runCatching { LocalTime.parse(p.time) }.getOrNull()
    if (time != null) {
        val zone = house?.zone ?: ZoneId.systemDefault()
        val start = ZonedDateTime.of(p.date, time, zone)
        intent.putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start.toInstant().toEpochMilli())
            .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, start.plus(DEFAULT_LENGTH).toInstant().toEpochMilli())
            .putExtra(CalendarContract.Events.EVENT_TIMEZONE, zone.id)
    } else {
        // Heldagshändelser anges i UTC från midnatt till midnatt
        val day = p.date.atStartOfDay(ZoneOffset.UTC)
        intent.putExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, true)
            .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, day.toInstant().toEpochMilli())
            .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, day.plusDays(1).toInstant().toEpochMilli())
    }
    try {
        context.startActivity(intent)
    } catch (e: ActivityNotFoundException) {
        Toast.makeText(context, R.string.no_calendar_app, Toast.LENGTH_LONG).show()
    }
}
