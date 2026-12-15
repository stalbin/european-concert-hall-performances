package se.operaappen.app.data

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.os.Build
import android.os.CancellationSignal
import androidx.core.content.ContextCompat
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

/**
 * Telefonens ungefärliga position för "Nära mig", med telefonens egen platstjänst (inga Google Play-tjänster).
 * Används bara i telefonen för att räkna avstånd till konserthusen och sparas eller skickas aldrig.
 */
object PhoneLocation {
    fun allowed(context: Context) =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    @SuppressLint("MissingPermission")
    suspend fun current(context: Context): Location? {
        if (!allowed(context)) return null
        val lm = context.getSystemService(LocationManager::class.java) ?: return null
        val providers = listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER, LocationManager.PASSIVE_PROVIDER)
            .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        // En färsk position om det går (högst 15 s), annars den senast kända
        val fresh = if (Build.VERSION.SDK_INT >= 30 && providers.isNotEmpty()) withTimeoutOrNull(15_000) {
            suspendCancellableCoroutine<Location?> { cont ->
                val cancel = CancellationSignal()
                cont.invokeOnCancellation { cancel.cancel() }
                lm.getCurrentLocation(providers.first(), cancel, ContextCompat.getMainExecutor(context)) { cont.resume(it) }
            }
        } else null
        return fresh ?: providers.mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }.maxByOrNull { it.time }
    }
}

/** Radien för "Nära mig" (samma som i iPhone-appen och i texterna, se gen_strings_features.py). */
const val NEAR_KM = 50

/** Avstånd i km från en position, null om huset saknar position. */
fun House.km(from: Location): Double? {
    val la = lat ?: return null
    val lo = lon ?: return null
    val r = FloatArray(1)
    Location.distanceBetween(from.latitude, from.longitude, la, lo, r)
    return r[0] / 1000.0
}

/** "< 1 km", "3,4 km", "27 km" med telefonens språk. */
fun distanceLabel(km: Double, locale: java.util.Locale): String = when {
    km < 1 -> "< 1 km"
    km < 10 -> String.format(locale, "%.1f km", km)
    else -> "${Math.round(km)} km"
}
