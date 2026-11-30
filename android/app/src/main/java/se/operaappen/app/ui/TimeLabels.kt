package se.operaappen.app.ui

import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

private val ZONE_FMT = DateTimeFormatter.ofPattern("z", Locale.ENGLISH)

/**
 * Tidszonen för en konsert, t.ex. "BST" för London i juni eller "EET" för Helsingfors i januari – men bara när huset
 * ligger i en annan tidszon än telefonen just då. Konsertens klockslag är alltid husets lokala tid, så en svensk
 * användare ser "19:30 GMT" för Wigmore Hall och bara "19:30" för Berlin. Tom sträng om tiden eller zonen saknas.
 */
fun zoneCode(tz: String, date: LocalDate, hhmm: String): String {
    val zone = runCatching { ZoneId.of(tz) }.getOrNull() ?: return ""
    val time = runCatching { LocalTime.parse(hhmm) }.getOrNull() ?: return ""
    val at = ZonedDateTime.of(date, time, zone)
    val phone = at.withZoneSameInstant(ZoneId.systemDefault())
    if (phone.offset == at.offset) return ""
    return at.format(ZONE_FMT)
}

private val H12 = DateTimeFormatter.ofPattern("h:mm a", Locale.US)

/** Klockslaget som telefonen vill ha det: "7:30 PM" med 12-timmarsklocka (t.ex. i Storbritannien och Irland), annars "19:30". */
fun formatTime(hhmm: String, use24h: Boolean): String {
    if (use24h) return hhmm
    val t = runCatching { LocalTime.parse(hhmm) }.getOrNull() ?: return hhmm
    return t.format(H12)
}
