"""Kahevõistluse FIS-i andmed (fis_nk.py) ja Otepää MK-etapi eelvaade/kokkuvõte (analuus/kahevoistlus.py)."""

import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import fis_nk
from analuus.kahevoistlus import Kahevoistlus, vahe

FIX = Path(__file__).parent / "fixtures" / "fis_nk"
TLN = ZoneInfo("Europe/Tallinn")


def lae(nimi):
    return (FIX / nimi).read_text(encoding="utf-8")


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        if "calendar-results" in url:
            return lae("calendar_2027.html" if "seasoncode=2027" in url else "calendar_2026.html")
        if "event-details" in url:
            return lae(f"event_{url.split('eventid=')[1].split('&')[0]}.html")
        if "results.html" in url:
            return lae(f"results_{url.split('raceid=')[1]}.html")
        if "cup-standings" in url:
            return lae("standings_M.html") if "gendercode=M" in url else "<html></html>"
        raise AssertionError(url)


def voistlus(home, start):
    return SimpleNamespace(sport="suusatamine", league="Kahevõistlus", home=home, start=start)


class TestAbi(unittest.TestCase):
    def test_nimi_ja_vanus(self):
        self.assertEqual(fis_nk.nimi("OFTEBRO Einar Luraas"), "Einar Luraas Oftebro")
        self.assertEqual(fis_nk.nimi("GERAGHTY-MOATS Tara"), "Tara Geraghty-Moats")
        self.assertTrue(fis_nk.taiskasvanu("2007", 2026))
        self.assertFalse(fis_nk.taiskasvanu("2008", 2026))   # võib olla veel 17
        self.assertFalse(fis_nk.taiskasvanu("", 2026))
        self.assertEqual(fis_nk.hooaeg(date(2026, 12, 28)), 2027)
        self.assertEqual(vahe("+1:21.9"), "1.21,9")
        self.assertEqual(vahe("+0.5"), "0,5 s")

    def test_kalender_ja_etapp(self):
        k = fis_nk.parse_calendar(lae("calendar_2027.html"))
        self.assertEqual([(e["id"], e["riik"], e["algus"]) for e in k],
                         [("63016", "AUT", date(2026, 12, 17)), ("63018", "EST", date(2027, 1, 14))])
        e = fis_nk.parse_event(lae("event_63018.html"), 2027)
        self.assertEqual([(r["id"], r["paev"], r["sugu"], r["liik"]) for r in e],
                         [("3720", "2027-01-15", "W", "MS"), ("3723", "2027-01-16", "M", "GU")])
        mullu = fis_nk.parse_event(lae("event_58159.html"), 2026)
        self.assertIn(("3506", "2026-01-10", "M", "GU"), [(r["id"], r["paev"], r["sugu"], r["liik"]) for r in mullu])

    def test_tulemus_nimed_ainult_taiskasvanul(self):
        r = fis_nk.parse_results(lae("results_3506.html"), 2026, "GU")
        self.assertEqual([(x["koht"], x["nimi"], x["vahe"]) for x in r["esikolm"]],
                         [(1, "Einar Luraas Oftebro", ""), (2, "Johannes Rydzek", "+0.5"), (3, "Andreas Skoglund", "+1.4")])
        est = r["est"]
        self.assertEqual(est[0]["nimi"], "Kristjan Ilves")
        self.assertTrue(all(x["nimi"] == "" for x in est[1:]))   # 2008–2009 sündinud
        self.assertTrue(all(x["vahe"] == "" or x["vahe"].startswith("+") for x in est))
        ms = fis_nk.parse_results(lae("results_3504.html"), 2026, "MS")
        self.assertTrue(all(x["vahe"] == "" for x in ms["esikolm"] + ms["est"]))   # ühisstardis on vahe punktides


class TestUuenda(unittest.TestCase):
    def test_uuenda_ja_lehe_tekst(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fis.json"
            f = FakeFetcher()
            self.assertEqual(fis_nk.uuenda(f, date(2026, 12, 28), path=path), 2)   # mullused tulemused ei loe uute hulka
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("Noor Sportlane", raw)
            self.assertNotIn("2008", raw)
            d = json.loads(raw)
            # teine kord: lõppenud etappi ega mullust ei küsita uuesti
            f2 = FakeFetcher()
            fis_nk.uuenda(f2, date(2026, 12, 29), path=path)
            self.assertFalse([u for u in f2.urls if "eventid=63016" in u or "seasoncode=2026" in u or "/general/results.html" in u])
        self.assertEqual(d["yldarvestus"]["M"]["read"][0]["nimi"], "Stefan Rettenegger")
        self.assertEqual(d["yldarvestus"]["M"]["read"][-1], {"koht": 7, "nimi": "Kristjan Ilves", "punkte": 483, "riik": "EST"})
        K = Kahevoistlus(d)
        u = K.for_game(voistlus("Kahevõistluse MK: meeste Gundersen (hüpped 11.45, sõit 15.00)", datetime(2027, 1, 16, 11, 45, tzinfo=TLN)),
                       date(2026, 12, 28))
        self.assertEqual(u["lugu"]["pealkiri"], "Mis on kaalul: meeste Gundersen")
        tekst = " ".join(u["lugu"]["loigud"])
        self.assertIn("Hooaja 2 MK-võistlusest on enim võitnud Stefan Rettenegger (Austria): 2 võitu", tekst)
        self.assertIn("1. Stefan Rettenegger (Austria) 830 punkti", tekst)
        self.assertIn("Kristjan Ilves on MK üldarvestuses 7. (483 punkti).", tekst)
        self.assertIn("Mullu võitis Otepää Gunderseni võistluse Einar Luraas Oftebro (Norra), teine oli Johannes Rydzek (Saksamaa), 0,5 s taga.", tekst)
        self.assertIn("Kristjan Ilves oli mullu Otepää etapil: ühisstart 8., Gundersen 8.", tekst)
        # kokkuvõte
        d["voistlused"]["3723"]["tulemus"] = d["voistlused"]["3711"]["tulemus"]
        p = Kahevoistlus(d).for_game(voistlus("Kahevõistluse MK: meeste Gundersen (x)", datetime(2027, 1, 16, 11, 45, tzinfo=TLN)))
        self.assertEqual(p["lugu"]["pealkiri"], "Meeste Gundersen: võitis Stefan Rettenegger (Austria)")
        self.assertIn("2. Jens Luraas Oftebro (Norra), 32,3 s taga", " ".join(p["lugu"]["loigud"]))

    def test_muu_voistlus_ei_seostu(self):
        K = Kahevoistlus({"voistlused": {}})
        self.assertIsNone(K.for_game(voistlus("Kahevõistluse MK: meeste Gundersen", datetime(2027, 1, 16, tzinfo=TLN))))
        self.assertIsNone(K.for_game(SimpleNamespace(sport="vorkpall", league="x", home="y", start=datetime(2027, 1, 1, tzinfo=TLN))))


if __name__ == "__main__":
    unittest.main()
