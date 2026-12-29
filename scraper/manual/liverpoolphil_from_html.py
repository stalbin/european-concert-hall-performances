"""Liverpool Philharmonic Hall läses in för hand: evenemangslistan laddas med JavaScript (Algolia), så hämtningen ser
den inte.

Öppna https://www.liverpoolphil.com/whats-on/ i webbläsaren och spara varje sida i listan (1, 2, 3 …; Spara sida som,
hela sidan) i Hämtade filer med ett nummer först, t.ex. "1What's on _ Liverpool Philharmonic.html", "2What's on …".
Kör sedan:
  python3 scraper/manual/liverpoolphil_from_html.py ~/Downloads/*What*s\\ on\\ _\\ Liverpool\\ Philharmonic*.html
Skriver scraper/manual/liverpool-philharmonic.json, som hämtningen läser (fetch_manual). Kommande konserter som redan
finns i filen behålls om de inte finns på de nya sidorna.

Varje evenemang är ett div.c-media--event med förtitel (c-media__pretitle, "Royal Liverpool Philharmonic Orchestra",
"Lunchtime Concert"), rubrik (h3), datum utan år ("Thu 3 Dec, 19:30", "Fri 18 Dec - Wed 23 Dec, 19:30"), sal och
kategori (c-media__tags: "Classical Music (RLPO)", "Classical Music", "Jazz", "Film", "Comedy" …). Bara kategorierna
klassiskt, jazz och familj tas med. Perioder blir en rad per dag (högst en vecka), med samma klockslag.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "liverpool-philharmonic.json"
_MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_DAY = re.compile(r"(?:([A-Z][a-z]{2}) )?(\d{1,2}) ([A-Z][a-z]{2})")
_WD = {w: i for i, w in enumerate("mon tue wed thu fri sat sun".split())}
_KEEP = re.compile(r"classical|chamber|jazz|family|choral|organ", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _year(wd: str, mon: int, day: int, today: date) -> date:
    """Datumen saknar år (listan går över ett år framåt); veckodagen avgör året. Utan veckodag: närmaste framtida."""
    for y in (today.year, today.year + 1, today.year + 2):
        try:
            d = date(y, mon, day)
        except ValueError:
            continue
        if (today - d).days <= 31 and (wd.lower() not in _WD or d.weekday() == _WD[wd.lower()]):
            return d
    y = today.year if mon >= today.month - 1 else today.year + 1
    return date(y, mon, day)


def _dates(text: str, today: date) -> list[date]:
    ds = [_year(w, _MON[m.lower()], int(d), today) for w, d, m in _DAY.findall(text.split(",")[0]) if m.lower() in _MON]
    if len(ds) == 2 and 0 <= (ds[1] - ds[0]).days <= 7:
        return [ds[0] + timedelta(days=i) for i in range((ds[1] - ds[0]).days + 1)]
    return ds[:1]


def parse(html: str, today: date) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for ev in soup.select("div.c-media--event"):
        h3, when = ev.select_one("h3.c-media__title"), ev.select_one("p.c-media__date")
        a = ev.select_one("a[href*='/events/'], a[href*='/book/']") or ev.select_one("a[href]")
        if not h3 or not when:
            continue
        tags = " · ".join(clean(t.get_text(" ")) for t in ev.select("li.c-media__tag"))
        if not _KEEP.search(tags):
            continue
        pre = clean(ev.select_one(".c-media__pretitle").get_text(" ")) if ev.select_one(".c-media__pretitle") else ""
        summary = clean(ev.select_one(".c-media__summary").get_text(" ")) if ev.select_one(".c-media__summary") else ""
        venue = clean(ev.select_one(".c-media__venue").get_text(" ")) if ev.select_one(".c-media__venue") else ""
        title = clean(h3.get_text(" "))
        w = clean(when.get_text(" "))
        cancelled = bool(re.search(r"\b(cancelled|postponed)\b", clean(ev.get_text(" ")), re.I))
        m = re.search(r"(\d{1,2}):(\d\d)", w)
        hm = f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""
        genre = ("Barn & familj" if re.search(r"family", f"{pre} {tags}", re.I) else
                 "Jazz" if re.search(r"jazz", tags, re.I) else
                 "Recital" if re.search(r"\borgan\b|recital", title, re.I) else
                 "Orkester" if re.search(r"Royal Liverpool Philharmonic Orchestra", pre) else "")
        for d in _dates(w, today):
            out.append({"title": title, "date": d.isoformat(), "time": hm, "genre": genre, "venue": venue,
                        "url": re.sub(r"#.*$", "", a["href"]) if a else "https://www.liverpoolphil.com/whats-on/",
                        "note": " · ".join(x for x in (pre, summary, tags) if x)[:300], "cancelled": cancelled})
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
            if r.pop("cancelled"):
                # Inställda konserter tas bort, också om de fanns i filen sedan förra gången.
                rows.pop((r["title"], r["date"], r["time"]), None)
            elif r["date"] >= today.isoformat():
                rows[(r["title"], r["date"], r["time"])] = r
                n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
