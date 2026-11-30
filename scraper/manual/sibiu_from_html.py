"""Filarmonica de Stat Sibiu läses in för hand: kalendern (Eventya) laddas med JavaScript, så hämtningen ser ingen
konsert.

Öppna https://filarmonicasibiu.ro/calendarul-evenimentelor i webbläsaren, scrolla tills hela listan syns och spara
sidan (Spara sida som, hela sidan) i Hämtade filer som "Calendarul evenimentelor.html". Kör sedan:
  python3 scraper/manual/sibiu_from_html.py ~/Downloads/Calendarul\\ evenimentelor*.html
Skriver scraper/manual/filarmonica-sibiu.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns
i filen behålls om de inte finns på de nya sidorna, så det går att spara en sida i taget när fler månader publiceras.

Varje konsert är ett kort (a med h3) med datum "01 dec 2026", en ingress ("Marți, 1 decembrie, ora 19:00, Sala
Thalia ...") och en kategori. Ingressen kan nämna flera datum (t.ex. 17 och 18 december); varje datum med "ora HH:MM"
blir en egen föreställning. Bara kategorierna Concert ... tas med (inte online-konserter, utställningar, gästevenemang
eller spektakel).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "filarmonica-sibiu.json"
_MONS = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie",
         "noiembrie", "decembrie"]
_MON = {m: i for i, m in enumerate(_MONS, 1)}
_MON.update({m[:3]: i for i, m in enumerate(_MONS, 1)})
_WHEN = re.compile(r"(\d{1,2})\s+(" + "|".join(_MONS) + r")(?:\s+(\d{4}))?\s*[,|]\s*ora\s+(\d{1,2})[:.](\d\d)", re.I)
_VENUES = re.compile(r"Sala Thalia|Chimnița Filarmonicii|Sala Mare a Filarmonicii|Biserica [A-ZĂÂÎȘȚ][\wăâîșț]+(?: [A-ZĂÂÎȘȚ][\wăâîșț]+)?")

_SERIES = re.compile(r"zilele|daruri muzicale|festival|stagiun|ediți", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a[href]"):
        h3 = a.find("h3")
        if not h3:
            continue
        spans = [clean(s.get_text()) for s in a.select("span")]
        card = next((re.match(r"(\d{1,2}) ([a-z]{3}) (\d{4})$", s, re.I) for s in spans
                     if re.match(r"\d{1,2} [a-z]{3} \d{4}$", s, re.I)), None)
        cat = clean(a.select_one(".ui-label").get_text()) if a.select_one(".ui-label") else ""
        if not card or not re.match(r"concert", cat, re.I) or re.search(r"online", cat, re.I):
            continue
        desc_el = a.select_one(".line-clamp-2:not(h3)")
        desc = clean(desc_el.get_text(" ")) if desc_el else ""
        cy, cm = int(card.group(3)), _MON[card.group(2).lower()]
        # "Titel // medverkande /// serie": serie- och festivalnamn tas bort, medverkande behålls.
        parts = [x.strip() for x in re.split(r"/{2,}", clean(h3.get_text(" "))) if x.strip()]
        title = ", ".join([parts[0]] + [x for x in parts[1:] if not _SERIES.search(x)])
        v = _VENUES.search(desc)
        when = []
        for m in _WHEN.finditer(desc):
            mo = _MON[m.group(2).lower()]
            y = int(m.group(3)) if m.group(3) else (cy + 1 if mo < cm else cy)
            when.append((date(y, mo, int(m.group(1))).isoformat(), f"{int(m.group(4)):02d}:{m.group(5)}"))
        if not when:
            when = [(date(cy, cm, int(card.group(1))).isoformat(), "")]
        for d, tm in dict.fromkeys(when):
            out.append({"title": title, "date": d, "time": tm, "genre": "",
                        "venue": v.group(0) if v else "", "url": a["href"], "note": cat, "status": ""})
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
