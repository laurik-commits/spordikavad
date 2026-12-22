"""Ilmaprognoos (Open-Meteo): vastuse lugemine, tunni valik, aken, kirje kuju, näitamine lehtedel ja viitamine."""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import build
import ilm
from analuus.paigad import Paigad, Paik
from scrapers import config
from scrapers.model import new_event

TALLINN = ZoneInfo("Europe/Tallinn")
TODAY = date(2026, 12, 1)
NOW = datetime(2026, 12, 1, 6, 5, tzinfo=TALLINN)


def hourly(temp=-2.4, rain=0.4, code=63, wind=5.2, pres=1008.6):
    times = ["2026-12-02T18:00", "2026-12-02T19:00", "2026-12-02T20:00"]
    return {"hourly": {"time": times, "temperature_2m": [0.0, temp, 1.0], "precipitation": [0, rain, 0], "weather_code": [3, code, 3],
                       "wind_speed_10m": [1, wind, 2], "pressure_msl": [1000, pres, 1001]}}


class FakeFetcher:
    def __init__(self, fail=False):
        self.urls, self.fail = [], fail

    def get(self, url):
        self.urls.append(url)
        if self.fail:
            raise OSError("maas")
        n = url.split("latitude=")[1].split("&")[0].count(",") + 1
        return json.dumps([hourly() for _ in range(n)] if n > 1 else hourly())


def paigad(*venues):
    return Paigad([Paik(v, "Tallinn", 59.4 + i / 100, 24.7, "tapne", (v,)) for i, v in enumerate(venues)])


def game(h=19, venue="Kalevi spordihall", tbc=False, day=2, minute=0):
    return new_event(source="t", sport="korvpall", league="Liiga", start=datetime(2026, 12, day, h, minute, tzinfo=TALLINN), home="Kalev", away="Rapla",
                     venue=venue, city="Tallinn", url="https://x.ee/", time_tbc=tbc)


class IlmTest(unittest.TestCase):
    def test_formatting_and_codes(self):
        self.assertEqual(ilm._num(-2.4), "−2")
        self.assertEqual(ilm._num(0.4, 1), "0,4")
        self.assertEqual(ilm._num(-0.2), "0")                       # „−0“ ei näidata
        self.assertEqual(ilm.kood(63)[1], "vihm")
        self.assertEqual(ilm.kood(999)[1], "ilm")
        self.assertEqual(ilm.hour_key(datetime(2026, 12, 2, 19, 20, tzinfo=TALLINN)), "2026-12-02T19:00")
        self.assertEqual(ilm.hour_key(datetime(2026, 12, 2, 19, 40, tzinfo=TALLINN)), "2026-12-02T20:00")

    def test_record_has_temperature_rain_wind_and_pressure(self):
        got = ilm.koosta([game()], paigad("Kalevi spordihall"), FakeFetcher(), TODAY, NOW)
        r = got[game().id]
        self.assertEqual((r["t"], r["text"], r["p"], r["w"], r["h"]), ("−2", "vihm", "0,4", "5", "1009"))
        self.assertEqual(r["txt"], "🌧️ −2°")
        self.assertIn("sademeid 0,4 mm/h", r["title"])
        self.assertEqual(r["updated"], "1.12 kell 06:05")

    def test_skips_tbc_unknown_venue_and_out_of_window(self):
        evs = [game(tbc=True), game(venue="Tundmatu"), game(day=20), game(day=30)]
        self.assertEqual(ilm.koosta(evs, paigad("Kalevi spordihall"), FakeFetcher(), TODAY, NOW), {})
        past = new_event(source="t", sport="korvpall", league="L", start=datetime(2026, 11, 30, 19, 0, tzinfo=TALLINN), home="A", away="B", venue="Kalevi spordihall",
                         city="Tallinn", url="u")
        self.assertEqual(ilm.koosta([past], paigad("Kalevi spordihall"), FakeFetcher(), TODAY, NOW), {})   # möödunud mängule ilma ei näidata

    def test_batches_and_one_failed_batch_does_not_break_the_rest(self):
        pts = [(59.0 + i / 100, 24.0) for i in range(120)]
        f = FakeFetcher()
        self.assertEqual(len(ilm.fetch(f, pts)), 120)
        self.assertEqual(len(f.urls), 3)                          # 50 + 50 + 20
        self.assertIn("hourly=temperature_2m,precipitation,weather_code,wind_speed_10m,pressure_msl", f.urls[0])
        self.assertIn("forecast_days=16", f.urls[0])
        self.assertEqual(ilm.fetch(FakeFetcher(fail=True), pts), {})

    def test_missing_values_give_no_record(self):
        self.assertIsNone(ilm.kokkuvote([None, 0, 3, 1, 1000], NOW, "x"))
        self.assertIsNone(ilm.kokkuvote(None, NOW, "x"))


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp())
        cls.g = game()
        cls.w = ilm.koosta([cls.g], paigad("Kalevi spordihall"), FakeFetcher(), TODAY, NOW)
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1}, "geo": dict(config.load()["geo"], default="tallinn"),
               "source": config.load()["source"]}
        build.render([cls.g], cfg, TODAY, cls.out, weather=cls.w)
        cls.out2 = Path(tempfile.mkdtemp())
        build.render([cls.g], cfg, TODAY, cls.out2)

    def read(self, rel, out=None):
        return ((out or self.out) / rel).read_text(encoding="utf-8")

    def test_day_row_game_page_calendar_json_and_attribution(self):
        day = self.read("2026-12-02/index.html")
        self.assertIn('class="wx"', day)
        self.assertIn("🌧️ −2°", day)
        self.assertIn("open-meteo.com", day)
        game_page = self.read(f"m/{self.g.id}/index.html")
        self.assertIn("õhurõhk 1009 hPa", game_page)
        self.assertIn("tuul 5 m/s", game_page)
        self.assertIn("Open-Meteo.com", game_page)
        row = json.loads(self.read("kalender.json"))["events"][0]
        self.assertEqual(row["wx"], "🌧️ −2°")

    def test_nothing_without_weather(self):
        self.assertNotIn('class="wx"', self.read("2026-12-02/index.html", self.out2))
        self.assertNotIn("Open-Meteo", self.read("2026-12-02/index.html", self.out2))
        self.assertNotIn("Ilm mängu ajal", self.read(f"m/{self.g.id}/index.html", self.out2))
        self.assertNotIn("wx", json.loads(self.read("kalender.json", self.out2))["events"][0])

    def test_map_and_ical_stay_without_weather(self):
        self.assertNotIn("°", self.read("kaart/andmed.json"))
        for p in (self.out / "ics").rglob("*.ics"):
            self.assertNotIn("°C", p.read_text(encoding="utf-8"))



class CacheTest(unittest.TestCase):
    def test_same_day_only(self):
        path = Path(tempfile.mkdtemp()) / "ilm.json"
        self.assertEqual(ilm.lae(date(2026, 12, 22), path), {})                 # faili pole
        ilm.salvesta({"abc": {"txt": "☀️ 3°"}}, date(2026, 12, 22), path)
        self.assertEqual(ilm.lae(date(2026, 12, 22), path), {"abc": {"txt": "☀️ 3°"}})
        self.assertEqual(ilm.lae(date(2026, 12, 23), path), {})                 # eilset prognoosi ei näidata


if __name__ == "__main__":
    unittest.main()
