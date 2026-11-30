"""BBC National Orchestra of Wales läses in för hand: bbc.co.uk/events går inte att hämta automatiskt.

Öppna https://www.bbc.co.uk/bbcnow/events (Calendar, By Month) i webbläsaren och spara varje månad (Spara sida som,
hela sidan) i Hämtade filer; ge gärna filerna ett nummer först ("1BBC National Orchestra of Wales Calendar - By Month
- BBC.html", "2…"), annars skriver webbläsaren över dem. Kör sedan:
  python3 scraper/manual/bbcnow_from_html.py ~/Downloads/*BBC\\ National\\ Orchestra\\ of\\ Wales*.html
Skriver två filer som hämtningen läser (fetch_manual): scraper/manual/bbc-hoddinott-hall.json (konserterna i BBC
Hoddinott Hall och annat i Cardiff) och scraper/manual/brangwyn-hall.json (Brangwyn Hall, Swansea). Turnéer (Norra
Wales, "Out & About", festivaler i England, Kina) tas inte med. Kommande konserter som redan finns i filerna behålls om
de inte finns på de nya sidorna.

Varje dag är ett li.ev-event-calendar__single-date-events med datumrubrik (h3, "Fri 6 Nov 2026") och evenemang
(li.ev-event-calendar__event-summary-container) med tid, namn (länk till bbc.co.uk/events/...), sal ("BBC Hoddinott
Hall, Cardiff"), ingress och programmet (tonsättare + verk) och medverkande.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

DIR = Path(__file__).resolve().parent
OUT = {"Cardiff": DIR / "bbc-hoddinott-hall.json", "Swansea": DIR / "brangwyn-hall.json"}
_MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _genre(title: str, text: str) -> str:
    if re.search(r"family|children|relaxed|sensory|schools?\b", title, re.I):
        return "Barn & familj"
    if re.search(r"\bchorus\b|choir|requiem|messiah|carol", f"{title} {text}", re.I):
        return "Kör & vokal"
    if re.search(r"chamber|quartet|ensemble\b|lunchtime", title, re.I):
        return "Kammarmusik"
    return "Orkester"


def parse(html: str) -> list[tuple[str, dict]]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for day in soup.select("li.ev-event-calendar__single-date-events"):
        h = day.select_one("h3.ev-event-calendar__date")
        m = re.search(r"(\d{1,2}) ([A-Za-z]{3}) (20\d\d)", h.get_text(" ") if h else "")
        if not m or m.group(2).lower() not in _MON:
            continue
        d = date(int(m.group(3)), _MON[m.group(2).lower()], int(m.group(1))).isoformat()
        for ev in day.select("li.ev-event-calendar__event-summary-container"):
            a = ev.select_one(".ev-event-calendar__name a[href]")
            loc = ev.select_one(".ev-event-calendar__event-location")
            loc = clean(loc.get_text(" ")) if loc else ""
            city = next((c for c in OUT if c in loc), "")
            if not a or not city:
                continue
            tm = ev.select_one(".ev-event-calendar__time")
            tm = re.search(r"(\d{1,2}):(\d\d)", tm.get_text(" ") if tm else "")
            title = clean(a.get_text(" "))
            desc = ev.select_one("p.ev-event-calendar__event-description")
            desc = clean(desc.get_text(" ")) if desc else ""
            works = []
            for seg in ev.select("li.ev-act-schedule__performance-segment"):
                comp = seg.select_one(".ev-act-schedule__work-composer-name")
                work = seg.select_one(".ev-act-schedule__performance-work-name")
                if comp and work:
                    works.append(f"{clean(comp.get_text(' ')).split()[-1]}: {clean(work.get_text(' '))}")
            works = list(dict.fromkeys(works))
            out.append((city, {"title": title, "date": d,
                               "time": f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                               "genre": _genre(title, desc), "venue": re.sub(r",\s*(Cardiff|Swansea)$", "", loc),
                               "url": a["href"], "note": " · ".join(x for x in ("; ".join(works), desc) if x)[:300]}))
    return out


def main(paths: list[str]) -> None:
    today = date.today().isoformat()
    rows: dict[str, dict[tuple, dict]] = {c: {} for c in OUT}
    for c, f in OUT.items():
        if f.exists():
            for r in json.loads(f.read_text(encoding="utf-8")):
                if r["date"] >= today:
                    rows[c][(r["title"], r["date"], r["time"])] = r
    n = 0
    for p in paths:
        for c, r in parse(Path(p).read_text(encoding="utf-8", errors="replace")):
            if r["date"] >= today:
                rows[c][(r["title"], r["date"], r["time"])] = r
                n += 1
    for c, f in OUT.items():
        data = sorted(rows[c].values(), key=lambda r: (r["date"], r["time"], r["title"]))
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{c}: {len(data)} kommande i {f}")
    print(f"{n} konserter lästa ur {len(paths)} sidor")


if __name__ == "__main__":
    main(sys.argv[1:])
