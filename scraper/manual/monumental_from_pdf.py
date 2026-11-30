"""Teatro Monumental (Orquesta y Coro RTVE, Madrid) läses in för hand: orkesterns kalender finns inte som webbsida
som går att hämta, men säsongsprogrammet finns som PDF.

Ladda ner säsongs-PDF:en (t.ex. "PROGRAMA-TEMPORADA-MONUMENTAL_2026-2027-1.pdf" från teatromonumental.es) till
Hämtade filer och kör:
  python3 scraper/manual/monumental_from_pdf.py ~/Downloads/PROGRAMA-TEMPORADA-MONUMENTAL_*.pdf
Skriver scraper/manual/teatro-monumental.json, som hämtningen läser (fetch_manual). Kräver pdftotext (poppler-utils).

Texten tas ut med pdftotext -layout. Varje program börjar med en rubrikrad, "A/7   21 Y 22 ENERO 2027" (ciclo A/B)
eller "JÓVENES 20 NOVIEMBRE 2026" (Ciclo Jóvenes Músicos), följd av ensemble, dirigent och rader "Kompositör
(1835-1921)" med verket på samma eller nästa rad. Varje datum blir en konsert. PDF:en anger inga klockslag, så tiden
lämnas tom. Kammarmusik, familjekonserter och öppna generalrepetitioner har inga datum i PDF:en.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent / "teatro-monumental.json"
_MON = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                     "septiembre", "octubre", "noviembre", "diciembre"], 1)}
_HEAD = re.compile(r"^\s*(?:([AB]/\d+)|JÓVENES)\s+(\d{1,2}(?:\s+Y\s+\d{1,2})*)\s+(" + "|".join(_MON).upper()
                   + r")\s+(20\d\d)\s*$")
_COMPOSER = re.compile(r"^\s*([A-ZÁÉÍÓÚÑÄÖÜÈ][^()]+?)\s+\((\d{4})(?:-\d{4})?\)\s*(.*)$")
_END = re.compile(r"XXXI CICLO|PRECIOS")


# Efternamn i två ord (annars används sista ordet i namnet).
_TWO = {"Vaughan Williams", "Tilson Thomas", "García Abril", "Durán Alonso", "Mollá Albero", "Tabuenca Fernández"}


def _surname(name: str) -> str:
    w = name.split()
    if name.endswith("Édouard"):  # "Lalo Édouard" i PDF:en
        return w[0]
    return " ".join(w[-2:]) if " ".join(w[-2:]) in _TWO else w[-1]


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _work(w: str) -> str:
    w = re.sub(r",\s*(?:Op\.|K\.|KV|D\s?\d|Sz\.|P\d).*$", "", w)
    return clean(re.sub(r"\s+Op\.\s*\d+", "", w))


def parse(text: str) -> list[dict]:
    lines = [l for l in text.splitlines() if l.strip()]
    blocks, cur = [], None
    for l in lines:
        m = _HEAD.match(l)
        if m:
            cur = {"code": m.group(1) or "Jóvenes Músicos", "days": [int(x) for x in re.findall(r"\d+", m.group(2))],
                   "mon": _MON[m.group(3).lower()], "year": int(m.group(4)), "lines": []}
            blocks.append(cur)
        elif cur is not None:
            if _END.search(l) and "JÓVENES" not in l:
                cur = None
            else:
                cur["lines"].append(l)
    out = []
    for b in blocks:
        L, pairs, conductor = b["lines"], [], ""
        for i, l in enumerate(L):
            if not conductor and re.search(r"\bdirector(a)?\b", l):
                conductor = clean(re.sub(r",?\s*director(a)?\b.*|^\s*MÚSICOS\s+", "", l))
            m = _COMPOSER.match(l)
            if not m:
                continue
            name = clean(m.group(1))
            work = m.group(3) or (L[i + 1] if i + 1 < len(L) and not _COMPOSER.match(L[i + 1]) else "")
            pairs.append((_surname(name), _work(work)))
        if not pairs:
            continue
        if len(pairs) <= 3:
            title = " · ".join(f"{c}: {w}" if w else c for c, w in pairs)
        else:
            title = "Gala: " + ", ".join(dict.fromkeys(c for c, _ in pairs))
        ens = next((clean(l) for l in L if re.match(r"\s*ORQUESTA", l)), "")
        if b["code"] == "Jóvenes Músicos":
            title = f"Jóvenes Músicos: {title}"
        for d in b["days"]:
            out.append({"title": title, "date": date(b["year"], b["mon"], d).isoformat(), "time": "",
                        "genre": "Orkester", "venue": "", "url": "https://www.teatromonumental.es",
                        "note": " · ".join(x for x in (b["code"], ens, conductor) if x)})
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
        text = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True, check=True).stdout
        for r in parse(text):
            if r["date"] >= today:
                rows[(r["title"], r["date"], r["time"])] = r
                n += 1
    data = sorted(rows.values(), key=lambda r: (r["date"], r["time"], r["title"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{n} konserter lästa ur {len(paths)} filer; {len(data)} kommande i {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
