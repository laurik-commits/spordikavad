"""Võrkpalli side-out ja murde mudel: faaside hinnang, Markovi sett ja mäng, log5, kahandus, tagasivaatav test, mängu lehe profiil."""
import random
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import vorkpall_statistika as vs
from analuus import sideout as so
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

FIX = Path(__file__).parent / "fixtures" / "vorkpall_matchstats.html"


class FaasidTest(unittest.TestCase):
    def test_tapne_seos_ja_mõistlikud_vahemikud(self):
        st = vs.parse(FIX.read_text(encoding="utf-8"))
        h, g = so.faasid(st)
        hp, gp = sum(a for a, _ in st["setid"]), sum(b for _, b in st["setid"])
        self.assertAlmostEqual(h.murded + h.sideoutid, hp)      # kõik võidetud pallid
        self.assertAlmostEqual(g.murded + g.sideoutid, gp)
        self.assertEqual(h.servid, st["kodu"]["servi"])
        self.assertTrue(0.2 < h.murded / h.servid < 0.6 and 0.5 < h.sideoutid / h.vastase_servid < 0.95)

    def test_puudulik_on_none(self):
        st = vs.parse(FIX.read_text(encoding="utf-8"))
        st["kodu"]["servi"] += 5          # servid ei klapi pallidega
        self.assertIsNone(so.faasid(st))
        self.assertIsNone(so.faasid({"kodu": {}, "kyl": {}, "setid": []}))


class MarkovTest(unittest.TestCase):
    def test_vordsed_meeskonnad(self):
        r = so.mang(0.38, 0.38)
        self.assertAlmostEqual(r["kodu"], 0.5)
        self.assertAlmostEqual(sum(r["skoorid"].values()), 1.0)
        self.assertLess(so.sett(0.38, 0.38, 25, True), 0.5)    # esimene serv on võrkpallis väike puudus

    def test_simulatsiooniga(self):
        random.seed(3)

        def sim(pa, pb, siht):
            a = b = 0
            srv = True
            while True:
                if random.random() < (pa if srv else 1 - pb):
                    a, srv = a + 1, True
                else:
                    b, srv = b + 1, False
                if a >= siht and a - b >= 2:
                    return 1
                if b >= siht and b - a >= 2:
                    return 0
        n = 40000
        self.assertAlmostEqual(sum(sim(0.42, 0.36, 15) for _ in range(n)) / n, so.sett(0.42, 0.36, 15, True), delta=0.01)

    def test_log5(self):
        self.assertAlmostEqual(so.log5(0.4, 0.35, 0.35), 0.4)   # keskmise vastase vastu jääb oma määr
        self.assertGreater(so.log5(0.4, 0.45, 0.35), 0.4)


def ev(i, day, home, away, league="Balti liiga (mehed)"):
    return new_event(source="t", sport="vorkpall", league=league, level=1, start=datetime(2026, 11, 1, 19, 0, tzinfo=TALLINN) + timedelta(days=day),
                     home=home, away=away, venue="Saal", city="Tallinn", url=f"https://x.dataproject.com/MatchStatistics.aspx?mID={i}", result="3-0")


class MudelTest(unittest.TestCase):
    def setUp(self):
        st = vs.parse(FIX.read_text(encoding="utf-8"))
        self.games = [ev(i, i, *pair) for i, pair in enumerate([("A", "B"), ("A", "C"), ("B", "C"), ("A", "B"), ("C", "A"), ("B", "A"), ("A", "C")])]
        self.st = {g.id: st for g in self.games}
        self.mangud = so.mangud_andmetest(self.games, self.st, Teams().fit(self.games))

    def test_kahandus_ja_tugevam_voidab(self):
        m = so.Mudel.ehita(self.mangud)
        so_a, _ = m.protsendid("Balti liiga (mehed)", "A")
        p = m.profiil("Balti liiga (mehed)", "A")
        toores = p.sideoutid / p.vastase_servid
        k = m.keskmine("mehed")
        self.assertTrue(min(toores, k) <= so_a <= max(toores, k))
        self.assertEqual(so.sugu("Meistriliiga (naised)"), "naised")

    def test_tagasivaatav(self):
        r = so.tagasivaatav(self.mangud)
        self.assertGreater(r["n"], 0)
        self.assertIn("brier", r)

    def test_mangu_lehe_profiil(self):
        target = ev(99, 30, "A", "B")
        games = self.games + [target]
        target_result = ""
        games[-1] = new_event(source="t", sport="vorkpall", league="Balti liiga (mehed)", level=1, start=target.start, home="A", away="B",
                              venue="Saal", city="Tallinn", url="https://x/", result=target_result)
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 20), statistika=self.st)
        r = next(r for r in u.recs.values() if not r.t)
        txt = " ".join(u._statistika_osa(r)["items"])
        self.assertIn("A hooaeg (", txt)
        self.assertIn("side-out", txt)
        self.assertIn("A tüüp: ", txt)   # meeskonna tüüp ainult eelseisval mängul
        peetud = next(r for r in u.recs.values() if r.t)
        osa = u._statistika_osa(peetud)
        self.assertNotIn("tüüp:", " ".join(osa["items"]) if osa else "")

    def test_tyyp(self):
        self.assertEqual(so.tyyp(0.70, 0.34, 0.66), "tugev side-outis, keskmine murdes")
        self.assertEqual(so.tyyp(0.66, 0.40, 0.66), "keskmine side-outis, tugev murdes")
        self.assertEqual(so.tyyp(0.70, 0.40, 0.66), "tugev nii side-outis kui murdes")
        self.assertEqual(so.tyyp(0.60, 0.30, 0.66), "jääb keskmisele alla nii side-outis kui murdes")
        self.assertEqual(so.tyyp(0.66, 0.34, 0.66), "keskmine nii side-outis kui murdes")
        self.assertEqual(so.tyyp(0.6795, 0.3595, 0.66), "tugev nii side-outis kui murdes")   # +2 pp ümardatult, nagu lehel

    def test_tyypide_duell(self):
        from types import SimpleNamespace
        from analuus import vorkpall_lugu as vl
        r = SimpleNamespace(kodu="Võru", kyl="Pärnu")
        kohad = {"Võru": (0.66, 0.40, 4, 1, 8), "Pärnu": (0.70, 0.38, 1, 3, 8)}
        d = vl._tyypide_duell(r, kohad)
        self.assertEqual(d[1], "duell")
        self.assertTrue(d[2].startswith("Liiga parim side-out (Pärnu, 70%"))
        self.assertIn("liiga parima murdega (Võru, 40%", d[2])
        self.assertIsNone(vl._tyypide_duell(r, {"Võru": (0.66, 0.40, 4, 3, 8), "Pärnu": (0.70, 0.38, 1, 3, 8)}))


class LeheEnnustusTest(unittest.TestCase):
    """Võrkpalli ennustus tuleb side-out mudelist, kui mõlemal meeskonnal on ≥ MIN_MANGE statistikaga mängu; muidu Elo."""

    def _u(self, kaasa_stat: bool):
        st = vs.parse(FIX.read_text(encoding="utf-8"))
        games = [ev(i, i, *pair) for i, pair in enumerate([("A", "B"), ("A", "C"), ("B", "C"), ("A", "B"), ("C", "A"), ("B", "A")])]
        target = new_event(source="t", sport="vorkpall", league="Balti liiga (mehed)", level=1, start=games[-1].start + timedelta(days=5),
                           home="A", away="B", venue="Saal", city="Tallinn", url="https://x/", result="")
        games.append(target)
        stat = {g.id: st for g in games[:-1]} if kaasa_stat else {}
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 20), statistika=stat)
        return u, next(r for r in u.recs.values() if not r.t)

    def test_sideout_ennustus(self):
        u, r = self._u(True)
        self.assertEqual(r.mudel, "sideout")
        self.assertTrue(r.ennustus_ok)
        self.assertAlmostEqual(r.pr[0] + r.pr[2], 1.0)
        self.assertAlmostEqual(sum(r.sideout["skoorid"].values()), 1.0, places=6)
        osa = u._ennustus_osa(r)
        txt = " ".join(osa["items"] + osa["meetod"])
        self.assertIn("side-out", " ".join(osa["meetod"]))   # arvutuse alus on „Arvutusmeetodid“ all
        self.assertIn("Kõige tõenäolisemad lõpptulemused", txt)
        self.assertIn("ei ole kihlveo nõuanne", txt)

    def test_lugu_ja_kysimus(self):
        u, r = self._u(True)
        k = u._kokku_enne(r)
        self.assertIn("kysimus", k)
        self.assertTrue(k["kokkuvote"])
        for t in (k["kysimus"] or "", k["kokkuvote"]):
            self.assertNotRegex(t, r"panus|koefitsient|kihlvedu")

    def test_ilma_statistikata_elo(self):
        _, r = self._u(False)
        self.assertEqual(r.mudel, "elo")
        self.assertIsNone(r.sideout)


class SoodTest(unittest.TestCase):
    """Sama klubinimi meeste ja naiste liigas on ülevaates kaks eraldi võistkonda; äärmuslik protsent ei ümardu 100%-ks."""

    def test_mehed_ja_naised_eraldi(self):
        games = [ev(1, 1, "Klubi", "B"), ev(2, 2, "Klubi", "C", league="Meistriliiga (naised)"), ev(3, 3, "D", "E")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 20))
        nimed = {t for _, t in u.meeskonnad()}
        self.assertIn("Klubi (mehed)", nimed)
        self.assertIn("Klubi (naised)", nimed)
        self.assertIn("D", nimed)
        self.assertEqual(u.canon("vorkpall", "Klubi", "Meistriliiga (naised)"), "Klubi (naised)")
        self.assertEqual(u.canon("vorkpall", "D", "Balti liiga (mehed)"), "D")

    def test_aarmused(self):
        self.assertEqual(ul._ph(0.999), "üle 99%")
        self.assertEqual(ul._ph(0.001), "alla 1%")
        self.assertEqual(ul._ph(0.5), "50%")


class PallidFaasidTest(unittest.TestCase):
    def test_tapsed_faasid(self):
        st = vs.parse(FIX.read_text(encoding="utf-8"))
        st["pallid"] = ["vkS= vvA# kkA# kvA= vvA# kkA#"]
        h, g = so.faasid(st)
        # 1. k serveerib (S=), v võitis: side-out v; 2. v serveerib, v võitis: murre v; 3. v serveerib, k võitis: side-out k;
        # 4. k serveerib, k võitis: murre k; 5. k serveerib, v võitis: side-out v; 6. v serveerib, k võitis: side-out k
        self.assertEqual((h.servid, h.murded, h.vastase_servid, h.sideoutid), (3, 1, 3, 2))
        self.assertEqual((g.servid, g.murded, g.vastase_servid, g.sideoutid), (3, 1, 3, 2))

    def test_lopp_ja_lugu(self):
        from analuus import vorkpall_lugu as vl
        st = {"pallid": [" ".join(["kkA#", "vvA#"] * 20 + ["kkA#"] * 5)]}
        w, t = vl._lopp(st, True)
        self.assertEqual((w, t), (5, 5))   # 20:20 → 25:20, kõik lõpupallid kodule
