"""Mudeli aus tulemuslikkus (lehele /analuus/) ja nädala lood lehe jaoks."""
import unittest
from datetime import date, datetime
from types import SimpleNamespace

from analuus import lood, nadalaraport, tulemuslikkus as tu, tulemus as tul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, Event


def liiga(nimi="Premium liiga", level=1, kordusi=4):
    teams = list("ABCDEFGH")
    out, i = [], 0
    for _ in range(kordusi):
        for a in teams:
            for b in teams:
                if a != b:
                    i += 1
                    # A tugevaim, H nõrgim: tugevam võidab
                    res = "2-0" if a < b else "0-1"
                    out.append(Event(id=f"x{nimi[:2]}{i}", sport="jalgpall", league=nimi, start=datetime(2026, 3, 1 + i % 28, 12, 0, tzinfo=TALLINN), home=a, away=b,
                                     venue="V", city="Tallinn", url="https://x", source="t", result=res, level=level))
    return out


def mangud(events):
    return lood.mangud(events, Teams().fit(events))


class TulemuslikkusTest(unittest.TestCase):
    def test_model_beats_frequency_baseline_on_predictable_league(self):
        r = tu.koosta(mangud(liiga()))
        self.assertGreater(r["n"], 100)
        self.assertLess(r["brier"], r["brier_baas"])            # tugevam võidab alati: mudel õpib
        self.assertLess(r["hi"], 0)                             # vahe on kindel
        self.assertGreater(r["tapsus"], r["kodu_tapsus"])
        self.assertTrue(r["kalibratsioon"])
        self.assertEqual(r["liigad"][0]["liiga"], "Premium liiga")

    def test_only_levels_1_2_and_leagues_are_evaluated(self):
        self.assertIsNone(tu.koosta(mangud(liiga(level=4))))     # noorte tase: ei hinnata
        self.assertIsNone(tu.koosta(mangud(liiga("Eesti karikas"))))   # karikas pole liiga

    def test_too_little_data_gives_none(self):
        self.assertIsNone(tu.koosta(mangud(liiga(kordusi=1)[:10])))


class LeheLoodTest(unittest.TestCase):
    def test_page_stories_list_only_main_levels_and_count_the_rest(self):
        r = {"nadal": "2026-W47", "algus": "2026-11-16", "lopp": "2026-11-22", "mange_tulemusega": 3, "mange_alade_kaupa": {"jalgpall": 3},
             "ullatused": [], "seeriad": {"jatkub": [
                 {"meeskond": "A", "sport": "jalgpall", "liiga": "Premium liiga", "tase": 1, "tyyp": "voidud", "pikkus": 5, "paev": "2026-11-20", "usaldusvaarne": True},
                 {"meeskond": "U", "sport": "jalgpall", "liiga": "U15 esiliiga", "tase": 4, "tyyp": "voidud", "pikkus": 9, "paev": "2026-11-20", "usaldusvaarne": True}], "katkes": []},
             "tasavagised": [], "rekordid": [], "markused": []}
        r["seeriad"]["jatkub"][0]["tyyp"] = r["seeriad"]["jatkub"][1]["tyyp"] = "võidud"
        d = nadalaraport.lehe_lood(r)
        s = next(x for x in d["sektsioonid"] if x["title"].startswith("Seeriad, mis"))
        self.assertEqual(len(s["rows"]), 1)
        self.assertNotIn("**", s["rows"][0])                  # markdown märgised ära
        self.assertTrue(s["rows"][0].startswith("A:"))
        self.assertEqual(s["teisi"], 1)                       # noorte juhtum ainult arvuna
        self.assertEqual(d["algus"], date(2026, 11, 16))


if __name__ == "__main__":
    unittest.main()
