"""L'Auditori (Barcelona) läses in för hand: webbplatsens certifikatkedja går inte att verifiera, så hämtningen
kommer inte åt den (och certifikatkontrollen stängs inte av).

Öppna https://www.auditori.cat/en/esdeveniments/ i webbläsaren, scrolla/klicka "Load more" tills hela listan syns och
spara sidan (Spara sida som, hela sidan) i Hämtade filer, t.ex. "Esdeveniments - L'Auditori.html". Kör sedan:
  python3 scraper/manual/auditori_from_html.py ~/Downloads/*Esdeveniments\\ -\\ L\\'Auditori*.html
Skriver scraper/manual/auditori-barcelona.json, som hämtningen läser (fetch_manual). Kommande konserter som redan
finns i filen behålls om de inte finns på de nya sidorna.

Varje evenemang är en article.a-auditori-card med kategori ("Symphonic / OBC", "Chamber", "Jazz",
"Educational / Families" …), rubrik (h3), medverkande/verk och en kolumn med datum ("December 22 and 23, 2026 ·
8.00 p.m." / "December 28, 2026; April 3 and 4, 2027"), sal (Sala 1 Pau Casals, Sala 2 Oriol Martorell, Sala 3
Tete Montoliu, Sala 4 Alicia de Larrocha) och pris. Utställningar, perioder ("From … to …"),
skolföreställningar, Apropa Cultura, singer-songwriter-serierna och konserter utanför huset tas inte med. Datum kan
också stå på katalanska ("13 de gener de 2027 · 19.00 h").
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "auditori-barcelona.json"
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_MON = {m: i for i, m in enumerate(_MONTHS, 1)}
_CA = {"gener": 1, "febrer": 2, "març": 3, "abril": 4, "maig": 5, "juny": 6, "juliol": 7, "agost": 8, "setembre": 9,
       "octubre": 10, "novembre": 11, "desembre": 12}
_CA_DATE = re.compile(r"(\d{1,2}) d['e ]\s*(" + "|".join(_CA) + r")\s+del?\s+(20\d\d)", re.I)
# Bara salarna i L'Auditori och Museu de la Música i samma byggnad; konserter i kyrkor, andra städer m.m. hoppas över.
_HALLS = re.compile(r"^(?:Escenari )?Sala [1-4]\b|Museu de la Música", re.I)
# Skolföreställningar, Apropa Cultura (för sociala organisationer), singer-songwriter-serierna och Subsònic (elektronik).
_SKIP_CAT = re.compile(r"Schools|APROPA|^Social$|Sit Back|Escenes|Subsònic", re.I)
_PART = re.compile(r"(" + "|".join(_MONTHS) + r")\s+((?:\d{1,2}(?!\d)(?:\s*(?:,|and|&)\s*(?!20\d\d))?)+?)\s*(?:,\s*(20\d\d))?(?=\s*(?:;|and\s+[a-z]|·|$))",
                   re.I)
_TIME = re.compile(r"(\d{1,2})(?:[.:](\d\d))?\s*([ap])\.?\s*m\b\.?|(\d{1,2})[:.](\d\d)\s*h\b|(\d{1,2}):(\d\d)", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _times(text: str) -> list[str]:
    out = []
    for m in _TIME.finditer(text):
        if m.group(4) or m.group(6):
            h, mi = (m.group(4), m.group(5)) if m.group(4) else (m.group(6), m.group(7))
            out.append(f"{int(h):02d}:{mi}")
        else:
            h = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "p" else 0)
            out.append(f"{h:02d}:{m.group(2) or '00'}")
    return list(dict.fromkeys(out))


def _dates(text: str, today: date) -> list[date]:
    """"December 22 and 23, 2026" / "December 21, 2026 and January 25, 2027" / "December 28, 2026; April 3 and 4,
    2027". Delar utan år får årtalet från nästa del som har ett, annars räknas det fram."""
    head = text.split("·")[0]
    ca = [date(int(y), _CA[mo.lower()], int(d)) for d, mo, y in _CA_DATE.findall(head)]
    if ca:
        return ca
    parts = [(m.group(1).lower(), [int(x) for x in re.findall(r"\d{1,2}", m.group(2))], m.group(3)) for m in _PART.finditer(head)]
    out, year = [], None
    for i in range(len(parts) - 1, -1, -1):  # bakifrån: året står efter sista dagen
        mon, days, y = parts[i]
        year = int(y) if y else year
        for d in days:
            yy = year or (today.year if _MON[mon] >= today.month - 1 else today.year + 1)
            try:
                out.append(date(yy, _MON[mon], d))
            except ValueError:
                pass
    return sorted(out)


def parse(html: str, today: date) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article.a-auditori-card"):
        h3 = art.find("h3")
        a = art.find("a", href=re.compile(r"/esdeveniment/"))
        cols = art.select(".a-auditori-card-info > div")
        if not h3 or not a or len(cols) < 2:
            continue
        cat = clean(cols[0].find("div").get_text(" ")) if cols[0].find("div") else ""
        info = [clean(x.get_text(" ")) for x in cols[1].find_all("div", recursive=False)]
        when = info[0] if info else ""
        if re.match(r"from\b", when, re.I) or re.search(r"exhibition|exposici", cat, re.I) or _SKIP_CAT.search(cat):
            continue
        venue = next((x for x in info[1:] if _HALLS.search(x)), "")
        if not venue:
            continue
        venue = re.sub(r"^Escenari |\s*\+.*$", "", venue)
        extra = clean(cols[0].select_one(".a-flex-1").get_text(" ")) if cols[0].select_one(".a-flex-1") else ""
        title = clean(h3.get_text(" "))
        genre = ("Barn & familj" if re.search(r"famil|educational", cat, re.I) else
                 "Jazz" if re.search(r"jazz", cat, re.I) else
                 "Recital" if re.search(r"recital", cat, re.I) else
                 "Kammarmusik" if re.search(r"chamber|cambra|early music|new music", cat, re.I) else
                 "Orkester" if re.search(r"symphon|simf|original sound", cat, re.I) else "")
        for d in _dates(when, today):
            for hm in _times(when) or [""]:
                out.append({"title": title, "date": d.isoformat(), "time": hm, "genre": genre, "venue": venue,
                            "url": a["href"], "note": " · ".join(x for x in (cat, extra) if x)[:300]})
    return out


def main(paths: list[str]) -> None:
    today = date.today()
    rows: dict[tuple, dict] = {}
    if OUT.exists():
        for r in json.loads(OUT.read_text(encoding="utf-8")):
            if r["date"] >= today.isoformat():
                rows[(r["title"], r["date"], r["time"])] = r
    n = 0
    for p in paths:
        for r in parse(Path(p).read_text(encoding="utf-8", errors="replace"), today):
            if r["date"] >= today.isoformat():
                rows[(r["title"], r["date"], r["time"])] = r
                n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
