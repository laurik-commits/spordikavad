"""Peetud mängu automaatne kokkuvõte (analuus/kokkuvote.py) ja leht /eile/ (build.eile_leht)."""
import unittest
from datetime import date, datetime

from analuus import kokkuvote as kv
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

LIIGA = "Meistriliiga (mehed)"
KARIKAS = "Eesti karikas (mehed)"


def ev(day, home, away, result="", league=LIIGA, month=11, venue="Saal"):
    return new_event(source="t", sport="vorkpall", league=league, level=1, start=datetime(2026, month, day, 19, 0, tzinfo=TALLINN),
                     home=home, away=away, venue=venue, city="Tallinn", url="https://x.ee/", result=result)


class SeeriaTest(unittest.TestCase):
    """P võitis liigas 4 mängu, kaotas kaks päeva enne karikamängu ja nüüd liigamängu V-le."""

    def setUp(self):
        self.games = [ev(1, "P", "A", "3-0"), ev(3, "B", "P", "1-3"), ev(5, "P", "C", "3-1"), ev(7, "V", "P", "0-3"),
                      ev(10, "D", "P", "3-1", league=KARIKAS), ev(12, "V", "P", "3-2"), ev(20, "P", "A")]
        self.mang = self.games[5]
        stat = {self.mang.id: {"setid": [[20, 25], [18, 25], [25, 23], [25, 23], [15, 13]],
                               "kodu": {"runnaku_pct": 40, "blokipunkte": 8}, "kyl": {"runnaku_pct": 45, "blokipunkte": 9},
                               "pealtvaatajaid": "120"}}
        self.u = ul.Ulevaated(self.games, Teams().fit(self.games), date(2026, 11, 13), statistika=stat)
        self.r = self.u.recs[self.mang.id]

    def test_pealkiri_tagasitulek(self):
        self.assertEqual(kv.pealkiri(self.u, self.r), "V tuli 0:2 kaotusseisust tagasi ja võitis P vastu 3:2")

    def test_seeria_ulatus_ja_teine_sari(self):
        k = kv.koosta(self.u, self.r)
        esimene = k["loigud"][0]
        self.assertIn("Setid 20:25, 18:25, 25:23, 25:23, 15:13.", esimene)
        self.assertIn("P oli selles liigas sel hooajal võitnud kõik 4 mängu ja see on nende esimene kaotus selles liigas.", esimene)
        self.assertIn("P eelmine mäng teises sarjas lõppes kaotusega: 10. november, Eesti karikas (mehed), D vastu 1:3.", esimene)
        self.assertIn("Kõiki võistlusi arvestades on neil nüüd kaks kaotust järjest.", esimene)

    def test_parast(self):
        viimane = kv.koosta(self.u, self.r)["loigud"][-1]
        self.assertIn("Hooaja bilanss nüüd (kõik võistlused): V 1 võit ja 1 kaotus, P 4 võitu ja 2 kaotust.", viimane)
        self.assertIn("P järgmine mäng: 20. november kodus vastu A.", viimane)   # veel ees
        self.assertIn("Kohal oli 120 pealtvaatajat.", viimane)
        self.assertIn("Kokku võitis P rohkem palle (109 vs 103) ja ründas tõhusamalt (45% vs 40%).", kv.koosta(self.u, self.r)["loigud"][1])
        self.assertNotIn("Blokis", kv.koosta(self.u, self.r)["loigud"][1])

    def test_peetud_jargmist_ei_nayta(self):
        u = ul.Ulevaated(self.games[:-1] + [ev(20, "P", "A", "3-0")], Teams().fit(self.games), date(2026, 11, 21))
        self.assertNotIn("järgmine mäng", " ".join(kv.koosta(u, u.recs[self.mang.id])["loigud"]))

    def test_ametlik_tabel_ainult_parast_mangu(self):
        read = [{"nimi": "P", "punkte": 14, "mange": 5}, {"nimi": "V", "punkte": 14, "mange": 2}, {"nimi": "A", "punkte": 9, "mange": 2}]
        for kontrollitud, oodatud in (("2026-11-13", True), ("2026-11-12", False)):
            u = ul.Ulevaated(self.games, Teams().fit(self.games), date(2026, 11, 13),
                             tabelid={LIIGA: {"kontrollitud": kontrollitud, "read": read}})
            tekst = " ".join(kv.koosta(u, u.recs[self.mang.id])["loigud"])
            self.assertEqual("Ametlikus tabelis on V 14 punktiga jagatud esimene ja P 14 punktiga jagatud esimene." in tekst, oodatud)

    def test_ainult_vorkpall_tase_1_2(self):
        g = [new_event(source="t", sport="korvpall", league="L", level=1, start=datetime(2026, 11, 1, 19, tzinfo=TALLINN), home="A",
                       away="B", venue="S", city="Tallinn", url="https://x.ee/", result="80-70")]
        u = ul.Ulevaated(g, Teams().fit(g), date(2026, 11, 2))
        r = next(iter(u.recs.values()))
        self.assertIsNone(kv.koosta(u, r))
        self.assertEqual(kv.pealkiri(u, r), "A alistas B 80:70")


class ValisTest(unittest.TestCase):
    def test_valismaa_mang_loeb_ja_valismaa_meeskonna_bilanssi_pole(self):
        games = [ev(1, "P", "R", "3-0"), ev(9, "P", "R", "0-3")]
        valis = [new_event(source="t", sport="vorkpall", league=LIIGA, level=1, start=datetime(2026, 11, 5, 18, tzinfo=TALLINN), home="R",
                           away="P", venue="Riia hall", city="Riia", url="https://x.ee/", result="3-1")]
        u = ul.Ulevaated(games, Teams().fit(games + valis), date(2026, 11, 10), valis=valis)
        tekst = " ".join(kv.koosta(u, u.recs[games[1].id])["loigud"])
        self.assertIn("Hooaja bilanss nüüd (kõik võistlused): P 1 võit ja 2 kaotust.", tekst)   # R-il kodumänge meie andmetes pole


class FaktilehtBilanssTest(unittest.TestCase):
    def test_faktilehe_bilanss_arvestab_valismaa_mange(self):
        from analuus import faktileht as fl
        games = [ev(1, "P", "R", "3-0"), ev(9, "P", "R")]
        valis = [new_event(source="t", sport="vorkpall", league=LIIGA, level=1, start=datetime(2026, 11, 5, 18, tzinfo=TALLINN), home="R",
                           away="P", venue="Riia hall", city="Riia", url="https://x.ee/", result="3-1")]
        u = ul.Ulevaated(games, Teams().fit(games + valis), date(2026, 11, 8), valis=valis)
        b = fl._bilanss(u, "P", u.recs[games[1].id])
        self.assertEqual((b["mange"], b["voite"], b["kaotusi"], b["vorm_viimased"]), (2, 1, 1, "VK"))


class EileTest(unittest.TestCase):
    def test_viimane_tulemustega_paev(self):
        import build
        games = [ev(1, "A", "B", "3-0"), ev(3, "B", "A", "3-2"), ev(3, "C", "D", "", venue="Teine"), ev(6, "A", "C")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 6))
        e = build.eile_leht(u, {g.id: g for g in games}, date(2026, 11, 6))
        self.assertFalse(e["eile"])
        self.assertEqual(e["pealkiri"], f"Viimased tulemused ({build.et_date(date(2026, 11, 3))})")
        self.assertEqual(e["n"], 1)
        self.assertEqual(e["alad"][0]["mangud"][0]["tekst"], "B alistas A 3:2")
        self.assertTrue(e["alad"][0]["mangud"][0]["href"].startswith("../m/"))
        tyhi = build.eile_leht(None, {}, date(2026, 11, 6))
        self.assertEqual((tyhi["n"], tyhi["alad"]), (0, []))


class KolmnurkTest(unittest.TestCase):
    def test_serv_ja_vastuvott(self):
        from analuus import kokkuvote as kv
        # 1. k serveerib, äss (k); 2. k serveerib, v võtab vastu ja võidab rünnakuga; 3. v serveerib, viga (k võidab);
        # 4. k serveerib, k võidab blokiga (v vastuvõtul kaotus); aeg-maha vahele
        k = kv.kolmnurk(["kkS# vvA# kvS= Tk kkB#"])
        self.assertEqual(k["serv"], {"k": 2, "v": 0})
        self.assertEqual(k["asse"], {"k": 1, "v": 0})
        self.assertEqual(k["vigu"], {"k": 0, "v": 1})
        self.assertEqual(k["vv"], {"k": [0, 0], "v": [1, 2]})
        # peidetud pall: järgmise palli serveerija teadmata, see pall jääb vastuvõtu arvust välja
        k = kv.kolmnurk(["k? vvA# kkA#"])
        self.assertEqual(k["vv"], {"k": [1, 1], "v": [0, 0]})


if __name__ == "__main__":
    unittest.main()


class SaalijalgpallTest(unittest.TestCase):
    """Saalijalgpall: lühike kokkuvõte lõppskoorist (käiku pole)."""

    def ev(self, day, home, away, result=""):
        return new_event(source="t", sport="saalijalgpall", league="Saalijalgpalli meistriliiga", level=1,
                         start=datetime(2026, 12, day, 17, 0, tzinfo=TALLINN), home=home, away=away, venue="Saal", city="Tallinn",
                         url="https://x.ee/", result=result)

    def test_omavaheline_ja_suurim_voit(self):
        games = [self.ev(1, "N", "S", "7-6"), self.ev(3, "A", "N", "2-3"), self.ev(5, "N", "B", "4-2"), self.ev(8, "N", "S", "14-0"),
                 self.ev(20, "N", "A")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 12, 10))
        k = kv.koosta(u, u.recs[games[3].id])
        self.assertEqual(k["pealkiri"], "N alistas S 14:0")
        esimene = k["loigud"][0]
        self.assertIn("N sai hooaja suurima võidu (kõik võistlused).", esimene)
        self.assertIn("Hooaja teine omavaheline mäng; eelmine (1. detsember) N võitis 7:6.", esimene)
        self.assertIn("N järgmine mäng: 20. detsember kodus vastu A.", k["loigud"][-1])

    def test_viik(self):
        games = [self.ev(1, "A", "B", "3-3")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 12, 10))
        k = kv.koosta(u, u.recs[games[0].id])
        self.assertEqual(k["pealkiri"], "A ja B mängisid viiki 3:3")
        self.assertIn("A 0 võitu, 1 viik ja 0 kaotust", k["loigud"][-1])
