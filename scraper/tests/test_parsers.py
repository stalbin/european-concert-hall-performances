"""Tester för tolkningen (utan nätverk). Kör: python -m pytest scraper/tests"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sources")]

from common import iso_to_local, today_in  # noqa: E402
import cards  # noqa: E402
import genres  # noqa: E402
import houses  # noqa: E402

TODAY = date(2026, 11, 29)


def test_iso_to_local_house_time():
    assert iso_to_local("2026-11-29T18:30:00.000Z", "Europe/Amsterdam") == ("2026-11-29", "19:30")
    assert iso_to_local("2027-06-10T18:30:00Z", "Europe/London") == ("2027-06-10", "19:30")
    assert iso_to_local("2026-12-31T23:30:00Z", "Europe/Helsinki") == ("2027-01-01", "01:30")


def test_today_per_house():
    for h in houses.HOUSES:
        assert today_in(h["tz"])  # alla tidszoner finns


def test_dates_in_many_languages():
    f = lambda t: cards.date_time(t, TODAY)  # noqa: E731
    assert f("So 29.11.2026 20:00") == ("2026-11-29", "20:00")
    assert f("Sunday 6 December 2026, 3pm") == ("2026-12-06", "15:00")
    assert f("zo 13 dec 2026 20:15") == ("2026-12-13", "20:15")
    assert f("mar. 1 Déc") == ("2026-12-01", "")
    assert f("12 mars 2027") == ("2027-03-12", "")
    assert f("Sunnuntai 6.12. • 19:00") == ("2026-12-06", "19:00")
    assert f("29 nov 19.30") == ("2026-11-29", "19:30")
    assert f("2027. január 15. 19:30") == ("2027-01-15", "19:30")
    assert f("15 January") == ("2027-01-15", "")       # nästa år när datumet redan varit för länge sedan
    assert f("26.10 poniedziałek / 09:00")[0] == "2026-10-26"  # nyss förbi: ingen gissning på nästa år


def test_absolute_time():
    tz = ZoneInfo("Europe/Zurich")
    assert cards.absolute_time("2026-12-06T10:15:00Z", tz) == ("2026-12-06", "11:15")
    assert cards.absolute_time("1796552100", tz) == ("2026-12-06", "11:15")
    assert cards.absolute_time("6. Dez", tz) is None


_HTML = """
<ul>
 <li class="ev"><span class="d">So 06.12.2026</span><span class="t">11.15 Uhr</span><h3><a href="/k/1">Weihnachtssingen</a></h3>
   <p>Chöre der Singschule</p></li>
 <li class="ev"><span class="d">Di 08.12.2026</span><span class="t">19.30 Uhr</span><h3><a href="/k/2">Belcea Quartet</a></h3></li>
 <li class="ev"><span class="d">Mi 09.12.2026</span><span class="t">20.00 Uhr</span><h3><a href="/k/3">Comedy Night</a></h3></li>
 <li class="ev"><span class="d">Do 10.12.2026</span><span class="t">19.30 Uhr</span><h3><a href="/k/4">Führung durch das Haus</a></h3></li>
</ul>"""


def test_cards_with_selectors_and_finish():
    house = {"id": "x", "name": "Testhaus", "tz": "Europe/Berlin", "city": "Berlin"}
    cfg = {"card": "li.ev", "title": "h3", "date": ".d", "time": ".t"}
    rows = cards.parse_cards(_HTML, "https://example.org/programm", house, cfg)
    assert [(r.date, r.time) for r in rows][:2] == [("2026-12-06", "11:15"), ("2026-12-08", "19:30")]
    assert rows[0].url == "https://example.org/k/1"
    if today_in("Europe/Berlin").isoformat() <= "2026-12-06":
        out = cards.finish(house, {"exclude": houses._EXCL}, rows)
        assert [(p.title, p.genre) for p in out] == [("Weihnachtssingen", "Kör & vokal"), ("Belcea Quartet", "Kammarmusik")]


def test_auto_cards():
    rows = cards.parse_cards(_HTML, "https://example.org/", {"id": "x", "tz": "Europe/Berlin"}, {})
    assert {r.title for r in rows} >= {"Weihnachtssingen", "Belcea Quartet"}


def test_genres():
    g = genres.concert_genre
    assert g("Symphoniker Hamburg / Sylvain Cambreling – Mozart") == "Orkester"
    assert g("Chamber Orchestra of Europe / Kirill Gerstein") == "Orkester"
    assert g("Belcea Quartet") == "Kammarmusik"
    assert g("Seong-Jin Cho, Klavier") == "Recital"
    assert g("Benjamin Grosvenor piano") == "Recital"
    assert g("Bach, Weihnachtsoratorium") == "Kör & vokal"
    assert g("Le Messie - Haendel") == "Kör & vokal"
    assert g("Familienkonzert: Peter und der Wolf") == "Barn & familj"
    assert g("Don Giovanni (konzertant)") == "Opera"
    assert g("Mitsuko Uchida") == "Övrigt"
    assert g("Mitsuko Uchida", default="Recital") == "Recital"


def test_unwanted():
    u = genres.is_unwanted
    assert u("Kamal Kharmach - Mag Ik Even? 2026", "", {"strict": True})
    assert u("Candlelight Concerts - Coldplay & Ed Sheeran", "", {})
    assert u("Rondleiding + gratis lunchconcert", "", {})
    assert not u("Kammermusik-Lunchkonzert", "", {"strict": True})
    assert not u("Glenn Miller Orchestra – Christmas Show", "Jazz", {"strict": True})
    assert not u("Mitsuko Uchida", "", {"strict": True}, "Klavierabend mit Werken von Schubert")


def test_all_houses_have_valid_config():
    ids = [h["id"] for h in houses.HOUSES]
    assert len(ids) == len(set(ids))
    for h in houses.HOUSES:
        cfg = houses.CFG[h["id"]]
        ZoneInfo(h["tz"])
        assert h["web"].startswith("http")
        assert len(h["country"]) == 2
        kinds = [k for k in ("cards", "tnew", "secutix", "koobin", "spektrix", "custom") if k in cfg]
        assert len(kinds) <= 1, h["id"]
        if "cards" in cfg:
            assert cfg["cards"]["url"]
