"""Müpa Budapest läses in för hand: kalendern fylls i med skript i webbläsaren, så den vanliga hämtningen ser inga konserter.

Spara månadssidorna i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, t.ex.
  https://mupa.hu/en/events/event-calendar/2027/1   -> "Event Calendar - Müpa1.html"
  https://mupa.hu/en/events/event-calendar/2027/2   -> "Event Calendar - Müpa2.html"  osv.
Kör sedan:  python3 scraper/manual/mupa_from_html.py ~/Downloads/Event\\ Calendar\\ -\\ Müpa*.html
Skriver scraper/manual/mupa-budapest.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i filen
behålls om de inte finns på de nya sidorna.

Varje konsertlänk har genren och tiden i adressen:
  https://mupa.hu/en/program/<genre>/<namn>-2026-12-28_19-30-<sal>
Genrer på Müpa: classical-music-opera-theatre, world-music-jazz-popular-music, family-and-youth-events,
dance-contemporary-circus, literature-cinema-fine-arts. De två sista tas inte med; jazz/pop sorteras sedan i hämtningen.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "mupa-budapest.json"
_LINK = re.compile(r"https://mupa\.hu/en/program/([a-z-]+)/(.+?)-(20\d\d-\d\d-\d\d)_(\d\d)-(\d\d)(?:-(.*))?$")
_SKIP_GENRES = {"dance-contemporary-circus", "literature-cinema-fine-arts"}
_GENRE_HINT = {"classical-music-opera-theatre": "klassisk", "world-music-jazz-popular-music": "",
               "family-and-youth-events": "familj"}


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for a in soup.select('a[href^="https://mupa.hu/en/program/"]'):
        m = _LINK.match(a["href"].split("?")[0].rstrip("/"))
        if not m or a["href"] in seen:
            continue
        seen.add(a["href"])
        cat, _slug, day, hh, mi, _room = m.groups()
        if cat in _SKIP_GENRES:
            continue
        h3 = a.find("h3")
        title = clean(h3.get_text(" ")) if h3 else ""
        if not title:
            continue
        venue_el = a.select_one("p.mt-3")
        genre_el = a.select_one("p.italic")
        out.append({
            "title": title, "date": day, "time": f"{hh}:{mi}",
            # Müpas egen kategori som sammanhang; "jazz" i titeln/kategorin avgör jazz eller pop i hämtningen
            # Familjeprogrammet är mest cirkus och workshops: genren avgörs i hämtningen (strict), inte här
            "genre": "",
            "venue": clean(venue_el.get_text(" ")) if venue_el else "",
            "url": a["href"],
            # Kategorin "World music, jazz, popular music" säger inte om det är jazz: där avgör titeln (annars bort)
            "note": _GENRE_HINT.get(cat, ""),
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
