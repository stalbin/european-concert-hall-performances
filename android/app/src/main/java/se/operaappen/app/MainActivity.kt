package se.operaappen.app

import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import se.operaappen.app.data.PhoneLocation
import se.operaappen.app.widget.OperaWidget
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import se.operaappen.app.data.Billing
import se.operaappen.app.data.TrialPolicy
import se.operaappen.app.data.TrialStore
import se.operaappen.app.ui.LockedScreen
import se.operaappen.app.ui.OperaScreen
import se.operaappen.app.ui.OperaTheme
import se.operaappen.app.ui.OperaViewModel
import se.operaappen.app.ui.TrialReminderDialog
import se.operaappen.app.ui.WelcomeDialog

class MainActivity : ComponentActivity() {
    private val viewModel: OperaViewModel by viewModels()
    private lateinit var store: TrialStore
    private lateinit var billing: Billing

    /** Fasen räknas om varje gång appen kommer fram (dagarna går även när appen ligger i bakgrunden). */
    private val phase = mutableStateOf<TrialPolicy.Phase>(TrialPolicy.Phase.Quiet)
    private val showReminder = mutableStateOf(false)
    private val showWelcome = mutableStateOf(false)
    /** Ökar när bruksanvisningen ska öppnas (OperaScreen visar då (i)-rutan). */
    private val guideRequest = mutableIntStateOf(0)
    /** Fliken som öppnas: "saved" när man trycker på en påminnelse */
    private val tab = mutableStateOf("list")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = TrialStore(this)
        billing = Billing(this, store)
        phase.value = store.phase()
        // Första öppningen (även första gången efter en uppdatering från en version utan provperiod)
        showWelcome.value = !store.welcomeShown && phase.value !is TrialPolicy.Phase.Unlocked
        showReminder.value = savedInstanceState?.getBoolean("reminder") ?: false
        // Den som redan sett välkomstrutan (i en version utan bruksanvisning) får bruksanvisningen en gång
        if (savedInstanceState == null && !showWelcome.value && phase.value !is TrialPolicy.Phase.Locked) openGuideOnce()
        if (savedInstanceState == null) intent?.getStringExtra("tab")?.let { tab.value = it }
        enableEdgeToEdge()
        setContent {
            OperaTheme {
                val purchased by billing.purchased.collectAsState()
                val price by billing.price.collectAsState()
                val message by billing.message.collectAsState()
                LaunchedEffect(purchased) { phase.value = store.phase() }
                LaunchedEffect(message) {
                    val m = message ?: return@LaunchedEffect
                    val text = when (m) {
                        Billing.Message.THANKS -> R.string.purchase_thanks
                        Billing.Message.PENDING -> R.string.purchase_pending
                        Billing.Message.UNAVAILABLE -> R.string.billing_unavailable
                    }
                    Toast.makeText(this@MainActivity, text, Toast.LENGTH_LONG).show()
                    billing.clearMessage()
                }
                val p = phase.value
                if (p is TrialPolicy.Phase.Locked) {
                    LockedScreen(price, onBuy = { billing.buy(this) }, onCheckAgain = { billing.refresh() })
                } else {
                    OperaScreen(viewModel, initialTab = tab.value, guideRequest = guideRequest.intValue)
                    if (showWelcome.value) {
                        WelcomeDialog(price, onDismiss = { store.welcomeShown = true; showWelcome.value = false; openGuideOnce() })
                    } else if (showReminder.value && (p is TrialPolicy.Phase.Reminder || p is TrialPolicy.Phase.Grace)) {
                        TrialReminderDialog(
                            p, price,
                            onBuy = { showReminder.value = false; billing.buy(this) },
                            onLater = { showReminder.value = false },
                        )
                    }
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        billing.refresh()
        val p = store.phase()
        phase.value = p
        // Påminnelsen visas när appen öppnas, men inte igen om den visades för mindre än en halvtimme sedan
        // (t.ex. när man bara växlar till en annan app och tillbaka, eller vrider telefonen).
        val now = store.now()
        if ((p is TrialPolicy.Phase.Reminder || p is TrialPolicy.Phase.Grace) &&
            now - store.lastReminderMs > 30L * 60 * 1000
        ) {
            store.lastReminderMs = now
            showReminder.value = true
        }
        // Widgeten följer med: har appen fått tillgång till positionen (via Nära mig) hämtas den när appen öppnas,
        // så att widgeten visar konserterna där man är. Frågar aldrig om lov härifrån.
        if (PhoneLocation.allowed(this)) {
            lifecycleScope.launch {
                if (PhoneLocation.current(applicationContext) != null) OperaWidget.refresh(applicationContext)
            }
        }
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        intent.getStringExtra("tab")?.let { tab.value = it }
    }

    /** Bruksanvisningen öppnas en gång efter välkomstrutan; sedan finns den under (i). */
    private fun openGuideOnce() {
        val prefs = getSharedPreferences("guide", MODE_PRIVATE)
        if (prefs.getBoolean("shown", false)) return
        prefs.edit().putBoolean("shown", true).apply()
        guideRequest.intValue++
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putBoolean("reminder", showReminder.value)
    }

    override fun onDestroy() {
        billing.end()
        super.onDestroy()
    }
}
