"""Mängu ülevaate skoorid, kodu/võõrsil ja puhkus (korvpall ja teised tulemusega alad)."""
import unittest
from datetime import date, datetime


from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event


def ev(i, day, home, away, result="", sport="korvpall", hour=19):
    return new_event(source="t", sport=sport, league="Liiga", level=1, start=datetime(2026, 11, day, hour, 0, tzinfo=TALLINN),
                     home=home, away=away, venue="Saal", city="Tallinn", url="https://x.ee/", result=result)


class SkooridTest(unittest.TestCase):
    def setUp(self):
        games = [ev(0, 1, "A", "B", "90-80"), ev(1, 5, "C", "A", "70-85"), ev(2, 9, "A", "D", "60-70"),
                 ev(3, 13, "B", "A", "75-80"), ev(4, 17, "A", "C", "100-70"), ev(5, 20, "A", "B", "")]
        self.u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 19))
        self.r = next(r for r in self.u.recs.values() if not r.t)

    def test_punktid(self):
        p = self.u._punktid("A", self.r)
        self.assertEqual(p["n"], 5)
        self.assertAlmostEqual(p["visatud"], (90 + 85 + 60 + 80 + 100) / 5)
        self.assertAlmostEqual(p["lastud"], (80 + 70 + 70 + 75 + 70) / 5)
        self.assertEqual(p["suurim_voit"], 30)
        self.assertEqual(p["suurim_kaotus"], 10)

    def test_osa_ja_faktid(self):
        osa = self.u._punktid_osa(self.r)
        txt = " ".join(osa["items"])
        self.assertIn("keskmiselt 83,0 punkti visatud ja 73,0 lastud", txt)
        self.assertIn("suurim kaotus 10 punktiga", txt)
        self.assertIn("A kodus: 3 mängu, 2 võitu", txt)
        self.assertTrue(any(t.startswith("A viskab hooajal") for _, _, t in self.u._nurgad(self.r)))

    def test_vahe_mange_ei_nayta(self):
        self.assertIsNone(self.u._punktid("B", self.r))   # B: 2 mängu < PUNKTE_MIN

    def test_puhkus(self):
        days, x = self.u._puhkus("A", self.r)
        self.assertEqual(days, 3)
        osa = self.u._puhkus_osa(self.r)
        self.assertIn("A: eelmine mäng meie andmetes 3 päeva tagasi", " ".join(osa["items"]))

    def test_vorkpallil_punkte_ei_ole(self):
        games = [ev(i, d, "A", "B", "3-1", sport="vorkpall") for i, d in enumerate((1, 3, 5, 7))] + [ev(9, 20, "A", "B", "", sport="vorkpall")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 19))
        r = next(r for r in u.recs.values() if not r.t)
        self.assertIsNone(u._punktid("A", r))   # keskmisi skoore võrkpallil ei ole (setid)
        self.assertNotIn("keskmiselt", " ".join(u._punktid_osa(r)["items"]))   # kodu/võõrsil bilanss on

    def test_meetod_eraldi(self):
        osa = self.u._punktid_osa(self.r)
        self.assertTrue(osa["meetod"][0].startswith("Hooaja andmed on ainult"))
        self.assertFalse(any(t.startswith("Hooaja andmed") for t in osa["items"]))
        self.assertIn("ainult meie andmestikus", self.u._puhkus_osa(self.r)["meetod"][0])


class ValismaaTest(unittest.TestCase):
    """Välismaal peetav mäng (kalendris pole) on „järgmine mäng“, kui see on enne järgmist Eesti mängu."""

    def test_jargmine_valismaal(self):
        games = [ev(0, 1, "A", "B", "90-80"), ev(1, 20, "B", "A", "")]
        valis = [new_event(source="t", sport="korvpall", league="Liiga", level=1, start=datetime(2026, 11, 10, 18, 0, tzinfo=TALLINN),
                           home="R", away="A", venue="Arena", city="Riia", url="https://x.ee/", result="")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 2), valis=valis)
        r = next(r for r in u.recs.values() if r.t)
        self.assertEqual(u._jargmine_lyhike("A", r), "A järgmine mäng: 10. november võõrsil (Riia) vastu R")
        self.assertEqual(u._jargmine_lyhike("B", r), "B järgmine mäng: 20. november kodus vastu A")
        osa = u._jargmised(r)
        self.assertEqual(osa["ids"][0], None)   # välismaa mängul pole mängu lehte
        self.assertIsNotNone(osa["ids"][1])
        u2 = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 2))
        self.assertIn("20. november võõrsil vastu B", u2._jargmine_lyhike("A", r))


if __name__ == "__main__":
    unittest.main()
