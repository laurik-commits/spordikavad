import unittest
from datetime import date, datetime, timedelta, timezone

from analuus.iluuisutamine import Iluuisutamine, load, nimed_lubatud
from scrapers.model import Event

TZ = timezone(timedelta(hours=2))


def ev(home="Eesti Meistrivõistlused 2027", start=datetime(2026, 12, 15, tzinfo=TZ), end="2026-12-16"):
    return Event(id="x", sport="uisutamine", league="Iluuisutamine", start=start, home=home, away="", venue="Tondiraba jäähall",
                 city="Tallinn", url="", source="uisutamine_eul", time_tbc=True, result="", level=1, end=end)


DATA = {
    "sportlane": [{"nimi": "Anna Aas", "isu": "https://results.isu.org/bios/x.htm", "vanus_kontrollitud": "2026-12-28",
                   "tiitlid": [{"voistlus": "Euroopa meistrivõistlused 2026", "koht": 1, "url": "u"}]}],
    "voistlus": [{"nimi": "Eesti Meistrivõistlused 2027", "algus": "2026-12-15", "allikad": ["a"],
                  "ajakava": [{"paev": "2026-12-15", "algus": "19:20", "lopp": "20:15", "osa": "Naiste lühikava"}],
                  "klass": [{"nimi": "Naised", "tulemused": [
                      {"koht": 1, "nimi": "Anna Aas", "lk": 70.0, "vk": 140.5, "kokku": 210.5, "lk_koht": 1},
                      {"koht": 2, "nimi": "Liis Lepp", "kokku": 200.0, "lk_koht": 3},
                      {"koht": 3, "kokku": 150.25}]}]}],
}


class TestIluuisutamine(unittest.TestCase):
    def test_summary_names_only_listed_athletes(self):
        u = Iluuisutamine(DATA).for_game(ev(), date(2026, 12, 28))
        tekst = " ".join(u["lugu"]["loigud"]) + " ".join(i for s in u["parast"] for i in s["items"])
        self.assertIn("Eesti meistriks tuli Anna Aas 210,50 punktiga (lühikava 70,00, vabakava 140,50).", tekst)
        self.assertIn("Vahe teisega oli 10,50 punkti.", tekst)
        self.assertNotIn("Liis Lepp", tekst)   # vanus kontrollimata → nimeta
        self.assertIn("2. koha sportlane oli pärast lühikava 3., lõpuks 2.", tekst)
        self.assertIn("Anna Aas on Euroopa meister (2026).", tekst)
        self.assertIn("19:20–20:15: Naiste lühikava", tekst)

    def test_before_shows_schedule_only(self):
        u = Iluuisutamine(DATA).for_game(ev(), date(2026, 12, 10))
        self.assertIn("enne", u)
        self.assertNotIn("parast", u)

    def test_preview_season_bests_of_entrants_only(self):
        data = {"sportlane": [dict(DATA["sportlane"][0], hooaja_parim={"kokku": 205.0, "voistlus": "ISU CS X 2026", "kuupaev": "2026-11-20"}),
                              {"nimi": "Mari Mets", "isu": "https://results.isu.org/bios/y.htm", "vanus_kontrollitud": "2026-12-28",
                               "hooaja_parim": {"kokku": 199.0, "voistlus": "ISU CS Y 2026", "kuupaev": "2026-11-01"}}],
                "voistlus": [{"nimi": "Tallink Hotels Cup 2027", "algus": "2027-02-18",
                              "ajakava": [{"paev": "2027-02-18", "algus": "12:00", "lopp": "13:00", "osa": "Naiste lühikava"}],
                              "osalejad": [{"nimi": "Anna Aas", "klass": "Naised"}, {"nimi": "Liis Lepp", "klass": "Naised"}]}]}
        e = ev(home="Tallink Hotels Cup 2027", start=datetime(2027, 2, 18, tzinfo=TZ), end="2027-02-21")
        u = Iluuisutamine(data).for_game(e, date(2027, 2, 10))
        tekst = " ".join(u["lugu"]["loigud"]) + " ".join(i for s in u["enne"] for i in s["items"])
        self.assertIn("Naised: Anna Aas 205,00 (ISU CS X 2026, 20.11.2026)", tekst)
        self.assertNotIn("Mari Mets", tekst)    # ei ole osalejate seas
        self.assertNotIn("Liis Lepp", tekst)    # vanus kontrollimata
        self.assertIn("kell 12:00", tekst)
        self.assertIn("Anna Aas on Euroopa meister (2026).", tekst)

    def test_youth_preview_from_guide_without_times(self):
        data = {"voistlus": [{"nimi": "Eesti noorte Meistrivõistlused 2027", "algus": "2027-01-23",
                              "kava": [{"paev": "2027-01-23", "osa": "lühikavad"}, {"paev": "2027-01-24", "osa": "vabakavad"}],
                              "kategooriad": ["Juuniorid: üksiksõit."], "osalejad": [{"nimi": "Anna Aas", "klass": "Naised"}]}],
                "sportlane": DATA["sportlane"]}
        e = ev(home="Eesti noorte Meistrivõistlused 2027", start=datetime(2027, 1, 23, tzinfo=TZ), end="2027-01-24")
        u = Iluuisutamine(data).for_game(e, date(2027, 1, 10))
        tekst = " ".join(u["lugu"]["loigud"]) + " ".join(i for s in u["enne"] for i in s["items"])
        self.assertIn("Laupäeval, 23. jaanuaril on lühikavad.", tekst)
        self.assertIn("Juuniorid: üksiksõit.", tekst)
        self.assertNotIn("Anna Aas", tekst)   # noorte võistlus: nimesid ei näidata
        self.assertIn("nimesid ei näidata", u["markus"])

    def test_names_only_at_top_competitions(self):
        self.assertTrue(nimed_lubatud("Eesti Meistrivõistlused 2027"))
        self.assertTrue(nimed_lubatud("Crystal Skate Spring 2027"))
        self.assertFalse(nimed_lubatud("Eesti noorte Meistrivõistlused 2027"))
        self.assertFalse(nimed_lubatud("Olympic Spring Cup"))
        d = dict(DATA, voistlus=[dict(DATA["voistlus"][0], nimi="Gliss Open")])
        u = Iluuisutamine(d).for_game(ev(home="Gliss Open"), date(2026, 12, 28))
        self.assertNotIn("Anna Aas", " ".join(u["lugu"]["loigud"]))

    def test_no_match(self):
        self.assertIsNone(Iluuisutamine(DATA).for_game(ev(home="Tallinn Open"), date(2026, 12, 28)))
        self.assertIsNone(Iluuisutamine(DATA).for_game(ev(start=datetime(2027, 12, 15, tzinfo=TZ), end=None), date(2027, 12, 28)))

    def test_data_file_follows_name_rule(self):
        d = load()
        lubatud = {s["nimi"] for s in d.get("sportlane", []) if s.get("isu", "").startswith("https://results.isu.org/bios/")
                   and s.get("vanus_kontrollitud")}
        for s in d.get("sportlane", []):
            self.assertNotIn("synd", s)   # sünnikuupäeva ei salvestata
        for v in d.get("voistlus", []):
            for r in v.get("osalejad", []) + [r for k in v.get("klass", []) for r in k.get("tulemused", [])]:
                if r.get("nimi"):
                    self.assertTrue(nimed_lubatud(v["nimi"]), v["nimi"])
                    self.assertIn(r["nimi"], lubatud)


if __name__ == "__main__":
    unittest.main()
