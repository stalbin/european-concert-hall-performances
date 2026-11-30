"""Egna hämtare för konserthus där de gemensamma hämtarna inte räcker.

Varje hämtare tar (house, cfg) och returnerar Performance-objekt. Kategorier från huset läggs i genre och kortets
övriga text (medverkande, program) i note; cards.finish gör sedan om det till appens genrer och tar bort pop m.m.
"""
from __future__ import annotations

import json
import re
import time as _time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from common import Performance, get_text, get_json, clean, today_in, iso_to_local, _session
from urllib.parse import urljoin
from generic import events_from_jsonld
from genres import classify

_DELAY = 0.3


def _j(url: str, **kw):
    d = get_json(url, **kw)
    _time.sleep(_DELAY)
    return d


# ---------------------------------------------------------------- Kölner Philharmonie och Wiener Konzerthaus
# Samma slags Django-API bakom webbplatsen: /de/api/events/?date=<idag>, tio konserter per sida med "next".

def _django_events(house: dict, base: str, path: str) -> list[Performance]:
    url = f"{base}/de/api/events/?date={today_in(house['tz']).isoformat()}"
    out = []
    for _ in range(80):
        d = _j(url)
        for e in d.get("results") or []:
            if e.get("is_show_in_concert_calender") is False:
                continue
            day, tm = iso_to_local(e["date_start"], house["tz"])
            title = clean(e.get("name"))
            sub = clean(e.get("subtitle"))
            if sub and len(title) < 60 and sub.lower() not in title.lower():
                title = f"{title} – {sub}"
            tags = " ".join(t.get("name", "") for t in (e.get("tags") or []) + (e.get("genres") or []))
            slug = (e.get("slug") or {}).get("de", "")
            room = (e.get("room") or {}).get("name", "")
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=tm, genre=tags,
                venue="" if room in ("Großer Saal", "Saal") or "Philharmonie" in room else room,
                url=f"{base}/de/{path}/{slug}/{e['id']}" if slug else base,
                ticket_url=e.get("ticket_url_external") or "",
                status={"soldout": "utsalt", "cancelled": "installt"}.get(e.get("status") or "", ""),
                note=" ".join([e.get("cast_names") or "", e.get("composers_names") or "", tags,
                               clean(e.get("description_short") or "")]),
            ))
        url = d.get("next")
        if not url:
            break
    return out


def fetch_koeln(house: dict, cfg: dict) -> list[Performance]:
    return _django_events(house, "https://www.koelner-philharmonie.de", "konzerte")


def fetch_konzerthaus_wien(house: dict, cfg: dict) -> list[Performance]:
    return _django_events(house, "https://konzerthaus.at", "programm-und-karten")


def fetch_baden_baden(house: dict, cfg: dict) -> list[Performance]:
    return _django_events(house, "https://www.festspielhaus.de", "programm")


# ---------------------------------------------------------------- Alte Oper Frankfurt (samma slags API)

def fetch_alte_oper(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.alteoper.de"
    url = f"{base}/de/api/events/"
    out = []
    for _ in range(80):
        d = _j(url)
        for e in d.get("results") or []:
            if e.get("is_past"):
                continue
            day, tm = iso_to_local(e["start_date"], house["tz"])
            title = clean(e.get("title"))
            head = clean(e.get("headline"))
            if head and head.lower() not in title.lower() and len(title) < 50:
                title = f"{title} – {head}"
            genres = " ".join(g.get("name", "") for g in e.get("genres") or [])
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=tm, genre=genres,
                venue=clean(e.get("room")), url=f"{base}/de/programm/{e.get('slug')}/{e['id']}",
                ticket_url=e.get("ticket_link") or "",
                status={"SOLD_OUT": "utsalt", "SOLDOUT": "utsalt", "CANCELLED": "installt"}.get(e.get("ticket_status") or "", ""),
                note=" ".join([genres, clean(e.get("subtitle")), clean(e.get("organizer"))]),
            ))
        url = d.get("next")
        if not url:
            break
    return out


# ---------------------------------------------------------------- Berliner Philharmoniker
# Kalendern byggs i webbläsaren från ett sök-API som kräver nyckel; i stället läses konsertsidorna
# (/konzerte/kalender/<id>/) från webbplatsens sitemap. Varje konsertsida har schema.org-data (MusicEvent).

def fetch_bph(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.berliner-philharmoniker.de"
    tz = ZoneInfo(house["tz"])
    today = today_in(tz).isoformat()
    urls = set()
    idx = get_text(f"{base}/sitemap.xml")
    for sm in re.findall(r"<loc>([^<]+/pages/[^<]*sitemap\.xml)</loc>", idx):
        urls |= set(re.findall(r"<loc>(https://www\.berliner-philharmoniker\.de/konzerte/kalender/(\d+)/)</loc>", get_text(sm)))
    ids = sorted(urls, key=lambda u: -int(u[1]))
    out, past_in_row = [], 0
    started = _time.monotonic()
    for url, _id in ids[:500]:
        if past_in_row > 80 or _time.monotonic() - started > 400:
            break
        try:
            html = get_text(url)
        except Exception:  # noqa: BLE001
            continue
        _time.sleep(0.15)
        evs = events_from_jsonld(html, url, tz)
        m = re.search(r"<title>\s*Konzert am [\d.]+\s+(.*?)\s*\|", html)
        who = clean(m.group(1)) if m else ""
        fut = [e for e in evs if e["date"] >= today]
        past_in_row = 0 if fut else past_in_row + 1
        for e in fut:
            title = e["title"]
            if who and who.lower() not in title.lower():
                title = f"{who}: {title}"
            soup = BeautifulSoup(html, "lxml")
            mt = soup.find("meta", attrs={"name": "description"})
            out.append(Performance(
                house_id=house["id"], title=title, date=e["date"], time=e["time"], genre="",
                venue="" if (e["venue"] or "").startswith("Berliner Philharmonie") else e["venue"],
                city="" if (e["city"] or "Berlin") == "Berlin" else e["city"],
                url=url, ticket_url=e.get("ticket") or "", status=e.get("status", ""),
                note=" ".join([who, mt.get("content", "") if mt else ""]),
            ))
    return out


# ---------------------------------------------------------------- DR Koncerthuset (Umbraco-API bakom kalendern)
# Genrerna är id-nummer: 1450 klassisk, 1452 jazz, 1453 kor (övriga är pop, rock, show m.m. och tas inte med
# om inte någon av DR:s egna ensembler medverkar).
_DR_GENRES = {1450: "klassisk", 1452: "jazz", 1453: "kor"}


def fetch_dr(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.drkoncerthuset.dk"
    d = _j(f"{base}/umbraco/api/events/fetch?pageSize=1000")
    out = []
    for e in d.get("results") or []:
        when = e.get("orderDate") or ""
        if not re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", when):
            continue
        words = " ".join(_DR_GENRES[g] for g in e.get("genre") or [] if g in _DR_GENRES)
        ens = " ".join(x for x in (e.get("ensembleLabel"), e.get("secondaryEnsembleLabel")) if x)
        if not words and not ens:
            continue  # pop, rock, show …
        title = clean(e.get("title"))
        sub = clean(e.get("subTitle"))
        if sub and sub.lower() not in title.lower():
            title = f"{title} – {sub}"
        out.append(Performance(
            house_id=house["id"], title=title, date=when[:10], time=when[11:16],
            genre="Jazz" if words == "jazz" else "", venue="" if e.get("venue") == "Koncertsalen" else clean(e.get("venue")),
            url=base + (e.get("url") or "/"), ticket_url=e.get("ticketLink") or "",
            note=f"{words} {ens}",
        ))
    return out


# ---------------------------------------------------------------- Biljettsystemet Spektrix (brittiska hus)
# Spektrix öppna webb-API (samma som husens egna webbsidor använder): /<kund>/api/v3/events och /instances.
# Kundnamnet och biljettdomänen står i husets HTML (spektrix-komponentens client-name/custom-domain).

def fetch_spektrix(house: dict, cfg: dict) -> list[Performance]:
    domain, client = cfg["spektrix"]
    base = f"https://{domain}/{client}/api/v3"
    today = today_in(house["tz"]).isoformat()
    events = {e["id"]: e for e in _j(f"{base}/events") if (e.get("lastInstanceDateTime") or "")[:10] >= today}
    out = []
    for inst in _j(f"{base}/instances"):
        start = inst.get("start") or ""
        ev = events.get((inst.get("event") or {}).get("id"))
        if not ev or start[:10] < today or str(inst.get("cancelled")) == "True":
            continue
        cats = " ".join(str(v) for k, v in ev.items()
                        if k.startswith("attribute_") and re.search(r"Code|Genre|Type|Segment|Categor|Series", k) and v
                        and not re.search(r"Finance|ADUK|Offer|Trigger", k))
        venue = clean(ev.get("attribute_Venue") or "")
        url = ev.get("webUrl") or ev.get("attribute_EventPageURL") or house["web"]
        out.append(Performance(
            house_id=house["id"], title=clean(ev.get("name")), date=start[:10], time=start[11:16], genre=cats,
            venue="" if not venue or house["name"].split()[0] in venue else venue, url=url, ticket_url="",
            note=" ".join([cats, clean(ev.get("description") or "")[:300], clean(ev.get("attribute_TicketTextTopTagLine") or "")]),
        ))
    return out


# ---------------------------------------------------------------- Oslo Konserthus (JSON som programsidan laddar)
# /api/program: varje arrangemang med kategorier (klassisk, jazz, pop, rock …) och alla datum. Bara klassisk och jazz tas med;
# blandade (t.ex. pop + klassisk julkonsert) sorteras i cards.finish (pop i kategorin -> bort om titeln inte är klassisk).

def fetch_okh(house: dict, cfg: dict) -> list[Performance]:
    out = []
    for e in _j("https://oslokonserthus.no/api/program"):
        cats = [c for c in e.get("kategori") or []]
        if not ({"klassisk", "jazz", "jazzakademiet"} & set(cats)):
            continue
        title = clean(e.get("title"))
        sub = clean(e.get("undertittel"))
        if sub and sub.lower() not in title.lower():
            title = f"{title} – {sub}"
        sal = (e.get("sal") or {}).get("label", "")
        cat = " ".join("jazz" if c.startswith("jazz") else c for c in cats if c not in ("serie", "jul"))
        for d in e.get("alledatoer") or []:
            if not d.get("start"):
                continue
            day, tm = iso_to_local(d["start"], house["tz"])
            st = ((d.get("billettstatus") or {}).get("value") or "")
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=tm,
                genre="Jazz" if cat.strip() == "jazz" else cat,
                venue="" if sal == "Store sal" else sal, url=e.get("url") or house["web"],
                ticket_url=d.get("billetturl") or e.get("billetturl") or "",
                status={"utsolgt": "utsalt", "fa_igjen": "fa-biljetter", "avlyst": "installt"}.get(st, ""),
                note=" ".join(cats),
            ))
    return out


# ---------------------------------------------------------------- Malmö Live (JSON som programsidan laddar)
# /api/events: alla kommande evenemang med husets nyckelord (Malmö SymfoniOrkester, Symfoni, Kammarmusik, Körmusik, Jazz,
# Barn & familj, Pop & Rock, Underhållning och Humor …). Pop, humor, musikal och dans sorteras bort i cards.finish (strict).

def fetch_malmo_live(house: dict, cfg: dict) -> list[Performance]:
    out = []
    for e in _j("https://malmolive.se/api/events"):
        when = e.get("field_date_time") or ""
        if not re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", when):
            continue
        kw = clean(re.sub(r"<[^>]+>", " ", e.get("field_keywords_target_id") or ""))
        series = clean(re.sub(r"<[^>]+>", " ", e.get("field_concert_series") or ""))
        cat = kw.replace("Malmö SymfoniOrkester", "orkester").replace("Symfoni & Opera", "orkester opera")
        cat = re.sub(r"\bSymfoni\b", "orkester", cat).replace("Körmusik", "kör")
        if "Nalleserien" in series:
            cat += " Barn & familj"
        status = "installt" if "INSTÄLLD" in (e.get("buy_link__title") or "").upper() else \
            ("utsalt" if str(e.get("sold_out")) == "1" else "")
        venue = clean(e.get("field_venue"))
        out.append(Performance(
            house_id=house["id"], title=clean(e.get("title")), date=when[:10], time=when[11:16], genre=cat,
            venue="" if venue == "Konsertsalen" else venue, url="https://malmolive.se" + (e.get("view_node") or "/program"),
            ticket_url="", status=status, note=" ".join([kw, series, clean(e.get("field_text_plain_long"))[:300]]),
        ))
    return out


# ---------------------------------------------------------------- Konserthuset Stockholm ("Visa fler" i kalendern)
# Kalendersidan visar tio konserter; knappen "Visa fler" hämtar nästa tio med POST /CalendarSlideBlock/LoadMore/ (skip=10, 20 …).

_KHS_CARDS = dict(card="li[data-fulltime]", title="h3", date="@data-fulltime", extra=".genre-label")


def fetch_konserthuset(house: dict, cfg: dict) -> list[Performance]:
    import cards
    from common import _session, TIMEOUT
    base = "https://www.konserthuset.se/program-och-biljetter/kalender/"
    first = get_text(base)
    guid = re.search(r'data-contentguid="([0-9a-f-]{36})"', first)
    if not guid:
        raise RuntimeError("hittar inte kalenderns contentguid – har sidan ändrats?")
    out = cards.parse_cards(first, base, house, _KHS_CARDS)
    start = datetime.now(ZoneInfo(house["tz"])).strftime("%Y-%m-%d %H:%M:%S")
    for skip in range(10, 1000, 10):
        r = _session.post("https://www.konserthuset.se/CalendarSlideBlock/LoadMore/", timeout=TIMEOUT,
                          data={"date": start, "skip": skip, "typefilters": "", "lang": "sv", "viewType": "normal",
                                "currentBlockId": 0, "contentGuid": guid.group(1)})
        r.raise_for_status()
        html = (r.json() or {}).get("html") or ""
        rows = cards.parse_cards(html, base, house, _KHS_CARDS)
        if not rows:
            break
        out += rows
        _time.sleep(_DELAY)
    return out


# ---------------------------------------------------------------- Kulturhuset Spira, Jönköping (Smålands Musik och Teater)
# /api/UpcomingEventsApi/all?month=ÅÅÅÅ-M-1: en månad i taget, med kategori (Musik, Barn/Unga, Teater …) och ingress.
# Teater tas inte med; i musiken avgör titel och ingress om det är klassiskt/jazz (strict).

def fetch_spira(house: dict, cfg: dict) -> list[Performance]:
    t = today_in(house["tz"])
    y, m = t.year, t.month
    out, seen = [], set()
    for _ in range(13):
        for e in _j(f"https://kulturhusetspira.se/api/UpcomingEventsApi/all?skip=0&take=1000&month={y}-{m}-1"):
            cat = e.get("mainCategoryReadableLocalized") or ""
            when = e.get("eventDate") or e.get("startDate") or ""
            if cat in ("Teater", "Dans") or not when or (e.get("url"), when) in seen:
                continue
            seen.add((e.get("url"), when))
            day, tm = iso_to_local(when, house["tz"])
            out.append(Performance(
                house_id=house["id"], title=clean(e.get("heading")), date=day, time=tm,
                genre="",  # Barn/Unga är också barnteater: familjekonserter känns igen på ingressen (strict)
                venue="" if (e.get("location") or "Jönköping") == "Jönköping" else clean(e.get("location")),
                city="" if (e.get("location") or "Jönköping") == "Jönköping" else clean(e.get("location")),
                url=e.get("url") or house["web"], ticket_url=e.get("buyTicketUrl") or "",
                status="utsalt" if str(e.get("isSoldOut")) == "True" else "",
                note=f"{'familj' if cat == 'Barn/Unga' else cat} {clean(e.get('preamble'))}",
            ))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---------------------------------------------------------------- Örebro Konserthus (Gatsby: page-data.json)
# Startsidans data (/page-data/index/page-data.json) har kommande evenemang med kategori-id; namnen på kategorierna
# (Klassisk musik, Svenska Kammarorkestern, Jazz & Blues, Stand-up, Show …) finns i en av sidans statiska frågor.

def fetch_orebro(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.orebrokonserthus.com"
    d = _j(f"{base}/page-data/index/page-data.json")
    names: dict[int, str] = {}
    for h in d.get("staticQueryHashes") or []:
        try:
            q = _j(f"{base}/page-data/sq/d/{h}.json")
        except Exception:  # noqa: BLE001
            continue
        for n in ((q.get("data") or {}).get("eventcategories") or {}).get("nodes") or []:
            names[n["databaseId"]] = n["name"]
    out = []
    for edge in (((d.get("result") or {}).get("data") or {}).get("events") or {}).get("edges") or []:
        e = edge["event"]
        x = e.get("eventData") or {}
        cats = [names.get(c.get("termTaxonomyId"), "") for c in x.get("categories") or []]
        cat = " ".join(c for c in cats if c)
        tm = ((x.get("info") or {}).get("time") or "")[:5]
        title = clean(e.get("title"))
        sub = clean(x.get("subTitle"))
        if sub and sub.lower() not in title.lower() and len(title) < 50:
            title = f"{title} – {sub}"
        loc = ((x.get("location") or {}).get("name") or "")
        for day in x.get("dateFull") or [x.get("dateStart")]:
            ds = str(day or "")
            if not re.fullmatch(r"20\d{6}", ds):
                continue
            out.append(Performance(
                house_id=house["id"], title=title, date=f"{ds[:4]}-{ds[4:6]}-{ds[6:]}", time=tm,
                genre=cat.replace("Svenska Kammarorkestern", "orkester").replace("Klassisk musik", "klassisk"),
                venue="" if loc == "Konsertsalen" else loc, url=base + (e.get("uri") or "/"),
                ticket_url=((x.get("ticket") or {}).get("link") or ""),
                note=f"{cat} {clean(x.get('description'))[:300]}",
            ))
    return out


# ---------------------------------------------------------------- Vara Konserthus (Next.js + Sanity: all data i sidan)
# /evenemang har alla evenemang med kategori (Klassisk musik, Jazz & storband, Julkonsert, Barn & familj, Pop & rock,
# Nostalgi & tribute, Humor, show & musikal, Dans, Teater …) och tillfällen (startDate, venue, purchaseUrl, eventStatus).

_VARA_KEEP = {"Klassisk musik", "Jazz & storband", "Julkonsert", "Barn & familj", None}


def fetch_vara(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.varakonserthus.se"
    html = get_text(f"{base}/evenemang")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("hittar inte __NEXT_DATA__ – har sidan ändrats?")
    d = json.loads(m.group(1))
    events = []
    for b in d["props"]["pageProps"]["data"]["page"]["pageBuilder"]:
        events += (b.get("data") or {}).get("events") or []
    today = today_in(house["tz"]).isoformat()
    out = []
    for e in events:
        cat = (e.get("category") or {}).get("title")
        if cat not in _VARA_KEEP:
            continue
        slug = (e.get("internalDestination") or {}).get("slug", "")
        for o in e.get("occasions") or []:
            if not o.get("startDate"):
                continue
            day, tm = iso_to_local(o["startDate"], house["tz"])
            if day < today:
                continue
            st = (o.get("eventStatus") or "").lower()
            out.append(Performance(
                house_id=house["id"], title=clean(e.get("title")), date=day, time=tm,
                genre={"Jazz & storband": "Jazz", "Klassisk musik": "klassisk"}.get(cat, ""),
                venue="" if (o.get("venue") or "").startswith("Vara Konserthus") else clean(o.get("venue")),
                url=f"{base}/evenemang/{slug}" if slug else base, ticket_url=o.get("purchaseUrl") or "",
                status="installt" if "cancel" in st or "inställ" in st else ("utsalt" if "sold" in st or "utsål" in st else ""),
                note=f"{'familj' if cat == 'Barn & familj' else (cat or '')} {clean(e.get('preamble'))}",
            ))
    return out


# ---------------------------------------------------------------- Musikkens Hus, Aalborg (Aalborg Symfoniorkester)
# Dynamicweb-frågan "All events" som programsidan använder: alla evenemang med genre-id:n (taggarna under /genrer) och datum.
# Pop, rock, comedy, foredrag, film m.m. sorteras bort här; resten går genom cards.finish (strict).

_MH_TAGS = {"59": "jazz", "63": "klassisk", "65": "kor", "69": "opera", "71": "orgel", "85": "orkester", "89": "orkester",
            "91": "orkester", "144": "kammermusik", "97": "kammermusik", "93": "kammermusik", "45": "familie",
            "87": "familie", "180": "opera"}
_MH_SKIP = {"21", "23", "39", "47", "51", "75", "103", "105", "109", "182"}


def fetch_aalborg(house: dict, cfg: dict) -> list[Performance]:
    url = "https://musikkenshus.dk/dwapi/query?QueryName=All%20events&RepositoryName=Content&PageSize=1000"
    today = today_in(house["tz"]).isoformat()
    out = []
    for e in _j(url).get("results") or []:
        tags = set(e.get("Event_Genre") or [])
        if not e.get("PageActive") or tags & _MH_SKIP or not (tags & set(_MH_TAGS)):
            continue
        title = clean(e.get("Event_Name"))
        cancelled = "aflyst" in title.lower()
        title = re.sub(r"\s*\(aflyst\)", "", title, flags=re.I)
        cat = " ".join(sorted({_MH_TAGS[t] for t in tags if t in _MH_TAGS}))
        org = clean(e.get("Event_Organizer"))
        page = "https://musikkenshus.dk" + (e.get("Event_SearchFriendlyUrl") or "/")
        for d in json.loads(e.get("Event_DateJson") or "[]"):
            when = d.get("CustomEventDate") or ""
            if when[:10] < today:
                continue
            out.append(Performance(
                house_id=house["id"], title=title, date=when[:10], time=when[11:16], genre=cat, url=page,
                ticket_url=d.get("CustomTicketLink") or e.get("Event_BookingLink") or "",
                status="installt" if cancelled else "",
                note=" ".join([cat, org, clean(e.get("Event_ShortDescription"))[:300]]),
            ))
    return out


# ---------------------------------------------------------------- WordPress "The Events Calendar" (tribe/events/v1)
# Copenhagen Phil: /wp-json/tribe/events/v1/events?start_date=<idag>, 50 per sida med next_rest_url. Titlarna har
# biljettläget efter snedstreck ("/ VENTELISTE", "/ FÅ BILLETTER"). cfg["tribe_skip"]: regex för titlar/kategorier som tas bort.

def fetch_tribe(house: dict, cfg: dict) -> list[Performance]:
    url = f"{cfg['tribe']}/wp-json/tribe/events/v1/events?per_page=50&start_date={today_in(house['tz']).isoformat()}"
    if cfg.get("tribe_cats"):
        url += "&categories=" + cfg["tribe_cats"]
    skip = re.compile(cfg.get("tribe_skip") or r"(?!x)x", re.I)
    out, seen = [], set()
    for _ in range(40):
        d = _j(url)
        for e in d.get("events") or []:
            cats = [clean(c.get("name")) for c in e.get("categories") or []]
            raw = clean(e.get("title"))
            m = re.match(r"(.*?)\s*/\s*([A-ZÆØÅ ]{4,})$", raw)  # "… / VENTELISTE": biljettläget, inte titeln
            title, flag = (m.group(1), m.group(2)) if m else (raw, "")
            m = re.match(r"(.*?)\s+(Loppuunmyyty|Utsåld)$", title, re.I)  # Kymi Sinfonietta: "JOULUKONSERTTI Loppuunmyyty"
            if m:
                title, flag = m.group(1), "udsolgt"
            if skip.search(raw + " " + " ".join(cats)):
                continue
            start = e.get("start_date") or ""
            key = (title, start)
            if key in seen or not start:
                continue
            seen.add(key)
            v = e.get("venue") if isinstance(e.get("venue"), dict) else {}
            venue = clean(re.sub(r"\(.*?\)", "", v.get("venue") or ""))
            if cfg.get("tribe_venue") and not re.search(cfg["tribe_venue"], venue, re.I):
                continue
            flag = flag.lower()
            out.append(Performance(
                house_id=house["id"], title=title, date=start[:10], time=start[11:16],
                genre=" ".join([cfg.get("tribe_genre", "")] + cats).strip(), venue=venue, url=e.get("url") or house["web"],
                status="utsalt" if "venteliste" in flag or "udsolgt" in flag else ("fa-biljetter" if "få billetter" in flag else ""),
                note=" ".join(cats + [clean(e.get("description"))[:300]]),
            ))
        url = d.get("next_rest_url")
        if not url:
            break
        if cfg.get("tribe_cats") and "categories=" not in url:  # nästa-länken tappar kategorifiltret
            url += "&categories=" + cfg["tribe_cats"]
    return out


# ---------------------------------------------------------------- Musiikkitalo, Helsingfors (HKO, RSO, Sibelius-Akatemia)
# Programsidan /konsertit-ja-tapahtumat har hela kalendern som JSON i skriptvariabeln eventCalendarParams
# (månad -> dagar -> evenemang, med husets genrer). Pop, folk, rundvisningar och föredrag sorteras bort.

_MT_SKIP = re.compile(r"Pop ja rock|Kansanmusiikki|Esittelykierrokset|Keskustelutilaisuus|Luento|Tanssi|Avoin kenraaliharjoitus", re.I)


def fetch_musiikkitalo(house: dict, cfg: dict) -> list[Performance]:
    page = get_text("https://musiikkitalo.fi/konsertit-ja-tapahtumat")
    i = page.find("eventCalendarParams")
    data, _ = json.JSONDecoder().raw_decode(page[page.find("=", i) + 1:].lstrip())
    tz = ZoneInfo(house["tz"])
    out = []
    for month in (data.get("events") or {}).values():
        days = month.get("days") or []
        for day in (days.values() if isinstance(days, dict) else days):
            for e in day.get("events") or []:
                genres = e.get("genres") or []
                if not genres or any(_MT_SKIP.search(g) for g in genres):
                    continue
                if not e.get("dayUnix"):
                    continue
                d = datetime.fromtimestamp(e["dayUnix"] / 1000, tz).date().isoformat()
                tm = (e.get("startTime") or "").replace(".", ":")
                ts, sales = e.get("ticketStatus") or {}, e.get("ticketSales") or {}
                loc = ", ".join(e.get("location") or [])
                cat = " ".join(genres).replace("Klassinen musiikki", "klassisk").replace("Kuoromusiikki", "kör") \
                    .replace("Ooppera", "opera").replace("Lastentapahtumat", "Barn & familj").replace("Urkumusiikki", "orgel")
                out.append(Performance(
                    house_id=house["id"], title=clean(e.get("title")), date=d, time=tm if re.match(r"\d\d?:\d\d$", tm) else "",
                    genre=cat, venue="" if loc == "Konserttisali" else loc, url=e.get("permalink") or house["web"],
                    ticket_url=e.get("ticketsUrl") or sales.get("buyTicketsURL") or "",
                    status="installt" if ts.get("isCancelled") else ("utsalt" if sales.get("isSoldOut") else ""),
                    note=" ".join([cat, clean(e.get("excerpt"))]),
                ))
    return out


# ---------------------------------------------------------------- Musiikkitalo Fuuga, Åbo (Turun filharmoninen orkesteri)
# Evenemangssidans sökfunktion: POST /wp-json/karhu-content-filtered-search/v1/get-content med post_types "event".
# Datum ges som dag + finskt månadsnamn utan år; året är i år eller nästa år.

_FI_MONTHS = {m: i + 1 for i, m in enumerate(["tammikuuta", "helmikuuta", "maaliskuuta", "huhtikuuta", "toukokuuta",
                                              "kesäkuuta", "heinäkuuta", "elokuuta", "syyskuuta", "lokakuuta",
                                              "marraskuuta", "joulukuuta"])}
_FUUGA_SKIP = {"Pop", "Rock", "Indie", "Hip hop", "R&B", "Rap", "Iskelmä", "Kierrokset", "Talkshow", "Komedia", "Tanssi",
               "Elokuvakonsertti", "Elokuvamusiikki", "Viihdekonsertti"}


def fetch_fuuga(house: dict, cfg: dict) -> list[Performance]:
    import requests as _rq
    body = {"page": 1, "search_key": "", "filters": [], "post_types": "event", "show_only_terms": "",
            "dynamic_filters": "false", "filter_options": ["event-gen", "event-venue"], "lang": "fi", "meta": [],
            "posts_per_page": 500}
    r = _rq.post("https://www.musiikkitalofuuga.fi/wp-json/karhu-content-filtered-search/v1/get-content", json=body,
                 headers={"User-Agent": "EuropeanConcertHalls/1.0"}, timeout=40)
    r.raise_for_status()
    today = today_in(house["tz"])
    out = []
    for c in r.json().get("contentList") or []:
        e = c.get("data") or {}
        gens = [clean(g) for g in e.get("eventGen") or []]
        m = _FI_MONTHS.get((e.get("eventDateMonth") or "").lower())
        if not m or not str(e.get("eventDateDayNum", "")).isdigit() or (set(gens) & _FUUGA_SKIP and
                                                                        not {"Klassinen", "Jazz", "Sinfoniakonsertti"} & set(gens)):
            continue
        day = int(e["eventDateDayNum"])
        y = today.year if (m, day) >= (today.month, today.day) else today.year + 1
        venue = ", ".join(e.get("eventVenue") or [])
        if (e.get("title") or "").startswith("TFO") and "Kamarimusiikki" not in gens and "Lastenmusiikki" not in gens:
            gens.append("Sinfoniakonsertti")  # Turun filharmoninen orkesteri
        cat = " ".join(gens).replace("Sinfoniakonsertti", "orkester").replace("Kamarimusiikki", "kammermusik") \
            .replace("Kuoromusiikki", "kör").replace("Klassinen", "klassisk").replace("Lastenmusiikki", "Barn & familj")
        out.append(Performance(
            house_id=house["id"], title=clean(e.get("title")), date=f"{y}-{m:02d}-{day:02d}", time=e.get("eventTime") or "",
            genre=cat, venue="" if venue == "Konserttisali" else venue, url=e.get("url") or house["web"],
            ticket_url=e.get("buyLink") or "", status="utsalt" if e.get("capacityStatus") == "red" else "",
            note=cat,
        ))
    return out


# ---------------------------------------------------------------- Tampere-talo (Tampere Filharmonia)
# /wp-json/events/v1/feed: alla kommande evenemang (titel, beskrivning, start). Länk och genre (em_genre-koder i
# class_list) hämtas med /wp/v2/events?include=… ; genrekoderna står i /wp/v2/em_genre.

_TT_GENRE = {"4p": "klassisk", "4w": "orkester", "2d": "opera", "kuorot": "kör", "choral-music": "kör", "4b": "jazz",
             "10d": "familj"}
_TT_SKIP = {"4c", "4z", "2h", "2j", "2g", "2a", "3b", "4q", "4a", "4g", "11a", "2m", "2n", "2r", "2s", "7i", "seminaari"}


def fetch_tampere_talo(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.tampere-talo.fi/wp-json"
    feed = _j(f"{base}/events/v1/feed").get("events") or []
    ids = sorted({e["id"] for e in feed})
    info = {}
    for i in range(0, len(ids), 100):
        for e in _j(f"{base}/wp/v2/events", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100,
                                                     "_fields": "id,link,class_list"}):
            info[e["id"]] = e
    out = []
    for e in feed:
        meta = info.get(e["id"]) or {}
        cl = meta.get("class_list") or []
        codes = {x[len("em_genre-"):] for x in cl if x.startswith("em_genre-")}
        if "em_event_type-hide-event" in cl or not (codes & set(_TT_GENRE)) or (codes & _TT_SKIP and not codes & {"4p", "4w"}):
            continue
        start = e.get("start_date") or ""
        cat = " ".join(sorted({_TT_GENRE[c] for c in codes if c in _TT_GENRE}))
        if "em_location-tampere-filharmonia" in cl:
            cat += " orkester"
        out.append(Performance(
            house_id=house["id"], title=clean(e.get("title")), date=start[:10], time=start[11:16], genre=cat,
            url=meta.get("link") or house["web"], note=" ".join([cat, clean(e.get("description"))]),
        ))
    return out


# ---------------------------------------------------------------- Finlandiahuset (WordPress, tapahtumat med event_start_iso)

def fetch_finlandia(house: dict, cfg: dict) -> list[Performance]:
    out = []
    for p in range(1, 6):
        try:
            rows = _j("https://www.finlandiatalo.fi/wp-json/wp/v2/tapahtumat",
                      params={"per_page": 100, "lang": "fi", "tapahtuman-kategoria": 248, "page": p})
        except Exception:  # noqa: BLE001  (sidan efter den sista svarar 400)
            break
        for e in rows:
            if not e.get("event_start_iso"):
                continue
            day, tm = iso_to_local(e["event_start_iso"], house["tz"])
            title = re.sub(r"\s+\d{1,2}\.\d{1,2}\.\d{4}(\s+klo\s+[\d.:]+)?$", "", clean(e.get("title")))
            venue = clean(e.get("event_venue")).title()
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time="" if tm == "00:00" else tm,
                venue="" if venue == "Finlandia-Sali" else venue, url=e.get("link") or house["web"],
                note=clean((e.get("excerpt") or {}).get("rendered"))[:300],
            ))
        if len(rows) < 100:
            break
    return out


# ---------------------------------------------------------------- Kilden teater og konserthus, Kristiansand (KSO)
# /program/ visar alla föreställningar som kort med kategorier (Teater, Konsert, Klassisk, KSO, Kammerkonserter …),
# dag ("01. des"), klockslag och sal; året står bara i data-months ("desember-2027"). Bara KSO, klassiskt, opera,
# kammarkonserter, kör och jazz tas med.

_NO_MONTHS = {m: i + 1 for i, m in enumerate(["januar", "februar", "mars", "april", "mai", "juni", "juli", "august",
                                              "september", "oktober", "november", "desember"])}
_KILDEN_KEEP = {"Klassisk", "KSO", "Kammerkonserter", "Opera", "Kilden Vokalensemble", "Jazz"}
_KILDEN_SKIP = {"Filmkonsert", "Teater", "Musikal", "Humor", "Dans", "Ballett"}


def _kilden_hall(h: str) -> str:
    h = clean(h)
    return "" if h == "Konsertsalen" else ("Turné" if h.upper() == "TURNÈ" else h)


def fetch_kilden(house: dict, cfg: dict) -> list[Performance]:
    soup = BeautifulSoup(get_text("https://kilden.com/program/"), "lxml")
    out = []
    for c in soup.select(".list__item--event[data-months]"):
        tags = [t.get_text(strip=True) for t in c.select(".list__item--event__categories__category")]
        if not set(tags) & _KILDEN_KEEP or set(tags) & _KILDEN_SKIP:
            continue
        mon, _, year = c["data-months"].rpartition("-")
        day = re.match(r"\s*(\d{1,2})", c.select_one(".date").get_text() if c.select_one(".date") else "")
        if mon not in _NO_MONTHS or not year.isdigit() or not day:
            continue
        tm = re.search(r"(\d\d?)[:.](\d\d)", c.select_one(".time").get_text() if c.select_one(".time") else "")
        link = c.select_one("a[href]")
        hall = c.select_one(".list__item--event__hall span")
        btn = (c.select_one(".button__text").get_text(strip=True) if c.select_one(".button__text") else "").lower()
        cat = " ".join(tags).replace("KSO", "orkester").replace("Kammerkonserter", "kammermusik")
        out.append(Performance(
            house_id=house["id"], title=clean(c.select_one("h4").get_text()), date=f"{year}-{_NO_MONTHS[mon]:02d}-{int(day.group(1)):02d}",
            time=f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", genre=cat,
            venue=_kilden_hall(hall.get_text() if hall else ""), url=link["href"] if link else house["web"],
            status="utsalt" if "utsolgt" in btn else ("installt" if "avlyst" in btn else ""), note=cat,
        ))
    return out


# ---------------------------------------------------------------- Dresdner Philharmonie (Kulturpalast)
# /api/event/: säsongens alla konserter med husets kategori ("Sinfoniekonzert", "Kammerkonzert", "Schulkonzert" …),
# epoch-tid, sal och verk/medverkande.

_DD_SKIP = re.compile(r"Schulkonzert|Führung|Lesung|Literatur", re.I)


def fetch_dresden(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.dresdnerphilharmonie.de"
    tz = ZoneInfo(house["tz"])
    url, out = f"{base}/api/event/", []
    for page in range(1, 20):
        d = _j(url if page == 1 else f"{base}/api/event/?page={page}")
        for t in d.get("teaser") or []:
            x, te = t.get("extension") or {}, t.get("teaser") or {}
            label = x.get("label") or ""
            if not x.get("date") or _DD_SKIP.search(label):
                continue
            dt = datetime.fromtimestamp(int(x["date"]), tz)
            venue = clean(x.get("venue"))
            prog = " ".join(f"{p.get('composer', '')} {p.get('title', '')}" for p in x.get("program") or [])
            cast = " ".join(f"{c.get('name', '')} {c.get('role', '')}" for c in x.get("contributors") or [])
            out.append(Performance(
                house_id=house["id"], title=clean(te.get("title")), date=dt.date().isoformat(), time=dt.strftime("%H:%M"),
                genre=label.replace("Oper konzertant", "konzertant"), venue="" if venue == "Kulturpalast, Konzertsaal" else venue,
                url=base + ((te.get("link") or {}).get("url") or "/"),
                status="installt" if "abgesagt" in str(x.get("flag") or "").lower() else "",
                note=" ".join([label, clean(x.get("description")), prog, cast])[:600],
            ))
        if d.get("lastPage", True):
            break
    return out


# ---------------------------------------------------------------- Gasteig HP8 / Isarphilharmonie, München
# Gasteigs öppna evenemangsflöde (schema.org-Event i JSON, länkat från programsidan som "machine readable event feed"):
# /wp-json/api/events/upcoming?from=…&to=… ger högst ett par månader per anrop, så det hämtas i 60-dagarsbitar.

_GASTEIG_HALLS = {"Isarphilharmonie", "Kleiner Saal"}  # Saal X och Projektor: mest barnteater och film


def fetch_gasteig(house: dict, cfg: dict) -> list[Performance]:
    start = today_in(house["tz"])
    out, seen = [], set()
    for i in range(7):
        a, b = start + timedelta(days=60 * i), start + timedelta(days=60 * i + 59)
        d = _j("https://www.gasteig.de/wp-json/api/events/upcoming", params={"lang": "de", "from": a.isoformat(), "to": b.isoformat()})
        for e in d.get("events") or []:
            hall = ((e.get("location") or {}).get("name") or "").strip()
            if hall not in _GASTEIG_HALLS or not e.get("startDate"):
                continue
            day, tm = iso_to_local(e["startDate"], house["tz"])
            key = (e.get("url"), day, tm)
            if key in seen:
                continue
            seen.add(key)
            org = clean((e.get("organizer") or {}).get("name"))
            out.append(Performance(
                house_id=house["id"], title=clean(e.get("name")), date=day, time=tm,
                genre="orkester" if org == "Münchner Philharmoniker" else "", venue="" if hall == "Isarphilharmonie" else hall,
                url=e.get("url") or house["web"],
                status="installt" if "Cancelled" in (e.get("eventStatus") or "") else "",
                note=" ".join([org, clean(e.get("description"))[:300]]),
            ))
    return out


# ---------------------------------------------------------------- Liederhalle Stuttgart (eventkalenderns JSON)

_LH_JSON = ("https://liederhalle.de/events-json?tx_bbevents_events%5Baction%5D=list"
            "&tx_bbevents_events%5Bcontroller%5D=Event&tx_bbevents_events%5Bformat%5D=json")


def _unescape_u(t: str) -> str:
    """Beskrivningarna har dubbelkodade tecken ("\\u00E4")."""
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), t).replace("\\/", "/")


def fetch_liederhalle(house: dict, cfg: dict) -> list[Performance]:
    tz = ZoneInfo(house["tz"])
    url, out = _LH_JSON, []
    for _ in range(80):
        d = _j(url)
        for e in d.get("events") or []:
            if not str(e.get("startdate", "")).isdigit():
                continue
            dt = datetime.fromtimestamp(int(e["startdate"]), tz)
            cats = " ".join(c.get("title", "") for c in e.get("categories") or [])
            room = ", ".join(r.get("title", "") for r in e.get("txBbraumplanDomainModelRaum") or [])
            out.append(Performance(
                house_id=house["id"], title=clean(_unescape_u(e.get("title") or "")), date=dt.date().isoformat(),
                time=dt.strftime("%H:%M"), genre=cats, venue=room, url=e.get("link") or house["web"],
                status="installt" if str(e.get("canceled")) == "1" else "",
                note=" ".join([cats, clean(e.get("organizer")), clean(_unescape_u(e.get("description") or ""))[:300]]),
            ))
        url = (d.get("pagination") or {}).get("nextUrl")
        if not url:
            break
    return out


# ---------------------------------------------------------------- Tonhalle Düsseldorf (Düsseldorfer Symphoniker)
# /api/events?type=dynamic&size=500: alla kommande evenemang; konsertserien står i länken (/veranstaltung/<serie>/…).

_TH_SERIES = {"sternzeichen": "orkester", "junior-sternzeichen": "orkester", "meisterkonzerte": "orkester",
              "heinersdorff-sonderkonzerte": "", "faszination-klassik": "orkester", "fixsterne": "orkester",
              "das-symphonische-palais": "orkester", "sternstunden": "", "piano-solo": "Recital", "raumstation": "kammermusik",
              "supernova": "orkester", "cafe-konzert": "", "big-bang-junge-tonhalle": "orkester", "ignition": "orkester",
              "plutino": "Barn & familj", "sterntaler": "Barn & familj", "himmelblau": "Barn & familj",
              "sternschnuppen": "Barn & familj", "familienmusikfest": "Barn & familj", "relaxed-perfomances": "orkester"}


def fetch_tonhalle(house: dict, cfg: dict) -> list[Performance]:
    d = _j("https://www.tonhalle.de/api/events", params={"type": "dynamic", "size": 500, "from": 0})
    out = []
    for e in d.get("events") or []:
        link = e.get("link") or ""
        series = link.split("/")[2] if link.count("/") >= 3 else ""
        if series not in _TH_SERIES:
            continue
        title, sub = clean(e.get("title")), clean(e.get("subTitle"))
        if sub and sub.lower() not in title.lower() and len(title) < 60:
            title = f"{title} – {sub}"
        for iso in e.get("isoDateStrings") or []:
            day, tm = iso_to_local(iso, house["tz"])
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=tm, genre=_TH_SERIES[series],
                url="https://www.tonhalle.de" + link, ticket_url=e.get("ticketLink") or "", note=series.replace("-", " "),
            ))
    return out


# ---------------------------------------------------------------- Het Concertgebouw, Amsterdam (Craft CMS, öppen GraphQL)
# cms.concertgebouw.nl/api svarar utan nyckel. Konserterna: entries(section:"event") med eventDate och sal;
# genren (Orkest, Kamermuziek, Vocaal, Jazz, Pop …) från kalenderns sökning (elasticSearch med genresFacet), en fråga per genre.

def _cg(query: str, variables: dict | None = None) -> dict:
    import requests as _rq
    r = _rq.post("https://cms.concertgebouw.nl/api", json={"query": query, "variables": variables or {}},
                 headers={"User-Agent": "EuropeanConcertHalls/1.0"}, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("errors"):
        raise RuntimeError(str(d["errors"])[:200])
    _time.sleep(_DELAY)
    return d["data"]


def fetch_concertgebouw(house: dict, cfg: dict) -> list[Performance]:
    today = today_in(house["tz"]).isoformat()
    rng = {"d": f"gte {today}T00:00:00Z"}
    facets = _cg('query($d:[String]){ elasticSearch(site:"nlDefault", section:"event", eventEndDateRange:$d)'
                 '{ facets(limit:1024){ genres { label: value } } } }', rng)["elasticSearch"]["facets"]["genres"]
    genres: dict[str, list[str]] = {}
    for g in (f["label"] for f in facets):
        hits = _cg('query($d:[String], $g:[String]){ elasticSearch(site:"nlDefault", section:"event", eventEndDateRange:$d, '
                   'genresFacet:$g){ hits(limit:1024){ uri } } }', {**rng, "g": [g]})["elasticSearch"]["hits"]
        for h in hits:
            genres.setdefault(h["uri"], []).append(g)
    entries = _cg('{ entries(section:"event", limit:3000, eventDate:">= %s", orderBy:"eventDate ASC")'
                  '{ title uri url ... on event_default_Entry { eventDate room { title } } } }' % today)["entries"]
    out = []
    for e in entries:
        if not e.get("eventDate") or not e.get("url"):
            continue
        gs = genres.get(e["uri"], [])
        if not gs or set(gs) <= {"Pop", "Filmmuziek", "Global", "Kleinkunst", "Overig"}:
            continue
        day, tm = iso_to_local(e["eventDate"], house["tz"])
        room = ", ".join(r.get("title", "") for r in e.get("room") or [])
        cat = " ".join(gs).replace("Orkest", "orkest").replace("Vocaal", "kör").replace("Familieconcert", "Barn & familj") \
            .replace("Oude muziek", "kamermuziek")
        out.append(Performance(
            house_id=house["id"], title=clean(e.get("title")), date=day, time=tm, genre=cat,
            venue="" if room == "Grote Zaal" else room, url=e["url"], note=cat,
        ))
    return out


# ---------------------------------------------------------------- Muziekgebouw Eindhoven (MGE)
# /event_feed_json/: alla evenemang med huvudgenre (Klassiek, Jazz, Pop …), taggar och alla tider med sal och biljettläge.

def fetch_mge(house: dict, cfg: dict) -> list[Performance]:
    d = _j("https://mge.nl/event_feed_json/")
    ev = d.get("events") or {}
    out = []
    for e in (ev.values() if isinstance(ev, dict) else ev):
        main = list((e.get("main_genre") or {}).values()) if isinstance(e.get("main_genre"), dict) else []
        if not {"Klassiek", "Jazz"} & set(main):
            continue
        tags = list((e.get("tags") or {}).values()) if isinstance(e.get("tags"), dict) else []
        title, sub = clean(e.get("title")), clean(e.get("subtitle"))
        if sub and len(title) < 50 and sub.lower() not in title.lower():
            title = f"{title} – {sub}"
        cat = " ".join(main + tags).replace("Orkestmuziek", "orkest").replace("Koormuziek", "kör").replace("Kids", "Barn & familj")
        for t in e.get("times") or []:
            st = str(t.get("program_start") or "")
            if not re.fullmatch(r"\d{12}", st):
                continue
            lab = (t.get("status_label") or "").lower()
            loc = clean(t.get("location"))
            out.append(Performance(
                house_id=house["id"], title=title, date=f"{st[:4]}-{st[4:6]}-{st[6:8]}", time=f"{st[8:10]}:{st[10:12]}",
                genre=cat, venue="" if loc == "Grote zaal" else loc, url=e.get("permalink") or house["web"],
                ticket_url=t.get("ticket_link") or "",
                status="utsalt" if "uitverkocht" in lab else ("installt" if "geannuleerd" in lab or "afgelast" in lab else ""),
                note=" ".join([cat, clean(e.get("intro"))])[:400],
            ))
    return out


# ---------------------------------------------------------------- Philharmonie Luxembourg
# /en/programme?page=N visar 16 konserter per sida (knappen "Load more" hämtar samma sidor). Varje kort har husets
# taggar: Symphonic, Chamber, Recital, Vocal, Jazz / Blues, Baroque … och åldersgrupper för barnprogrammet.
# World, Pop / Rock, Electronic och Film tas inte med; barnprogram bara när en musiktagg visar att det är en konsert.

_LUX_GENRE = [("Jazz / Blues", "Jazz"), ("Vocal", "Kör & vokal"), ("Recital", "Recital"), ("Chamber", "Kammarmusik"),
              ("Symphonic", "Orkester"), ("Baroque", "barock")]
_LUX_SKIP = {"World", "Pop / Rock", "Electronic", "Film"}
_LUX_MUSIC = {"Symphonic", "Chamber", "Recital", "Vocal", "Jazz / Blues", "Baroque"}


def fetch_philharmonie_lu(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.philharmonie.lu"
    out = []
    for page in range(1, 31):
        soup = BeautifulSoup(get_text(f"{base}/en/programme?page={page}"), "lxml")
        items = soup.select("li.c-event-list-item")
        if not items:
            break
        for li in items:
            tags = {clean(t.get_text()) for t in li.select(".tag-list__tag")}
            kids = any(re.search(r"\d+\s*[–-]\s*\d+ years", t) for t in tags)
            if tags & _LUX_SKIP or (kids and not tags & _LUX_MUSIC):
                continue
            tm = li.select_one("time[datetime]")
            m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", tm["datetime"]) if tm else None
            h5 = li.select_one("h5")
            if not m or not h5:
                continue
            clock = li.select_one(".event-list-item__date-time")
            sub = li.select_one(".event-list-item__subtitle")
            title, sub = clean(h5.get_text(" ")), clean(sub.get_text(" ")) if sub else ""
            if sub and sub.lower() not in title.lower() and len(title) < 60:
                title = f"{title} – {sub}"
            link = li.select_one("a.event-list-item__content[href]")
            ticket = li.select_one("a.c-ticket-button[href]")
            venue = li.select_one(".event-list-item__label")
            genre = "Barn & familj" if kids else next((g for t, g in _LUX_GENRE if t in tags), "")
            out.append(Performance(
                house_id=house["id"], title=title, date=f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}",
                time=clean(clock.get_text()) if clock else "", genre=genre,
                venue=clean(venue.get_text(" ")) if venue else "",
                url=base + link["href"] if link else house["web"], ticket_url=ticket["href"] if ticket else "",
                status="utsalt" if "sold out" in li.get_text(" ").lower() and not ticket else "",
                note=" ".join(sorted(tags)),
            ))
        _time.sleep(0.5)
    return out


# ---------------------------------------------------------------- Ulster Orchestra (Ulster Hall, Belfast)
# Ulster Halls egen lista är mest pop, komik och Waterfronts teater, utan klockslag. Hallens orkester, Ulster Orchestra,
# visar alla sina konserter på en sida (www.ulsterorchestra.org.uk/whats-on/): sal, datum och tid på varje kort.
# Bara konserterna i Belfast tas med; Pops-serien (filmmusik, pop, Bond) hoppas över.

def fetch_ulster_orchestra(house: dict, cfg: dict) -> list[Performance]:
    soup = BeautifulSoup(get_text("https://www.ulsterorchestra.org.uk/whats-on/"), "lxml")
    out = []
    for it in soup.select("div.e-loop-item"):
        cls = " ".join(it.get("class", []))
        if "event_category-pops-series" in cls:
            continue
        parts = [clean(x) for x in it.stripped_strings]
        when = next((x for x in parts if re.fullmatch(r"\d{1,2} [A-Z][a-z]+ \d{4} \d{1,2}:\d\d", x)), "")
        if not when or len(parts) < 3:
            continue
        dt = datetime.strptime(when, "%d %B %Y %H:%M")
        title, place = parts[0], parts[1]
        if not place.endswith("Belfast"):
            continue
        link = it.select_one('a[href*="/whats-on/"]')
        ticket = next((a["href"] for a in it.select("a[href]") if "Book" in a.get_text()), "")
        out.append(Performance(
            house_id=house["id"], title=title, date=dt.strftime("%Y-%m-%d"), time=dt.strftime("%H:%M"),
            # Orkesterns egna konserter: orkester om inte titeln säger annat (Messiah, opera …)
            genre=classify(title) or "Orkester", venue=re.sub(r",\s*Belfast$", "", place),
            url=link["href"] if link else house["web"], ticket_url=ticket,
            status="utsalt" if "SOLD OUT" in parts else "",
            note=" ".join(c.split("-", 1)[1].replace("-", " ") for c in it.get("class", [])
                          if c.startswith(("event_category-", "composers-"))),
        ))
    return out


# ---------------------------------------------------------------- Koningin Elisabethzaal, Antwerpen
# /nl/programma/?p=N listar allt i salen (17 per sida) med datum men utan klockslag. Antwerp Symphony Orchestras egen
# webbplats ställer besökare i kö (BunnyCDN) och används inte; orkesterns konserter känns igen på länken dit.

_NL_MON = {"jan": 1, "feb": 2, "mrt": 3, "maa": 3, "apr": 4, "mei": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
           "okt": 10, "nov": 11, "dec": 12}


def fetch_elisabethzaal(house: dict, cfg: dict) -> list[Performance]:
    out, seen = [], set()
    for page in range(1, 21):
        try:
            html = get_text(f"https://www.koninginelisabethzaal.be/nl/programma/?p={page}")
        except Exception:  # sidan efter den sista ger 404
            break
        soup = BeautifulSoup(html, "lxml")
        items = soup.select("div.item")
        new = 0
        for it in items:
            link = it.select_one("a.item__title[href]")
            date_el = it.select_one(".item__date")
            m = re.match(r"(\d{1,2}) (\w{3})\w* (\d{4})", clean(date_el.get_text())) if date_el else None
            if not link or not m or m.group(2).lower() not in _NL_MON:
                continue
            day = f"{m.group(3)}-{_NL_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
            title = clean(link.get_text(" "))
            if (title, day) in seen:
                continue
            seen.add((title, day))
            new += 1
            sub = it.select_one(".item__subtitle")
            sub = clean(sub.get_text(" ")) if sub else ""
            aso = "antwerpsymphonyorchestra.be" in link["href"]
            out.append(Performance(
                house_id=house["id"], title=f"{title} – {sub}" if sub and len(title) < 50 else title, date=day, time="",
                genre=classify(f"{title} {sub}") or ("Orkester" if aso else ""),
                url=link["href"], note=("Antwerp Symphony Orchestra " if aso else "") + sub,
            ))
        if not new:
            break
        _time.sleep(0.5)
    return out


# ---------------------------------------------------------------- Salle Philharmonique, Liège (OPRL)
# /fr/concerts?page=N (Drupal, räknas från 0) listar orkesterns konserter med datum, klockslag ("20h00"), plats och
# taggar (Symphonique, Musique de chambre, Baroque …). Bara konserterna i Liège tas med; turnéerna hoppas över.

def fetch_oprl(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.oprl.be"
    out, seen = [], set()
    for page in range(0, 15):
        soup = BeautifulSoup(get_text(f"{base}/fr/concerts?page={page}"), "lxml")
        new = 0
        for c in soup.select("div.node__content"):
            a = c.select_one("h2 a[href]")
            place = c.select_one(".field--name-field-lieu")
            place = clean(place.get_text(" ")) if place else ""
            if not a or not place.lower().startswith("liège"):
                continue
            title = clean(a.get_text(" "))
            tags = [clean(x.get_text()) for x in c.select(".field--name-field-hashtags a, .field--name-field-series a")]
            for item in c.select(".field--name-field-date > .field__item"):
                d = item.select_one("time.datetime[datetime]")
                if not d or not re.fullmatch(r"\d{4}-\d\d-\d\d", d["datetime"]):
                    continue
                hours = [re.sub(r"(\d+)h(\d+)", lambda m: f"{int(m.group(1)):02d}:{m.group(2)}", clean(t.get_text()))
                         for t in item.select(".concert-hours time")] or [""]
                for tm in hours:
                    k = (a["href"], d["datetime"], tm)
                    if k in seen:
                        continue
                    seen.add(k)
                    new += 1
                    out.append(Performance(
                        house_id=house["id"], title=title, date=d["datetime"], time=tm,
                        genre="", venue=re.sub(r"^Liège,\s*", "", place).replace("Salle Philharmonique", ""),
                        url=base + a["href"], note=" ".join(tags),
                    ))
        if not new:
            break
        _time.sleep(0.5)
    return out


# ---------------------------------------------------------------- Musikverein Graz (Grazer Congress, Stefaniensaal)
# Konsertsidan laddas med skript, men WordPress-typen "konzerte" är öppen: /wp-json/wp/v2/konzerte. Titeln börjar med
# datumet ("[14.12.2026] • Orchesterkonzert • …") och klassen zyklen-… är serien. Klockslag och sal ("Uhrzeit: 19.30 –
# 21.30 Uhr  Ort: Stefaniensaal") finns bara på konsertens egen sida, som hämtas för de kommande konserterna.

_MVG_SERIES = {"orchesterkonzerte": "Orkester", "kammermusik": "Kammarmusik", "liederabende": "Recital",
               "amabile": "Barn & familj", "solistenkonzerte": "", "festkonzerte": "", "soiree": ""}


def fetch_musikverein_graz(house: dict, cfg: dict) -> list[Performance]:
    import html as _html
    base = "https://musikverein-graz.at"
    today = today_in(house["tz"]).isoformat()
    rows = []
    for page in range(1, 6):
        try:
            d = _j(f"{base}/wp-json/wp/v2/konzerte", params={"per_page": 100, "page": page})
        except Exception:  # sidan efter den sista ger 400
            break
        if not d:
            break
        rows += d
    out = []
    for e in rows:
        t = clean(_html.unescape((e.get("title") or {}).get("rendered", "")))
        m = re.match(r"\[(\d{1,2})\.(\d{1,2})\.(20\d\d)\]\s*(.*)", t)
        if not m:
            continue
        day = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        series = next((c.removeprefix("zyklen-") for c in e.get("class_list") or [] if c.startswith("zyklen-")), "")
        if day < today or series not in _MVG_SERIES:
            continue
        parts = [x.strip() for x in re.split(r"\s*•\s*", m.group(4)) if x.strip()]
        kind = parts[0] if len(parts) > 1 else ""
        if re.search(r"schulkonzert", m.group(4), re.I):
            continue  # skolkonserter är inte öppna för publiken
        title = " • ".join(parts[1:] if kind and re.search(r"konzert|abend|klassik um", kind, re.I) else parts)
        tm, venue = "", ""
        try:
            page = re.sub(r"\s+", " ", BeautifulSoup(get_text(e["link"]), "lxml").get_text(" "))
            mt = re.search(r"Uhrzeit:\s*(\d{1,2})[.:](\d\d)", page)
            tm = f"{int(mt.group(1)):02d}:{mt.group(2)}" if mt else ""
            mv = re.search(r"Ort:\s*(Stefaniensaal|Kammermusiksaal|Saal Steiermark|Grazer Oper|Oper Graz|[A-ZÄÖÜ]\S+)", page)
            venue = mv.group(1) if mv else ""
            _time.sleep(0.3)
        except Exception:
            pass
        out.append(Performance(
            house_id=house["id"], title=title, date=day, time=tm, genre=_MVG_SERIES[series],
            venue=venue, url=e["link"], note=f"{kind} {series}",
        ))
    return out


# ---------------------------------------------------------------- Styriarte & Recreation, Graz (Helmut List Halle m.fl.)
# Helmut List Halles egen kalender (tribe) är nästan bara kabaré och musikaler; de klassiska konserterna där och i
# Stefaniensaal, Minoritensaal m.fl. ges av Styriarte (festivalen, orkestern Recreation, Psalm, Meerschein).
# Programsidan hämtar listan från /api/filtered-program (öppen, utan nyckel): HTML-kort med datum (utan år), veckodag
# och tid, titel (h3), sal och taggar (Konzert, Kinderzimmer, Outdoor, Lesung, Musiktheater + festivalen).

_STY_OUTSIDE = r"stainz|pöllau|trofaiach|leoben|bruck|waxenegg|schöckl"


def fetch_styriarte(house: dict, cfg: dict) -> list[Performance]:
    base = "https://styriarte.com"
    today = today_in(house["tz"])
    end = today.replace(year=today.year + 1, month=12, day=31)
    out = []
    for page in range(1, 40):
        d = _j(f"{base}/api/filtered-program", params={
            "page": page, "filterTicketsAvailable": "false", "startDate": today.isoformat(),
            "endDate": end.isoformat(), "currentLocale": "default"})
        soup = BeautifulSoup(d.get("results") or "", "lxml")
        for li in soup.select("li.js-event-teaser-item"):
            tags = {t.get("title") for t in li.select("[title]") if t.get("title")}
            if "Konzert" not in tags and "Musiktheater" not in tags:
                continue  # stadsvandringar, uppläsningar
            h3 = li.select_one("h3")
            dm = li.select_one("div.headline")
            tm = li.select_one("div.text-program")
            ven = li.select_one("div.text-program.uppercase")
            m = re.match(r"(\d{1,2})\.(\d{1,2})\.", clean(dm.get_text())) if dm else None
            if not h3 or not m:
                continue
            venue = clean(ven.get_text(" ")).replace("\xad", "") if ven else ""
            if re.search(_STY_OUTSIDE, venue, re.I):
                continue
            day, mon = int(m.group(1)), int(m.group(2))
            year = today.year if (mon, day) >= (today.month, today.day) else today.year + 1
            t = re.search(r"(\d{1,2}):(\d\d)", tm.get_text()) if tm else None
            link = li.select_one('a[href^="/produktionen/"]')
            ticket = li.select_one("a.js-tr-ticket-event[href]")
            desc = li.select_one("div.text-copy")
            festival = next((x for x in ("Recreation", "Styriarte", "Psalm", "Meerschein") if x in tags), "")
            out.append(Performance(
                house_id=house["id"], title=clean(h3.get_text(" ")).replace("\xad", ""),
                date=f"{year}-{mon:02d}-{day:02d}", time=f"{int(t.group(1)):02d}:{t.group(2)}" if t else "",
                genre="Barn & familj" if "Kinderzimmer" in tags else "", venue=venue,
                url=base + link["href"] if link else base + "/programm", ticket_url=ticket["href"] if ticket else "",
                note=" ".join([festival, "Orchester Recreation" if festival == "Recreation" else "",
                               clean(desc.get_text(" ")) if desc else ""])[:400],
            ))
        if page >= int(d.get("last_page") or 1):
            break
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Festspielhaus St. Pölten
# Programsidan (Nuxt) hämtar /de/api/events/?date=…&page_size=… (öppen JSON): namn, undertitel, start med tidszon,
# sal och taggar (Klassik, Jazz, Vokal, Tonkünstler-Orchester, Familie, Tanz, Schulvorstellung …).
# Med: Klassik eller Jazz. Bort: dans, skol- och förskoleföreställningar.

def fetch_festspielhaus_stp(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.festspielhaus.at"
    url = f"{base}/de/api/events/"
    params = {"date": f"{today_in(house['tz']).isoformat()}T00:00:00Z", "page": 1, "page_size": 100}
    out = []
    for _ in range(20):
        d = _j(url, params=params)
        for e in d.get("results") or []:
            tags = {clean(t.get("name") if isinstance(t, dict) else t) for t in e.get("tags") or []}
            if not tags & {"Klassik", "Jazz"} or tags & {"Tanz", "Schulvorstellung", "Kindergartenvorstellung"}:
                continue
            m = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", e.get("date_start") or "")
            if not m:
                continue
            sub = clean(re.sub(r"<[^>]+>", " ", e.get("subtitle") or ""))
            title = clean(e.get("name"))
            slug = (e.get("slug") or {}).get("de") if isinstance(e.get("slug"), dict) else e.get("slug")
            room = e.get("room") or {}
            if "Familie" in tags:
                genre = "Barn & familj"
            elif "Jazz" in tags:
                genre = "Jazz"
            else:  # titeln först (Mozart-Requiem är kör även med Tonkünstler), sedan husets taggar
                genre = classify(title) or ("Orkester" if "Tonkünstler-Orchester" in tags else
                                            "Kör & vokal" if "Vokal" in tags else "")
            out.append(Performance(
                house_id=house["id"], title=f"{title} – {sub}" if sub and len(title) < 50 else title,
                date=m.group(1), time=m.group(2), genre=genre,
                venue=clean(room.get("name") if isinstance(room, dict) else room or ""),
                url=f"{base}/de/programm/{slug}/{e['id']}" if slug else f"{base}/de/programm",
                ticket_url=e.get("ticket_url") or "", note=" ".join(sorted(tags)),
            ))
        if not d.get("next"):
            break
        params["page"] += 1
    return out


# ---------------------------------------------------------------- Oper Graz: konserterna
# /spielplan/kalender/ listar hela säsongen: div.top med typ (pre__title: Konzert, Oper, Ballett, Gastspiel …), titel,
# undertitel och "Sa. 05.12.2026 17:00 bis … Opernhaus Hauptbühne". Opera, operett, balett och musikal hör till
# operaappen; här bara Konzert och gästspel. Musikvereinskonzerte finns redan under Musikverein Graz.

def fetch_oper_graz(house: dict, cfg: dict) -> list[Performance]:
    base = "https://oper-graz.buehnen-graz.com"
    soup = BeautifulSoup(get_text(f"{base}/spielplan/kalender/"), "lxml")
    out = []
    for top in soup.select("div.top"):
        pre, h3, data = top.select_one(".pre__title"), top.select_one("h3"), top.select_one("p.data")
        if not (pre and h3 and data):
            continue
        kind = clean(pre.get_text(" "))
        if not re.match(r"(Konzert|Gastspiel)\b", kind):
            continue
        title = clean(h3.get_text(" "))
        if re.search(r"musikvereinskonzert|musikverein", title, re.I):
            continue
        lines = [clean(x) for x in data.get_text("\n").split("\n") if clean(x)]
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", data.get_text())
        t = re.search(r"\b(\d{1,2}):(\d\d)", data.get_text())
        if not m:
            continue
        venue = next((x for x in lines if not re.search(r"\d{2}\.\d{2}\.\d{4}|\d:\d\d", x)), "")
        sub = top.select_one(".sub__title")
        link = h3.find_parent("a")
        ticket = top.select_one('a[href*="ticketzentrum"]')
        out.append(Performance(
            house_id=house["id"], title=title, date=f"{m.group(3)}-{m.group(2)}-{m.group(1)}",
            time=f"{int(t.group(1)):02d}:{t.group(2)}" if t else "",
            genre="Kammarmusik" if re.search(r"kammerkonzert|espressokonzert|soirée", title, re.I) else "",
            venue=venue.replace("Opernhaus ", "").replace("Hauptbühne", ""),
            url=base + link["href"] if link and link["href"].startswith("/") else (link["href"] if link else base),
            ticket_url=ticket["href"] if ticket else "",
            note=" ".join([kind, clean(sub.get_text(" ")) if sub else ""]),
        ))
    return out


# ---------------------------------------------------------------- Tiroler Landestheater & Tiroler Symphonieorchester
# Spelplanen hämtas från /dynamic-search/schedule/j-schedule (öppen JSON, 25 per sida): titel, start (unix-tid),
# scen, sektioner (Konzert, Musiktheater, Junges Theater …) och orkesterns egna taggar i "tsoi" (Symphoniekonzerte,
# Kammermusik, ZUGABE = barn och unga). Med: sektionen Konzert och orkesterns symfoni- och kammarkonserter.
# Opera och dans hör till operaappen; skolföreställningar, genrepetitioner och konserter utanför Innsbruck tas inte med.

def fetch_landestheater(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.landestheater.at"
    tz = ZoneInfo(house["tz"])
    start = datetime.combine(today_in(house["tz"]), datetime.min.time(), tz)
    end = start + timedelta(days=540)
    out, seen = [], set()
    for page in range(1, 60):
        d = (_j(f"{base}/dynamic-search/schedule/j-schedule", params={
            "sections": "", "subscriptions": "", "attributes": "", "page": page, "search": "",
            "startDate": int(start.timestamp()), "endDate": int(end.timestamp()), "premiere": 0, "freeentry": 0,
            "showPastActivities": 0, "ages": "", "stages": "", "tsoi": "", "configId": 37802,
            "preselectConfigId": 37803, "useDate": "false"}) or {}).get("activitiesData") or {}
        acts = [a for v in (d.get("activities") or {}).values() for a in v]
        if not acts:
            break
        for a in acts:
            if a.get("id") in seen:
                continue
            seen.add(a.get("id"))
            sections, tsoi = set(a.get("sections") or []), set(a.get("tsoi") or [])
            kind, stage = a.get("activityType") or "", clean(a.get("stage"))
            if not ("Konzert" in sections or tsoi & {"Symphoniekonzerte", "Kammermusik"}):
                continue
            if re.search(r"schulvorstellung|generalprobe", kind, re.I) or "Innsbruck" not in stage and "Großes Haus" not in stage:
                continue
            when = datetime.fromtimestamp(int(a["start"]), tz)
            desc = clean(re.sub(r"<[^>]+>", " ", a.get("description") or ""))
            genre = ("Orkester" if "Symphoniekonzerte" in tsoi else "Kammarmusik" if "Kammermusik" in tsoi else
                     "Barn & familj" if "Junges Theater" in sections or "ZUGABE" in tsoi else "")
            try:
                ticket = json.loads(a.get("ticketInfo") or "{}").get("ticketLink") or ""
            except ValueError:
                ticket = ""
            out.append(Performance(
                house_id=house["id"], title=clean(a.get("title")), date=when.strftime("%Y-%m-%d"),
                time=when.strftime("%H:%M") if a.get("publishStartTime", True) else "", genre=genre,
                venue=stage.replace("Haus der Musik Innsbruck, ", "Haus der Musik, ").replace("Congress Innsbruck, ", "Congress, "),
                url=base + (a.get("production_link") or "/spielplan"), ticket_url=ticket,
                note=" ".join(["Tiroler Symphonieorchester Innsbruck" if "Symphoniekonzerte" in tsoi else "",
                               " ".join(sorted(sections | tsoi)), desc])[:400],
            ))
        if len(seen) >= int(d.get("total_count") or 0):
            break
        _time.sleep(0.3)
    return out


# ---------------------------------------------------------------- Großes Festspielhaus Salzburg
# Två arrangörer med öppna listor; bara det som spelas i Großes Festspielhaus tas med:
# - Kulturvereinigung: /de/event-calendar-data (JSON, nyckel "dag-år", HTML per dag med titel, sal, tid och länk).
# - Osterfestspiele: /programm/kalender (datumblock med titel, medverkande, tid, sal). Operan hör till operaappen.
# Salzburger Festspiele (sommaren) laddar kalendern med skript och är inte med här.

_DE_MON = {"jänner": 1, "januar": 1, "februar": 2, "märz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7,
           "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12}


def fetch_grosses_festspielhaus(house: dict, cfg: dict) -> list[Performance]:
    out = []
    # Kulturvereinigung
    base = "https://www.kulturvereinigung.com"
    data = _j(f"{base}/de/event-calendar-data")
    for key, v in (data or {}).items():
        m = re.fullmatch(r"(\d+)-(\d{4})", key)
        if not m:
            continue
        day = (datetime(int(m.group(2)), 1, 1) + timedelta(days=int(m.group(1)) - 1)).strftime("%Y-%m-%d")
        soup = BeautifulSoup(v.get("content") or "", "lxml")
        for det in soup.select("div.calendar__day__detail"):
            h2, fm = det.select_one("h2"), det.select_one("div.font-medium")
            venue = clean(fm.find(string=True, recursive=False)) if fm else ""
            if not h2 or "Festspielhaus" not in venue:
                continue
            tm = det.select_one(".calendar__day__detail__time")
            t = re.search(r"(\d{1,2}):(\d\d)", tm.get_text()) if tm else None
            facts = det.select_one(".calendar__day__detail__facts")
            link = det.select_one('a[href*="_e_"]')
            out.append(Performance(
                house_id=house["id"], title=clean(h2.get_text(" ")), date=day,
                time=f"{int(t.group(1)):02d}:{t.group(2)}" if t else "", genre="", venue="",
                url=base + link["href"] if link else base, note="Kulturvereinigung " + (clean(facts.get_text(" ")) if facts else ""),
            ))
    # Osterfestspiele
    soup = BeautifulSoup(get_text("https://osterfestspiele.at/programm/kalender"), "lxml")
    for block in soup.select("div.m-calendar__date-block"):
        md = re.search(r"(\d{1,2})\.\s*([A-Za-zäÄ]+)\s+(\d{4})", block.get_text(" "))
        if not md or md.group(2).lower() not in _DE_MON:
            continue
        day = f"{md.group(3)}-{_DE_MON[md.group(2).lower()]:02d}-{int(md.group(1)):02d}"
        for it in block.select("div.m-calendar__item"):
            a = it.select_one(".m-calendar__info a")
            ven = it.select_one(".m-calendar__datetime a")
            tm = it.select_one(".m-calendar__datetime-time")
            if not a or not ven or "Großes Festspielhaus" not in ven.get_text():
                continue
            sub = a.select_one("p")
            sub_txt = clean(sub.get_text(" ")) if sub else ""
            if sub:
                sub.extract()
            title = clean(a.get_text(" "))
            if re.search(r"walküre|matinee", title, re.I):
                continue  # operan hör till operaappen
            t = re.search(r"(\d{1,2}):(\d\d)", tm.get_text()) if tm else None
            ticket = it.select_one(".m-calendar__tickets a[href]")
            out.append(Performance(
                house_id=house["id"], title=f"Osterfestspiele: {title}", date=day,
                time=f"{int(t.group(1)):02d}:{t.group(2)}" if t else "", genre="", venue="",
                url=a["href"], ticket_url=ticket["href"] if ticket else "", note=sub_txt,
            ))
    return out


# ---------------------------------------------------------------- Festspielhaus Bregenz (Symphonieorchester Vorarlberg)
# Används av fetch_festspielhaus_bregenz för titlarna på orkesterns konserter i huset. Orkesterns kalender: /konzerte/kalender (Drupal) med serie, titel ("Konzert 4"), datum, sal och
# tid. Konsertsidans bilder (title="Leo McFall", alt="© fotograf") ger dirigent och solister till titeln.

def fetch_sov_bregenz(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.sov.at"
    soup = BeautifulSoup(get_text(f"{base}/konzerte/kalender"), "lxml")
    out = []
    for row in soup.select("div.views-row"):
        ven = row.select_one(".views-field-field-veranstaltungsort")
        a = row.select_one(".views-field-title a[href]")
        d = row.select_one(".views-field-field-datum time[datetime]")
        t = row.select_one(".views-field-field-datum-1")
        if not (ven and a and d) or "Bregenz" not in ven.get_text():
            continue
        tm = re.search(r"(\d{1,2})[.:](\d\d)", t.get_text()) if t else None
        title = clean(a.get_text(" "))
        url = a["href"] if a["href"].startswith("http") else base + a["href"]
        try:
            page = BeautifulSoup(get_text(url), "lxml")
            names = []
            for img in page.select("img[title]"):  # title = den avbildade, alt = fotografen
                n = clean(img["title"])
                if n and len(n) < 40 and n not in names and "©" not in n:
                    names.append(n)
            if names:
                title = f"{title} – {', '.join(names[:3])}"
        except Exception:
            pass
        series = row.select_one(".views-field-field-veranstaltungsreihe")
        out.append(Performance(
            house_id=house["id"], title=title, date=d["datetime"][:10],
            time=f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", genre="Orkester", venue="", url=url,
            note="Symphonieorchester Vorarlberg " + (clean(series.get_text(" ")) if series else ""),
        ))
    return out


# Festspielhusets egen kalender (www.festspielhausbregenz.com/eventkalender/): alla evenemang i huset med titel,
# kategori (Kulturelle/Gesellschaftliche Veranstaltung, Kongress …) och datum. Starttid och sal finns på evenemangets
# sida ("Sa 05.12.2026, Beginn 19:30 Uhr  Raum Großer Saal"). Bara kulturella evenemang; resten (pop, shower, balett)
# sorteras bort i det vanliga filtret (strict). Symphonieorchester Vorarlbergs konserter får titeln från orkesterns sida.

_DE_MON_SHORT = {**_DE_MON, "jän": 1, "jan": 1, "feb": 2, "mär": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
                 "okt": 10, "nov": 11, "dez": 12}


def fetch_festspielhaus_bregenz(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.festspielhausbregenz.com"
    soup = BeautifulSoup(get_text(f"{base}/eventkalender/"), "lxml")
    skip = re.compile(cfg.get("skip") or r"(?!x)x", re.I)
    details: dict[str, str] = {}
    out = []
    for item in soup.select("div.galleryItem"):
        head = item.select_one(".galleryHeadline")
        spans = [clean(x.get_text()) for x in item.select(".galleryText p span")]
        link = item.select_one("a[href]")
        if not head or len(spans) < 2 or spans[0] != "Kulturelle Veranstaltung":
            continue
        title = clean(head.get_text(" "))
        m = re.match(r"(\d{1,2})\.\s*([A-Za-zäÄ]+)\s+(\d{4})", spans[1])
        if not m or m.group(2).lower() not in _DE_MON_SHORT or skip.search(title):
            continue
        day = f"{m.group(3)}-{_DE_MON_SHORT[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
        url = base + link["href"] if link and link["href"].startswith("/") else base + "/eventkalender/"
        if url not in details:
            try:
                details[url] = re.sub(r"\s+", " ", BeautifulSoup(get_text(url), "lxml").get_text(" "))
                _time.sleep(0.3)
            except Exception:
                details[url] = ""
        page = details[url]
        dd = f"{int(m.group(1)):02d}.{_DE_MON_SHORT[m.group(2).lower()]:02d}.{m.group(3)}"
        mt = re.search(re.escape(dd) + r",\s*Beginn\s*(\d{1,2})[:.](\d\d)", page)
        mr = re.search(r"Raum\s+(.+?)\s+Veranstaltungsort", page)
        out.append(Performance(
            house_id=house["id"], title=title, date=day, time=f"{int(mt.group(1)):02d}:{mt.group(2)}" if mt else "",
            # Bregenzer Meisterkonzerte är husets klassiska serie: orkester eller solistafton
            genre=(classify(title) or ("Orkester" if re.search(r"orche|soloists|symphon|philharm", title, re.I)
                                       else "Recital")) if "Meisterkonzert" in title else "",
            venue=clean(mr.group(1)) if mr else "", url=url,
        ))
    for p in out:  # Wiener Symphoniker ganz persönlich: kammarkonserter i Seestudio under Bregenzer Festspiele
        if "ganz persönlich" in p.title:
            p.genre = "Kammarmusik"
    # Symphonieorchester Vorarlberg: dirigent och solister i titeln från orkesterns sida
    try:
        sov = {p.date: p for p in fetch_sov_bregenz(house, cfg)}
    except Exception:
        sov = {}
    for p in out:
        if "Symphonieorchester Vorarlberg" in p.title and p.date in sov:
            p.title = "Symphonieorchester Vorarlberg: " + sov[p.date].title
            p.time = p.time or sov[p.date].time
            p.genre = "Orkester"
    return out


# ---------------------------------------------------------------- Grafenegg (Wolkenturm, Auditorium)
# Samma plattform som Festspielhaus St. Pölten: /de/api/events/ (öppen JSON) med taggar. Grafeneggs egna konserter har
# taggen "Grafenegg präsentiert" och en serie (Jahreszeitenklänge, Sommerklänge, Im Herzen Europas, Festival);
# gästarrangemang heter "Fremdveranstaltung" och går genom det vanliga filtret (strict). Busstransfer, introduktioner,
# visningar, föredrag, vernissage, öppna repetitioner och skolkonserter tas inte med.

_GRAF_SKIP = re.compile(r"bustransfer|einführung|führung|vortrag|vernissage|pflanzung|öffentliche probe|debating|"
                        r"advent 20\d\d|schulkonzert|europa im park", re.I)


def fetch_grafenegg(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.grafenegg.com"
    url = f"{base}/de/api/events/"
    params = {"date": f"{today_in(house['tz']).isoformat()}T00:00:00Z", "page": 1, "page_size": 100}
    out = []
    for _ in range(20):
        d = _j(url, params=params)
        for e in d.get("results") or []:
            tags = {clean(t.get("name") if isinstance(t, dict) else t) for t in e.get("tags") or []}
            title, sub = clean(e.get("name")), clean(re.sub(r"<[^>]+>", " ", e.get("subtitle") or ""))
            if not tags or _GRAF_SKIP.search(f"{title} {sub}"):
                continue
            m = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", e.get("date_start") or "")
            if not m:
                continue
            slug = (e.get("slug") or {}).get("de") if isinstance(e.get("slug"), dict) else e.get("slug")
            room = e.get("room") or {}
            out.append(Performance(
                house_id=house["id"], title=f"{title} – {sub}" if sub and len(title) < 40 else title,
                date=m.group(1), time=m.group(2), genre="Barn & familj" if "Kinderkonzert" in tags else "",
                venue=clean(room.get("name") if isinstance(room, dict) else room or ""),
                url=f"{base}/de/programm-karten/{slug}/{e['id']}" if slug else f"{base}/de/programm-karten",
                ticket_url=e.get("ticket_url") or "",
                note=" ".join(sorted(tags)) + (" Tonkünstler-Orchester" if "Grafenegg präsentiert" in tags else ""),
            ))
        if not d.get("next"):
            break
        params["page"] += 1
    return out


# ---------------------------------------------------------------- hus som läses in för hand

MANUAL_DIR = Path(__file__).resolve().parent.parent / "manual"


def fetch_manual(house: dict, cfg: dict) -> list[Performance]:
    """scraper/manual/<hus-id>.json: en lista med {title, date, time, genre, venue, url}. För hus som stänger ute
    automatiska hämtningar: sidan sparas för hand i webbläsaren och läses om till JSON (se scraper/manual/)."""
    f = MANUAL_DIR / f"{house['id']}.json"
    rows = json.loads(f.read_text(encoding="utf-8"))
    return [Performance(house_id=house["id"], title=r["title"], date=r["date"], time=r.get("time", ""),
                        genre=r.get("genre", ""), venue=r.get("venue", ""), url=r.get("url", house["web"]),
                        ticket_url=r.get("ticketUrl", ""), status=r.get("status", ""), note=r.get("note", ""))
            for r in rows]


# ================================================================ Tjeckien

_CZ_MON = {"leden": 1, "únor": 2, "březen": 3, "duben": 4, "květen": 5, "červen": 6, "červenec": 7, "srpen": 8,
           "září": 9, "říjen": 10, "listopad": 11, "prosinec": 12}


def _cz_hhmm(s: str) -> str:
    m = re.search(r"(\d{1,2})[:.](\d\d)", s or "")
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


# ---------------------------------------------------------------- Filharmonie Brno (Besední dům, Janáčkovo divadlo)
# /program/?program_page=N: div.program-item med datum "2. 12. 2026", titel, plats (.program-lokace) och tid
# "19:00 – 20:45". Turnéer har tom plats eller ett land som plats och hoppas över.

_CZ_SMALL = {"a", "aneb", "na", "do", "v", "ve", "s", "se", "z", "ze", "za", "u", "i", "k", "o", "od", "po", "pro", "ja"}


def _cz_title(t: str) -> str:
    """Titlar skrivna med versaler ("ÓDA NA PLUTONIUM & AMELIA") görs om till "Óda na plutonium & Amelia"-form:
    första bokstaven i varje ord stor utom småord. Titlar med gemener lämnas som de är."""
    if any(ch.islower() for ch in t):
        return t
    w = [x.capitalize() for x in t.lower().split(" ")]
    return " ".join(x.lower() if i and x.lower() in _CZ_SMALL else x for i, x in enumerate(w))


_BRNO_AWAY = re.compile(r"rakousko|německo|slovensko|polsko|itálie|japonsko|francie|švýcarsko|zájezd|zahraničí", re.I)


def fetch_filharmonie_brno(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmonie-brno.cz/program/"
    out, seen = [], set()
    for page in range(1, 20):
        soup = BeautifulSoup(get_text(base + (f"?program_page={page}" if page > 1 else "")), "lxml")
        new = 0
        for it in soup.select("div.program-item"):
            d = it.select_one(".program-date-datum")
            a = it.select_one(".program-title a[href]")
            place = it.select_one(".program-lokace")
            place = clean(place.get_text(" ")) if place else ""
            m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", d.get_text() if d else "")
            if not m or not a:
                continue
            day = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
            tm = it.select_one(".program-datum")
            tm = _cz_hhmm(tm.get_text() if tm else "")
            k = (a["href"], day, tm)
            if k in seen:
                continue
            seen.add(k)
            new += 1
            if not place or _BRNO_AWAY.search(place):
                continue
            ann = it.select_one(".anotace")
            out.append(Performance(
                house_id=house["id"], title=_cz_title(clean(a.get_text(" "))),
                date=day, time=tm, genre="", venue=place, url=a["href"],
                note=clean(ann.get_text(" ")) if ann else "",
            ))
        if not new:
            break
        _time.sleep(0.4)
    # Familjekonserterna ges två gånger samma dag före kvällen (t.ex. 11.00 och 13.30)
    pairs: dict[tuple, int] = {}
    for p in out:
        if p.time and p.time < "17:00":
            pairs[(p.title, p.date)] = pairs.get((p.title, p.date), 0) + 1
    for p in out:
        if pairs.get((p.title, p.date), 0) > 1:
            p.genre = "Barn & familj"
    return out


# ---------------------------------------------------------------- Janáčkova filharmonie Ostrava
# Kalendern /koncerty/kalendar-koncertu/?count=200 visar alla kommande konserter (div.list__item med serie i klassen
# list__item--cyklus-x, datum och tid "03. 12. 2026 18:00 hod."). Platsen (.list__info--place) finns bara på
# konsertens sida. Konserter utanför Ostrava (Hukvaldy m.fl.) hoppas över.

_JFO_SERIES = {"k": "Kammarmusik", "r": "Recital", "male-d": "Barn & familj", "d": "Barn & familj",
               "male-b": "Barn & familj", "a": "Orkester", "b": "Orkester", "p": "Orkester", "h": "Orkester"}


def fetch_jfo(house: dict, cfg: dict) -> list[Performance]:
    soup = BeautifulSoup(get_text("https://www.jfo.cz/koncerty/kalendar-koncertu/?count=200"), "lxml")
    places: dict[str, str] = {}
    out = []
    for it in soup.select("div.list__item"):
        a = it.select_one(".list__item__title a[href]")
        info = it.select_one(".list__info__text")
        m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\s*(\d{1,2}:\d\d)?", info.get_text(" ") if info else "")
        if not a or not m:
            continue
        url = a["href"]
        if url not in places:
            try:
                ds = BeautifulSoup(get_text(url), "lxml")
                pl = ds.select_one(".list__info--place .list__info__text")
                places[url] = clean(pl.get_text(" ")) if pl else ""
                _time.sleep(0.3)
            except Exception:
                places[url] = ""
        if re.search(r"hukvald|opava|frýdek|karviná|havířov|nový jičín|kopřivnice", places[url], re.I):
            continue
        series = [c.split("--cyklus-")[1] for c in it["class"] if "--cyklus-" in c]
        desc = it.select_one(".list__item__description")
        out.append(Performance(
            house_id=house["id"], title=clean(a.get_text(" ")),
            date=f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}", time=_cz_hhmm(m.group(4) or ""),
            genre=next((_JFO_SERIES[x] for x in series if x in _JFO_SERIES), ""), venue=places[url], url=url,
            note=clean(desc.get_text(" ")) if desc else "",
        ))
    return out


# ---------------------------------------------------------------- Moravská filharmonie Olomouc (Reduta)
# Programsidan /program/ har en JSON-LD-händelse per konsert (namn, startDate, location.name). Några block har
# radbrytningar i strängarna och läses därför med strict=False.

def fetch_mfo(house: dict, cfg: dict) -> list[Performance]:
    import html as _html
    soup = BeautifulSoup(get_text("https://www.mfo.cz/program/"), "lxml")
    out, seen = [], set()
    for sc in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(sc.string or "", strict=False)
        except Exception:
            continue
        for e in data if isinstance(data, list) else [data]:
            if not isinstance(e, dict) or e.get("@type") != "Event":
                continue
            m = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", e.get("startDate") or "")
            loc = e.get("location") or {}
            venue = clean(_html.unescape(loc.get("name", "") if isinstance(loc, dict) else str(loc)))
            if not m or not re.search(r"reduta|olomouc|sedmička|kostel|katedrál|arcibiskup", venue, re.I):
                continue
            title = clean(_html.unescape(e.get("name") or "").replace("\xa0", " "))
            k = (title, m.group(1), m.group(2))
            if k in seen:
                continue
            seen.add(k)
            desc = BeautifulSoup(_html.unescape(e.get("description") or ""), "lxml").get_text(" ")
            out.append(Performance(
                house_id=house["id"], title=title, date=m.group(1), time=m.group(2), genre="", venue=venue,
                url=e.get("url") or "https://www.mfo.cz/program/", note=clean(desc)[:300],
            ))
    return out


# ---------------------------------------------------------------- Filharmonie Bohuslava Martinů (Kongresové centrum Zlín)
# Månadskalendern /kalendar är en tabell (table.cal-detail) med veckorader: först dagnumren (th.day), sedan en cell
# per dag med konserter (titel, plats, "19.00 hodin"). Nästa månad hämtas med calact=nm&date=<denna månad>.
# Rutnätet börjar med sista dagarna i föregående månad, så månaden räknas fram när dagnumret slår om.
# Seriebokstaven före titeln: A/B orkester, K kammarmusik, D barn, C/M blandat.

def fetch_fbm_zlin(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.filharmonie-zlin.cz/"
    t = today_in(house["tz"])
    out, seen = [], set()
    y, mo = t.year, t.month
    for i in range(10):
        if i == 0:
            url = base + "kalendar"
        else:
            py, pm = (y, mo - 1) if mo > 1 else (y - 1, 12)
            url = f"{base}kalendar?calact=nm&date={py}-{pm}"
        soup = BeautifulSoup(get_text(url), "lxml")
        table = soup.select_one("table.cal-detail")
        if not table:
            break
        rows = table.select("tr")
        first = [int(re.sub(r"\D", "", x.get_text()) or 0) for x in rows[0].select("th.day span")] if rows else []
        cy, cm = (y, mo) if first and first[0] == 1 else ((y, mo - 1) if mo > 1 else (y - 1, 12))
        prev = 0
        days: list[str] = []
        for tr in rows:
            ths = tr.select("th.day span")
            if ths:
                days = []
                for x in ths:
                    dn = int(re.sub(r"\D", "", x.get_text()) or 0)
                    if dn < prev:
                        cy, cm = (cy, cm + 1) if cm < 12 else (cy + 1, 1)
                    prev = dn
                    days.append(f"{cy}-{cm:02d}-{dn:02d}")
                continue
            for day, td in zip(days, tr.select("td")):
                if not day.startswith(f"{y}-{mo:02d}"):
                    continue  # dagar från grannmånaderna läses på deras egen sida
                for d in td.select("div.tooltip-right"):
                    h = d.select_one("h3")
                    a = d.select_one("a[href]")
                    ps = [clean(p.get_text(" ")) for p in d.select("p")]
                    venue = ps[0] if ps else ""
                    tm = _cz_hhmm(next((p for p in ps if "hodin" in p), ""))
                    title = clean(h.get_text(" ")) if h else ""
                    if not title or "zlín" not in venue.lower() or (title, day, tm) in seen:
                        continue
                    seen.add((title, day, tm))
                    ser = re.match(r"([A-Z])\d+\s", title)
                    out.append(Performance(
                        house_id=house["id"], title=title, date=day, time=tm,
                        genre={"A": "Orkester", "B": "Orkester", "K": "Kammarmusik", "D": "Barn & familj"}.get(
                            ser.group(1) if ser else "", ""),
                        venue=re.sub(r",?\s*Zlín.*$", "", venue) if venue.lower() != "kongresové centrum zlín" else "",
                        url=base + a["href"].lstrip("/") if a and not a["href"].startswith("http") else (a["href"] if a else base + "kalendar"),
                    ))
        y, mo = (y, mo + 1) if mo < 12 else (y + 1, 1)
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- FOK – Pražský symfonický orchestr (Smetanova síň)
# /program?page=N: div.Program-item med titel, en eller flera <time datetime> och plats. Bara konserter i Obecní dům
# (Smetanova síň); FOK:s konserter i Rudolfinum kommer med via Rudolfinums program.

def fetch_fok(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.fok.cz"
    out, seen = [], set()
    for page in range(0, 10):
        soup = BeautifulSoup(get_text(f"{base}/program?page={page}"), "lxml")
        new = 0
        for it in soup.select("div.Program-item"):
            a = it.select_one(".Program-title a[href]")
            texts = it.select(".Program-text")
            venue = clean(texts[-1].get_text(" ")) if len(texts) > 1 else ""
            if not a:
                continue
            for t in it.select("time[datetime]"):
                m = re.match(r"(\d{4}-\d\d-\d\d)", t["datetime"])
                tm = _cz_hhmm(t.get_text())
                k = (a["href"], m.group(1) if m else "", tm)
                if not m or k in seen:
                    continue
                seen.add(k)
                new += 1
                if not re.search(r"obecní dům|smetanov", venue, re.I):
                    continue
                out.append(Performance(
                    house_id=house["id"], title=clean(a.get_text(" ")), date=m.group(1), time=tm, genre="",
                    venue="Smetanova síň", url=base + a["href"] if a["href"].startswith("/") else a["href"],
                ))
        if not new:
            break
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Rudolfinum (övriga arrangörer)
# rudolfinum.cz/program/?strana=N listar allt i husets två salar, med arrangör som märke (?poradatel=...) och typ
# (Koncert, Generální zkouška ...). Česká filharmonies konserter finns redan i huset ceska-filharmonie och tas inte
# med här. Datum saknar år ("30. listopad"); året räknas fram i ordning.

def fetch_rudolfinum(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.rudolfinum.cz"
    t = today_in(house["tz"])
    y, last = t.year, t.month
    out, seen = [], set()
    for page in range(1, 25):
        soup = BeautifulSoup(get_text(f"{base}/program/" + (f"?strana={page}" if page > 1 else "")), "lxml")
        cards = soup.select("div.events-catalog__card")
        if not cards:
            break
        new = 0
        for c in cards:
            a = c.select_one(".events-catalog__title a[href]")
            dn = c.select_one(".event__date-num")
            mn = c.select_one(".event__date-month")
            if not a or not dn or not mn or clean(mn.get_text()).lower() not in _CZ_MON:
                continue
            mo = _CZ_MON[clean(mn.get_text()).lower()]
            if mo < last:
                y += 1
            last = mo
            day = f"{y}-{mo:02d}-{int(re.sub(r'[^0-9]', '', dn.get_text()) or 1):02d}"
            tm = c.select_one(".event__time")
            tm = _cz_hhmm(tm.get_text() if tm else "")
            k = (a["href"], day, tm)
            if k in seen:
                continue
            seen.add(k)
            new += 1
            org = [x["href"].split("=")[-1] for x in c.select('a[href*="poradatel="]')]
            badges = [clean(x.get_text()) for x in c.select(".event__tags .badge")]
            if "ceska-filharmonie" in org or "Koncert" not in badges:
                continue
            venue = c.select_one(".event__location")
            out.append(Performance(
                house_id=house["id"], title=clean(a.get_text(" ")).replace(" ⬩ ", " – "), date=day, time=tm,
                genre="", venue=clean(venue.get_text()) if venue else "", url=base + a["href"],
                note=" ".join(badges),
            ))
        if not new:
            break
        _time.sleep(0.4)
    return out


# ================================================================ Estland

_EE_CACHE: dict[str, object] = {}

# Genre ur estniska titlar (Eesti Kontsert); det som inte känns igen avgörs av classify()
_EE_GENRE = [
    (r"perekontsert|lastele|lastekontsert|lasteooper|kasvan koos muusikaga", "Barn & familj"),
    (r"meeskoor|\bkoor|vokaalgrupp|reekviem|messias|loomine|passion|missa|lied", "Kör & vokal"),
    (r"jazz|\btrio\b|new grounds", "Jazz"),
    (r"sooloõhtu|klaveriõhtu|goldberg|prelüüdid|orelikontsert", "Recital"),
    (r"string quartet|kvartett|quartet|kammermuusika", "Kammarmusik"),
    (r"kammerorkester|kremerata|academy of st|sümfoonia|orkester|\berso\b|capucelli", "Orkester"),
]


def _ee_genre(title: str) -> str:
    for rx, g in _EE_GENRE:
        if re.search(rx, title, re.I):
            return g
    return classify(title) or ""


def _eesti_kontsert_rows() -> list[dict]:
    """Eesti Kontserdis hela program (alla hus). Startsidan visar tio evenemang; knappen "Laadi veel" hämtar fler
    med admin-ajax (action=ek_list_display, ek_ajax_count). Ett stort antal ger hela programmet i ett svar."""
    if "ek" not in _EE_CACHE:
        import common as _common
        r = _common._session.post("https://concert.ee/wp-admin/admin-ajax.php",
                                  data={"action": "ek_list_display", "ek_ajax_count[]": "800"}, timeout=60)
        r.raise_for_status()
        rows = []
        for row in BeautifulSoup(r.text, "lxml").select("div.row"):
            a = row.select_one("h2 a[href]")
            d = row.select_one(".event-date")
            m = re.search(r"(\d{1,2})\.(\d{1,2})\.?(\d{4})", re.sub(r"\s", "", d.get_text()) if d else "")
            if not a or not m:
                continue
            tm = row.select_one(".event-time")
            v = row.select_one(".event-venue")
            buy = row.select_one(".col-2 a[href]")
            rows.append({"title": clean(a.get_text(" ")), "url": a["href"],
                         "date": f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}",
                         "time": _cz_hhmm(tm.get_text() if tm else ""), "venue": clean(v.get_text()) if v else "",
                         "ticket": buy["href"] if buy else ""})
        _EE_CACHE["ek"] = rows
    return _EE_CACHE["ek"]  # type: ignore[return-value]


def _erso_rows() -> list[dict]:
    """ERSO (Eesti Riiklik Sümfooniaorkester): /kontserdid/page/N/, ett kort per program med datum, tid och plats
    per föreställning ("03.12.26 kell 13:00 - Estonia kontserdisaal")."""
    if "erso" not in _EE_CACHE:
        rows, seen = [], set()
        for page in range(1, 12):
            url = "https://erso.ee/kontserdid/" + (f"page/{page}/" if page > 1 else "")
            try:
                soup = BeautifulSoup(get_text(url), "lxml")
            except Exception:
                break
            items = soup.select("div.post-item")
            if not items:
                break
            for it in items:
                a = it.select_one("a.cpt_post_link[href]")
                if not a or a["href"] in seen:
                    continue
                seen.add(a["href"])
                perf = [clean(x.get_text(" ")) for x in it.select(".row.attribute .col.small-11")]
                for li in it.select("ul.dates_list li"):
                    m = re.search(r"(\d\d)\.(\d\d)\.(\d\d)\s*kell\s*(\d{1,2}:\d\d)\s*-?\s*(.*)", clean(li.get_text(" ")))
                    if m:
                        rows.append({"title": clean(a.get_text(" ")), "url": a["href"],
                                     "date": f"20{m.group(3)}-{m.group(2)}-{m.group(1)}", "time": _cz_hhmm(m.group(4)),
                                     "venue": clean(m.group(5)), "note": " · ".join(perf[1:])})
            _time.sleep(0.4)
        _EE_CACHE["erso"] = rows
    return _EE_CACHE["erso"]  # type: ignore[return-value]


def fetch_eesti_kontsert(house: dict, cfg: dict) -> list[Performance]:
    """Eesti Kontserts hus (Estonia kontserdisaal, Vanemuise, Pärnu, Jõhvi kontserdimaja): Eesti Kontserts program
    och ERSO:s konserter i samma sal. cfg["hall"] är salens namn som det står i programmen."""
    hall = cfg["hall"].lower()
    out, seen = [], set()
    for r in _eesti_kontsert_rows():
        if r["venue"].lower() == hall:
            seen.add((r["date"], r["time"]))
            out.append(Performance(house_id=house["id"], title=r["title"], date=r["date"], time=r["time"],
                                   genre=_ee_genre(r["title"]), url=r["url"], ticket_url=r["ticket"]))
    try:
        erso = _erso_rows()
    except Exception:
        erso = []
    for r in erso:
        if hall in r["venue"].lower() and (r["date"], r["time"]) not in seen:
            seen.add((r["date"], r["time"]))
            body = re.sub(r"^ERSO:\s*", "", r["title"])
            t = f"ERSO: {_cz_title(body)}"
            g = _ee_genre(r["title"])
            out.append(Performance(house_id=house["id"], title=t, date=r["date"], time=r["time"],
                                   genre=g if g in ("Barn & familj", "Kör & vokal") else "Orkester", url=r["url"],
                                   note=r["note"]))
    return out


# ---------------------------------------------------------------- Arvo Pärdi Keskus (Laulasmaa)
# Evenemangssidan byggs med skript ur husets öppna lista /wp-json/arvo-api/events (alla evenemang sedan 2011 med
# typ, datum, tid och plats). Bara typen kontsert i centret.

def fetch_arvo_part_centre(house: dict, cfg: dict) -> list[Performance]:
    today = today_in(house["tz"]).isoformat()
    out = []
    for e in get_json("https://www.arvopart.ee/wp-json/arvo-api/events"):
        if e.get("date", "") < today or "kontsert" not in (e.get("terms") or []):
            continue
        if not re.search(r"arvo pär(di|t) (keskus|centre)", e.get("location") or "", re.I):
            continue
        perf = BeautifulSoup(e.get("performers") or "", "lxml").get_text(" · ")
        title = clean(e.get("title") or "")
        out.append(Performance(
            house_id=house["id"], title=title, date=e["date"], time=_cz_hhmm(e.get("time") or ""),
            genre=_ee_genre(title + " " + perf), url=e.get("url") or "", note=clean(perf),
        ))
    return out


# ---------------------------------------------------------------- Alexela Kontserdimaja (Tallinn)
# Mest pop, musikaler och gästspel. Sökningen på /uritused/ med bara datumintervall (/uritused/otsi/<från>-<till>)
# listar alla evenemang med titel, datum och tid. Det klassiska och jazzen väljs ut av det vanliga filtret (strict).

def fetch_alexela(house: dict, cfg: dict) -> list[Performance]:
    base = "https://kontserdimaja.ee/uritused/"
    t = today_in(house["tz"])
    out, seen = [], set()
    for _ in [0]:
        # Sökningen /uritused/otsi/<från>-<till> (dd-mm-yyyy) ger hela perioden på en sida
        soup = BeautifulSoup(get_text(f"{base}otsi/{t:%d-%m-%Y}-{t.day:02d}-{t.month:02d}-{t.year + 1}"), "lxml")
        for e in soup.select(".km-next-events__event"):
            h = e.select_one(".event__title")
            dt = e.select_one(".event__date-time")
            m = re.search(r"(\d\d)\.(\d\d)\.(\d{4})", dt.get_text() if dt else "")
            if not h or not m:
                continue
            raw = clean(h.get_text(" "))
            title = clean(re.sub(r"\s*-?\s*(VÄLJA|VÄJA) MÜÜDUD!?|Välja müüdud!?", "", raw, flags=re.I))
            day = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            tm = dt.select_one(".time")
            tm = _cz_hhmm(tm.get_text() if tm else "")
            if (title, day, tm) in seen:
                continue
            seen.add((title, day, tm))
            a = e.select_one("a[href]")
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=tm, genre="", url=a["href"] if a else base,
                status="utsalt" if re.search(r"välja müüdud|väja müüdud", e.get_text(" "), re.I) else "",
            ))
    return out


# ================================================================ Lettland

_LV_MON = {"janvār": 1, "februār": 2, "mart": 3, "aprīl": 4, "maij": 5, "jūnij": 6, "jūlij": 7, "august": 8,
           "septembr": 9, "oktobr": 10, "novembr": 11, "decembr": 12}


def _lv_month(word: str) -> int:
    w = word.lower()
    return next((v for k, v in _LV_MON.items() if w.startswith(k)), 0)


def _lv_title(t: str) -> str:
    """Lettiska titlar med bara versaler ("LNSO UN TARMO PELTOKOSKI") får stor bokstav i början av varje ord, med
    förkortningar (LNSO) och småord (un, ar, no, līdz) orörda."""
    if any(ch.islower() for ch in t):
        return t
    small = {"un", "ar", "no", "līdz", "uz", "par", "pie", "bez", "in", "and", "the", "of"}
    out = []
    for i, w in enumerate(t.split(" ")):
        lw = w.lower()
        if re.fullmatch(r"[A-ZĀČĒĢĪĶĻŅŠŪŽ]{2,5}[.,:]?", w) and w.rstrip(".,:") in {"LNSO", "LSO", "RIGA", "ELPO"}:
            out.append(w)
        elif i and lw in small:
            out.append(lw)
        else:
            out.append(lw[:1].upper() + lw[1:])
    return " ".join(out)


_LNSO_GENRE = {"simfoniska-muzika": "Orkester", "kamermuzika": "Kammarmusik", "berniem": "Barn & familj",
               "jauniesiem": "Barn & familj"}


def _lnso_rows() -> list[dict]:
    """LNSO:s kalender (www.lnso.lv/kalendars/): div.item med data-event-date, data-event-location (slug) och
    data-event-categories, platsnamn och tid. Cachas: används av både LNSO:s hus i Riga och Cēsis."""
    if "lnso" not in _EE_CACHE:
        rows = []
        for x in BeautifulSoup(get_text("https://www.lnso.lv/kalendars/"), "lxml").select("div.col-12.item"):
            a = x.select_one("h3 a[href]") or x.select_one("a.calendar-event-media-link[href]")
            tm = x.select_one("time")
            loc = x.select_one(".location")
            buy = x.select_one("a.btn-link[href]")
            if not a or not x.get("data-event-date"):
                continue
            rows.append({"title": re.sub(r"\s*\|\s*\d{1,2}[.:]\d\d\s*$", "", clean(a.get_text(" "))),
                         "date": x["data-event-date"], "time": _cz_hhmm(tm.get_text() if tm else ""),
                         "loc": x.get("data-event-location", ""), "venue": clean(loc.get_text(" ")) if loc else "",
                         "cat": x.get("data-event-categories", ""), "url": a["href"],
                         "ticket": buy["href"] if buy else ""})
        _EE_CACHE["lnso"] = rows
    return _EE_CACHE["lnso"]  # type: ignore[return-value]


def _lnso_perf(house: dict, r: dict) -> Performance:
    return Performance(house_id=house["id"], title=_lv_title(r["title"]), date=r["date"], time=r["time"],
                       genre=_LNSO_GENRE.get(r["cat"], "Orkester"), url=r["url"], ticket_url=r["ticket"])


def fetch_lnso(house: dict, cfg: dict) -> list[Performance]:
    """Lettlands nationella symfoniorkester i Riga (just nu Rīgas Kongresu nams, medan Lielā ģilde renoveras).
    Abonnemangsposten (klockan 18.59) och konserter utanför Riga hoppas över."""
    return [_lnso_perf(house, r) for r in _lnso_rows()
            if r["loc"] in ("rigas-kongresu-nams", "liela-gilde", "lielā-ģilde") and "abonements" not in r["title"].lower()]


# ---------------------------------------------------------------- Koncertzāle Cēsis
# Programmet på /pasakumi laddas med skript (med sessionens formulärnyckel) och läses inte. Startsidan visar de
# närmaste evenemangen (a.event-list-item-link mot /pasakumi/... med "5. decembris, sestdiena - 17:00", titel och
# arrangör); dessutom tas LNSO:s konserter i Cēsis med ur orkesterns kalender.

def fetch_cesis(house: dict, cfg: dict) -> list[Performance]:
    t = today_in(house["tz"])
    out, seen = [], set()
    soup = BeautifulSoup(get_text("https://www.cesukoncertzale.lv/"), "lxml")
    for a in soup.select('a.event-list-item-link[href*="/pasakumi/"]'):
        txt = clean(a.get_text(" "))
        m = re.match(r"(\d{1,2})\.\s*([a-zāēīū]+)(?:,\s*\d{4})?,?\s*\w+\s*-\s*(\d{1,2}:\d\d)\s+(.*?)(?:\s+Organizē:\s*(.*))?$", txt)
        if not m or not _lv_month(m.group(2)):
            continue
        mo = _lv_month(m.group(2))
        y = t.year + (1 if mo < t.month else 0)
        day = f"{y}-{mo:02d}-{int(m.group(1)):02d}"
        seen.add(day)
        out.append(Performance(house_id=house["id"], title=_lv_title(m.group(4)), date=day, time=m.group(3),
                               genre="", url=a["href"], note=m.group(5) or ""))
    try:
        for r in _lnso_rows():
            if r["loc"] == "koncertzale-cesis" and r["date"] not in seen:
                out.append(_lnso_perf(house, r))
    except Exception:
        pass
    return out


# ---------------------------------------------------------------- Lielais dzintars (Liepāja)
# /lv/kalendars?year=Y&month=M: div.related-events med datum och tid ("7. NOVEMBRIS 18.00"), titel, status
# (Atcelts/Izpārdots/Bezmaksas), sal och arrangör. Huset har också teater, pop och utställningar: med tas
# Liepājas Simfoniskais orķestris och evenemang vars titel säger klassiskt eller jazz.

_AMBER_KEEP = re.compile(r"orķestr|simfon|kamer|ērģel|klavier|kvartet|vijol|čell|koris\b|kora\b|mesa\b|rekviēm|"
                         r"oratorij|džez|jazz|baroka|mocart|bēthoven|bah[sa]\b|kantāt", re.I)


def fetch_lielais_dzintars(house: dict, cfg: dict) -> list[Performance]:
    base = "https://lielaisdzintars.lv"
    t = today_in(house["tz"])
    out, seen = [], set()
    y, mo = t.year, t.month
    for _ in range(12):
        soup = BeautifulSoup(get_text(f"{base}/lv/kalendars?year={y}&month={mo}"), "lxml")
        for x in soup.select("div.related-events"):
            h4 = x.select_one(".event-time h4")
            a = x.select_one(".event-info h2 a[href]")
            m = re.match(r"(\d{1,2})\.\s*([A-ZĀČĒĢĪĶĻŅŠŪŽ]+)\s+(\d{1,2})[.:](\d\d)$", clean(h4.get_text(" ")) if h4 else "")
            if not a or not m or _lv_month(m.group(2)) != mo:
                continue
            st = x.select_one(".event-status")
            st = clean(st.get_text()) if st else ""
            hall = x.select_one(".event-hall")
            org = x.select_one(".event-info p.txt-small")
            org = clean(org.get_text()) if org else ""
            title = re.sub(r"^(ATCELTS|PĀRCELTS)!\s*", "", clean(a.get_text(" ")), flags=re.I)
            lso = "simfoniskais orķestris" in org.lower()
            if not lso and not _AMBER_KEEP.search(title):
                continue
            if re.search(r"tiešraide|ekskursij|izstād", title, re.I) or "teātris" in org.lower():
                continue
            day = f"{y}-{mo:02d}-{int(m.group(1)):02d}"
            tm = f"{int(m.group(3)):02d}:{m.group(4)}"
            if (title, day, tm) in seen:
                continue
            seen.add((title, day, tm))
            out.append(Performance(
                house_id=house["id"], title=_lv_title(title), date=day, time=tm,
                genre=("Jazz" if re.search(r"džez|jazz", title, re.I)
                       else "Kammarmusik" if hall and "kamerzāle" in hall.get_text().lower()
                       else "Orkester" if lso or re.search(r"orķestr|gewandhaus|simfon", title, re.I) else ""),
                venue=clean(hall.get_text(" ")) if hall else "", url=base + a["href"],
                status="installt" if st.lower() == "atcelts" else "utsalt" if st.lower() == "izpārdots" else "",
                note=org,
            ))
        y, mo = (y, mo + 1) if mo < 12 else (y + 1, 1)
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Sinfonietta Riga
# /en/concerts: ett kort per konsert med titel, "RIGA | sal", dag, månad (engelska) och tid. Året saknas och
# räknas fram. Bara konserterna i Riga; Spīķeru koncertzāle är orkesterns vanligaste sal.

_EN_MON = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                        "september", "october", "november", "december"], 1)}


def fetch_sinfonietta_riga(house: dict, cfg: dict) -> list[Performance]:
    base = "https://sinfoniettariga.lv"
    t = today_in(house["tz"])
    out, seen = [], set()
    soup = BeautifulSoup(get_text(f"{base}/en/concerts"), "lxml")
    for a in soup.select('a[href*="/en/concerts/"]'):
        h2 = a.select_one("h2")
        h3 = a.select_one("h3")
        ps = [clean(p.get_text()) for p in a.select("p")]
        if not h2 or len(ps) < 3 or a["href"] in seen:
            continue
        seen.add(a["href"])
        place = clean(h3.get_text(" ")) if h3 else ""
        city, _, venue = place.partition("|")
        mo = _EN_MON.get(ps[1].lower(), 0)
        if city.strip().lower() not in ("riga", "rīga") or not mo or not ps[0].isdigit():
            continue
        y = t.year + (1 if mo < t.month else 0)
        buy = a.select_one('a[href*="bilesu"]')
        out.append(Performance(
            house_id=house["id"], title=_lv_title(clean(h2.get_text(" "))), date=f"{y}-{mo:02d}-{int(ps[0]):02d}",
            time=_cz_hhmm(ps[2]), genre="Orkester", venue=clean(venue), url=base + a["href"],
            ticket_url=buy["href"] if buy else "",
        ))
    return out


# ================================================================ Litauen

_LT_MON = {"sau": 1, "vas": 2, "kov": 3, "bal": 4, "geg": 5, "bir": 6, "lie": 7, "rgp": 8, "rugp": 8, "rgs": 9,
           "rugs": 9, "spa": 10, "lap": 11, "gru": 12}


def _lt_month(word: str) -> int:
    w = word.lower()
    return next((v for k, v in sorted(_LT_MON.items(), key=lambda kv: -len(kv[0])) if w.startswith(k)), 0)


def _lt_title(t: str) -> str:
    """Litauiska titlar i versaler görs om; förkortningar som LNSO, LKO och LVSO lämnas."""
    if any(ch.islower() for ch in t):
        return t
    small = {"ir", "su", "be", "iki", "nuo", "per", "and", "the", "of", "in"}
    out = []
    for i, w in enumerate(t.split(" ")):
        core = w.strip(".,:;!?„“\"()")
        if core in {"LNSO", "LKO", "LVSO", "LSSO", "KVK", "ISM", "II", "III", "IV"}:
            out.append(w)
        elif i and w.lower() in small:
            out.append(w.lower())
        else:
            out.append("-".join(x[:1] + x[1:].lower() for x in w.split("-")))
    return " ".join(out)


def _ym_iter(t, n: int):
    y, mo = t.year, t.month
    for _ in range(n):
        yield y, mo
        y, mo = (y, mo + 1) if mo < 12 else (y + 1, 1)


# ---------------------------------------------------------------- Lietuvos nacionalinė filharmonija (Vilnius)
# Konsertsidan /repertuaras/koncertai-vilniuje/53 byggs med skript ur sidans egen datakälla (".../53/data"),
# som tar date_from/date_to och ger en månad i taget som JSON: titel, unix-tid, sal, genre (genre_title:
# Orkestro muzikos / Kamerinės muzikos koncertas, Koncertas visai šeimai, Kiti renginiai) och biljettlänk.

_LNF_GENRE = {"4": "Orkester", "6": "Kammarmusik", "5": "Barn & familj"}


def fetch_lnf(house: dict, cfg: dict) -> list[Performance]:
    import calendar
    base = "https://filharmonija.lt"
    tz = ZoneInfo(house["tz"])
    out, seen = [], set()
    for y, mo in _ym_iter(today_in(house["tz"]), 12):
        last = calendar.monthrange(y, mo)[1]
        d = get_json(f"{base}/repertuaras/koncertai-vilniuje/53/data",
                     params={"date_from": f"{y}-{mo:02d}-01", "date_to": f"{y}-{mo:02d}-{last}"})
        for month in (d.get("list") or {}).values():
            for e in month.get("list") or []:
                if e.get("id") in seen or not str(e.get("date", "")).isdigit():
                    continue
                seen.add(e.get("id"))
                if e.get("genre_id") == "7" or re.search(r"parodos|paroda|paskaita", e.get("title") or "", re.I):
                    continue  # Kiti renginiai, utställningar och föreläsningar
                dt = datetime.fromtimestamp(int(e["date"]), tz)
                title = clean(re.sub(r"^DĖMESIO!\s*[^.]*\.\s*", "", e.get("title") or ""))
                out.append(Performance(
                    house_id=house["id"], title=_lt_title(title), date=dt.strftime("%Y-%m-%d"),
                    time=dt.strftime("%H:%M"),
                    genre="Barn & familj" if re.search(r"kūdikiams|vaikams", title, re.I)
                    else _LNF_GENRE.get(e.get("genre_id"), ""),
                    venue=clean(e.get("location_title") or ""), url=base + (e.get("view_url") or ""),
                    ticket_url=e.get("tickets_url") or "",
                    status="installt" if re.search(r"perkeliamas|atšaukt", e.get("title") or "", re.I) else "",
                ))
        _time.sleep(0.3)
    return out


# ---------------------------------------------------------------- LVSO (Lietuvos valstybinis simfoninis orkestras)
# /en/events?date_from&date_to&page=N: li.events_item med kategori (Symphonic concert, Chamber concert …,
# "Other events in LVSO Concert Hall" för gästspel), titel och "11 December 2026, 7pm". Gästspelen i salen och
# orkesterns pop- och filmprogram (kategorin "Other events with LVSO") hoppas över; klassiska gästspel tas med
# om titeln säger klassiskt.

def fetch_lvso(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.lvso.lt"
    t = today_in(house["tz"])
    out, seen = [], set()
    for page in range(1, 15):
        soup = BeautifulSoup(get_text(f"{base}/en/events", params={
            "date_from": t.isoformat(), "date_to": f"{t.year + 1}-12-31", "page": page}), "lxml")
        items = soup.select("li.events_item")
        new = 0
        for x in items:
            a = x.select_one("a[href]")
            ttl = x.select_one(".title")
            cat = clean(x.select_one(".category").get_text()) if x.select_one(".category") else ""
            dates = x.select(".dates > div")
            m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})(?:\s*,\s*(\d{1,2})(?::(\d\d))?\s*(am|pm))?",
                          clean(dates[-1].get_text(" ")) if dates else "")
            if not a or not ttl or not m or _EN_MON.get(m.group(2).lower()) is None:
                continue
            hh = ""
            if m.group(4):
                h = int(m.group(4)) % 12 + (12 if m.group(6) == "pm" else 0)
                hh = f"{h:02d}:{m.group(5) or '00'}"
            day = f"{m.group(3)}-{_EN_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
            url = "https:" + a["href"] if a["href"].startswith("//") else a["href"]
            if (url, day, hh) in seen:
                continue
            seen.add((url, day, hh))
            new += 1
            title = clean(ttl.get("title") or ttl.get_text(" "))
            if cat.lower().startswith("other events"):
                continue
            out.append(Performance(
                house_id=house["id"], title=_lt_title(title), date=day, time=hh,
                genre=("Barn & familj" if re.search(r"child|vaik|šeim", cat + title, re.I)
                       else "Kammarmusik" if "chamber" in cat.lower() else "Orkester"),
                url=url, note=cat,
            ))
        if not items or not new:
            break
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Kauno valstybinė filharmonija
# /repertuaras/: alla kommande konserter på en sida (div.event med kategori i klassen cat-name-…, månad i genitiv
# "gruodžio", dag, "Ketvirtadienis, 18:30"). Året räknas fram i ordning.

_KF_GENRE = [("koncertas-seimai", "Barn & familj"), ("kamerine-muzika", "Kammarmusik"),
             ("simfonine-muzika", "Orkester"), ("vokaline-muzika", "Kör & vokal")]


def fetch_kaunas_filharmonija(house: dict, cfg: dict) -> list[Performance]:
    t = today_in(house["tz"])
    y, last = t.year, t.month
    out = []
    for x in BeautifulSoup(get_text("https://kaunofilharmonija.lt/repertuaras/"), "lxml").select("div.event"):
        a = x.select_one(".event-title a[href]")
        mon = x.select_one(".event-date-month")
        day = x.select_one(".event-date-day span")
        meta = x.select_one(".event-additional-meta-container")
        if not a or not mon or not day or not _lt_month(clean(mon.get_text())):
            continue
        mo = _lt_month(clean(mon.get_text()))
        if mo < last:
            y += 1
        last = mo
        cats = [k[9:] for k in x.get("class", []) if k.startswith("cat-name-")]
        if "pramogine-muzika" in cats or cats == ["nemokami-renginiai"]:
            continue
        raw = clean(a.get_text(" "))
        title = clean(re.sub(r"^(IŠPARDUOTA|Išparduota)!\s*", "", raw))
        tk = x.select_one("a.ticket-link[href]")
        out.append(Performance(
            house_id=house["id"], title=_lt_title(title), date=f"{y}-{mo:02d}-{int(clean(day.get_text())):02d}",
            time=_cz_hhmm(meta.get_text() if meta else ""),
            genre=next((g for c, g in _KF_GENRE if c in cats), ""), url=a["href"],
            ticket_url=tk["href"] if tk else "", status="utsalt" if raw != title else "",
        ))
    return out


# ---------------------------------------------------------------- Klaipėdos koncertų salė
# /repertuaras/page/N/: article.single-event med serie (.tags), datum ("gru 04 18.30 pn"), titel och arrangör.
# Bara salens egna konserter (partnernas evenemang ligger på en egen sida och tas inte med).

def fetch_klaipeda(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.koncertusale.lt/repertuaras/"
    t = today_in(house["tz"])
    y, last = t.year, t.month
    out, seen = [], set()
    for page in range(1, 12):
        try:
            soup = BeautifulSoup(get_text(base + (f"page/{page}/" if page > 1 else "")), "lxml")
        except Exception:
            break
        items = soup.select("article.single-event")
        new = 0
        for x in items:
            a = x.select_one(".single-post-title a[href]")
            sp = [clean(s.get_text()) for s in x.select(".meta-date span")]
            if not a or len(sp) < 3 or not _lt_month(sp[0]) or not sp[1].isdigit():
                continue
            mo = _lt_month(sp[0])
            if mo < last:
                y += 1
            last = mo
            day = f"{y}-{mo:02d}-{int(sp[1]):02d}"
            tm = _cz_hhmm(sp[2])
            if (a["href"], day, tm) in seen:
                continue
            seen.add((a["href"], day, tm))
            new += 1
            tags = " ".join(clean(s.get_text()) for s in x.select(".tags span"))
            out.append(Performance(
                house_id=house["id"], title=_lt_title(clean(a.get_text(" "))), date=day, time=tm, genre="",
                url=a["href"], note=tags,
                status="utsalt" if re.search(r"išparduota", x.get_text(" "), re.I) else "",
            ))
        if not items or not new:
            break
        _time.sleep(0.4)
    return out


# ================================================================ Polen

_PL_MON = {"stycz": 1, "lut": 2, "mar": 3, "kwie": 4, "maj": 5, "maja": 5, "czer": 6, "lip": 7, "sierp": 8, "wrze": 9,
           "paź": 10, "paz": 10, "listop": 11, "lis": 11, "grud": 12, "gru": 12, "sty": 1, "kwi": 4, "cze": 6,
           "sie": 8, "wrz": 9}


def _pl_month(word: str) -> int:
    w = word.lower()
    return next((v for k, v in sorted(_PL_MON.items(), key=lambda kv: -len(kv[0])) if w.startswith(k)), 0)


def _pl_title(t: str) -> str:
    if any(ch.islower() for ch in t):
        return t
    small = {"i", "w", "z", "na", "do", "od", "dla", "oraz", "ze", "we", "po", "pod", "o"}
    out = []
    for i, w in enumerate(t.split(" ")):
        core = w.strip(".,:;!?„”\"()|")
        if core in {"NOSPR", "FBM", "AUKSO", "II", "III", "IV", "V", "VI", "XX", "XXI"}:
            out.append(w)
        elif i and w.lower() in small:
            out.append(w.lower())
        else:
            out.append("-".join(x[:1] + x[1:].lower() for x in w.split("-")))
    return " ".join(out)


# Gästarrangörernas evenemang i filharmonierna är ofta pop, kabaré och show; de tas med bara när titeln säger
# klassiskt eller jazz.
_PL_GUEST_OK = re.compile(r"jazz|orkiestr|orchestr|filharmon|symfoni|kwartet|quartet|\btrio\b|recital|chór|choir|"
                          r"organ|fortepian|skrzyp|wiolonczel|kameral|oratori|requiem|msza|mozart|beethoven|bach|"
                          r"chopin|vivaldi|händel|haendel|barok", re.I)


# ---------------------------------------------------------------- NOSPR (Katowice)
# /pl/kalendarz/?miesiac=YYYY-MM: en rad per dag (time[datetime]) med kort (kategorier, tid, titel, sal i
# p.description). Utbildning (Edukacja, ljudpromenader, rundturer) hoppas över.

def fetch_nospr(house: dict, cfg: dict) -> list[Performance]:
    base = "https://nospr.org.pl"
    out, seen = [], set()
    for y, mo in _ym_iter(today_in(house["tz"]), 10):
        soup = BeautifulSoup(get_text(f"{base}/pl/kalendarz/", params={"miesiac": f"{y}-{mo:02d}"}), "lxml")
        for row in soup.select("div.calendar__row"):
            d = row.select_one(".term time[datetime]")
            if not d or not d["datetime"].startswith(f"{y}-{mo:02d}"):
                continue
            for tile in row.select("div.tile--calendar"):
                a = tile.select_one("a.tile__link[href]")
                h = tile.select_one(".tile__title")
                cats = [clean(c.get_text()) for c in tile.select(".category")]
                hr = tile.select_one(".tile__term .hour")
                desc = tile.select_one("p.description")
                if not a or not h:
                    continue
                k = (a["href"], d["datetime"])
                if k in seen:
                    continue
                seen.add(k)
                cat = " ".join(cats)
                if re.search(r"edukacja|spacer|zwiedzan|warsztat|on tour|muzyka świata", cat, re.I):
                    continue
                if "zewnętrzny organizator" in cat.lower() and not _PL_GUEST_OK.search(h.get_text(" ")):
                    continue
                out.append(Performance(
                    house_id=house["id"], title=clean(h.get_text(" ")), date=d["datetime"],
                    time=_cz_hhmm(hr.get_text() if hr else ""),
                    genre=("Jazz" if re.search(r"jazz", cat, re.I)
                           else "Barn & familj" if re.search(r"razem wśród dźwięków|dzieci|rodzin", cat, re.I)
                           else "Kör & vokal" if "chóraln" in cat.lower()
                           else "Kammarmusik" if re.search(r"kameraln|muzyka dawna", cat, re.I)
                           else "Recital" if "organow" in cat.lower()
                           else "Orkester" if re.search(r"symfoniczn|orkiestry gościnne|nospr poleca", cat, re.I)
                           else ""),
                    venue=clean(desc.get_text()) if desc and re.search(r"sala", desc.get_text(), re.I) else "",
                    url=base + a["href"], note=cat,
                ))
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Polska Filharmonia Bałtycka (Gdańsk)
# /repertuar?layout=timeline&start=N (10 per sida): datum "poniedziałek, 30/11/2026," med tid, sal och – för
# gästspel – "Organizator wydarzenia: …". Gästarrangörernas evenemang (balett, show) sorteras av filtret.

def fetch_gdansk(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmonia.gda.pl"
    out, seen = [], set()
    for start in range(0, 400, 10):
        soup = BeautifulSoup(get_text(f"{base}/repertuar", params={"layout": "timeline", "start": start}), "lxml")
        items = soup.select("div.eb-event-container")
        new = 0
        for x in items:
            a = x.select_one("a.eb-event-title[href]")
            info = x.select_one(".eb-event-date-info")
            m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", info.get_text() if info else "")
            if not a or not m:
                continue
            tm = x.select_one(".eb-time")
            day = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
            k = (a["href"], day, tm.get_text(strip=True) if tm else "")
            if k in seen:
                continue
            seen.add(k)
            new += 1
            desc = clean(x.select_one(".eb-description-details").get_text(" ")) if x.select_one(".eb-description-details") else ""
            org = re.search(r"Organizator wydarzenia:\s*(.+)", desc)
            title = clean(a.get_text(" "))
            if org and not _PL_GUEST_OK.search(title):
                continue
            if re.search(r"warsztat|wykład|bal gdański|koncert edukacyjny|\(odwołan", title, re.I):
                continue
            place = x.select_one(".fa-map-marker")
            out.append(Performance(
                house_id=house["id"], title=_pl_title(clean(a.get_text(" "))), date=day,
                time=_cz_hhmm(tm.get_text() if tm else ""), genre="",
                venue=clean(place.parent.get_text(" ")) if place else "", url=base + a["href"],
                note=("gästarrangör " + org.group(1)) if org else "",
            ))
        if not items or not new:
            break
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Filharmonia Poznańska
# /koncerty-miesiac/<månad>-<år>/ (polska månadsnamn utan diakritik): div.concert__item med id "2026-12-04-19-00",
# "godz. 19, Aula Uniwersytecka" och titeln i första stycket efter rubriken.

_PL_MON_SLUG = ["styczen", "luty", "marzec", "kwiecien", "maj", "czerwiec", "lipiec", "sierpien", "wrzesien",
                "pazdziernik", "listopad", "grudzien"]


def fetch_poznan(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmoniapoznanska.pl/koncerty-miesiac/"
    out, seen = [], set()
    for y, mo in _ym_iter(today_in(house["tz"]), 10):
        try:
            soup = BeautifulSoup(get_text(f"{base}{_PL_MON_SLUG[mo - 1]}-{y}/"), "lxml")
        except Exception:
            continue
        for x in soup.select("div.concert__item"):
            m = re.match(r"(\d{4}-\d\d-\d\d)-(\d\d)-(\d\d)", x.get("id", ""))
            info = x.select_one(".concert__info")
            if not m or not info:
                continue
            parts = []
            for p in info.find_all("p", recursive=False):
                if not p.get("class"):
                    parts = [clean(t) for t in p.stripped_strings]
                    break
            title = " – ".join(t for t in parts[:2] if t) if parts else ""
            if not title or (title, m.group(1)) in seen:
                continue
            seen.add((title, m.group(1)))
            tp = x.select_one(".concert__time")
            venue = re.sub(r"^godz\.?\s*[\d.:]+\s*,?\s*", "", clean(tp.get_text(" ")) if tp else "")
            a = x.select_one("a.concert__link[href], a[href*='/koncert']")
            out.append(Performance(
                house_id=house["id"], title=_pl_title(title), date=m.group(1), time=f"{m.group(2)}:{m.group(3)}",
                genre="", venue=venue, url=a["href"] if a else f"{base}{_PL_MON_SLUG[mo - 1]}-{y}/",
                note=" ".join(clean(li.get_text(" ")) for li in x.select("li.concert__artist"))[:300],
            ))
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Filharmonia Śląska (Katowice)
# /repertuar-roczny/YYYY/MM/: div.wp_theatre_event med titel, "3 stycznia 2027", tid, sal och biljettlänk.

def fetch_slaska(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmonia-slaska.eu/repertuar-roczny/"
    out, seen = [], set()
    for y, mo in _ym_iter(today_in(house["tz"]), 9):
        soup = BeautifulSoup(get_text(f"{base}{y}/{mo:02d}/"), "lxml")
        for x in soup.select("div.wp_theatre_event"):
            a = x.select_one(".wp_theatre_event_title a[href]")
            d = x.select_one(".wp_theatre_event_startdate")
            m = re.match(r"(\d{1,2})\s+(\S+)\s+(\d{4})", clean(d.get_text()) if d else "")
            if not a or not m or not _pl_month(m.group(2)):
                continue
            day = f"{m.group(3)}-{_pl_month(m.group(2)):02d}-{int(m.group(1)):02d}"
            tm = x.select_one(".wp_theatre_event_starttime")
            tm = _cz_hhmm(tm.get_text() if tm else "")
            if (a["href"], day, tm) in seen:
                continue
            seen.add((a["href"], day, tm))
            v = x.select_one(".wp_theatre_event_venue")
            tk = x.select_one("a.wp_theatre_event_tickets_url[href]")
            out.append(Performance(
                house_id=house["id"], title=clean(a.get_text(" ")).replace(" | ", " – "), date=day, time=tm,
                genre="", venue=clean(v.get_text()) if v else "", url=a["href"], ticket_url=tk["href"] if tk else "",
            ))
        _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Filharmonia Podkarpacka (Rzeszów)
# Repertoaren är WooCommerce-produkter i kategorierna /kategoria-produktu/repertuar/<år>/ (15 per sida):
# titel (ofta "KONCERT SYMFONICZNY"), "AB 20 listopada 2026r." och tid.

def fetch_rzeszow(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmonia.rzeszow.pl/kategoria-produktu/repertuar/"
    t = today_in(house["tz"])
    out, seen = [], set()
    for y in (t.year, t.year + 1):
        for page in range(1, 15):
            try:
                soup = BeautifulSoup(get_text(f"{base}{y}/" + (f"page/{page}/" if page > 1 else "")), "lxml")
            except Exception:
                break
            items = soup.select("div.product-inner")
            new = 0
            for x in items:
                a = x.select_one("li.title a[href]")
                d = x.select_one("li.data")
                m = re.search(r"(\d{1,2})\s+([a-ząćęłńóśźż]+)\s+(\d{4})", clean(d.get_text()) if d else "")
                if not a or not m or not _pl_month(m.group(2)) or a["href"] in seen:
                    continue
                seen.add(a["href"])
                new += 1
                tm = x.select_one("li.godzina")
                tk = x.select_one("a.kup-bilet-button[href]")
                desc = x.select_one("li.woo-desc")
                out.append(Performance(
                    house_id=house["id"], title=_pl_title(clean(a.get_text(" "))),
                    date=f"{m.group(3)}-{_pl_month(m.group(2)):02d}-{int(m.group(1)):02d}",
                    time=_cz_hhmm(tm.get_text() if tm else ""), genre="", url=a["href"],
                    ticket_url=tk["href"].strip() if tk else "",
                    note=re.sub(r"^.*?\d{4}\s*r\.?\s*", "", clean(desc.get_text(" ")) if desc else "")[:300],
                ))
            if not items or not new:
                break
            _time.sleep(0.4)
    return out


# ---------------------------------------------------------------- Filharmonia im. Mieczysława Karłowicza (Szczecin)
# /pl/wydarzenia: varje evenemang har time[datetime], serie (.period), titel och typ (.offer: Koncert symfoniczny,
# Koncert kameralny … Zwiedzanie, Wydarzenie niezależne).

def fetch_szczecin(house: dict, cfg: dict) -> list[Performance]:
    base = "https://filharmonia.szczecin.pl"
    out, seen = [], set()
    soup = BeautifulSoup(get_text(f"{base}/pl/wydarzenia"), "lxml")
    for x in soup.select("div.title"):
        t = x.select_one("time.time[datetime]")
        a = x.select_one(".info a[href]")
        m = re.match(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", t["datetime"] if t else "")
        if not a or not m or (a["href"], m.group(1), m.group(2)) in seen:
            continue
        seen.add((a["href"], m.group(1), m.group(2)))
        offer = clean(x.select_one(".offer").get_text()) if x.select_one(".offer") else ""
        period = clean(x.select_one(".period").get_text()) if x.select_one(".period") else ""
        if re.search(r"zwiedzan|wystaw|warsztat|niezależ|spotkani", offer + " " + a.get_text(), re.I):
            continue
        out.append(Performance(
            house_id=house["id"], title=clean(a.get_text(" ")).replace(" | ", " – "), date=m.group(1), time=m.group(2),
            genre=("Orkester" if "symfoniczn" in offer.lower() else "Kammarmusik" if "kameraln" in offer.lower()
                   else "Barn & familj" if re.search(r"dzieci|rodzin|familij", offer + period, re.I) else ""),
            url=base + a["href"], note=f"{period} {offer}".strip(),
        ))
    return out


# ---------------------------------------------------------------- Cavatina Hall (Bielsko-Biała)
# Startsidan listar alla kommande evenemang (article.event med data-date som unix-tid, titel och undertitel).
# Mest pop, kabaré och show; det klassiska och jazzen väljs ut av det vanliga filtret (strict).

def fetch_cavatina(house: dict, cfg: dict) -> list[Performance]:
    tz = ZoneInfo(house["tz"])
    out, seen = [], set()
    for x in BeautifulSoup(get_text("https://cavatinahall.pl/"), "lxml").select("article.event[data-date]"):
        a = x.select_one("a.title[href]")
        h = x.select_one("a.title h3")
        if not a or not h or not x["data-date"].isdigit():
            continue
        dt = datetime.fromtimestamp(int(x["data-date"]), tz)
        if (a["href"], dt) in seen:
            continue
        seen.add((a["href"], dt))
        sub = clean(" ".join(p.get_text(" ") for p in a.select("p")))
        out.append(Performance(
            house_id=house["id"], title=_pl_title(clean(h.get_text(" "))), date=dt.strftime("%Y-%m-%d"),
            time=dt.strftime("%H:%M"), genre="", url=a["href"], note=sub[:200],
        ))
    return out


# ---------------------------------------------------------------- Finland: Espoo, Pietarsaari, Kuopio, Rovaniemi

_FI_SERIES_ORCH = re.compile(r"tapiola-sarja|indie-sarja|afterwork", re.I)
# Espoon kulttuurikeskus hyr ut salarna mest till pop och show; ur stadens evenemangslista tas bara det som namnet visar
# är jazz eller klassiskt (Tapiola Sinfoniettas konserter kommer från orkesterns egen sida).
_ESPOO_KEEP = re.compile(r"jazz|\bumo\b|big ?band|kvartet|quartet|kvintet|quintet|\btrio\b|sinfonia|orkesteri|"
                         r"kamarimusiik|kuoro|urku|barokki|klassi|requiem|messu", re.I)


def fetch_espoo(house: dict, cfg: dict) -> list[Performance]:
    out, own = [], set()
    soup = BeautifulSoup(get_text("https://tapiolasinfonietta.fi/konsertit/"), "lxml")
    for c in soup.select("section.concert-card"):
        h = c.select_one("h2")
        a = c.select_one("a[href*='/konsertit/']")
        place = clean((c.select_one(".ee-postmeta-custom") or h).get_text(" "))
        m = re.search(r"(\d\d)\.(\d\d)\.(20\d\d)\s+(\d\d:\d\d)", c.get_text(" "))
        if not h or not m or "kulttuurikeskus" not in place.lower():
            continue
        title = clean(h.get_text(" "))
        series = " ".join(x.get_text(" ", strip=True) for x in c.select(".ee-postmeta-term"))
        key = (title.lower(), f"{m.group(3)}-{m.group(2)}-{m.group(1)}")
        if key in own:
            continue
        own.add(key)
        out.append(Performance(
            house_id=house["id"], title=title, date=key[1], time=m.group(4),
            genre=("Barn & familj" if re.search(r"lasten|perhe", title, re.I)
                   else "Orkester" if _FI_SERIES_ORCH.search(series) else ""),
            venue=re.sub(r",\s*Espoon kulttuurikeskus", "", place), url=a["href"] if a else house["web"],
            note="Tapiola Sinfonietta " + series,
        ))
    url = ("https://api.espoo.fi/events/v1/event/?location=tprek:20402&start=today&page_size=100"
           "&sort=start_time&format=json")
    for _ in range(10):
        d = _j(url)
        for e in d.get("data") or []:
            name = clean((e.get("name") or {}).get("fi"))
            if not name or not e.get("start_time") or not _ESPOO_KEEP.search(name) or re.match(r"EMO\b", name):
                continue
            day, tm = iso_to_local(e["start_time"], house["tz"])
            if (name.lower(), day) in own:
                continue
            status = "utsalt" if re.search(r"loppuunmyyty|täynnä", name, re.I) else ""
            name = clean(re.sub(r"\s*\((?:loppuunmyyty|täynnä)[^)]*\)|\s*/\s*täynnä", "", name, flags=re.I))
            out.append(Performance(
                house_id=house["id"], title=name, date=day, time=tm, status=status,
                genre="Jazz" if re.search(r"jazz|\bumo\b|big ?band|quintet|kvintetti", name, re.I) else "",
                url=f"https://www.espoo.fi/fi/tapahtumat/{e['id']}",
                note=clean((e.get("short_description") or {}).get("fi"))[:300],
            ))
        url = (d.get("meta") or {}).get("next")
        if not url:
            break
    return out


# Campus Allegro (Pietarsaari/Jakobstad): evenemangslistan (Elementor + FacetWP), tolv per sida med ?fwp_paged=N.
# Korten har dag och månad ("01 Dec") men inget år; mest pop, standup och marknader, så strict.
_EN_MON3 = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _year_for(month: int, day: int, t) -> str:
    y = t.year + (1 if month < t.month - 1 else 0)
    return f"{y}-{month:02d}-{day:02d}"


def fetch_campus_allegro(house: dict, cfg: dict) -> list[Performance]:
    t = today_in(house["tz"])
    out, seen = [], set()
    for page in range(1, 25):
        soup = BeautifulSoup(get_text(f"https://campusallegro.fi/evenemang/?fwp_paged={page}"), "lxml")
        cards = soup.select("section.big-date-wrapper")
        if not cards:
            break
        last = ""
        for c in cards:
            dm = [x.get_text(strip=True) for x in c.select(".datum")]
            a = c.select_one("a[href*='/evenemang/']")
            if len(dm) < 2 or not dm[0].isdigit() or dm[1][:3].lower() not in _EN_MON3 or not a:
                continue
            day = _year_for(_EN_MON3[dm[1][:3].lower()], int(dm[0]), t)
            last = day
            info = [x.get_text(" ", strip=True) for x in c.select(".elementor-post-info__item")]
            tm = next((re.match(r"\d\d:\d\d", x).group(0) for x in info if re.match(r"\d\d:\d\d", x)), "")
            venue = next((x for x in info if not re.match(r"\d\d:\d\d", x)), "")
            title = clean(a.get_text(" "))
            if (title, day, tm) in seen:
                continue
            seen.add((title, day, tm))
            out.append(Performance(house_id=house["id"], title=title, date=day, time=tm, genre="",
                                   venue="" if "allegro" in venue.lower() else venue, url=a["href"],
                                   note=venue))
        if last and last > (t + timedelta(days=400)).isoformat():
            break
    return out


# Kuopion musiikkikeskus: /ohjelmisto/ listar hela säsongen; husets egna klasser på varje evenemang
# (klassinen, kaupunginorkesteri, perhe-lapset, viihde, stand-up …) avgör vad som tas med.
def fetch_kuopio(house: dict, cfg: dict) -> list[Performance]:
    soup = BeautifulSoup(get_text("https://www.kuopionmusiikkikeskus.fi/ohjelmisto/"), "lxml")
    out = []
    for ev in soup.select("div.event"):
        cls = set(ev.get("class") or [])
        a = ev.select_one(".event-info h2 a")
        ps = ev.select(".event-info p")
        if not a or not ps:
            continue
        orch = "kaupunginorkesteri" in cls
        if not ("klassinen" in cls or "jazz" in cls or (orch and "perhe-lapset" in cls)):
            continue
        m = re.search(r"(\d\d)\.(\d\d)\.(20\d\d)\s+klo\s+(\d{1,2})(?:[.:](\d\d))?", ps[0].get_text(" "))
        if not m:
            continue
        title = clean(a.get_text(" "))
        if re.search(r"avoin harjoitus|luento", title, re.I):
            continue
        venue = clean(re.sub(r".*?klo\s+[\d.:\-–]+\s*", "", ps[0].get_text(" ")))
        out.append(Performance(
            house_id=house["id"], title=_cz_title(title) if title.isupper() else title,
            date=f"{m.group(3)}-{m.group(2)}-{m.group(1)}", time=f"{int(m.group(4)):02d}:{m.group(5) or '00'}",
            genre=("Barn & familj" if "perhe-lapset" in cls else "Jazz" if "jazz" in cls
                   else "Orkester" if orch else ""),
            venue="" if venue == "Konserttisali" else venue, url=a["href"],
            note=clean(ps[1].get_text(" ")) if len(ps) > 1 else "",
        ))
    return out


# Korundi (Rovaniemi): Lapin kamariorkesteris säsongsprogram är en löptext. Varje konsert börjar med en h4 där varje
# rad är "To 3.12. klo 18 Korundi" (en rad per ort) och sista raden är titeln; året står i rubriken "Syksy 2026".
_KOR_LINE = re.compile(r"^(?:Ma|Ti|Ke|To|Pe|La|Su)\s+(\d{1,2})\.(\d{1,2})\.\s*klo\s*(\d{1,2})(?:[.:](\d\d))?\s+(.*)$")


def fetch_korundi(house: dict, cfg: dict) -> list[Performance]:
    url = "https://korundi.fi/fi/kavijalle/lapin-kamariorkesteri/kausiohjelma"
    w = BeautifulSoup(get_text(url), "lxml").select_one("div.widget-editor")
    out, year = [], None
    for el in w.find_all(["h2", "h4"]) if w else []:
        if el.name == "h2":
            m = re.search(r"20\d\d", el.get_text())
            year = int(m.group(0)) if m else year
            continue
        for br in el.find_all("br"):
            br.replace_with("\n")
        lines = [clean(x) for x in el.get_text().split("\n") if clean(x)]
        dates, rest = [], []
        for ln in lines:
            m = _KOR_LINE.match(ln)
            if m:
                if m.group(5).startswith("Korundi"):
                    dates.append((int(m.group(1)), int(m.group(2)), f"{int(m.group(3)):02d}:{m.group(4) or '00'}"))
                    if m.group(5)[7:].strip():
                        rest.append(m.group(5)[7:].strip())
            else:
                rest.append(ln)
        if not dates or not year or not rest:
            continue
        title = " – ".join(rest)
        for d, mo, tm in dates:
            out.append(Performance(
                house_id=house["id"], title=title, date=f"{year}-{mo:02d}-{d:02d}", time=tm,
                genre=("Barn & familj" if re.search(r"perhe|lapsi|lasten", title, re.I)
                       else "Orkester" if re.search(r"sinfonia", title, re.I)
                       else "Kammarmusik" if re.search(r"kamarikonsert", title, re.I) else ""),
                url=url, note="Lapin kamariorkesteri",
            ))
    return out


# ---------------------------------------------------------------- Island och Färöarna

_IS_MON = {m: i for i, m in enumerate("jan feb mar apr maí jún júl ágú sep okt nóv des".split(), 1)}


# Salurinn (Kópavogur): WordPress-API /wp-json/wp/v2/event med datum utan år ("25.nóv"); året räknas från när
# evenemanget publicerades. Serierna (event_umbrella) Tíbrá, Klassík í Salnum och Jazz í Salnum ger genren; resten
# (mest pop och visor) går genom det vanliga filtret (strict).
_SALUR_SERIES = {133: "", 186: "", 172: "Jazz", 287: "Jazz"}


def fetch_salurinn(house: dict, cfg: dict) -> list[Performance]:
    import html as _html
    t = today_in(house["tz"])
    out, seen = [], set()
    for page in range(1, 4):
        rows = _j("https://salurinn.kopavogur.is/wp-json/wp/v2/event?per_page=100&page=" + str(page) +
                  "&_fields=date,link,title,acf.start_date,acf.start_time,acf.location,event_umbrella")
        if not rows:
            break
        for e in rows:
            acf = e.get("acf") or {}
            m = re.match(r"(\d{1,2})\.(\w{3})", acf.get("start_date") or "")
            if not m or m.group(2).lower() not in _IS_MON:
                continue
            pub = datetime.fromisoformat(e["date"][:10]).date()
            mo, d = _IS_MON[m.group(2).lower()], int(m.group(1))
            y = pub.year + (1 if (mo, d) < (pub.month, pub.day) and (pub.month - mo) % 12 > 1 else 0)
            day = f"{y}-{mo:02d}-{d:02d}"
            if day < t.isoformat():
                continue
            title = clean(_html.unescape(e["title"]["rendered"]))
            ser = [u for u in e.get("event_umbrella") or [] if u in _SALUR_SERIES]
            if (title, day) in seen:
                continue
            seen.add((title, day))
            out.append(Performance(
                house_id=house["id"], title=title, date=day, time=(acf.get("start_time") or "")[:5],
                genre=("Jazz" if re.search(r"jazz|djass|\bfeat\.", title, re.I)
                       else "Recital" if re.search(r"dichterliebe|winterreise|liederkreis|sönglög|ljóðatónleik", title, re.I)
                       else (_SALUR_SERIES[ser[0]] or "") if ser else ""), url=e.get("link") or house["web"],
                venue="" if (acf.get("location") or "Salurinn") == "Salurinn" else acf["location"],
                note="klassík" if ser and not _SALUR_SERIES[ser[0]] else "",
            ))
        if len(rows) < 100:
            break
    return out


# Hof (Akureyri): Menningarfélag Akureyrars evenemangslista; klassen "vidburdir" är Sinfóníuhljómsveit Norðurlands,
# "2013-2014" är konserter. Tid och sal läses från evenemangssidan ("21 .feb 16:00", Hamraborg/Hamrar).
_HOF_HALLS = re.compile(r"hamraborg|hamrar|hof|naust", re.I)


def fetch_hof(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.mak.is"
    t = today_in(house["tz"])
    soup = BeautifulSoup(get_text(base + "/is/vidburdir"), "lxml")
    out, done = [], set()
    for it in soup.select("div.event__single"):
        cls = set(it.get("class") or [])
        a = it.select_one("h3.title a[href]")
        if not a or a["href"] in done or not ({"vidburdir", "2013-2014"} & cls):
            continue
        done.add(a["href"])
        title = clean(a.get_text(" "))
        sn = "vidburdir" in cls
        if not sn and not re.search(cfg.get("keep", r"(?!x)x"), title, re.I):
            continue
        det = BeautifulSoup(get_text(base + a["href"]), "lxml")
        _time.sleep(_DELAY)
        loc = clean((det.select_one(".location") or det).get_text(" ")) if det.select_one(".location") else ""
        if loc and not _HOF_HALLS.search(loc):
            continue
        dates = det.select_one(".dates")
        for m in re.finditer(r"(\d{1,2})\s*\.\s*(\w{3})\w*\s+(\d\d:\d\d)", dates.get_text(" ") if dates else ""):
            mo = _IS_MON.get(m.group(2).lower())
            if not mo:
                continue
            out.append(Performance(
                house_id=house["id"], title=title, date=_year_for(mo, int(m.group(1)), t), time=m.group(3),
                genre=("Barn & familj" if "fyrir-born" in cls
                       else "Kör & vokal" if re.search(r"kór|aríu|söng", title, re.I)
                       else "Kammarmusik" if re.search(r"kvartett|tríó|trio|kammer", title, re.I)
                       else "Jazz" if re.search(r"jazz|djass", title, re.I)
                       else "Recital" if re.search(r"fiðl|píanó|orgel", title, re.I)
                       else "Orkester" if sn else ""),
                venue=loc, url=base + a["href"],
                note="Sinfóníuhljómsveit Norðurlands" if sn else "",
            ))
    return out


# Norðurlandahúsið (Tórshavn): sidans egen sökning POST /api/events/search (JSON, ingen nyckel), kategori Music.
# Datum som "ley. 05 des. 14.00" utan år; dateTo är en andra föreställning när den har en tid.
_FO_MON = {m: i for i, m in enumerate("jan feb mar apr mai jun jul aug sep okt nov des".split(), 1)}
_FO_HALLS = {"Hall1": "Høllin", "Hall2": "Klingran", "Hall3": "Dansistovan", "Hall4": "Skálin", "Hall5": "Norðurstova",
             "Hall6": "Eystur- og Vesturstova", "Hall7": "Stórhøll", "Hall9": "Forhøllin", "Hall8": ""}


def fetch_nlh(house: dict, cfg: dict) -> list[Performance]:
    from common import _session
    t = today_in(house["tz"])
    out = []
    for page in range(1, 10):
        r = _session.post("https://www.nlh.fo/api/events/search", timeout=30,
                          json={"lang": "fo", "page": page, "category": "Music", "isFront": False})
        d = r.json()
        for e in d.get("items") or []:
            title = clean(e.get("name"))
            desc = clean(e.get("description"))
            hall = " / ".join(x for x in (_FO_HALLS.get(h, "") for h in (e.get("place") or "").split()) if x)
            for raw in (e.get("dateFrom"), e.get("dateTo")):
                m = re.search(r"(\d{1,2})\s+(\w{3})\w*\.?\s+(\d{1,2})[.:](\d\d)", raw or "")
                if not m or m.group(2).lower() not in _FO_MON:
                    continue
                out.append(Performance(
                    house_id=house["id"], title=title,
                    date=_year_for(_FO_MON[m.group(2).lower()], int(m.group(1)), t),
                    time=f"{int(m.group(3)):02d}:{m.group(4)}",
                    genre=("Jazz" if re.search(r"jazz", title + " " + desc, re.I)
                           else "Barn & familj" if re.search(r"familju|barna|børn", title, re.I)
                           else "Orkester" if re.search(r"symfoniorkest|hornorkest|orkestur", title + " " + desc, re.I)
                           else ""),
                    venue=hall, url="https://www.nlh.fo/?event=" + str(e.get("id")),
                    status={"SoldOut": "utsalt", "Cancelled": "installt"}.get(e.get("status") or "", ""),
                    note=desc,
                ))
        if not d.get("hasMore"):
            break
    return out


# ---------------------------------------------------------------- Frankrike

_FR_MON = {m: i for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                         "septembre", "octobre", "novembre", "décembre"], 1)}


# Maison de la Radio et de la Musique: /agenda?page=N (Drupal), tolv kort per sida. Bara typen "Concert" i huset;
# radioorkestrarnas turnéer (Elbphilharmonie, Isarphilharmonie …) och radioprogram inför publik tas inte med.
def fetch_radio_france(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.maisondelaradioetdelamusique.fr"
    out, seen = [], set()
    for page in range(0, 40):
        soup = BeautifulSoup(get_text(f"{base}/agenda?page={page}"), "lxml")
        cards = soup.select("div.card--agenda")
        if not cards:
            break
        new = 0
        for c in cards:
            a = c.select_one("a[href*='/evenement/']")
            typ = clean((c.select_one(".field_event_type") or c).get_text(" ")) if c.select_one(".field_event_type") else ""
            loc = clean(c.select_one(".location").get_text(" ")) if c.select_one(".location") else ""
            h = c.select_one("h2")
            day, mon, yr = (c.select_one(x) for x in (".Event-Day", ".Event-Month", ".Event-Year"))
            if not (a and h and day and mon and yr):
                continue
            key = a["href"]
            if key in seen:
                continue
            seen.add(key)
            new += 1
            if typ.lower() != "concert" or "maison de la radio" not in loc.lower():
                continue
            mo = _FR_MON.get(clean(mon.get_text()).lower())
            tm = re.search(r"(\d{1,2})h(\d\d)", c.get_text(" "))
            if not mo:
                continue
            people = " ".join(clean(x.get_text(" ")) for x in c.select(".field_soloist, .field_conductor"))
            band = clean(c.select_one(".more-info").get_text(" ")).lstrip("_") if c.select_one(".more-info") else ""
            out.append(Performance(
                house_id=house["id"], title=clean(h.get_text(" ")),
                date=f"{clean(yr.get_text())}-{mo:02d}-{int(clean(day.get_text())):02d}",
                time=f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                # Jazzserien (Jazz sur le vif) spelas i Studio 104 och syns bara på gruppnamnen
                genre=("Jazz" if re.search(r"jazz", band + " " + h.get_text(), re.I)
                       or ("104" in loc and re.search(r"\b(trio|quartet|quintet|sextet|septet)\b|parisien|bethmann",
                                                      h.get_text(), re.I)) else ""),
                venue=re.sub(r"^Maison de la Radio et de la Musique\s*-\s*", "", loc),
                url=base + key.split("?")[0], note=" ".join([band, people]),
            ))
        if not new:
            break
        _time.sleep(_DELAY)
    return out


# ---------------------------------------------------------------- Tyskland (omgång 3)

def _de_perf(house, title, d, tm="", genre="", venue="", url="", note="", status=""):
    return Performance(house_id=house["id"], title=clean(title), date=d, time=tm, genre=genre, venue=clean(venue),
                       url=url, note=clean(note)[:300], status=status)


def fetch_bonn(house: dict, cfg: dict) -> list[Performance]:
    """Beethoven Orchester Bonn: konsertsidan listar säsongens kort; datumet står i klassen _sdate__ÅÅÅÅMMDD och
    raderna i kortet är "dd/mm/åååå hh:mm", titel, serie och sal."""
    base = "https://www.beethoven-orchester.de/"
    soup = BeautifulSoup(get_text(base + "konzerte/"), "lxml")
    out = []
    for c in soup.select("div._segment__cpatterns__element"):
        m = next((re.match(r"_sdate__(\d{4})(\d\d)(\d\d)$", k) for k in c.get("class", []) if k.startswith("_sdate__")), None)
        info = c.select_one("._segment__cpatterns__element__content__info")
        if not m or not info:
            continue
        lines = [clean(x.get_text(" ")) for x in info.select("p")]
        tm = re.search(r"(\d\d):(\d\d)", c.get_text(" "))
        series = lines[2] if len(lines) > 2 else ""
        venue = lines[3] if len(lines) > 3 else ""
        if venue and not re.search(r"beethoven", venue, re.I):
            continue  # Gastspiele utanför Beethovenhalle
        comp = clean(c.select_one("._tablespan").get_text(" · ")) if c.select_one("._tablespan") else ""
        out.append(_de_perf(house, c.get("data-_title") or (lines[1] if len(lines) > 1 else ""),
                            f"{m.group(1)}-{m.group(2)}-{m.group(3)}", tm.group(0) if tm else "",
                            "Barn & familj" if re.search(r"b\.jung|familien|sitzkissen|kinder", series, re.I) else "",
                            venue, base + (c.get("data-uri_details") or "konzerte/").lstrip("/"), f"{series} {comp}"))
    return out


def fetch_bochum(house: dict, cfg: dict) -> list[Performance]:
    """Bochumer Symphoniker (Anneliese Brost Musikforum): programmets egen sökning svarar med JSON där "events" är
    HTML med a.event-teaser-l (etikett, rubrik, text, datum "So 06. Dez 26" och klockslag)."""
    base = "https://www.bochumer-symphoniker.de"
    t = today_in(house["tz"])
    out = []
    for page in range(1, 30):
        r = _session.post(f"{base}/programm?type=1691066967", timeout=30,
                          data={"detailPage": "16", "day": str(t.day), "month": str(t.month), "year": str(t.year),
                                "page": str(page), "viewType": "list"})
        r.raise_for_status()
        d = r.json()
        soup = BeautifulSoup(d.get("events") or "", "lxml")
        cards = soup.select("a.event-teaser-l")
        if not cards:
            break
        for a in cards:
            badge = clean(" ".join(x.get_text(" ") for x in a.select(".badge")))
            h = a.select_one(".headline")
            dates = a.select_one(".dates")
            if not h or not dates:
                continue
            if re.search(r"führung|on tour", badge, re.I):
                continue
            m = re.search(r"(\d{1,2})\.\s*([A-Za-zä]{3})\w*\.?\s*(\d\d)\b", dates.get_text(" "))
            if not m or m.group(2).lower() not in _DE_MON_SHORT:
                continue
            tm = re.search(r"(\d{1,2}):(\d\d)", dates.get_text(" "))
            txt = clean(a.select_one(".richtext").get_text(" ")) if a.select_one(".richtext") else ""
            out.append(_de_perf(house, h.get_text(" "),
                                f"20{m.group(3)}-{_DE_MON_SHORT[m.group(2).lower()]:02d}-{int(m.group(1)):02d}",
                                f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                                "Barn & familj" if re.search(r"musikschule|kinder|famil", badge, re.I) else "",
                                "", urljoin(base, a.get("href", "")), f"{badge} {txt}"))
        if page >= max(d.get("pages") or [1]):
            break
        _time.sleep(_DELAY)
    return out


def fetch_duisburg(house: dict, cfg: dict) -> list[Performance]:
    """Duisburger Philharmoniker: konsertkalendern är en månadstabell med titel och länk per dag; klockslag och sal
    står bara på konsertsidan ("Beginn: 19:30 Uhr", "Ort ...")."""
    soup = BeautifulSoup(get_text("https://www.duisburger-philharmoniker.de/konzertkalender/"), "lxml")
    t = today_in(house["tz"]).isoformat()
    rows = []
    for mon in soup.select("div.koKaEinMonat[id]"):
        ym = mon["id"]
        for art in mon.select("article.konzert"):
            day = re.match(r"(\d{1,2})\.", clean(art.select_one(".monatTag").get_text()) if art.select_one(".monatTag") else "")
            if not day:
                continue
            d = f"{ym}-{int(day.group(1)):02d}"
            for a in art.select(".datKoTitel a[href]"):
                if d >= t:
                    rows.append((d, a["href"], a.get("title") or a.get_text(" ")))
    info: dict[str, tuple] = {}
    out = []
    for d, href, title in rows:
        if href not in info:
            try:
                s = BeautifulSoup(get_text(href), "lxml")
            except Exception:
                s = None
            ps = [clean(x.get_text(" ")) for x in s.select("p.dpInfos")] if s else []
            tm = next((re.search(r"(\d{1,2}):(\d\d)", x) for x in ps if "Beginn" in x), None)
            venue = next((x for x in ps if not re.search(r"\d", x)), "")
            h1 = s.select_one("h1") if s else None
            info[href] = (f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", venue,
                          clean(s.select_one("meta[name=description]")["content"]) if s and s.select_one("meta[name=description]") else "")
            _time.sleep(_DELAY)
        tm, venue, desc = info[href]
        ts = BeautifulSoup(title, "lxml")
        for x in ts.select(".zeigeInKurz"):
            x.decompose()
        title = clean(ts.get_text(" "))
        # Orkestern spelar också i museer, kyrkor, skolor och på turné; här bara Mercatorhalle
        if not re.search(cfg.get("venue_only", "."), venue, re.I):
            continue
        out.append(_de_perf(house, title, d, tm,
                            "Barn & familj" if re.search(r"klasse-klassik|familie|kinder", href) else "",
                            venue, href, desc))
    return out


def fetch_cottbus(house: dict, cfg: dict) -> list[Performance]:
    """Staatstheater Cottbus: spelplanen per månad (?monat=ÅÅÅÅ-MM); bara föreställningar i sparten "Konzert"."""
    t = today_in(house["tz"])
    out = []
    for i in range(10):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        soup = BeautifulSoup(get_text(f"https://www.staatstheater-cottbus.de/de/programm/spielplan.html?monat={y}-{m:02d}"), "lxml")
        for line in soup.select("div.calender-line"):
            fd = line.select_one(".fulldate")
            if not fd:
                continue
            for e in line.select("div.event-table"):
                dv = e.select_one(".event-divisions")
                if not dv or "konzert" not in dv.get_text().lower():
                    continue
                h = e.select_one("h3")
                a = e.select_one("a.headline[href]")
                tm = re.search(r"(\d{1,2}):(\d\d)", e.select_one(".event-time").get_text() if e.select_one(".event-time") else "")
                sub = e.select_one(".subtitle")
                out.append(_de_perf(house, h.get_text(" ") if h else "", clean(fd.get_text()),
                                    f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                                    "Barn & familj" if re.search(r"famil|minis|mucki|musiqa", h.get_text() if h else "", re.I) else "",
                                    e.select_one(".event-location").get_text(" ") if e.select_one(".event-location") else "",
                                    urljoin("https://www.staatstheater-cottbus.de/", a["href"]) if a else "",
                                    sub.get_text(" ") if sub else "",
                                    "utsalt" if e.select_one(".sold-out") else ""))
        _time.sleep(_DELAY)
    return out


def fetch_darmstadt(house: dict, cfg: dict) -> list[Performance]:
    """Staatstheater Darmstadt: hela spelplanen står på en sida; sparten syns inte i kortet men konsertproduktionerna
    heter t.ex. /veranstaltungen/3-sinfoniekonzert.2235/ (Sinfonie-, Kammer-, Familien-, Neujahrskonzert …)."""
    base = "https://www.staatstheater-darmstadt.de"
    soup = BeautifulSoup(get_text(base + "/spielplan/"), "lxml")
    out = []
    for art in soup.select("article.js-termin"):
        a = art.select_one("a.termin__anchor[href]")
        tm = art.select_one("time[datetime]")
        if not a or not tm:
            continue
        slug = a["href"].split("?")[0]
        if not re.search(r"konzert|soli-fan-tutti", slug) or re.search(r"aktion-theaterfoyer", slug):
            continue
        lt = iso_to_local(tm["datetime"], house["tz"])
        meta = art.select_one(".termin__meta")
        venue = next((clean(s.get_text()) for s in meta.find_all("span", recursive=False)), "") if meta else ""
        det = art.select_one(".termin__details")
        badge = clean(art.select_one(".termin__kalendarien").get_text(" ")) if art.select_one(".termin__kalendarien") else ""
        out.append(_de_perf(house, art.select_one(".termin__title").get_text(" "), lt[0], lt[1],
                            "Barn & familj" if re.search(r"teddy|minikonzert|familien|schulkonzert", slug) else "",
                            venue, base + a["href"], f"{badge} {det.get_text(' ') if det else ''}"))
    return out


def fetch_wiesbaden(house: dict, cfg: dict) -> list[Performance]:
    """Hessisches Staatstheater Wiesbaden: månadskalendern /spielplan/kalender/ÅÅÅÅ-MM/; kategori "Konzert"."""
    base = "https://www.staatstheater-wiesbaden.de"
    t = today_in(house["tz"])
    out = []
    for i in range(10):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        try:
            soup = BeautifulSoup(get_text(f"{base}/spielplan/kalender/{y}-{m:02d}/"), "lxml")
        except Exception:
            break
        for x in soup.select(".performance__colwrapper"):
            c = x.select_one(".performance__category")
            st = x.select_one("meta[itemprop=startDate]")
            if not c or not st or "konzert" not in c.get_text().lower():
                continue
            a = x.select_one(".performance__title a[href]")
            stage = clean(x.select_one(".performance__stage").get_text()).rstrip(":") if x.select_one(".performance__stage") else ""
            if cfg.get("venue_only") and not re.search(cfg["venue_only"], stage, re.I):
                continue
            sub = x.select_one(".performance__authorcomposer")
            out.append(_de_perf(house, x.select_one(".performance__title").get_text(" ").strip().rstrip(":"),
                                st["content"][:10], st["content"][11:16], "", stage,
                                base + a["href"] if a else "", sub.get_text(" ") if sub else ""))
        _time.sleep(_DELAY)
    return out


def fetch_brso(house: dict, cfg: dict) -> list[Performance]:
    """BR-Symphonieorchester: konsertkalenderns öppna sökning (wp-json/v1/filter/concerts) ger alla konserter med
    sal; bara de i cfg["venue_only"] (Herkulessaal) tas med."""
    r = _session.post("https://www.brso.de/wp-json/v1/filter/concerts", json={"wpml_language": "de"}, timeout=40)
    r.raise_for_status()
    out = []
    for c in r.json()["data"]["concerts"]:
        loc = c.get("location") or ""
        if c.get("is_archive") or not re.search(cfg.get("venue_only", "."), loc, re.I):
            continue
        lt = iso_to_local(c["start"], house["tz"])
        title = BeautifulSoup(c.get("title") or "", "lxml").get_text(" ")
        out.append(_de_perf(house, title, lt[0], lt[1] if c.get("date_known", True) else "", "",
                            loc.split(",")[-1], c.get("url", ""), BeautifulSoup(c.get("subtitle") or "", "lxml").get_text(" "),
                            "utsalt" if re.search(r"ausverkauft", json.dumps(c, ensure_ascii=False), re.I) else ""))
    return out


def fetch_ndr_hannover(house: dict, cfg: dict) -> list[Performance]:
    """NDR: konsertkalendern för alla NDR-ensembler, 20 per sida (?page=N); bara de i Hannover (NDR Konzerthaus
    i Landesfunkhaus)."""
    base = "https://www.ndr.de/orchester_chor/alle-konzerte-im-ueberblick,konzertkalender-100.html"
    t = today_in(house["tz"]).isoformat()
    out = []
    for page in range(0, 40):
        soup = BeautifulSoup(get_text(f"{base}?brand=all&date={t}&page={page}"), "lxml")
        items = soup.select("li.program")
        if not items:
            break
        for li in items:
            sub = clean(li.select_one(".subtitle").get_text(" ")) if li.select_one(".subtitle") else ""
            if not re.match(r"hannover,\s*ndr", sub, re.I):
                continue  # Galerie Herrenhausen, Sprengel Museum o.d. är andra salar
            dd = li.select_one(".date"); mm = li.select_one(".month.nb-s"); yy = li.select_one(".year")
            a = li.select_one("h3 a[href]")
            if not (dd and mm and yy and a):
                continue
            mo = _DE_MON.get(clean(mm.get_text()).lower())
            tm = li.select_one(".time")
            who = clean(li.select_one(".performedby").get_text(" ")) if li.select_one(".performedby") else ""
            out.append(_de_perf(house, a.get_text(" "), f"{clean(yy.get_text())}-{mo:02d}-{int(re.sub(r'\D', '', dd.get_text())):02d}",
                                clean(tm.get_text()) if tm else "",
                                "Jazz" if "bigband" in who.lower() else
                                "Barn & familj" if re.search(r"zwergen|detektive|spurensuche", a.get_text(), re.I) else "",
                                sub.split(",", 1)[-1], urljoin("https://www.ndr.de", a["href"]), who))
        if len(items) < 20:
            break
        _time.sleep(_DELAY)
    return out


def fetch_heidelberg(house: dict, cfg: dict) -> list[Performance]:
    """Theater und Orchester Heidelberg: kalendern på en sida; bara det som spelas i Konzerthaus Stadthalle."""
    base = "https://www.theaterheidelberg.de"
    soup = BeautifulSoup(get_text(base + "/de/kalender"), "lxml")
    out = []
    for sec in soup.select("section.calendar-section"):
        day = sec.select_one("[data-date]")
        if not day:
            continue
        for it in sec.select(".calendar-item"):
            st = clean(it.select_one(".calendar-item__stages").get_text(" ")) if it.select_one(".calendar-item__stages") else ""
            if "stadthalle" not in st.lower():
                continue
            a = it.select_one("a.calendar-item__title")
            if not a:
                continue
            tm = re.search(r"(\d\d):(\d\d)", it.select_one(".calendar-item__time").get_text() if it.select_one(".calendar-item__time") else "")
            sub = it.select_one(".calendar-item__subtitle")
            attr = clean(" ".join(x.get_text(" ") for x in it.select(".calendar-item__highlightattributes, .calendar-arrtibutes")))
            out.append(_de_perf(house, a.get_text(" "), day["data-date"], tm.group(0) if tm else "",
                                "Barn & familj" if re.search(r"jugendkonzert|\(\d+\+\)|für kinder", attr, re.I) else "",
                                re.sub(r"^Konzerthaus Stadthalle Heidelberg,\s*", "", st), urljoin(base, a.get("href", "")),
                                f"{attr} {sub.get_text(' ') if sub else ''}"))
    return out


def fetch_kiel(house: dict, cfg: dict) -> list[Performance]:
    """Theater Kiel: spelplanen laddas i delar (POST ?ajax=1&offset=N&letzterTermin=…); varje föreställning har
    klasserna ort-NN och sparte-NN. Konzerthaus am Schloss är ort-17; Philharmonisches Orchester är sparte-12."""
    out = []
    last = "0"
    for off in range(0, 60):
        r = _session.post(f"https://theater-kiel.de/spielplan/index.html?ajax=1&offset={off}&letzterTermin={last}", timeout=30)
        r.raise_for_status()
        if not r.text.strip() or "ende erreicht" in r.text:
            break
        soup = BeautifulSoup(r.text, "lxml")
        for v in soup.select("div.vorstellung"):
            cls = v.get("class", [])
            if "ort-17" not in cls:
                continue
            col = v.select_one(".col")
            dtxt = clean(col.select_one(".heading").get_text(" ")) if col and col.select_one(".heading") else ""
            m = re.search(r"(\d{1,2})\.\s*([A-Za-zä]{3})\w*\.?\s*(20\d\d)", dtxt)
            a = v.select_one(".heading a[href*='produktionen']")
            if not m or not a or m.group(2).lower() not in _DE_MON_SHORT:
                continue
            tm = re.search(r"(\d{1,2})\.(\d\d)\s*(?:&nbsp;|\s)*Uhr", v.get_text(" ").replace("\xa0", " "))
            kind = clean(v.select_one(".col-md-6 .fw-bold").get_text(" ")) if v.select_one(".col-md-6 .fw-bold") else ""
            out.append(_de_perf(house, a.get_text(" "), f"{m.group(3)}-{_DE_MON_SHORT[m.group(2).lower()]:02d}-{int(m.group(1)):02d}",
                                f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                                ("Barn & familj" if re.search(r"famil|kinder|kids", a.get_text() + kind, re.I) else
                                 "Orkester" if "sparte-12" in cls and re.search(r"philharmonisch|sinfonie|neujahr", a.get_text(), re.I) else ""),
                                "", urljoin("https://theater-kiel.de/", a["href"].split("?")[0]), kind))
        m = re.search(r'class="d-none letzterTermin">(\d+)<', r.text)
        if not m:
            break
        last = m.group(1)
        _time.sleep(_DELAY)
    return out


_DE_SMALL = {"und", "mit", "den", "dem", "der", "die", "das", "des", "im", "in", "ins", "zu", "zum", "zur", "von", "vom",
             "am", "an", "auf", "aus", "für", "um", "&"}


def _de_case(t: str) -> str:
    """Versalrubrik ("INS NEUE JAHR MIT BEETHOVENS NEUNTER") -> "Ins neue Jahr mit Beethovens Neunter" ungefär:
    första bokstaven stor i varje ord utom korta funktionsord."""
    t = clean(t)
    if not t or not t.replace("ß", "").isupper():
        return t
    ws = t.lower().split(" ")
    return " ".join(w if (i and w in _DE_SMALL) else w[:1].upper() + w[1:] for i, w in enumerate(ws))


def fetch_nuernberg(house: dict, cfg: dict) -> list[Performance]:
    """Nürnberger Symphoniker: alla konserter på en sida; bara de i Meistersingerhalle."""
    base = "https://www.nuernbergersymphoniker.de"
    soup = BeautifulSoup(get_text(base + "/konzerte/alle-konzerte"), "lxml")
    out = []
    for w in soup.select(".further_item_info_wrap"):
        loc = clean(w.select_one(".concert_further_location").get_text(" ")) if w.select_one(".concert_further_location") else ""
        if "meistersingerhalle" not in loc.lower():
            continue
        top = w.select_one(".further_item_info_top")
        m = re.search(r"(\d{1,2})\.\s*([A-Za-zä]{3})\w*\.?\s*(20\d\d)", top.get_text(" ") if top else "")
        tm = re.search(r"(\d{1,2}):(\d\d)", top.get_text(" ") if top else "")
        a = w.select_one(".further_item_text_title a[href]")
        if not m or not a or m.group(2).lower() not in _DE_MON_SHORT:
            continue
        parts = [_de_case(x) for x in a.stripped_strings]
        title = " – ".join(x for x in parts if x)
        sol = w.select_one(".further_item_text_solists")
        out.append(_de_perf(house, title, f"{m.group(3)}-{_DE_MON_SHORT[m.group(2).lower()]:02d}-{int(m.group(1)):02d}",
                            f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", "",
                            "Kleiner Saal" if "kleiner saal" in loc.lower() else "Großer Saal", urljoin(base, a["href"]),
                            sol.get_text(" ") if sol else "",
                            "utsalt" if w.select_one(".leider_schon_ausverkauft") else ""))
    return out


def fetch_nwd(house: dict, cfg: dict) -> list[Performance]:
    """Nordwestdeutsche Philharmonie: konsertlistan filtrerad på ort (?ort=Bad Salzuflen). Titeln är ofta bara
    formatet ("Abonnementkonzert"); då läggs programmets första tonsättare till."""
    soup = BeautifulSoup(get_text("https://www.nwd-philharmonie.de/konzerte-und-tickets/?ort=Bad%20Salzuflen&zeitraum=&format="), "lxml")
    out = []
    for t in soup.select("div.nwd-programm-termin"):
        c1 = t.select_one(".col1")
        dm = re.search(r"(\d\d)\.(\d\d)\.(20\d\d)", c1.get_text(" ") if c1 else "")
        if not dm:
            continue
        tm = re.search(r"(\d{1,2}):(\d\d)", c1.get_text(" "))
        title = clean(t.select_one(".titel").get_text(" ")) if t.select_one(".titel") else ""
        sub = clean(t.select_one(".untertitel").get_text(" ")) if t.select_one(".untertitel") else ""
        desc = t.select_one(".beschreibung-kurz")
        comps = list(dict.fromkeys(clean(s.get_text()) for s in desc.select("strong"))) if desc else []
        if sub:
            title = f"{title}: {sub}"
        elif comps and re.search(r"konzert$", title, re.I):
            title = f"{title}: {', '.join(c.split()[-1] for c in comps[:3])}"
        a = t.select_one("a.detailbutton[href]")
        out.append(_de_perf(house, title, f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}",
                            f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                            "Barn & familj" if re.search(r"kinder|famil|xplore", title, re.I) else "",
                            "Konzerthalle", a["href"] if a else "", desc.get_text(" ") if desc else ""))
    return out


def fetch_halle(house: dict, cfg: dict) -> list[Performance]:
    """Bühnen Halle: spelplanen i sidor (?page=N); bara Staatskapelles konserter i Händel HALLE och
    Konzerthalle Ulrichskirche."""
    base = "https://www.buehnen-halle.de"
    out = []
    for page in range(1, 30):
        try:
            soup = BeautifulSoup(get_text(f"{base}/de/program?page={page}"), "lxml")
        except Exception:
            if page == 1:
                raise
            break  # sidan efter den sista ger 404
        items = soup.select("li.event-item")
        if not items:
            break
        for li in items:
            roof = li.select_one(".roofline")
            loc = clean(li.select_one(".location").get_text(" ")).replace("Ort", "", 1).strip() if li.select_one(".location") else ""
            if not roof or "staatskapelle" not in roof.get_text().lower() or not re.search(r"händel|ulrichskirche", loc, re.I):
                continue
            dm = re.search(r"(\d\d)\.(\d\d)\.(20\d\d),\s*(\d{1,2}):(\d\d)", li.get_text(" "))
            a = li.select_one("a.event-title[href]")
            if not dm or not a:
                continue
            sub = li.select_one(".event-subtitle")
            title = clean(a.get_text(" "))
            if sub and re.match(r"^\d+\.\s", title):
                title = f"{title}: {clean(sub.get_text(' '))}"
            out.append(_de_perf(house, title, f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}", f"{int(dm.group(4)):02d}:{dm.group(5)}",
                                "Barn & familj" if re.search(r"famil|kinder", title, re.I) else "",
                                "Händel-Halle" if "händel" in loc.lower() else loc, urljoin(base, a["href"]),
                                sub.get_text(" ") if sub else "", "utsalt" if "sold-out" in li.get("class", []) else ""))
        _time.sleep(_DELAY)
    return out


def fetch_bamberg(house: dict, cfg: dict) -> list[Performance]:
    """Bamberger Symphoniker: konsertkalenderns öppna filteradress ger JSON per månad; bara Konzerthalle Bamberg."""
    u = ("https://www.bamberger-symphoniker.de/programm-tickets/konzertuebersicht.html?type=42534537567"
         "&tx_pxconcert_konzertkalender%5Baction%5D=getConcertsByFilter&tx_pxconcert_konzertkalender%5Bcontroller%5D=ConcertCalendar")
    t = today_in(house["tz"])
    tz = ZoneInfo(house["tz"])
    out = []
    for i in range(12):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        for c in get_json(f"{u}&tx_pxconcert_konzertkalender%5Bmonth%5D={m}&tx_pxconcert_konzertkalender%5Byear%5D={y}") or []:
            place = c.get("place") or ""
            if "konzerthalle" not in place.lower() or not place.lower().startswith("bamberg"):
                continue
            dt = datetime.fromtimestamp(c["date"], tz)
            werk = " · ".join(clean(str(w.get("komponist") or w.get("name") or w)) if isinstance(w, dict) else clean(str(w))
                              for w in (c.get("werk") or []))[:200]
            link = c.get("detailLink") or ""
            out.append(_de_perf(house, c.get("title", ""), dt.date().isoformat(), "" if c.get("hidetime") else dt.strftime("%H:%M"),
                                "Barn & familj" if re.search(r"kinder|famil|ohrwürmer|sitzkissen|wichtel|fasching",
                                                             c.get("title", ""), re.I) else "",
                                place.split(",")[-1],
                                link if link.startswith("http") else "https://www.bamberger-symphoniker.de/" + link.lstrip("/"),
                                f"{c.get('category') or ''} {werk}", "utsalt" if c.get("soldout") else ""))
        _time.sleep(_DELAY)
    return out


# ---------------------------------------------------------------- Grekland, Ungern, Irland

def fetch_megaron(house: dict, cfg: dict) -> list[Performance]:
    """Megaron (Athens Concert Hall): listsidan /en/events-2/list/ med alla evenemang; bara kategorin Music.
    Datum "4.12.2026, 20:30" eller korta intervall "10-11.12.2026" (utan klockslag; varje dag blir en rad)."""
    soup = BeautifulSoup(get_text("https://www.megaron.gr/en/events-2/list/"), "lxml")
    out = []
    for t in soup.select(".tease--event"):
        cats = [clean(x.get_text()) for x in t.select(".category-title")]
        a = t.select_one(".tease-upper a[href]")
        h = t.select_one(".tease-upper h2")
        d = t.select_one(".tease-upper h3")
        if not (a and h and d) or "Music" not in cats:
            continue
        dt = clean(d.get_text())
        status = "utsalt" if "SOLD OUT" in t.get_text() else ""
        m = re.match(r"(\d{1,2})\.(\d{1,2})\.(20\d\d),\s*(\d{1,2}):(\d\d)", dt)
        days = []
        if m:
            days = [(f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}", f"{int(m.group(4)):02d}:{m.group(5)}")]
        else:
            r = re.match(r"(\d{1,2})-(\d{1,2})\.(\d{1,2})\.(20\d\d)$", dt)
            if r and 0 <= int(r.group(2)) - int(r.group(1)) <= 3:  # längre intervall är uppsättningar eller utställningar
                days = [(f"{r.group(4)}-{int(r.group(3)):02d}-{d_:02d}", "") for d_ in range(int(r.group(1)), int(r.group(2)) + 1)]
        sub = clean(h.find_next_sibling(string=True) or "") if False else ""
        for day, tm in days:
            out.append(_de_perf(house, h.get_text(" "), day, tm, "", "", a["href"], " ".join(cats), status))
    return out


_GR_MON = {"ιανουαρίου": 1, "φεβρουαρίου": 2, "μαρτίου": 3, "απριλίου": 4, "μαΐου": 5, "μαίου": 5, "ιουνίου": 6,
           "ιουλίου": 7, "αυγούστου": 8, "σεπτεμβρίου": 9, "οκτωβρίου": 10, "νοεμβρίου": 11, "δεκεμβρίου": 12}
_TCH_CAT = {"μουσική δωματίου": "Kammarmusik", "jazz": "Jazz", "χορωδιακή μουσική": "Kör & vokal",
            "συμφωνική μουσική": "Orkester", "ρεσιτάλ": "Recital", "όπερα": "Opera", "κλασική μουσική": "",
            "μπαρόκ": "", "σύγχρονη μουσική": ""}


def fetch_tch(house: dict, cfg: dict) -> list[Performance]:
    """Megaro Mousikis Thessalonikis: programlistan (page=2, &tcheventspagenum=N) med typ, datum
    ("Παρασκευή, 04 Δεκεμβρίου 2026"), titel och arrangör. Klockslag står inte i listan. Utan typ avgör titeln."""
    base = "https://www.tch.gr/default.aspx?lang=el-GR&page=2"
    out, seen = [], set()
    for n in range(1, 15):
        soup = BeautifulSoup(get_text(base + (f"&tcheventspagenum={n}" if n > 1 else "")), "lxml")
        items = soup.select(".list-item")
        new = 0
        for it in items:
            a = it.select_one(".home-ev-slider-title a[href]")
            d = it.select_one(".home-ev-slider-date")
            if not a or not d or a["href"] in seen:
                continue
            seen.add(a["href"]); new += 1
            typ = clean(" ".join(x.get_text(" ") for x in it.select(".home-ev-slider-type"))).lower()
            if typ and typ not in _TCH_CAT and not any(k in typ for k in _TCH_CAT):
                continue  # utställning, dans, balett, grekisk visa, externa produktioner m.m.
            m = re.search(r"(\d{1,2})\s+(\S+)\s+(20\d\d)", d.get_text(" "))
            mo = _GR_MON.get(m.group(2).lower()) if m else None
            if not mo:
                continue
            title = clean(a.get_text(" "))
            status = "installt" if re.search(r"ακυρώνεται|αναβάλλεται", title, re.I) else ""
            title = re.sub(r"\s*-\s*(ακυρώνεται|αναβάλλεται)\s*$", "", title, flags=re.I)
            org = clean(it.select_one(".event-organizer-name").get_text(" ")) if it.select_one(".event-organizer-name") else ""
            out.append(_de_perf(house, title, f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}", "",
                                next((g for k, g in _TCH_CAT.items() if k in typ), ""), "",
                                urljoin("https://www.tch.gr/", a["href"]), f"{typ} {org}", status))
        if not new:
            break
        _time.sleep(_DELAY)
    return out


def fetch_opera_budapest(house: dict, cfg: dict) -> list[Performance]:
    """Magyar Állami Operaház: listan /en/programme/concerts/ ger konsertproduktionerna (orkesterkonserter,
    gala och operor i konsertform); varje produktionssida länkar sina föreställningar som
    .../<sal>-ÅÅÅÅ-MM-DD-TTMM/."""
    base = "https://www.opera.hu"
    soup = BeautifulSoup(get_text(base + "/en/programme/concerts/"), "lxml")
    prods = list(dict.fromkeys(a["href"] for a in soup.select("a.post-title-link[href]")))
    out = []
    for href in prods:
        try:
            s = BeautifulSoup(get_text(urljoin(base, href)), "lxml")
        except Exception:
            continue
        h1 = s.select_one("h1")
        title = clean(" ".join(str(x) for x in h1.descendants if isinstance(x, str))) if h1 else ""
        for a in s.select(f"a[href^='{href}']"):
            m = re.search(r"/([a-z0-9-]+?)-(20\d\d)-(\d\d)-(\d\d)-(\d\d)(\d\d)/?$", a["href"])
            if not m or not title:
                continue
            venue = m.group(1).replace("-", " ").title().replace("Hungarian State Opera", "Opera House")
            out.append(_de_perf(house, title, f"{m.group(2)}-{m.group(3)}-{m.group(4)}", f"{m.group(5)}:{m.group(6)}", "",
                                venue, urljoin(base, href), ""))
        _time.sleep(_DELAY)
    # samma föreställning kan länkas flera gånger på sidan
    uniq = {(p.title, p.date, p.time): p for p in out}
    return list(uniq.values())


def fetch_kodaly(house: dict, cfg: dict) -> list[Performance]:
    """Kodály Központ (Pécs): programsidans egen sökning (POST /programs_url, 10 per sida) med etiketter;
    bara Komolyzene (klassiskt) och Jazz."""
    out = []
    hdr = {"X-Requested-With": "XMLHttpRequest", "Referer": "https://www.kodalykozpont.hu/programok"}
    for page in range(1, 40):
        r = _session.post("https://www.kodalykozpont.hu/programs_url", headers=hdr, timeout=30,
                          data={"lang": "hu", "content_id": "445", "name": "", "tags": "", "program_page": page,
                                "programs_limit": 10})
        r.raise_for_status()
        d = r.json()
        rows = d.get("response") or []
        if not rows:
            break
        for x in rows:
            tags = [t.get("url", "") for t in x.get("tags") or []]
            if not ({"komolyzene", "jazz"} & set(tags)):
                continue
            m = re.match(r"(20\d\d)\.(\d\d)\.(\d\d)", x.get("date") or "")
            if not m:
                continue
            tm = re.match(r"(\d{1,2}):(\d\d)", x.get("time") or "")
            loc = clean(x.get("location") or "")
            out.append(_de_perf(house, x.get("name", ""), f"{m.group(1)}-{m.group(2)}-{m.group(3)}",
                                f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                                "Jazz" if "jazz" in tags and "komolyzene" not in tags else
                                "Barn & familj" if "gyerek" in tags else "",
                                re.sub(r"^Kodály Központ\s*-\s*", "", loc), x.get("url", "").replace("http://", "https://"),
                                f"{x.get('subtitle') or ''} {' '.join(t.get('name', '') for t in x.get('tags') or [])}"))
        if not (d.get("program_pagination") or {}).get("has_more_programs"):
            break
        _time.sleep(_DELAY)
    return out


def fetch_mso(house: dict, cfg: dict) -> list[Performance]:
    """Miskolci Szimfonikus Zenekar: konsertkalendern länkar konsertsidor (…-ÅÅÅÅ-MM-DD); "Időpont" och
    "Helyszín" står på sidan. Bara konserter i Művészetek Háza."""
    soup = BeautifulSoup(get_text("https://mso.hu/koncertnaptar"), "lxml")
    links = list(dict.fromkeys(a["href"] for a in soup.select("a[href*='/esemenyek/']")))
    out = []
    for href in links:
        try:
            s = BeautifulSoup(get_text(href), "lxml")
        except Exception:
            continue
        for t in s(["script", "style", "nav", "header", "footer"]):
            t.decompose()
        txt = clean(s.get_text(" "))
        m = re.search(r"Időpont:\s*(20\d\d)\.\s*(\S+?)\s+(\d{1,2})\.,?\s*\S*\s*(\d{1,2}):(\d\d)", txt)
        v = re.search(r"Helyszín:\s*(.+?)\s+(?:JEGY|Previous|$)", txt)
        venue = v.group(1) if v else ""
        mo = _HU_MON.get(m.group(2).lower()) if m else None
        if not mo or not re.search(cfg.get("venue_only", "."), venue, re.I):
            continue
        h = s.select_one("h1") or s.select_one("h2")
        out.append(_de_perf(house, h.get_text(" ") if h else "", f"{m.group(1)}-{mo:02d}-{int(m.group(3)):02d}",
                            f"{int(m.group(4)):02d}:{m.group(5)}",
                            "Barn & familj" if re.search(r"baba|gyerek|ifjúsági|család", href + txt[:300], re.I) else "",
                            re.sub(r"^Művészetek Háza\s*[-–,]?\s*", "", venue) or "Művészetek Háza", href, ""))
        _time.sleep(_DELAY)
    return out


_HU_MON = {"január": 1, "február": 2, "március": 3, "április": 4, "május": 5, "június": 6, "július": 7,
           "augusztus": 8, "szeptember": 9, "október": 10, "november": 11, "december": 12}


def fetch_nch(house: dict, cfg: dict) -> list[Performance]:
    """National Concert Hall Dublin: månadskalendern /calendar?date=ÅÅÅÅ-MM-01 med titel och klockslag per dag.
    Kategorier saknas; pop, film och show sorteras bort i houses.py (strict + skip)."""
    t = today_in(house["tz"])
    out = []
    for i in range(12):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        soup = BeautifulSoup(get_text(f"https://www.nch.ie/calendar?date={y}-{m:02d}-01"), "lxml")
        n = 0
        for day in soup.select("div.day"):
            dn = day.select_one(".day-number")
            num = re.search(r"(\d{1,2})\s*$", dn.get_text(" ").strip()) if dn else None
            if not num:
                continue
            for li in day.select(".event-list li"):
                a = li.select_one("a.title[href]")
                tm = re.search(r"(\d{1,2}):(\d\d)\s*([AP]M)", li.get_text(" "), re.I)
                if not a:
                    continue
                hh = int(tm.group(1)) % 12 + (12 if tm and tm.group(3).upper() == "PM" else 0) if tm else 0
                n += 1
                out.append(_de_perf(house, a.get_text(" "), f"{y}-{m:02d}-{int(num.group(1)):02d}",
                                    f"{hh:02d}:{tm.group(2)}" if tm else "", "", "",
                                    urljoin("https://www.nch.ie/", a["href"]), ""))
        if not n and i > 2:
            break
        _time.sleep(_DELAY)
    return out


# ---------------------------------------------------------------- Monaco och Andorra

_FR_MON3 = {"jan": 1, "janv": 1, "fév": 2, "févr": 2, "fev": 2, "mar": 3, "mars": 3, "avr": 4, "mai": 5, "juin": 6,
            "juil": 7, "aoû": 8, "aou": 8, "août": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "déc": 12, "dec": 12}


def fetch_opmc(house: dict, cfg: dict) -> list[Performance]:
    """Orchestre Philharmonique de Monte-Carlo: säsongssidan /saison-26-27/ (och nästa säsong när den finns) med
    kort: datum ("5 Déc" + år), titel, serie, medverkande, tonsättare, tid ("19h30") och sal. Turnéer tas inte med."""
    t = today_in(house["tz"])
    out = []
    for season in (f"{t.year % 100 - 1:02d}-{t.year % 100:02d}", f"{t.year % 100:02d}-{t.year % 100 + 1:02d}"):
        try:
            soup = BeautifulSoup(get_text(f"https://opmc.mc/saison-{season}/"), "lxml")
        except Exception:
            continue
        for w in soup.select(".wrap_content"):
            card = w.parent
            mon = card.select_one(".time .month"); yr = card.select_one(".time .date")
            a = w.select_one("h2.title a[href]")
            if not (mon and yr and a):
                continue
            m = re.match(r"(\d{1,2})\s+(\S+)", clean(mon.get_text()))
            mo = _FR_MON3.get(m.group(2).lower().rstrip(".")) if m else None
            if not mo:
                continue
            venue = clean(w.select(".venue")[-1].get_text(" ")) if w.select(".venue") else ""
            if "monaco" not in venue.lower() and "monte-carlo" not in venue.lower():
                continue
            hm = re.search(r"(\d{1,2})h(\d\d)?", w.select_one(".event-hour").get_text() if w.select_one(".event-hour") else "")
            exc = w.select_one(".except")
            lines = [clean(x) for x in exc.stripped_strings] if exc else []
            title = clean(a.get_text(" "))
            if title.lower() == "musique de chambre" and lines and lines[-1].isupper():
                title = f"{title}: {lines[-1].title()}"  # tonsättarna, t.ex. "Locke, Schubert"
            out.append(_de_perf(house, title, f"{clean(yr.get_text())}-{mo:02d}-{int(m.group(1)):02d}",
                                f"{int(hm.group(1)):02d}:{hm.group(2) or '00'}" if hm else "",
                                "Barn & familj" if "JEUNE PUBLIC" in lines else
                                "Kammarmusik" if "MUSIQUE DE CHAMBRE" in lines or "HAPPY HOUR MUSICAL" in lines else
                                "Recital" if any(x.startswith("RÉCITAL") for x in lines) else
                                "Orkester" if "CONCERT SYMPHONIQUE" in lines else "",
                                re.sub(r",\s*Monaco$", "", venue), a["href"], " · ".join(lines)))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


_CA_MON = {"gener": 1, "febrer": 2, "març": 3, "abril": 4, "maig": 5, "juny": 6, "juliol": 7, "agost": 8,
           "setembre": 9, "octubre": 10, "novembre": 11, "desembre": 12}


def fetch_onca(house: dict, cfg: dict) -> list[Performance]:
    """Orquestra Nacional Clàssica d'Andorra: agendan länkar konsertsidorna, där sal och "27 de febrer 2027 - 20:00"
    står. Auditori Nacionals egen sajt svarar inte; bara konserter i Auditori Nacional d'Andorra tas med."""
    base = "https://www.onca.ad"
    soup = BeautifulSoup(get_text(base + "/agenda"), "lxml")
    links = list(dict.fromkeys(a["href"] for a in soup.select("a[href*='/temporada-onca/']")))
    out = []
    for href in links:
        s = BeautifulSoup(get_text(urljoin(base, href)), "lxml")
        for x in s(["script", "style", "nav", "header", "footer"]):
            x.decompose()
        txt = clean(s.get_text(" "))
        m = re.search(r"(Auditori Nacional d.Andorra)\s+(\d{1,2})\s+d(?:e\s+|’|')\s*(\w+)\s+(20\d\d)\s*-\s*(\d{1,2}):(\d\d)", txt)
        mo = _CA_MON.get(m.group(3).lower()) if m else None
        if not mo:
            continue
        tt = clean(s.title.get_text()) if s.title else ""
        title = re.sub(r"^Concert\s+|\s*\|.*$", "", tt) or href.rsplit("/", 1)[-1]
        intro = txt[txt.find("Temporada"):m.start()] if "Temporada" in txt else ""
        out.append(_de_perf(house, title, f"{m.group(4)}-{mo:02d}-{int(m.group(2)):02d}",
                            f"{int(m.group(5)):02d}:{m.group(6)}", "Orkester", "", urljoin(base, href), intro))
        _time.sleep(_DELAY)
    return out


# ---------------------------------------------------------------- Frankrike: Bordeaux, Marseille, Nice

def fetch_bordeaux(house: dict, cfg: dict) -> list[Performance]:
    """Opéra National de Bordeaux, Auditorium: kalendern /calendar?field_date_show_date_value=ÅÅÅÅ-MM har kort
    div.card-event[data-date="17/11"] med titel (h4), tid (.date-heure), sal (.info-icon) och typ sist i kortet.
    Bara kort i Auditoriet (salle Dutilleux/Sauguet) tas med; Grand-Théâtre och turnéer hör till operaappen."""
    base = "https://www.opera-bordeaux.com"
    t = today_in(house["tz"])
    out = []
    for i in range(10):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        try:
            soup = BeautifulSoup(get_text(f"{base}/calendar?field_date_show_date_value={y}-{m:02d}"), "lxml")
        except Exception:
            break
        days = soup.select(".swiper-page-calendrier:not(.swiper-cartes) > .swiper-wrapper > .swiper-slide")
        slides = soup.select(".swiper-cartes > .swiper-wrapper > .swiper-slide")
        for day, sl in zip(days, slides):
            dm = re.search(r"(\d\d)/(\d\d)", day.get_text(" "))
            if not dm:
                continue
            mo = int(dm.group(2))
            yy = y + (1 if m - mo > 6 else -1 if mo - m > 6 else 0)
            for ev in sl.select(".card--calendrier-spectacle"):
                h4 = ev.select_one("h4")
                venue = clean(ev.select_one(".info-icon").get_text(" ")) if ev.select_one(".info-icon") else ""
                if not h4 or not venue.lower().startswith("auditorium"):
                    continue
                tag = clean(" ".join(x.get_text(" ") for x in ev.select(".categories")))
                if re.search(r"visite|atelier|rencontre|conférence|pratiquer", tag + " " + h4.get_text(), re.I):
                    continue
                tm = re.search(r"(\d{1,2})[:h.](\d\d)", ev.select_one(".date-heure").get_text() if ev.select_one(".date-heure") else "")
                a = ev.select_one('a[href*="billetterie"]') or ev.select_one("a.stretched-link[href]")
                low = tag.lower()
                genre = ("Barn & familj" if "famille" in low else "" if "jazz" in low else
                         "Kammarmusik" if "chambre" in low else "Recital" if "piano" in low or "voix" in low else
                         "Orkester" if "orchestre" in low else "")
                out.append(_de_perf(house, h4.get_text(" "), f"{yy}-{mo:02d}-{int(dm.group(1)):02d}",
                                    f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", genre,
                                    re.sub(r"^Auditorium\s*-\s*", "", venue) if "salle" in venue.lower() else "",
                                    urljoin(base, a["href"]) if a else base + "/calendar", tag))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


_FR_ACRO = {"onpl", "onct", "onl", "onba"}
_FR_SMALL = {"et", "de", "du", "des", "la", "le", "les", "à", "au", "aux", "en", "joue", "pour", "sur", "par", "avec", "un", "une"}


def _fr_case(t: str) -> str:
    """Versalrubriker ("JEAN-BAPTISTE FONLUPT JOUE SCHUMANN") -> "Jean-Baptiste Fonlupt joue Schumann"."""
    def cap(w):
        if w in _FR_ACRO:
            return w.upper()
        if "/" in w:
            return "/".join(cap(x) for x in w.split("/"))
        return "-".join(re.sub(r"^([dl]['’])?(.)", lambda m: (m.group(1) or "") + m.group(2).upper(), x) for x in w.split("-"))
    words = t.lower().split()
    return " ".join(w if i and w in _FR_SMALL else cap(w) for i, w in enumerate(words))


_MRS_CAT = re.compile(r"concert|récital|piano à l'opéra|art vocal", re.I)


def fetch_marseille(house: dict, cfg: dict) -> list[Performance]:
    """Opéra de Marseille och Auditorium du Pharo (Orchestre Philharmonique de Marseille): programmet
    /programmation?page=N har produktioner med kategori, titel, sal och föreställningar som <time datetime=…Z>.
    Bara konserter tas med (symfoni, kammarmusik, recital, piano, sång); opera, operett, dans och teater hör till
    operaappen."""
    base = "https://opera-odeon.marseille.fr"
    tz = ZoneInfo(house["tz"])
    out = []
    for page in range(8):
        html = get_text(base + "/programmation" + (f"?page={page}" if page else ""))
        soup = BeautifulSoup(html, "lxml")
        items = soup.select(".views-view-responsive-grid__item")
        for it in items:
            g = lambda c: clean(it.select_one(c).get_text(" ")) if it.select_one(c) else ""
            cat, lieu, auteur = g(".views-field-field-categorie-principale"), g(".views-field-field-lieu2"), g(".views-field-field-auteur")
            t = it.select_one(".views-field-title a") or it.select_one(".views-field-title")
            if not t or not _MRS_CAT.search(cat) or "odéon" in lieu.lower():
                continue
            title = clean(t.get_text(" "))
            title = _fr_case(title) if title.isupper() else title
            if re.fullmatch(r"(?i)concert de l.orchestre philharmonique de marseille", title) and auteur:
                title = f"Orchestre Philharmonique de Marseille: {_fr_case(auteur) if auteur.isupper() else auteur}"
            low = cat.lower()
            genre = ("Kammarmusik" if "chambre" in low else "Recital" if "récital" in low or "piano" in low or "vocal" in low
                     else "Orkester" if "symphonique" in low else "")
            href = t.get("href") if t.name == "a" else ""
            for tm in it.select("time[datetime]"):
                try:
                    dt = datetime.fromisoformat(tm["datetime"].replace("Z", "+00:00")).astimezone(tz)
                except ValueError:
                    continue
                out.append(_de_perf(house, title, dt.date().isoformat(), dt.strftime("%H:%M"), genre,
                                    re.sub(r"\s+de Marseille$", "", lieu),
                                    urljoin(base, href) if href else base + "/programmation", " · ".join(x for x in (cat, auteur) if x)))
        if not items or f"page={page + 1}" not in html:
            break
        _time.sleep(_DELAY)
    return out


def fetch_nice(house: dict, cfg: dict) -> list[Performance]:
    """Opéra Nice Côte d'Azur (Orchestre Philharmonique de Nice): /agenda/type-evenement/concert/ (och /page/N/)
    listar varje konserttillfälle som article.event--block med titel, plats och schema.org startDate/startTime."""
    base = "https://www.opera-nice.org/agenda/type-evenement/concert/"
    out = []
    for page in range(1, 8):
        try:
            soup = BeautifulSoup(get_text(base + (f"page/{page}/" if page > 1 else "")), "lxml")
        except Exception:
            break
        arts = soup.select("article.event--block")
        for a in arts:
            h = a.select_one("h2 a[href]") or a.select_one("h2")
            d = a.select_one('meta[itemprop="startDate"]')
            if not h or not d:
                continue
            st = a.select_one('meta[itemprop="startTime"]')
            place = a.select_one('[itemprop="location"] [itemprop="name"]')
            title = re.sub(r"\s+\d{4}(?:-\d{4})?$", "", clean(h.get_text(" ")))
            desc = clean(a.select_one(".wrapper-info p").get_text(" ")) if a.select_one(".wrapper-info p") else ""
            cls = " ".join(a.get("class", []))
            genre = ("Barn & familj" if re.search(r"famille|doudou|jeune public|enfant", title + " " + desc, re.I) else
                     "Kammarmusik" if re.search(r"chambre", title, re.I) else "")
            out.append(_de_perf(house, title, d["content"][:10], (st["content"][:5] if st else ""), genre,
                                clean(place.get_text()) if place else "", h.get("href", base), desc))
        if not arts or not soup.select_one(f'a[href*="/page/{page + 1}/"]'):
            break
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


# ---------------------------------------------------------------- Frankrike: Montpellier, ONPL, Dijon, La Seine Musicale,
# Salle Gaveau, Salle Cortot

_FR_WD = {d: i for i, d in enumerate(["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"])}


def _fr_mon(w: str):
    w = w.lower().rstrip(".")
    return _FR_MON.get(w) or _FR_MON3.get(w) or _FR_MON3.get(w[:4]) or _FR_MON3.get(w[:3])


def _fr_next(day: int, mon: int, today, wd: str = ""):
    """Datum utan årtal: nästa förekomst inom ett år (från en månad bakåt); stämmer veckodagen inte blir det None."""
    from datetime import date as _d
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            d = _d(y, mon, day)
        except ValueError:
            continue
        if -31 <= (d - today).days <= 366 and (not wd or _FR_WD.get(wd.lower()) == d.weekday()):
            return d
    return None


def _fr_hm(text: str) -> str:
    m = re.search(r"(\d{1,2})\s*[h:]\s*(\d\d)?", text or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}" if m else ""


_MTP_KEEP = re.compile(r"symphonique|chambre|baroque|en famille|concert lyrique|gala|concert lecture", re.I)


def fetch_montpellier(house: dict, cfg: dict) -> list[Performance]:
    """Opéra Orchestre national Montpellier Occitanie: säsongssidan /saison-26-27/saison-2026-2027/ har kort
    a.bloc-spectacle (genre, titel, undertitel, sal). Konserter i Le Corum (Opéra Berlioz, Salle Pasteur) och Opéra
    Comédie hämtas; konsertsidan har "Prochaines dates" med dag och klockslag. Opera, dans och turnéer tas inte med
    (opera i Le Corum, t.ex. Carmina Burana, räknas som konsert)."""
    t = today_in(house["tz"])
    base = "https://www.opera-orchestre-montpellier.fr"
    out, seen = [], set()
    for season in (f"saison-{t.year % 100 - 1:02d}-{t.year % 100:02d}/saison-{t.year - 1}-{t.year}",
                   f"saison-{t.year % 100:02d}-{t.year % 100 + 1:02d}/saison-{t.year}-{t.year + 1}"):
        try:
            soup = BeautifulSoup(get_text(f"{base}/{season}/"), "lxml")
        except Exception:
            continue
        for a in soup.select("a.bloc-spectacle[href]"):
            g = a.select_one(".bloc-spectacle-infos p")
            genre_txt = clean(g.get_text()) if g else ""
            lieu = clean(a.select_one(".bloc-spectacle-infos-lieu").get_text(" ")) if a.select_one(".bloc-spectacle-infos-lieu") else ""
            corum = "corum" in lieu.lower()
            if not (corum or "opéra comédie" in lieu.lower()) or a["href"] in seen:
                continue
            if not (_MTP_KEEP.search(genre_txt) or (corum and re.search(r"opéra", genre_txt, re.I))):
                continue
            seen.add(a["href"])
            h2, h3 = a.select_one("h2"), a.select_one("h3")
            title = clean(h2.get_text(" ")) if h2 else ""
            sub = clean(h3.get_text(" ")) if h3 else ""
            try:
                d = BeautifulSoup(get_text(a["href"]), "lxml")
            except Exception:
                continue
            low = genre_txt.lower()
            genre = ("Barn & familj" if "famille" in low else "Kammarmusik" if "chambre" in low or "baroque" in low else
                     "Recital" if "lyrique" in low else "Orkester" if "symphonique" in low else "")
            for blk in d.select(".section-spectacle-dates-future .section-spectacle-dates-date"):
                ps = [clean(x.get_text(" ")) for x in blk.select("p")]
                m = re.match(r"(\w+)\s+(\d{1,2})\s+(\S+)", ps[0] if ps else "")
                mo = _fr_mon(m.group(3)) if m else None
                dd = _fr_next(int(m.group(2)), mo, t, m.group(1)) if mo else None
                if not dd:
                    continue
                out.append(_de_perf(house, title, dd.isoformat(), _fr_hm(" ".join(ps[1:])), genre,
                                    lieu.replace(" | ", ", "), a["href"], " · ".join(x for x in (genre_txt, sub) if x)))
            _time.sleep(_DELAY)
    return out


def fetch_onpl(house: dict, cfg: dict) -> list[Performance]:
    """Orchestre National des Pays de la Loire: /agenda/ (och /agenda/page/N/) listar produktionerna med städer;
    konsertsidan har en .session per föreställning med datum ("vendredi 4 décembre"), stad, sal och tid.
    cfg["onpl_city"] väljer Nantes eller Angers; regionturnéer ("-en-region") tas inte med."""
    city = cfg["onpl_city"].lower()
    t = today_in(house["tz"])
    out, seen = [], set()
    for page in range(1, 8):
        try:
            soup = BeautifulSoup(get_text("https://onpl.fr/agenda/" + (f"page/{page}/" if page > 1 else "")), "lxml")
        except Exception:
            break
        items = soup.select("li.post_list_one")
        for li in items:
            a = li.select_one("h2 a[href]")
            villes = " ".join(x.get_text(" ") for x in li.select(".metas-ville li")).lower()
            if not a or city not in villes or "-en-region" in a["href"] or a["href"] in seen:
                continue
            seen.add(a["href"])
            cat = clean(li.select_one(".metas-cat_event").get_text(" ")) if li.select_one(".metas-cat_event") else ""
            if re.search(r"opéra|lyrique", cat, re.I):  # operaföreställningar med ONPL i diket hör till operaappen
                continue
            sub = clean(li.select_one(".sous_titre").get_text(" ")) if li.select_one(".sous_titre") else ""
            title = clean(a.get_text(" "))
            title = _fr_case(title) if title.isupper() else title
            try:
                d = BeautifulSoup(get_text(a["href"]), "lxml")
            except Exception:
                continue
            low = cat.lower()
            genre = ("Barn & familj" if "famille" in low or "jeune" in low else "Kammarmusik" if "pause" in low or "chambre" in low
                     else "Orkester" if "symphonique" in low else "")
            for se in d.select(".session"):
                g = lambda c: clean(se.select_one(c).get_text(" ")) if se.select_one(c) else ""
                if city not in g(".session-ville").lower():
                    continue
                m = re.match(r"(\w+)\s+(\d{1,2})\s+(\S+)", g(".session-date"))
                mo = _fr_mon(m.group(3)) if m else None
                dd = _fr_next(int(m.group(2)), mo, t, m.group(1)) if mo else None
                if not dd:
                    continue
                lieu = g(".session-lieu")
                out.append(_de_perf(house, title, dd.isoformat(), _fr_hm(g(".session-horaires")), genre,
                                    _fr_case(lieu) if lieu.isupper() else lieu, a["href"],
                                    " · ".join(x for x in (cat, sub) if x)))
            _time.sleep(_DELAY)
        if not items or not soup.select_one(f'a[href*="/agenda/page/{page + 1}/"]'):
            break
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_dijon(house: dict, cfg: dict) -> list[Performance]:
    """Opéra de Dijon, Auditorium: kalendern /fr/au-programme/calendrier/saison-YY-YY/?&page=N har kort
    .bloc_spectacle med rubrik (musique, opéra, danse ...) och sal. Musikkort i Auditoriet hämtas; konsertsidans
    .bloc_dates har dag, månad, tid och sal för varje föreställning."""
    t = today_in(house["tz"])
    base = "https://opera-dijon.fr"
    yy = t.year % 100 if t.month >= 7 else t.year % 100 - 1
    out, seen = [], set()
    for page in range(1, 10):
        url = f"{base}/fr/au-programme/calendrier/saison-{yy:02d}-{yy + 1:02d}/" + (f"?&page={page}" if page > 1 else "")
        try:
            soup = BeautifulSoup(get_text(url), "lxml")
        except Exception:
            break
        cards = soup.select(".bloc_spectacle")
        new = 0
        for b in cards:
            a = b.select_one("h2 a[href]")
            rub = clean(b.select_one(".text_goutte").get_text()) if b.select_one(".text_goutte") else ""
            if not a or a["href"] in seen:
                continue
            seen.add(a["href"]); new += 1
            if rub.lower() != "musique":
                continue
            sub = b.select_one(".H2")
            href = urljoin(base, a["href"])
            try:
                d = BeautifulSoup(get_text(href), "lxml")
            except Exception:
                continue
            for bd in d.select(".bloc_dates"):
                lieu = clean(bd.select_one(".lieu_texte").get_text(" ")) if bd.select_one(".lieu_texte") else ""
                day, mon = bd.select_one(".date_nombre"), bd.select_one(".mois")
                if "auditorium" not in lieu.lower() or not (day and mon):
                    continue
                mo = _fr_mon(clean(mon.get_text()))
                dd = _fr_next(int(clean(day.get_text())), mo, t) if mo else None
                if not dd:
                    continue
                hr = bd.select_one(".horaires")
                out.append(_de_perf(house, a.get_text(" "), dd.isoformat(), _fr_hm(hr.get_text() if hr else ""), "", "",
                                    href, clean(sub.get_text(" ")) if sub else ""))
            _time.sleep(_DELAY)
        if not new:
            break
    return list({(p.title, p.date, p.time): p for p in out}.values())


_LSM_GENRES = {"130": "", "193": "", "132": "Jazz"}


def fetch_seine_musicale(house: dict, cfg: dict) -> list[Performance]:
    """La Seine Musicale (Boulogne-Billancourt): /programmation/?genre[0]=<id>&paged=N för musique classique (130),
    opéra et oratorio (193) och jazz/musiques du monde (132). Konsertsidans bokningsknappar har
    data-meeting-date="2026-12-12 18:00:00" och salen i biljettlänken (auditorium_patrick_devedjian, grande_seine)."""
    base = "https://www.laseinemusicale.com"
    links: dict[str, str] = {}
    for gid, g in _LSM_GENRES.items():
        for page in range(0, 8):
            try:
                soup = BeautifulSoup(get_text(f"{base}/programmation/?genre%5B0%5D={gid}&paged={page}"), "lxml")
            except Exception:
                break
            cards = soup.select("a.card--alt[href*='/spectacles-concerts/']")
            new = [c["href"] for c in cards if c["href"] not in links]
            for h in new:
                links[h] = g
            if not new:
                break
            _time.sleep(_DELAY)
    out = []
    for href, g in links.items():
        if re.search(r"diner|dîner|atelier|seinelab|conference|visite", href):
            continue
        try:
            html = get_text(href)
        except Exception:
            continue
        soup = BeautifulSoup(html, "lxml")
        h = soup.select_one("h1") or soup.select_one("title")
        og = soup.select_one('meta[property="og:title"]')
        title = re.split(r"\s+[-–|]\s+La Seine Musicale|\s+à La Seine Musicale", clean(og["content"]) if og else clean(h.get_text(" ")))[0]
        seen = set()
        for b in soup.select("a[data-meeting-date]"):
            m = re.match(r"(20\d\d-\d\d-\d\d) (\d\d:\d\d)", b["data-meeting-date"])
            if not m or m.groups() in seen:
                continue
            seen.add(m.groups())
            hall = re.search(r"/product/\d+/([a-z_]+)/", b.get("href", ""))
            hall = hall.group(1).replace("_", " ").title().replace("Patrick Devedjian", "Patrick Devedjian") if hall else ""
            out.append(_de_perf(house, title, m.group(1), m.group(2), g, hall, href))
        _time.sleep(_DELAY)
    return out


_GAV_CATS = {"spectacle-concert-symphonique": "Orkester", "spectacle-musique-baroque": "", "spectacle-musique-chambre": "Kammarmusik",
             "spectacle-piano": "Recital", "spectacle-instants-lyriques": "Recital", "spectacle-jazz-gaveau": "Jazz",
             "spectacle-concert-famille": "Barn & familj", "spectacle-moments-gaveau": ""}


def fetch_gaveau(house: dict, cfg: dict) -> list[Performance]:
    """Salle Gaveau (Paris): kategorisidorna /events-pro/<kategori>/ (och /page/N/) har kort .item med datum
    (.entry-date: dag, månad, år), titel (h3) och "20h30 • program" i utdraget. Clash- och Franck Ferrand-serierna
    (crossover, föredrag) tas inte med."""
    base = "https://sallegaveau.com/events-pro/"
    out = []
    for cat, genre in _GAV_CATS.items():
        for page in range(1, 6):
            try:
                soup = BeautifulSoup(get_text(base + cat + "/" + (f"page/{page}/" if page > 1 else "")), "lxml")
            except Exception:
                break
            items = soup.select(".elm-item-organizer .item")
            for it in items:
                ed = it.select_one(".entry-date")
                a = it.select_one(".item-title a[href]")
                if not ed or not a:
                    continue
                day = ed.select_one(".day"); mons = ed.select(".month")
                if not day or len(mons) < 2:
                    continue
                mo = _fr_mon(clean(mons[0].get_text()))
                if not mo:
                    continue
                exc = clean(it.select_one(".item-excerpt").get_text(" ")) if it.select_one(".item-excerpt") else ""
                tm = _fr_hm(exc.split("•")[0])
                note = clean(exc.split("•", 1)[1]) if "•" in exc else ""
                out.append(_de_perf(house, a.get_text(" "), f"{clean(mons[1].get_text())}-{mo:02d}-{int(clean(day.get_text())):02d}",
                                    tm, genre, "", a["href"], note))
            if not items or not soup.select_one(f'a[href*="/page/{page + 1}/"]'):
                break
            _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_cortot(house: dict, cfg: dict) -> list[Performance]:
    """Salle Cortot (Paris): arkivet /event/page/N/ (nyast publicerat först) har kort .event-card med titel,
    kategori och "jeudi 18 mars à 20h00" utan årtal. Året tas fram ur veckodagen (nästa år då den stämmer) och
    kontrolleras mot konsertsidans publiceringsdatum (article:published_time), eftersom arkivet också har
    konserter från tidigare år med samma veckodagar. Programlistan laddas annars via ett formulär med nyckel; det används
    inte. Masterclasses och skolkonserter tas inte med."""
    from datetime import date as _d
    t = today_in(house["tz"])
    out, old_pages = [], 0
    for page in range(1, 40):
        try:
            soup = BeautifulSoup(get_text("https://sallecortot.com/event/" + (f"page/{page}/" if page > 1 else "")), "lxml")
        except Exception:
            break
        cards = soup.select(".event-card")
        if not cards:
            break
        fresh = 0
        for c in cards:
            a = c.select_one(".title a[href]")
            dt = clean(c.select_one(".date").get_text(" ")) if c.select_one(".date") else ""
            cat = clean(c.select_one(".category").get_text(" ")) if c.select_one(".category") else ""
            m = re.match(r"(\w+)\s+(\d{1,2})\s+(\S+)\s+à\s+(\S+)", dt)
            if not a or not m:
                continue
            mo = _fr_mon(m.group(3))
            dd = _fr_next(int(m.group(2)), mo, t, m.group(1)) if mo else None
            if not dd or dd < t:
                continue
            try:
                html = get_text(a["href"])
            except Exception:
                continue
            pub = re.search(r'article:published_time"\s+content="(20\d\d-\d\d-\d\d)', html) or \
                re.search(r'"datePublished":"(20\d\d-\d\d-\d\d)', html)
            if pub and (dd - _d.fromisoformat(pub.group(1))).days > 500:
                continue
            fresh += 1
            title = clean(a.get_text(" "))
            if re.search(r"masterclass|scolaire|pass culture", title + " " + cat, re.I):
                continue
            status = "installt" if re.match(r"(?i)annulé|reporté", title) else ""
            title = re.sub(r"(?i)^(complet|annulé|reporté)\s*[–-]?\s*", "", title)
            title = re.sub(r"\s+–\s+", " – ", title)
            out.append(_de_perf(house, title, dd.isoformat(), _fr_hm(m.group(4)),
                                "Jazz" if "jazz" in (title + " " + cat).lower() else "", "", a["href"], cat, status))
            _time.sleep(_DELAY)
        old_pages = 0 if fresh else old_pages + 1
        if old_pages >= 4:
            break
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


# ---------------------------------------------------------------- Italien

_IT_MON = {m: i for i, m in enumerate(["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
                                         "settembre", "ottobre", "novembre", "dicembre"], 1)}
_IT_MON3 = {k[:3]: v for k, v in _IT_MON.items()}
_EN_MON = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], 1)}
_IT_DATE = re.compile(r"(\d{1,2})\s+(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|"
                      r"novembre|dicembre)\s+(20\d\d)", re.I)


def _it_mon(w: str):
    w = (w or "").lower().rstrip(".")
    return _IT_MON.get(w) or _IT_MON3.get(w[:3])


def _it_hm(text: str) -> str:
    m = re.search(r"(\d{1,2})[:.,h](\d\d)", text or "")
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def _soup(url: str) -> BeautifulSoup:
    return BeautifulSoup(get_text(url), "lxml")


def _card(a, pattern, maxup: int = 6):
    """Närmaste förfader till länken a vars text matchar pattern (men bara en gång)."""
    p = a
    for _ in range(maxup):
        p = p.parent
        if p is None:
            return None
        txt = clean(p.get_text(" "))
        hits = len(re.findall(pattern, txt, re.I))
        if hits == 1:
            return p
        if hits > 1:
            return None
    return None


_SC_HALLS = re.compile(r"^(sala santa cecilia|sala sinopoli|sala petrassi|spazio risonanze|studio \d|teatro studio|auditorium)$", re.I)


def fetch_santacecilia(house: dict, cfg: dict) -> list[Performance]:
    """Accademia Nazionale di Santa Cecilia: /concerti/calendario-concerti/?pg=30 visar hela säsongen; varje
    tillfälle har en "lägg till i kalendern"-länk (Outlook) med titel, start (startdt), sal (location) och
    konsertsidan (body). Bara salarna i Parco della Musica tas med (turnéer har "Stad, Sal")."""
    from urllib.parse import parse_qs, urlparse
    import html as _html
    h = get_text("https://santacecilia.it/concerti/calendario-concerti/?pg=30")
    out, seen = [], set()
    for u in re.findall(r'https://outlook\.live\.com/[^"]+', h):
        q = parse_qs(urlparse(_html.unescape(u)).query)
        try:
            st, loc, subj, body = q["startdt"][0], q["location"][0], _html.unescape(q["subject"][0]), q["body"][0]
        except (KeyError, IndexError):
            continue
        if not _SC_HALLS.match(clean(loc)) or re.search(r"tournée|conferenz|lezion|seminari|masterclass", subj, re.I):
            continue
        k = (subj, st[:16])
        if k in seen:
            continue
        seen.add(k)
        out.append(_de_perf(house, subj, st[:10], st[11:16], "", "" if loc.upper() == "AUDITORIUM" else clean(loc),
                            body.split("?")[0]))
    return out


def fetch_iuc(house: dict, cfg: dict) -> list[Performance]:
    """Istituzione Universitaria dei Concerti (Rom): /stagione-completa/ har kort med titel, "Dicembre 15, 2026
    20:30 - 22:30" och sal (Aula Magna della Sapienza m.fl.)."""
    soup = _soup("https://www.concertiiuc.it/stagione-completa/")
    pat = r"(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+(\d{1,2}),\s*(20\d\d)\s+(\d{1,2}:\d\d)"
    out, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"/eventi/[^/]+/?$")):
        href = urljoin("https://www.concertiiuc.it/", a["href"])
        if href in seen:
            continue
        c = _card(a, pat)
        if not c:
            continue
        seen.add(href)
        txt = clean(c.get_text(" "))
        m = re.search(pat, txt, re.I)
        if not m:
            continue
        title = clean(txt[:m.start()])
        venue = clean(re.sub(r"^\s*-\s*\d{1,2}:\d\d", "", txt[m.end():]).split(" IUC ")[0])[:60]
        if not title or re.search(r"flashmob|privat", title, re.I):
            continue
        title = re.sub(r"\b[A-ZÀ-ÝŁŠŽ][A-ZÀ-ÝŁŠŽ'’.]+\b", lambda w: w.group(0).capitalize() if len(w.group(0)) > 3 else
                       w.group(0) if re.fullmatch(r"[IVX]+", w.group(0)) or w.start() == 0 else w.group(0).lower(), title)
        out.append(_de_perf(house, title, f"{m.group(3)}-{_it_mon(m.group(1)):02d}-{int(m.group(2)):02d}", m.group(4), "",
                            re.sub(r"\s*LaSapienza.*$", "", venue), href))
    return out


def fetch_sinfonica_milano(house: dict, cfg: dict) -> list[Performance]:
    """Orchestra Sinfonica di Milano: kalendern laddas med skript, så konsertsidorna tas från startsidans länkar
    (/it/eventi/<säsong>/<konsert>). Konsertsidan: "STAGIONE SINFONICA HAENDEL Auditorium di Milano Fondazione Cariplo
    18 dicembre ore 20:00 20 dicembre ore 16:00". Bara konserter i Auditorium di Milano tas med."""
    base = "https://www.sinfonicadimilano.org"
    t = today_in(house["tz"])
    links = sorted({urljoin(base, a["href"]) for a in _soup(base + "/it/").find_all("a", href=re.compile(r"/it/eventi/20\d\d-\d\d/[a-z0-9-]+"))})
    out = []
    for href in links:
        try:
            d = _soup(href)
        except Exception:
            continue
        txt = clean(d.get_text(" "))
        mm = re.search(r"Auditorium di Milano(?: Fondazione Cariplo)?\s+\d{1,2}\s+[a-z]+\s+ore", txt)
        if not mm:
            continue
        i = mm.start()
        head = txt[max(0, i - 120):i]
        title = re.split(r"Cookie Policy", head)[-1]
        title = re.sub(r"^\s*(STAGIONE SINFONICA|STAGIONE BAROCCA|CRESCENDO IN MUSICA|FUORI ABBONAMENTO|SPECIALI|[A-Z ]{6,30}(?= [A-Z]))\s+", "", clean(title))
        title = _de_case(title) if title.isupper() else title
        seg = txt[i:i + 300].split("Durata")[0]
        for m in re.finditer(r"(\d{1,2})\s+([a-z]+)\s+ore\s+(\d{1,2}[:.]\d\d)", seg, re.I):
            mo = _it_mon(m.group(2))
            dd = _fr_next(int(m.group(1)), mo, t) if mo else None
            if dd:
                out.append(_de_perf(house, title, dd.isoformat(), _it_hm(m.group(3)), "", "", href))
        _time.sleep(_DELAY)
    return out


def fetch_lingotto(house: dict, cfg: dict) -> list[Performance]:
    """Lingotto Musica (Torino): startsidan länkar konsertsidorna /evento/<konsert>/; där står "GIORNO Mercoledì
    13 Gennaio 2027 Orario 20:30" och "Luogo Auditorium Giovanni Agnelli"."""
    base = "https://lingottomusica.it/"
    links = sorted({a["href"].rstrip("/") + "/" for a in _soup(base).find_all("a", href=re.compile(r"lingottomusica\.it/evento/"))})
    out = []
    for href in links:
        try:
            d = _soup(href)
        except Exception:
            continue
        txt = clean(d.get_text(" "))
        m = re.search(r"GIORNO\s+\w+\s+(\d{1,2})\s+(\w+)\s+(20\d\d)\s+Orario\s+(\d{1,2}[:.]\d\d)", txt)
        og = d.select_one('meta[property="og:title"]')
        h1 = d.select_one("h1")
        name = clean(h1.get_text(" ")) if h1 else re.split(r"\s+[-–|]\s+Lingotto", clean(og["content"]) if og else "")[0]
        if not m or not name or "agnelli" not in txt.lower():
            continue
        mo = _it_mon(m.group(2))
        if not mo:
            continue
        ser = re.search(r"Cerca\s+.+?\s+(I Concerti del Lingotto|I Pianisti del Lingotto|Lingotto Musica OFF|Educational)", txt)
        out.append(_de_perf(house, name, f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}", _it_hm(m.group(4)),
                            "Barn & familj" if ser and ser.group(1) == "Educational" else "", "", href,
                            ser.group(1) if ser else ""))
        _time.sleep(_DELAY)
    return out


def fetch_maggio(house: dict, cfg: dict) -> list[Performance]:
    """Teatro del Maggio Musicale Fiorentino: /calendario/ÅÅÅÅ/MM/concerti listar konserterna som a.block med
    "Concerti | 9 January | Saturday | 16:00 | Teatro del Maggio - Auditorium | titel | medverkande"."""
    t = today_in(house["tz"])
    out = []
    for i in range(10):
        y, m = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        try:
            soup = _soup(f"https://www.maggiofiorentino.com/calendario/{y}/{m:02d}/concerti")
        except Exception:
            continue
        for a in soup.select("a.block[href^='/events/']"):
            parts = [clean(x) for x in a.stripped_strings]
            if len(parts) < 6:
                continue
            dm = re.match(r"(\d{1,2})\s+(\w+)", parts[1])
            mo = _EN_MON.get(dm.group(2).lower()) if dm else None
            if not mo or "maggio" not in parts[4].lower():
                continue
            yy = y + (1 if m - mo > 6 else -1 if mo - m > 6 else 0)
            note = " ".join(parts[6:])
            if re.search(r"scuole", parts[4] + note, re.I):
                continue
            out.append(_de_perf(house, parts[5], f"{yy}-{mo:02d}-{int(dm.group(1)):02d}", _it_hm(parts[3]), "",
                                re.sub(r"^Teatro del Maggio\s*-\s*", "", parts[4]), urljoin("https://www.maggiofiorentino.com", a["href"]),
                                re.sub(r"\s+,", ",", note)))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_toscanini(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Arturo Toscanini (Parma): kalendern laddas med skript, men webbplatskartan /toscanini-sitemap.xml
    listar konsertsidorna /calendario/<konsert>. Där står "Data Venerdì 29 gennaio 2027 Orario 20:30 ... Luogo
    Auditorium Paganini". Bara konserter i Auditorium Paganini tas med."""
    t = today_in(house["tz"])
    sm = get_text("https://www.fondazionetoscanini.it/toscanini-sitemap.xml")
    out = []
    for href in sorted(set(re.findall(r"<loc>(https://www\.fondazionetoscanini\.it/calendario/[^<]+)</loc>", sm))):
        try:
            d = _soup(href)
        except Exception:
            continue
        txt = clean(d.get_text(" "))
        h1 = d.select_one("h1")
        for m in re.finditer(r"Data\s+\w+\s+" + _IT_DATE.pattern + r"\s+Orario\s+(\d{1,2}[:.]\d\d).{0,80}?Luogo\s+(.{3,40}?)\s+(?:Apri|Acquista|Abbonament)", txt, re.I):
            dd = f"{m.group(3)}-{_it_mon(m.group(2)):02d}-{int(m.group(1)):02d}"
            if dd < t.isoformat() or "paganini" not in m.group(5).lower():
                continue
            out.append(_de_perf(house, h1.get_text(" ") if h1 else href.rsplit("/", 1)[-1], dd, _it_hm(m.group(4)), "", "", href))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_haydn(house: dict, cfg: dict) -> list[Performance]:
    """Orchestra Haydn (Bolzano/Trento): /eventi/area/concerti/ (och /page/N/) har kort med titel, genre, datum
    (03.12.2026), tid (20.00) och ort; bara Bolzano (Auditorium Haydn) tas med."""
    out = []
    for page in range(1, 10):
        try:
            soup = _soup("https://www.haydn.it/eventi/area/concerti/" + (f"page/{page}/" if page > 1 else ""))
        except Exception:
            break
        items = soup.select(".listing-event .item")
        for it in items:
            a = it.select_one("h2 a[href]")
            g = lambda c: clean(it.select_one(c).get_text(" ")) if it.select_one(c) else ""
            m = re.match(r"(\d\d)\.(\d\d)\.(20\d\d)", g(".date"))
            if not a or not m or g(".city").lower() != "bolzano":
                continue
            gen = g(".event-genres-list").lower()
            genre = ("Barn & familj" if re.search(r"famiglie|anni|interattivo", gen) else "Kammarmusik" if "camera" in gen or "ensemble" in gen
                     else "Orkester" if "sinfonica" in gen else "")
            out.append(_de_perf(house, a.get_text(" "), f"{m.group(3)}-{m.group(2)}-{m.group(1)}", _it_hm(g(".hour")), genre,
                                "", a["href"], g(".event-genres-list")))
        if not items:
            break
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_oss(house: dict, cfg: dict) -> list[Performance]:
    """Orchestra Sinfonica Siciliana (Palermo, Politeama Garibaldi): /it/attivita/stagione listar konserterna med
    titel, medverkande och "Ven 04 Dic 2026 Ore 20,30"; program som pågår en period ("da … a …") tas inte med."""
    soup = _soup("https://orchestrasinfonicasiciliana.it/it/attivita/stagione")
    pat = r"\b\w{3}\s+(\d{1,2})\s+(\w{3})\s+(20\d\d)\s+Ore\s+(\d{1,2}[,.:]\d\d)"
    out, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"/attivita/stagione/[a-z]")):
        if a["href"] in seen:
            continue
        c = _card(a, pat)
        if not c:
            continue
        seen.add(a["href"])
        txt = clean(c.get_text(" "))
        m = re.search(pat, txt)
        mo = _it_mon(m.group(2))
        if not mo or re.search(r"\bda\s+\w{3}\s+\d", txt):
            continue
        head = clean(txt[:m.start()])
        # "MEMORIA E DESTINO ALBERTO CIPOLLA direttore …": namnet är de två orden före första rollen
        r = re.search(r"\s(direttore|violino|pianoforte|soprano|violoncello|tenore|baritono|mezzosoprano|flauto|clarinetto|"
                      r"voce|chitarra|arpa|tromba|oboe|percussioni|attore|attrice|voce recitante)\b", head, re.I)
        words = head[:r.start()].split() if r else head.split()
        title = " ".join(words[:-2]) if r and len(words) > 2 else " ".join(words)
        title = _de_case(title) if title.isupper() else title
        out.append(_de_perf(house, title, f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}", _it_hm(m.group(4)), "", "",
                            urljoin("https://orchestrasinfonicasiciliana.it", a["href"]), head[len(title):]))
    return out


def fetch_fenice(house: dict, cfg: dict) -> list[Performance]:
    """Teatro La Fenice (Venezia): kalendern /calendario/ har varje tillfälle med data-sn-calendar-event-start,
    kategori och plats. Bara konserter (Concerti, jazz, ensembler) i Fenice, Malibran och Sale Apollinee; opera och
    dans hör till operaappen, turnéer tas inte med."""
    soup = _soup("https://www.teatrolafenice.it/calendario/")
    t = today_in(house["tz"]).isoformat()
    out = []
    for e in soup.select("[data-sn-calendar-event-start]"):
        st = e["data-sn-calendar-event-start"]
        g = lambda c: clean(e.select_one(c).get_text(" ")) if e.select_one(c) else ""
        cat, place = g(".category"), g(".place")
        if st[:10] < t or not re.search(r"fenice|malibran|apollinee", place, re.I):
            continue
        if not re.search(r"concert|jazz|ensemble", cat, re.I) or re.search(r"tournée|conferenz", cat, re.I):
            continue
        out.append(_de_perf(house, e.get("data-sn-calendar-event-title") or g(".title"), st[:10], st[11:16],
                            "Jazz" if "jazz" in cat.lower() else "", place, e.get("data-sn-calendar-event-link", ""), cat))
    return out


def fetch_scarlatti(house: dict, cfg: dict) -> list[Performance]:
    """Associazione Alessandro Scarlatti (Napoli): säsongskategorin /category/stagione-musicale/stagione-ÅÅÅÅ-ÅÅÅÅ/
    (och /page/N/) länkar konsertsidorna; där står "20.30 17 Dicembre 2026 Teatro Acacia"."""
    t = today_in(house["tz"])
    y0 = t.year if t.month >= 7 else t.year - 1
    out, seen = [], set()
    for page in range(1, 6):
        try:
            soup = _soup(f"https://www.associazionescarlatti.it/category/stagione-musicale/stagione-{y0}-{y0 + 1}/" + (f"page/{page}/" if page > 1 else ""))
        except Exception:
            break
        links = [a["href"] for a in soup.find_all("a", href=re.compile(r"/evento/[^/]+/$")) if a["href"] not in seen]
        if not links:
            break
        for href in dict.fromkeys(links):
            seen.add(href)
            try:
                d = _soup(href)
            except Exception:
                continue
            for x in d(["script", "style"]):
                x.decompose()
            txt = clean(d.get_text(" "))
            m = re.search(r"(\d{1,2}[.:]\d\d)\s+" + _IT_DATE.pattern + r"\s+(.{3,40}?)\s+(?:TICKET|INFO|INDIRIZZO)", txt, re.I)
            h1 = d.select_one("h1")
            if not m:
                continue
            dd = f"{m.group(4)}-{_it_mon(m.group(3)):02d}-{int(m.group(2)):02d}"
            if dd < t.isoformat():
                continue
            out.append(_de_perf(house, h1.get_text(" ") if h1 else href.rstrip("/").rsplit("/", 1)[-1], dd, _it_hm(m.group(1)),
                                "", m.group(5), href))
            _time.sleep(_DELAY)
    return out


def fetch_bologna_festival(house: dict, cfg: dict) -> list[Performance]:
    """Bologna Festival: startsidan länkar konsertsidorna /it/concerti-bologna-ÅÅÅÅ/<serie>/<konsert>/; där står
    datum ("Mer 9 dicembre 2026" eller "Mer 09/12") och "ore 20:30" samt platsen."""
    base = "https://www.bolognafestival.it"
    t = today_in(house["tz"])
    links = sorted({urljoin(base, a["href"]) for a in _soup(base + "/it/").find_all("a", href=re.compile(r"/concerti-bologna-20\d\d/[^/]+/[^/]+/"))})
    out = []
    for href in links:
        try:
            d = _soup(href)
        except Exception:
            continue
        for x in d(["script", "style", "footer"]):
            x.decompose()
        txt = clean(d.get_text(" "))
        h1 = d.select_one("h1")
        title = clean(h1.get_text(" ")) if h1 else ""
        venue = re.search(r"(Auditorium Teatro Manzoni|Teatro Auditorium Manzoni|Auditorium Manzoni|Teatro Manzoni|Palazzo Pepoli|Oratorio [A-Z]\w+(?: \w+)?|Basilica [^,.]{3,30})", txt)
        for m in re.finditer(r"(\d{1,2})\s+(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+(20\d\d)\s+ore\s+(\d{1,2}(?:[:.]\d\d)?)(\s*\(scuole\))?", txt, re.I):
            if m.group(5):
                continue
            dd = f"{m.group(3)}-{_it_mon(m.group(2)):02d}-{int(m.group(1)):02d}"
            hm = m.group(4) if ":" in m.group(4) or "." in m.group(4) else m.group(4) + ":00"
            if dd >= t.isoformat():
                out.append(_de_perf(house, title, dd, _it_hm(hm), "", venue.group(1) if venue else "", href))
        for m in re.finditer(r"(\d{1,2})/(\d{1,2})\s+(20\d\d)\s+ore\s+(\d{1,2}[:.]\d\d)", txt):  # "mercoledì 09/12 2026 ore 20:30"
            dd = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
            if dd >= t.isoformat():
                out.append(_de_perf(house, title, dd, _it_hm(m.group(4)), "", venue.group(1) if venue else "", href))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())



# ---------------------------------------------------------------- Nederländerna: Haarlem, Den Haag

_NL_MON3 = {m: i for i, m in enumerate(["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"], 1)}
_PHIL_GENRES = {"orkest": "Orkester", "kamermuziek": "Kammarmusik", "vocaal": "Kör & vokal", "jeugd-familie": "Barn & familj",
                "soul-jazz": ""}


def fetch_phil_haarlem(house: dict, cfg: dict) -> list[Performance]:
    """Philharmonie Haarlem: /agenda?genre[]=<genre> för orkest, kamermuziek, vocaal, jeugd-familie och soul-jazz;
    varje article har genretaggar, "zo 6 dec — 15:00" (flera tider kommaseparerade), titel (aria-label) och undertitel.
    Amatörkonserter (taggen amateur) tas inte med."""
    t = today_in(house["tz"])
    out = []
    for g, genre in _PHIL_GENRES.items():
        try:
            soup = _soup(f"https://philhaarlem.nl/agenda?genre[]={g}")
        except Exception:
            continue
        for art in soup.select("article"):
            a = art.select_one("a[aria-label][href^='/agenda/']")
            tags = [clean(x.get_text()) for x in art.select("a[href*='genre[]=']")]
            txt = clean(art.get_text(" "))
            m = re.search(r"\b\w{2}\s+(\d{1,2})\s+([a-z]{3})\s+—\s+((?:\d{1,2}:\d\d(?:,\s*)?)+)", txt)
            if not a or not m or "amateur" in tags:
                continue
            mo = _NL_MON3.get(m.group(2))
            dd = _fr_next(int(m.group(1)), mo, t) if mo else None
            if not dd:
                continue
            title = clean(a["aria-label"])
            sub = clean(txt[m.end():].split("Bestel")[0].split("Meer info")[0].split("Via ")[0])
            sub = sub[len(title):].strip() if sub.upper().startswith(title.upper()) else sub
            for tm in re.findall(r"\d{1,2}:\d\d", m.group(3)):
                out.append(_de_perf(house, title, dd.isoformat(), tm, "Jazz" if g == "soul-jazz" else genre, "",
                                    "https://philhaarlem.nl" + a["href"], sub))
        _time.sleep(_DELAY)
    return list({(p.title, p.date, p.time): p for p in out}.values())


def fetch_residentie(house: dict, cfg: dict) -> list[Performance]:
    """Residentie Orkest (Amare, Den Haag): /agenda länkar varje tillfälle som /concert/<id>?concertDate=ÅÅÅÅ-MM-DD_HH:MM;
    kortet har sal ("Concertzaal Amare, Den Haag"), serie och titel. Bara konserter i Amare tas med."""
    soup = _soup("https://residentieorkest.nl/agenda")
    out, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"/concert/[^?]+\?concertDate=20\d\d-\d\d-\d\d_\d\d:\d\d")):
        m = re.search(r"concertDate=(20\d\d-\d\d-\d\d)_(\d\d:\d\d)", a["href"])
        if a["href"] in seen:
            continue
        c = a if re.search(r"\d{1,2}:\d\d uur", a.get_text(" ")) else _card(a, r"\d{1,2}:\d\d uur")
        if not c:
            continue
        seen.add(a["href"])
        g = lambda k: clean(c.select_one(k).get_text(" ")) if c.select_one(k) else ""
        loc = [clean(x.get_text(" ")) for x in c.select(".concert__location > div")]
        venue = loc[1] if len(loc) > 1 else ""
        if "amare" not in venue.lower():
            continue
        ser = g(".concert__subtitle")
        out.append(_de_perf(house, g(".concert__title"), m.group(1), m.group(2),
                            "Barn & familj" if re.search(r"famili", ser, re.I) else "Orkester",
                            re.sub(r",\s*Den Haag$", "", venue).replace(" Amare", ""),
                            urljoin("https://residentieorkest.nl", a["href"]), " · ".join(x for x in (ser, g(".concert__content")) if x)))
    return out


_NO_MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"], 1)}


def _no_year(day: int, mon: int, today) -> str:
    """Datum utan år: i år, eller nästa år om datumet i år ligger mer än två månader bakåt."""
    d = today.replace(year=today.year, month=mon, day=day)
    if d < today - timedelta(days=60):
        d = d.replace(year=today.year + 1)
    return d.isoformat()


def fetch_arktisk(house: dict, cfg: dict) -> list[Performance]:
    """Arktisk Filharmoni (Stormen, Bodø): månadskalendern /konserter/kalender/?cal_m=M&cal_y=Å&cal_f=bodo har en
    li.calendar__day per dag med datum och p.calendar__events (tid, titel-länk, ort)."""
    today = today_in(house["tz"])
    out = []
    for k in range(12):
        m, y = (today.month - 1 + k) % 12 + 1, today.year + (today.month - 1 + k) // 12
        soup = _soup(f"https://arktiskfilharmoni.no/konserter/kalender/?cal_m={m}&cal_y={y}&cal_f=bodo")
        for day in soup.select("li.calendar__day"):
            dn = day.select_one(".calendar__day__date")
            if not dn or not dn.get_text(strip=True).isdigit():
                continue
            d = f"{y}-{m:02d}-{int(dn.get_text(strip=True)):02d}"
            for ev in day.select(".calendar__event"):
                a = ev.select_one("a.calendar__event__title")
                meta = ev.select_one(".calendar__event__meta")
                if not a or (meta and "bod" not in meta.get_text().lower()):
                    continue
                tm = ev.select_one(".calendar__event__time")
                out.append(_de_perf(house, a.get_text(" "), d, tm.get_text(strip=True) if tm else "", "Orkester",
                                    "Stormen", a["href"]))
        _time.sleep(_DELAY)
    return out


def fetch_kork(house: dict, cfg: dict) -> list[Performance]:
    """KORK (NRK Store studio): konsertkalendern har kort a.lp_plug med h2.title och p.plug-preamble
    ("Torsdag 10. og fredag 11. desember kl. 18.00 NRK Store studio UTSOLGT"). Bara Store studio tas med."""
    soup = _soup("https://www.nrk.no/kork/konsertkalender/")
    today = today_in(house["tz"])
    out = []
    for a in soup.select("a.lp_plug"):
        t, pre = a.select_one("h2.title"), a.select_one("p.plug-preamble")
        if not t or not pre:
            continue
        txt = clean(pre.get_text(" "))
        if "store studio" not in txt.lower():
            continue
        mm = re.search(r"\b(januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember)\b", txt, re.I)
        if not mm:
            continue
        mon = _NO_MON[mm.group(1).lower()[:3]]
        days = [int(x) for x in re.findall(r"(\d{1,2})\.", txt[:mm.start()])]
        tm = re.search(r"kl\.?\s*(\d{1,2})(?:[.:](\d\d))?", txt)
        hm = f"{int(tm.group(1)):02d}:{tm.group(2) or '00'}" if tm else ""
        status = "Utsåld" if re.search(r"utsol[gd]t|utseld", txt, re.I) else ""
        for dd in days:
            out.append(_de_perf(house, t.get_text(" "), _no_year(dd, mon, today), hm, "Orkester", "Store studio",
                                a["href"], status=status))
    return out


def fetch_tso(house: dict, cfg: dict) -> list[Performance]:
    """Trondheim Symfoniorkester (Olavshallen): konsertsidorna står i sitemapen (sections-conserts); sidor ändrade det
    senaste året hämtas. Detaljsidan har "28 jan. 2027 Kl 19:00" per tillfälle och "Sted: Sal", eller vid flera
    tillfällen raderna "Torsdag 3. des. / Sal" (då utan tid).
    Bara tillfällen i Olavshallen tas med."""
    today = today_in(house["tz"])
    cut = (today - timedelta(days=365)).isoformat()
    urls = []
    for p in (1, 2):
        xml = get_text(f"https://www.tso.no/sitemaps-1-section-conserts-1-sitemap-p{p}.xml")
        urls += [u for u, lm in re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)", xml) if lm[:10] >= cut]
    out = []
    for u in urls:
        try:
            soup = _soup(u)
        except Exception:
            continue
        for x in soup(["script", "style", "nav", "header", "footer"]):
            x.decompose()
        txt = clean(soup.get_text(" "))
        og = soup.find("meta", property="og:title")
        title = re.sub(r"^TSO\s*\|\s*|\s*\|\s*TSO$", "", clean(og["content"] if og else (soup.title.string if soup.title else "")))
        sted = re.search(r"Sted: (.+?)(?: –| Dirigent| Program|$)", txt)
        by_day = {(int(d), _NO_MON.get(mo.lower())): v for d, mo, v in
                  re.findall(r"\b(?:man|tirs|ons|tors|fre|lør|søn)dag (\d{1,2})\. (\w{3})\. / (.+?) Kjøp", txt, re.I)}
        seen = set()
        for d, mo, y, hm in re.findall(r"\b(\d\d) (\w{3})\. (20\d\d)(?: Kl\.? (\d\d[:.]\d\d))?", txt):
            key = (int(d), _NO_MON.get(mo.lower()))
            venue = by_day.get(key) or (sted.group(1) if sted else "")
            if key in seen or not key[1] or "olavshallen" not in venue.lower():
                continue
            seen.add(key)
            out.append(_de_perf(house, title, f"{y}-{key[1]:02d}-{key[0]:02d}", hm.replace(".", ":"), "",
                                re.sub(r"^.*?Olavshallen\b[,\s-]*(lille sal|store sal)?.*$", lambda m: (m.group(1) or "").capitalize(), venue, flags=re.I), u))
        _time.sleep(_DELAY)
    return out


def fetch_harmonien(house: dict, cfg: dict) -> list[Performance]:
    """Bergen Filharmoniske Orkester (Grieghallen): /program/?page=N listar /program/ÅÅÅÅ/M/<slug>/; detaljsidan har
    "kl. 19:30, Grieghallen" och ett tillfälle per rad "torsdag 3. des, 19:30". Bara Grieghallen tas med."""
    links = []
    for p in range(0, 10):
        soup = _soup("https://harmonien.no/program/" + (f"?page={p}" if p else ""))
        new = [urljoin("https://harmonien.no/", a["href"]) for a in soup.find_all("a", href=re.compile(r"^/program/20\d\d/\d{1,2}/[^/]+/$"))]
        new = [u for u in dict.fromkeys(new) if u not in links]
        if not new:
            break
        links += new
        _time.sleep(_DELAY)
    out = []
    for u in links:
        y0, m0 = map(int, re.search(r"/program/(20\d\d)/(\d{1,2})/", u).groups())
        soup = _soup(u)
        for x in soup(["script", "style", "nav", "header", "footer"]):
            x.decompose()
        txt = clean(soup.get_text(" "))
        v = re.search(r"kl\. \d\d:\d\d, ([^,]+?) Kjøp", txt)
        if not v or "grieghallen" not in v.group(1).lower():
            continue
        h1 = soup.find("h1")
        seen = set()
        for d, mo, hm in re.findall(r"\b(?:man|tirs|ons|tors|fre|lør|søn)dag (\d{1,2})\. (\w{3}), (\d\d:\d\d)", txt, re.I):
            mon = _NO_MON.get(mo.lower())
            if not mon or (d, mon, hm) in seen:
                continue
            seen.add((d, mon, hm))
            y = y0 + (1 if mon < m0 else 0)
            out.append(_de_perf(house, h1.get_text(" ") if h1 else "", f"{y}-{mon:02d}-{int(d):02d}", hm, "",
                                "", u))
        _time.sleep(_DELAY)
    return out


def _months_ahead(today, n: int):
    for k in range(n):
        yield today.year + (today.month - 1 + k) // 12, (today.month - 1 + k) % 12 + 1


def fetch_lodz(house: dict, cfg: dict) -> list[Performance]:
    """Filharmonia Łódzka: /repertuar-filharmonii-lodzkiej?month=ÅÅÅÅ-MM har en div.callendar__row per dag med datumet
    ("4 grudnia 2026") i .tiles__date; ett evenemang är a.tiles__link (tid i datumrutan, h2.tiles__title, .tiles__lead),
    flera samma dag är .multievents__item (tid, titel)."""
    base = "https://www.filharmonia.lodz.pl"
    out, seen = [], set()
    for y, m in _months_ahead(today_in(house["tz"]), 10):
        soup = _soup(f"{base}/repertuar-filharmonii-lodzkiej?month={y}-{m:02d}")
        for row in soup.select("div.callendar__row"):
            dd = row.select_one(".tiles__date")
            dm = re.search(r"(\d{1,2})\s+(\w+)\s+(20\d\d)", clean(dd.get_text(" "))) if dd else None
            if not dm or not _pl_month(dm.group(2)):
                continue
            d = f"{dm.group(3)}-{_pl_month(dm.group(2)):02d}-{int(dm.group(1)):02d}"
            items = []
            for a in row.select("a.tiles__link[href]"):
                tm = re.search(r"\b(\d{1,2}:\d\d)\b", clean(a.select_one(".tiles__date").get_text(" ")) if a.select_one(".tiles__date") else "")
                t, lead = a.select_one(".tiles__title"), a.select_one(".tiles__lead")
                items.append((a["href"], tm.group(1) if tm else "", t, clean(lead.get_text(" ")) if lead else ""))
            for a in row.select(".multievents__item a.multievents__link[href]"):
                tm = a.select_one(".multievents__date")
                items.append((a["href"], clean(tm.get_text()) if tm else "", a.select_one(".multievents__title"), ""))
            for href, tm, t, lead in items:
                if not t or (href, d, tm) in seen:
                    continue
                seen.add((href, d, tm))
                title = clean(t.get_text(" "))
                genre = "Barn & familj" if re.search(r"baby|dzieci|rodzin|bawialnia", title + " " + href, re.I) else ""
                out.append(_de_perf(house, title, d, tm, genre, "", urljoin(base, href), lead))
        _time.sleep(_DELAY)
    return out


_BYD_HALLS = r"copernicanum|akademia muzyczna|słowackiego|dom polski|filharmoni|sala koncertowa"


def fetch_bydgoszcz(house: dict, cfg: dict) -> list[Performance]:
    """Filharmonia Pomorska (Bydgoszcz): /kalendarz-wydarzen/?atmonth=M&atyear=Å har article.card.event med
    "04.12.26 (pt) godz. 19.00", sal/etikett (.term) och titel. Huset spelar i tillfälliga salar i staden; bara
    salar i Bydgoszcz tas med (inte turnéer, skolkonserter utan tid eller "impresaryjne", inhyrda evenemang)."""
    out = []
    for y, m in _months_ahead(today_in(house["tz"]), 10):
        soup = _soup(f"https://filharmonia.bydgoszcz.pl/kalendarz-wydarzen/?atmonth={m:02d}&atyear={y}")
        for c in soup.select("article.card.event"):
            dt = clean(c.select_one(".date").get_text(" ")) if c.select_one(".date") else ""
            dm = re.search(r"(\d\d)\.(\d\d)\.(\d\d)", dt)
            tm = re.search(r"godz\.\s*(\d{1,2})[.:](\d\d)", dt)
            terms = " ".join(t.get_text(" ", strip=True) for t in c.select(".term"))
            t, a = c.select_one(".title"), c.select_one("a.hoverlink[href]")
            if not dm or not tm or not t or not re.search(_BYD_HALLS, terms, re.I) or re.search(r"impresaryjne", terms, re.I):
                continue
            title = clean(t.get_text(" "))
            genre = "Barn & familj" if re.search(r"maluszka|wiolimisia|dzieci|rodzin", title, re.I) else ""
            out.append(_de_perf(house, title, f"20{dm.group(3)}-{dm.group(2)}-{dm.group(1)}",
                                f"{int(tm.group(1)):02d}:{tm.group(2)}", genre, terms, a["href"] if a else ""))
        _time.sleep(_DELAY)
    return out


def fetch_czestochowa(house: dict, cfg: dict) -> list[Performance]:
    """Filharmonia Częstochowska: /repertuar?d=ÅÅÅÅ-MM har article[data-filharmonia-event-timestamp] (Unix-tid) med
    sal ("sala koncertowa"/"sala kameralna"), en rad med serie eller arrangör och h1-titel. Inhyrda evenemang, där raden
    är en agentur, teater eller ett management, tas inte med."""
    base = "https://www.filharmonia.com.pl/"
    tz = ZoneInfo(house["tz"])
    out, seen = [], set()
    for y, m in _months_ahead(today_in(house["tz"]), 10):
        soup = _soup(f"{base}repertuar?d={y}-{m:02d}")
        for art in soup.select("article[data-filharmonia-event-timestamp]"):
            ps = [p.get_text(" ", strip=True) for p in art.select(".title > div > p")]
            h, a = art.select_one("h1"), art.select_one("a[href^=repertuar]")
            if not h or len(ps) < 2:
                continue
            org = ps[2] if len(ps) > 3 else ""
            if re.search(r"agencj|management|teatr|events?\b|music\b|infraart|goodplays|kojro|szkoln|just (4|for)", org, re.I):
                continue
            dt = datetime.fromtimestamp(int(art["data-filharmonia-event-timestamp"]), tz)
            key = (h.get_text(strip=True), dt)
            if key in seen:
                continue
            seen.add(key)
            genre = "Barn & familj" if re.search(r"dzieci|umuzykal", org + " " + h.get_text(), re.I) else ""
            out.append(_de_perf(house, h.get_text(" ", strip=True), dt.date().isoformat(), dt.strftime("%H:%M"), genre,
                                ps[1].capitalize(), urljoin(base, a["href"]) if a else base + "repertuar", org.capitalize()))
        _time.sleep(_DELAY)
    return out


def fetch_ccb(house: dict, cfg: dict) -> list[Performance]:
    """Centro Cultural de Belém: The Events Calendar med kategorierna musica och jazz. Musikkategorin blandar husets
    egen säsong (kategorin temporada-ÅÅÅÅ-ÅÅÅÅ: Orquestra Sinfónica Portuguesa, barock, kammarmusik) med inhyrd pop;
    bara säsongens konserter och jazz tas med, inte fado, opera eller museets (mac-ccb) ljudvandringar."""
    out = []
    for p in fetch_tribe(house, {**cfg, "tribe": "https://www.ccb.pt", "tribe_cats": "musica,jazz"}):
        cats = p.genre.lower()
        if not re.search(r"jazz|temporada", cats) or re.search(r"fado|ópera|opera|mac", cats):
            continue
        p.genre = "Jazz" if "jazz" in cats else ("Barn & familj" if "famíl" in cats or "famil" in cats else "")
        p.note = ""
        p.venue = "" if p.venue.startswith("Centro Cultural de Belém") else p.venue
        out.append(p)
    return out


def fetch_berwald(house: dict, cfg: dict) -> list[Performance]:
    """Berwaldhallen: /program-och-biljetter länkar säsongens /konsert/<slug>; varje konsertsida har schema.org-Event
    per tillfälle (start, plats, biljettlänk). Konserter utanför huset (t.ex. Radiokören i kyrkor) tas inte med."""
    base = "https://www.berwaldhallen.se"
    soup = _soup(base + "/program-och-biljetter")
    links = list(dict.fromkeys(urljoin(base, a["href"]) for a in soup.find_all("a", href=re.compile(r"^/konsert/[^/?#]+$"))))
    tz = ZoneInfo(house["tz"])
    out, seen = [], set()
    for u in links:
        try:
            html = get_text(u)
        except Exception:  # noqa: BLE001
            continue
        mt = BeautifulSoup(html, "lxml").find("meta", attrs={"name": "description"})
        for e in events_from_jsonld(html, u, tz):
            key = (u, e["date"], e["time"])
            if key in seen or (e["venue"] and "berwald" not in e["venue"].lower()):
                continue
            seen.add(key)
            out.append(Performance(house_id=house["id"], title=e["title"], date=e["date"], time=e["time"], genre="",
                                   venue="", url=u, ticket_url=e.get("ticket") or "", status=e.get("status", ""),
                                   note=clean(mt.get("content", "")) if mt else ""))
        _time.sleep(_DELAY)
    return out


# ================================================================ Rumänien

_RO_MON = {"ian": 1, "feb": 2, "mar": 3, "apr": 4, "mai": 5, "iun": 6, "iul": 7, "aug": 8, "sep": 9, "oct": 10,
           "noi": 11, "nov": 11, "dec": 12}
_RO_MW = r"(ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie|" \
         r"ian|feb|mar|apr|iun|iul|aug|sept?|oct|noi|nov|dec)\.?"
_RO_DATE = re.compile(r"\b(\d{1,2})\s+" + _RO_MW + r"\s+(20\d\d)\b", re.I)
_RO_NUM = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](20\d\d)\b")
_RO_TIME = re.compile(r"(?<![T\d-])\b(\d{1,2})[:.](\d\d)\b(?![:\d+-])")


def _ro_when(text: str, after: int = 120) -> tuple[str, str] | None:
    """Första datumet ("3 decembrie 2026", "3 dec. 2026", "03.12.2026", "03/12/2026") och en tid strax efter."""
    m = re.search(_RO_DATE.pattern + r"[^0-9]{0,30}?\bora\s*(\d{1,2})[:.](\d\d)", text, re.I)
    if m and _RO_MON.get(m.group(2).lower()[:3]):
        return (f"{m.group(3)}-{_RO_MON[m.group(2).lower()[:3]]:02d}-{int(m.group(1)):02d}",
                f"{int(m.group(4)):02d}:{m.group(5)}")
    cands = []
    m = _RO_DATE.search(text)
    if m and _RO_MON.get(m.group(2).lower()[:3]):
        cands.append((m.start(), m.end(), f"{m.group(3)}-{_RO_MON[m.group(2).lower()[:3]]:02d}-{int(m.group(1)):02d}"))
    n = _RO_NUM.search(text)
    if n and 1 <= int(n.group(2)) <= 12:
        cands.append((n.start(), n.end(), f"{n.group(3)}-{int(n.group(2)):02d}-{int(n.group(1)):02d}"))
    if not cands:
        return None
    a, b, d = min(cands)
    t = _RO_TIME.search(text[b:b + after])
    return d, (f"{int(t.group(1)):02d}:{t.group(2)}" if t and 8 <= int(t.group(1)) < 24 else "")


def _ro_text(url: str) -> tuple[BeautifulSoup, str]:
    soup = _soup(url)
    for x in soup(["script", "style", "nav", "footer"]):
        x.decompose()
    return soup, clean(soup.get_text(" "))


def _ro_h1(soup) -> str:
    h = soup.find("h1")
    if h and clean(h.get_text(" ")):
        return clean(h.get_text(" "))
    og = soup.find("meta", property="og:title")
    return clean(og["content"]).split(" - ")[0] if og else ""


def fetch_salaradio(house: dict, cfg: dict) -> list[Performance]:
    """Sala Radio (Bukarest): /evenimente/ och /events/categorii/concert/ länkar /events/<slug>/; detaljsidan (Events
    Manager) har "When 09/12/2026 7:00 pm" och "Where <sal>"."""
    links = []
    for u in ("https://salaradio.ro/evenimente/", "https://salaradio.ro/events/categorii/concert/"):
        soup = _soup(u)
        links += [a["href"] for a in soup.find_all("a", href=re.compile(r"^https://salaradio\.ro/events/(?!categorii)[^/]+/$"))]
    out = []
    for u in dict.fromkeys(links):
        soup, txt = _ro_text(u)
        m = re.search(r"When (\d\d)/(\d\d)/(20\d\d) (\d{1,2}):(\d\d) ?(am|pm)", txt)
        if not m:
            continue
        h = int(m.group(4)) % 12 + (12 if m.group(6) == "pm" else 0)
        w = re.search(r"Where (.+?) (?:Str\.|Event Type|Map)", txt)
        venue = w.group(1) if w else ""
        if venue and "radio" not in venue.lower():
            continue
        out.append(_de_perf(house, _ro_h1(soup), f"{m.group(3)}-{m.group(2)}-{m.group(1)}", f"{h:02d}:{m.group(5)}", "",
                            "" if venue.strip() == "Sala Radio" else venue, u))
        _time.sleep(_DELAY)
    return out


def fetch_iasi(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica "Moldova" Iași: kategorisidorna /index.php/ro/concerte/<kategori> länkar konserter som
    .../<kategori>/DDMMÅÅ; detaljsidan har "Data evenimentului <dag> DD.MM.ÅÅÅÅ HH:MM Locație <sal>". Konserter i
    köpcentrum och på turné (Bukarest, Bacău) tas inte med."""
    base = "https://www.filarmonicais.ro"
    today = today_in(house["tz"]).isoformat()
    links = {}
    for c in ("", "/simfonice", "/vocal-simfonice", "/camerale", "/corale"):
        soup = _soup(f"{base}/index.php/ro/concerte{c}")
        for a in soup.find_all("a", href=re.compile(r"^/index\.php/ro/concerte/[a-z-]+/(\d{6})$")):
            d6 = a["href"][-6:]
            iso = f"20{d6[4:]}-{d6[2:4]}-{d6[:2]}"
            if iso >= today:
                links[base + a["href"]] = iso
        _time.sleep(_DELAY)
    out = []
    for u in links:
        soup, txt = _ro_text(u)
        m = re.search(r"Data evenimentului \w+ (\d\d)\.(\d\d)\.(20\d\d) (\d{1,2}:\d\d)(?: Locație (.+?) Distribuiți)?", txt)
        if not m:
            continue
        venue = clean(m.group(5) or "")
        if re.search(r"mall|ateneul|bucure|bacău|bacau", venue, re.I):
            continue
        title = clean((soup.title.string if soup.title else "").split("-")[0])
        out.append(_de_perf(house, title, f"{m.group(3)}-{m.group(2)}-{m.group(1)}", m.group(4), "", venue, u))
        _time.sleep(_DELAY)
    return out


def fetch_arad(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Arad: /evenimente/page/N/ (nyast först) har div.event med länk och "25 feb. 2027"; detaljsidan
    har "3 dec. 2026 / 19:00 Sala Palatului Cultural Cumpără"."""
    today = today_in(house["tz"]).isoformat()
    links = []
    for p in range(1, 8):
        soup = _soup("https://www.filarmonicaarad.ro/evenimente/" + (f"page/{p}/" if p > 1 else ""))
        fut = 0
        for ev in soup.select("div.event"):
            a = ev.find("a", href=re.compile(r"/evenimente/[^/]+/$"))
            w = _ro_when(clean(ev.get_text(" ")))
            if a and w and w[0] >= today:
                fut += 1
                links.append(a["href"])
        if not fut:
            break
        _time.sleep(_DELAY)
    out = []
    for u in dict.fromkeys(links):
        soup, txt = _ro_text(u)
        m = re.search(r"(\d{1,2}) (\w{3})\. (20\d\d) / (\d{1,2}:\d\d) (.+?) Cumpără", txt)
        w = _ro_when(txt)
        if not (m or w):
            continue
        d = f"{m.group(3)}-{_RO_MON.get(m.group(2).lower(), 0):02d}-{int(m.group(1)):02d}" if m else w[0]
        title = re.sub(r"\s*[–-]\s*(Luni|Marți|Miercuri|Joi|Vineri|Sâmbătă|Duminică)\b.*$", "", _ro_h1(soup), flags=re.I)
        venue = m.group(5) if m else ""
        out.append(_de_perf(house, title, d, m.group(4) if m else w[1], "",
                            "" if "palatului cultural" in venue.lower() else venue, u))
        _time.sleep(_DELAY)
    return out


def _ro_detail_list(house, links, venue_ok=None, title_fix=None) -> list[Performance]:
    out = []
    for u in dict.fromkeys(links):
        try:
            soup, txt = _ro_text(u)
        except Exception:  # noqa: BLE001
            continue
        title = _ro_h1(soup)
        body = txt[txt.find(title) + len(title):] if title and title in txt else txt
        w = _ro_when(body) or _ro_when(txt)
        if not w:
            continue
        if venue_ok and not re.search(venue_ok, body[:600], re.I):
            continue
        out.append(_de_perf(house, title_fix(title, body) if title_fix else title, w[0], w[1], "", "", u))
        _time.sleep(_DELAY)
    return out


def fetch_bacau(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica "Mihail Jora" Bacău: The Events Calendar-API:t ger tillfällena (titel "Concert 03.12.2026", utan
    tid); detaljsidan har "Joi, 3 decembrie 2026, ora 18:30 <sal> <beskrivning>", där beskrivningen blir titel."""
    evs = fetch_tribe(house, {**cfg, "tribe": "https://filarmonicabacau.ro"})

    def fix(title, body):
        m = re.search(r"ora \d{1,2}[:.]\d\d\s+(.+?(?:Bacău|Bacau|Filarmonicii))\s+(.{10,90}?)(?:\.|,| – | Dirijor)", body)
        return m.group(2) if m and re.match(r"Concert \d", title) else title
    return _ro_detail_list(house, [e.url for e in evs], title_fix=fix)


def fetch_botosani(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Botoșani: /concerte länkar /concert/<slug>/; detaljsidan har datum och tid."""
    soup = _soup("https://filarmonicabotosani.ro/concerte")
    return _ro_detail_list(house, [a["href"] for a in soup.find_all("a", href=re.compile(r"filarmonicabotosani\.ro/concert/[^/]+/$"))])


def fetch_ploiesti(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica "Paul Constantinescu" Ploiești: startsidan länkar /concert/<slug>/; detaljsidan har
    "Joi, 10 decembrie 2026, de la ora 19:00, ... în Sala „Ion Baciu”"."""
    soup = _soup("https://filarmonicaploiesti.ro/")
    links = [a["href"] for a in soup.find_all("a", href=re.compile(r"filarmonicaploiesti\.ro/concert/[^/]+/$"))]
    return _ro_detail_list(house, links, title_fix=lambda t, b: re.sub(r"\s*[–-]\s*\d{1,2} \w+ 20\d\d.*$", "", t))


def fetch_cluj(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica de Stat Transilvania (Cluj-Napoca): /concerte/ har kort med kategori, titel, "joi 03/12/2026 | 9 -
    10" eller "19.00", dirigent och sal (Colegiul Academic, Casa Universitarilor)."""
    soup = _soup("https://filarmonicatransilvania.ro/concerte/")
    out, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"filarmonicatransilvania\.ro/concert/[^/]+/$")):
        c = _card(a, r"\d\d/\d\d/20\d\d")
        if not c:
            continue
        txt = clean(c.get_text(" "))
        m = re.search(r"(.+?)\s+\w+ (\d\d)/(\d\d)/(20\d\d)\s*\|\s*(\d{1,2})(?:[.:](\d\d))?", txt)
        if not m or a["href"] in seen:
            continue
        seen.add(a["href"])
        title = re.sub(r"^(Concerte (educative|simfonice|camerale|vocal-simfonice)|Recitaluri|Evenimente speciale)\s+", "",
                       m.group(1), flags=re.I)
        venue = re.search(r"(Colegiul Academic|Casa Universitarilor[^A-Z]*|Auditorium Maximum|Sala [A-ZĂÂÎȘȚ][\w ]+)", txt)
        out.append(_de_perf(house, title, f"{m.group(4)}-{m.group(3)}-{m.group(2)}",
                            f"{int(m.group(5)):02d}:{m.group(6) or '00'}",
                            "Barn & familj" if re.search(r"copii|educativ", txt, re.I) else "",
                            venue.group(1) if venue else "", a["href"]))
    return out


def fetch_oltenia(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Oltenia (Craiova): /concerte/2026-2027 (aktuell säsong från länken "concerte/ÅÅÅÅ-ÅÅÅÅ") har kort
    med serie, titel och "VINERI 11 DEC 2026 - 19:00"; konserter i köpcentrum och på torg tas inte med."""
    base = "https://www.filarmonicaoltenia.ro"
    home = _soup(base + "/concerte")
    seasons = sorted({a["href"] for a in home.find_all("a", href=re.compile(r"^/concerte/20\d\d-20\d\d$"))})[-2:]
    out, seen = [], set()
    for sp in seasons or ["/concerte/2026-2027"]:
        soup = _soup(base + sp)
        for c in soup.select(".single-property"):
            a = c.select_one(".property-info-head a[href]")
            h3, dp = c.select_one(".property-info-head h3"), c.select_one(".property-info-head p")
            if not a or not h3 or not dp or a["href"] in seen or re.search(r"mall|piata|piața", a["href"], re.I):
                continue
            m = re.search(r"(\d{1,2}) ([A-Z]{3}) (20\d\d) - (\d{1,2}:\d\d)", clean(dp.get_text(" ")))
            if not m or not _RO_MON.get(m.group(2).lower()):
                continue
            seen.add(a["href"])
            ser = c.select_one(".property-attach-action p")
            out.append(_de_perf(house, h3.get_text(" "), f"{m.group(3)}-{_RO_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}",
                                m.group(4), "", "", base + a["href"], clean(ser.get_text(" ")) if ser else ""))
        _time.sleep(_DELAY)
    return out


def fetch_tribe_list(house: dict, cfg: dict) -> list[Performance]:
    """The Events Calendar som HTML-lista (/events/lista/): article.tribe-events-calendar-list__event med
    time[datetime] och "dec 1 @ 19:00", rubrik h3 a; nästa sida via a.tribe-events-c-nav__next."""
    url, out = cfg["tribe_list"], []
    for _ in range(10):
        soup = _soup(url)
        for art in soup.select("article.tribe-events-calendar-list__event"):
            tm, a = art.select_one("time[datetime]"), art.select_one("h3 a[href]") or art.select_one("a[href]")
            if not tm or not a:
                continue
            hm = re.search(r"@\s*(\d{1,2}:\d\d)", clean(art.get_text(" ")))
            ven = art.select_one(".tribe-events-calendar-list__event-venue-title")
            out.append(_de_perf(house, a.get_text(" "), tm["datetime"][:10], hm.group(1) if hm else "", "",
                                clean(ven.get_text(" ")) if ven else "", a["href"]))
        nxt = soup.select_one("a.tribe-events-c-nav__next[href]")
        if not nxt:
            break
        url = nxt["href"]
        _time.sleep(_DELAY)
    return out


def fetch_mures(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica de Stat Târgu Mureș: /main/getConcerts visar innevarande månads konserter som li.close med
    .concert_day, .concert_title, .concert_date ("noiembrie 2026"), .concert_time ("joi ora 19:00") och Locaţie i
    .concert_detail. Andra månader laddas med JavaScript och kommer med när de blir innevarande månad."""
    url = "https://www.filarmonicams.ro/main/getConcerts"
    soup = _soup(url)
    out = []
    for li in soup.select("li.close"):
        g = lambda k: clean(li.select_one(k).get_text(" ")) if li.select_one(k) else ""
        my = re.search(_RO_MW + r"\s+(20\d\d)", g(".concert_date"), re.I)
        tm = re.search(r"ora (\d{1,2})[:.](\d\d)", g(".concert_time"))
        day = g(".concert_day")
        loc = li.select_one(".concert_detail p")
        venue = clean(loc.get_text(" ")) if loc else ""
        if not my or not day.isdigit() or "palatului culturii" not in venue.lower():
            continue
        out.append(_de_perf(house, g(".concert_title").title(),
                            f"{my.group(2)}-{_RO_MON[my.group(1).lower()[:3]]:02d}-{int(day):02d}",
                            f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", "",
                            re.sub(r"\s*a Palatului Culturii.*$", "", venue).capitalize(), url))
    return out


def fetch_pitesti(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Pitești: sidan /calendar-lista-stagiunea-actuala/ har programmet som JSON i skriptvariabeln
    EventsSchedule_N (feed: titel, start, sal i terms.wcs_room, permalänk)."""
    html = get_text("https://filarmonica-pitesti.ro/calendar-lista-stagiunea-actuala/")
    out = []
    for m in re.finditer(r"var EventsSchedule_\d+ = (\{.*?\});\n", html, re.S):
        for e in json.loads(m.group(1)).get("feed") or []:
            st = e.get("start") or ""
            rooms = ((e.get("terms") or {}).get("wcs_room") or [])
            room = clean(rooms[0].get("name", "")) if rooms and isinstance(rooms[0], dict) else ""
            out.append(_de_perf(house, clean(BeautifulSoup(e.get("title") or "", "lxml").get_text(" ")), st[:10],
                                st[11:16], "", room, (e.get("permalink") or "").split("?")[0]))
    return out


def fetch_biletro(house: dict, cfg: dict) -> list[Performance]:
    """Arrangörssida på bilet.ro (t.ex. Filarmonica Brașov, vars egen sida saknar programdata): schema.org-Event per
    föreställning. Visningar och utställningar tas inte med."""
    url = cfg["biletro"]
    html = get_text(url)
    out = []
    for e in events_from_jsonld(html, url, ZoneInfo(house["tz"])):
        if re.search(r"vizit|expozi", e["title"], re.I):
            continue
        out.append(Performance(house_id=house["id"], title=e["title"], date=e["date"], time=e["time"], genre="",
                               venue=re.sub(r"\s*-\s*BRASOV$", "", e["venue"] or "", flags=re.I), url=e["url"] or url,
                               ticket_url=e.get("ticket") or "", status=e.get("status", "")))
    return out


def fetch_banatul(house: dict, cfg: dict) -> list[Performance]:
    """Filarmonica Banatul (Timișoara): The Events Calendar; titlarna är "RUBRIK | ensemble | dirigent", där rubriken
    behålls och resten blir anteckning. Bara Sala Capitol (husets sal) tas med."""
    out = []
    for p in fetch_tribe(house, cfg):
        parts = [x.strip() for x in p.title.split("|")]
        p.title, p.note, p.genre = parts[0].title() if parts[0].isupper() else parts[0], " · ".join(parts[1:]), ""
        p.venue = ""
        out.append(p)
    return out


def fetch_iticket(house: dict, cfg: dict) -> list[Performance]:
    """iTicket.md (Moldavien): lokalsidan /event/location/<lokal> listar kommande evenemang (div.card med kategori);
    varje evenemangssida har schema.org-MusicEvent med start, plats och arrangör. cfg: iticket_locs (lokal-id:n),
    iticket_org (regex på arrangören, valfri). Bara kategorin Concerte tas med."""
    from generic import jsonld_objects
    tz = ZoneInfo(house["tz"])
    org_rx = re.compile(cfg["iticket_org"], re.I) if cfg.get("iticket_org") else None
    links = []
    for loc in cfg["iticket_locs"]:
        soup = _soup(f"https://iticket.md/event/location/{loc}")
        for c in soup.select("div.card"):
            cat = c.select_one(".card-category")
            a = c.find("a", href=re.compile(r"^https://iticket\.md/event/(?!location/)[^/]+$"))
            if a and cat and "concert" in cat.get_text().lower():
                links.append(a["href"])
        _time.sleep(_DELAY)
    out = []
    for u in dict.fromkeys(links):
        try:
            html = get_text(u)
        except Exception:  # noqa: BLE001
            continue
        if org_rx:
            orgs = [o.get("organizer") for o in jsonld_objects(html) if "Event" in str(o.get("@type"))]
            names = " ".join((x.get("name") or "") if isinstance(x, dict) else str(x or "") for x in orgs)
            if not org_rx.search(names):
                continue
        for e in events_from_jsonld(html, u, tz):
            out.append(Performance(house_id=house["id"], title=e["title"], date=e["date"], time=e["time"], genre="",
                                   venue=cfg.get("iticket_venue", e["venue"] or ""), url=u,
                                   ticket_url=u, status=e.get("status", "")))
        _time.sleep(_DELAY)
    return out



# --- Serbien ---
_RS_AWAY = re.compile(r"novi sad|negotin|niš\b|nis\b|kragujevac|subotica|sofi[ja]a?|bugarsk|bulgaria|zagreb|ljubljan|"
                      r"skopje|podgorica|sarajevo|beč|vienna|tour|turnej|gostovanj", re.I)


def fetch_bgf(house: dict, cfg: dict) -> list[Performance]:
    """Beogradska filharmonija: varje säsong har kategorisidor (abonnemang och extrakonserter) med
    article.timeline-post: datum "9.10.2026." (ibland "26, 27 i 28.9.2026."), tid, rubrik (h4), dirigent/solister
    och sal sist. Den engelska sidan används när den är lika komplett som den latinska serbiska, annars den serbiska.
    Barnkonserter (bebiskonserter med datumintervall) och turnéer tas inte med; gästspel utanför Belgrad hoppas över."""
    today = today_in(house["tz"])
    first = today.year if today.month >= 7 else today.year - 1
    out, seen = [], set()

    def arts(url):
        try:
            return BeautifulSoup(get_text(url), "lxml").select("article.timeline-post")
        except Exception:
            return []
    for y in (first, first + 1):
        yy = f"{y % 100:02d}-{(y + 1) % 100:02d}"
        for en, lt in ((f"concert-season-{yy}", f"koncertna-sezona-{yy}"), (f"special-events-{yy}", f"vanredni-koncerti-{yy}")):
            a_en = arts(f"https://www.bgf.rs/en/kategorije-repertoar/{en}/")
            a_lt = arts(f"https://www.bgf.rs/lt/kategorije-repertoar/{lt}/")
            for art in (a_en if len(a_en) >= len(a_lt) else a_lt):
                lines = [clean(x) for x in art.get_text("\n").split("\n") if clean(x)]
                h4 = art.find("h4")
                d = re.search(r"((?:\d{1,2}\s*(?:,|and|i)\s*)*)(\d{1,2})\.(\d{1,2})\.(20\d\d)", lines[0] if lines else "")
                if not h4 or not d:
                    continue
                venue = lines[-1]
                if _RS_AWAY.search(venue):
                    continue
                tm = re.search(r"(\d{1,2})[:.](\d\d)|(\d{1,2})\s*PM", " ".join(lines[1:2]), re.I)
                hm = (f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm.group(1) else f"{int(tm.group(3)) + 12:02d}:00") if tm else ""
                title = clean(h4.get_text(" "))
                pc = art.select_one(".repertoire-conductor")
                people = re.sub(r"\s+,", ",", clean(pc.get_text(" "))) if pc else ""
                genre = "Kör & vokal" if re.search(r"\bchoir\b|\bhor\b", title, re.I) else "Orkester"
                a = h4.find("a")
                days = re.findall(r"\d{1,2}", d.group(1)) + [d.group(2)]
                for day in days:
                    try:
                        iso = datetime(int(d.group(4)), int(d.group(3)), int(day)).date()
                    except ValueError:
                        continue
                    if iso < today or (iso, hm) in seen:
                        continue
                    seen.add((iso, hm))
                    out.append(_de_perf(house, title, iso.isoformat(), hm, genre, venue=venue,
                                        url=a["href"] if a else "https://www.bgf.rs/", note=people))
    return out


_RTS_DATE_NUM = re.compile(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)")
_RTS_DATE_EN = re.compile(r"(january|february|march|april|may|june|july|august|september|october|november|december)\s*"
                          r"(\d{1,2})(?:\s*(?:&|and|-|–)\s*(\d{1,2}))?,?\s*(20\d\d)", re.I)


def fetch_rts(house: dict, cfg: dict) -> list[Performance]:
    """Muzička produkcija RTS (symfoniorkester, kör, big band, barnkören Kolibri): kategorin "all concerts" har
    article.post med rubrik (h2) och en rad "28.11.2026. | 20.00 | Sal" eller "DECEMBER 12 & 13, 2026 | 19:00 | Sal".
    Folkmusikorkestern och konserter utanför Belgrad tas inte med."""
    today = today_in(house["tz"])
    out = []
    for page in ("", "page/2/", "page/3/"):
        try:
            soup = _soup("https://mp.rts.rs/en/category/all-concerts/" + page)
        except Exception:
            break
        posts = soup.select("article.post")
        if not posts:
            break
        old = 0
        for art in posts:
            h2, p = art.find("h2"), art.find("p")
            if not h2 or not p:
                continue
            title, info = clean(h2.get_text(" ")), clean(p.get_text(" "))
            parts = [clean(x) for x in re.split(r"[|│]", info)]
            venue = parts[2] if len(parts) > 2 else ""
            tm = re.search(r"(\d{1,2})[:.](\d\d)", parts[1] if len(parts) > 1 else "")
            hm = f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else ""
            dates = []
            m = _RTS_DATE_NUM.search(parts[0])
            if m:
                dates = [(int(m.group(3)), int(m.group(2)), int(m.group(1)))]
            else:
                m = _RTS_DATE_EN.search(parts[0])
                if m:
                    mo = _EN_MON[m.group(1).lower()]
                    dates = [(int(m.group(4)), mo, int(x)) for x in (m.group(2), m.group(3)) if x]
            for y, mo, dd in dates:
                try:
                    iso = datetime(y, mo, dd).date()
                except ValueError:
                    continue
                if iso < today:
                    old += 1
                    continue
                if re.search(r"folk|narodn", title, re.I) or _RS_AWAY.search(venue):
                    continue
                out.append(_de_perf(house, title, iso.isoformat(), hm, venue=venue, url=h2.find("a")["href"]))
        if old >= len(posts):
            break
    return out


# --- Kroatien, Slovenien, Bosnien och Hercegovina, Nordmakedonien ---
_HR_MON = {m: i for i, m in enumerate(["siječnja", "veljače", "ožujka", "travnja", "svibnja", "lipnja", "srpnja",
                                       "kolovoza", "rujna", "listopada", "studenoga", "prosinca"], 1)}
_HR_MON.update({"studenog": 11, "sijecnja": 1, "veljace": 2, "ozujka": 3})
_SL_MON = {"jan": 1, "feb": 2, "febr": 2, "mar": 3, "apr": 4, "maj": 5, "jun": 6, "junij": 6, "jul": 7, "julij": 7,
           "avg": 8, "avgust": 8, "sep": 9, "sept": 9, "okt": 10, "nov": 11, "dec": 12, "januar": 1, "februar": 2,
           "marec": 3, "april": 4, "september": 9, "oktober": 10, "november": 11, "december": 12}
_BS_MON = {m: i for i, m in enumerate(["januar", "februar", "mart", "april", "maj", "juni", "juli", "august",
                                       "septembar", "oktobar", "novembar", "decembar"], 1)}
_BS_MON.update({"juna": 6, "jula": 7, "augusta": 8, "decembra": 12, "novembra": 11, "oktobra": 10, "januara": 1,
                "februara": 2, "marta": 3, "aprila": 4, "maja": 5, "septembra": 9})
_MK_MON = {m: i for i, m in enumerate(["јануари", "февруари", "март", "април", "мај", "јуни", "јули", "август",
                                       "септември", "октомври", "ноември", "декември"], 1)}


def _next_year_date(today, mon: int, day: int):
    """Datum utan år: i år, eller nästa år om det redan har varit (mer än en månad sedan)."""
    try:
        d = datetime(today.year, mon, day).date()
        return d if d >= today - timedelta(days=31) else datetime(today.year + 1, mon, day).date()
    except ValueError:
        return None


_LIS_HALLS = re.compile(r"velika dvorana|mala dvorana|predvorj|otvorena pozornica|galerija velike|lisinsk", re.I)


def fetch_lisinski(house: dict, cfg: dict) -> list[Performance]:
    """Koncertna dvorana Vatroslava Lisinskog (Zagreb): /hr/dogadanja/?page=N listar alla evenemang i en tabell
    (td.date_location med "01." + "prosinca 2026." + "Utorak u 20:00 sati" + sal, h2.title, arrangör). Här spelar
    bl.a. Zagrebačka filharmonija och HRT:s symfoniorkester. Evenemang utanför huset (Wien, kyrkor) tas inte med;
    pop, folkdans och balett sorteras bort av filtret (strict)."""
    today = today_in(house["tz"])
    out, seen = [], set()
    for page in range(1, 40):
        soup = _soup(f"https://www.lisinski.hr/hr/dogadanja/?page={page}&keyword=&date_start=&date_end=&category=&hall=")
        rows = [tr for tr in soup.select("tr") if tr.select_one("td.date_location .day")]
        new = 0
        for tr in rows:
            day = clean(tr.select_one(".day").get_text()).rstrip(".")
            my = clean(tr.select_one(".month_year").get_text() if tr.select_one(".month_year") else "")
            m = re.match(r"([a-zčćšžđ]+)\s+(20\d\d)", my, re.I)
            h2 = tr.select_one("h2.title")
            if not m or not day.isdigit() or not h2 or m.group(1).lower() not in _HR_MON:
                continue
            d = datetime(int(m.group(2)), _HR_MON[m.group(1).lower()], int(day)).date()
            when = clean(tr.select_one(".when").get_text()) if tr.select_one(".when") else ""
            tm = re.search(r"(\d{1,2})[:.](\d\d)", when)
            hm = f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else ""
            hall = clean(tr.select_one(".where").get_text()) if tr.select_one(".where") else ""
            for br in h2.find_all("br"):
                br.replace_with(" – ")
            title = re.sub(r"\s*–\s*$", "", re.sub(r"(\s*–\s*)+", " – ", clean(h2.get_text(" "))))
            a = h2.find("a")
            key = (d, hm, title)
            if key in seen:
                continue
            seen.add(key)
            new += 1
            if d < today or (hall and not _LIS_HALLS.search(hall)):
                continue
            org = clean(tr.select_one(".organizer").get_text()) if tr.select_one(".organizer") else ""
            out.append(_de_perf(house, title, d.isoformat(), hm, venue=hall,
                                url=urljoin("https://www.lisinski.hr/", a["href"]) if a else "https://www.lisinski.hr/hr/dogadanja/",
                                note=org))
        if not rows or not new:
            break
    return out


def fetch_hgz(house: dict, cfg: dict) -> list[Performance]:
    """Hrvatski glazbeni zavod (Zagreb): kalendersidan har hela årets program som JSON i
    textarea#hgz-calendar-list-config (date, time, title, text = cykel, location = sal). Cykel-samlingar
    (multievent) hoppas över; varje konsert finns också för sig."""
    today = today_in(house["tz"])
    soup = _soup("https://glazbeni.hr/kalendar/")
    ta = soup.find("textarea", id="hgz-calendar-list-config")
    if not ta:
        return []

    def walk(o):
        if isinstance(o, dict):
            if o.get("postType") == "mk_event":
                yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    out, seen = [], set()
    for e in walk(json.loads(ta.string or "{}")):
        d = e.get("date") or ""
        if not re.match(r"20\d\d-\d\d-\d\d$", d) or d < today.isoformat() or e.get("id") in seen:
            continue
        seen.add(e.get("id"))
        out.append(_de_perf(house, BeautifulSoup(e.get("title") or "", "lxml").get_text(" "), d, e.get("time") or "",
                            venue=re.sub(r"^HGZ:\s*", "", e.get("location") or "").replace("Velika dvorana. I. kat", "Velika dvorana, I. kat"),
                            url=e.get("url") or "https://glazbeni.hr/kalendar/", note=e.get("text") or ""))
    return out


def fetch_slo_filharmonija(house: dict, cfg: dict) -> list[Performance]:
    """Slovenska filharmonija (Ljubljana): /koncerti-slovenske-filharmonije/ har kort (article.image-text-card och
    article.event-card) med ett eller flera "10. december 2026" + "19.30", rubrik, medverkande och abonnemang
    ("FKK 26/27"). FKK, SMS och nyårskonserten spelas i Cankarjev doms Gallusova dvorana, resten i filharmonins sal."""
    today = today_in(house["tz"])
    soup = _soup("https://filharmonija.si/koncerti-slovenske-filharmonije/")
    out, seen = [], set()
    for card in soup.select("article.image-text-card, article.event-card"):
        a = card.find("a", href=re.compile(r"filharmonija\.si/koncert/"))
        lines = [clean(x) for x in card.get_text("\n").split("\n") if clean(x)]
        if not a or not lines:
            continue
        when, rest = [], []
        for i, ln in enumerate(lines):
            m = re.match(r"(\d{1,2})\.\s*([a-zčšž]+)\s+(20\d\d)$", ln, re.I)
            if m and m.group(2).lower() in _SL_MON:
                tm = re.match(r"(\d{1,2})[.:](\d\d)$", lines[i + 1]) if i + 1 < len(lines) else None
                when.append((datetime(int(m.group(3)), _SL_MON[m.group(2).lower()], int(m.group(1))).date(),
                             f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else ""))
            elif not re.match(r"\d{1,2}[.:]\d\d$", ln):
                rest.append(ln)
        h2 = card.find("h2")
        title = clean(h2.get_text(" ")) if h2 else (rest[0] if rest else "")
        note = " · ".join(x for x in rest if x not in (title, "nakup"))
        venue = "Cankarjev dom, Gallusova dvorana" if re.search(r"\bFKK\b|\bSMS\b|novoletni", f"{note} {title} {a['href']}", re.I) \
            else "Slovenska filharmonija"
        for d, hm in when:
            if d < today or (a["href"], d, hm) in seen:
                continue
            seen.add((a["href"], d, hm))
            out.append(_de_perf(house, title, d.isoformat(), hm, venue=venue, url=a["href"], note=note,
                                status="utsalt" if re.search(r"razprodan", note, re.I) else ""))
    return out


_CD_LINE = re.compile(r"(\d{1,2})\.\s*(?:(in|-|–)\s*(\d{1,2})\.\s*)?([a-zčšž]+)\.?,?\s*(20\d\d)?(.*)", re.I)


def fetch_cankarjev_dom(house: dict, cfg: dict) -> list[Performance]:
    """Cankarjev dom (Ljubljana): /kultura/glasba/ listar musikprogrammet som kort (.singleThumb) med datum utan år
    ("14. maj," / "10. in 11. dec. 2026 ob 19.30" / "27. dec. 13:30 in 17:00") och rubrik; detaljsidan har tiden
    ("14. maj 19:30") och serien (Zlati abonma, Kromatika, Jazz …), som används av filtret (strict). Slovenska
    filharmonijas konserter här (FKK, SMS, nyårskonserten) kommer med från filharmonins egen sida."""
    today = today_in(house["tz"])
    soup = _soup("https://www.cd-cc.si/kultura/glasba/")
    out, seen = [], set()
    for c in soup.select(".singleThumb"):
        h3, dt = c.select_one("h3"), c.select_one(".date")
        a = h3.find("a") if h3 else None
        if not a or not dt:
            continue
        title = clean(h3.get_text(" "))
        url = urljoin("https://www.cd-cc.si/", a["href"])
        if url in seen:
            continue
        seen.add(url)
        dates = []
        for ln in [clean(x) for x in dt.get_text("\n").split("\n") if clean(x)]:
            m = _CD_LINE.match(ln)
            if not m or m.group(4).lower() not in _SL_MON:
                continue
            mon, d1 = _SL_MON[m.group(4).lower()], int(m.group(1))
            days = [d1] if not m.group(2) else ([d1, int(m.group(3))] if m.group(2) == "in" else list(range(d1, int(m.group(3)) + 1)))
            times = [f"{int(h):02d}:{mi}" for h, mi in re.findall(r"(\d{1,2})[:.](\d\d)", m.group(6) or "")]
            for dd in days:
                d = datetime(int(m.group(5)), mon, dd).date() if m.group(5) else _next_year_date(today, mon, dd)
                if d:
                    dates += [(d, t) for t in (times or [""])]
        dates = [x for x in dict.fromkeys(dates) if x[0] >= today]
        if not dates:
            continue
        try:
            ds = _soup(url)
        except Exception:
            ds = None
        head, series = "", ""
        if ds:
            for x in ds(["script", "style", "nav", "header", "footer"]):
                x.decompose()
            body = [clean(x) for x in (ds.body or ds).get_text("\n").split("\n") if clean(x)]
            try:
                i = body.index("Glasba")
                series = body[i + 1] if i + 1 < len(body) and not re.match(r"\d", body[i + 1]) else ""
                head = " ".join(body[i:i + 40])
            except ValueError:
                head = " ".join(body[:60])
        det = {}
        for dd, mo, h, mi in re.findall(r"(\d{1,2})\.\s*([a-zčšž]+)\.?\s+(\d{1,2}):(\d\d)", head, re.I):
            if mo.lower() in _SL_MON:
                det.setdefault((_SL_MON[mo.lower()], int(dd)), f"{int(h):02d}:{mi}")
        first = next(iter(det.values()), "")
        for d, t in dates:
            hm = t or det.get((d.month, d.day), first)
            out.append(_de_perf(house, title, d.isoformat(), hm, venue="Cankarjev dom", url=url,
                                note=f"{series} {head[:250]}"))
    return out


def fetch_saph(house: dict, cfg: dict) -> list[Performance]:
    """Sarajevska filharmonija: startsidan och säsongssidorna (/koncertna-sezona-ÅÅÅÅ-ÅÅÅÅ/) har block med rubrik,
    "Datum: 31. decembar 2026." eller "12.09.2025.", "Vrijeme: 19:30 sati" och dirigent/solister. Säsongssidornas
    flikar Opere och Baleti (Nationalteatern) tas inte med."""
    today = today_in(house["tz"])
    first = today.year if today.month >= 7 else today.year - 1
    urls = ["https://saph.ba/"] + [f"https://saph.ba/koncertna-sezona-{y}-{y + 1}/" for y in (first, first + 1)]
    out, seen = [], set()
    for u in urls:
        try:
            soup = _soup(u)
        except Exception:
            continue
        for x in soup(["script", "style", "nav", "header", "footer"]):
            x.decompose()
        lines = [clean(x) for x in (soup.body or soup).get_text("\n").split("\n") if clean(x)]
        section = ""
        for i, ln in enumerate(lines):
            if ln in ("Koncertna sezona", "Opere", "Baleti", "Off programi"):
                section = ln
                continue
            if ln != "Datum:" and not ln.startswith("Datum:"):
                continue
            if section in ("Opere", "Baleti"):
                continue
            dtxt = ln[6:].strip() or (lines[i + 1] if i + 1 < len(lines) else "")
            m = re.search(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)", dtxt)
            if m:
                d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
            else:
                m = re.search(r"(\d{1,2})\.\s*([a-zčćšž]+)\s+(20\d\d)", dtxt, re.I)
                if not m or m.group(2).lower() not in _BS_MON:
                    continue
                d = datetime(int(m.group(3)), _BS_MON[m.group(2).lower()], int(m.group(1))).date()
            j = i - 1
            while j >= 0 and re.match(r"(Solist|Dirigent|Vrijeme|Datum|\d)", lines[j]):
                j -= 1
            title = lines[j] if j >= 0 else ""
            k = next((n for n in range(i, min(i + 6, len(lines))) if lines[n].startswith("Vrijeme")), None)
            tm = re.search(r"(\d{1,2})(?:[:.](\d\d))?\s*sat", " ".join(lines[k:k + 2])) if k is not None else None
            hm = f"{int(tm.group(1)):02d}:{tm.group(2) or '00'}" if tm else ""
            people = " ".join(lines[i + 1:i + 8]).split("VIŠE INFORMACIJA")[0]
            if d < today or (d, hm) in seen or not title:
                continue
            seen.add((d, hm))
            out.append(_de_perf(house, title, d.isoformat(), hm, venue="",
                                url=u, note=people))
    return out


def fetch_mk_filharmonija(house: dict, cfg: dict) -> list[Performance]:
    """Национална филхармонија (Скопје): WordPress-REST:s posttyp events ger de senaste evenemangen; detaljsidan
    har "26 Ноември" + "20:00 часот" + "Сезона 2026/2027" (året räknas ur säsongen)."""
    today = today_in(house["tz"])
    evs = get_json("https://www.filharmonija.mk/wp-json/wp/v2/events?per_page=40&_fields=link,title,modified")
    out = []
    for e in evs:
        try:
            soup = _soup(e["link"])
        except Exception:
            continue
        box = next((d for d in soup.find_all("div", class_=re.compile(r"\bdate\b")) if d.find("h5")), None)
        if not box:
            continue
        hs = [clean(x.get_text(" ")) for x in box.find_all(["h5", "h6"])]
        m = re.match(r"(\d{1,2})\s+([А-Яа-яЃѓЌќЉљЊњЏџЈјЅѕ]+)(?:\s+(20\d\d))?", hs[0])
        if not m or m.group(2).lower() not in _MK_MON:
            continue
        mon = _MK_MON[m.group(2).lower()]
        season = next((re.search(r"(20\d\d)\s*/\s*(20\d\d)", x) for x in hs if re.search(r"20\d\d\s*/\s*20\d\d", x)), None)
        if m.group(3):
            y = int(m.group(3))
        elif season:
            y = int(season.group(1)) if mon >= 8 else int(season.group(2))
        else:
            dd = _next_year_date(today, mon, int(m.group(1)))
            y = dd.year if dd else today.year
        try:
            d = datetime(y, mon, int(m.group(1))).date()
        except ValueError:
            continue
        tm = next((re.search(r"(\d{1,2})[:.](\d\d)", x) for x in hs[1:] if re.search(r"\d{1,2}[:.]\d\d", x)), None)
        if d < today:
            continue
        out.append(_de_perf(house, BeautifulSoup(e["title"]["rendered"], "lxml").get_text(" "), d.isoformat(),
                            f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "", venue="", url=e["link"]))
    return out


# --- Slovakien ---
_SK_MON = {m: i for i, m in enumerate(["január", "február", "marec", "apríl", "máj", "jún", "júl", "august",
                                       "september", "október", "november", "december"], 1)}
_SK_MON.update({"januára": 1, "februára": 2, "marca": 3, "apríla": 4, "mája": 5, "júna": 6, "júla": 7, "augusta": 8,
                "septembra": 9, "októbra": 10, "novembra": 11, "decembra": 12})


def fetch_sf_reduta(house: dict, cfg: dict) -> list[Performance]:
    """Slovenská filharmónia (Reduta, Bratislava): /koncerty?page=N har div.event med rubrik (a), sal, "4. december
    2026, 19:00" och "Telesá … Udalosti … abonnemang". Turnéer (Zájazdy) och skolföreställningar ("pre žiakov")
    tas inte med, inte heller konserter utanför Reduta."""
    today = today_in(house["tz"])
    out, seen = [], set()
    for page in range(0, 25):
        soup = _soup(f"https://www.filharmonia.sk/koncerty?page={page}")
        evs = soup.select("div.event")
        new = 0
        for ev in evs:
            head = ev.select_one(".event-heading")
            a = head.find("a") if head else None
            info = ev.select_one(".event-info")
            if not a or not info:
                continue
            ps = [clean(p.get_text(" ")) for p in info.find_all("p")]
            m = re.search(r"(\d{1,2})\.\s*([a-záäčďéíĺľňóôŕšťúýž]+)\s+(20\d\d)(?:,\s*(\d{1,2}):(\d\d))?", ps[0] if ps else "", re.I)
            if not m or m.group(2).lower() not in _SK_MON:
                continue
            d = datetime(int(m.group(3)), _SK_MON[m.group(2).lower()], int(m.group(1))).date()
            hm = f"{int(m.group(4)):02d}:{m.group(5)}" if m.group(4) else ""
            hp = head.find("p")
            lines = [clean(x) for x in (hp.get_text("\n") if hp else "").split("\n") if clean(x)]
            venue = lines[0] if lines else ""
            meta = " ".join(ps[2:])
            title = clean(a.get_text(" "))
            key = (a["href"], d, hm)
            if key in seen:
                continue
            seen.add(key)
            new += 1
            if d < today or re.search(r"zájazd", meta, re.I) or re.search(r"pre žiakov|pre školy", " ".join(lines), re.I):
                continue
            if venue and not re.search(r"slovenskej filharmónie|malá sála sf|reduta|koncertná sieň", venue, re.I):
                continue
            telesa = re.sub(r"^Telesá\s*", "", meta).split("Udalosti")[0]
            genre = classify(title) or ("Recital" if re.search(r"piesňový večer|recitál", title, re.I) else
                                        "Orkester" if re.search(r"filharmónia|orchester", telesa, re.I) else
                                        "Kör & vokal" if re.search(r"zbor", telesa, re.I) else
                                        "Kammarmusik" if re.search(r"komorn|ensemble|kvartet", telesa, re.I) else "")
            out.append(_de_perf(house, title, d.isoformat(), hm, genre, venue=venue,
                                url=urljoin("https://www.filharmonia.sk/", a["href"]),
                                note=re.sub(r"^Telesá\s*", "", meta)))
        if not evs or not new:
            break
    return out


def fetch_sosr(house: dict, cfg: dict) -> list[Performance]:
    """Symfonický orchester Slovenského rozhlasu: /sk/koncerty har article.article med rubrik (h2), "10.12.2026,
    19:00" och sal. Abonnemangskonserterna heter bara "4. koncert 98. sezóny SOSR", så detaljsidans första
    medverkande (ÚČINKUJÚ, oftast dirigenten) läggs till. Offentliga generalrepetitioner tas inte med."""
    today = today_in(house["tz"])
    soup = _soup("https://sosr.stvr.sk/sk/koncerty")
    out = []
    for art in soup.select("article.article"):
        h2, dt = art.select_one("h2"), art.select_one(".article__date")
        a = h2.find("a") if h2 else None
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(20\d\d),?\s*(\d{1,2}):(\d\d)?", dt.get_text(" ") if dt else "")
        if not a or not m:
            continue
        d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        title = clean(h2.get_text(" "))
        if d < today or re.search(r"generálka", title, re.I):
            continue
        desc = clean(art.select_one(".article__desc").get_text(" ")) if art.select_one(".article__desc") else ""
        venue = desc.split(" - ", 1)[1] if " - " in desc else ""
        url = urljoin("https://sosr.stvr.sk/", a["href"])
        note = ""
        try:
            ds = _soup(url)
            body = [clean(x) for x in (ds.select_one(".article-view__content") or ds).get_text("\n").split("\n") if clean(x)]
            if "ÚČINKUJÚ" in body:
                i = body.index("ÚČINKUJÚ")
                who = body[i + 1] if i + 1 < len(body) else ""
                if re.match(r"\d+\. koncert", title) and who:
                    title = f"{title} – {re.sub(r'\s*\(.*?\)', '', who)}"
                note = " ".join(body[:i + 12])
        except Exception:
            pass
        out.append(_de_perf(house, title, d.isoformat(), f"{int(m.group(4)):02d}:{m.group(5) or '00'}", venue=venue,
                            url=url, note=note))
    return out


def fetch_sfk(house: dict, cfg: dict) -> list[Performance]:
    """Štátna filharmónia Košice: /kalendar-podujati har article med rubrik (h4.event-title), kategori, datum
    "03.12.2026", plats (Dom umenia) och tid. Konserter utomlands och utanför Dom umenia tas inte med."""
    today = today_in(house["tz"])
    soup = _soup("https://www.sfk.sk/kalendar-podujati")
    out, seen = [], set()
    for art in soup.select("div.event-listing article"):
        h4 = art.select_one(".event-title")
        a = h4.find("a") if h4 else None
        g = lambda c: clean(art.select_one(c).get_text(" ")) if art.select_one(c) else ""  # noqa: E731
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)", g(".event-date"))
        if not a or not m:
            continue
        d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        tm = re.search(r"(\d{1,2}):(\d\d)", g(".event-start-time"))
        hm = f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else ""
        venue, cat = g(".event-location"), g(".event-category")
        title = re.sub(r"\s*-+\s*vypredané\s*$", "", clean(h4.get_text(" ")), flags=re.I)
        if d < today or (venue and not re.search(r"dom(u)? umenia", venue, re.I)) or re.search(r"zahranič", cat, re.I) \
                or (hm and hm < "12:00"):  # förmiddagsföreställningar för skolor
            continue
        if (title, d, hm) in seen:
            continue
        seen.add((title, d, hm))
        out.append(_de_perf(house, title, d.isoformat(), hm, venue=venue, url=urljoin("https://www.sfk.sk/", a["href"]),
                            note=f"{cat} {g('.event-description')[:250]}",
                            status="utsalt" if re.search(r"vypredan", a["href"] + h4.get_text(), re.I) else ""))
    return out


# --- Spanien ---
_ES_MON = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                       "septiembre", "octubre", "noviembre", "diciembre"], 1)}
_ES_MON.update({m[:3]: i for m, i in list(_ES_MON.items())})
_ES_MON.update({"set": 9, "sept": 9, "setiembre": 9, "des": 12, "gen": 1, "xan": 1, "abe": 12})


def _es_hm(text: str) -> str:
    m = re.search(r"(\d{1,2})[:.](\d\d)\s*h?", text or "")
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    m = re.search(r"\b(\d{1,2})\s*(PM|AM)\b", text or "", re.I)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(2).upper() == "PM" else 0)
        return f"{h:02d}:00"
    return ""


def fetch_palau_valencia(house: dict, cfg: dict) -> list[Performance]:
    """Palau de la Música de València: /programacio-i-vendes/ har div.card med "Fecha: 01/12/2026", "Hora: 19:30"
    och rubriken på tre språk (h5 > span.es används), samt cykeln ovanför."""
    today = today_in(house["tz"])
    soup = _soup("https://palauvalencia.com/programacio-i-vendes/")
    out, seen = [], set()
    for card in soup.select("div.card"):
        a = card.find("a", href=re.compile(r"palauvalencia\.com/event"))
        h5 = card.select_one("h5.event-title")
        txt = card.get_text(" ")
        m = re.search(r"(\d{1,2})/(\d{1,2})/(20\d\d)", txt)
        if not a or not h5 or not m:
            continue
        d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        es = h5.select_one("span.es") or h5
        lines = [clean(x) for x in es.get_text("\n").split("\n") if clean(x)]
        title = " – ".join(lines[:2]) if len(lines) > 1 and len(" – ".join(lines[:2])) < 140 else (lines[0] if lines else "")
        hm = _es_hm(txt[m.end():m.end() + 60])
        if d < today or not title or (title, d, hm) in seen:
            continue
        seen.add((title, d, hm))
        out.append(_de_perf(house, title, d.isoformat(), hm, url=a["href"].replace("&amp;", "&"), note=" ".join(lines[2:])))
    return out


def fetch_bos(house: dict, cfg: dict) -> list[Performance]:
    """Bilbao Orkestra Sinfonikoa (Palacio Euskalduna): /conciertos-bos/ har li.item med dagar "03 - 04", månad,
    år, rubrik (h3), "Lugar: Palacio Euskalduna" och kategori (sinfonico, camara, didactico, extraordinario, gira).
    Turnéer, ABAO:s operaföreställningar och konserter utanför Euskalduna tas inte med; tiden finns inte i listan."""
    today = today_in(house["tz"])
    soup = _soup("https://www.bilbaorkestra.eus/conciertos-bos/")
    out = []
    for li in soup.select("ul.conciertos li.item"):
        h3 = li.find("h3")
        a = h3.find("a") if h3 else None
        dia, mes, anyo = (clean(li.select_one(c).get_text()) if li.select_one(c) else "" for c in (".dia", ".mes", ".anyo"))
        place = clean(li.select_one("p.text-small").get_text(" ")) if li.select_one("p.text-small") else ""
        classes = " ".join(li.get("class", []))
        mo = _ES_MON.get(mes.lower()[:3])
        if not a or not mo or not anyo.isdigit() or "gira" in classes or "abao.org" in str(li):
            continue
        if place and not re.search(r"euskalduna", place, re.I):
            continue
        genre = "Kammarmusik" if "camara" in classes else "Barn & familj" if "didactico" in classes else ""
        for day in re.findall(r"\d{1,2}", dia):
            try:
                d = datetime(int(anyo), mo, int(day)).date()
            except ValueError:
                continue
            if d >= today:
                out.append(_de_perf(house, clean(a.get_text(" ")), d.isoformat(), "", genre, venue="Palacio Euskalduna",
                                    url=a["href"], note=clean(li.select_one(".resumen").get_text(" "))[:250] if li.select_one(".resumen") else ""))
    return out


def fetch_rfg(house: dict, cfg: dict) -> list[Performance]:
    """Real Filharmonía de Galicia (Auditorio de Galicia, Santiago): /gl/programacion/ har div.contenido_programacion
    med rubrik (b), sal, "03-12-2026" och "Hora: 20:00 h". Bara konserter i Auditorio de Galicia tas med."""
    today = today_in(house["tz"])
    soup = _soup("https://www.rfgalicia.org/gl/programacion/")
    out = []
    for box in soup.select("div.contenido_programacion"):
        lines = [clean(x) for x in box.get_text("\n").split("\n") if clean(x)]
        m = re.search(r"(\d{1,2})-(\d{1,2})-(20\d\d)", " ".join(lines))
        if not m or not lines:
            continue
        venue = next((x for x in lines[1:] if not re.match(r"\d|Hora|Prezo|MERCAR|ENTRADAS", x)), "")
        if not re.search(r"auditorio de galicia", venue, re.I):
            continue
        d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        if d < today:
            continue
        post = box.find_previous("a", href=re.compile(r"rfgalicia\.org/\?p=\d+"))
        out.append(_de_perf(house, lines[0], d.isoformat(), _es_hm(" ".join(x for x in lines if x.startswith("Hora"))),
                            venue=venue, url=post["href"] if post else "https://www.rfgalicia.org/gl/programacion/"))
    return out


def fetch_osg(house: dict, cfg: dict) -> list[Performance]:
    """Orquesta Sinfónica de Galicia: startsidans "Próximos eventos" (a.item med sal, h3 och "04/12/2026, 20:00 h.")
    och kalendersidan /calendario/ om den finns. Bara konserter i A Coruña (Palacio de la Ópera m.fl.) tas med."""
    today = today_in(house["tz"])
    out, seen = [], set()
    for url in ("https://www.sinfonicadegalicia.com/", "https://www.sinfonicadegalicia.com/calendario/"):
        try:
            soup = _soup(url)
        except Exception:
            continue
        for a in soup.select("a.item"):
            h3, tm, sp = a.find("h3"), a.find("time"), a.select_one(".inf__txt span")
            m = re.search(r"(\d{1,2})/(\d{1,2})/(20\d\d)", tm.get_text() if tm else "")
            if not h3 or not m:
                continue
            venue = clean(sp.get_text(" ")) if sp else ""
            if venue and not re.search(r"coruña", venue, re.I):
                continue
            d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
            hm = _es_hm(tm.get_text()[m.end() - m.start():])
            key = (a.get("href"), d, hm)
            if d < today or key in seen:
                continue
            seen.add(key)
            title = re.sub(r"^Abono\s+[A-Z]\d+\s*-\s*", "", clean(h3.get_text(" ")), flags=re.I)
            out.append(_de_perf(house, title, d.isoformat(), hm, venue=re.sub(r",\s*A Coruña$", "", venue),
                                url=a.get("href") or url))
    return out


def fetch_kursaal(house: dict, cfg: dict) -> list[Performance]:
    """Kursaal (Donostia/San Sebastián): /es/agenda/ har div.snippet_nuevo med "03 dic", rubrik, "jueves 03 de
    diciembre / 19:30". Kongresser och möten (Kursaal Reuniones) och pop sorteras bort (strict)."""
    today = today_in(house["tz"])
    soup = _soup("https://www.kursaal.eus/es/agenda/")
    out, seen = [], set()
    for it in soup.select("div.snippet_nuevo"):
        a = it.select_one("h2 a") or it.find("a")
        lines = [clean(x) for x in it.get_text("\n").split("\n") if clean(x)]
        txt = " ".join(lines)
        m = re.search(r"(\d{1,2})\s+de\s+([a-zé]+)", txt, re.I)
        if not a or not m or (m.group(2).lower() not in _ES_MON):
            continue
        d = _next_year_date(today, _ES_MON[m.group(2).lower()], int(m.group(1)))
        hm = _es_hm(txt[m.end():])
        title = clean(a.get_text(" "))
        if not d or d < today or (title, d, hm) in seen or re.search(r"\d{1,2}:\d\d\s*-\s*\d{1,2}:\d\d", txt):
            continue  # "09:15 - 13:00": kongresser
        seen.add((title, d, hm))
        out.append(_de_perf(house, title, d.isoformat(), hm, venue="Auditorio Kursaal", url=a["href"],
                            note=" ".join(it.get("class", []))))
    return out


def fetch_zaragoza(house: dict, cfg: dict) -> list[Performance]:
    """Auditorio de Zaragoza: /agenda/conciertos/ har kort (.qode-news-item) med kategori och rubrik; datum och tid
    står i samma kolumn: "Lunes, 30 de noviembre de 2026, 19:30H" / "8 de diciembre de 2026, 19:30H"."""
    today = today_in(house["tz"])
    soup = _soup("https://auditoriozaragoza.com/agenda/conciertos/")
    out, seen = [], set()
    for it in soup.select(".qode-news-item"):
        col = it.parent
        a = it.select_one("h4 a")
        txt = " ".join(clean(x) for x in col.get_text("\n").split("\n") if clean(x))
        m = re.search(r"(\d{1,2})\s+(?:de\s+)?([a-zé]+)(?:\s+de)?\s+(20\d\d)?", txt[len(a.get_text()) if a else 0:], re.I)
        if not a or not m or m.group(2).lower() not in _ES_MON:
            continue
        mo, day = _ES_MON[m.group(2).lower()], int(m.group(1))
        d = datetime(int(m.group(3)), mo, day).date() if m.group(3) else _next_year_date(today, mo, day)
        hm = _es_hm(txt.split(m.group(0), 1)[-1])
        title = clean(a.get_text(" "))
        if not d or d < today or (title, d) in seen:
            continue
        seen.add((title, d))
        out.append(_de_perf(house, title, d.isoformat(), hm, url=a["href"]))
    return out


def fetch_cafe_central(house: dict, cfg: dict) -> list[Performance]:
    """Café Central (Madrid): /programacion/ har div.event-item med data-event-date/data-end-date (residens över
    flera dagar), rubrik (h2), medverkande, tider ("8PM & 10PM") och scen (Café Central / Café Central Ateneo).
    Varje dag och tid blir en föreställning."""
    today = today_in(house["tz"])
    soup = _soup("https://cafecentralmadrid.com/programacion/")
    out, seen = [], set()
    for ev in soup.select("div.event-item[data-event-date]"):
        h2 = ev.find("h2")
        a = ev.find("a", href=True)
        try:
            d0 = datetime.strptime(ev["data-event-date"], "%Y-%m-%d").date()
            d1 = datetime.strptime(ev.get("data-end-date") or ev["data-event-date"], "%Y-%m-%d").date()
        except ValueError:
            continue
        if not h2 or (d1 - d0).days > 14:
            continue
        side = ev.select("div.md\\:w-1\\/4")
        info = clean(side[-1].get_text(" ")) if side else clean(ev.get_text(" "))
        times = [_es_hm(t) for t in re.findall(r"\d{1,2}(?::\d\d)?\s*(?:PM|AM)|\d{1,2}:\d\d", info, re.I)] or [""]
        venue = "Café Central Ateneo" if re.search(r"ateneo", info, re.I) else "Café Central"
        body = ev.select_one(".text-cream")
        note = clean(body.get_text(" "))[:250] if body else ""
        d = d0
        while d <= d1:
            for hm in dict.fromkeys(times):
                if d >= today and (h2.get_text(), d, hm, venue) not in seen:
                    seen.add((h2.get_text(), d, hm, venue))
                    out.append(_de_perf(house, clean(h2.get_text(" ")), d.isoformat(), hm, "Jazz", venue=venue,
                                        url=a["href"] if a else "https://cafecentralmadrid.com/programacion/", note=note))
            d += timedelta(days=1)
    return out


def fetch_baluarte(house: dict, cfg: dict) -> list[Performance]:
    """Baluarte (Pamplona): /es/agenda har div.bal__eventcard med månad och dag (utan år; flerdagars "3 - 31"),
    rubrik (h3) och länk till /es/agenda/evento/…-4-diciembre-2026 (året och dagen tas ur länken när det går).
    Kongresser, utställningar och pop sorteras bort (strict)."""
    today = today_in(house["tz"])
    soup = _soup("https://www.baluarte.com/es/agenda")
    out, seen = [], set()
    for card in soup.select(".bal__eventcard--evento"):
        h3 = card.select_one(".bal__eventcard-title")
        a = card if card.name == "a" and card.get("href") else card.find("a", href=re.compile(r"/agenda/evento/"))
        mon = clean(card.select_one(".bal__eventcard-month").get_text()) if card.select_one(".bal__eventcard-month") else ""
        day = clean(card.select_one(".bal__eventcard-day").get_text()) if card.select_one(".bal__eventcard-day") else ""
        if not h3 or not a or mon.lower()[:3] not in _ES_MON or not re.fullmatch(r"\d{1,2}", day):
            continue  # flerdagarsevenemang (utställningar) har "3 - 31"
        m = re.search(r"-(\d{1,2})-?([a-z]+)-?(20\d\d)$", a["href"].rstrip("/"))
        if m and m.group(2)[:3] in _ES_MON:
            d = datetime(int(m.group(3)), _ES_MON[m.group(2)[:3]], int(m.group(1))).date()
        else:
            d = _next_year_date(today, _ES_MON[mon.lower()[:3]], int(day))
        txt = clean(card.get_text(" "))
        title = clean(h3.get_text(" "))
        if not d or d < today or (title, d) in seen:
            continue
        seen.add((title, d))
        out.append(_de_perf(house, title, d.isoformat(), _es_hm(txt), url=urljoin("https://www.baluarte.com/", a["href"]),
                            note=txt[:250]))
    return out


def fetch_ospa(house: dict, cfg: dict) -> list[Performance]:
    """Orquesta Sinfónica del Principado de Asturias (Auditorio Príncipe Felipe, Oviedo): startsidan länkar
    /event/<slug>/ (en sida per tillfälle; "-2" är oftast Gijón); detaljsidan har .ovaev-event-date "19 de marzo de
    2027", tid och plats. Bara konserter i Oviedo tas med."""
    today = today_in(house["tz"])
    soup = _soup("https://ospa.es/")
    links = list(dict.fromkeys(a["href"] for a in soup.find_all("a", href=re.compile(r"ospa\.es/event/[^/]+/$"))))
    out = []
    for url in links[:60]:
        try:
            ds = _soup(url)
        except Exception:
            continue
        dt = ds.select_one(".ovaev-event-date")
        m = re.search(r"(\d{1,2})\s+de\s+([a-zé]+)\s+de\s+(20\d\d)", dt.get_text(" ") if dt else "", re.I)
        if not m or m.group(2).lower() not in _ES_MON:
            continue
        d = datetime(int(m.group(3)), _ES_MON[m.group(2).lower()], int(m.group(1))).date()
        if d < today:
            continue
        info = " ".join(clean(x.get_text(" ")) for x in ds.select("[class*=ovaev-event-]"))
        if re.search(r"gij[oó]n|avil[eé]s|mieres|langreo", info + url, re.I) and not re.search(r"oviedo|pr[ií]ncipe felipe", info, re.I):
            continue
        h1 = ds.find("h1")
        title = re.sub(r"^ABONO\s+\d+\s*[–-]\s*", "", clean(h1.get_text(" ")) if h1 else "", flags=re.I)
        tm = ds.select_one(".ovaev-event-time")
        out.append(_de_perf(house, title, d.isoformat(), _es_hm(tm.get_text(" ") if tm else info),
                            venue="Auditorio Príncipe Felipe", url=url))
    return out


def fetch_ross(house: dict, cfg: dict) -> list[Performance]:
    """Real Orquesta Sinfónica de Sevilla (Teatro de la Maestranza): startsidan länkar /eventos/<slug>/; detaljsidan
    har "17|18| DIC 2026 |20:00H" och platsen. Bara konserter i Teatro de la Maestranza tas med (skolkonserter i
    andra salar inte)."""
    today = today_in(house["tz"])
    soup = _soup("https://rossevilla.es/")
    links = list(dict.fromkeys(a["href"].split(";")[0] for a in soup.find_all("a", href=re.compile(r"rossevilla\.es/eventos/[^/]+/"))))
    out = []
    for url in links[:40]:
        try:
            ds = _soup(url)
        except Exception:
            continue
        for x in ds(["script", "style", "nav", "header", "footer"]):
            x.decompose()
        txt = " ".join(clean(x) for x in (ds.body or ds).get_text("\n").split("\n") if clean(x))
        m = re.search(r"((?:\d{1,2}\s*[|/]\s*)*\d{1,2})\s*[|/]?\s*([A-Z]{3})\s+(20\d\d)\s*\|?\s*(.{0,40})", txt)
        if not m or m.group(2).lower() not in _ES_MON:
            continue
        rest = txt[m.start():m.end() + 200]
        if not re.search(r"maestranza|manuel garc", rest, re.I):
            continue
        title = clean(txt[:m.start()].split(" | ")[0].replace("Skip to content", ""))
        times = [f"{int(h):02d}:{mi}" for h, mi in re.findall(r"(\d{1,2})[:.](\d\d)", m.group(4))] or [""]
        venue = "Teatro de la Maestranza, Sala Manuel García" if re.search(r"manuel garc", rest, re.I) else "Teatro de la Maestranza"
        for day in re.findall(r"\d{1,2}", m.group(1)):
            try:
                d = datetime(int(m.group(3)), _ES_MON[m.group(2).lower()], int(day)).date()
            except ValueError:
                continue
            if d >= today:
                for hm in times:
                    out.append(_de_perf(house, title, d.isoformat(), hm, venue=venue, url=url))
    return out


# ================================================================ Schweiz

# ---------------------------------------------------------------- Stadtcasino Basel
# /de/programm/veranstaltungen/: div.event med dag/månad (utan år), rubrik h2 och undertitel; konsertsidan har
# "30 / November 2026 / Montag / Beginn 19.30 h / Türöffnung 18.30 h / Musiksaal". Sinfonieorchester Basel och
# Kammerorchester Basel har egna hus och hoppas över här.
_SCB_SKIP = re.compile(r"sinfonieorchester basel|kammerorchester basel|wanderung|führung|apéro|generalversammlung", re.I)


def fetch_stadtcasino_basel(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.stadtcasino-basel.ch"
    soup = _soup(base + "/de/programm/veranstaltungen/")
    skip = re.compile(cfg["skip"], re.I) if cfg.get("skip") else None
    out, seen = [], set()
    for ev in soup.select("div.event"):
        a, h2 = ev.select_one(".col-sm-10 a[href]"), ev.find("h2")
        if not a or not h2 or a["href"] in seen:
            continue
        seen.add(a["href"])
        title = clean(h2.get_text(" "))
        sub = clean(a.find("p").get_text(" ")) if a.find("p") else ""
        if re.fullmatch(r"[\d.]+", title):  # rubriken är bara ett datum: undertiteln är namnet
            title, sub = sub or title, ""
        if _SCB_SKIP.search(f"{title} {sub}") or (skip and skip.search(f"{title} {sub}")):
            continue
        try:
            txt = BeautifulSoup(get_text(urljoin(base, a["href"])), "lxml").get_text("\n")
        except Exception:  # noqa: BLE001
            continue
        txt = re.sub(r"[ \t]+", " ", txt)
        m = re.search(r"\n\s*(\d{1,2})\s*\n\s*([A-Za-zä]+) (20\d\d)\s*\n\s*\w+\s*\n\s*Beginn (\d{1,2})[.:](\d\d) h"
                      r"(?:\s*\n\s*Türöffnung[^\n]*)?\s*\n\s*([^\n]+)", txt)
        if not m or m.group(2).lower() not in _DE_MON:
            continue
        d = f"{m.group(3)}-{_DE_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
        venue = clean(m.group(6))
        if not re.search(r"saal|foyer|lobby", venue, re.I):
            venue = ""
        out.append(_de_perf(house, f"{title} – {sub}" if sub and len(title) < 40 else title, d,
                            f"{int(m.group(4)):02d}:{m.group(5)}", "", venue, urljoin(base, a["href"]), sub))
    return out


# ---------------------------------------------------------------- Konzert und Theater St. Gallen (Tonhalle)
# /programm/kalender/ÅÅÅÅ-MM/: div.performance med kategori (Konzert, Musiktheater, Tanz ...), sal, titel och
# <meta itemprop="startDate">. Bara kategorin Konzert i St. Gallen tas med (inte "On tour").

def fetch_stgallen(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.konzertundtheater.ch"
    t = today_in(house["tz"])
    out, seen = [], set()
    for i in range(12):
        y, mo = t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1
        try:
            soup = _soup(f"{base}/programm/kalender/{y}-{mo:02d}/")
        except Exception:  # noqa: BLE001
            break
        for p in soup.select("div.performance"):
            cat = p.select_one(".performance__category")
            st = p.select_one("meta[itemprop=startDate]")
            a = p.select_one("a.performance__link[href]")
            if not cat or not st or not a or clean(cat.get_text()) != "Konzert" or a["href"] in seen:
                continue
            seen.add(a["href"])
            if re.search(r"on tour", p.get_text(" "), re.I):
                continue
            loc = clean(p.select_one(".performance__location").get_text(" ")) if p.select_one(".performance__location") else ""
            title = clean(p.select_one(".performance__title").get_text(" "))
            sub = clean(p.select_one(".performance__text").get_text(" ")) if p.select_one(".performance__text") else ""
            genre = "Barn & familj" if re.search(r"\bjung\b|kinder|famili", p.get_text(" "), re.I) else ""
            out.append(_de_perf(house, title, st["content"][:10], st["content"][11:16], genre, loc,
                                urljoin(base, a["href"]), sub))
    return out


# ---------------------------------------------------------------- Orchestre de Chambre de Lausanne
# /concerts/: div.masonry-item.type-concert med rubrik, plats ("Salle Métropole - Lausanne"), datum ("18, 19
# décembre 2026 | 14h, 18h") och medverkande. Bara Lausanne; turnéer, Béjart Ballet, Opéra de Lausanne och
# "L'OCL pour tous" (på sjukhus m.m.) hoppas över.

def _fr_dates(s: str) -> list[str]:
    out, year, mon = [], None, None
    for part in reversed(re.split(r",\s*", s)):
        m = re.match(r"(\d{1,2})(?:\s+([a-zéû]+))?(?:\s+(20\d\d))?$", part.strip(), re.I)
        if not m:
            continue
        year = int(m.group(3)) if m.group(3) else year
        mon = _FR_MON.get((m.group(2) or "").lower(), mon)
        if year and mon:
            out.append(f"{year}-{mon:02d}-{int(m.group(1)):02d}")
    return sorted(out)


def fetch_ocl(house: dict, cfg: dict) -> list[Performance]:
    soup = _soup("https://www.ocl.ch/concerts/")
    out = []
    for c in soup.select("div.masonry-item.type-concert"):
        kinds = " ".join(k for k in c.get("class", []) if k.startswith("type_concert-"))
        loc = clean(c.select_one(".location").get_text(" ")) if c.select_one(".location") else ""
        when = clean(c.select_one(".date").get_text(" ")) if c.select_one(".date") else ""
        a = c.find("a", href=True)
        if (not c.h3 or not a or "lausanne" not in loc.lower()
                or re.search(r"tournees|bejart|opera-de-lausanne|pour-tous", kinds)):
            continue
        d_part, _, t_part = when.partition("|")
        times = [f"{int(h):02d}:{mi or '00'}" for h, mi in re.findall(r"(\d{1,2})h(\d\d)?", t_part)] or [""]
        people = [re.sub(r"\s*[–-]\s*[A-Za-zéèô &]+$", "", clean(p.get_text(" "))) for p in c.select(".margin p")]
        people = [p for p in people if p and not re.search(r"réservation", p, re.I)]
        title = clean(c.h3.get_text(" ")) + (" – " + ", ".join(people[:2]) if people else "")
        genre = ("Barn & familj" if re.search(r"decouvertes", kinds) else
                 "Kör & vokal" if re.search(r"chorales", kinds) else "Orkester")
        for d in _fr_dates(d_part):
            for tm in times[:1] if len(times) > 1 and len(_fr_dates(d_part)) > 1 else times:
                out.append(_de_perf(house, title, d, tm, genre, re.sub(r"\s*-\s*Lausanne$", "", loc), a["href"],
                                    kinds.replace("type_concert-", "")))
    return out


# ---------------------------------------------------------------- Bühnen Bern (Casino Bern)
# /spielplan/konzerte/ har teasers för Berner Symphonieorchester och Kammermusik Bern; konsertsidans "Spieldaten"
# listar varje föreställning: "Do / 18.02.2027 / 19:30 / Casino Bern Grosser Saal".

def fetch_buehnen_bern(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.buehnenbern.ch"
    soup = _soup(base + "/spielplan/konzerte/")
    out, seen = [], set()
    for it in soup.select(".cp-play-teaser-item"):
        a, h3 = it.select_one("a.link-box[href]"), it.find("h3")
        if not a or not h3 or a["href"] in seen:
            continue
        seen.add(a["href"])
        div = clean(it.select_one(".division").get_text(" ")) if it.select_one(".division") else ""
        title = clean(h3.get_text(" "))
        try:
            txt = BeautifulSoup(get_text(urljoin(base, a["href"])), "lxml").get_text("\n")
        except Exception:  # noqa: BLE001
            continue
        txt = re.sub(r"[ \t]+", " ", txt)
        i = txt.rfind("Spieldaten")
        block = txt[i:] if i >= 0 else ""
        genre = ("Kammarmusik" if re.search(r"kammermusik", div, re.I) else
                 "Barn & familj" if re.search(r"famil|kinder", div + title, re.I) else
                 "Orkester" if re.search(r"symphonie", div, re.I) else "")
        for m in re.finditer(r"(\d\d)\.(\d\d)\.(20\d\d)\s*\n\s*(\d\d):(\d\d)\s*\n\s*([^\n]+)", block):
            venue = clean(m.group(6))
            if not re.search(r"bern|konsi|casino|zytglogge|münster|kirche", venue, re.I):
                continue
            d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            if int(m.group(4)) < 12 and datetime.strptime(d, "%Y-%m-%d").weekday() < 5:
                continue  # förmiddagar på vardagar: skolkonserter
            out.append(_de_perf(house, title, d, f"{m.group(4)}:{m.group(5)}",
                                genre, venue, urljoin(base, a["href"]), div))
    return out


# ---------------------------------------------------------------- Musikkollegium Winterthur (Stadthaus)
# /programm-tickets/programm: article.event-entry med data-date, data-series och data-genre, rubrik och tid
# "19.30 Uhr". Opera, balett (i Theater Winterthur), uthyrningar, mästarkurser och genrep hoppas över.

def fetch_musikkollegium(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.musikkollegium.ch"
    soup = _soup(base + "/programm-tickets/programm")
    out = []
    for e in soup.select("article.event-entry"):
        series, genre_tag = e.get("data-series", ""), e.get("data-genre", "")
        if re.search(r"oper|ballett|vermietung|masterclass|externe", series) or "generalprobe" in genre_tag:
            continue
        a, h2 = e.select_one("a[href]"), e.find("h2")
        hm = re.search(r"(\d{1,2})[.:](\d\d) Uhr", e.get_text(" "))
        if not a or not h2 or not e.get("data-date"):
            continue
        genre = ("Barn & familj" if re.search(r"famil", series + genre_tag) else
                 "Kammarmusik" if re.search(r"kammermusik|music-for-a-while", series + genre_tag) else
                 "Recital" if re.search(r"rezital", genre_tag) else
                 "Orkester" if re.search(r"abonnement|extrakonzert", series) else
                 "Kammarmusik" if re.search(r"hauskonzert|freikonzert", series) else "")
        out.append(_de_perf(house, h2.get_text(" "), e["data-date"], f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else "",
                            genre, "", urljoin(base, a["href"]), f"{series} {genre_tag}"))
    return out


# ---------------------------------------------------------------- OSI – Orchestra della Svizzera italiana (LAC)
# /en/concerti/tutti-i-concerti/ har konserterna i sidans inbäddade Nuxt-data (script#__NUXT_DATA__, en platt lista
# där värden pekar på index). Varje konsert har date, address, city, stagione och mainArtist. Bara Lugano; turnéer
# och skolkonserter hoppas över.

def _nuxt(html: str) -> list:
    m = re.search(r'<script[^>]+id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else []


def fetch_osi(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.osi.swiss"
    A = _nuxt(get_text(base + "/en/concerti/tutti-i-concerti/"))

    def val(i):
        v = A[i] if isinstance(i, int) and 0 <= i < len(A) else i
        if isinstance(v, list) and v and v[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef"):
            return val(v[1])
        return v

    def name(i):
        v = val(i)
        if isinstance(v, dict):
            return clean(f"{val(v.get('name', '')) or ''} {val(v.get('lastname', '')) or ''}")
        return ""

    out, seen = [], set()
    today = today_in(house["tz"]).isoformat()
    for v in A:
        if not (isinstance(v, dict) and "mainArtist" in v and "date" in v):
            continue
        d, city, season = val(v["date"]), val(v.get("city")), val(v.get("stagione")) or ""
        if not isinstance(d, str) or d[:10] < today or d in seen or city != "Lugano":
            continue
        if re.search(r"tour|school|scuol", str(season), re.I):
            continue
        seen.add(d)
        artist = name(v["mainArtist"])
        title = f"{season}: {artist}" if artist and season else artist or season
        genre = "Barn & familj" if re.search(r"famil|bambin", str(season), re.I) else "Orkester"
        out.append(_de_perf(house, title, d[:10], d[11:16], genre, clean(str(val(v.get("address")) or "")),
                            base + str(val(v.get("link")) or ""), str(season)))
    return out


# ---------------------------------------------------------------- Zürcher Kammerorchester
# /konzerte/: article.noisa_events med dag/månad "01/12" (utan år), sal, rubrik och tid "19:30 - 21:30 Uhr".
# Bara Zürich; "ZKO on Tour" och gästspel i andra städer hoppas över.
_ZKO_KIDS = re.compile(r"purzel|nuggi|krabbel|abc-konzert|kinderkonzert|hereinspaziert", re.I)


def fetch_zko(house: dict, cfg: dict) -> list[Performance]:
    soup = _soup("https://zko.ch/konzerte/")
    today = today_in(house["tz"])
    out = []
    for e in soup.select("article.noisa_events"):
        def t(sel):
            x = e.select_one(sel)
            return clean(x.get_text(" ")) if x else ""
        dm, a = re.match(r"(\d{1,2})/(\d{1,2})", t(".event-date")), e.select_one("a[href]")
        loc, title = t(".event-locations"), t(".grid-title")
        if not dm or not a or re.search(r"on tour", title, re.I) or re.search(r"luzern|chur|opernhaus", loc, re.I):
            continue
        d = _next_year_date(today, int(dm.group(2)), int(dm.group(1)))
        hm = re.search(r"(\d{1,2}):(\d\d)", t(".event-times"))
        if not d:
            continue
        out.append(_de_perf(house, re.sub(r"^ZKO-Festival — ", "", title), d.isoformat(),
                            f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else "",
                            "Barn & familj" if _ZKO_KIDS.search(title) else "", loc, a["href"], t(".event-artists")))
    return out


# ---------------------------------------------------------------- Kammerorchester Basel
# /de/konzerte.html: li.ep_teaser med data-date (ISO) och data-location ("basel" eller turné), rubrik och sal.

def fetch_kob(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.kammerorchesterbasel.ch/"
    soup = _soup(base + "de/konzerte.html")
    out = []
    for li in soup.select("li.ep_teaser[data-date]"):
        title = li.select_one("span.title")
        loc = clean(li.select_one(".location").get_text(" ")) if li.select_one(".location") else ""
        if li.get("data-location") != "basel" or not title or not loc.startswith("Basel"):
            continue
        a = li.select_one("a.hyperlink_txt[href]")
        out.append(_de_perf(house, title.get_text(" "), li["data-date"][:10], li["data-date"][11:16], "Orkester",
                            re.sub(r"^Basel,\s*", "", loc), urljoin(base, a["href"]) if a else house["web"]))
    return out


# ---------------------------------------------------------------- Société de Musique de La Chaux-de-Fonds
# /concerts/: Elementor-kort (div.e-loop-item) med medverkande på egna rader, "6 décembre 2026", "17:00" och sal.

def fetch_musiquecdf(house: dict, cfg: dict) -> list[Performance]:
    soup = _soup("https://musiquecdf.ch/concerts/")
    out, seen = [], set()
    for e in soup.select("div.e-loop-item"):
        a = e.find("a", href=re.compile(r"/concert/"))
        parts = [clean(x) for x in e.get_text("\n").split("\n") if clean(x)]
        i = next((k for k, p in enumerate(parts) if re.match(r"\d{1,2} [a-zéû]+ 20\d\d$", p, re.I)), None)
        if not a or i is None or a["href"] in seen or re.search(r"conférence", " ".join(parts[:i]), re.I):
            continue
        seen.add(a["href"])
        dd, mon, y = parts[i].split()
        if mon.lower() not in _FR_MON:
            continue
        tm = parts[i + 1] if i + 1 < len(parts) and re.match(r"\d{1,2}:\d\d$", parts[i + 1]) else ""
        venue = next((p for p in parts[i + 1:i + 5] if re.search(r"salle|heure bleue|temple", p, re.I)), "")
        names = parts[:i]
        title = " · ".join(names[:3])
        if re.search(r"orph[ée]e aux enfers|heure bleue", title + venue, re.I):
            continue  # iscensatt opera i teatern
        out.append(_de_perf(house, title, f"{y}-{_FR_MON[mon.lower()]:02d}-{int(dd):02d}", tm, "",
                            re.sub(r" de La Chaux-de-Fonds", "", venue), a["href"], " · ".join(names[3:])))
    return out


# ---------------------------------------------------------------- Moods (Zürich)
# Startsidan har hela programmet inbäddat som JSON ("allEvents": [...]) med eventDate, timeStart, name, subtitle,
# eventCategory och filterGenre. Bara konserter (Moods_Konzert) i genren jazz tas med; jam-sessioner hoppas över.

def fetch_moods(house: dict, cfg: dict) -> list[Performance]:
    html = get_text("https://www.moods.club/en")
    i = html.find('"allEvents":[')
    if i < 0:
        return []
    events, _ = json.JSONDecoder().raw_decode(html[i + len('"allEvents":'):])
    out = []
    for e in events:
        if (e.get("eventCategory") != "Moods_Konzert" or "jazz" not in (e.get("filterGenre") or "")
                or "jam" in (e.get("filterSubgenre") or "") or e.get("isCancelled") or not e.get("isVisible", True)):
            continue
        sub = clean(e.get("subtitle"))
        title = clean(e.get("name")) + (f" {sub}" if sub.startswith("«") else "")
        out.append(_de_perf(house, title, e["eventDate"], e.get("timeStart") or "", "Jazz", "",
                            f"https://www.moods.club/en/events/{e.get('slug')}" if e.get("slug") else house["web"],
                            clean(e.get("eventStyle")), "utsalt" if e.get("isSoldOut") else ""))
    return out


# ---------------------------------------------------------------- bird's eye jazz club (Basel)
# /index.php?p=events: div#eventDetailNNNN med rubrik och "Fr und Sa, 20:30 Uhr"; datumet ("04. + 05.12.2026")
# står i dela-länkens ämnesrad (mailto:?Subject=Titel | bird's eye … | datum). Jam-sessioner hoppas över.

def fetch_birdseye(house: dict, cfg: dict) -> list[Performance]:
    from urllib.parse import unquote
    base = "https://www.birdseye.ch/"
    soup = _soup(base + "index.php?p=events&l=de")
    out = []
    for det in soup.select("div[id^=eventDetail]"):
        h2 = det.find("h2")
        mail = det.find("a", href=re.compile(r"^mailto:\?Subject="))
        if not h2 or not mail:
            continue
        title = clean(h2.get_text(" "))
        if re.search(r"\bjam\b|\bset\b", title, re.I):
            continue
        subj = unquote(re.search(r"Subject=([^&]*)", mail["href"]).group(1))
        dm = re.search(r"((?:\d{1,2}\.\s*\+?\s*)+)(\d{1,2})\.(20\d\d)\s*$", subj)
        hm = re.search(r"(\d{1,2}):(\d\d) Uhr", det.get_text(" "))
        if not dm:
            continue
        ev_id = det["id"].replace("eventDetail", "")
        for dd in re.findall(r"\d{1,2}", dm.group(1)):
            out.append(_de_perf(house, title, f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dd):02d}",
                                f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else "", "Jazz", "",
                                f"{base}index.php?EventID={ev_id}&l=de"))
    return out


# ---------------------------------------------------------------- Marians Jazzroom (Bern)
# /gesamtprogramm: en vecka per band (tisdag–lördag, två konserter per kväll), "1. Dezember 2026 – 5. Dezember
# 2026". Varje kväll blir en föreställning kl. 19.30; dagar som ingressen kallar "geschlossen" hoppas över, och
# kvällar med "Nur ein Konzert um 18.30 Uhr" får den tiden.

def fetch_marians(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.mariansjazzroom.ch"
    soup = _soup(base + "/gesamtprogramm")
    out, seen = [], set()
    for c in soup.select("div.summary-content"):
        a, tm = c.select_one("a.summary-title-link[href]"), c.select_one("time.summary-metadata-item--date")
        if not a or not tm or a["href"] in seen:
            continue
        seen.add(a["href"])
        rng = re.findall(r"(\d{1,2})\. ([A-Za-zä]+) (20\d\d)", tm.get_text(" "))
        if not rng or any(m.lower() not in _DE_MON for _, m, _ in rng):
            continue
        d0 = datetime(int(rng[0][2]), _DE_MON[rng[0][1].lower()], int(rng[0][0])).date()
        d1 = datetime(int(rng[-1][2]), _DE_MON[rng[-1][1].lower()], int(rng[-1][0])).date()
        ex = clean(c.select_one(".summary-excerpt").get_text(" ")) if c.select_one(".summary-excerpt") else ""
        closed = {int(x) for seg in re.findall(r"([^:]*?):\s*geschlossen", ex, re.I) for x in re.findall(r"(\d{1,2})\.\d", seg)}
        early = {int(x) for seg in re.findall(r"([^:]*?):\s*Nur ein Konzert um 18[.:]30", ex, re.I)
                 for x in re.findall(r"(\d{1,2})\.\d", seg)}
        d = d0
        while d <= d1 and (d1 - d0).days < 10:
            if d.day not in closed:
                out.append(_de_perf(house, a.get_text(" "), d.isoformat(), "18:30" if d.day in early else "19:30",
                                    "Jazz", "", urljoin(base, a["href"]), ex))
            d += timedelta(days=1)
    return out


# ---------------------------------------------------------------- Κρατική Ορχήστρα Θεσσαλονίκης (TSSO)
# default.aspx?lang=el-GR&page=41&mode=events&p=N: tio evenemang per sida, nyast först (div.event_grid a) med
# rubrik h2, "26 Ιανουαρίου 2027", tid och sal. Sidorna läses tills de bara har passerade datum. Turnéer (utanför
# Thessaloniki), balettgästspel och evenemang utan tid hoppas över.
_GR_MON_GEN = {m: i for i, m in enumerate(["ιανουαρίου", "φεβρουαρίου", "μαρτίου", "απριλίου", "μαΐου", "ιουνίου",
                                            "ιουλίου", "αυγούστου", "σεπτεμβρίου", "οκτωβρίου", "νοεμβρίου",
                                            "δεκεμβρίου"], 1)}
_TSSO_VENUES = re.compile(r"Ο\.Μ\.Μ\.Θ|Α\.Π\.Θ|Μουσείο|Ροτόντα|Βασιλικό Θέατρο|Λιμάνι|Θεσσαλονίκ|Χ\.Α\.Ν\.Θ")


def fetch_tsso(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.tsso.gr/"
    today = today_in(house["tz"]).isoformat()
    out = []
    for page in range(1, 6):
        soup = _soup(f"{base}default.aspx?lang=el-GR&page=41&mode=events&p={page}")
        cards = soup.select("div.event_grid a[href*=eventid]")
        newest = ""
        for a in cards:
            dt = a.select_one(".article_date")
            h2 = a.find("h2")
            if not dt or not h2:
                continue
            m = re.match(r"(\d{1,2}) (\S+) (20\d\d)\s*(\d\d):(\d\d)", clean(dt.get_text(" ")))
            if not m or m.group(2).lower() not in _GR_MON_GEN:
                continue
            d = f"{m.group(3)}-{_GR_MON_GEN[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
            newest = max(newest, d)
            info = a.select_one(".article_info")
            venue = clean(" ".join(x for x in info.find_all(string=True, recursive=False))) if info else ""
            title = clean(h2.get_text(" "))
            school = int(m.group(4)) < 12 and datetime.strptime(d, "%Y-%m-%d").weekday() < 5  # skolkonserter
            if d < today or school or m.group(4) == "00" or not _TSSO_VENUES.search(venue) or re.search(r"μπαλέτο", title, re.I):
                continue
            genre = "Barn & familj" if re.search(r"παιδ|μαθητ|σχολ", title, re.I) else ""
            out.append(_de_perf(house, title, d, f"{m.group(4)}:{m.group(5)}", genre, venue, urljoin(base, a["href"])))
        if not cards or newest < today:
            break
    return out


# ================================================================ Malta och Cypern

# ---------------------------------------------------------------- Malta Philharmonic Orchestra
# /whats-on/: article.mpo-ue__row med datum ("10 Jan 2027"), plats (fullständig i title-attributet) och rubrik;
# konsertsidan har "Time: 19:30". Filmmusikkonserter hoppas över via husets skip.
_EN_MON3 = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                         "dec"], 1)}


def fetch_mpo(house: dict, cfg: dict) -> list[Performance]:
    soup = _soup("https://maltaorchestra.com/whats-on/")
    skip = re.compile(cfg["skip"], re.I) if cfg.get("skip") else None
    out = []
    for r in soup.select("article.mpo-ue__row"):
        meta = r.select(".mpo-ue__meta-item .mpo-ue__meta-text")
        a = r.select_one("a[href*='/whats-on/']")
        title_el = r.select_one("h2, h3, .mpo-ue__title")
        if len(meta) < 1 or not a:
            continue
        m = re.match(r"(\d{1,2}) ([A-Za-z]{3}) (20\d\d)", clean(meta[0].get_text()))
        if not m or m.group(2).lower() not in _EN_MON3:
            continue
        title = clean(title_el.get_text(" ")) if title_el else clean(a.get("title") or "")
        if not title:
            title = clean(r.get_text(" | ")).split(" | ")[2] if len(clean(r.get_text(" | ")).split(" | ")) > 2 else ""
        if not title or (skip and skip.search(title)):
            continue
        venue = clean(meta[1].get("title") or meta[1].get_text()) if len(meta) > 1 else ""
        tm = ""
        try:
            txt = BeautifulSoup(get_text(a["href"]), "lxml").get_text("\n")
            hm = re.search(r"Time:\s*(\d{1,2})[:.](\d\d)", txt)
            tm = f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else ""
        except Exception:  # noqa: BLE001
            pass
        genre = ("Kör & vokal" if re.search(r"choir|kor|carol", title, re.I) else
                 "Kammarmusik" if re.search(r"chamber", title, re.I) else "")
        out.append(_de_perf(house, title, f"{m.group(3)}-{_EN_MON3[m.group(2).lower()]:02d}-{int(m.group(1)):02d}", tm,
                            genre, venue, a["href"]))
    return out


# ---------------------------------------------------------------- Cyprus Symphony Orchestra
# /?cat=48&paged=N: inlägg (article) med serie (Starlight, Chamber Music, Festive Concerts, Opera ...), rubrik och
# rader "Lefkosia: 23 December 2026, 20:30 | Strovolos Municipal Theatre". Varje rad blir en konsert. Opera,
# crossover, skol- och ungdomskonserter samt konserter utomlands hoppas över.
_CY_CITIES = r"Lefkosia|Lemesos|Larnaka|Pafos|Ammochostos|Paralimni|Ayia Napa"


def fetch_cyso(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.cyso.org.cy/"
    out = []
    for page in range(1, 6):
        try:
            soup = _soup(f"{base}?cat=48&paged={page}")
        except Exception:  # noqa: BLE001
            break
        arts = [a for a in soup.select("article") if clean(a.get_text(" ")).startswith("Concerts")]
        if not arts:
            break
        for art in arts:
            parts = [clean(x) for x in art.get_text("\n").split("\n") if clean(x) and clean(x) != "•"]
            cats = " ".join(parts[1:4])
            if re.search(r"opera|cross-over|educational|youth", cats, re.I):
                continue
            a = art.find("a", href=re.compile(r"\?p=\d+"))
            title = next((p for p in parts[1:] if p not in ("Concerts",) and not re.search(
                r"^(Starlight|Chamber Music|Festive Concerts|Classical and Contemporary Masterpieces|Family & Educational Concerts|Community Outreach Concerts)$", p)), "")
            txt = " | ".join(parts)
            for m in re.finditer(r"(" + _CY_CITIES + r"):\s*(\d{1,2}) ([A-Za-z]+) (20\d\d),\s*(\d{1,2}):(\d\d)\s*\|?\s*([^|]+)", txt):
                mon = _EN_MON3.get(m.group(3)[:3].lower())
                if not mon:
                    continue
                venue = re.sub(r"\s*(Read More|" + _CY_CITIES + r").*$", "", clean(m.group(7)))
                genre = ("Kammarmusik" if re.search(r"chamber", cats, re.I) else
                         "Barn & familj" if re.search(r"family", cats, re.I) else "Orkester")
                out.append(_de_perf(house, title, f"{m.group(4)}-{mon:02d}-{int(m.group(2)):02d}",
                                    f"{int(m.group(5)):02d}:{m.group(6)}", genre, f"{venue} ({m.group(1)})",
                                    a["href"] if a else house["web"], cats))
    return out


# ================================================================ Ukraina

# ---------------------------------------------------------------- Львівська національна філармонія (Lviv)
# /events/page/N/: sex kort per sida (div.event) med "01.12.2026 / Вівторок / 19:00" och rubrik h2. Konsertsidan har
# kategorin i brödsmulorna (event-category/orchestra, kids-events, foyer, philart, opportunities, other-locations)
# och salen ("Фоє філармонії") under datumet. Utställningar och "Можливості" (utlysningar) hoppas över.
_LVIV_GENRE = {"orchestra": "Orkester", "kids-events": "Barn & familj", "foyer": "Kammarmusik"}


def fetch_lviv_philharmonic(house: dict, cfg: dict) -> list[Performance]:
    base = "https://philharmonia.lviv.ua"
    today = today_in(house["tz"]).isoformat()
    out = []
    for page in range(1, 15):
        soup = _soup(f"{base}/events/page/{page}/" if page > 1 else f"{base}/events/")
        cards = [e for e in soup.select("div.event") if e.h2 and e.select_one("a.event__link[href]")]
        if not cards:
            break
        for e in cards:
            m = re.match(r"(\d\d)\.(\d\d)\.(20\d\d)\s*/[^/]*/\s*(\d{1,2}):(\d\d)", clean(e.select_one(".date").get_text(" ")))
            title = clean(e.h2.get("title") or e.h2.get_text(" "))
            if not m or re.search(r"виставк|лекці|екскурс", title, re.I):
                continue
            d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            if d < today:
                continue
            url = e.select_one("a.event__link")["href"]
            cat, venue = "", ""
            try:
                html = get_text(url)
                cm = re.search(r"event-category\\?/([a-z-]+)", html)
                cat = cm.group(1) if cm else ""
                txt = BeautifulSoup(html, "lxml").get_text("\n")
                dm = re.search(r"\d\d\.\d\d\.20\d\d\s*/\s*\d{1,2}:\d\d", txt)
                lines = [clean(x) for x in txt[dm.end():dm.end() + 600].split("\n")] if dm else []
                venue = next((x for x in lines if x and x != "Купити квиток" and not re.match(r"[\d₴-]", x)), "")
                venue = venue if len(venue) < 60 and not re.match(r"Опис", venue) else ""
            except Exception:  # noqa: BLE001
                pass
            if cat in ("opportunities", "philart"):
                continue
            genre = ("Barn & familj" if re.search(r"Пес Камертон|дитяч|малюк", title) else _LVIV_GENRE.get(cat, "")
                     or ("Kör & vokal" if re.search(r"реквієм|коляд|хор|голос|вірою|дарунок", title, re.I) else
                         "Recital" if re.search(r"орган|фортепіан|скрипк", title, re.I) else
                         "Kammarmusik" if re.search(r"барок|chamber|камерн|квартет|тріо", title, re.I) else
                         "Orkester" if re.search(r"симфон|оркестр|гала", title, re.I) else ""))
            out.append(_de_perf(house, title, d, f"{int(m.group(4)):02d}:{m.group(5)}", genre,
                                venue, url, cat))
    return out


# ---------------------------------------------------------------- Vortex Jazz Club (London)
# /events/list/?tribe-bar-date=YYYY-MM-DD: ett 40-tal evenemang från datumet, med dagrubriker (h2.event_list_date
# "Wed 02 December 2026") följda av article.type-tribe_events (h1-rubrik, "Time: 7.45 - 10.30PM", serie
# "Downstairs"). Nästa sida börjar på sista dagen; workshops och jam sessions tas inte med.
def fetch_vortex(house: dict, cfg: dict) -> list[Performance]:
    base = "https://www.vortexjazz.co.uk/events/list/"
    d = today_in(house["tz"]).isoformat()
    out, seen = [], set()
    for _ in range(int(cfg.get("max_pages", 8))):
        soup = _soup(f"{base}?tribe-bar-date={d}")
        day, last = None, d
        for el in soup.select("h2.event_list_date, article.type-tribe_events"):
            if el.name == "h2":
                m = re.search(r"(\d{1,2}) ([A-Za-z]+) (20\d\d)", el.get_text(" "))
                day = (datetime(int(m.group(3)), _EN_MON3[m.group(2)[:3].lower()], int(m.group(1))).date().isoformat()
                       if m and m.group(2)[:3].lower() in _EN_MON3 else None)
                last = day or last
                continue
            a, h = el.select_one("a.post_title[href]"), el.find("h1")
            if not day or not a or not h or (a["href"], day) in seen:
                continue
            seen.add((a["href"], day))
            title = clean(h.get_text(" "))
            if re.search(r"workshop|\bjam\b|jam session", title, re.I):
                continue
            tm = el.select_one(".event_time")
            m = re.search(r"(\d{1,2})(?:[.:](\d\d))?\s*-.*?([AP])M", tm.get_text(" ") if tm else "", re.I)
            hm = f"{int(m.group(1)) % 12 + (12 if m.group(3).upper() == 'P' else 0):02d}:{m.group(2) or '00'}" if m else ""
            series = el.select_one(".series_link")
            out.append(_de_perf(house, title, day, hm, "Jazz", "Downstairs" if series else "", a["href"],
                                clean(el.select_one("p").get_text(" ")) if el.select_one("p") else ""))
        if last <= d:
            break
        d = last
    return out

CUSTOM = {
    "vortex-jazz": fetch_vortex,
    "lviv-philharmonic": fetch_lviv_philharmonic,
    "malta-philharmonic": fetch_mpo, "cyprus-symphony": fetch_cyso,
    "tsso": fetch_tsso,
    "stadtcasino-basel": fetch_stadtcasino_basel, "tonhalle-stgallen": fetch_stgallen, "ocl-lausanne": fetch_ocl,
    "casino-bern": fetch_buehnen_bern, "musikkollegium-winterthur": fetch_musikkollegium, "osi-lugano": fetch_osi,
    "zko": fetch_zko, "kammerorchester-basel": fetch_kob, "musiquecdf": fetch_musiquecdf, "moods": fetch_moods,
    "birdseye": fetch_birdseye, "marians-jazzroom": fetch_marians, "luzerner-sinfonieorchester": fetch_tribe,
    "palau-valencia": fetch_palau_valencia, "euskalduna-bos": fetch_bos, "auditorio-galicia": fetch_rfg,
    "osg-coruna": fetch_osg, "kursaal": fetch_kursaal, "auditorio-zaragoza": fetch_zaragoza, "cafe-central": fetch_cafe_central,
    "baluarte": fetch_baluarte, "ospa-oviedo": fetch_ospa, "ross-sevilla": fetch_ross, "adda-alicante": fetch_tribe,
    "jamboree": fetch_tribe,
    "slovenska-filharmonia": fetch_sf_reduta, "sosr-bratislava": fetch_sosr, "sfk-kosice": fetch_sfk,
    "sko-zilina": fetch_tribe,
    "lisinski": fetch_lisinski, "hgz-zagreb": fetch_hgz, "slovenska-filharmonija": fetch_slo_filharmonija,
    "cankarjev-dom": fetch_cankarjev_dom, "sarajevska-filharmonija": fetch_saph, "filharmonija-mk": fetch_mk_filharmonija,
    "beogradska-filharmonija": fetch_bgf, "rts-muzicka-produkcija": fetch_rts,
    "sala-cu-orga": fetch_iticket, "filarmonica-nationala-md": fetch_iticket,
    "sala-radio": fetch_salaradio, "filarmonica-iasi": fetch_iasi, "filarmonica-arad": fetch_arad,
    "filarmonica-bacau": fetch_bacau, "filarmonica-botosani": fetch_botosani, "filarmonica-ploiesti": fetch_ploiesti,
    "filarmonica-cluj": fetch_cluj, "filarmonica-oltenia": fetch_oltenia, "filarmonica-satu-mare": fetch_tribe_list,
    "filarmonica-mures": fetch_mures, "filarmonica-pitesti": fetch_pitesti, "filarmonica-brasov": fetch_biletro,
    "filarmonica-banatul": fetch_banatul,
    "berwaldhallen": fetch_berwald,
    "ccb-lisboa": fetch_ccb,
    "filharmonia-lodzka": fetch_lodz, "filharmonia-pomorska": fetch_bydgoszcz,
    "filharmonia-czestochowska": fetch_czestochowa,
    "stormen-bodo": fetch_arktisk, "nrk-store-studio": fetch_kork, "olavshallen": fetch_tso,
    "grieghallen": fetch_harmonien,
    "philharmonie-haarlem": fetch_phil_haarlem, "amare-den-haag": fetch_residentie,
    "santa-cecilia": fetch_santacecilia, "iuc-roma": fetch_iuc, "auditorium-milano": fetch_sinfonica_milano,
    "lingotto-torino": fetch_lingotto, "maggio-concerti": fetch_maggio, "auditorium-paganini": fetch_toscanini,
    "auditorium-haydn": fetch_haydn, "auditorium-arvedi": fetch_tribe, "politeama-palermo": fetch_oss,
    "fenice-concerti": fetch_fenice, "scarlatti-napoli": fetch_scarlatti, "bologna-festival": fetch_bologna_festival,
    "montpellier-corum": fetch_montpellier, "onpl-nantes": fetch_onpl, "onpl-angers": fetch_onpl,
    "auditorium-dijon": fetch_dijon, "la-seine-musicale": fetch_seine_musicale, "salle-gaveau": fetch_gaveau,
    "salle-cortot": fetch_cortot,
    "auditorium-bordeaux": fetch_bordeaux, "opera-marseille-concerts": fetch_marseille, "opera-nice-concerts": fetch_nice,
    "auditorium-rainier-iii": fetch_opmc,
    "auditori-nacional-andorra": fetch_onca,
    "megaron": fetch_megaron,
    "tch-thessaloniki": fetch_tch,
    "opera-budapest": fetch_opera_budapest,
    "kodaly-kozpont": fetch_kodaly,
    "bartok-terem-szombathely": fetch_tribe,
    "muveszetek-haza-miskolc": fetch_mso,
    "nch-dublin": fetch_nch,
    "beethoven-orchester-bonn": fetch_bonn,
    "musikforum-bochum": fetch_bochum,
    "mercatorhalle-duisburg": fetch_duisburg,
    "staatstheater-cottbus": fetch_cottbus,
    "staatstheater-darmstadt": fetch_darmstadt,
    "staatstheater-wiesbaden": fetch_wiesbaden,
    "herkulessaal": fetch_brso,
    "kurhaus-wiesbaden": fetch_wiesbaden,
    "ndr-hannover": fetch_ndr_hannover,
    "stadthalle-heidelberg": fetch_heidelberg,
    "konzerthaus-kiel": fetch_kiel,
    "meistersingerhalle": fetch_nuernberg,
    "konzerthalle-bad-salzuflen": fetch_nwd,
    "haendel-halle": fetch_halle,
    "konzerthalle-bamberg": fetch_bamberg,
    "radio-france": fetch_radio_france,
    "esbo-kulturcentrum": fetch_espoo,
    "campus-allegro": fetch_campus_allegro,
    "kotkan-konserttitalo": fetch_tribe,
    "kuopion-musiikkikeskus": fetch_kuopio,
    "korundi": fetch_korundi,
    "salurinn": fetch_salurinn,
    "hof-akureyri": fetch_hof,
    "nordurlandahusid": fetch_nlh,
    "koelner-philharmonie": fetch_koeln,
    "konzerthaus-wien": fetch_konzerthaus_wien,
    "dr-koncerthuset": fetch_dr,
    "oslo-konserthus": fetch_okh,
    "malmo-live": fetch_malmo_live,
    "konserthuset-stockholm": fetch_konserthuset,
    "spira-jonkoping": fetch_spira,
    "orebro-konserthus": fetch_orebro,
    "vara-konserthus": fetch_vara,
    "norrlandsoperan": __import__("norrlandsoperan").fetch_house,
    "southbank-centre": fetch_manual,
    "mupa-budapest": fetch_manual,  # sparade sidor, se scraper/manual/mupa_from_html.py
    "alte-oper": fetch_alte_oper,
    "musikkens-hus-aalborg": fetch_aalborg,
    "copenhagen-phil": fetch_tribe,
    "musiikkitalo": fetch_musiikkitalo,
    "musiikkitalo-fuuga": fetch_fuuga,
    "tampere-talo": fetch_tampere_talo,
    "finlandia-talo": fetch_finlandia,
    "kilden": fetch_kilden,
    "festspielhaus-baden-baden": fetch_baden_baden,
    "dresdner-philharmonie": fetch_dresden,
    "isarphilharmonie": fetch_gasteig,
    "liederhalle-stuttgart": fetch_liederhalle,
    "tonhalle-duesseldorf": fetch_tonhalle,
    "die-glocke": fetch_tribe,
    "concertgebouw": fetch_concertgebouw,
    "mge-eindhoven": fetch_mge,
    "philharmonie-luxembourg": fetch_philharmonie_lu,
    "ulster-hall": fetch_ulster_orchestra,
    "koningin-elisabethzaal": fetch_elisabethzaal,
    "oprl-liege": fetch_oprl,
    "musikverein-graz": fetch_musikverein_graz,
    "styriarte-graz": fetch_styriarte,
    "festspielhaus-st-poelten": fetch_festspielhaus_stp,
    "oper-graz-konzerte": fetch_oper_graz,
    "landestheater-innsbruck": fetch_landestheater,
    "grosses-festspielhaus": fetch_grosses_festspielhaus,
    "festspielhaus-bregenz": fetch_festspielhaus_bregenz,
    "grafenegg": fetch_grafenegg,
    "filharmonie-brno": fetch_filharmonie_brno,
    "jfo-ostrava": fetch_jfo,
    "mfo-olomouc": fetch_mfo,
    "fbm-zlin": fetch_fbm_zlin,
    "fok-praha": fetch_fok,
    "rudolfinum": fetch_rudolfinum,
    "estonia-kontserdisaal": fetch_eesti_kontsert,
    "vanemuise-kontserdimaja": fetch_eesti_kontsert,
    "parnu-kontserdimaja": fetch_eesti_kontsert,
    "johvi-kontserdimaja": fetch_eesti_kontsert,
    "arvo-part-centre": fetch_arvo_part_centre,
    "alexela-kontserdimaja": fetch_alexela,
    "lnso-riga": fetch_lnso,
    "koncertzale-cesis": fetch_cesis,
    "lielais-dzintars": fetch_lielais_dzintars,
    "sinfonietta-riga": fetch_sinfonietta_riga,
    "lnf-vilnius": fetch_lnf,
    "lvso-vilnius": fetch_lvso,
    "kauno-filharmonija": fetch_kaunas_filharmonija,
    "klaipedos-koncertu-sale": fetch_klaipeda,
    "nospr-katowice": fetch_nospr,
    "filharmonia-baltycka": fetch_gdansk,
    "filharmonia-poznanska": fetch_poznan,
    "filharmonia-slaska": fetch_slaska,
    "filharmonia-podkarpacka": fetch_rzeszow,
    "filharmonia-szczecin": fetch_szczecin,
    "cavatina-hall": fetch_cavatina,
    "de-doelen": fetch_manual, "de-vereeniging": fetch_manual, "ateneul-roman": fetch_manual, "filarmonica-sibiu": fetch_manual,
    "auditori-barcelona": fetch_manual, "casa-da-musica": fetch_manual, "royal-albert-hall": fetch_manual, "liverpool-philharmonic": fetch_manual, "bbc-hoddinott-hall": fetch_manual, "brangwyn-hall": fetch_manual,
    "teatro-monumental": fetch_manual,
    "onl-lille": fetch_manual,  # sparade sidor, se scraper/manual/onl_from_html.py
    "konzerthaus-freiburg": fetch_manual,  # sparade sidor, se scraper/manual/freiburg_from_html.py
    "filharmonia-krakowska": fetch_manual,  # sparade sidor, se scraper/manual/krakow_from_html.py
    "de-bijloke": fetch_manual,  # sparade sidor, se scraper/manual/bijloke_from_html.py  # sparade sidor, se scraper/manual/doelen_from_html.py
    "berliner-philharmoniker": fetch_bph,
}
