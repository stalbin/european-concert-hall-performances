"""Konzerthaus Freiburg läses in för hand: veranstaltungskalendern är en extern widget (imxplatform) som bara går att
nå genom sajtens skript, och den läses inte ut automatiskt.

Spara kalendersidan i webbläsaren (Spara sida som, hela sidan) i Hämtade filer, en fil per sida i listan
("Seite 1 von 10" längst ned; bläddra med "Weitere"), t.ex.
  https://konzerthaus.freiburg.de/veranstaltungskalender  -> "Freiburg Veranstaltungskalender.html",
  nästa sida -> "Freiburg Veranstaltungskalender2.html" osv.
Kör sedan:  python3 scraper/manual/freiburg_from_html.py ~/Downloads/Freiburg\\ Veranstaltungskalender*.html
Skriver scraper/manual/konzerthaus-freiburg.json, som hämtningen läser (fetch_manual). Kommande konserter som redan
finns i filen behålls om de inte finns på de nya sidorna.

Varje evenemang är ett li.item med titel (h2.main), kategori (.category: Klassik, Jazz, Pop/Rock, Kabarett …),
plats (.address), datum ("Mittwoch, 2. Dezember 2026") och tid ("20:00 Uhr"). Bara kategorierna Klassik och Jazz
(och barnkonserter) tas med; resten är gästspel med pop, show och kabarett.
Texten ligger i <template>-liknande noder som BeautifulSoups get_text hoppar över, så strängarna läses direkt.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

OUT = Path(__file__).resolve().parent / "konzerthaus-freiburg.json"
_MON = {m: i for i, m in enumerate("januar februar märz april mai juni juli august september oktober november dezember"
                                   .split(), 1)}
_KEEP = re.compile(r"klassik|jazz|konzert|kinder|famil|orchester|kammermusik|chor|oper", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def text(el) -> str:
    return clean(" ".join(str(x) for x in el.descendants if isinstance(x, NavigableString))) if el else ""


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for li in soup.select("li.item[id^=standard-tile-list-item]"):
        title = text(li.select_one("h2.main"))
        cat = text(li.select_one(".category"))
        place = text(li.select_one(".address .text"))
        a = li.select_one("a.link[href]")
        if not title or not _KEEP.search(cat):
            continue
        if place and "konzerthaus" not in place.lower():
            continue
        dates = [text(x) for x in li.select(".event-date__item.date .text")]
        times = [text(x) for x in li.select(".event-date__item.time .text")]
        for i, dtxt in enumerate(dates):
            m = re.search(r"(\d{1,2})\.\s*([A-Za-zä]+)\s+(20\d\d)", dtxt)
            if not m or m.group(2).lower() not in _MON:
                continue
            tm = re.search(r"(\d{1,2}):(\d\d)", times[i] if i < len(times) else "")
            out.append({
                "title": title, "date": f"{m.group(3)}-{_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}",
                "time": f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else "",
                # "Pop, Rock & Jazz" är mest pop; jazz bara när titeln säger det
                "genre": ("Jazz" if re.search(r"jazz|big ?band", title, re.I) else
                          "Barn & familj" if re.search(r"kinder|famil", cat, re.I) else ""),
                "venue": "", "url": a["href"] if a else "https://konzerthaus.freiburg.de/veranstaltungskalender",
                "note": cat,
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
