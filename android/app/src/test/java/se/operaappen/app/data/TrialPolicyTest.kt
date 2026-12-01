package se.operaappen.app.data

import org.junit.Assert.assertEquals
import org.junit.Test
import se.operaappen.app.data.TrialPolicy.Phase

class TrialPolicyTest {
    private val day = 24L * 60 * 60 * 1000
    private val start = 1_800_000_000_000L
    private fun at(days: Double, purchased: Boolean = false) =
        TrialPolicy.phase(purchased, start, start + (days * day).toLong())

    @Test fun firstWeekIsQuiet() {
        assertEquals(Phase.Quiet, at(0.0))
        assertEquals(Phase.Quiet, at(6.99))
    }

    @Test fun secondWeekReminds() {
        assertEquals(Phase.Reminder(7), at(7.0))
        assertEquals(Phase.Reminder(1), at(13.5))
    }

    @Test fun twoWeeksAfterTrialAreGrace() {
        assertEquals(Phase.Grace(14), at(14.0))
        assertEquals(Phase.Grace(1), at(27.9))
    }

    @Test fun locksAfterFourWeeks() {
        assertEquals(Phase.Locked, at(28.0))
        assertEquals(Phase.Locked, at(400.0))
    }

    @Test fun purchaseUnlocksAlways() {
        assertEquals(Phase.Unlocked, at(3.0, purchased = true))
        assertEquals(Phase.Unlocked, at(100.0, purchased = true))
    }

    @Test fun clockBeforeFirstOpenCountsAsDayZero() {
        assertEquals(Phase.Quiet, at(-5.0))
    }
}
