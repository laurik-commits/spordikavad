"""Põhja suusaalade juunioride ja U23 MM (fis_jmm.py, analuus/jmm.py). Fixture'id: FIS-i lehed lühendatud, nimed asendatud."""

import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import fis_jmm
from analuus.jmm import Jmm, kirjeldus, medalid

FIX = Path(__file__).parent / "fixtures" / "fis_jmm"
TLN = ZoneInfo("Europe/Tallinn")


def lae(n):
    return (FIX / n).read_text(encoding="utf-8")


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        if "event-details" in url:
            if "eventid=62427" in url:
                return lae("event_62427.html")
            return "<html></html>"   # muud alad: võistlusi pole
        rid = url.rsplit("raceid=", 1)[1]
        if rid in ("51346", "51361"):
            return lae(f"results_{rid}.html")
        return "<html></html>"   # tulemust pole (veel)


def rida(home, league, start):
    return SimpleNamespace(sport="suusatamine", league=league, home=home, time_tbc=False, start=start)


class TestParse(unittest.TestCase):
    def test_event(self):
        r = fis_jmm.parse_event(lae("event_62427.html"), 2026)
        self.assertEqual([(x["id"], x["klass"], x["sugu"], x["paev"]) for x in r],
                         [("51348", "WJC", "M", "2026-03-02"), ("51346", "WJC", "W", "2026-03-02"), ("51361", "WJC", "A", "2026-03-08")])

    def test_tulemused(self):
        s = fis_jmm.parse_results(lae("results_51346.html"))
        self.assertEqual((s["voistkond"], s["esikolm"], s["est"]), (False, [[1, "AUT"], [2, "NOR"], [3, "NOR"]], [6, 22]))
        t = fis_jmm.parse_results(lae("results_51361.html"))
        self.assertEqual((t["voistkond"], t["est"]), (True, [14]))   # liikmete read (riigita) ei loe
        h = fis_jmm.parse_results(lae("results_7708.html"))
        self.assertEqual(h["esikolm"], [[1, "SLO"], [2, "AUT"], [2, "GER"]])   # jagatud teine koht
        self.assertIsNone(fis_jmm.parse_results("<html></html>"))
        self.assertNotIn("nimi", json.dumps([s, t, h]))

    def test_abi(self):
        self.assertEqual(kirjeldus("20km Mass Start Free"), "20 km vabatehnikas")
        self.assertEqual(kirjeldus("4x5km Relay Classic/Free"), "")
        self.assertEqual(medalid([[1, "NOR"], [2, "AUT"], [2, "GER"], [1, "AUT"]])[0], "Austria: kuld 1, hõbe 1, pronks 0")


class TestUuenda(unittest.TestCase):
    def test_uuenda_ja_tekst(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "jmm.json"
            f = FakeFetcher()
            self.assertEqual(fis_jmm.uuenda(f, date(2026, 12, 30), path=path), 2)
            self.assertFalse([u for u in f.urls if "eventid=63103" in u])   # tänavune MM pole veel alanud
            d = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(d["valmis"], [])   # meeste sprindi tulemust polnud: proovitakse uuesti
            self.assertNotIn("SPORTLANE", path.read_text(encoding="utf-8"))
        J = Jmm(d)
        sprint = rida("Juunioride ja U23 MM, murdmaa: juunioride sprint klassikas (kvalifikatsioon 9.00, finaalid 11.30)",
                      "Murdmaasuusatamine", datetime(2027, 1, 19, 9, tzinfo=TLN))
        u = J.for_game(sprint, date(2027, 1, 10))
        self.assertEqual(u["lugu"]["pealkiri"], "Mis on kaalul: juunioride sprint klassikas (murdmaa)")
        tekst = " ".join(u["lugu"]["loigud"])
        self.assertIn("Mullu Lillehammeris (vabatehnikas): 1. Austria, 2. Norra, 3. Norra. Eesti parim koht 6. (6 võistleja seas).", tekst)
        teade = rida("Juunioride ja U23 MM, murdmaa: juunioride segateatesõit 4 × 5 km", "Murdmaasuusatamine", datetime(2027, 1, 24, 8, 45, tzinfo=TLN))
        self.assertIn("Eesti parim koht 14. (5 võistkonna seas)", " ".join(J.for_game(teade, date(2027, 1, 10))["lugu"]["loigud"]))
        # U23 rida ei seostu juunioride võistlusega
        u23 = rida("Juunioride ja U23 MM, murdmaa: U23 sprint klassikas (kvalifikatsioon 9.00, finaalid 11.30)",
                   "Murdmaasuusatamine", datetime(2027, 1, 20, 9, tzinfo=TLN))
        self.assertIsNone(J.for_game(u23, date(2027, 1, 10)))
        # kokkuvõte: tänavune segateatesõit on peetud
        d["voistlused"]["99"] = {"aasta": 2027, "ala": "CC", "klass": "WJC", "sugu": "A", "paev": "2027-01-24", "koht": "Otepää",
                                 "pealkiri": "4x5km Relay Classic/Free", "tulemus": {"n": 20, "voistkond": True,
                                 "esikolm": [[1, "NOR"], [2, "SWE"], [3, "FIN"]], "est": [7]}}
        p = Jmm(d).for_game(teade, date(2027, 1, 25))
        self.assertEqual(p["lugu"]["pealkiri"], "Juunioride segateatesõit 4 × 5 km (murdmaa): Eesti parim 7.")
        self.assertIn("1. Norra, 2. Rootsi, 3. Soome. Eesti: 7. koht (20 võistkonna seas). Mullu oli Eesti parim 14.", p["lugu"]["loigud"][0])
        self.assertEqual(p["parast"][0]["items"][0], "Norra: kuld 1, hõbe 0, pronks 0")

    def test_muu_rida_ei_seostu(self):
        J = Jmm({"voistlused": {}})
        self.assertIsNone(J.for_game(rida("Kahevõistluse MK: meeste Gundersen", "Kahevõistlus", datetime(2027, 1, 16, tzinfo=TLN))))


if __name__ == "__main__":
    unittest.main()
