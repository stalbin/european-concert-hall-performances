"""Gemensamma hjälpfunktioner för alla konserthus-hämtare."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, asdict, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests

# Datum och klockslag gäller alltid husets lokala tid (husets "tz" i houses.py), aldrig datorns eller
# GitHubs tid. EARLIEST_TZ är den tidszon där dygnet börjar sist: "idag" där är det tidigaste "idag"
# någonstans på jorden, så den används som försiktig gräns när husets egen tidszon inte är känd.
EARLIEST_TZ = "Etc/GMT+12"
USER_AGENT = ("Mozilla/5.0 (compatible; EuropeanConcertHalls/1.0; "
              "+https://github.com/Stalbin/european-concert-hall-performances)")
TIMEOUT = 30

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-GB,en;q=0.9,de;q=0.8,fr;q=0.7"})


def get(url: str, **kwargs) -> requests.Response:
    resp = _session.get(url, timeout=TIMEOUT, **kwargs)
    resp.raise_for_status()
    return resp


def get_text(url: str, **kwargs) -> str:
    resp = get(url, **kwargs)
    resp.encoding = resp.encoding or "utf-8"
    if resp.encoding.lower() == "iso-8859-1":
        resp.encoding = "utf-8"
    return resp.text


def get_json(url: str, headers: dict | None = None, **kwargs):
    return get(url, headers={"Accept": "application/json", **(headers or {})}, **kwargs).json()


@dataclass
class Performance:
    house_id: str          # t.ex. "kungliga-operan"
    title: str
    date: str              # YYYY-MM-DD i husets lokala tid
    time: str = ""         # HH:MM i husets lokala tid, eller tomt
    genre: str = "Övrigt"
    venue: str = ""
    city: str = ""
    url: str = ""          # infosida om föreställningen
    ticket_url: str = ""   # direktlänk till biljettköp
    status: str = ""       # "", "utsalt", "installt", "fa-biljetter"
    note: str = ""         # t.ex. "Premiär"
    id: str = field(default="")
    # Samma föreställning på andra språk, när operahuset har det: {"sv": "...", "en": "..."}
    titles: dict = field(default_factory=dict)
    urls: dict = field(default_factory=dict)
    venues: dict = field(default_factory=dict)

    def finalize(self) -> "Performance":
        self.title = uncap(clean(self.title))
        self.venue = clean(self.venue)
        self.note = clean(self.note)
        # Kända anteckningar lagras som nycklar så att appen kan visa dem på användarens språk
        if self.note.lower() in ("premiär", "premiere", "premiär!"):
            self.note = "premiere"
        # Konserthusens genrer (sources/genres.py) sätts av hämtarna; övriga tolkas som förut
        if self.genre not in CONCERT_GENRES:
            self.genre = normalize_genre(self.genre, self.title)
        self.titles = {k: clean(v) for k, v in self.titles.items() if clean(v)}
        self.venues = {k: clean(v) for k, v in self.venues.items() if clean(v)}
        self.urls = {k: v for k, v in self.urls.items() if v}
        if not self.id:
            slug = re.sub(r"[^a-z0-9]+", "-", self.title.lower()).strip("-")[:40]
            if not slug:  # titlar utan latinska bokstäver (kyrilliska, grekiska …): kort hash av titeln
                import hashlib
                slug = hashlib.sha1(self.title.encode()).hexdigest()[:10]
            self.id = f"{self.house_id}:{self.date}:{self.time.replace(':', '')}:{slug}"
        return self

    def to_dict(self) -> dict:
        d = asdict(self)
        out = {
            "id": d["id"],
            "house": d["house_id"],
            "title": d["title"],
            "date": d["date"],
            "time": d["time"],
            "genre": d["genre"],
            "venue": d["venue"],
            "city": d["city"],
            "url": d["url"],
            "ticketUrl": d["ticket_url"],
            "status": d["status"],
            "note": d["note"],
        }
        for k in ("titles", "urls", "venues"):
            if d[k]:
                out[k] = d[k]
        return out


_SMALL_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with",
                "de", "del", "la", "le", "les", "et", "di", "y", "en", "auf", "und"}


def uncap(t: str) -> str:
    """'LA TRAVIATA' -> 'La Traviata'. Titlar som husen skriver med versaler skrivs om; övriga lämnas."""
    if not (t.isupper() and len(re.sub(r"\W", "", t)) > 4):
        return t
    words = t.lower().split()
    out = " ".join(w if (i and w in _SMALL_WORDS) else w[:1].upper() + w[1:] for i, w in enumerate(words))
    out = re.sub(r"\b(Ii|Iii|Iv|Vi|Hgo|Usa|Nyc|Hms)\b", lambda m: m.group(1).upper(), out)
    return re.sub(r"([-(/\"“])(\w)", lambda m: m.group(1) + m.group(2).upper(), out)


def clean(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("­", "")  # mjukt bindestreck
    return re.sub(r"\s+", " ", s).strip()


# Konserthusens genrer i appen (samma lista som sources/genres.py)
CONCERT_GENRES = ["Orkester", "Kammarmusik", "Recital", "Kör & vokal", "Opera", "Jazz", "Barn & familj", "Övrigt"]

# Operahusens genrer (de gemensamma hämtarna använder dem; de översätts sedan i sources/genres.py)
GENRES = ["Opera", "Operett", "Balett/dans", "Musikal", "Konsert", "Barn & unga", "Övrigt"]

# Svenska, danska och norska ord. Ordningen spelar roll vid delträffar (första träff vinner).
_GENRE_MAP = {
    "opera": "Opera",
    "operett": "Operett",
    "operette": "Operett",
    "balett": "Balett/dans",
    "balett/dans": "Balett/dans",
    "ballet": "Balett/dans",
    "ballett": "Balett/dans",
    "dans": "Balett/dans",
    "musikal": "Musikal",
    "musical": "Musikal",
    "konsert": "Konsert",
    "koncert": "Konsert",
    "klassisk symfoni": "Konsert",
    "kammermusikk": "Konsert",
    "kammermusik": "Konsert",
    "populær": "Konsert",
    "barn": "Barn & unga",
    "børn": "Barn & unga",
    "barn & unga": "Barn & unga",
    "barn och familj": "Barn & unga",
    "barn og unge": "Barn & unga",
    "familj": "Barn & unga",
    "familie": "Barn & unga",
    # finska / färöiska / isländska
    "ooppera": "Opera",
    "operetti": "Operett",
    "baletti": "Balett/dans",
    "tanssi": "Balett/dans",
    "musikaali": "Musikal",
    "konsertti": "Konsert",
    "konsertur": "Konsert",
    "tónleikar": "Konsert",
    "lapsille": "Barn & unga",
    "lapset": "Barn & unga",
    "perhe": "Barn & unga",
}


def normalize_genre(raw: str | None, title: str = "") -> str:
    key = clean(raw).lower()
    if key in _GENRE_MAP:
        return _GENRE_MAP[key]
    for k, v in _GENRE_MAP.items():
        if k in key:
            return v
    t = title.lower()
    if "konsert" in t or "gala" in t:
        return "Konsert"
    return "Övrigt"


SV_MONTHS = {
    "jan": 1, "januari": 1, "feb": 2, "februari": 2, "mar": 3, "mars": 3,
    "apr": 4, "april": 4, "maj": 5, "jun": 6, "juni": 6, "jul": 7, "juli": 7,
    "aug": 8, "augusti": 8, "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    # danska/norska varianter
    "des": 12, "desember": 12, "mai": 5, "marts": 3, "januar": 1, "februar": 2, "august": 8,
}


def month_from_sv(name: str) -> int | None:
    return SV_MONTHS.get(name.lower().strip(". "))


def today_in(tz: str | ZoneInfo) -> date:
    """Dagens datum i en tidszon, t.ex. today_in("America/Los_Angeles")."""
    return datetime.now(tz if isinstance(tz, ZoneInfo) else ZoneInfo(tz)).date()


def iso_to_local(iso: str, tz: str | ZoneInfo) -> tuple[str, str]:
    """'2026-11-27T01:30:00Z' -> ('2026-11-26', '20:30') i husets lokala tid (här America/New_York).
    Tider utan tidszon antas redan vara husets lokala tid."""
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(tz if isinstance(tz, ZoneInfo) else ZoneInfo(tz))
    return dt.date().isoformat(), dt.strftime("%H:%M")
