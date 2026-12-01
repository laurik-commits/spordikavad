"""Eesti meeskonnad välismaal (telekavast): tuvastus, liitmine, uuendus, ainult eraldi osas lehel, kalender.json ja iCal-voos."""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import build
import ulekanded
import valismangud as v
from scrapers import config
from scrapers.model import new_event

TALLINN = ZoneInfo("Europe/Tallinn")
TODAY = date(2026, 11, 20)
CFG = {"valismeeskond": [{"sport": "korvpall", "nimi": "Kalev"}, {"sport": "jalgpall", "nimi": "Flora"}],
       "koduhall": [{"sport": "korvpall", "nimi": "Keila", "koht": "Keila Tervisekeskus"}]}


def stream(home, away, sport="korvpall", by="Delfi TV", day=22, hour=19, url="https://tv.example/kava"):
    return {"start": datetime(2026, 11, day, hour, 0, tzinfo=TALLINN), "sport": sport, "home": home, "away": away, "url": url, "by": by}


def host_event(home, away="Vastane", sport="korvpall"):
    return new_event(source="t", sport=sport, league="Liiga", start=datetime(2026, 11, 29, 18, 0, tzinfo=TALLINN), home=home, away=away,
                     venue="Hall", city="Tallinn", url="https://x.ee/")


class DetectTest(unittest.TestCase):
    def test_national_team_abroad_merges_channels(self):
        got = v.valjavota([stream("Prantsusmaa", "Eesti", by="ERR"), stream("Prantsusmaa", "Eesti", by="Go3 (tasuline)", url="https://go3.ee/")], [], CFG)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["by"], ["ERR", "Go3 (tasuline)"])
        self.assertEqual(got[0]["also"], [{"by": "Go3 (tasuline)", "url": "https://go3.ee/"}])

    def test_koondis_names(self):
        for name in ("Eesti", "Eesti U21", "Eesti U-19", "Eesti naised"):
            self.assertTrue(v.is_koondis(name), name)
        for name in ("Eesti Maaülikool/Embach", "Eesti Energia", "Eestlane"):
            self.assertFalse(v.is_koondis(name), name)

    def test_club_only_as_away_and_not_domestic(self):
        self.assertEqual(len(v.valjavota([stream("BK Liepaja", "Bigbank/Kalev")], [], CFG)), 1)
        self.assertEqual(v.valjavota([stream("Bigbank/Kalev", "BK Liepaja")], [], CFG), [])          # Eesti klubi kodumäng: mitte välismäng
        self.assertEqual(v.valjavota([stream("Keila KK", "Bigbank/Kalev")], [], CFG), [])            # kodu on Eesti klubi (koduhalli tabel)
        self.assertEqual(v.valjavota([stream("Rapla", "Bigbank/Kalev")], [host_event("Rapla")], CFG), [])   # kodu on meie andmetes Eesti kodumeeskond
        self.assertEqual(v.valjavota([stream("Prantsusmaa", "Soome")], [], CFG), [])                  # Eesti meeskonda pole

    def test_row_matching_a_calendar_game_is_skipped(self):
        e = new_event(source="t", sport="korvpall", league="Liiga", start=datetime(2026, 11, 22, 19, 0, tzinfo=TALLINN), home="Eesti", away="Prantsusmaa",
                      venue="Hall", city="Tallinn", url="https://x.ee/", level=5)
        self.assertEqual(v.valjavota([stream("Eesti", "Prantsusmaa")], [e], CFG), [])

    def test_other_sport_does_not_match_club(self):
        self.assertEqual(v.valjavota([stream("FC Elva", "Kalev", sport="jalgpall")], [], CFG), [])   # Kalev on korvpalliklubi


class UpdateTest(unittest.TestCase):
    def rec(self, day, by=("ERR",), home="X", away="Eesti"):
        s = datetime(2026, 11, day, 19, 0, tzinfo=TALLINN)
        return {"id": f"{home}{day}", "sport": "korvpall", "start": s.isoformat(), "home": home, "away": away, "by": list(by), "url": "u", "also": []}

    def test_update_keeps_recent_past_drops_old_and_cancelled(self):
        old = [self.rec(1), self.rec(15), self.rec(25), self.rec(26, by=("Delfi TV",))]
        new = [self.rec(27)]
        out = v.update(old, new, TODAY, refreshed={"ERR"}, days_back=14)
        ids = {g["id"] for g in out}
        self.assertEqual(ids, {"X15", "X26", "X27"})   # X1 liiga vana, X25 kadus ERR kavast (jäi ära); X26 Delfi kava ei loetud: jääb

    def test_by_day_and_rows(self):
        games = [self.rec(22), self.rec(23)]
        day = v.by_day(games, [date(2026, 11, 22), date(2026, 11, 24)])
        self.assertEqual(day[date(2026, 11, 22)][0]["time"], "19:00")
        self.assertEqual(day[date(2026, 11, 24)], [])
        self.assertEqual(len(v.calendar_rows(games, date(2026, 11, 23))), 1)

    def test_save_load_roundtrip_only_when_changed(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "v.json"
            v.save([self.rec(22)], p)
            first = p.stat().st_mtime_ns
            v.save([self.rec(22)], p)
            self.assertEqual(p.stat().st_mtime_ns, first)
            self.assertEqual(len(v.load(p)), 1)

    def test_config_validates(self):
        self.assertEqual(ulekanded.validate(ulekanded.load()), [])
        self.assertTrue(ulekanded.validate({"valismeeskond": [{"sport": "x", "nimi": "FC"}]}))


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp())
        cls.game = new_event(source="t", sport="korvpall", league="Meistriliiga", start=datetime(2026, 11, 22, 18, 0, tzinfo=TALLINN), home="Kalev", away="Rapla",
                             venue="Kalevi spordihall", city="Tallinn", url="https://example.org/k")
        cls.foreign = v.update([], v.valjavota([stream("BK Liepaja", "Bigbank/Kalev", day=22), stream("Prantsusmaa", "Eesti", by="ERR", day=22, hour=20)], [], CFG), TODAY)
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1}, "geo": dict(config.load()["geo"], default="tallinn"),
               "source": config.load()["source"]}
        build.render([cls.game], cfg, TODAY, cls.out, foreign=cls.foreign)

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_day_page_has_separate_section_at_bottom(self):
        page = self.read("2026-11-22/index.html")
        self.assertIn('<details class="valis">', page)
        self.assertIn("Eesti meeskonnad välismaal (telekavast)", page)
        self.assertIn("BK Liepaja – Bigbank/Kalev", page)
        self.assertGreater(page.index('<details class="valis">'), page.index("Kalev – Rapla"))   # kõige all
        self.assertNotIn('class="valis"', self.read("2026-11-23/index.html"))                      # teisel päeval ei ole

    def test_foreign_games_stay_out_of_calendar_events_sitemap_and_pages(self):
        data = json.loads(self.read("kalender.json"))
        self.assertEqual([e["h"] for e in data["events"]], ["Kalev"])
        self.assertEqual(len(data["valis"]), 2)
        self.assertEqual({r["b"] for r in data["valis"]}, {"Delfi TV", "ERR"})
        events = json.loads(self.read("events.json"))["events"]
        self.assertEqual(len(events), 1)
        self.assertNotIn(self.foreign[0]["id"], self.read("sitemap.xml"))
        self.assertFalse((self.out / "m" / self.foreign[0]["id"]).exists())
        self.assertNotIn("Liepaja", self.read("kaart/andmed.json"))

    def test_ical_feed_links_to_tv_schedule_not_to_missing_page(self):
        text = (self.out / "ics" / "valismaal.ics").read_bytes().decode("utf-8")
        self.assertIn("SUMMARY:BK Liepaja – Bigbank/Kalev", text)
        self.assertIn("URL:https://tv.example/kava", text)
        self.assertNotIn("/m/", text)
        self.assertIn("valismaal.ics", self.read("kalendrid/index.html"))


if __name__ == "__main__":
    unittest.main()
