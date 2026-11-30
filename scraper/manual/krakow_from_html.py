"""Filharmonia Krakowska läses in för hand: webbplatsen svarar 403 på automatiska hämtningar, och det kringgås inte.

Spara programsidan i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, en fil per sida i listan, t.ex.
  https://www.filharmoniakrakow.pl/public/program?keyword=&fDateFrom=2027-01-01&fDateTo=2027-08-31
  -> "Filharmonia Krakowska1.html", "Filharmonia Krakowska2.html" osv.
Kör sedan:  python3 scraper/manual/krakow_from_html.py ~/Downloads/Filharmonia\\ Krakowska*.html
Skriver scraper/manual/filharmonia-krakowska.json, som hämtningen läser (fetch_manual). Kommande konserter som redan
finns i filen behålls om de inte finns på de nya sidorna.

Varje konsert är en div.repRow med dag (.calendar-date-big), månad-år (.calendar-date, "06-2027"), tid
(.calendar-hour, "h 18:00"), titel (.repRow-title), medverkande och program (.cut-text p) och länken "DETAILS".
Titlarna är ofta seriens namn ("SYMPHONIC CONCERT"); då läggs programmets tonsättare till om de står på en egen rad.
Workshoppar, pappersteater (Kamishibai), gästspel på andra orter och filmmusik tas inte med.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "filharmonia-krakowska.json"
_SKIP = re.compile(r"workshop|warsztat|kamishibai|- warsaw|warszawa|kąśna|tarnów|tarnow|film music|muzyka filmowa", re.I)
_CANCEL = re.compile(r"\s*-\s*(concert cancelled|koncert odwołany)\s*$", re.I)
_DATECHANGE = re.compile(r"\s*-\s*(change of concert date|new concert date|zmiana terminu|nowy termin)!?\s*$", re.I)
_SERIES = re.compile(r"^(symphonic concert|chamber concert|oratorio concert|university concert|special concert|"
                      r"sinfonietta cracovia|musica ars amanda|capella cracoviensis|evening in saski|end of concert season|"
                      r"koncert symfoniczny|koncert kameralny|koncert oratoryjny)$", re.I)
_SMALL = {"of", "in", "and", "the", "a", "with", "da", "di", "van", "der", "la", "i", "w", "z"}


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def nice(t: str) -> str:
    """Rubriker i versaler blir vanlig skrivning ("SYMPHONIC CONCERT" -> "Symphonic Concert")."""
    if not t.isupper():
        return t
    words = t.lower().split(" ")
    return " ".join(w if (i and w in _SMALL) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for r in soup.select("div.repRow"):
        d, my, hr, t = (r.select_one(c) for c in (".calendar-date-big", ".calendar-date", ".calendar-hour", ".repRow-title"))
        if not (d and my and t):
            continue
        m = re.match(r"(\d\d)-(20\d\d)", clean(my.get_text()))
        if not m:
            continue
        lines = [clean(p.get_text(" ")) for p in r.select(".cut-text p") if clean(p.get_text(" "))]
        # Seriernas engelska namn "Musical boBases" och "Musical Bridges Project" skulle fastna i musikalfiltret;
        # de polska originalnamnen används i stället.
        lines = [x.replace("Musical Bridges Project", "Muzyczne Mosty") for x in lines]
        raw = re.sub(r"(?i)musical bobases", "Muzyczne Bobasy", clean(t.get_text(" ")))
        raw = re.sub(r"(?i)musica da camera, musicmusica.*","MUSICA DA CAMERA, MUSICA DA CHIESA", raw)
        text = raw + " " + " ".join(lines)
        if _SKIP.search(text):
            continue
        status = "installt" if _CANCEL.search(raw) else ""
        title = nice(_DATECHANGE.sub("", _CANCEL.sub("", raw)))
        composers = lines[-1] if lines and "–" not in lines[-1] and " - " not in lines[-1] and len(lines[-1]) < 70 else ""
        if (_SERIES.match(title) and composers and "orchestra" not in composers.lower()
                and composers.lower() not in title.lower()):
            title = f"{title}: {composers}"
        tm = re.search(r"(\d\d):(\d\d)", hr.get_text() if hr else "")
        a = r.select_one("a.get-content[href]")
        kids = re.search(r"stories written with music|bobasy|dla dzieci|for children", raw, re.I)
        out.append({
            "title": title, "date": f"{m.group(2)}-{m.group(1)}-{int(clean(d.get_text())):02d}",
            "time": "" if not tm or tm.group(0) == "00:00" else tm.group(0),
            "genre": "Barn & familj" if kids else "Recital" if re.search(r"organ music|organow", raw, re.I) else "",
            "venue": "Hotel Saski" if "saski" in raw.lower() else "",
            "url": a["href"] if a else "https://www.filharmoniakrakow.pl/public/program",
            "status": status,
            "note": " · ".join(lines)[:300],
        })
    return out


def main(paths: list[str]) -> None:
    rows: dict[tuple, dict] = {}
    today = date.today().isoformat()
    if OUT.exists():
        for r in json.loads(OUT.read_text(encoding="utf-8")):
            if r["date"] >= today:
                rows[(r["title"], r["date"], r["time"])] = r
    n = 0
    for p in paths:
        for r in parse(Path(p).read_text(encoding="utf-8", errors="replace")):
            rows[(r["title"], r["date"], r["time"])] = r
            n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
