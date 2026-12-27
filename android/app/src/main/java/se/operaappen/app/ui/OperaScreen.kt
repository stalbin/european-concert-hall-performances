package se.operaappen.app.ui

import android.Manifest
import android.content.ActivityNotFoundException
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import se.operaappen.app.data.Favorites
import se.operaappen.app.data.NEAR_KM
import se.operaappen.app.data.PhoneLocation
import se.operaappen.app.data.ReminderChoice
import se.operaappen.app.data.SavedPerformance
import se.operaappen.app.data.distanceLabel
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.foundation.layout.size
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.Checkbox
import androidx.compose.material3.TriStateCheckbox
import androidx.compose.ui.draw.rotate
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import se.operaappen.app.R
import se.operaappen.app.data.House
import se.operaappen.app.data.Performance
import se.operaappen.app.data.Schedule
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

// Datum formateras på appens språk; mönstret ("EEEE d. MMMM" m.fl.) kommer från strings.xml för varje språk
@Composable
private fun dayFmt(l: Locale, withYear: Boolean) =
    DateTimeFormatter.ofPattern(stringResource(if (withYear) R.string.fmt_day_year else R.string.fmt_day), l)

@Composable
private fun shortFmt(l: Locale, withYear: Boolean) =
    DateTimeFormatter.ofPattern(stringResource(if (withYear) R.string.fmt_short_year else R.string.fmt_short), l)
private fun updatedFmt(l: Locale) = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT).withLocale(l)

@OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)
@Composable
/** [guideRequest] ökar när bruksanvisningen ska öppnas (efter välkomstrutan); den visas överst i (i)-rutan. */
fun OperaScreen(vm: OperaViewModel, initialTab: String = "list", guideRequest: Int = 0) {
    val state by vm.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val saved by vm.favorites.items.collectAsStateWithLifecycle()
    val reminder by vm.favorites.reminder.collectAsStateWithLifecycle()
    var tab by rememberSaveable { mutableStateOf(initialTab) }
    LaunchedEffect(initialTab) { tab = initialTab }
    val snackbar = remember { SnackbarHostState() }
    var showHouses by rememberSaveable { mutableStateOf(false) }
    var showAbout by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(guideRequest) { if (guideRequest > 0) showAbout = true }
    var showDate by rememberSaveable { mutableStateOf(false) }
    var searchOpen by rememberSaveable { mutableStateOf(false) }
    val listState = rememberLazyListState()

    LaunchedEffect(state.error, state.schedule != null) {
        val err = state.error
        if (err != null && state.schedule != null) {
            snackbar.showSnackbar(context.getString(errorText(err)))
            vm.dismissError()
        }
    }

    val lang = currentLocale().language

    // Tryck på kortet: föreställningens egen sida hos operahuset (info), annars biljettsidan, annars husets webbplats.
    // Biljettknappen: biljettsidan i första hand.
    fun open(p: Performance, tickets: Boolean) {
        val info = p.urlFor(lang)
        val web = state.schedule?.houseById?.get(p.houseId)?.web.orEmpty()
        val link = if (tickets) p.ticketUrl.ifBlank { info }.ifBlank { web } else info.ifBlank { p.ticketUrl }.ifBlank { web }
        if (link.isBlank()) return
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(link)))
        } catch (_: ActivityNotFoundException) {
        }
    }

    // Behörigheter: position för Nära mig, notiser för påminnelser (Android 13+). Frågas först när de behövs.
    val locationPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { r ->
        if (r.values.any { it }) vm.toggleNear(true) else vm.setLocationDenied()
    }
    val notificationPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
    val onNearMe = {
        if (state.near != null || state.locating || PhoneLocation.allowed(context)) vm.toggleNear(true)
        else locationPermission.launch(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION))
    }
    val savedIds = remember(saved) { saved.map { it.id }.toSet() }
    val onStar: (Performance) -> Unit = { p ->
        val adding = p.id !in savedIds
        vm.favorites.toggle(p, state.schedule?.houseById?.get(p.houseId), lang)
        if (adding && Build.VERSION.SDK_INT >= 33 && !Favorites.canNotify(context) && reminder != ReminderChoice.OFF) {
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }
    val card: @Composable (Performance, Double?, Boolean) -> Unit = { p, dist, showDate ->
        PerformanceCard(p, state.schedule?.houseById?.get(p.houseId), lang, state.texts[p.url] ?: state.texts[p.urlFor(lang)],
            ::open, saved = p.id in savedIds, onStar = { onStar(p) }, distance = dist, showDate = showDate)
    }

    Scaffold(
        bottomBar = {
            NavigationBar {
                NavigationBarItem(selected = tab == "list", onClick = { tab = "list" },
                    icon = { Icon(Icons.AutoMirrored.Filled.List, null) }, label = { Text(stringResource(R.string.tab_list)) })
                NavigationBarItem(selected = tab == "map", onClick = { tab = "map" },
                    icon = { Icon(painterResource(R.drawable.ic_map), null) }, label = { Text(stringResource(R.string.tab_map)) })
                val upcoming = remember(saved) { vm.favorites.upcoming().size }
                NavigationBarItem(selected = tab == "saved", onClick = { tab = "saved" },
                    icon = { BadgedBox(badge = { if (upcoming > 0) Badge { Text("$upcoming") } }) { Icon(Icons.Default.Star, null) } },
                    label = { Text(stringResource(R.string.tab_saved)) })
            }
        },
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.app_name), fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                actions = {
                    IconButton(onClick = {
                        if (searchOpen) vm.setQuery("")
                        searchOpen = !searchOpen
                    }) {
                        Icon(
                            if (searchOpen) Icons.Default.Close else Icons.Default.Search,
                            contentDescription = stringResource(if (searchOpen) R.string.cd_search_close else R.string.cd_search_open),
                        )
                    }
                    IconButton(onClick = { showAbout = true }) {
                        Icon(Icons.Default.Info, contentDescription = stringResource(R.string.cd_about))
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary,
                    actionIconContentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        if (tab == "map") {
            Box(Modifier.padding(padding).fillMaxSize()) {
                MapScreen(state, state.near, state.locating, onNearMe = onNearMe) { p, d -> card(p, d, true) }
            }
            return@Scaffold
        }
        if (tab == "saved") {
            Box(Modifier.padding(padding).fillMaxSize()) {
                SavedScreen(vm.favorites, saved, reminder) { p -> card(p, state.near?.let { state.distance(p, it) }, true) }
            }
            return@Scaffold
        }
        Column(Modifier.padding(padding).fillMaxSize()) {
            val schedule = state.schedule
            when {
                schedule == null && state.loading -> Centered { CircularProgressIndicator() }
                schedule == null -> Centered {
                    Text(stringResource(state.error?.let { errorText(it) } ?: R.string.no_performances), Modifier.padding(24.dp))
                    TextButton(onClick = { vm.refresh() }) { Text(stringResource(R.string.retry)) }
                }
                else -> {
                    if (searchOpen) SearchField(state.query, busy = state.filtering && state.filteringFrom == "query", onChange = vm::setQuery)
                    if (state.near == null) CityDateRow(state, onCity = vm::setCity, onDateClick = { showDate = true })
                    FilterRow(
                        schedule = schedule,
                        state = state,
                        onHousesClick = { showHouses = true },
                        onGenre = vm::toggleGenre,
                        onNearMe = onNearMe,
                    )
                    if (state.locationDenied) Text(stringResource(R.string.location_denied),
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 16.dp))
                    // Tunn rad som visar att listan räknas om (efter ort, sökning eller filter)
                    if (state.filtering) LinearProgressIndicator(Modifier.fillMaxWidth().height(2.dp))
                    else Spacer(Modifier.height(2.dp))
                    PullToRefreshBox(
                        isRefreshing = state.refreshing,
                        onRefresh = { vm.refresh() },
                        modifier = Modifier.fillMaxSize(),
                    ) {
                        PerformanceList(
                            schedule = schedule,
                            texts = state.texts,
                            perfs = state.visible,
                            listStateKey = listOf(state.selectedHouses, state.selectedGenres, state.city, state.fromDate, state.near),
                            listState = listState,
                            hasFilters = state.hasFilters,
                            onClear = { vm.clearFilters() },
                            near = state.near != null,
                            card = { p -> card(p, state.distance(p), false) },
                        )
                    }
                }
            }
        }
    }

    val schedule = state.schedule
    if (showHouses && schedule != null) {
        ModalBottomSheet(onDismissRequest = { showHouses = false }) {
            HouseSheet(schedule.houses, state.selectedHouses, vm::toggleHouse, vm::setHouses)
        }
    }
    if (showAbout) {
        AboutDialog(schedule, onDismiss = { showAbout = false })
    }
    if (showDate) {
        FromDateDialog(
            current = state.fromDate,
            onPick = { vm.setFromDate(it); showDate = false },
            onDismiss = { showDate = false },
        )
    }
}

@Composable
private fun CityDateRow(state: UiState, onCity: (String) -> Unit, onDateClick: () -> Unit) {
    val focus = LocalFocusManager.current
    val today = LocalDate.now()
    val locale = currentLocale()
    val dateLabel = state.fromDate?.let {
        stringResource(R.string.from_date, shortFmt(locale, it.year != today.year).format(it))
    } ?: stringResource(R.string.from_today)
    Row(
        Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        OutlinedTextField(
            value = state.city,
            onValueChange = onCity,
            modifier = Modifier.weight(1f),
            placeholder = { Text(stringResource(R.string.city_placeholder)) },
            leadingIcon = { Icon(Icons.Default.Place, contentDescription = null) },
            trailingIcon = {
                when {
                    // Snurrande hjul medan listan räknas om för den nya orten
                    state.filtering && (state.filteringFrom == "city" || state.filteringFrom == "all") -> BusyWheel(22)
                    state.city.isNotEmpty() -> IconButton(onClick = { onCity(""); focus.clearFocus() }) {
                        Icon(Icons.Default.Clear, contentDescription = stringResource(R.string.cd_all_cities))
                    }
                }
            },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
            shape = RoundedCornerShape(28.dp),
        )
        OutlinedButton(
            onClick = onDateClick,
            modifier = Modifier.height(56.dp),
            contentPadding = PaddingValues(horizontal = 14.dp),
            colors = if (state.fromDate != null) ButtonDefaults.outlinedButtonColors(
                containerColor = MaterialTheme.colorScheme.secondaryContainer,
            ) else ButtonDefaults.outlinedButtonColors(),
        ) {
            if (state.filtering && state.filteringFrom == "date") BusyWheel(18)
            else Icon(Icons.Default.DateRange, contentDescription = null, modifier = Modifier.width(18.dp))
            Spacer(Modifier.width(6.dp))
            Text(dateLabel, maxLines = 1)
        }
    }
    // Förslag på orter medan man skriver
    val typed = state.city.trim()
    val uiLang = currentLocale().language
    val suggestions = remember(typed, state.schedule, uiLang) {
        if (typed.isEmpty()) emptyList()
        else {
            val t = typed.foldAccents()
            state.knownCities.map { cityLabel(it, uiLang) }.distinct().filter { label ->
                label.foldAccents() != t &&
                    (label.foldAccents().contains(t) || cityVariants(label).any { it.startsWith(t) })
            }.sorted().take(8)
        }
    }
    if (suggestions.isNotEmpty()) {
        LazyRow(
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(suggestions) { c ->
                SuggestionChip(onClick = { onCity(c); focus.clearFocus() }, label = { Text(c) })
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FromDateDialog(current: LocalDate?, onPick: (LocalDate?) -> Unit, onDismiss: () -> Unit) {
    val today = LocalDate.now()
    val todayUtc = today.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
    val pickerState = rememberDatePickerState(
        initialSelectedDateMillis = (current ?: today).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long) = utcTimeMillis >= todayUtc
            override fun isSelectableYear(year: Int) = year >= today.year
        },
    )
    DatePickerDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            TextButton(onClick = {
                val ms = pickerState.selectedDateMillis
                onPick(ms?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate() })
            }) { Text(stringResource(R.string.date_show)) }
        },
        dismissButton = {
            TextButton(onClick = { onPick(null) }) { Text(stringResource(R.string.from_today)) }
        },
    ) {
        DatePicker(state = pickerState, title = {
            Text(stringResource(R.string.date_title), Modifier.padding(start = 24.dp, end = 12.dp, top = 16.dp))
        })
    }
}

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) { content() }
}

/** Litet snurrande hjul som visas i den valruta vars ändring räknas fram. */
@Composable
private fun BusyWheel(size: Int = 20) {
    CircularProgressIndicator(Modifier.size(size.dp), strokeWidth = 2.dp)
}

@Composable
private fun SearchField(query: String, busy: Boolean, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = query,
        onValueChange = onChange,
        modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 12.dp),
        placeholder = { Text(stringResource(R.string.search_placeholder)) },
        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
        trailingIcon = {
            when {
                busy -> BusyWheel(22)
                query.isNotEmpty() -> IconButton(onClick = { onChange("") }) {
                    Icon(Icons.Default.Clear, contentDescription = stringResource(R.string.cd_clear_search))
                }
            }
        },
        singleLine = true,
        shape = RoundedCornerShape(28.dp),
    )
}

@Composable
private fun FilterRow(
    schedule: Schedule,
    state: UiState,
    onHousesClick: () -> Unit,
    onGenre: (String) -> Unit,
    onNearMe: () -> Unit,
) {
    val houseLabel = when (state.selectedHouses.size) {
        0 -> stringResource(R.string.all_houses)
        1 -> schedule.houseById[state.selectedHouses.first()]?.nameFor(currentLocale().language)
            ?: pluralStringResource(R.plurals.n_houses, 1, 1)
        else -> pluralStringResource(R.plurals.n_houses, state.selectedHouses.size, state.selectedHouses.size)
    }
    LazyRow(
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item {
            FilterChip(
                selected = state.near != null, onClick = onNearMe,
                label = { Text(stringResource(if (state.locating) R.string.locating else R.string.near_me)) },
                leadingIcon = {
                    if (state.filtering && state.filteringFrom == "near") BusyWheel(16)
                    else Icon(Icons.Default.LocationOn, null, Modifier.size(18.dp))
                },
            )
        }
        item {
            FilterChip(
                selected = state.selectedHouses.isNotEmpty(),
                onClick = onHousesClick,
                label = { Text(houseLabel) },
                trailingIcon = {
                    if (state.filtering && state.filteringFrom == "houses") BusyWheel(16)
                    else Icon(Icons.Default.ArrowDropDown, contentDescription = null, modifier = Modifier.width(18.dp))
                },
            )
        }
        items(schedule.genres) { g ->
            FilterChip(
                selected = g in state.selectedGenres,
                onClick = { onGenre(g) },
                label = { Text(genreLabel(g)) },
                leadingIcon = if (state.filtering && state.filteringFrom == "genre:$g") ({ BusyWheel(16) }) else null,
                colors = FilterChipDefaults.filterChipColors(
                    selectedContainerColor = MaterialTheme.colorScheme.secondaryContainer,
                ),
            )
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun PerformanceList(
    schedule: Schedule,
    texts: Map<String, String>,
    perfs: List<Performance>,
    listStateKey: Any,
    listState: androidx.compose.foundation.lazy.LazyListState,
    hasFilters: Boolean,
    onClear: () -> Unit,
    near: Boolean,
    card: @Composable (Performance) -> Unit,
) {
    LaunchedEffect(listStateKey) { listState.scrollToItem(0) }
    val byDay = remember(perfs) { perfs.groupBy { it.date } }
    val today = LocalDate.now()
    val lang = currentLocale().language

    LazyColumn(state = listState, modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        if (near && perfs.isNotEmpty()) {
            item {
                val count = pluralStringResource(R.plurals.n_performances, perfs.size, perfs.size)
                Text(stringResource(R.string.within_km, count, NEAR_KM), style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp))
            }
        }
        if (perfs.isEmpty()) {
            item {
                Column(Modifier.fillMaxWidth().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(stringResource(R.string.nothing_matches), style = MaterialTheme.typography.bodyLarge)
                    if (hasFilters) TextButton(onClick = onClear) { Text(stringResource(R.string.show_all)) }
                }
            }
        }
        byDay.forEach { (day, list) ->
            stickyHeader(key = "h$day") { DayHeader(day, today) }
            items(list, key = { it.id }) { p -> card(p) }
        }
        item { Footer(schedule) }
    }
}

@Composable
private fun DayHeader(day: LocalDate, today: LocalDate) {
    val locale = currentLocale()
    val text = when (day) {
        today -> stringResource(R.string.today)
        today.plusDays(1) -> stringResource(R.string.tomorrow)
        else -> dayFmt(locale, day.year != today.year).format(day).replaceFirstChar { it.titlecase(locale) }
    }
    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxWidth()) {
        Text(
            text,
            modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 6.dp),
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            fontWeight = FontWeight.Bold,
        )
    }
}

@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
private fun PerformanceCard(
    p: Performance, house: House?, lang: String, text: String?, onOpen: (Performance, Boolean) -> Unit,
    saved: Boolean, onStar: () -> Unit, distance: Double? = null, showDate: Boolean = false,
) {
    val dimmed = p.status == "installt"
    // "Läs mer" fäller ut sidans korta beskrivning i kortet; "Hemsida" öppnar föreställningens sida
    var expanded by rememberSaveable(p.id) { mutableStateOf(false) }
    val title = p.titleFor(lang)
    val venue = p.venueFor(lang)
    ElevatedCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 4.dp)
            .clickable { if (text != null) expanded = !expanded else onOpen(p, false) },
    ) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.Top) {
            // Klockslaget i husets lokala tid. Ligger huset i en annan tidszon än telefonen står tidszonen under
            // (GMT, BST, WET, EET …). 12- eller 24-timmarsklocka följer telefonens inställning.
            val use24h = android.text.format.DateFormat.is24HourFormat(LocalContext.current)
            Column(Modifier.width(if (use24h) 56.dp else 72.dp)) {
                Text(
                    if (p.time.isBlank()) "–" else formatTime(p.time, use24h),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.primary,
                    maxLines = 1,
                )
                val code = house?.let { zoneCode(it.tz, p.date, p.time) }.orEmpty()
                if (code.isNotEmpty()) {
                    Text(code, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Column(Modifier.weight(1f)) {
                if (showDate) Text(dayText(p.date), style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
                Row(verticalAlignment = Alignment.Top) {
                    Text(
                        title,
                        style = MaterialTheme.typography.titleMedium,
                        fontStyle = if (dimmed) FontStyle.Italic else FontStyle.Normal,
                        color = if (dimmed) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f),
                    )
                    IconButton(onClick = onStar, modifier = Modifier.size(36.dp)) {
                        Icon(painterResource(if (saved) R.drawable.ic_star else R.drawable.ic_star_outline),
                            contentDescription = stringResource(if (saved) R.string.unsave else R.string.save),
                            tint = if (saved) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                val houseName = house?.nameWithCity(lang, cityLabel(house.city, lang))
                val where = listOfNotNull(
                    houseName,
                    venue.takeIf { it.isNotBlank() && it != house?.name && it != house?.nameFor(lang) },
                    p.city.takeIf { it.isNotBlank() && it != house?.city && venue.contains(it).not() }?.let { cityLabel(it, lang) },
                ).joinToString(" · ")
                if (where.isNotBlank()) {
                    Text(where, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (distance != null) Text(distanceLabel(distance, currentLocale()), style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(4.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Tag(genreLabel(p.genre), MaterialTheme.colorScheme.secondaryContainer, MaterialTheme.colorScheme.onSecondaryContainer)
                    if (p.note.isNotBlank()) Tag(noteLabel(p.note), MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
                    when (p.status) {
                        "utsalt" -> Tag(stringResource(R.string.status_sold_out), MaterialTheme.colorScheme.surfaceVariant, MaterialTheme.colorScheme.onSurfaceVariant)
                        "installt" -> Tag(stringResource(R.string.status_cancelled), MaterialTheme.colorScheme.errorContainer, MaterialTheme.colorScheme.onErrorContainer)
                        "fa-biljetter" -> Tag(stringResource(R.string.status_few_left), MaterialTheme.colorScheme.tertiaryContainer, MaterialTheme.colorScheme.onTertiaryContainer)
                    }
                }
                if (text != null && expanded) {
                    Spacer(Modifier.height(6.dp))
                    Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
                }
                Spacer(Modifier.height(2.dp))
                val info = p.urlFor(lang)
                androidx.compose.foundation.layout.FlowRow(Modifier.fillMaxWidth()) {
                    if (text != null) {
                        TextButton(onClick = { expanded = !expanded }) {
                            Text(stringResource(if (expanded) R.string.show_less else R.string.read_more))
                        }
                    }
                    // Lägg till i kalendern (öppnar t.ex. Google Kalender med en ifylld händelse)
                    if (p.status != "installt") {
                        val context = LocalContext.current
                        IconButton(onClick = { addToCalendar(context, p, house, lang) }) {
                            Icon(Icons.Filled.DateRange, contentDescription = stringResource(R.string.add_to_calendar),
                                tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                    if (p.ticketUrl.isNotBlank() && p.ticketUrl != info && p.status != "installt" && p.status != "utsalt") {
                        TextButton(onClick = { onOpen(p, true) }) { Text(stringResource(R.string.tickets)) }
                    }
                    TextButton(onClick = { onOpen(p, false) }) { Text(stringResource(R.string.website)) }
                }
            }
        }
    }
}

@Composable
private fun Tag(text: String, bg: androidx.compose.ui.graphics.Color, fg: androidx.compose.ui.graphics.Color) {
    Surface(color = bg, contentColor = fg, shape = RoundedCornerShape(6.dp)) {
        Text(text, Modifier.padding(horizontal = 8.dp, vertical = 2.dp), style = MaterialTheme.typography.labelMedium, maxLines = 1)
    }
}

@Composable
private fun Footer(schedule: Schedule) {
    Column(Modifier.padding(24.dp)) {
        Text(
            stringResource(R.string.coverage_note),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.primary,
        )
        Spacer(Modifier.height(8.dp))
        Text(
            stringResource(R.string.footer, formatUpdated(schedule.generated, currentLocale()) ?: stringResource(R.string.unknown)),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

private fun formatUpdated(iso: String, locale: Locale): String? =
    runCatching { updatedFmt(locale).format(OffsetDateTime.parse(iso)) }.getOrNull()

private fun errorText(e: LoadError): Int = when (e) {
    LoadError.NO_DATA -> R.string.error_no_data
    LoadError.OFFLINE -> R.string.error_offline
}

@Composable
private fun HouseSheet(
    houses: List<House>,
    selected: Set<String>,
    onToggle: (String) -> Unit,
    onSetMany: (Collection<String>, Boolean) -> Unit,
) {
    val locale = currentLocale()
    var expanded by remember { mutableStateOf(setOf<String>()) }
    // Hus utan aktuella föreställningar visas inte (de finns kvar i datafilen och dyker upp när de har något)
    val byCountry = remember(houses, locale) {
        houses.filter { it.count > 0 }.groupBy { it.country }.toList().sortedBy { (c, _) -> countryName(c, locale) }
    }
    Column(Modifier.verticalScroll(rememberScrollState()).navigationBarsPadding().padding(bottom = 16.dp)) {
        Text(
            stringResource(R.string.choose_houses),
            modifier = Modifier.padding(horizontal = 24.dp, vertical = 8.dp),
            style = MaterialTheme.typography.titleLarge,
        )
        Text(
            if (selected.isEmpty()) stringResource(R.string.none_selected_hint)
            else pluralStringResource(R.plurals.n_selected, selected.size, selected.size),
            modifier = Modifier.padding(horizontal = 24.dp),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            stringResource(R.string.coverage_note),
            modifier = Modifier.padding(start = 24.dp, end = 24.dp, top = 6.dp),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.primary,
        )
        Spacer(Modifier.height(8.dp))
        byCountry.forEach { (country, list) ->
            val ids = list.map { it.id }
            val n = ids.count { it in selected }
            val open = country in expanded || (n in 1 until ids.size)
            val toggleState = when (n) {
                0 -> androidx.compose.ui.state.ToggleableState.Off
                ids.size -> androidx.compose.ui.state.ToggleableState.On
                else -> androidx.compose.ui.state.ToggleableState.Indeterminate
            }
            Row(
                Modifier.fillMaxWidth()
                    .clickable { expanded = if (country in expanded) expanded - country else expanded + country }
                    .padding(horizontal = 12.dp, vertical = 2.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                TriStateCheckbox(state = toggleState, onClick = { onSetMany(ids, n < ids.size) })
                Text(
                    countryLabel(country),
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    "${list.sumOf { it.count }}",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Icon(
                    Icons.Filled.ArrowDropDown,
                    contentDescription = null,
                    modifier = Modifier.padding(start = 4.dp, end = 8.dp).rotate(if (open) 180f else 0f),
                )
            }
            if (open) list.forEach { h -> HouseRow(h, h.id in selected, onToggle) }
        }
    }
}


@Composable
private fun HouseRow(h: House, checked: Boolean, onToggle: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable { onToggle(h.id) }.padding(horizontal = 12.dp, vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(checked = checked, onCheckedChange = { onToggle(h.id) })
        Column(Modifier.weight(1f)) {
            Text(h.nameFor(currentLocale().language), style = MaterialTheme.typography.bodyLarge)
            val kind = when (h.season) {
                "sommar", "festival" -> stringResource(R.string.season_summer)
                "projekt" -> stringResource(R.string.season_project)
                "distrikt" -> stringResource(R.string.season_district)
                else -> ""
            }
            val sub = listOf(cityLabel(h.city, currentLocale().language), kind).filter { it.isNotBlank() }.joinToString(" · ")
            Text(sub, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Text(
            if (h.count == 0) stringResource(R.string.none_right_now) else "${h.count}",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(end = 12.dp),
        )
    }
}

private val GUIDE = listOf(
    R.string.guide_h1 to R.string.guide_t1, R.string.guide_h2 to R.string.guide_t2, R.string.guide_h3 to R.string.guide_t3,
    R.string.guide_h4 to R.string.guide_t4, R.string.guide_h5 to R.string.guide_t5, R.string.guide_h6 to R.string.guide_t6,
)

@Composable
private fun AboutDialog(schedule: Schedule?, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.close)) } },
        title = { Text(stringResource(R.string.guide_title)) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                // Bruksanvisningen (gen_strings_guide.py) överst, sedan "Om appen"
                GUIDE.forEach { (h, t) ->
                    Text(stringResource(h), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                    Spacer(Modifier.height(2.dp))
                    Text(stringResource(t), style = MaterialTheme.typography.bodyMedium)
                    Spacer(Modifier.height(12.dp))
                }
                HorizontalDivider()
                Spacer(Modifier.height(12.dp))
                Text(stringResource(R.string.about_title), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(4.dp))
                Text(stringResource(R.string.about_text))
                Spacer(Modifier.height(8.dp))
                Text(stringResource(R.string.coverage_note), color = MaterialTheme.colorScheme.primary)
                Spacer(Modifier.height(8.dp))
                Text(stringResource(R.string.unreachable_note), style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(8.dp))
                Text(stringResource(R.string.about_features), style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(6.dp))
                val ctx = LocalContext.current
                Text(
                    stringResource(R.string.about_osm),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.clickable {
                        runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright"))) }
                    },
                )
                if (schedule != null) {
                    Spacer(Modifier.height(12.dp))
                    HorizontalDivider()
                    Spacer(Modifier.height(8.dp))
                    val active = schedule.houses.filter { it.count > 0 }
                    val countries = active.map { it.country }.distinct().size
                    Text(
                        pluralStringResource(R.plurals.n_houses, active.size, active.size) + " · " +
                            pluralStringResource(R.plurals.n_countries, countries, countries) + " · " +
                            pluralStringResource(R.plurals.n_performances, schedule.performances.size, schedule.performances.size),
                        style = MaterialTheme.typography.bodySmall,
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(
                        stringResource(R.string.updated, formatUpdated(schedule.generated, currentLocale()) ?: stringResource(R.string.unknown)),
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }
        },
    )
}

/** "Idag", "Imorgon" eller datumet med veckodag. */
@Composable
private fun dayText(day: LocalDate): String {
    val locale = currentLocale()
    val today = LocalDate.now()
    return when (day) {
        today -> stringResource(R.string.today)
        today.plusDays(1) -> stringResource(R.string.tomorrow)
        else -> dayFmt(locale, day.year != today.year).format(day).replaceFirstChar { it.titlecase(locale) }
    }
}

/** Sparade föreställningar med val av påminnelse. */
@Composable
private fun SavedScreen(
    favorites: Favorites, saved: List<SavedPerformance>, reminder: ReminderChoice,
    card: @Composable (Performance) -> Unit,
) {
    val context = LocalContext.current
    val upcoming = remember(saved) { favorites.upcoming() }
    val past = remember(saved) { favorites.past() }
    val lang = currentLocale().language
    var menu by remember { mutableStateOf(false) }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        item {
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.reminder), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Box {
                        OutlinedButton(onClick = { menu = true }) { Text(stringResource(reminder.label)) }
                        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                            ReminderChoice.entries.forEach { r ->
                                DropdownMenuItem(text = { Text(stringResource(r.label)) },
                                    onClick = { favorites.setReminder(r); menu = false })
                            }
                        }
                    }
                }
                if (reminder != ReminderChoice.OFF && !Favorites.canNotify(context)) {
                    TextButton(onClick = {
                        runCatching {
                            context.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                                .putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName))
                        }
                    }) { Text(stringResource(R.string.notifications_off)) }
                }
                Text(stringResource(R.string.saved_help), style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        if (upcoming.isEmpty()) {
            item {
                Column(Modifier.fillMaxWidth().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(painterResource(R.drawable.ic_star_outline), null, Modifier.size(40.dp), tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.height(8.dp))
                    Text(stringResource(R.string.saved_empty_title), style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(R.string.saved_empty_text), style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
                }
            }
        } else {
            item { SectionTitle(stringResource(R.string.saved_upcoming)) }
            items(upcoming, key = { "u" + it.id }) { s -> card(s.performance) }
        }
        if (past.isNotEmpty()) {
            item {
                Row(Modifier.padding(start = 16.dp, end = 8.dp, top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.saved_past), style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.primary, modifier = Modifier.weight(1f))
                    TextButton(onClick = { favorites.removePast() }) { Text(stringResource(R.string.saved_clear_past)) }
                }
            }
            items(past, key = { "p" + it.id }) { s ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(s.performance.titleFor(lang), style = MaterialTheme.typography.bodyMedium, maxLines = 1,
                            overflow = TextOverflow.Ellipsis)
                        Text(listOf(dayText(s.performance.date), s.houseName).filter { it.isNotBlank() }.joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TextButton(onClick = { favorites.remove(s.id) }) { Text(stringResource(R.string.remove)) }
                }
            }
        }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(text, Modifier.padding(horizontal = 16.dp, vertical = 6.dp), style = MaterialTheme.typography.titleSmall,
        color = MaterialTheme.colorScheme.primary)
}
