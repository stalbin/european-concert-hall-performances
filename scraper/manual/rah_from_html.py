"""Royal Albert Hall (London) läses in för hand: webbplatsen visar en bot-kontroll för automatiska hämtningar, så
hämtningen kommer inte åt den.

Öppna https://www.royalalberthall.com/tickets/ i webbläsaren (What's on, Everything), klicka "Load more" tills hela
listan syns och spara sidan (Spara sida som, hela sidan) i Hämtade filer; webbläsaren döper den till
"What's on_ Everything - Royal Albert Hall.html". Kör sedan:
  python3 scraper/manual/rah_from_html.py ~/Downloads/What*s\\ on_*Royal\\ Albert\\ Hall.html
Skriver scraper/manual/royal-albert-hall.json, som hämtningen läser (fetch_manual). Kommande evenemang som redan finns
i filen behålls om de inte finns på de nya sidorna.

Varje evenemang är ett div.event-item med arrangör ("Royal Philharmonic Orchestra presents"), rubrik (h3),
underrubrik och datum ("Friday 4 December 2026", "Saturday 19 - Thursday 24 December 2026", "Thursday 29 April -
Saturday 1 May 2027"). Listan har inga klockslag och ingen genre: tiden lämnas tom, och hämtningen (huset är strict
med en lång skip-lista) sorterar bort pop, filmkonserter, komik m.m. Perioder längre än två veckor (Cirque du Soleil,
"October - December") tas inte med; kortare perioder blir en rad per dag.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "royal-albert-hall.json"
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_MON = {m: i for i, m in enumerate(_MONTHS, 1)}
_M = "|".join(_MONTHS)
_RANGE = re.compile(rf"(\d{{1,2}})(?:\s+({_M}))?(?:\s+(20\d\d))?\s*-\s*[A-Za-z]*\s*(\d{{1,2}})\s+({_M})\s+(20\d\d)", re.I)
_ONE = re.compile(rf"(\d{{1,2}})\s+({_M})\s+(20\d\d)", re.I)
# Jazzartister som listan inte märker som jazz
_JAZZ = re.compile(r"late night jazz|gregory porter|diana krall|jamie cullum|\bjazz\b", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _dates(text: str) -> list[date]:
    m = _RANGE.search(text)
    if m:
        y1, m1 = int(m.group(6)), _MON[m.group(5).lower()]
        end = date(y1, m1, int(m.group(4)))
        mo = _MON[m.group(2).lower()] if m.group(2) else m1
        y0 = int(m.group(3)) if m.group(3) else (y1 if mo <= m1 else y1 - 1)
        start = date(y0, mo, int(m.group(1)))
        if not 0 <= (end - start).days <= 14:
            return []
        return [start + timedelta(days=i) for i in range((end - start).days + 1)]
    m = _ONE.search(text)
    return [date(int(m.group(3)), _MON[m.group(2).lower()], int(m.group(1)))] if m else []


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for it in soup.select("div.event-item"):
        a, h3, when = it.select_one("a.event-item__link[href]"), it.find("h3"), it.select_one(".event-item__date")
        if not a or not h3 or not when:
            continue
        title = clean(h3.get_text(" "))
        prefix = clean(it.select_one(".event-item__prefix").get_text(" ")) if it.select_one(".event-item__prefix") else ""
        subs = [clean(x.get_text(" ")) for x in it.select(".event-item__titles > :not(h3):not(.event-item__prefix)")]
        sub = " · ".join(x for x in subs if x)
        genre = ("Jazz" if _JAZZ.search(title) else "Kammarmusik" if re.search(r"classical coffee|jess gillam", title, re.I)
                 else "Kör & vokal" if re.search(r"carmina burana|requiem|messiah", title, re.I) else "")
        for d in _dates(clean(when.get_text(" "))):
            out.append({"title": title, "date": d.isoformat(), "time": "", "genre": genre, "venue": "",
                        "url": re.sub(r"\?.*$", "", a["href"]),
                        "note": " · ".join(x for x in (prefix, sub) if x)[:300]})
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
    print(f"{n} evenemang lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
