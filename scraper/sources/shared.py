"""Gemensamma delar för husens egna hämtare: datum- och tidstolkning, biljettsystemen
Secutix och Koobin, och sammanslagning av titlar på två språk (t.ex. franska och engelska)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from common import Performance, get_text, clean, today_in, EARLIEST_TZ
from generic import guess_genre

_SKIP = re.compile(r"führung|fuehrung|workshop|einführung|backstage|gutschein|probe\b|guided tour|visite|visita guidata|"
                   r"экскурс|lecture|talk\b|class\b|publikumsgespräch|spielplanpräsentation", re.I)


_DMY = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})")
_HM = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")


def _date(text: str) -> str:
    m = _DMY.search(text or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else ""


def _time(text: str) -> str:
    m = _HM.search(text or "")
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m and int(m.group(1)) < 24 else ""


def _future(rows: list[Performance], tz: str = EARLIEST_TZ) -> list[Performance]:
    """Kommande föreställningar (husets lokala datum), utan dubbletter, sorterade."""
    today = today_in(tz).isoformat()
    seen, out = set(), []
    for p in rows:
        k = (p.title, p.date, p.time, p.venue)
        if p.date >= today and k not in seen:
            seen.add(k)
            out.append(p)
    return sorted(out, key=lambda p: (p.date, p.time))



def _months(n: int = 10):
    t = today_in(EARLIEST_TZ)
    y, m = t.year, t.month
    for _ in range(n):
        yield y, m
        m += 1
        if m > 12:
            y, m = y + 1, 1



# ---------------------------------------------------------------- Biljettsystemet Secutix (flera hus)
# /list/events listar produkterna; en produkt med ett datum har det i listan, en med flera datum har dem
# på /selection/event/date?productId=<id> (div.performance med data-date="YYYY-MM-DD" och .time).

_MONTHS_ANY = {}
for _i, _names in enumerate([
        "janvier january januar enero gennaio januari", "février fevrier february februar febrero febbraio februari",
        "mars march märz marzo maart", "avril april abril aprile", "mai may mayo maggio mei",
        "juin june juni junio giugno", "juillet july juli julio luglio", "août aout august agosto augustus",
        "septembre september septiembre settembre", "octobre october oktober octubre ottobre",
        "novembre november noviembre", "décembre decembre december dezember diciembre dicembre"]):
    for _n in _names.split():
        _MONTHS_ANY[_n] = _i + 1


def _long_date(text: str) -> str:
    m = re.search(r"(\d{1,2})\.?\s+(?:de\s+)?([A-Za-zÀ-ÿ]+)\.?\s+(?:de\s+)?(\d{4})", text or "")
    mo = _MONTHS_ANY.get(m.group(2).lower()) if m else None
    return f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}" if mo else ""


_SX_TOPIC_GENRE = [("oper", "Opera"), ("ballett", "Balett/dans"), ("danse", "Balett/dans"), ("dance", "Balett/dans"),
                   ("concert", "Konsert"), ("konzert", "Konsert"), ("recital", "Konsert"), ("jeun", "Barn & unga"),
                   ("famil", "Barn & unga"), ("thm", "Musikal")]


def fetch_secutix(house_id: str, base: str, genre: str = "", skip: str = "", lang: str = "",
                  skip_topics: tuple = ()) -> list[Performance]:
    """skip_topics: Secutix-ämnen (klassen product_topic_<x>) som inte tas med, t.ex. skådespel."""
    skip_rx = re.compile(r"visite|visita|führung|tour\b|abonnement|gutschein|bon cadeau|carte cadeau|membership"
                         + ("|" + skip if skip else ""), re.I)
    lst = get_text(f"{base}/list/events" + (f"?lang={lang}" if lang else ""))
    soup = BeautifulSoup(lst, "lxml")
    out = []
    for prod in soup.select("section.product"):
        a = prod.select_one("a.title")
        pid = (prod.get("id") or "").removeprefix("prod_")
        if not a or not pid:
            continue
        title = clean(a.get_text())
        title = title.title() if title.isupper() and len(title) > 3 else title
        desc = prod.select_one(".description")
        desc = clean(desc.get_text(" "))[:300] if desc else ""
        site = prod.select_one(".location .site")
        venue = clean(site.get_text()) if site else ""
        topic = next((c[len("product_topic_"):] for c in prod.get("class") or [] if c.startswith("product_topic_")), "")
        if _SKIP.search(title) or skip_rx.search(title) or topic in skip_topics:
            continue
        sel_url = f"{base}/selection/event/date?productId={pid}"
        tg = next((g for k, g in _SX_TOPIC_GENRE if k in topic.lower()), "")
        # Ämnet i biljettsystemet väger tyngst; beskrivningen nämner ofta andra genrer
        g = tg or guess_genre({"title": title}, "") or genre
        if g == "Övrigt":
            g = guess_genre({"title": title, "desc": desc}, genre)
        uniq = prod.select_one("p.date .unique")
        if uniq:
            day = uniq.select_one(".day")
            tm = uniq.select_one(".time")
            date = _long_date(clean(day.get_text()) if day else "")
            if date:
                out.append(Performance(house_id=house_id, title=title, date=date, time=_time(tm.get_text() if tm else ""),
                                       genre=g, venue=venue, url=sel_url, ticket_url=sel_url, note=f"{topic} {desc}"))
            continue
        try:
            sel = BeautifulSoup(get_text(sel_url + (f"&lang={lang}" if lang else "")), "lxml")
        except Exception:
            continue
        for perf in sel.select(".performance"):
            dtv = perf.select_one(".date_time_venue[data-date]")
            if not dtv:
                continue
            tm = perf.select_one(".time")
            cls = perf.get("class") or []
            out.append(Performance(
                house_id=house_id, title=title, date=dtv["data-date"], time=_time(tm.get_text() if tm else ""),
                genre=g, venue=venue, url=sel_url, ticket_url=sel_url, status="utsalt" if "sold_out" in cls else "",
                note=f"{topic} {desc}",
            ))
    return _future(out)



# ---------------------------------------------------------------- Biljettsystemet Koobin (flera hus)
# Startsidan i biljettkassan listar kommande evenemang som kort: .gTitSpan (titel), .nomEspai (sal),
# .dataE ("sábado, 28/11/2026 19:00 h"), länk med Ev_id. Ett kort med flera datum har ett intervall.

def _koobin_event_days(html: str) -> list[tuple[str, str]]:
    """Speldagarna i evenemangssidans (dolda) månadskalendrar: .dia.con / .dia.seleccionado med d="dd/mm/yyyy".
    Klockslag finns bara för den valda dagen (.horaSessio)."""
    soup = BeautifulSoup(html, "lxml")
    sel_time = ""
    hs = soup.select_one(".horaSessio")
    if hs:
        sel_time = _time(hs.get_text())
    out = []
    for d in soup.select(".dia[d]"):
        cls = d.get("class") or []
        if "con" not in cls and "seleccionado" not in cls:
            continue
        m = re.match(r"(\d{2})/(\d{2})/(\d{4})$", d["d"])
        if m:
            out.append((f"{m.group(3)}-{m.group(2)}-{m.group(1)}", sel_time if "seleccionado" in cls else ""))
    return out


def fetch_koobin(house_id: str, base: str, genre: str = "", skip: str = "", expand_ranges: bool = False) -> list[Performance]:
    skip_rx = re.compile(r"visita|abono|tarjeta regalo|ekskursij|ekskursioon|gift|vale regalo" + ("|" + skip if skip else ""), re.I)
    soup = BeautifulSoup(get_text(base.rstrip("/") + "/"), "lxml")
    out = []
    for t in soup.select(".gTitSpan"):
        card = t
        for _ in range(8):
            card = card.parent
            if card is None or card.select_one(".dataE"):
                break
        if card is None:
            continue
        title = clean(t.get_text())
        title = title.title() if title.isupper() and len(title) > 3 else title
        sub = card.select_one(".gSubtitol")
        sub = clean(sub.get_text(" ")) if sub else ""
        if not title or _SKIP.search(title) or skip_rx.search(title + " " + sub):
            continue
        dtxt = clean(card.select_one(".dataE").get_text(" "))
        # Ett kort är en föreställning ("28/11/2026 19:00" eller "2026-12-02 11:15"). Kort med ett intervall
        # ("2. detsember – 31. jaanuar") har sina datum bara i JS-kalendern på evenemangssidan och tas inte med.
        dates = re.findall(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?:\D{0,3}(\d{1,2}[:.]\d{2}))?", dtxt)
        if not dates:
            dates = [(d, mth, y, tm) for y, mth, d, tm in
                     re.findall(r"(\d{4})-(\d{2})-(\d{2})(?:\D{0,3}(\d{1,2}[:.]\d{2}))?", dtxt)]
        sala = card.select_one(".nomEspai")
        box = card
        for _ in range(4):  # köpknappen ligger ibland bredvid textblocket
            if box.select_one("a.buttonGrid[href]") or box.parent is None:
                break
            box = box.parent
        a = (box.select_one("a.buttonGrid[href]") or card.find("a", href=re.compile(r"Ev_id=\d+"))
             or card.find_parent("a", href=re.compile(r"Ev_id=\d+")))
        url = urljoin(base, a["href"]) if a and not a["href"].startswith("javascript") else base
        if len(dates) != 1:
            if not expand_ranges or url == base:
                continue
            try:
                days = _koobin_event_days(get_text(url))
            except Exception:
                continue
            for date, tm in days:
                out.append(Performance(
                    house_id=house_id, title=title, date=date, time=tm,
                    genre=guess_genre({"title": title, "desc": sub}, genre), venue=clean(sala.get_text()) if sala else "",
                    url=url, ticket_url=url,
                ))
            continue
        for d, mth, y, tm in dates:
            out.append(Performance(
                house_id=house_id, title=title, date=f"{y}-{int(mth):02d}-{int(d):02d}", time=_time(tm or ""),
                genre=guess_genre({"title": title, "desc": sub}, genre), venue=clean(sala.get_text()) if sala else "",
                url=url, ticket_url=url,
            ))
    return _future(out)



# ---------------------------------------------------------------- Titlar på två språk
def _id_of(url: str) -> str:
    m = re.search(r"/(?:detail|item|repertoire)/(\d+)", url or "")
    return m.group(1) if m else ""


def _merge_en(rows: list[Performance], en_rows: list[Performance], orig_lang: str, id_only: bool = False) -> list[Performance]:
    by_id, by_dt = {}, {}
    for e in en_rows:
        if _id_of(e.url):
            by_id.setdefault((_id_of(e.url), e.date, e.time), e)
        by_dt.setdefault((e.date, e.time), []).append(e)
    own_dt: dict = {}
    for p in rows:
        own_dt[(p.date, p.time)] = own_dt.get((p.date, p.time), 0) + 1
    for p in rows:
        e = None if id_only else by_id.get((_id_of(p.url), p.date, p.time))
        if e is None:
            cand = by_dt.get((p.date, p.time)) or []
            # strikt läge (utan klockslag/gemensamma id): bara när dagen har en enda föreställning på båda språken
            ok = len(cand) == 1 and (not id_only or own_dt[(p.date, p.time)] == 1)
            e = cand[0] if ok else None
        if e is None or not e.title or e.title == p.title or re.search(r"[\u0400-\u04ff\u0370-\u03ff]", e.title):
            continue
        p.titles = {**p.titles, orig_lang: p.title, "en": e.title}
        if e.url and e.url != p.url:
            p.urls = {**p.urls, orig_lang: p.url, "en": e.url}
    # Samma originaltitel har samma engelska titel: fyll i föreställningar som inte kunde paras ihop
    known = {}
    for p in rows:
        if p.titles.get("en"):
            known.setdefault(p.title, set()).add(p.titles["en"])
    for p in rows:
        en = known.get(p.title)
        if not p.titles.get("en") and en and len(en) == 1:
            p.titles = {**p.titles, orig_lang: p.title, "en": next(iter(en))}
    return rows


def _with_en(fetch, fetch_en, orig_lang: str, id_only: bool = False):
    def run() -> list[Performance]:
        rows = fetch()
        try:
            return _merge_en(rows, fetch_en(), orig_lang, id_only)
        except Exception:
            return rows  # engelska sidan är en bonus; originalet räcker
    return run

