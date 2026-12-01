package se.operaappen.app.data

import android.content.Context

/**
 * Provperiod och engångsköp.
 *
 * Räknat från första gången appen öppnas:
 *  - dag 0–6: appen fungerar som vanligt
 *  - dag 7–13: påminnelse när appen öppnas ("provperioden slutar om X dagar")
 *  - dag 14–27: provperioden är slut; påminnelse när appen öppnas ("appen slutar fungera om X dagar")
 *  - från dag 28: bara låssidan med köpknappen
 * Ett köp (Google Play, engångsköp) låser upp appen för alltid.
 */
object TrialPolicy {
    const val REMIND_FROM_DAY = 7
    const val TRIAL_DAYS = 14
    const val LOCK_DAY = 28
    private const val DAY_MS = 24L * 60 * 60 * 1000

    sealed interface Phase {
        data object Unlocked : Phase
        data object Quiet : Phase
        data class Reminder(val trialDaysLeft: Int) : Phase
        data class Grace(val daysUntilLock: Int) : Phase
        data object Locked : Phase
    }

    fun phase(purchased: Boolean, firstOpenMs: Long, nowMs: Long): Phase {
        if (purchased) return Phase.Unlocked
        val days = ((nowMs - firstOpenMs).coerceAtLeast(0) / DAY_MS).toInt()
        return when {
            days < REMIND_FROM_DAY -> Phase.Quiet
            days < TRIAL_DAYS -> Phase.Reminder(TRIAL_DAYS - days)
            days < LOCK_DAY -> Phase.Grace(LOCK_DAY - days)
            else -> Phase.Locked
        }
    }
}

/**
 * Sparar första öppningen och om appen är köpt. Filen följer med Androids säkerhetskopiering (allowBackup), så
 * provperioden börjar inte om när appen installeras om på samma Google-konto. Klockan räknas aldrig bakåt: om
 * telefonens klocka ställs tillbaka används den senaste tid appen har sett.
 */
class TrialStore(context: Context) {
    private val prefs = context.getSharedPreferences("licens", Context.MODE_PRIVATE)

    fun now(): Long {
        val now = System.currentTimeMillis()
        val last = prefs.getLong("last_seen", 0L)
        val effective = maxOf(now, last)
        if (effective > last) prefs.edit().putLong("last_seen", effective).apply()
        return effective
    }

    fun firstOpen(): Long {
        val stored = prefs.getLong("first_open", 0L)
        if (stored > 0) return stored
        val now = now()
        prefs.edit().putLong("first_open", now).apply()
        return now
    }

    var purchased: Boolean
        get() = prefs.getBoolean("purchased", false)
        set(v) = prefs.edit().putBoolean("purchased", v).apply()

    /** Välkomstrutan om provperioden visas bara första gången appen öppnas. */
    var welcomeShown: Boolean
        get() = prefs.getBoolean("welcome_shown", false)
        set(v) = prefs.edit().putBoolean("welcome_shown", v).apply()

    var lastReminderMs: Long
        get() = prefs.getLong("last_reminder", 0L)
        set(v) = prefs.edit().putLong("last_reminder", v).apply()

    fun phase(): TrialPolicy.Phase = TrialPolicy.phase(purchased, firstOpen(), now())
}
