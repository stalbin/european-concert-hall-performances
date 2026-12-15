package se.operaappen.app.data

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject
import se.operaappen.app.MainActivity
import se.operaappen.app.R
import se.operaappen.app.widget.OperaWidget
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/** När påminnelsen om en sparad föreställning kommer. */
enum class ReminderChoice(val label: Int) {
    OFF(R.string.reminder_off),
    EVENING_BEFORE(R.string.reminder_evening),
    TWO_HOURS(R.string.reminder_two_hours),
    BOTH(R.string.reminder_both),
}

/** En sparad föreställning med husets namn och tidszon, så att den går att visa och påminna om även utan datafilen. */
data class SavedPerformance(val performance: Performance, val houseName: String, val tz: String) {
    val id: String get() = performance.id
    val zone: ZoneId get() = runCatching { ZoneId.of(tz) }.getOrDefault(ZoneId.systemDefault())

    /** Starten i husets tidszon (utan klockslag: midnatt). */
    fun start(): ZonedDateTime {
        val t = runCatching { LocalTime.parse(performance.time) }.getOrNull() ?: LocalTime.MIDNIGHT
        return ZonedDateTime.of(performance.date, t, zone)
    }

    /** Datumet i husets tidszon har inte passerat. */
    fun isUpcoming(): Boolean = !performance.date.isBefore(LocalDate.now(zone))

    fun toJson(): JSONObject = JSONObject().put("p", performance.toJson()).put("house", houseName).put("tz", tz)

    companion object {
        fun fromJson(o: JSONObject): SavedPerformance? {
            val p = o.optJSONObject("p")?.let { Performance.fromJson(it) } ?: return null
            return SavedPerformance(p, o.optString("house"), o.optString("tz"))
        }
    }
}

/**
 * Sparade föreställningar ("stjärnmärkta"), med påminnelser som notiser i telefonen.
 * Allt sparas bara i telefonen (SharedPreferences); påminnelserna läggs med AlarmManager, utan servrar eller push.
 * En instans per app (Favorites.get), så att listan, kartan och widgeten ser samma sak.
 */
class Favorites private constructor(private val context: Context) {
    private val prefs = context.getSharedPreferences("sparade", Context.MODE_PRIVATE)
    private val _items = MutableStateFlow(load())
    val items: StateFlow<List<SavedPerformance>> = _items.asStateFlow()
    private val _reminder = MutableStateFlow(
        runCatching { ReminderChoice.valueOf(prefs.getString("reminder", null) ?: "") }.getOrDefault(ReminderChoice.EVENING_BEFORE)
    )
    val reminder: StateFlow<ReminderChoice> = _reminder.asStateFlow()

    private fun load(): List<SavedPerformance> = runCatching {
        val a = JSONArray(prefs.getString("items", "[]"))
        (0 until a.length()).mapNotNull { SavedPerformance.fromJson(a.getJSONObject(it)) }
    }.getOrDefault(emptyList())

    private fun save(list: List<SavedPerformance>) {
        _items.value = list
        prefs.edit().putString("items", JSONArray(list.map { it.toJson() }).toString()).apply()
        reschedule()
        OperaWidget.refresh(context)
    }

    fun upcoming(): List<SavedPerformance> = _items.value.filter { it.isUpcoming() }.sortedBy { it.start() }

    fun past(): List<SavedPerformance> = _items.value.filter { !it.isUpcoming() }.sortedByDescending { it.start() }

    fun contains(id: String) = _items.value.any { it.id == id }

    fun toggle(p: Performance, house: House?, lang: String) = save(
        if (contains(p.id)) _items.value.filter { it.id != p.id }
        else _items.value + SavedPerformance(p, house?.nameFor(lang).orEmpty(), house?.tz ?: ZoneId.systemDefault().id)
    )

    fun remove(id: String) = save(_items.value.filter { it.id != id })

    fun removePast() = save(upcoming())

    fun setReminder(r: ReminderChoice) {
        _reminder.value = r
        prefs.edit().putString("reminder", r.name).apply()
        reschedule()
    }

    /** Ny data: sparade föreställningar får ändrade tider, status och platser. Försvunna ligger kvar som de var. */
    fun update(schedule: Schedule, lang: String) {
        if (_items.value.isEmpty()) return
        val byId = schedule.performances.associateBy { it.id }
        val updated = _items.value.map { s ->
            val p = byId[s.id] ?: return@map s
            val h = schedule.houseById[p.houseId]
            SavedPerformance(p, h?.nameFor(lang) ?: s.houseName, h?.tz ?: s.tz)
        }
        if (updated != _items.value) save(updated) else reschedule()
    }

    /** Lägger om alla påminnelser (högst 60, de närmaste). */
    fun reschedule() {
        val am = context.getSystemService(AlarmManager::class.java) ?: return
        val old = prefs.getStringSet("alarms", emptySet())!!
        for (key in old) am.cancel(pending(key, null, null))
        val r = _reminder.value
        val now = System.currentTimeMillis()
        val alarms = mutableListOf<Triple<String, Long, Pair<String, String>>>()
        if (r != ReminderChoice.OFF) {
            val lang = context.resources.configuration.locales[0]?.language ?: "en"
            for (s in upcoming()) {
                val p = s.performance
                if (p.status == "installt") continue
                val start = s.start()
                val title = p.titleFor(lang)
                val place = listOf(s.houseName, p.venueFor(lang)).filter { it.isNotBlank() }.distinct().joinToString(" · ")
                if (r == ReminderChoice.EVENING_BEFORE || r == ReminderChoice.BOTH) {
                    // Kl. 18 kvällen före, i husets tidszon
                    val eve = start.toLocalDate().minusDays(1).atTime(18, 0).atZone(s.zone).toInstant().toEpochMilli()
                    val whenText = if (p.time.isBlank()) context.getString(R.string.reminder_tomorrow)
                    else context.getString(R.string.reminder_tomorrow_at, p.time)
                    if (eve > now) alarms += Triple("${s.id}.kvall", eve, title to "$whenText · $place")
                }
                if ((r == ReminderChoice.TWO_HOURS || r == ReminderChoice.BOTH) && p.time.isNotBlank()) {
                    val soon = start.minusHours(2).toInstant().toEpochMilli()
                    if (soon > now) alarms += Triple("${s.id}.snart", soon, title to context.getString(R.string.reminder_starts_at, p.time, place))
                }
            }
        }
        val chosen = alarms.sortedBy { it.second }.take(60)
        for ((key, at, text) in chosen) {
            // Inexakt larm räcker (några minuters marginal) och kräver ingen särskild behörighet
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pending(key, text.first, text.second))
        }
        prefs.edit().putStringSet("alarms", chosen.map { it.first }.toSet()).apply()
    }

    private fun pending(key: String, title: String?, body: String?): PendingIntent {
        val i = Intent(context, ReminderReceiver::class.java).setAction("fst.$key")
            .putExtra("title", title).putExtra("body", body).putExtra("key", key)
        return PendingIntent.getBroadcast(context, key.hashCode(), i,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    }

    companion object {
        @Volatile private var instance: Favorites? = null
        fun get(context: Context): Favorites =
            instance ?: synchronized(this) { instance ?: Favorites(context.applicationContext).also { instance = it } }

        const val CHANNEL = "paminnelser"

        fun canNotify(context: Context) = Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
    }
}

/** Visar påminnelsen som en notis. */
class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val title = intent.getStringExtra("title") ?: return
        val body = intent.getStringExtra("body") ?: ""
        val nm = context.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(Favorites.CHANNEL, context.getString(R.string.reminder_channel), NotificationManager.IMPORTANCE_DEFAULT)
        )
        if (!Favorites.canNotify(context)) return
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java)
            .putExtra("tab", "saved").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val n = NotificationCompat.Builder(context, Favorites.CHANNEL)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(open)
            .setAutoCancel(true)
            .build()
        try {
            NotificationManagerCompat.from(context).notify((intent.getStringExtra("key") ?: title).hashCode(), n)
        } catch (_: SecurityException) {
        }
    }
}

/** Larmen försvinner när telefonen startas om; lägg dem igen. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) Favorites.get(context).reschedule()
    }
}
