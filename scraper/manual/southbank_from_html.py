"""Southbank Centre (London) läses in för hand: webbplatsen stänger ute automatiska hämtningar (Cloudflare).

Spara sidorna med klassisk musik i webbläsaren (Arkiv → Spara sida som, "hela sidan") i Hämtade filer:
  https://www.southbankcentre.co.uk/whats-on/?artform-filter=classical-music          -> Southbank_classical.html
  https://www.southbankcentre.co.uk/whats-on/page/2/?artform-filter=classical-music   -> Southbank_classical_2.html  osv.
Kör sedan:  python3 scraper/manual/southbank_from_html.py ~/Downloads/Southbank_*.html ~/Downloads/What*Classical*London*.html
Skriver scraper/manual/southbank-centre.json, som hämtningen läser (fetch_manual). Gamla konserter i filen som inte
finns på de nya sidorna behålls tills de har passerat.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "southbank-centre.json"
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
# "Sun 29 Nov 2026, 6pm" / "Fri 4 Dec 2026, 7.30pm" / "Sat 9 Jan 2027" (utan tid) – inte intervall "… – …"
_WHEN = re.compile(r"^\w{3} (\d{1,2}) (\w{3}) (\d{4})(?:, (\d{1,2})(?:[.:](\d\d))?\s*(am|pm))?$", re.I)


_INSTR = r"piano|violin|viola|cello|guitar|harpsichord|organ|harp|flute|clarinet|oboe|trumpet|horn|accordion|fortepiano"
_VOICE = r"soprano|mezzo-soprano|mezzo|contralto|countertenor|tenor|baritone|bass-baritone|bass"


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.c-event-card"):
        title = clean(card.select_one(".c-event-card__title").get_text(" ")) if card.select_one(".c-event-card__title") else ""
        when = clean(card.select_one(".c-event-card__daterange").get_text(" ")) if card.select_one(".c-event-card__daterange") else ""
        m = _WHEN.match(when)
        if not title or not m:
            continue  # datumintervall (utställningar, VR-upplevelser o.d.) och kort utan datum tas inte med
        d, mon, y, h, mi, ap = m.groups()
        try:
            day = date(int(y), _MONTHS[mon.lower()[:3]], int(d)).isoformat()
        except (KeyError, ValueError):
            continue
        tm = ""
        if h:
            hh = int(h) % 12 + (12 if ap.lower() == "pm" else 0)
            tm = f"{hh:02d}:{mi or '00'}"
        link = card.select_one("a.c-event-card__cover-link")
        loc = card.select_one(".c-event-card__location")
        art = card.select_one(".c-event-card__primary-artform")
        details = card.select_one(".c-event-card__details")
        perf = [(clean(i.select_one(".c-event-performers__name").get_text(" ")) if i.select_one(".c-event-performers__name") else "",
                 clean(i.select_one(".c-event-performers__role").get_text(" ")) if i.select_one(".c-event-performers__role") else "")
                for i in card.select(".c-event-performers__item")]
        roles = [r.lower() for _, r in perf]
        # Medverkande säger mest om genren: en solist med instrument, eller sångare + pianist = recital
        if (len(perf) == 1 and re.fullmatch(_INSTR, roles[0] or "-")) or \
                (len(perf) == 2 and any(re.fullmatch(_VOICE, r or "-") for r in roles) and "piano" in roles):
            genre = "Recital"
        else:
            genre = " / ".join(f"{n} {r}".strip() for n, r in perf)
        out.append({
            "title": title, "date": day, "time": tm,
            "genre": genre,
            "venue": clean(loc.get_text(" ")) if loc else "",
            "url": link["href"] if link and link.get("href") else "https://www.southbankcentre.co.uk/whats-on/",
            "note": clean(details.get_text(" "))[:600] if details else "",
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
