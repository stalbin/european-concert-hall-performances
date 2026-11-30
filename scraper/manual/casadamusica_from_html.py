"""Casa da Música (Porto) läses in för hand: agendan laddas sida för sida med JavaScript, så hämtningen ser bara
några få konserter.

Öppna https://casadamusica.com/agenda/ i webbläsaren och spara varje sida (Spara sida som, hela sidan) i Hämtade
filer; webbläsaren döper dem till "Agenda - Page N of M - Casa da Música.html". Kör sedan:
  python3 scraper/manual/casadamusica_from_html.py ~/Downloads/*Agenda*Casa\\ da\\ M*.html
Skriver scraper/manual/casa-da-musica.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns
i filen behålls om de inte finns på de nya sidorna.

Varje föreställning är ett rutnät (div.grid) med <time datetime="2027-03-16 19:30:00">, sal (Sala Suggia, Sala 2,
...), rubrik (h2 > a, länk till /event/...), en underrubrik (ofta husets ensemble) och en ingress. Kortet har ingen
genre; husets egna ensembler ger genren, resten klassas av hämtningen (huset är strict, så pop/rock faller bort). Sala de Ensaio 2 (workshops och
babykonserter) och skolkonserter tas inte med.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "casa-da-musica.json"
_ENSEMBLES = [(re.compile(r"Coro Infantil", re.I), "Barn & familj"),
              (re.compile(r"Orquestra Sinf[oó]nica|Orquestra Barroca", re.I), "Orkester"),
              (re.compile(r"\bCoro\b", re.I), "Kör & vokal"),
              (re.compile(r"Remix Ensemble", re.I), "Kammarmusik")]


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def title_of(a) -> str:
    return clean(a.get_text(" "))


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for t in soup.select("time.text-lg[datetime]"):
        card = t.find_parent("div", class_="grid")
        h2 = card.find("h2") if card else None
        a = h2.find("a", href=True) if h2 else None
        m = re.match(r"(20\d\d-\d\d-\d\d)[ T](\d\d:\d\d)", t["datetime"])
        if not a or not m:
            continue
        venue_box = t.find_parent("div", class_="flex-col").find_next_sibling("div")
        venue = clean(venue_box.find("div").get_text(" ")) if venue_box and venue_box.find("div") else ""
        sub_el = h2.find_next_sibling("div")
        sub = clean(sub_el.get_text(" ")) if sub_el and "description" != sub_el.get("itemprop") else ""
        desc_el = card.find(attrs={"itemprop": "description"})
        desc = clean(desc_el.get_text(" ")) if desc_el else ""
        if re.search(r"Ensaio", venue) or re.search(r"concerto escolar", f"{title_of(a)} {sub}", re.I):
            continue  # Sala de Ensaio: workshops och babykonserter (Casa Educa); skolkonserter
        genre = next((g for rx, g in _ENSEMBLES if rx.search(sub)), "")
        if not genre and re.search(r"fam[ií]lia|crian[cç]a|bebé", f"{sub} {desc}", re.I):
            genre = "Barn & familj"
        title = clean(a.get_text(" "))
        out.append({"title": title, "date": m.group(1), "time": m.group(2), "genre": genre, "venue": venue,
                    "url": re.sub(r"\?.*$", "", a["href"]),
                    "status": "utsalt" if re.search(r"esgotad", card.get_text(" "), re.I) else "",
                    "note": " · ".join(x for x in (sub, desc) if x)[:300]})
    return out


def main(paths: list[str]) -> None:
    today = date.today().isoformat()
    rows: dict[tuple, dict] = {}
    if OUT.exists():
        for r in json.loads(OUT.read_text(encoding="utf-8")):
            if r["date"] >= today:
                rows[(r["title"], r["date"], r["time"])] = r
    n = 0
    for p in paths:
        for r in parse(Path(p).read_text(encoding="utf-8", errors="replace")):
            if r["date"] >= today:
                rows[(r["title"], r["date"], r["time"])] = r
                n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
