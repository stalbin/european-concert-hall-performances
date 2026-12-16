"""Hämtar konserter från alla konserthus och skriver data/forestallningar.json.

Körs en gång per dygn av GitHub Actions. Om ett konserthus inte går att hämta
(webbplatsen nere eller ombyggd) behålls husets föreställningar från förra
körningen, så att appen inte plötsligt blir tom. Felet syns i "houses"-listan
i JSON-filen och i Actions-loggen.
"""
from __future__ import annotations

import json
import re
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "sources"))

from common import today_in  # noqa: E402
from houses import HOUSES, REASSIGN, CFG, HOUSE_BY_ID, LATIN_NAMES, NAME_LANG_BY_COUNTRY  # noqa: E402
import generic  # noqa: E402
import tnew  # noqa: E402
import shared  # noqa: E402
import cards  # noqa: E402
import concert_custom  # noqa: E402


def _fetcher(hid: str):
    """Hämtaren för ett hus enligt houses.py. Allt går sedan genom cards.finish: genre, bort med pop/rundvisningar,
    bara kommande konserter."""
    h, cfg = HOUSE_BY_ID[hid], CFG[hid]
    if cfg.get("custom"):
        raw = lambda: concert_custom.CUSTOM[hid](h, cfg)  # noqa: E731
    elif "spektrix" in cfg:
        raw = lambda: concert_custom.fetch_spektrix(h, cfg)  # noqa: E731
    elif "cards" in cfg:
        raw = lambda: cards.fetch_raw(h, cfg)  # noqa: E731
    elif "tnew" in cfg:
        raw = lambda: tnew.fetch_house(h, {**cfg, "genre": "", "exclude": None, "skip": None, "only": None})  # noqa: E731
    elif "secutix" in cfg:
        raw = lambda: shared.fetch_secutix(hid, cfg["secutix"], lang=cfg.get("lang", ""))  # noqa: E731
    elif "koobin" in cfg:
        raw = lambda: shared.fetch_koobin(hid, cfg["koobin"])  # noqa: E731
    else:
        raw = lambda: generic.fetch_house(h, {**cfg, "genre": "", "exclude": None, "only": None})  # noqa: E731
    return lambda: cards.finish(h, cfg, raw())


FETCHERS = {h["id"]: _fetcher(h["id"]) for h in HOUSES}

# Hus som normalt alltid har föreställningar. Ger de 0 räknas det som fel.
ALWAYS_ACTIVE: set[str] = set()

# Biljettlänkar som pekar på en enskild föreställning (TNEW: https://<värd>/<produktion>/<föreställning>)
_SHOW_LINK_RES = [re.compile(r"^https://[^/]+/\d+/(\d+)$")]


def ticket_key(p: dict) -> str | None:
    """Samma föreställning kan listas av två hus (t.ex. samproduktioner). Biljettlänkens
    event-id är unikt per föreställning, så den används för att ta bort dubbletter."""
    url = p.get("ticketUrl") or ""
    host = re.sub(r"^https?://([^/]+).*", r"\1", url).removeprefix("tickets.").removeprefix("www.")
    for rx in _SHOW_LINK_RES:
        m = rx.search(url)
        if m:
            return f"{host}:{m.group(1)}"
    return None

OUT = Path(__file__).resolve().parent.parent / "data" / "forestallningar.json"


COORDS = Path(__file__).resolve().parent.parent / "data" / "hus-koordinater.json"
WIDGET_DIR = Path(__file__).resolve().parent.parent / "data" / "widget"
# Så många konserter per land i widgetfilerna: räcker för både landet och för "nära mig" i större städer.
WIDGET_PER_COUNTRY = 80


def load_coords() -> dict:
    """Husens positioner (byggs av geocode_houses.py, frågar inte nätet)."""
    try:
        return json.loads(COORDS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_widget_files(perfs: list[dict], houses: list[dict], generated: str) -> None:
    """Små filer för iPhone-appens widget: de närmaste konserterna per land (data/widget/<land>.json) med husets
    position, och en lista över husen med land och position (data/widget/_houses.json). Widgeten hittar med
    listan vilka hus som ligger inom NEAR_KM från telefonen och hämtar bara de ländernas filer, några kB i
    stället för hela datafilen. Positionen stannar i telefonen; filerna är desamma för alla."""
    WIDGET_DIR.mkdir(parents=True, exist_ok=True)
    by_id = {h["id"]: h for h in houses}
    groups: dict[str, list[dict]] = {}
    for p in perfs:  # redan sorterade på datum och tid
        h = by_id.get(p["house"])
        if not h:
            continue
        rows = groups.setdefault(h["country"], [])
        if len(rows) < WIDGET_PER_COUNTRY:
            rows.append({k: v for k, v in {
                "id": p["id"], "title": p["title"], "date": p["date"], "time": p.get("time") or "",
                "house": h["name"], "city": p.get("city") or h["city"], "genre": p.get("genre", ""), "tz": h["tz"],
                "lat": h.get("lat"), "lon": h.get("lon"),
            }.items() if v not in (None, "")})
    for c in set(groups) | {f.stem for f in WIDGET_DIR.glob("*.json") if not f.stem.startswith("_")}:
        (WIDGET_DIR / f"{c}.json").write_text(
            json.dumps({"generated": generated, "events": groups.get(c, [])}, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")
    places = [{"c": h["country"], "lat": h["lat"], "lon": h["lon"]}
              for h in houses if h.get("lat") is not None and h.get("lon") is not None]
    (WIDGET_DIR / "_houses.json").write_text(
        json.dumps({"generated": generated, "houses": places}, separators=(",", ":")), encoding="utf-8")


def load_previous() -> dict:
    try:
        return json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        return {}


def today_for(hid: str) -> str:
    """Dagens datum i husets egen tidszon. Datafilen gäller husens lokala datum, så en föreställning i
    Los Angeles i kväll är kvar även när det redan är i morgon i New York eller hos GitHub (UTC)."""
    return today_in(HOUSE_BY_ID[hid]["tz"]).isoformat()


def main(only: list[str] | None = None) -> int:
    prev = load_previous()
    prev_by_house: dict[str, list[dict]] = {}
    for p in prev.get("performances", []):
        prev_by_house.setdefault(p["house"], []).append(p)

    # 1) Hämta varje hus som har en egen hämtare
    results: dict[str, tuple[list[dict], str, str]] = {}
    failures = attempted = 0
    def run_one(h: dict):
        hid = h["id"]
        try:
            perfs = [p.finalize().to_dict() for p in FETCHERS[hid]()]
            perfs = [p for p in perfs if p["date"] >= today_for(hid)]
            if not perfs and hid in ALWAYS_ACTIVE:
                raise RuntimeError("inga föreställningar hittades – har webbplatsen ändrats?")
            return hid, perfs, "ok", ""
        except Exception as e:  # behåll gårdagens data för huset
            error = f"{type(e).__name__}: {e}"[:300]
            print(f"[FEL] {h['name']}: {error}", file=sys.stderr)
            traceback.print_exc()
            return hid, [p for p in prev_by_house.get(hid, []) if p["date"] >= today_for(hid)], "gammal-data", error

    todo = []
    for h in HOUSES:
        hid = h["id"]
        if hid not in FETCHERS:
            continue  # hus som får sina föreställningar från ett annat hus (REASSIGN)
        if only and hid not in only:
            results[hid] = ([p for p in prev_by_house.get(hid, []) if p["date"] >= today_for(hid)], "ej-hamtad", "")
            continue
        todo.append(h)
    attempted = len(todo)
    # Flera hus samtidigt (olika webbplatser)
    with ThreadPoolExecutor(max_workers=12) as pool:
        for hid, perfs, status, error in pool.map(run_one, todo):
            results[hid] = (perfs, status, error)
            if status == "gammal-data":
                failures += 1

    # 2) Flytta föreställningar till de hus de egentligen hör till (tom lista i dag)
    for src, pattern, dst in REASSIGN:
        perfs, status, error = results.get(src, ([], "ok", ""))
        rx = re.compile(pattern, re.I)
        moved = [p for p in perfs if rx.search(p["title"])]
        keep = [p for p in perfs if not rx.search(p["title"])]
        for p in moved:
            p["house"] = dst
            p["id"] = dst + p["id"][len(src):] if p["id"].startswith(src) else f"{dst}:{p['id']}"
        if status == "gammal-data":
            moved += [p for p in prev_by_house.get(dst, []) if p["date"] >= today_for(dst)]
        results[src] = (keep, status, error)
        old = results.get(dst, ([], status, error))
        results[dst] = (old[0] + moved, status, error)

    # 3) Ta bort dubbletter (även mellan hus) och sammanställ
    all_perfs: list[dict] = []
    seen_tickets: set[str] = set()
    house_meta = []
    coords = load_coords()
    for h in HOUSES:
        hid = h["id"]
        perfs, status, error = results.get(hid, ([], "ok", ""))
        seen, uniq = set(), []
        for p in perfs:
            tk = ticket_key(p)
            if p["id"] in seen or (tk and tk in seen_tickets):
                continue
            seen.add(p["id"])
            if tk:
                seen_tickets.add(tk)
            uniq.append(p)
        print(f"{h['country']} {h['name'][:40]:<40} {len(uniq):>4} föreställningar  [{status}]{'  ' + error if error else ''}")
        all_perfs += uniq
        meta = {**h, "count": len(uniq), "status": status, "error": error}
        if hid in LATIN_NAMES:  # namn på latinska bokstäver + originalet under husets språkkod
            meta["names"] = {"en": LATIN_NAMES[hid], NAME_LANG_BY_COUNTRY.get(h["country"], "xx"): h["name"]}
        if hid in coords:  # position för appens karta och "Nära mig" (approx = ortens, inte husets)
            meta.update(coords[hid])
        house_meta.append(meta)

    all_perfs.sort(key=lambda p: (p["date"], p["time"] or "99:99", p["house"], p["title"]))
    order = ["Orkester", "Kammarmusik", "Recital", "Kör & vokal", "Opera", "Jazz", "Barn & familj", "Övrigt"]
    genres = sorted({p["genre"] for p in all_perfs}, key=lambda g: order.index(g) if g in order else 99)
    data = {
        "version": 1,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "houses": house_meta,
        "genres": genres,
        "performances": all_perfs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_widget_files(all_perfs, house_meta, data["generated"])
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"\nTotalt {len(all_perfs)} föreställningar -> {OUT}")
    # Misslyckas bara om allt gick fel, så att en enskild trasig sida inte stoppar uppdateringen
    return 1 if attempted and failures == attempted else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or None))
