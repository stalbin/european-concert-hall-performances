"""Orchestre National de Lille (Le Nouveau Siècle) läses in för hand: webbplatsen visar en säkerhetskontroll mot
robotar ("Test de sécurité"), och den kringgås inte.

Spara i webbläsaren (Spara sida som, hela sidan) i Hämtade filer:
  - konsertsidorna, t.ex. https://onlille.com/choisir-un-concert/categories/mahlers-symphony-no-1
    -> "Mahler’s Symphony No. 1 - Orchestre National de Lille.html"
  - gärna också listan https://onlille.com/choisir-un-concert/categories ("Program - Orchestre National de Lille1.html"),
    där familjekonserter med exakt datum och tid kan läsas direkt.
Kör sedan:  python3 scraper/manual/onl_from_html.py ~/Downloads/*Orchestre\\ National\\ de\\ Lille*.html
Skriver scraper/manual/onl-lille.json, som hämtningen läser (fetch_manual). Kommande konserter som redan finns i filen
behålls om de inte finns på de nya sidorna.

Konsertsidan: i div.content-left står datumen i Lille som p.p-text-big-bold ("Friday, December 11, 2026 - 20 h") och
turnéorterna som li.mt-16 med ortens namn i <b> och datumen under; turnéerna tas inte med. Salen står före
"Book my ticket" ("Auditorium - Nouveau Siècle, Lille"). Listsidan används bara för kort med ett exakt datum och klockslag
("January 23, 2027 - 11 h, 16 h"); kort med ett datumintervall kräver konsertsidan.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent / "onl-lille.json"
_MON = {m: i for i, m in enumerate("january february march april may june july august september october november "
                                   "december".split(), 1)}
_DATE = re.compile(r"(?:\w+,\s*)?(\w+)\s+(\d{1,2}),\s*(20\d\d)\s*-\s*((?:\d{1,2}\s*h(?:\s*\d\d)?\s*,?\s*)+)", re.I)
_SKIP = re.compile(r"films? in concert|ciné-concert|tv series|séries", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _dates(text: str) -> list[tuple[str, str]]:
    out = []
    for m in _DATE.finditer(text):
        mo = _MON.get(m.group(1).lower())
        if not mo:
            continue
        for h in re.finditer(r"(\d{1,2})\s*h\s*(\d\d)?", m.group(4)):
            out.append((f"{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}", f"{int(h.group(1)):02d}:{h.group(2) or '00'}"))
    return out


def _genre(cat: str, text: str) -> str:
    if re.search(r"family|famille|children|enfant", cat, re.I):
        return "Barn & familj"
    if re.search(r"jazz|avishai cohen", text, re.I):
        return "Jazz"
    if re.search(r"chamber|musique de chambre", cat, re.I):
        return "Kammarmusik"
    return "Orkester" if re.search(r"symphon", cat, re.I) else ""


def parse_detail(soup: BeautifulSoup, url: str) -> list[dict]:
    cl = soup.select_one("div.content-left")
    h1 = cl.select_one("h1") if cl else None
    if not h1:
        return []
    title = clean(h1.get_text(" "))
    cat = clean(cl.select_one(".box-tags a").get_text(" ")) if cl.select_one(".box-tags a") else ""
    main = " ".join(p.get_text(" ") for p in cl.select("p.p-text-big-bold") if not p.find_parent("li", class_="mt-16"))
    text = clean(soup.get_text(" "))
    venue = re.search(r"(?:intermission|min)\s+([^·]{5,60}?)\s+Book my ticket", text)
    venue = venue.group(1) if venue else ""
    if _SKIP.search(cat + " " + title) or (venue and "lille" not in venue.lower()):
        return []
    # Sidans innehållsförteckning nämner också "On the program" och "Conductor and soloists"; själva avsnitten är de sista
    tail = text[text.find("Book my ticket"):] if "Book my ticket" in text else ""
    prog = re.search(r"On the program\s+(.*?)\s+(?:Around the concert|Conductor and soloists|Supporters)", tail)
    i = text.rfind("Conductor and soloists")
    who = re.match(r"Conductor and soloists\s+(.*?)\s+(?:Supporters|Prepare my first visit|$)", text[i:]) if i >= 0 else None
    note = " · ".join(x for x in (who.group(1) if who else "", prog.group(1) if prog else "") if x)[:300]
    return [{"title": title, "date": d, "time": t, "genre": _genre(cat, title + " " + note),
             "venue": re.sub(r",\s*Lille$", "", venue).replace("Auditorium - Nouveau Siècle", "Auditorium"),
             "url": url, "note": note} for d, t in _dates(main)]


def parse_list(soup: BeautifulSoup) -> list[dict]:
    out = []
    for c in soup.select("div.card"):
        h = c.select_one("h2.title")
        a = c.select_one("a.img-and-title[href]")
        cat = clean(c.select_one(".tag a").get_text(" ")) if c.select_one(".tag a") else ""
        items = [clean(x.get_text(" ")) for x in c.select("li.list-card")]
        if not h or not items or _SKIP.search(cat + " " + h.get_text()):
            continue
        if any("outside lille" in x.lower() for x in items):
            continue
        title = clean(h.get_text(" "))
        for d, t in _dates(items[0]):
            out.append({"title": title, "date": d, "time": t, "genre": _genre(cat, title), "venue": "",
                        "url": a["href"] if a else "https://onlille.com/choisir-un-concert/categories", "note": cat})
    return out


def parse(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    m = re.search(r"saved from url=\(\d+\)(\S+)", html[:3000])
    url = m.group(1).rstrip("-->").strip() if m else ""
    if soup.select_one("div.content-left h1"):
        return parse_detail(soup, url)
    return parse_list(soup)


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
            k = (r["title"], r["date"], r["time"])
            # Konsertsidan vet mer (sal, program) än listans kort
            if k not in rows or r.get("venue") or not rows[k].get("venue"):
                rows[k] = r
            n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} sidor; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
