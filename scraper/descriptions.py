"""Hämtar en kort beskrivning för varje föreställning till appens "Läs mer".

Texten är den sammanfattning som varje sida själv lägger i sin kod för delning och
sökmotorer (og:description, meta description, eller beskrivningen i schema.org-data).
Inga längre texter kopieras.

    python scraper/descriptions.py data/forestallningar.json

Skriver två filer bredvid schemat:
- beskrivningar.json         det appen läser: {"version", "generated", "texts": {url: text}}
- beskrivningar-cache.json   vad som redan är hämtat, så att varje sida bara hämtas en gång
                             (och igen efter RECHECK_DAYS dagar)

Körs efter run.py. Om något går fel här påverkas inte schemat.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = "Mozilla/5.0 (compatible; PerformanceListing/1.0; descriptions for event listings)"
TIMEOUT = 20
RECHECK_DAYS = 30        # hämta om en sida efter så här många dagar
PER_HOST = 250           # högst så många sidor per webbplats och körning
MAX_SECONDS = 15 * 60    # sluta hämta efter så här lång tid (fortsätter nästa natt)
WORKERS = 16             # webbplatser samtidigt; varje webbplats hämtas en sida i taget
MIN_LEN, MAX_LEN = 50, 320
# Texter som beskriver webbplatsen och inte föreställningen
GENERIC_RE = re.compile(r"(the )?(official|offizielle|officiell|officiel|ufficiale|oficial)\w*\s+(web|home|site|seite|sito|página)", re.I)

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en;q=0.9,*;q=0.5"})


def clean(text: str) -> str:
    t = html.unescape(BeautifulSoup(text, "lxml").get_text(" ") if "<" in text else html.unescape(text))
    t = re.sub(r"_(\S[^_]{0,80}?\S)_", r"\1", t)       # _kursiv_ i markdown
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > MAX_LEN:
        t = t[:MAX_LEN].rsplit(" ", 1)[0].rstrip(",;:–-") + " …"
    return t


def _ld_description(soup: BeautifulSoup) -> str:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list):
                stack += d
            elif isinstance(d, dict):
                stack += [v for k, v in d.items() if k == "@graph"]
                kind = d.get("@type")
                kinds = kind if isinstance(kind, list) else [kind]
                if any(str(k).endswith("Event") for k in kinds) and isinstance(d.get("description"), str):
                    return d["description"]
    return ""


def extract(page: str) -> str:
    soup = BeautifulSoup(page[:600_000], "lxml")
    found = []
    for attr, name in (("property", "og:description"), ("name", "description"), ("name", "twitter:description")):
        tag = soup.find("meta", attrs={attr: name})
        if tag and tag.get("content", "").strip():
            found.append(tag["content"])
    found.append(_ld_description(soup))
    title = (soup.title.string or "").strip() if soup.title else ""
    for text in found:
        t = clean(text or "")
        if len(t) >= MIN_LEN and t.lower() != title.lower():
            return t
    return ""


def fetch(url: str) -> str:
    try:
        r = _session.get(url, timeout=TIMEOUT)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "html"):
            return ""
        if not r.encoding or r.encoding.lower() == "iso-8859-1":
            r.encoding = r.apparent_encoding or "utf-8"
        return extract(r.text)
    except Exception:
        return ""


def is_page(url: str) -> bool:
    """Bara sidor om en föreställning, inte webbplatsens startsida."""
    u = urlparse(url)
    return u.scheme in ("http", "https") and u.path.strip("/") != ""


def main(schedule_path: str) -> int:
    schedule = Path(schedule_path)
    out = schedule.with_name("beskrivningar.json")
    cache_path = schedule.with_name("beskrivningar-cache.json")
    perfs = json.loads(schedule.read_text(encoding="utf-8")).get("performances", [])
    try:
        cache: dict[str, list] = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        cache = {}

    # Sidorna i den ordning föreställningarna kommer (närmast först)
    urls: list[str] = []
    seen: set[str] = set()
    for p in sorted(perfs, key=lambda p: p.get("date", "")):
        u = p.get("url") or ""
        if u and u not in seen and is_page(u):
            seen.add(u)
            urls.append(u)

    stale = (date.today() - timedelta(days=RECHECK_DAYS)).isoformat()
    by_host: dict[str, list[str]] = defaultdict(list)
    for u in urls:
        if u not in cache or cache[u][0] < stale:
            by_host[urlparse(u).netloc].append(u)

    started = time.monotonic()
    today = date.today().isoformat()

    def run_host(host_urls: list[str]) -> list[tuple[str, str]]:
        got = []
        for u in host_urls[:PER_HOST]:
            if time.monotonic() - started > MAX_SECONDS:
                break
            got.append((u, fetch(u)))
        return got

    todo = sum(min(len(v), PER_HOST) for v in by_host.values())
    print(f"{len(urls)} sidor, {todo} att hämta från {len(by_host)} webbplatser")
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for got in pool.map(run_host, by_host.values()):
            for u, text in got:
                cache[u] = [today, text]

    # Startsidans beskrivning för varje webbplats (för att känna igen allmänna texter)
    hosts = sorted({urlparse(u).netloc for u in seen if cache.get(u, ["", ""])[1]})
    home_todo = [h for h in hosts if "home:" + h not in cache or cache["home:" + h][0] < stale]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for h, text in zip(home_todo, pool.map(lambda h: fetch(f"https://{h}/"), home_todo)):
            cache["home:" + h] = [today, text]

    # glöm sidor som inte längre finns i schemat
    cache = {u: v for u, v in cache.items() if u in seen or (u.startswith("home:") and u[5:] in hosts)}

    # En text som står på många olika sidor hos samma webbplats är webbplatsens allmänna
    # beskrivning ("Officiell webbplats för …"), inte föreställningens.
    per_host_text: dict[tuple[str, str], int] = defaultdict(int)
    for u, (_, text) in cache.items():
        if text and not u.startswith("home:"):
            per_host_text[(urlparse(u).netloc, text)] += 1
    def generic(u: str, text: str) -> bool:
        host = urlparse(u).netloc
        home = cache.get("home:" + host, ["", ""])[1]
        return (per_host_text[(host, text)] >= 3 or (home and text[:60] == home[:60])
                or bool(GENERIC_RE.match(text)))

    texts = {u: text for u, (_, text) in sorted(cache.items())
             if text and not u.startswith("home:") and not generic(u, text)}

    cache_path.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n",
                          encoding="utf-8")
    try:
        if json.loads(out.read_text(encoding="utf-8")).get("texts") == texts:
            print(f"{len(texts)} beskrivningar, inga ändringar")
            return 0
    except Exception:
        pass
    out.write_text(json.dumps({"version": 1,
                               "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "texts": texts}, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8")
    print(f"{len(texts)} beskrivningar -> {out} ({round(time.monotonic() - started)} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/forestallningar.json"))
