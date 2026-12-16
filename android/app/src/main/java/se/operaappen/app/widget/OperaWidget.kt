package se.operaappen.app.widget

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.updateAll
import androidx.glance.background
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import se.operaappen.app.MainActivity
import se.operaappen.app.R
import se.operaappen.app.data.Favorites
import se.operaappen.app.data.FilterPrefs
import se.operaappen.app.data.NEAR_KM
import se.operaappen.app.data.Performance
import se.operaappen.app.data.PhoneLocation
import se.operaappen.app.data.distanceLabel
import se.operaappen.app.data.km
import se.operaappen.app.data.Repository
import se.operaappen.app.data.SavedPerformance
import java.time.LocalDate
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

private val BG = Color(0xFF1F3A5F)  // appens konsertblå (Theme.kt)
private val ACCENT = Color(0xFFF2C6A0)

/** En rad i widgeten. */
private data class WidgetRow(val title: String, val date: LocalDate, val time: String, val place: String)

/**
 * Widget för hemskärmen. I första hand konserterna inom [NEAR_KM] km från där telefonen är (om appen har fått
 * tillgång till positionen via Nära mig), annars de sparade konserterna, annars de närmaste konserterna i de hus
 * som valts i appen. Läser appens senast hämtade data i telefonen, så den behöver inget eget nät.
 */
class OperaWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val locale = context.resources.configuration.locales[0] ?: Locale.getDefault()
        val lang = locale.language
        val now = ZonedDateTime.now()
        val s = Repository(context).cached()
        fun upcoming(p: Performance): Boolean {
            val h = s?.houseById?.get(p.houseId)
            return p.status != "installt" && SavedPerformance(p, "", h?.tz.orEmpty()).start().isAfter(now)
        }
        val here = PhoneLocation.forWidget(context)
        val near = if (here != null && s != null) {
            val dist = s.houses.mapNotNull { h -> h.km(here)?.takeIf { it <= NEAR_KM }?.let { h.id to it } }.toMap()
            s.performances.filter { it.houseId in dist && upcoming(it) }.take(5).map { p ->
                val h = s.houseById[p.houseId]
                WidgetRow(p.titleFor(lang), p.date, p.time,
                    listOfNotNull(h?.nameFor(lang), dist[p.houseId]?.let { distanceLabel(it, locale) }).joinToString(" · "))
            }
        } else emptyList()
        val saved = Favorites.get(context).upcoming().filter { it.start().isAfter(now.minusMinutes(30)) }
        val (title, rows) = when {
            near.isNotEmpty() -> context.getString(R.string.widget_near) to near
            saved.isNotEmpty() -> context.getString(R.string.widget_saved) to saved.map { it.row(lang) }
            else -> {
                val houses = FilterPrefs(context).houses
                val list = s?.performances.orEmpty().filter { p -> (houses.isEmpty() || p.houseId in houses) && upcoming(p) }
                    .take(5).map { p ->
                        val h = s?.houseById?.get(p.houseId)
                        WidgetRow(p.titleFor(lang), p.date, p.time, h?.nameFor(lang).orEmpty())
                    }
                context.getString(R.string.widget_next) to list
            }
        }
        val fmt = DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale)
        val labels = Triple(context.getString(R.string.today), context.getString(R.string.tomorrow), context.getString(R.string.widget_none))
        provideContent { Content(title, rows.take(5), labels, fmt) }
    }

    private fun SavedPerformance.row(lang: String) = WidgetRow(performance.titleFor(lang), performance.date, performance.time, houseName)

    @Composable
    private fun Content(title: String, list: List<WidgetRow>, labels: Triple<String, String, String>, fmt: DateTimeFormatter) {
        Column(
            GlanceModifier.fillMaxSize().background(BG).cornerRadius(16.dp).padding(12.dp)
                .clickable(actionStartActivity<MainActivity>()),
        ) {
            Text("♪ $title", style = TextStyle(color = ColorProvider(ACCENT), fontWeight = FontWeight.Bold, fontSize = 13.sp))
            Spacer(GlanceModifier.height(6.dp))
            if (list.isEmpty()) {
                Text(labels.third, style = TextStyle(color = ColorProvider(Color.White), fontSize = 13.sp))
            }
            val today = LocalDate.now()
            for (r in list) {
                Row(GlanceModifier.padding(bottom = 6.dp)) {
                    Column(GlanceModifier.width(72.dp)) {
                        val day = when (r.date) {
                            today -> labels.first
                            today.plusDays(1) -> labels.second
                            else -> fmt.format(r.date)
                        }
                        Text(day, maxLines = 1, style = TextStyle(color = ColorProvider(ACCENT), fontSize = 11.sp, fontWeight = FontWeight.Medium))
                        if (r.time.isNotBlank()) Text(r.time, style = TextStyle(color = ColorProvider(ACCENT), fontSize = 11.sp))
                    }
                    Column {
                        Text(r.title, maxLines = 1,
                            style = TextStyle(color = ColorProvider(Color.White), fontSize = 13.sp, fontWeight = FontWeight.Medium))
                        Text(r.place, maxLines = 1, style = TextStyle(color = ColorProvider(Color(0xCCFFFFFF)), fontSize = 11.sp))
                    }
                }
            }
        }
    }

    companion object {
        private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

        /** Ritar om widgeten (efter ny data, ändrade sparade föreställningar eller valda hus). */
        fun refresh(context: Context) {
            val app = context.applicationContext
            scope.launch { runCatching { OperaWidget().updateAll(app) } }
        }
    }
}

class OperaWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = OperaWidget()
}
