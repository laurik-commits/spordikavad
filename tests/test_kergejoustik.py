"""Kergejõustiku tulemuste PDF-i tekst → kokkuvõte → võistluse lehe eelvaade (fixture'id: EKJL PDF-i lühendatud tekst, noorte nimed asendatud)."""

import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import kergejoustik as k
from analuus.kergejoustik import Kergejoustik
from scrapers.model import TALLINN, Event

FIX = Path(__file__).parent / "fixtures" / "kergejoustik"


def ev(home, start, eid="x1", end=None):
    return Event(id=eid, sport="kergejoustik", league="Täiskasvanute võistlused", level=1, start=start, time_tbc=True,
                 home=home, away="", venue="Lasnamäe Kergejõustikuhall", city="Tallinn", url="https://www.ekjl.ee/kalender/", source="kergejoustik_ekjl", end=end)


class Parandus(unittest.TestCase):
    def test_ligatuur(self):
        self.assertEqual(k.parandus("Ees$ talvised"), "Eesti talvised")
        self.assertEqual(k.parandus("SK For5s"), "SK Fortis")
        self.assertEqual(k.nimi("KrisVan KÕIVASTIK"), "Kristian Kõivastik")
        self.assertEqual(k.nimi("Hans-ChrisTan HAUSENBERG"), "Hans-Christian Hausenberg")
        self.assertEqual(k.parandus("Rakvere KJK ViKe"), "Rakvere KJK ViKe")


class Parse(unittest.TestCase):
    def test_mitmevoistlus_mv_nimed_ainult_taiskasvanul(self):
        p = k.parse((FIX / "mitmevoistlus_mv.txt").read_text(encoding="utf-8"))
        self.assertEqual(p["pealkiri"], "Eesti talvised mitmevõistluse MV")
        s = k.kokkuvote(p, date(2025, 2, 1), nimed=True)
        kokku = next(a for a in s["alad"] if a["ala"] == "7-võistlus")
        self.assertEqual(kokku["voitja"], {"tulemus": "5940", "klubi": "Tallinna KJK Kalev", "nimi": "Rasmus Roosleht"})
        sprint = next(a for a in s["alad"] if a["ala"] == "7-võistlus 60m")
        self.assertEqual(sprint["voitja"]["punktid"], 936)
        self.assertEqual(sprint["osalejaid"], 8)
        # sama PDF, aga võistlus ei ole täiskasvanute MV → nime ei salvestata
        self.assertNotIn("nimi", k.kokkuvote(p, date(2025, 2, 1), nimed=False)["alad"][0]["voitja"])
        # alla 18-aastane täiskasvanute arvestuses → nime ei salvestata ka MV-l
        noor = k.kokkuvote(p, date(2015, 2, 1), nimed=True)
        self.assertNotIn("nimi", noor["alad"][0]["voitja"])

    def test_karikavoistlused_punktiarvestus(self):
        s = k.kokkuvote(k.parse((FIX / "karikavoistlused.txt").read_text(encoding="utf-8")), date(2026, 1, 24), nimed=False)
        self.assertEqual(s["pealkiri"], "Eesti talvised karikavõistlused")
        self.assertEqual(s["osalejaid"], 4)          # kohaga read (väljaspool arvestust jooksnu ei lähe arvesse)
        self.assertEqual(s["punktid"][0]["nimi"], "Meeste punktiarvestus")
        self.assertEqual(s["punktid"][0]["read"][0], {"koht": 1, "klubi": "Tallinna KJK Kalev", "punktid": 148})
        self.assertEqual(s["punktid"][0]["read"][4]["klubi"], "Rakvere KJK ViKe")
        self.assertEqual([a["voitja"]["klubi"] for a in s["alad"]], ["SK Elite Sport", "SK Elite Sport"])
        self.assertTrue(all("nimi" not in a["voitja"] for a in s["alad"]))
        self.assertNotIn("synd", json.dumps(s))     # sünnikuupäeva ei salvestata


class Nimekiri(unittest.TestCase):
    def test_leia_kuupaeva_ja_nime_jargi(self):
        page = ('<a href="https://www.ekjl.ee/wp-content/uploads/2027/01/tul_EestiTalvKV_20270123.pdf">Eesti talvised karikavõistlused</a>'
                '<a href="https://www.ekjl.ee/wp-content/uploads/2027/01/tul_HarjuNoorte_20270123.pdf">Harjumaa noorte MV</a>')
        n = k.parse_nimekiri(page)
        self.assertEqual(n[0]["algus"], "2027-01-23")
        self.assertTrue(k.leia(ev("Eesti talvised karikavõistlused 2027", datetime(2027, 1, 23, tzinfo=TALLINN)), n).endswith("tul_EestiTalvKV_20270123.pdf"))
        self.assertIsNone(k.leia(ev("Eesti talvised karikavõistlused 2027", datetime(2027, 1, 24, tzinfo=TALLINN)), n))


class Fetcher:
    def __init__(self, failid):
        self.failid, self.paringud = failid, []

    def get_bytes(self, url):
        self.paringud.append(url)
        return self.failid[url]


class Uuenda(unittest.TestCase):
    def test_eelmine_kord_ja_leht(self):
        url = "https://www.ekjl.ee/wp-content/uploads/2025/02/tul_EestitalvinemitmevoistluseMV2025020102.pdf"
        conf = [{"nimi": "Eesti talvised mitmevõistluse meistrivõistlused 2027", "algus": date(2027, 1, 9), "eelmine": url, "nimed": True}]
        e = ev("Eesti talvised mitmevõistluse meistrivõistlused 2027", datetime(2027, 1, 9, tzinfo=TALLINN), end="2027-01-10")
        tekst = (FIX / "mitmevoistlus_mv.txt").read_text(encoding="utf-8")
        orig = k.pdf_tekst
        k.pdf_tekst = lambda b: b.decode()   # noqa: E731
        try:
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "kj.json"
                f = Fetcher({url: tekst.encode()})
                self.assertEqual(k.uuenda([e], f, date(2026, 12, 30), path=path, conf=conf), 1)
                self.assertEqual(k.uuenda([e], f, date(2026, 12, 31), path=path, conf=conf), 0)   # üks kord
                self.assertEqual(len(f.paringud), 1)
                data = k.load(path)
        finally:
            k.pdf_tekst = orig
        u = Kergejoustik(data).for_game(e, date(2026, 12, 30))
        self.assertEqual(u["lugu"]["pealkiri"], "Eelmine kord")
        self.assertIn("Eelmisel korral (1. veebruaril 2025)", u["lugu"]["loigud"][0])
        self.assertIn("meeste seitsmevõistluse Rasmus Roosleht (Tallinna KJK Kalev) 5940 punktiga", u["lugu"]["loigud"][1])
        self.assertIsNone(Kergejoustik(data).for_game(ev("Muu", datetime(2027, 1, 9, tzinfo=TALLINN), eid="x2"), date(2026, 12, 30)))


if __name__ == "__main__":
    unittest.main()
