"""Generell hämtare för operahus som publicerar sina föreställningar i ett
standardformat på webbplatsen. Tre sätt prövas, i den här ordningen:

1. JSON-LD (schema.org Event, TheaterEvent, MusicEvent, DanceEvent ...)
2. Microdata (itemtype="https://schema.org/Event")
3. Kort med <time datetime="..."> och en rubrik eller länk i närheten

Hämtaren börjar på husets kalendersidor ("calendar" i houses.py). Hittas
inga föreställningar där letar den upp kalenderlänkar på startsidan, och som
sista utväg besöker den ett begränsat antal föreställningssidor och letar
efter JSON-LD där.
"""
from __future__ import annotations

import json
import re
import time as _time
from datetime import datetime, date
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from common import Performance, get_text, clean, today_in

EVENT_TYPES = {"event", "theaterevent", "musicevent", "danceevent", "childrensevent", "festival",
               "comedyevent", "screeningevent", "educationevent", "socialevent", "visualartsevent"}

# Ord i länkar/länktexter som tyder på en kalender eller ett spelschema, på många språk
CAL_WORDS = re.compile(
    r"spielplan|kalender|kalendar|calendar|calendrier|calendario|calendari\b|programm|programme|program|"
    r"programación|programmazione|programação|agenda|repertoire|repertoar|repertuar|repertoár|repertório|"
    r"what-?s-?on|whats_on|tickets-and-events|saison|season|stagione|temporada|seizoen|sezon|"
    r"afisha|афиша|playbill|műsor|musor|plakát|kalendarium|vorstellungen|spectacles|takvim|etkinlik|"
    r"raspored|repertoar|програма|программа|розклад",
    re.I,
)
# Länkar som inte är föreställningar
SKIP_LINK = re.compile(
    r"/(login|logout|account|konto|cart|warenkorb|panier|carrello|basket|search|suche|recherche|newsletter|"
    r"presse|press|jobs?|karriere|career|kontakt|contact|impressum|privacy|datenschutz|cookies?|faq|shop|"
    r"gutschein|voucher|gift|abonnement|abo|subscription|donat|spenden|friends|freunde)\b|"
    r"\.(pdf|jpe?g|png|gif|svg|zip|ics)$|^mailto:|^tel:|^javascript:",
    re.I,
)

MAX_DETAIL_PAGES = 30
POLITE_DELAY = 0.4
TIME_BUDGET = 150  # sekunder per hus


# ---------------------------------------------------------------- tolkning

def _types(obj: dict) -> set[str]:
    t = obj.get("@type")
    if isinstance(t, str):
        return {t.lower()}
    if isinstance(t, list):
        return {str(x).lower() for x in t}
    return set()


def _walk(obj):
    """Alla objekt i ett JSON-LD-träd (inkl. @graph, listor och itemListElement)."""
    if isinstance(obj, list):
        for x in obj:
            yield from _walk(x)
    elif isinstance(obj, dict):
        yield obj
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and k not in ("location", "offers", "performer", "organizer", "image"):
                yield from _walk(v)


def jsonld_objects(html: str) -> list[dict]:
    out = []
    for m in re.finditer(r"<script[^>]*type\s*=\s*['\"]?application/ld\+json['\"]?[^>]*>(.*?)</script>", html, re.S | re.I):
        raw = m.group(1).strip()
        raw = re.sub(r"^\s*<!--|-->\s*$", "", raw)
        try:
            data = json.loads(raw)
        except Exception:
            try:  # vanliga fel: radbrytningar i strängar, avslutande komma
                data = json.loads(re.sub(r",\s*([}\]])", r"\1", raw.replace("\r", " ").replace("\n", " ").replace("\t", " ")))
            except Exception:
                continue
        out.extend(_walk(data))
    return out


def _text(v) -> str:
    if isinstance(v, str):
        return clean(v)
    if isinstance(v, dict):
        return _text(v.get("name") or v.get("@value") or "")
    if isinstance(v, list) and v:
        return _text(v[0])
    return ""


def parse_start(value: str, tz: ZoneInfo) -> tuple[str, str] | None:
    """'2026-12-03T19:30:00+01:00' -> ('2026-12-03', '19:30') i husets lokala tid."""
    if not value or not isinstance(value, str):
        return None
    v = value.strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2}))?", v)
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None:
        return f"{y:04d}-{mo:02d}-{d:02d}", ""
    hh, mm = int(m.group(4)), int(m.group(5))
    tzm = re.search(r"(Z|[+-]\d{2}:?\d{2})$", v)
    if tzm:
        try:
            dt = datetime.fromisoformat(v.replace("Z", "+00:00").replace(" ", "T"))
            dt = dt.astimezone(tz)
            if dt.hour == 0 and dt.minute == 0 and hh == 0 and mm == 0:
                return dt.date().isoformat(), ""
            return dt.date().isoformat(), dt.strftime("%H:%M")
        except ValueError:
            pass
    if hh == 0 and mm == 0:
        return f"{y:04d}-{mo:02d}-{d:02d}", ""
    return f"{y:04d}-{mo:02d}-{d:02d}", f"{hh:02d}:{mm:02d}"


def _location(loc) -> tuple[str, str]:
    if isinstance(loc, list):
        loc = loc[0] if loc else {}
    if isinstance(loc, str):
        return clean(loc), ""
    if not isinstance(loc, dict):
        return "", ""
    name = _text(loc.get("name"))
    addr = loc.get("address")
    city = ""
    if isinstance(addr, dict):
        city = _text(addr.get("addressLocality"))
    return name, city


def _offers(offers) -> tuple[str, str]:
    """(biljettlänk, status)"""
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    if not isinstance(offers, dict):
        return "", ""
    url = offers.get("url") or ""
    avail = str(offers.get("availability") or "").lower()
    status = ""
    if "soldout" in avail:
        status = "utsalt"
    elif "limitedavailability" in avail:
        status = "fa-biljetter"
    return url if isinstance(url, str) else "", status


def events_from_jsonld(html: str, base: str, tz: ZoneInfo) -> list[dict]:
    out = []
    for o in jsonld_objects(html):
        if not (_types(o) & EVENT_TYPES):
            continue
        name = _text(o.get("name"))
        start = parse_start(o.get("startDate") or "", tz)
        if not name or not start:
            continue
        venue, city = _location(o.get("location"))
        ticket, status = _offers(o.get("offers"))
        es = str(o.get("eventStatus") or "").lower()
        if "cancelled" in es:
            status = "installt"
        url = o.get("url") or ""
        if not isinstance(url, str):
            url = ""
        out.append(dict(title=name, date=start[0], time=start[1], venue=venue, city=city,
                        url=urljoin(base, url) if url else "", ticket=urljoin(base, ticket) if ticket else "",
                        status=status, types=_types(o), desc=_text(o.get("description"))[:300],
                        genre=_text(o.get("genre"))))
    return out


def _own_prop(el, name: str):
    """Första itemprop=name som hör till just el (inte till ett inbäddat objekt, t.ex. location)."""
    for p in el.find_all(attrs={"itemprop": True}):
        if name not in p.get("itemprop", "").split():
            continue
        anc = p.parent
        while anc is not None and not anc.has_attr("itemscope"):
            anc = anc.parent
        if anc is el:
            return p
    return None


def _prop_value(p) -> str:
    if p is None:
        return ""
    return p.get("content") or p.get("datetime") or p.get("href") or clean(p.get_text(" "))


def events_from_microdata(soup: BeautifulSoup, base: str, tz: ZoneInfo) -> list[dict]:
    out = []
    for el in soup.select('[itemscope][itemtype*="schema.org/"]'):
        it = el.get("itemtype", "").rsplit("/", 1)[-1].lower()
        if it not in EVENT_TYPES:
            continue
        start = parse_start(_prop_value(_own_prop(el, "startDate")), tz)
        name_el = _own_prop(el, "name")
        name = clean(_prop_value(name_el))
        if not name or not start:
            continue
        url = _prop_value(_own_prop(el, "url"))
        loc = _own_prop(el, "location")
        venue = ""
        if loc is not None:
            venue = clean(_prop_value(_own_prop(loc, "name"))) if loc.has_attr("itemscope") else clean(_prop_value(loc))
        offers = _own_prop(el, "offers")
        ticket, status = "", ""
        if offers is not None and offers.has_attr("itemscope"):
            ticket = _prop_value(_own_prop(offers, "url"))
            av = _prop_value(_own_prop(offers, "availability")).lower()
            status = "utsalt" if "soldout" in av else ("fa-biljetter" if "limited" in av else "")
        out.append(dict(title=name, date=start[0], time=start[1], venue=venue[:80], city="",
                        url=urljoin(base, url) if url else "", ticket=urljoin(base, ticket) if ticket else "",
                        status=status, types={it}, desc=clean(_prop_value(_own_prop(el, "description")))[:300], genre=""))
    return out


_DT_FULL = re.compile(r"^\d{4}-\d{2}-\d{2}")
# Rubriker/länktexter som inte är föreställningsnamn
_GENERIC_TITLE = re.compile(
    r"^(besetzung|cast|tickets?|karten|termine?|dates?|info(rmation)?|details|mehr( erfahren)?|more( info)?|read more|"
    r"book( now| tickets)?|choose a performance|buy( tickets)?|kaufen|biglietti|billets?|billetterie|entradas|réserver|"
    r"prenota|acquista|comprar|bilety|vstupenky|jegyek?|билеты|bilet( al)?|\W*|\d+)$", re.I)
_SLUG_SKIP = re.compile(r"^(whats-on|what-s-on|book|tickets?|produktion|production|spielplan|kalender|calendar|"
                        r"event|events|de|en|fr|it|es|nl|pl|cs|hu|ru|tr|\d+|[0-9a-f-]{20,})$", re.I)


def _fold(t: str) -> str:
    """Gemener utan accenter, ä→ae osv., för att jämföra titlar med adresser."""
    import unicodedata
    t = t.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _title_from_url(url: str) -> str:
    segs = [x for x in urlparse(url).path.split("/") if x and not _SLUG_SKIP.match(x)]
    if not segs:
        return ""
    slug = re.sub(r"[-_]\d+$", "", segs[-1] if len(segs) == 1 else max(segs, key=len))
    slug = re.sub(r"\.\w+$", "", slug)
    return " ".join(w[:1].upper() + w[1:] for w in slug.replace("-", " ").replace("_", " ").split())


def events_from_time_cards(soup: BeautifulSoup, base: str, tz: ZoneInfo) -> list[dict]:
    """Kort som innehåller <time datetime="2026-12-03T19:30"> och en rubrik/länk."""
    out = []
    host = urlparse(base).netloc
    for t in soup.select("time[datetime]"):
        dtv = t.get("datetime", "")
        if not _DT_FULL.match(dtv):
            continue
        start = parse_start(dtv, tz)
        if not start:
            continue
        card, title, link = t, "", ""
        for _ in range(5):
            card = card.parent
            if card is None:
                break
            h = card.find(["h2", "h3", "h4", "h5"])
            if h and clean(h.get_text(" ")):
                title = clean(h.get_text(" "))
                a = h.find("a", href=True) or card.find("a", href=True)
                link = a["href"] if a else ""
                break
        if title and _GENERIC_TITLE.match(title) and card is not None:
            # Välj den länktext som bäst stämmer med föreställningslänkens adress (inte t.ex. medverkandes namn)
            slug_title = _title_from_url(urljoin(base, link)) if link else ""
            slug_words = {w for w in re.findall(r"\w{3,}", _fold(slug_title))}
            best, best_score = "", 0
            for a in card.find_all("a"):
                x = clean(a.get_text(" "))
                if not (2 < len(x) < 120) or _GENERIC_TITLE.match(x):
                    continue
                score = len(slug_words & set(re.findall(r"\w{3,}", _fold(x))))
                if score > best_score:
                    best, best_score = x, score
            title = best or slug_title
        if not title or len(title) > 150:
            continue
        if start[1] and int(start[1][:2]) < 7:  # 05:26 o.d. är en tidsstämpel på sidan, inte en föreställning
            continue
        if link:
            link = urljoin(base, link)
            if urlparse(link).netloc not in ("", host) and "ticket" not in link and "billet" not in link:
                pass
        txt = clean(card.get_text(" ")).lower() if card is not None else ""
        status = "installt" if re.search(r"abgesagt|annulé|annullato|cancelad|cancelled|odwołan|zrušen|elmarad|отмен|iptal", txt) \
            else ("utsalt" if re.search(r"ausverkauft|complet|esaurito|agotad|sold out|wyprzedan|vyprodáno|telt ház|продан|tükendi", txt) else "")
        out.append(dict(title=title, date=start[0], time=start[1], venue="", city="", url=link, ticket="",
                        status=status, types=set(), desc="", genre=""))
    return out


def extract(html: str, base: str, tz: ZoneInfo) -> list[dict]:
    evs = events_from_jsonld(html, base, tz)
    if evs:
        return evs
    soup = BeautifulSoup(html, "lxml")
    evs = events_from_microdata(soup, base, tz)
    if evs:
        return evs
    return events_from_time_cards(soup, base, tz)


# ---------------------------------------------------------------- genre

# Ordningen spelar roll: det specifika före det allmänna
_GENRE_WORDS = [
    ("Operett", r"operett|operette|operetta|opereta|operetka|opérette|оперетт|\boperet\b|zarzuela|"
                r"pirates of penzance|pinafore|mikado|gondoliers|iolanthe|candide"),
    ("Musikal", r"musical|musikal|comédie musicale|мюзикл|müzikal|muzikál|musicale\b|broadway|"
                r"fiddler on the roof|show boat|little night music|west side story|sound of music|sweeney todd|"
                r"\bcarousel\b|oklahoma!|my fair lady|kiss me,? kate|south pacific|into the woods|les mis[ée]rables|"
                r"man of la mancha|guys and dolls|light in the piazza"),
    ("Barn & unga", r"kinder|famil|enfant|jeune public|bambin|ragazz|niños|infantil|dzieci|děti|dětsk|gyerek|"
                    r"детск|çocuk|children|kids|young people|junge oper|jugend|для детей"),
    ("Balett/dans", r"ballet|ballett|balletto|balet|balé|балет|\bbale\b|danse|danza|tanz|dance|taniec|tanec|tánc|dans\b"),
    ("Konsert", r"konzert|concert|concerto|concierto|koncert|концерт|konser|recital|liederabend|sinfoni|symphon|"
                r"kammermusik|chamber music|gala\b|matinée musicale|cabaret|\barias\b|art song|\bsongs?\b|"
                r"showcase|competition|messiah|requiem|sing-?in\b|sing-?along|soprano|tenor\b|baritone|mezzo|"
                r"\bpops\b|holiday celebration|christmas|in recital|recital|récital|recital|orchestr"),
    ("Opera", r"\boper\b|\bopern\b|opéra|\bopera\b|ópera|опера|\bopery\b|operá\b"),
]


# Kända verk (delsträngar, gemener). Tvetydiga titlar (Romeo och Julia, Askungen, Onegin …) är utelämnade.
_KNOWN = [
    ("Operett", "fledermaus|lustige witwe|merry widow|veuve joyeuse|vedova allegra|csárdásfürstin|gräfin mariza|"
                "zigeunerbaron|land des lächelns|orphée aux enfers|orpheus in der unterwelt|belle hélène|vie parisienne|"
                "летучая мышь|denevér|netopýr|zemsta nietoperza|vesela vdova|veselá vdova"),
    ("Balett/dans", "schiaccianoci|nussknacker|nutcracker|casse-noisette|щелкунчик|лускунчик|cascanueces|louskáček|"
                    "dziadek do orzechów|diótörő|giselle|жизель|lago dei cigni|schwanensee|swan lake|lac des cygnes|"
                    "лебединое озеро|лебедине озеро|labutí jezero|jezioro łabędzie|hattyúk tava|lago de los cisnes|"
                    "paquita|bayadère|bajadere|баядерка|sylphide|coppélia|coppelia|sleeping beauty|bella addormentata|"
                    "dornröschen|belle au bois dormant|спящая красавица|don quixote|don chisciotte|дон кихот|дон кіхот|"
                    "corsaire|корсар|spartacus|спартак|raymonda|раймонда"),
    ("Opera", "don giovanni|nozze di figaro|figaros hochzeit|così fan tutte|cosi fan tutte|zauberflöte|magic flute|"
              "flûte enchantée|flauto magico|entführung aus dem serail|ratto dal serraglio|idomeneo|clemenza di tito|"
              "fidelio|barbiere di siviglia|barber of seville|barbier von sevilla|barbier de séville|cenerentola|"
              "italiana in algeri|guillaume tell|elisir d'amore|liebestrank|lucia di lammermoor|don pasquale|"
              "sonnambula|puritani|rigoletto|traviata|trovatore|\\baida\\b|aïda|otello|falstaff|nabucco|macbeth|"
              "don carlo|ballo in maschera|maskenball|boccanegra|forza del destino|tosca|bohème|boheme|butterfly|"
              "turandot|manon lescaut|gianni schicchi|tabarro|suor angelica|cavalleria rusticana|pagliacci|"
              "contes d'hoffmann|hoffmanns erzählungen|tales of hoffmann|samson et dalila|werther|lakmé|"
              "pêcheurs de perles|perlenfischer|pescatori di perle|lohengrin|tannhäuser|tristan und isolde|"
              "meistersinger|parsifal|rheingold|walküre|siegfried|götterdämmerung|fliegende holländer|flying dutchman|"
              "\\bsalome\\b|elektra|rosenkavalier|ariadne auf naxos|frau ohne schatten|arabella|wozzeck|"
              "eugen onegin|eugene onegin|евгений онегин|pique dame|queen of spades|пиковая дама|boris godunov|"
              "борис годунов|chowanschtschina|хованщина|rusalka|jenůfa|jenufa|káťa kabanová|katja kabanova|"
              "bystrouška|prodaná nevěsta|bartered bride|verkaufte braut|peter grimes|billy budd|turn of the screw|"
              "dido and aeneas|giulio cesare|alcina|rinaldo|hänsel und gretel|freischütz|carmen(?!.{0,6}suite)|"
              "наталка полтавка|halka|straszny dwór|bánk bán|кармен"),
]


def guess_genre(ev: dict, default: str = "") -> str:
    if "danceevent" in ev.get("types", set()):
        return "Balett/dans"
    if "childrensevent" in ev.get("types", set()):
        return "Barn & unga"
    def words(field: str) -> str | None:
        f = (field or "").lower()
        return next((g for g, rx in _GENRE_WORDS if f and re.search(rx, f)), None)

    for field in (ev.get("genre", ""), urlparse(ev.get("url", "")).path.replace("-", " ").replace("/", " "),
                  ev.get("title", "")):
        if (g := words(field)):
            return g
    t = (ev.get("title", "") or "").lower()
    for g, rx in _KNOWN:
        if re.search(rx, t):
            return g
    # Beskrivningen sist: den nämner ofta annat ("a concert of arias", "perfect for families")
    return words(ev.get("desc", "")) or default or "Övrigt"


# ---------------------------------------------------------------- hämtning

def _same_site(a: str, b: str) -> bool:
    ha, hb = urlparse(a).netloc.lower().removeprefix("www."), urlparse(b).netloc.lower().removeprefix("www.")
    return ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha)


def _links(html: str, base: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"].strip()).split("#")[0]
        if href in seen or SKIP_LINK.search(href) or not href.startswith("http"):
            continue
        seen.add(href)
        out.append((href, clean(a.get_text(" "))))
    return out


def discover_calendars(home_html: str, home: str, limit: int = 4) -> list[str]:
    found = []
    for href, text in _links(home_html, home):
        if not _same_site(href, home):
            continue
        path = urlparse(href).path
        if CAL_WORDS.search(path) or (text and len(text) < 40 and CAL_WORDS.search(text)):
            found.append(href)
    # kortast först (oftast huvudkalendern)
    found.sort(key=lambda u: (len(urlparse(u).path), u))
    return found[:limit]


def _detail_candidates(html: str, base: str, detail_rx: re.Pattern | None) -> list[str]:
    out = []
    for href, text in _links(html, base):
        if not _same_site(href, base) or href.rstrip("/") == base.rstrip("/"):
            continue
        path = urlparse(href).path
        if detail_rx is not None:
            if detail_rx.search(href):
                out.append(href)
        elif path.count("/") >= 2 and not CAL_WORDS.fullmatch(path.strip("/").split("/")[-1] or "x") and len(text) > 2:
            out.append(href)
    return out


def fetch_house(house: dict, cfg: dict) -> list[Performance]:
    tz = ZoneInfo(house["tz"])
    home = house["web"]
    today = today_in(tz).isoformat()  # husets lokala datum
    pages_seen: set[str] = set()
    events: list[dict] = []
    errors: list[str] = []

    started = _time.monotonic()

    def load(url: str) -> str | None:
        if url in pages_seen or _time.monotonic() - started > TIME_BUDGET:
            return None
        pages_seen.add(url)
        try:
            html = get_text(url)
            _time.sleep(POLITE_DELAY)
            return html
        except Exception as e:  # noqa: BLE001
            errors.append(f"{url}: {type(e).__name__}")
            return None

    starts = list(cfg.get("calendar") or [])
    htmls: dict[str, str] = {}
    for url in starts:
        h = load(url)
        if h:
            htmls[url] = h
            events += extract(h, url, tz)
            # sidnumrering: ?page=2 osv. om sidan har en "nästa"-länk
            for p in range(2, cfg.get("pages", 1) + 1):
                pu = cfg["page_fmt"].format(url=url, page=p) if cfg.get("page_fmt") else None
                if not pu:
                    break
                ph = load(pu)
                if not ph:
                    break
                more = extract(ph, pu, tz)
                if not more:
                    break
                events += more

    if not events:  # leta efter kalendersidor från startsidan
        home_html = htmls.get(home) or load(home)
        if home_html:
            htmls[home] = home_html
            events += extract(home_html, home, tz)
            for url in discover_calendars(home_html, home):
                h = load(url)
                if h:
                    htmls[url] = h
                    events += extract(h, url, tz)

    if not events or cfg.get("follow"):  # sista utväg (eller med follow=True alltid): JSON-LD på föreställningssidorna
        detail_rx = re.compile(cfg["detail"], re.I) if cfg.get("detail") else None
        cands: list[str] = []
        for url, h in htmls.items():
            for c in _detail_candidates(h, url, detail_rx):
                if c not in cands and c not in htmls:
                    cands.append(c)
        for url in cands[:MAX_DETAIL_PAGES]:
            h = load(url)
            if h:
                events += [{**e, "url": e["url"] or url} for e in events_from_jsonld(h, url, tz)]

    if not events and errors and len(errors) >= len(pages_seen):
        raise RuntimeError("; ".join(errors[:3]))

    exclude = re.compile(cfg["exclude"], re.I) if cfg.get("exclude") else None
    only = re.compile(cfg["only"], re.I) if cfg.get("only") else None
    out, seen = [], set()
    for ev in events:
        if ev["date"] < today:
            continue
        if exclude and (exclude.search(ev["title"]) or exclude.search(ev.get("url", ""))):
            continue
        if only and not only.search(" ".join([ev["title"], ev["venue"], ev["city"], ev.get("url", "")])):
            continue
        key = (ev["title"].lower(), ev["date"], ev["time"])
        if key in seen:
            continue
        seen.add(key)
        city = ev["city"] if ev["city"] and len(ev["city"]) < 40 else ""
        out.append(Performance(
            house_id=house["id"], title=ev["title"], date=ev["date"], time=ev["time"],
            genre=guess_genre(ev, cfg.get("genre", "")), venue=ev["venue"][:80],
            city="" if city.lower() == house["city"].lower() else city,
            url=ev["url"] or ev["ticket"] or home, ticket_url=ev["ticket"], status=ev["status"],
        ))
    return out
