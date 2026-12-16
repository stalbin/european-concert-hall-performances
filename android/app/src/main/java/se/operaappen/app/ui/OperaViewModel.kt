package se.operaappen.app.ui

import android.app.Application
import android.location.Location
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import se.operaappen.app.data.Favorites
import se.operaappen.app.data.FilterPrefs
import se.operaappen.app.data.NEAR_KM
import se.operaappen.app.data.PhoneLocation
import se.operaappen.app.data.km
import se.operaappen.app.widget.OperaWidget
import se.operaappen.app.data.toLatin
import se.operaappen.app.data.Performance
import se.operaappen.app.data.Repository
import se.operaappen.app.data.Schedule
import java.time.LocalDate

enum class LoadError { NO_DATA, OFFLINE }

data class UiState(
    val schedule: Schedule? = null,
    /** Korta beskrivningar till "Läs mer": föreställningens länk -> text. */
    val texts: Map<String, String> = emptyMap(),
    val loading: Boolean = true,
    val refreshing: Boolean = false,
    val error: LoadError? = null,
    val selectedHouses: Set<String> = emptySet(),   // tom = alla
    val selectedGenres: Set<String> = emptySet(),   // tom = alla
    val query: String = "",
    val city: String = "",                          // ort, tom = alla orter
    val fromDate: LocalDate? = null,                // null = från idag
    /** Föreställningar som matchar filtren; räknas fram i bakgrunden (se OperaViewModel.recompute). */
    val visible: List<Performance> = emptyList(),
    /** true medan listan räknas om – visas som ett snurrande hjul i valrutan som ändrades. */
    val filtering: Boolean = false,
    /** Vilken valruta ändringen kom från: "query", "city", "date", "houses", "genre:<genre>" eller "all". */
    val filteringFrom: String? = null,
    /** Orter som finns i datan, för förslag under ortsrutan. */
    val knownCities: List<String> = emptyList(),
    /** "Nära mig": bara konserter i hus inom NEAR_KM från positionen (ersätter ortfiltret medan det är på) */
    val near: Location? = null,
    val locating: Boolean = false,
    val locationDenied: Boolean = false,
) {
    /** Valt "från"-datum, eller null för "från idag" (som då räknas i varje hus egen tidszon, se filter). */
    val startDate: LocalDate?
        get() = fromDate?.takeIf { it.isAfter(LocalDate.now()) }

    val filterCount: Int get() = selectedHouses.size + selectedGenres.size

    val hasFilters: Boolean
        get() = filterCount > 0 || query.isNotBlank() || city.isNotBlank() || fromDate != null || near != null

    /** Avstånd från positionen (Nära mig, eller `from`) till konsertens hus. */
    fun distance(p: Performance, from: Location? = near): Double? {
        val l = from ?: return null
        val h = schedule?.houseById?.get(p.houseId) ?: return null
        return if (p.atHouse(h)) h.km(l) else null
    }
}

/**
 * Förberedda söksträngar (gemener utan accenter) för varje föreställning. Byggs en gång per datafil i bakgrunden,
 * så att ortsrutan och sökningen inte behöver normalisera tusentals texter vid varje knapptryckning.
 */
private class SearchIndex(s: Schedule) {
    val city = HashMap<String, String>()          // föreställningens id -> ort/spelplatser (vikta)
    val houseCity = HashMap<String, String>()     // husets id -> husets ort (vikt)
    val onTour = HashSet<String>()
    val text = HashMap<String, String>()          // id -> titel, översättningar, translitterering, hus, plats, ort
    val knownCities: List<String>

    init {
        s.houses.forEach { h -> houseCity[h.id] = h.city.foldAccents() }
        for (p in s.performances) {
            city[p.id] = (listOf(p.city, p.venue) + p.venues.values).joinToString("\u0000") { it.foldAccents() }
            if ("turne" in p.venue.foldAccents()) onTour += p.id
            val h = s.houseById[p.houseId]
            text[p.id] = (listOf(p.title, toLatin(p.title), toLatin(p.title, "en"), p.venue, p.city) + p.titles.values +
                listOfNotNull(h?.name, h?.name?.let { toLatin(it) }) + (h?.names?.values ?: emptyList()))
                .joinToString("\u0000") { it.lowercase() }
        }
        knownCities = (s.performances.map { it.city } + s.houses.map { it.city })
            .filter { it.isNotBlank() }.distinct().sorted()
    }

    fun filter(s: Schedule, st: UiState): List<Performance> {
        val start = st.startDate
        // "Från idag" gäller dagens datum där huset ligger: en konsert i Lissabon i kväll visas även för den som
        // redan har passerat midnatt i Helsingfors, och försvinner först när dagen är slut i Lissabon.
        val houseToday = s.houses.associate { it.id to it.today() }
        val fallbackToday = LocalDate.now()
        val q = st.query.trim().lowercase()
        val c = st.city.trim()
        val wanted = if (c.isEmpty() || st.near != null) emptyList() else cityNames(c)
        val nearHouses = st.near?.let { n -> s.houses.filter { (it.km(n) ?: Double.MAX_VALUE) <= NEAR_KM }.map { it.id }.toSet() }
        fun hitCity(p: Performance): Boolean {
            val t = city[p.id].orEmpty()
            if (wanted.any { t.contains(it) }) return true
            // Saknar föreställningen egen ort gäller husets ort – utom för turnéer
            val hc = houseCity[p.houseId].orEmpty()
            return p.city.isBlank() && p.id !in onTour && wanted.any { hc.contains(it) }
        }
        return s.performances.filter { p ->
            !p.date.isBefore(start ?: houseToday[p.houseId] ?: fallbackToday) &&
                (st.selectedHouses.isEmpty() || p.houseId in st.selectedHouses) &&
                (st.selectedGenres.isEmpty() || p.genre in st.selectedGenres) &&
                (c.isEmpty() || st.near != null || hitCity(p)) &&
                (nearHouses == null || (p.houseId in nearHouses && s.houseById[p.houseId]?.let { p.atHouse(it) } == true)) &&
                (q.isEmpty() || text[p.id].orEmpty().contains(q))
        }
    }
}

/** Diakritiska tecken (efter NFD). Måste stå före CITY_ALIASES, som använder foldAccents() när filen laddas. */
private val MARKS = Regex("\\p{Mn}+")

/** Orter med flera namn, så att "Vienna" hittar Wien och "Москва" hittar Moskva. Skrivs utan accenter. */
private val CITY_ALIASES = listOf(
    "helsingfors helsinki", "tammerfors tampere", "nyslott savonlinna", "uleaborg oulu", "vasa vaasa", "abo turku",
    "kobenhavn kopenhamn copenhagen kaupmannahofn kopenhagen copenhague copenaghen kodan kopenhaga копенгаген",
    "goteborg gothenburg", "torshavn thorshavn", "trondheim trondhjem", "reykjavik рейкьявик",
    "wien vienna vienne viena wenen viden wieden becs вена viyana",
    "munchen munich monaco múnich mnichov monachium munih мюнхен",
    "koln cologne colonia keulen kolin kolonia кельн",
    "nurnberg nuremberg norimberga nuremberg norymberga нюрнберг",
    "frankfurt francfort francoforte francfort", "dusseldorf düsseldorf дюссельдорф",
    "zurich zurigo zúrich цюрих", "geneve geneva genf ginevra ginebra genewa женева", "basel bale basilea",
    "praha prague prag praga praag praga прага", "brno brunn",
    "warszawa warsaw warschau varsovie varsavia varsovia varsava varso варшава varsova",
    "krakow cracow krakau cracovie cracovia краков", "wroclaw breslau вроцлав", "gdansk danzig гданьск",
    "bratislava pressburg pozsony братислава", "budapest будапешт budapeszt budapešť",
    "moskva moscow moskau moscou mosca moscu moskou moskwa moszkva москва moskova",
    "sankt-peterburg saint petersburg st petersburg sankt petersburg saint-petersbourg san pietroburgo " +
        "san petersburgo petersburg petrohrad petersburg санкт-петербург петербург",
    "kazan казань", "jekaterinburg yekaterinburg ekaterinburg екатеринбург", "novosibirsk новосибирск",
    "kyiv kiev kijow kyjev київ киев kiew", "lviv lwow lvov lemberg львів львов", "odesa odessa одеса одесса",
    "minsk мінск минск", "chisinau kishinev кишинев",
    "bucuresti bucharest bukarest bucarest bukareszt бухарест", "cluj-napoca cluj klausenburg kolozsvar",
    "sofia sofija софия sofie", "beograd belgrade belgrad belgrado belehrad белград", "zagreb загреб",
    "ljubljana laibach любляна", "athina athens athen athenes atene atenas aten афины atina",
    "istanbul стамбул", "ankara анкара",
    "milano milan mailand milan милан mediolan", "venezia venice venedig venise venecia benatky wenecja венеция",
    "roma rome rom rim rzym рим", "napoli naples neapel napoles neapol неаполь",
    "torino turin turyn турин", "firenze florence florenz florencia florencja флоренция",
    "genova genoa genua genes генуя", "palermo палермо", "verona верона",
    "madrid мадрид", "barcelona барселона", "valencia valència валенсия", "sevilla seville sevilha севилья",
    "lisboa lisbon lissabon lisbonne lizbona лиссабон", "london londres londra londyn лондон londen",
    "bruxelles brussel brussels brussel bruselas bruksela bruxelas брюссель", "antwerpen antwerp anvers amberes",
    "liege luik luttich льеж", "luxembourg luxemburg люксембург", "amsterdam амстердам",
    "tallinn reval таллин", "riga rīga рига", "vilnius wilno vilna вильнюс",
    "paris париж parijs paryz", "lyon lyons лион", "strasbourg strassburg страсбург",
).map { it.split(" ").map { w -> w.foldAccents() } }

/** Ord i ortnamn som är för korta eller allmänna för att söka på ("st" i "St Petersburg" träffade "Stockholm"). */
private val GENERIC_CITY_WORDS = setOf("st", "san", "saint", "sankt", "santa", "nad", "am", "main", "na")

private fun cityNames(typed: String): List<String> {
    val t = typed.foldAccents()
    if (t.length < 3) return listOf(t)
    fun usable(a: String) = a.length >= 4 && a !in GENERIC_CITY_WORDS
    // Gruppen ska matcha på ett riktigt namn: det skrivna är början av ett namn, eller ett namn är början av det skrivna
    val group = CITY_ALIASES.firstOrNull { g ->
        g.any { a -> a !in GENERIC_CITY_WORDS && (a.startsWith(t) || (usable(a) && t.startsWith(a))) }
    }.orEmpty().filter { usable(it) || it == t }
    return (group + cityVariants(typed) + t).distinct()
}

/** Gemener utan accenter, så att "goteborg" hittar Göteborg och "kobenhavn" København. */
internal fun String.foldAccents(): String =
    java.text.Normalizer.normalize(
        lowercase().replace("ø", "o").replace("æ", "ae").replace("ł", "l").replace("ı", "i")
            .replace("đ", "d").replace("ß", "ss").replace("ё", "е"),
        java.text.Normalizer.Form.NFD,
    ).replace(MARKS, "")

class OperaViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = Repository(app)
    private val prefs = FilterPrefs(app)
    val favorites = Favorites.get(app)
    private val lang get() = getApplication<Application>().resources.configuration.locales[0]?.language ?: "en"

    private val _state = MutableStateFlow(
        UiState(selectedHouses = prefs.houses, selectedGenres = prefs.genres, city = prefs.city)
    )
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var index: SearchIndex? = null
    private var indexFor: Schedule? = null
    private var job: Job? = null

    /**
     * Räknar om listan i bakgrunden. Medan man skriver i ort- eller sökrutan väntar den en kort stund,
     * så att inte varje bokstav startar en ny omräkning.
     */
    private fun recompute(from: String? = null, typing: Boolean = false) {
        job?.cancel()
        job = viewModelScope.launch {
            _state.update { it.copy(filtering = true, filteringFrom = from) }
            if (typing) delay(250)
            val st = _state.value
            val s = st.schedule
            val result = withContext(Dispatchers.Default) {
                if (s == null) null else {
                    val idx = index.takeIf { indexFor === s } ?: SearchIndex(s).also { index = it; indexFor = s }
                    idx.filter(s, st) to idx.knownCities
                }
            }
            _state.update {
                it.copy(visible = result?.first ?: emptyList(), knownCities = result?.second ?: emptyList(), filtering = false,
                    filteringFrom = null)
            }
        }
    }

    init {
        viewModelScope.launch {
            val cached = repo.cached()
            _state.update { it.copy(schedule = cached, loading = cached == null, texts = repo.cachedTexts()) }
            recompute()
            refresh(showSpinner = false)
        }
    }

    fun refresh(showSpinner: Boolean = true) {
        viewModelScope.launch {
            if (showSpinner) _state.update { it.copy(refreshing = true) }
            try {
                val fresh = repo.refresh()
                launch { runCatching { repo.refreshTexts() }.onSuccess { t -> _state.update { it.copy(texts = t) } } }
                _state.update { it.copy(schedule = fresh, error = null) }
                recompute()
                favorites.update(fresh, lang)
                OperaWidget.refresh(getApplication())
            } catch (e: Exception) {
                _state.update {
                    it.copy(error = if (it.schedule == null) LoadError.NO_DATA else LoadError.OFFLINE)
                }
            } finally {
                _state.update { it.copy(loading = false, refreshing = false) }
            }
        }
    }

    fun toggleHouse(id: String) {
        _state.update {
            val s = it.selectedHouses.toggle(id)
            prefs.houses = s
            it.copy(selectedHouses = s)
        }
        recompute("houses")
        OperaWidget.refresh(getApplication())
    }

    /** Välj eller avmarkera alla hus i ett land på en gång. */
    fun setHouses(ids: Collection<String>, on: Boolean) {
        _state.update {
            val s = if (on) it.selectedHouses + ids else it.selectedHouses - ids.toSet()
            prefs.houses = s
            it.copy(selectedHouses = s)
        }
        recompute("houses")
        OperaWidget.refresh(getApplication())
    }

    fun toggleGenre(g: String) {
        _state.update {
            val s = it.selectedGenres.toggle(g)
            prefs.genres = s
            it.copy(selectedGenres = s)
        }
        recompute("genre:$g")
    }

    fun clearFilters() {
        prefs.houses = emptySet(); prefs.genres = emptySet(); prefs.city = ""
        _state.update {
            it.copy(selectedHouses = emptySet(), selectedGenres = emptySet(), city = "", fromDate = null, query = "", near = null)
        }
        OperaWidget.refresh(getApplication())
        recompute("all")
    }

    fun setQuery(q: String) {
        _state.update { it.copy(query = q) }
        recompute("query", typing = true)
    }

    fun setCity(c: String) {
        prefs.city = c
        _state.update { it.copy(city = c) }
        recompute("city", typing = true)
    }

    /** null eller dagens datum = från idag. */
    fun setFromDate(d: LocalDate?) {
        _state.update { it.copy(fromDate = d?.takeIf { day -> day.isAfter(LocalDate.now()) }) }
        recompute("date")
    }

    /** Nära mig av/på. `allowed` = användaren har gett appen tillgång till positionen. */
    fun toggleNear(allowed: Boolean) {
        if (_state.value.near != null || _state.value.locating) {
            _state.update { it.copy(near = null, locating = false) }
            recompute("near")
            return
        }
        if (!allowed) {
            _state.update { it.copy(locationDenied = true) }
            return
        }
        _state.update { it.copy(locating = true, locationDenied = false) }
        viewModelScope.launch {
            val l = PhoneLocation.current(getApplication())
            _state.update { it.copy(near = l, locating = false, locationDenied = l == null && it.locationDenied) }
            recompute("near")
            if (l != null) OperaWidget.refresh(getApplication())
        }
    }

    fun setLocationDenied() = _state.update { it.copy(locationDenied = true, locating = false) }

    fun dismissError() = _state.update { it.copy(error = null) }

    private fun Set<String>.toggle(v: String) = if (v in this) this - v else this + v
}
