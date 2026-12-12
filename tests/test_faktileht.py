"""Võrkpalli faktileht (agendi kommentaari alus) ja kommentaari automaatne kontroll."""
import copy
import unittest
from datetime import date, timedelta

import vorkpall_statistika as vs
from analuus import faktileht as fl
from analuus import kommentaar as km
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import new_event
from tests.test_sideout import FIX, ev

# üks sett: kodu juhib 3:0 (seeria), külaline võtab aja maha, külaline võidab järgmise palli, kodu võidab 25:23
SETT = " ".join(["kkS#", "kkA#", "kkA#", "Tv", "vvA#", "vvA#"] + ["kkA#", "vvA#"] * 21 + ["kkA#"])


def _u(pallid=True):
    st = vs.parse(FIX.read_text(encoding="utf-8"))
    st["setid"] = [[25, 23]]
    if pallid:
        st["pallid"] = [SETT]
    games = [ev(i, i, *pair) for i, pair in enumerate([("A", "B"), ("A", "C"), ("B", "C"), ("A", "B"), ("C", "A"), ("B", "A")])]
    target = new_event(source="t", sport="vorkpall", league="Balti liiga (mehed)", level=1, start=games[-1].start + timedelta(days=5),
                       home="A", away="B", venue="Saal", city="Tallinn", url="https://x/", result="")
    stat = {g.id: copy.deepcopy(st) for g in games}
    games.append(target)
    u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 7), statistika=stat)
    return u, games


class FaktilehtTest(unittest.TestCase):
    def test_kaigu_naitajad(self):
        u, games = _u()
        m = fl.kaigu_naitajad(u.stat[games[0].id], "v")
        self.assertEqual(m["aeg_maha"], 1)
        self.assertEqual(m["aeg_maha_jargmine_voidetud"], 1)
        self.assertEqual(m["aeg_maha_seerias"], 1)          # aeg-maha kodu 3 punkti seerias
        k = fl.kaigu_naitajad(u.stat[games[0].id], "k")
        self.assertEqual(k["pikim_oma"], 3)
        self.assertGreaterEqual(k["seeriad_oma"], 1)

    def test_enne_ja_parast(self):
        u, games = _u()
        enne = fl.faktileht(u, games[-1].id)
        self.assertEqual(enne["tyyp"], "enne")
        self.assertIn("mudel", enne)
        self.assertEqual(set(enne["meeskonnad"]), {"A", "B"})
        self.assertIn("statistika_hooaeg", enne["meeskonnad"]["A"])
        parast = fl.faktileht(u, games[-2].id)
        self.assertEqual(parast["tyyp"], "parast")
        sd = parast["mang_tulemus"]["setid_detail"][0]
        self.assertEqual(sd["skoor"], "25:23")
        self.assertEqual(sd["aeg_mahad"][0]["seis"], "3:0")
        self.assertEqual(sd["pikim_seeria"]["seisult"], "0:0")
        self.assertEqual(fl.rasi(parast), fl.rasi(copy.deepcopy(parast)))

    def test_kate(self):
        u, games = _u()
        noored = new_event(source="t", sport="vorkpall", league="U-18 neiud", level=4, start=games[-1].start, home="X", away="Y",
                           venue="Saal", city="Tallinn", url="https://x/", result="")
        u2 = ul.Ulevaated(games + [noored], Teams().fit(games + [noored]), date(2026, 11, 7), statistika=u.stat)
        self.assertIsNone(fl.faktileht(u2, noored.id))


class KontrollTest(unittest.TestCase):
    def setUp(self):
        self.u, self.games = _u()
        self.sheet = fl.faktileht(self.u, self.games[-2].id)

    def _k(self, fann, treener=None):
        return {"id": self.sheet["id"], "tyyp": "parast", "rasi": fl.rasi(self.sheet), "fann": fann,
                "treener": treener or ("Seti alguses võitis A kolm palli järjest ja B võttis seisul 3:0 aja maha. Pärast aeg-maha "
                                       "võitis B järgmise palli, aga A võitis seti 25:23. " * 2)}

    def test_korras(self):
        fann = "A võitis B vastu 3:0. Sett lõppes 25:23 ja A juhtis algusest peale, sest kolm esimest palli tulid kodumeeskonnale. " * 2
        self.assertEqual(km.kontrolli(self._k(fann), self.sheet), [])

    def test_vale_arv_ja_nimi(self):
        fann = "A võitis B vastu 3:0, kuigi A tegi ainult 97 servi viga ja Kaspar Kalamees oli väljakul parim mängija. " * 2
        vead = " ".join(km.kontrolli(self._k(fann), self.sheet))
        self.assertIn("arv 97", vead)
        self.assertIn("Kaspar", vead)
        self.assertIn("mängija", vead)

    def test_vale_seis_ja_keelatud(self):
        fann = "A võitis B vastu 3:0 ja ühes setis oli seis 24:26. Panustajatele oli see kindel võit, koefitsient oli madal. " * 2
        vead = " ".join(km.kontrolli(self._k(fann), self.sheet))
        self.assertIn("24:26", vead)
        self.assertIn("panus", vead)
        self.assertIn("koefitsient", vead)

    def test_vananenud_ja_pikkus(self):
        k = self._k("Liiga lühike.")
        k["rasi"] = "0" * 16
        vead = km.kontrolli(k, self.sheet)
        self.assertTrue(any(v.startswith("vananenud") for v in vead))
        self.assertTrue(any("pikkus" in v for v in vead))

    def test_hetktommis_ja_vananemine(self):
        fann = "A võitis B vastu 3:0. Sett lõppes 25:23 ja A juhtis algusest peale, sest kolm esimest palli tulid kodumeeskonnale. " * 2
        k = km.koosta(self.sheet, fann, self._k(fann)["treener"], "test", "2026-11-07")
        muut = copy.deepcopy(self.sheet)
        muut["liiga_keskmine"] = {"side_out_pct": 1}          # liiga keskmine muutus: kommentaar kehtib
        self.assertEqual(km.kontrolli(k, muut), [])
        muut["meeskonnad"]["A"]["hooaeg"]["mange"] += 1       # meeskond mängis vahepeal: vananenud
        self.assertTrue(any(v.startswith("vananenud") for v in km.kontrolli(k, muut)))
        k2 = copy.deepcopy(k)
        k2["faktileht"]["mang"]["kodu"] = "Z"                  # käsitsi muudetud hetktõmmis
        self.assertTrue(km.kontrolli(k2, self.sheet))

    def test_koma_ja_kuupaev(self):
        sheet = {"id": "x", "tyyp": "enne", "a": 1.8, "mang": {"kuupaev": "13.12.2026", "kodu": "Pärnu VK"}}
        self.assertEqual(km.kontrolli_tekst("Pärnu VK teeb mängus 1,8 ässa. Mäng on 13.12.2026.", sheet), [])
        self.assertTrue(km.kontrolli_tekst("Pärnu VK teeb mängus 1,9 ässa.", sheet))


if __name__ == "__main__":
    unittest.main()
