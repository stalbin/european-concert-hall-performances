"""Gemensam hämtare för biljettsystemet Tessitura (TNEW), som många nordamerikanska operahus använder.

TNEW:s evenemangslista (https://<värd>/events) hämtar sina föreställningar som JSON från
POST /api/products/productionseasons med ett datumintervall. Det är samma öppna anrop som sidan själv gör,
utan inloggning eller nycklar. Varje föreställning har sin tid med tidszon ("2027-01-22T19:30:00-06:00"),
som räknas om till husets lokala tid.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from common import Performance, USER_AGENT, TIMEOUT, clean, today_in, uncap
from generic import guess_genre

# Sådant som inte är föreställningar (utöver husets egna "exclude")
_SKIP = re.compile(r"\bsubscri|season ticket|gift (card|cert)|donat|parking|membership|package|flex pass|"
                   r"\bvoucher|merch|bus to|shuttle|movie club|cinema|live in hd|^the metropolitan opera:|"
                   r"unpacking opera|spotlight on opera", re.I)
_GENERIC_PROD = re.compile(r"^(\d{4}(-\d{2,4})?\s+)?(events?|concerts?|performances|studio series|spotlight series|"
                           r"special events|recitals?|series|.*\bseries|.*\bperformances)$", re.I)
_BY_COMPOSER = re.compile(r"\s+by\s+[A-Z][\w.'-]+(\s+[A-Z][\w.'-]+){0,3}$")
_BLOCK = re.compile(r"</?(p|div|br|h\d|li)\b[^>]*>|\n", re.I)


def tidy_title(raw: str) -> str:
    """Första textraden ur en TNEW-titel (som ibland är HTML med flera stycken), utan "FY27"-prefix.
    TITLAR MED VERSALER skrivs om till vanlig skrivning när föreställningen sparas (common.uncap)."""
    parts = [clean(x) for x in _BLOCK.split(raw or "") if x and not re.fullmatch(r"p|div|br|h\d|li", x, re.I)]
    t = next((x for x in parts if x), "")
    t = re.sub(r"^FY\s?\d{2,4}\s+", "", t)
    return t


def _status(perf: dict) -> str:
    msg = clean(perf.get("performanceStatusMessage") or "").lower()
    if "cancel" in msg or "postpone" in msg:
        return "installt"
    if "sold out" in msg or "sold-out" in msg:
        return "utsalt"
    if perf.get("hasLimitedSeatingAvailable") or "seats left" in msg or "limited" in msg or "few" in msg:
        return "fa-biljetter"
    return ""


def _local(iso: str, tz: ZoneInfo) -> tuple[str, str] | None:
    m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?$", iso or "")
    if not m:
        return None
    if m.group(5):  # med tidszon: räkna om till husets tid
        dt = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}:{m.group(4)}{m.group(5).replace('Z', '+00:00')}")
        dt = dt.astimezone(tz)
        return dt.date().isoformat(), dt.strftime("%H:%M")
    return m.group(1), f"{m.group(2)}:{m.group(3)}"  # utan tidszon: redan husets lokala tid


def _genre(title: str, product_type: str, default: str) -> str:
    """Titeln först; husets produkttyp ("Mainstage Opera", "Community Concerts") bara när titeln inte säger något."""
    g = guess_genre({"title": title}, "")
    if g == "Övrigt" and product_type:
        g = guess_genre({"title": product_type}, "")
    return default if g == "Övrigt" else g


def productions(host: str, days: int = 550) -> list[dict]:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    s.get(f"https://{host}/events", timeout=TIMEOUT).raise_for_status()  # ger sessionskakan som API:t vill ha
    start = datetime.now(ZoneInfo("UTC")) - timedelta(days=1)
    body = {"startDate": start.strftime("%Y-%m-%dT00:00"), "endDate": (start + timedelta(days=days)).strftime("%Y-%m-%dT00:00"),
            "productionSeasonIdFilter": [], "keywordIds": None}
    r = s.post(f"https://{host}/api/products/productionseasons", json=body, timeout=60,
               headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
    r.raise_for_status()
    d = r.json()
    return (d.get("productions") if isinstance(d, dict) else d) or []


def parse(house: dict, cfg: dict, prods: list[dict]) -> list[Performance]:
    tz = ZoneInfo(house["tz"])
    exclude = re.compile(cfg["exclude"], re.I) if cfg.get("exclude") else None
    skip = re.compile(cfg["skip"], re.I) if cfg.get("skip") else None
    only = re.compile(cfg["only"], re.I) if cfg.get("only") else None
    today = today_in(tz).isoformat()
    out, seen = [], set()
    for prod in prods:
        ptitle_raw = prod.get("productionTitle") or ""
        desc = clean(prod.get("description") or "")[:300]
        for perf in prod.get("performances") or []:
            if perf.get("isPerformanceVisible") is False:
                continue
            raw = perf.get("performanceTitle") or ""
            # Produktionens titel är oftast bäst ("Don Giovanni" i stället för "Don Giovanni Miami Sunday Matinee");
            # föreställningens titel används när produktionen är en samlingsrubrik ("Events", "Studio Series").
            base, own = tidy_title(ptitle_raw), tidy_title(raw)
            title = own if (not base or _GENERIC_PROD.match(base)) else base
            title = re.sub(r"\s+-\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*$", "", title or own)
            title = _BY_COMPOSER.sub("", uncap(title))
            venue = ""
            mv = re.match(r"(.+?)\s+-\s+(.*\b(Library|Center|Centre|Hall|Theat(er|re)|Church|Museum|Park|Consulate)\b.*)$", title)
            if mv:
                title, venue = mv.group(1), mv.group(2)
            city = ""
            m = re.match(r"(.+?)\s+[-–]\s+(Phoenix|Tucson|Richmond|Norfolk|Fairfax|Tampa|Fort Lauderdale|Miami|"
                         r"Tacoma|St\.? Paul|Fort Worth)$", title)
            if m:
                title, city = m.group(1), m.group(2)
            blob = " ".join([raw, ptitle_raw])
            if not title or _SKIP.search(blob) or _SKIP.search(title) or (exclude and exclude.search(title)) or (skip and skip.search(blob)):
                continue
            if only and not only.search(blob):
                continue
            when = _local(perf.get("iso8601DateString") or "", tz) or _local(perf.get("performanceDate") or "", tz)
            if not when or when[0] < today:
                continue
            key = (title.lower(), when)
            if key in seen:
                continue
            seen.add(key)
            ticket = perf.get("actionUrl") or prod.get("productionSeasonActionUrl") or ""
            out.append(Performance(
                house_id=house["id"], title=title, date=when[0], time=when[1],
                # Beskrivningen används inte: den nämner ofta annat ("perfect for children", "concert version")
                genre=_genre(title, perf.get("productTypeName") or "", cfg.get("genre", "Opera")),
                venue=venue,
                city="" if city.lower() == house["city"].lower() else city,
                url=prod.get("productionSeasonActionUrl") or ticket or house["web"], ticket_url=ticket,
                status=_status(perf),
            ))
    return out


def fetch_house(house: dict, cfg: dict) -> list[Performance]:
    return parse(house, cfg, productions(cfg["tnew"]))
