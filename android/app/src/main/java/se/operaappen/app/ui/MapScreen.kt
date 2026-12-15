package se.operaappen.app.ui

import android.graphics.PointF
import android.location.Location
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import org.maplibre.android.MapLibre
import org.maplibre.android.camera.CameraUpdateFactory
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.geometry.LatLngBounds
import org.maplibre.android.maps.MapLibreMap
import org.maplibre.android.maps.MapView
import org.maplibre.android.maps.Style
import org.maplibre.android.style.expressions.Expression
import org.maplibre.android.style.layers.CircleLayer
import org.maplibre.android.style.layers.PropertyFactory
import org.maplibre.android.style.layers.SymbolLayer
import org.maplibre.android.style.sources.GeoJsonOptions
import org.maplibre.android.style.sources.GeoJsonSource
import org.maplibre.geojson.Feature
import org.maplibre.geojson.FeatureCollection
import org.maplibre.geojson.Point
import se.operaappen.app.R
import se.operaappen.app.data.House
import se.operaappen.app.data.Performance
import se.operaappen.app.data.Schedule
import se.operaappen.app.data.km

/** Kartbilder från OpenFreeMap: gratis, utan nyckel, byggda på OpenStreetMap. */
private const val STYLE = "https://tiles.openfreemap.org/styles/liberty"
private const val SOURCE = "operahus"
private val EUROPE = LatLng(50.0, 14.0)

/** Ett konserthus med de konserter som filtren visar. */
data class MapPlace(val house: House, val lat: Double, val lon: Double, val events: List<Performance>) {
    val key: String get() = house.id
}

fun places(schedule: Schedule?, events: List<Performance>): List<MapPlace> {
    val s = schedule ?: return emptyList()
    return events.mapNotNull { p -> s.houseById[p.houseId]?.takeIf { it.lat != null && it.lon != null && p.atHouse(it) }?.let { it to p } }
        .groupBy({ it.first.id }, { it.second })
        .mapNotNull { (id, list) ->
            val h = s.houseById[id] ?: return@mapNotNull null
            MapPlace(h, h.lat!!, h.lon!!, list)
        }
}

/**
 * Kartan: en punkt per konserthus med konserter i filtren, ihopslagna i kluster när man zoomar ut.
 * Tryck på ett kluster för att zooma in, på ett hus för dess föreställningar.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MapScreen(
    state: UiState,
    location: Location?,
    locating: Boolean,
    onNearMe: () -> Unit,
    card: @Composable (Performance, Double?) -> Unit,
) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val all = remember(state.schedule, state.visible) { places(state.schedule, state.visible) }
    var selected by remember { mutableStateOf<MapPlace?>(null) }
    var map by remember { mutableStateOf<MapLibreMap?>(null) }
    var style by remember { mutableStateOf<Style?>(null) }

    val mapView = remember {
        MapLibre.getInstance(context)
        MapView(context).apply { onCreate(null) }
    }
    DisposableEffect(lifecycle) {
        val obs = LifecycleEventObserver { _, e ->
            when (e) {
                Lifecycle.Event.ON_START -> mapView.onStart()
                Lifecycle.Event.ON_RESUME -> mapView.onResume()
                Lifecycle.Event.ON_PAUSE -> mapView.onPause()
                Lifecycle.Event.ON_STOP -> mapView.onStop()
                else -> {}
            }
        }
        lifecycle.addObserver(obs)
        if (lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) mapView.onStart()
        if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) mapView.onResume()
        onDispose {
            lifecycle.removeObserver(obs)
            mapView.onPause(); mapView.onStop(); mapView.onDestroy()
        }
    }
    LaunchedEffect(mapView) {
        mapView.getMapAsync { m ->
            map = m
            m.uiSettings.isRotateGesturesEnabled = false
            m.uiSettings.isTiltGesturesEnabled = false
            m.moveCamera(CameraUpdateFactory.newLatLngZoom(EUROPE, 2.8))
            m.setStyle(Style.Builder().fromUri(STYLE)) { s -> style = s }
            m.addOnMapClickListener { ll ->
                val pt: PointF = m.projection.toScreenLocation(ll)
                val f = m.queryRenderedFeatures(pt, "kluster", "platser").firstOrNull() ?: return@addOnMapClickListener false
                if (f.hasProperty("point_count")) {
                    m.animateCamera(CameraUpdateFactory.newLatLngZoom(ll, m.cameraPosition.zoom + 2))
                } else {
                    selected = currentPlaces.firstOrNull { it.key == f.getStringProperty("key") }
                }
                true
            }
        }
    }

    // Punkterna läggs om när filtren ändras
    LaunchedEffect(style, all) {
        val s = style ?: return@LaunchedEffect
        currentPlaces = all
        val fc = FeatureCollection.fromFeatures(all.map { p ->
            Feature.fromGeometry(Point.fromLngLat(p.lon, p.lat)).apply {
                addStringProperty("key", p.key)
                addBooleanProperty("approx", p.house.approx)
            }
        })
        val src = s.getSourceAs<GeoJsonSource>(SOURCE)
        if (src != null) {
            src.setGeoJson(fc)
        } else {
            s.addSource(GeoJsonSource(SOURCE, fc, GeoJsonOptions().withCluster(true).withClusterRadius(45).withClusterMaxZoom(11)))
            s.addLayer(CircleLayer("kluster", SOURCE).withFilter(Expression.has("point_count")).withProperties(
                PropertyFactory.circleColor("#1F3A5F"),
                PropertyFactory.circleRadius(Expression.step(Expression.get("point_count"), Expression.literal(14f),
                    Expression.stop(20, 18f), Expression.stop(100, 24f))),
                PropertyFactory.circleStrokeColor("#F2C6A0"), PropertyFactory.circleStrokeWidth(2f),
            ))
            s.addLayer(SymbolLayer("kluster-antal", SOURCE).withFilter(Expression.has("point_count")).withProperties(
                PropertyFactory.textField(Expression.toString(Expression.get("point_count_abbreviated"))),
                PropertyFactory.textColor("#FFFFFF"), PropertyFactory.textSize(12f),
                PropertyFactory.textAllowOverlap(true), PropertyFactory.textIgnorePlacement(true),
            ))
            s.addLayer(CircleLayer("platser", SOURCE).withFilter(Expression.not(Expression.has("point_count"))).withProperties(
                PropertyFactory.circleColor(Expression.switchCase(Expression.get("approx"), Expression.color(android.graphics.Color.GRAY),
                    Expression.color(android.graphics.Color.parseColor("#1F3A5F")))),
                PropertyFactory.circleRadius(8f),
                PropertyFactory.circleStrokeColor("#FFFFFF"), PropertyFactory.circleStrokeWidth(2f),
            ))
        }
        // Valda hus, ort eller Nära mig: visa alla deras hus; annars hela Europa
        val m = map ?: return@LaunchedEffect
        val narrowed = state.selectedHouses.isNotEmpty() || state.near != null || state.city.isNotBlank()
        if (narrowed && all.size > 1) {
            val b = LatLngBounds.Builder().apply { all.forEach { include(LatLng(it.lat, it.lon)) } }.build()
            m.easeCamera(CameraUpdateFactory.newLatLngBounds(b, 60))
        } else if (narrowed && all.size == 1) {
            m.easeCamera(CameraUpdateFactory.newLatLngZoom(LatLng(all[0].lat, all[0].lon), 11.0))
        } else if (!narrowed) {
            m.easeCamera(CameraUpdateFactory.newLatLngZoom(EUROPE, 2.8))
        }
    }
    LaunchedEffect(location, map) {
        val l = location ?: return@LaunchedEffect
        map?.easeCamera(CameraUpdateFactory.newLatLngZoom(LatLng(l.latitude, l.longitude), 9.0))
    }

    Box(Modifier.fillMaxSize()) {
        AndroidView({ mapView }, Modifier.fillMaxSize())
        Surface(tonalElevation = 3.dp, shadowElevation = 2.dp, modifier = Modifier.fillMaxWidth().align(Alignment.TopCenter)) {
            Row(Modifier.padding(horizontal = 16.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    if (all.isEmpty()) stringResource(R.string.map_none) else stringResource(R.string.map_houses, all.size),
                    style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                Button(onClick = onNearMe, contentPadding = PaddingValues(horizontal = 12.dp)) {
                    Icon(Icons.Default.LocationOn, null, Modifier.size(18.dp))
                    Text(stringResource(if (locating) R.string.locating else R.string.near_me))
                }
            }
        }
        Text(stringResource(R.string.about_osm), style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.align(Alignment.BottomEnd).padding(6.dp))
    }

    selected?.let { p ->
        ModalBottomSheet(onDismissRequest = { selected = null }) {
            Column(Modifier.navigationBarsPadding()) {
                val lang = currentLocale().language
                Text(p.house.nameFor(lang), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(horizontal = 20.dp))
                if (p.house.approx) Text(stringResource(R.string.map_approx, cityLabel(p.house.city, lang)),
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 20.dp))
                Spacer(Modifier.size(6.dp))
                LazyColumn(contentPadding = PaddingValues(bottom = 16.dp)) {
                    items(p.events, key = { it.id }) { c -> card(c, location?.let { p.house.km(it) }) }
                }
            }
        }
    }
}

/** Platserna som visas just nu (för klick på kartan, som anropas utanför Compose). */
private var currentPlaces: List<MapPlace> = emptyList()
