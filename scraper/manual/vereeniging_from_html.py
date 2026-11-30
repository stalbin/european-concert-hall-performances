"""Concertgebouw De Vereeniging (Nijmegen) läses in för hand: webbplatsen har ett bot-skydd (Bunny Shield) som stänger
ute automatiska hämtningar, och det kringgås inte.

Spara programsidan i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, en fil per sida i listan, t.ex.
  https://www.stadsschouwburgendevereeniging.nl/programma?start=2026-11-30&end=2027-06-27
  -> "1Agenda _ Stadsschouwburg Nijmegen en Concertgebouw De Vereeniging.html", "2Agenda _ …" osv.
Kör sedan:  python3 scraper/manual/vereeniging_from_html.py ~/Downloads/*Agenda\\ _\\ Stadsschouwburg\\ Nijmegen*.html
Skriver scraper/manual/de-vereeniging.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i
filen behålls om de inte finns på de nya sidorna.

Varje föreställning är ett li.eventCard med titel (h3.title), undertitel, serie (.supertitle), "ma 30 nov ’26" (.start),
tid (.time), sal (.venue) och husets genretaggar (.genres__link). Bara taggen "klassieke muziek" i De Vereeniging tas med;
Stadsschouwburg (teatern), "theaterconcert" (pop), cabaret, dans och musikaler hoppas över. Lunchkonserter i kyrkor
utanför huset tas inte heller med.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "de-vereeniging.json"
_MON = {m: i for i, m in enumerate(["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"], 1)}
_DATE = re.compile(r"(\d{1,2})\s+([a-z]{3})\w*\s+[’'](\d\d)")


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for li in soup.select("li.eventCard"):
        g = lambda c: clean(li.select_one(c).get_text(" ")) if li.select_one(c) else ""
        tags = {clean(a.get_text()).lower() for a in li.select(".genres__link")}
        venue = g(".venue")
        m = _DATE.search(g(".top-date .start") or g(".start"))
        if "klassieke muziek" not in tags or not venue.lower().startswith("de vereeniging") or not m:
            continue
        mo = _MON.get(m.group(2))
        tm = re.search(r"\d{1,2}:\d\d", g(".top-date .time") or g(".time"))
        a = li.select_one("a.desc[href]")
        sub, ser = g(".subtitle"), g(".supertitle")
        out.append({
            "title": g("h3.title"), "date": f"20{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}",
            "time": tm.group(0) if tm else "",
            "genre": "Barn & familj" if "familie" in tags else "",
            "venue": re.sub(r"\s*-\s*(vrije plaatskeuze|genummerd|vaste plaatsen).*$", "",
                            re.sub(r"^De Vereeniging\s*", "", venue), flags=re.I),
            "url": a["href"] if a else "https://www.stadsschouwburgendevereeniging.nl/programma",
            "note": " · ".join(x for x in (sub, ser) if x),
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
