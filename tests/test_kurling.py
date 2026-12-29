"""Kurlingu turniiri ajalugu (analuus/kurling.py, kurling.toml)."""

import unittest
from datetime import date, datetime
from types import SimpleNamespace

from analuus.kurling import Kurling, load


def rida(home, start, end=None, sport="kurling"):
    return SimpleNamespace(sport=sport, home=home, start=start, end=end)


class TestKurling(unittest.TestCase):
    def test_eelvaade(self):
        k = Kurling(load())
        u = k.for_game(rida("Segapaaride Tallinna MK-etapp", datetime(2027, 1, 18), "2027-01-24"), date(2026, 12, 30))
        t = " ".join(u["lugu"]["loigud"])
        self.assertIn("on peetud 10 korda (2017–2026)", t)
        self.assertIn("Eesti paar on olnud finaalis 6 korda (2017, 2018, 2019, 2022, 2023 ja 2025), aga turniiri pole kordagi võitnud.", t)
        self.assertIn("Ülejäänud aastatest oli Eesti paar kolmas aastal 2024.", t)
        self.assertIn("Võidud riikide kaupa: Norra 3, Venemaa 3,", t)
        self.assertIn("Norra on võitnud 2 viimast turniiri järjest.", t)
        self.assertEqual(u["enne"][0]["items"][0], "2026: 1. Norra, 2. Jaapan, 3. Rootsi, 4. Šveits")
        self.assertIn("2023: 1. Norra, 2. Eesti, 3. Šveits ja Holland (segapaar), 4. Soome", u["enne"][0]["items"])

    def test_kokkuvote_ja_seos(self):
        d = load()
        d["turniir"][0]["tulemused"].append({"aasta": 2027, "kohad": ["SWE", "EST", "NOR"]})
        k = Kurling(d)
        u = k.for_game(rida("Segapaaride Tallinna MK-etapp", datetime(2027, 1, 18), "2027-01-24"), date(2027, 1, 25))
        self.assertEqual(u["lugu"]["pealkiri"], "Tallinn Masters Mixed Doubles 2027: Eesti 2.")
        self.assertIsNone(k.for_game(rida("Segapaaride Tallinna MK-etapp", datetime(2027, 9, 10)), date(2027, 1, 1)))   # teine kuu
        self.assertIsNone(k.for_game(rida("Eesti meistrivõistlused", datetime(2027, 1, 18)), date(2027, 1, 1)))
        self.assertIsNone(k.for_game(rida("Segapaaride Tallinna MK-etapp", datetime(2027, 1, 18), sport="jaahoki"), date(2027, 1, 1)))


if __name__ == "__main__":
    unittest.main()
