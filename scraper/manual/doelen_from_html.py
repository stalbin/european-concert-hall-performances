"""De Doelen (Rotterdam) läses in för hand: webbplatsen har ett bot-skydd (Bunny Shield) som stänger ute automatiska
hämtningar, och det kringgås inte.

Spara agendasidorna i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, t.ex.
  https://www.dedoelen.nl/nl/agenda           -> "Agenda _ de Doelen1.html"
  (bläddra vidare / "meer laden" och spara igen) -> "Agenda _ de Doelen2.html"  osv.
Kör sedan:  python3 scraper/manual/doelen_from_html.py ~/Downloads/Agenda\\ _\\ de\\ Doelen*.html
Skriver scraper/manual/de-doelen.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i filen
behålls om de inte finns på de nya sidorna.

Varje konsert är ett li.eventCard med titel (h3.title), undertitel (artist/ensemble), sal (.venue), De Doelens egna
genretaggar (klassiek, jazz, pop, global, talk, live in concert ...) och starttiden i data-event-start. Program som
spelas flera gånger har en knapp med data-event-start per föreställning (i li.subshow), och varje blir en rad.
Bara kort med taggen klassiek eller jazz tas med; resten (pop, global, talk, filmkonserter) hoppas över.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "de-doelen.json"
_START = re.compile(r"(20\d\d-\d\d-\d\d) (\d\d:\d\d)")
_KEEP = {"klassiek", "jazz"}
# Statusord före titeln, t.ex. "uitverkocht | Eindejaarsconcert"
_STATUS = re.compile(r"^(?:uitverkocht|verplaatst|geannuleerd|afgelast|extra voorstelling|laatste kaarten)\s*\|\s*", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for li in soup.select("li.eventCard"):
        tags = {clean(a.get_text()).lower() for a in li.select(".genres__link")}
        if not tags & _KEEP:
            continue
        title_el = li.select_one("h3.title")
        link = li.select_one("a.desc[href]") or li.select_one("a[href*='/agenda/']")
        if not title_el:
            continue
        sub = li.select_one(".subtitle")
        venue = li.select_one(".venue")
        url = link["href"].split("?")[0] if link else "https://www.dedoelen.nl/nl/agenda"
        base = {
            "title": _STATUS.sub("", clean(title_el.get_text(" "))),
            # De Doelens tagg orkest/jazz ger genren; annars avgörs den i hämtningen ur titel och undertitel
            "genre": ("Orkester" if "orkest" in tags and not re.search(r"vocale|koor|choir", title_el.get_text(), re.I) else "Jazz" if "klassiek" not in tags else ""),
            "venue": clean(venue.get_text(" ")) if venue else "",
            "url": url,
            # Undertiteln och taggarna (t.ex. orgel, ensemble) används bara som sammanhang för genren
            "note": " · ".join(x for x in (clean(sub.get_text(" ")) if sub else "",
                                           *sorted(tags & {"orgel", "ensemble", "familie"})) if x),
        }
        # Program som spelas flera gånger ("vr 29 jan 27 en zo 31 jan 27", "Meerdere tijdstippen") har en
        # li.subshow per föreställning, var och en med sin egen knapp med data-event-start; ta med alla.
        starts = []
        for btn in li.select("[data-event-start]"):
            m = _START.search(btn["data-event-start"])
            if m and m.groups() not in starts:
                starts.append(m.groups())
        for d, t in starts:
            out.append({**base, "date": d, "time": t})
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
