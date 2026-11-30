"""Hämtare för programsidor i vanlig HTML: en lista med "kort" där varje kort har datum, (klockslag,) titel och länk.

Många konserthus visar programmet så, utan schema.org. Huset konfigureras i houses.py med cards={...}:
  url      – programsida(or); "{page}" i adressen ger sidnumrering (pages=antal sidor, start=första sidnummer)
  card     – CSS-väljare för ett kort (utelämnad: hämtaren letar själv efter det vanligaste upprepade elementet
             som innehåller ett datum och en länk)
  title    – CSS-väljare för titeln i kortet (annars rubrik h2/h3/h4, eller länktexten)
  date     – CSS-väljare (eller attribut "@data-date") för datumet; annars letas datum i hela kortets text
  time     – CSS-väljare för klockslaget (annars första hh:mm i kortet)
  link     – CSS-väljare för länken (annars första länken)
  venue    – CSS-väljare för salen
  extra    – CSS-väljare för text som också används för genren (t.ex. kategori/etiketter; "@class" = kortets klasser)
  drop     – CSS-väljare för element som tas bort före tolkningen (t.ex. skärmläsartext)
  sub      – CSS-väljare för undertitel/medverkande som läggs till titeln efter " – " när titeln är kort/allmän
  json_html – nyckel i ett JSON-svar som innehåller HTML (för "ladda fler"-anrop)
  {month}  – i adressen: en sida per månad (2026-12, 2027-01 …), max_pages månader framåt
  next     – CSS-väljare med @attribut för länken till nästa sida (t.ex. "li.next a@href"); följs upp till max_pages
Datum som ISO med tidszon ("2026-11-29T18:30:00Z") eller Unix-tid (data-timestamp) räknas om till husets lokala tid.
"""
from __future__ import annotations

import json
import re
import time as _time
from collections import Counter
from datetime import date
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup, Tag

from common import Performance, get_text, clean, today_in, iso_to_local
from genres import concert_genre, is_unwanted

# ---------------------------------------------------------------- datum på många språk

_MONTH_NAMES = {
    1: "january jan januar jänner jän janvier janv enero ene gennaio genn gen januari januar tammikuu tammi stycznia styczeń sty "
       "ledna leden led január jan janeiro jan gener ianuarie ian ιανουαρίου ιαν janúar sausio sausis janvāris janvārī siječnja siječanj januarja",
    2: "february feb februar févr février fevrier febrero febbraio febr februari helmikuu helmi lutego luty lut února únor úno február "
       "fevereiro fev febrer februarie φεβρουαρίου φεβ febrúar vasario vasaris februāris februārī veljače veljača februarja",
    3: "march mar märz mär mars marzo marzo maart maaliskuu maalis marca marzec mar března březen bře március março març martie μαρτίου μαρ "
       "mars kovo kovas marts martā ožujka ožujak marca",
    4: "april apr avril avr abril aprile aprile huhtikuu huhti kwietnia kwiecień kwi dubna duben dub április abril abril aprilie απριλίου απρ "
       "apríl balandžio balandis aprīlis aprīlī travnja travanj aprila",
    5: "may mai mayo maggio mag mei toukokuu touko maja maj května květen kvě május maio maig mai μαΐου μαι maí gegužės gegužė maijs maijā "
       "svibnja svibanj maja",
    6: "june jun juni juin junio giugno giu juni kesäkuu kesä czerwca czerwiec cze června červen čer június junho juny iunie ιουνίου ιουν "
       "júní birželio birželis jūnijs jūnijā lipnja lipanj junija",
    7: "july jul juli juillet juil julio luglio lug juli heinäkuu heinä lipca lipiec lip července červenec čvc július julho juliol iulie "
       "ιουλίου ιουλ júlí liepos liepa jūlijs jūlijā srpnja srpanj julija",
    8: "august aug august août aout agosto ago augustus elokuu elo sierpnia sierpień sie srpna srpen srp augusztus agosto agost august "
       "αυγούστου αυγ ágúst rugpjūčio rugpjūtis augusts augustā kolovoza kolovoz avgusta",
    9: "september sep sept septembre septiembre settembre set september syyskuu syys września wrzesień wrz září zář szeptember setembro "
       "setembre septembrie σεπτεμβρίου σεπ september rugsėjo rugsėjis septembris septembrī rujna rujan septembra",
    10: "october oct oktober okt octobre octubre ottobre ott oktober lokakuu loka października październik paź října říjen říj október "
        "outubro out octubre octombrie οκτωβρίου οκτ október spalio spalis oktobris oktobrī listopada listopad oktobra",
    11: "november nov november novembre noviembre novembre nov november marraskuu marras listopada listopad lis listopadu listopad "
        "november novembro novembre noiembrie νοεμβρίου νοε nóvember lapkričio lapkritis novembris novembrī studenoga studeni novembra",
    12: "december dec dezember dez décembre déc decembre diciembre dic dicembre dic december joulukuu joulu grudnia grudzień gru prosince "
        "prosinec pro december dezembro dez desembre decembrie δεκεμβρίου δεκ desember desember gruodžio gruodis decembris decembrī "
        "prosinca prosinac decembra",
}
# Svenska/danska/norska/nederländska/ungerska/isländska varianter som inte står ovan
_EXTRA = {"maj": 5, "mei": 5, "okt": 10, "des": 12, "desember": 12, "juni": 6, "juli": 7, "mars": 3, "marts": 3, "januari": 1,
          "februari": 2, "augusti": 8, "maart": 3, "oktober": 10, "febr": 2, "márc": 3, "ápr": 4, "máj": 5, "jún": 6, "júl": 7,
          "szept": 9, "dec.": 12, "listopadu": 11, "prosince": 12}
MONTHS: dict[str, int] = {}
for _m, _names in _MONTH_NAMES.items():
    for _n in _names.split():
        MONTHS.setdefault(_n, _m)
MONTHS.update(_EXTRA)
_MONTH_RX = "|".join(sorted((re.escape(k) for k in MONTHS), key=len, reverse=True))

_ISO = re.compile(r"\b(20\d\d)-(\d\d?)-(\d\d?)(?:[T ](\d\d):(\d\d))?")
_DMY = re.compile(r"(?<![\d.])(\d{1,2})\s?[./]\s?(\d{1,2})\s?[./]\s?(20\d\d|\d\d)(?![\d])")
_DM = re.compile(r"(?<![\d.])(\d{1,2})\s?[./]\s?(\d{1,2})\.?(?![\d.])")
_D_MON_Y = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th|er|º|\.)?\s*(?:de\s+|of\s+)?(" + _MONTH_RX + r")\.?,?\s*(?:de\s+)?(20\d\d)?(?![a-zà-ž])",
                      re.I)
_MON_D_Y = re.compile(r"(?<![a-zà-ž])(" + _MONTH_RX + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(20\d\d)?(?!\d)", re.I)
_Y_MON_D = re.compile(r"(20\d\d)\.?\s*(" + _MONTH_RX + r")\.?\s*(\d{1,2})\.?", re.I)  # ungerska: 2026. november 29.
_HM = re.compile(r"(?<![\d.:])([01]?\d|2[0-3])\s?[:.h]\s?([0-5]\d)(?!\d)(?:\s?(am|pm|a\.m\.|p\.m\.))?", re.I)
_H_AMPM = re.compile(r"(?<!\d)(1[0-2]|[1-9])\s?(am|pm|a\.m\.|p\.m\.)", re.I)


def _year_for(month: int, day: int, today: date) -> int:
    """Datum utan år: i år, eller nästa år om datumet redan har varit (mer än en vecka sedan)."""
    y = today.year
    try:
        d = date(y, month, day)
    except ValueError:
        return y
    return y + 1 if (today - d).days > 120 else y


def find_date(text: str, today: date) -> tuple[str, int, int] | None:
    """Första datumet i texten: ("YYYY-MM-DD", start, slut). Klarar 29.11.2026, 2026-11-29, 29 November 2026,
    So 29 Nov, November 29, 2026, 29 de noviembre de 2026, 2026. november 29. m.fl."""
    t = text or ""
    # Ordning: ISO, 29.11.2026, 29 November (2026), 2026. november 29., November 29 (engelska), 29.11.
    # "mar. 1 Déc" (fransk tisdag) ska bli 1 december, inte 1 mars: dag–månad går före månad–dag.
    for rx, kind in ((_ISO, "iso"), (_DMY, "dmy"), (_D_MON_Y, "dmony"), (_Y_MON_D, "ymond"), (_MON_D_Y, "mondy"), (_DM, "dm")):
        for m in rx.finditer(t):
            try:
                if kind == "iso":
                    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                elif kind == "dmy":
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    y = y + 2000 if y < 100 else y
                elif kind == "dmony":
                    d, mo = int(m.group(1)), MONTHS[m.group(2).lower().rstrip(".")]
                    y = int(m.group(3)) if m.group(3) else _year_for(mo, d, today)
                elif kind == "mondy":
                    mo, d = MONTHS[m.group(1).lower().rstrip(".")], int(m.group(2))
                    y = int(m.group(3)) if m.group(3) else _year_for(mo, d, today)
                elif kind == "ymond":
                    y, mo, d = int(m.group(1)), MONTHS[m.group(2).lower().rstrip(".")], int(m.group(3))
                else:
                    d, mo = int(m.group(1)), int(m.group(2))
                    y = _year_for(mo, d, today)
                return date(y, mo, d).isoformat(), m.start(), m.end()
            except (ValueError, KeyError):
                continue
    return None


def find_time(text: str) -> str:
    m = _HM.search(text or "")
    if m:
        h, mi, ap = int(m.group(1)), m.group(2), (m.group(3) or "").lower().replace(".", "")
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        return f"{h:02d}:{mi}"
    m = _H_AMPM.search(text or "")
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(2).lower().startswith("p") else 0)
        return f"{h:02d}:00"
    m = re.search(r"\b([01]?\d|2[0-3])\s?Uhr\b", text or "")  # "19 Uhr"
    if m:
        return f"{int(m.group(1)):02d}:00"
    return ""


def date_time(text: str, today: date) -> tuple[str, str]:
    f = find_date(text, today)
    if not f:
        return "", ""
    # klockslaget efter datumet i första hand (annars t.ex. "10.12." tolkat som tid)
    return f[0], find_time(text[f[2]:]) or find_time(text[:f[1]])


_ISO_TZ = re.compile(r"\b20\d\d-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)")


def absolute_time(text: str, tz) -> tuple[str, str] | None:
    """ISO-tid med tidszon eller Unix-tid -> (datum, klockslag) i husets tid."""
    t = (text or "").strip()
    m = _ISO_TZ.search(t)
    if m:
        iso = m.group(0).replace(" ", "T")
        iso = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", iso)
        return iso_to_local(iso, tz)
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(:\d\d)?", t)
    if m:  # ISO-tid utan tidszon = husets lokala tid
        return m.group(1), m.group(2)
    if re.fullmatch(r"1[6-9]\d{8}(\d{3})?", t):
        from datetime import datetime
        dt = datetime.fromtimestamp(int(t[:10]), tz)
        return dt.date().isoformat(), dt.strftime("%H:%M")
    return None


# ---------------------------------------------------------------- kort

def _sel_text(card: Tag, sel: str | None) -> str:
    if not sel:
        return ""
    if sel.startswith("@"):
        v = card.get(sel[1:], "") or ""
        return " ".join(v) if isinstance(v, list) else v  # t.ex. @class
    if "@" in sel:
        s, attr = sel.split("@", 1)
        el = card.select_one(s)
        return (el.get(attr, "") if el else "") or ""
    if sel.startswith("all:"):  # alla träffar, t.ex. alla etiketter
        return " ".join(clean(e.get_text(" ")) for e in card.select(sel[4:]))
    el = card.select_one(sel)
    return clean(el.get_text(" ")) if el else ""


def _signature(el: Tag) -> str:
    return el.name + "." + ".".join(sorted(c for c in (el.get("class") or []) if not re.search(r"\d", c))[:3])


def auto_cards(soup: BeautifulSoup, today: date) -> list[Tag]:
    """Gissar vilket upprepat element som är ett programkort: det vanligaste (tagg + klasser) som innehåller
    ett datum och en länk, men inte flera kort."""
    cnt: Counter = Counter()
    els: dict[str, list[Tag]] = {}
    for el in soup.find_all(["article", "li", "div", "a", "tr", "section"]):
        if not el.get("class") and el.name not in ("article", "li", "tr"):
            continue
        txt = clean(el.get_text(" "))
        if not (8 < len(txt) < 700):
            continue
        if not (el.name == "a" or el.find("a", href=True)):
            continue
        if not find_date(txt, today):
            continue
        sig = _signature(el)
        cnt[sig] += 1
        els.setdefault(sig, []).append(el)
    if not cnt:
        return []
    # Bland de vanligaste: det innersta som ändå har en rubrik/länk (inte en datumrad)
    best = None
    for sig, n in cnt.most_common(8):
        if n < 3:
            break
        if best is None or n >= cnt[best] * 0.8:
            cand = els[sig]
            if best is None or len(clean(cand[0].get_text(" "))) < len(clean(els[best][0].get_text(" "))) * 1.5:
                best = sig
    return els[best] if best else []


_GENERIC_TITLE = re.compile(r"^(tickets?|biljett(er)?|billett(er)?|billets?|karten|mehr|more|info|læs mere|les mer|läs mer|"
                            r"read more|details|weiterlesen|buy|kaufen|köp|kjøp|køb|acheter|réserver|comprar|entradas|"
                            r"ausverkauft|sold out|udsolgt|utsålt|utsolgt|\d+|[^\w]*)$", re.I)


def _title(card: Tag, cfg: dict) -> str:
    if cfg.get("title"):
        t = _sel_text(card, cfg["title"])
        if t:
            return t
    for tag in ("h1", "h2", "h3", "h4", "h5"):
        el = card.find(tag)
        if el and clean(el.get_text(" ")) and not _GENERIC_TITLE.match(clean(el.get_text(" "))):
            return clean(el.get_text(" "))
    for a in ([card] if card.name == "a" else []) + card.find_all("a"):
        t = clean(a.get("title") or a.get_text(" "))
        if t and not _GENERIC_TITLE.match(t) and not find_date(t, date.today()):
            return t
    for el in card.select("[class*=title],[class*=Title],strong,b"):
        t = clean(el.get_text(" "))
        if t and not _GENERIC_TITLE.match(t):
            return t
    return ""


def parse_cards(html: str, base: str, house: dict, cfg: dict) -> list[Performance]:
    tz = ZoneInfo(house["tz"])
    today = today_in(tz)
    if cfg.get("json_html"):
        try:
            d = json.loads(html)
            for k in cfg["json_html"].split("."):
                d = d[k]
            html = d if isinstance(d, str) else "".join(d)
        except Exception:
            pass
    soup = BeautifulSoup(html, "lxml")
    if cfg.get("drop"):  # t.ex. text som bara är för skärmläsare ("Veranstaltung:")
        for el in soup.select(cfg["drop"]):
            el.decompose()
    cards = soup.select(cfg["card"]) if cfg.get("card") else auto_cards(soup, today)
    out = []
    for card in cards:
        title = clean(_title(card, cfg))
        if cfg.get("sub"):
            sub = clean(_sel_text(card, cfg["sub"]))
            if sub and sub.lower() not in title.lower():
                title = f"{title} – {sub}" if title else sub
        title = re.sub(r"\s+([;,])", r"\1", title)
        if not title:
            continue
        alltxt = clean(card.get_text(" "))
        dtxt = _sel_text(card, cfg.get("date")) if cfg.get("date") else alltxt
        d, t = absolute_time(dtxt, tz) or date_time(dtxt, today)
        if not d:
            continue
        if cfg.get("time"):
            t = find_time(_sel_text(card, cfg["time"])) or t
        elif not t:
            t = find_time(alltxt.replace(title, ""))
        link_el = card.select_one(cfg["link"]) if cfg.get("link") else (card if card.name == "a" and card.get("href")
                                                                        else card.find("a", href=True))
        url = urljoin(base, link_el.get("href")) if link_el and link_el.get("href") else base
        venue = clean(_sel_text(card, cfg.get("venue")))[:80] if cfg.get("venue") else ""
        extra = clean(_sel_text(card, cfg.get("extra"))) if cfg.get("extra") else ""
        status = ""
        low = alltxt.lower()
        if re.search(r"abgesagt|entfällt|cancel|annul|inställ|aflyst|avlyst|peruttu|odwołan|zrušen|elmarad|suspendid|annullat", low):
            status = "installt"
        elif re.search(r"ausverkauft|sold out|complet\b|esaurito|agotad|utsålt|udsolgt|utsolgt|loppuunmyyty|wyprzedan|vyprodáno|uitverkocht", low):
            status = "utsalt"
        elif re.search(r"restkarten|few tickets|limited availability|få biljetter|få billetter|últimas entradas|derniers? places?", low):
            status = "fa-biljetter"
        out.append(Performance(house_id=house["id"], title=title, date=d, time=t, genre=extra, venue=venue,
                               url=url, ticket_url="", status=status, note=alltxt[:400]))
    return out


_NEXT_TEXT = re.compile(r"^(next|next page|nästa|nästa sida|neste|næste|volgende|weiter|nächste seite|suivant|page suivante|"
                        r"siguiente|successiv[ao]|seuraava|następna|další|következő|›|»|>|→|load more|show more|mehr laden|"
                        r"mehr anzeigen|weitere termine|visa fler|vis flere|vis mere|meer laden|toon meer|plus|voir plus|"
                        r"ver más|mostra altri|näytä lisää)$", re.I)


def auto_next(soup: BeautifulSoup, url: str) -> str | None:
    """Länken till nästa sida: rel=next, en "nästa"-knapp eller ?page=N+1."""
    el = soup.select_one("a[rel=next], link[rel=next]")
    if el and el.get("href"):
        return el["href"]
    for a in soup.find_all("a", href=True):
        t = clean(a.get_text(" ")) or clean(a.get("aria-label") or a.get("title") or "")
        cls = " ".join(a.get("class") or [])
        if _NEXT_TEXT.match(t) or re.search(r"(^|[-_ ])next($|[-_ ])", cls, re.I):
            if not a["href"].startswith(("#", "javascript")):
                return a["href"]
    m = re.search(r"([?&](?:page|p|seite|pagina|sida|side)=)(\d+)", url)
    cur = int(m.group(2)) if m else 1
    for a in soup.find_all("a", href=True):
        mm = re.search(r"[?&](page|p|seite|pagina|sida|side)=(\d+)", a["href"])
        if mm and int(mm.group(2)) == cur + 1:
            return a["href"]
    return None


def _follow_next(house: dict, c: dict, url: str, out: list, errors: list) -> None:
    seen = set()
    for _ in range(c.get("max_pages", 30)):
        if url in seen:
            break
        seen.add(url)
        try:
            html = get_text(url)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{url}: {type(e).__name__}")
            break
        rows = parse_cards(html, url, house, c)
        have = {(o.title, o.date, o.time) for o in out}
        out += [r for r in rows if (r.title, r.date, r.time) not in have]
        if not rows:
            break
        if c["next"] == "auto":
            nxt = auto_next(BeautifulSoup(html, "lxml"), url)
        else:
            sel, attr = c["next"].split("@", 1)
            els = BeautifulSoup(html, "lxml").select(sel)
            nxt = els[-1].get(attr) if els else None
        if not nxt:
            break
        url = urljoin(url, nxt)
        _time.sleep(0.3)


def fetch_house(house: dict, cfg: dict) -> list[Performance]:
    return finish(house, cfg, fetch_raw(house, cfg))


def fetch_raw(house: dict, cfg: dict) -> list[Performance]:
    """Korten som de står på sidan (finish() gör genrer och filtrering)."""
    c = cfg["cards"]
    urls = c["url"] if isinstance(c["url"], list) else [c["url"]]
    pages = c.get("pages", 1)
    out: list[Performance] = []
    errors = []
    if c.get("next"):
        for u in urls:
            _follow_next(house, c, u, out, errors)
        urls = []
    elif any("{month}" in u for u in urls):  # en sida per månad: {month} = 2026-12, 2027-01 …
        t = today_in(house["tz"])
        for u in urls:
            y, m = t.year, t.month
            for _ in range(c.get("max_pages", 14)):
                url = u.format(month=f"{y}-{m:02d}")
                try:
                    out += parse_cards(get_text(url), url, house, c)
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{url}: {type(e).__name__}")
                y, m = (y + 1, 1) if m == 12 else (y, m + 1)
                _time.sleep(0.3)
        urls = []
    elif any("{date}" in u for u in urls):  # sidan visar ett antal dagar från ett datum: fortsätt från sista dagen
        from datetime import date as _date, timedelta
        for u in urls:
            cur = today_in(house["tz"])
            for _ in range(c.get("max_pages", 40)):
                url = u.format(date=cur.isoformat())
                try:
                    rows = parse_cards(get_text(url), url, house, c)
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{url}: {type(e).__name__}")
                    break
                have = {(o.title, o.date, o.time) for o in out}
                new = [r for r in rows if (r.title, r.date, r.time) not in have]
                out += new
                if not new:
                    break
                cur = max(_date.fromisoformat(r.date) for r in rows) + timedelta(days=1)
                _time.sleep(0.3)
        urls = []
    for u in urls:
        for p in range(c.get("start", 1), c.get("start", 1) + pages) if "{page}" in u else [None]:
            url = u.format(page=p) if p is not None else u
            try:
                html = get_text(url)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{url}: {type(e).__name__}")
                if p is None or p == c.get("start", 1):
                    continue
                break
            rows = parse_cards(html, url, house, c)
            new = [r for r in rows if (r.title, r.date, r.time) not in {(o.title, o.date, o.time) for o in out}]
            out += new
            if p is not None and not rows:  # en tom sida = slut (överlappande sidor går bra)
                break
            _time.sleep(0.3)
    if not out and errors:
        raise RuntimeError("; ".join(errors[:3]))
    return out


def finish(house: dict, cfg: dict, rows: list[Performance]) -> list[Performance]:
    """Gemensamt slut för egna hämtare: genre, bort med pop/rundvisningar m.m., framtida, utan dubbletter."""
    today = today_in(house["tz"]).isoformat()
    exclude = re.compile(cfg["exclude"], re.I) if cfg.get("exclude") else None
    only = re.compile(cfg["only"], re.I) if cfg.get("only") else None
    venue_only = re.compile(cfg["venue_only"], re.I) if cfg.get("venue_only") else None
    seen, out = set(), []
    # cfg["staged_venue"]: operascenen i ett hus som också har orkesterns konserter (Théâtre du Capitole). Det som spelas
    # där tre gånger eller fler är en uppsättning och hör till opera-appen; enstaka konserter och recitals tas med.
    if cfg.get("staged_venue"):
        sv = re.compile(cfg["staged_venue"], re.I)
        n: dict[str, int] = {}
        for p in rows:
            if sv.search(p.venue):
                n[p.title.lower()] = n.get(p.title.lower(), 0) + 1
        rows = [p for p in rows if not (sv.search(p.venue) and n.get(p.title.lower(), 0) >= 3)]
    for p in rows:
        # "--- ! AUSVERKAUFT ! ---" o.d. i titeln: biljettläget, inte titeln
        mst = re.search(r"\s*-*\s*!\s*(ausverkauft|abgesagt|sold out|restkarten)\s*!\s*-*\s*", p.title, re.I)
        if mst:
            p.title = clean(p.title.replace(mst.group(0), " "))
            word = mst.group(1).lower()
            p.status = p.status or ("utsalt" if word in ("ausverkauft", "sold out") else
                                    "installt" if word == "abgesagt" else "")
        ctx = p.note  # kortets hela text, används bara för genre/filter
        raw_ctx = ctx  # only= prövas mot hela texten, även salens/husets namn ("Music Hall")
        p.note = ""
        # Husets och salens namn säger inget om genren ("Elbphilharmonie", "Konserthuset")
        for name in {house.get("name", ""), p.venue, *house.get("aliases", [])}:
            if name:
                ctx = ctx.replace(name, " ")
        ctx = re.sub(r"\b\w*philharmonie\b(?! (orchest|zuid))|\bkonserthus\w*|\bkoncerthus\w*|\bkonzerthaus\w*|"
                     r"\bconcertgebouw\w*|\bmusikverein\w*", " ", ctx, flags=re.I)
        if p.date < today:
            continue
        blob = " ".join([p.title, p.genre, p.venue, p.url, ctx])
        if exclude and (exclude.search(p.title) or exclude.search(p.url) or exclude.search(p.genre)):
            continue
        if only and not only.search(f"{blob} {raw_ctx}"):
            continue
        if venue_only and p.venue and not venue_only.search(p.venue):  # turnéer: bara husets egna salar
            continue
        if is_unwanted(p.title, p.genre, cfg, ctx):
            continue
        g = concert_genre(p.title, p.genre, ctx, cfg.get("genre", ""))
        if cfg.get("force_genre") and g != "Barn & familj":  # jazzklubbar: allt är jazz, även "Quartet"
            g = cfg["genre"]
        p.genre = g
        k = (p.title.lower(), p.date, p.time)
        if k in seen:
            continue
        seen.add(k)
        out.append(p)
    return out
