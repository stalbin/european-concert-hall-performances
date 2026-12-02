package se.operaappen.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import se.operaappen.app.R
import se.operaappen.app.data.TrialPolicy

@Composable
private fun buyLabel(price: String?): String =
    if (price != null) stringResource(R.string.buy_button_price, price) else stringResource(R.string.buy_button)

/**
 * Visas första gången appen öppnas: att det är en provperiod på två veckor. Stängs bara med OK-knappen, så att ett
 * oavsiktligt tryck utanför rutan eller på bakåtknappen inte gömmer den innan den lästs.
 */
@Composable
fun WelcomeDialog(price: String?, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = {},
        properties = DialogProperties(dismissOnBackPress = false, dismissOnClickOutside = false),
        title = { Text(stringResource(R.string.welcome_title)) },
        text = {
            Column {
                Text(stringResource(R.string.welcome_text))
                Spacer(Modifier.height(8.dp))
                // Priset från Google Play i köparens valuta; utan kontakt med Play ett ungefärligt pris
                Text(
                    if (price != null) stringResource(R.string.welcome_price, price)
                    else stringResource(R.string.welcome_price_approx)
                )
            }
        },
        confirmButton = { Button(onClick = onDismiss) { Text(stringResource(R.string.welcome_ok)) } },
    )
}

/** Påminnelsen under provperioden och de två veckorna efter. */
@Composable
fun TrialReminderDialog(phase: TrialPolicy.Phase, price: String?, onBuy: () -> Unit, onLater: () -> Unit) {
    val text = when (phase) {
        is TrialPolicy.Phase.Reminder ->
            pluralStringResource(R.plurals.n_trial_days_left, phase.trialDaysLeft, phase.trialDaysLeft)
        is TrialPolicy.Phase.Grace ->
            pluralStringResource(R.plurals.n_days_until_lock, phase.daysUntilLock, phase.daysUntilLock)
        else -> return
    }
    AlertDialog(
        onDismissRequest = onLater,
        title = { Text(stringResource(R.string.trial_title)) },
        text = {
            Column {
                Text(text)
                Spacer(Modifier.height(8.dp))
                Text(stringResource(R.string.buy_text), style = MaterialTheme.typography.bodyMedium)
            }
        },
        confirmButton = { Button(onClick = onBuy) { Text(buyLabel(price)) } },
        dismissButton = { TextButton(onClick = onLater) { Text(stringResource(R.string.later)) } },
    )
}

/** Låssidan när provperioden och de två veckorna efter har gått ut. */
@Composable
fun LockedScreen(price: String?, onBuy: () -> Unit, onCheckAgain: () -> Unit) {
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            Modifier
                .fillMaxSize()
                .safeDrawingPadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 32.dp, vertical = 48.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                stringResource(R.string.app_name),
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.height(24.dp))
            Text(
                stringResource(R.string.locked_title),
                style = MaterialTheme.typography.headlineSmall,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(16.dp))
            Text(stringResource(R.string.locked_text), textAlign = TextAlign.Center)
            Spacer(Modifier.height(32.dp))
            Button(onClick = onBuy, modifier = Modifier.fillMaxWidth()) { Text(buyLabel(price)) }
            Spacer(Modifier.height(8.dp))
            TextButton(onClick = onCheckAgain) { Text(stringResource(R.string.check_purchase)) }
        }
    }
}
