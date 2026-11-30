"""Ateneul Român (Filarmonica „George Enescu”, București) läses in för hand: programsidan laddas helt med JavaScript,
så hämtningen ser ingen konsert.

Öppna https://filarmonicaenescu.ro/en/evenimente (eller /ro/evenimente) i webbläsaren, scrolla tills hela listan
syns och spara sidan (Spara sida som, hela sidan) i Hämtade filer, t.ex. "Events and Tickets - George Enescu
Philharmonic.html". Kör sedan:
  python3 scraper/manual/enescu_from_html.py ~/Downloads/*George\\ Enescu\\ Philharmonic*.html
Skriver scraper/manual/ateneul-roman.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i
filen behålls om de inte finns på de nya sidorna.

Varje konsert är en article#event-N med veckodag, dag och månad (utan år; året räknas fram från dagens datum),
start- och sluttid (time), "The Romanian Athenaeum" + sal, rubrik (h2 i länken till /eveniment/...), ensemble (h6)
och medverkande (p). "Sold Out" på knappen blir status utsåld. Bara konserter i Athenaeum tas med; festival-
presentationerna längst ned saknar datum och hoppas över.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "ateneul-roman.json"
_MON = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
     "december"], 1)}
_MON.update({m: i for i, m in enumerate(
    ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie",
     "noiembrie", "decembrie"], 1)})
# Rubriker som bara säger vilken sorts konsert det är; då läggs dirigent/solist/ensemble till.
_GENERIC = re.compile(r"^(symphonic|vocal-symphonic|chamber music|chamber|concert simfonic|concert vocal-simfonic|"
                      r"recital|tuesday nights|marțile|concert)\b.*?(concert|recital|nights)?$", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _year(day: int, mon: int, today: date) -> str:
    d = date(today.year, mon, day)
    if d < today - timedelta(days=60):
        d = date(today.year + 1, mon, day)
    return d.isoformat()


def parse(html: str, today: date) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article[id^=event-]"):
        head = [clean(p.get_text(" ")) for p in art.select("div.flex.flex-col > div:first-child > p")][:3]
        times = [clean(t.get_text()) for t in art.find_all("time")]
        a = art.find("a", href=re.compile(r"/eveniment/"))
        if len(head) < 3 or not head[1].isdigit() or head[2].lower() not in _MON or not times or not a:
            continue
        place = [clean(p.get_text(" ")) for p in art.select("div.flex.flex-col > div:last-child > p")]
        if not place or "athenaeum" not in place[0].lower() and "ateneul" not in place[0].lower():
            continue
        h2, h6 = a.find("h2"), art.find("h6")
        title = clean(h2.get_text(" ") if h2 else a.get_text(" "))
        people = [clean(p.get_text(" ")) for p in a.find_parent("div").find_all("p")]
        names = [clean(s.get_text(" ")) for s in a.find_parent("div").find_all("strong")]
        ens = clean(h6.get_text(" ")) if h6 else ""
        if _GENERIC.match(title):
            who = names[0] if names else ens
            if who:
                title = f"{title} – {who}"
        buttons = " ".join(b.get_text(" ") for b in art.find_all("button"))
        out.append({
            "title": title, "date": _year(int(head[1]), _MON[head[2].lower()], today), "time": times[0],
            "genre": "", "venue": place[1] if len(place) > 1 else "", "url": a["href"],
            "note": " · ".join(x for x in [ens] + people if x),
            "status": "utsalt" if re.search(r"sold out|epuizat", buttons, re.I) else "",
        })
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
            rows[(r["title"], r["date"], r["time"])] = r
            n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
