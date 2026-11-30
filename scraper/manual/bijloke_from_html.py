"""De Bijloke (Gent) läses in för hand: webbplatsen (nu www.bijloke.be) ställer automatiska besök i kö (BunnyCDN),
och den kringgås inte.

Spara agendasidorna i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, t.ex.
  https://www.bijloke.be/nl/programma         -> "Agenda _ de Bijloke1.html"
  (nästa sida i listan, spara igen)            -> "Agenda _ de Bijloke2.html"  osv.
Kör sedan:  python3 scraper/manual/bijloke_from_html.py ~/Downloads/Agenda\\ _\\ de\\ Bijloke*.html
Skriver scraper/manual/de-bijloke.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i filen
behålls om de inte finns på de nya sidorna.

Samma plattform som De Doelen: li.eventCard med titel, undertitel, sal, starttid i data-event-start och husets
genretaggar (Klassiek, Symfonisch, Oude muziek, Nieuwe muziek, Kamermuziek, Vocaal, Piano, Jazz, Familie, Global,
In gesprek …). Bara kort med en musiktagg tas med; rundvisningar, samtal och Global utan annan tagg hoppas över.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "de-bijloke.json"
_START = re.compile(r"(20\d\d-\d\d-\d\d) (\d\d:\d\d)")
_KEEP = {"klassiek", "symfonisch", "oude muziek", "nieuwe muziek", "kamermuziek", "vocaal", "piano", "jazz"}
# Husets tagg -> appens genre (i den ordningen); oude/nieuwe muziek avgörs i hämtningen ur titeln
_GENRE = [("familie", "Barn & familj"), ("jazz", "Jazz"), ("symfonisch", "Orkester"), ("vocaal", "Kör & vokal"),
          ("kamermuziek", "Kammarmusik"), ("piano", "Recital")]
_STATUS = re.compile(r"^(?:uitverkocht|verplaatst|geannuleerd|afgelast|laatste tickets)\s*\|\s*", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for li in soup.select("li.eventCard"):
        tags = {clean(a.get_text()).lower() for a in li.select(".genres__link")}
        if not tags & _KEEP:
            continue
        btn = li.select_one("[data-event-start]")
        m = _START.search(btn["data-event-start"]) if btn else None
        title_el = li.select_one("h3.title")
        if not m or not title_el:
            continue
        link = li.select_one("a.desc[href]")
        sub = li.select_one(".subtitle")
        venue = li.select_one(".venue")
        place = li.select_one(".location")
        place = clean(place.get_text(" ")) if place else ""
        hall = clean(venue.get_text(" ")) if venue else ""
        if place and not place.startswith("Muziekcentrum De Bijloke"):
            hall = place  # konserter i kyrkor m.m. utanför huset
        out.append({
            "title": _STATUS.sub("", clean(title_el.get_text(" "))), "date": m.group(1), "time": m.group(2),
            "genre": next((g for t, g in _GENRE if t in tags), ""),
            "venue": hall,
            "url": link["href"].split("?")[0] if link else "https://www.bijloke.be/nl/programma",
            # Undertiteln och taggarna används bara som sammanhang för genren
            "note": " · ".join(x for x in (clean(sub.get_text(" ")) if sub else "", *sorted(tags)) if x),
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
