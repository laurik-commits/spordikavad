"""Võrkpalli rollid (punktid rollide kaupa) ja väljalangemismängu staadium mängu ülevaates ja faktilehel."""
import copy
import unittest
from datetime import date, timedelta

import vorkpall_statistika as vs
from analuus import faktileht as fl
from analuus import kommentaar as km
from analuus import rollid as ro
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import new_event
from tests.test_sideout import FIX, ev

# kodu (k) rünnakupunktid: 10 nurgaründajalt, 6 diagonaalilt, 4 tsentrilt; 2 blokki tsentrilt; külalise punktid rollita
TOKS = ["kkA#"] * 20 + ["kkB#"] * 2 + ["vvA#"] * 23
ROLL = "a" * 10 + "d" * 6 + "t" * 4 + "tt" + "-" * 23


def stat(rollid=True):
    st = vs.parse(FIX.read_text(encoding="utf-8"))
    st["setid"] = [[22, 23]]
    st["pallid"] = [" ".join(TOKS)]
    if rollid:
        st["rollid"] = [ROLL]
    return st


class RollidTest(unittest.TestCase):
    def test_loendid_ja_jaotus(self):
        l_ = ro.loendid(stat(), "k")
        self.assertEqual(l_["runnak"], {"a": 10, "d": 6, "t": 4})
        self.assertEqual(l_["blokk"], {"t": 2})
        self.assertIsNone(ro.jaotus(l_))   # alla MIN_PUNKTE
        j = ro.jaotus(ro.liida([l_, l_]))
        self.assertEqual(j, {"punkte": 40, "teada_pct": 100, "osad": {"a": 50, "d": 30, "t": 20}})
        self.assertEqual(ro.lause("A", j, "hooaeg, 2 mängu"),
                         "A rünnakupunktid rollide kaupa (hooaeg, 2 mängu, 40 punkti): nurgaründajad 50%, diagonaal 30%, tsentrid 20%.")
        self.assertIsNone(ro.jaotus(ro.liida([ro.loendid(stat(), "v")] * 3)))   # roll teadmata

    def test_rollideta_mang(self):
        self.assertIsNone(ro.loendid(stat(rollid=False), "k"))

    def test_ulevaade_ja_faktileht(self):
        games = [ev(i, i, *pair) for i, pair in enumerate([("A", "B"), ("C", "A"), ("A", "C")])]
        target = new_event(source="t", sport="vorkpall", league="Balti liiga (mehed)", level=1, start=games[-1].start + timedelta(days=5),
                           home="A", away="B", venue="Saal", city="Tallinn", url="https://x/", result="")
        st = {g.id: copy.deepcopy(stat()) for g in games}
        # C-A mängus on A külaline: rollid külalise poolele
        st[games[1].id]["pallid"] = [" ".join({"k": "v", "v": "k"}[t[0]] + {"k": "v", "v": "k"}[t[1]] + t[2:] for t in TOKS)]
        u = ul.Ulevaated(games + [target], Teams().fit(games + [target]), date(2026, 11, 7), statistika=st)
        r = next(r for r in u.recs.values() if not r.t)
        osa = u._statistika_osa(r)
        self.assertTrue(any(i.startswith("A rünnakupunktid rollide kaupa (hooaeg, 3 mängu, 60 punkti)") for i in osa["items"]))
        self.assertTrue(any(m.startswith("Rollid:") for m in osa["meetod"]))
        sheet = fl.faktileht(u, target.id)
        self.assertEqual(sheet["meeskonnad"]["A"]["rollid_hooaeg"]["osad"], {"a": 50, "d": 30, "t": 20})
        self.assertNotIn("rollid_hooaeg", sheet["meeskonnad"]["B"])

    def test_kommentaar_rolli_sonad_ainult_rollidega(self):
        tekst = "A rünnak toetub nurgaründajatele, diagonaal lisab punkte. " * 3
        self.assertTrue(any("diagonaal" in v for v in km.kontrolli_tekst(tekst, {"mang": {"kodu": "A"}})))
        sheet = {"mang": {"kodu": "A"}, "meeskonnad": {"A": {"rollid_hooaeg": {"osad": {"a": 50}}}}}
        self.assertFalse(any("diagonaal" in v or "nurgaründaja" in v for v in km.kontrolli_tekst(tekst, sheet)))
        self.assertTrue(any("mängija" in v for v in km.kontrolli_tekst("Parim mängija oli A. " * 3, sheet)))   # nimed ja mängijad jäävad keelatuks


class StaadiumTest(unittest.TestCase):
    def test_staadiumi_nimi(self):
        self.assertEqual(ul.staadiumi_nimi("Eesti karikas (mehed)", "Finaal"), "Eesti meeste karika finaal")
        self.assertEqual(ul.staadiumi_nimi("Balti liiga (naised)", "Poolfinaal"), "Balti naiste liiga poolfinaal")
        self.assertEqual(ul.staadiumi_nimi("Eesti karikas (mehed)", ""), "")

    def test_finaal_ulevaates_ja_faktilehel(self):
        def kev(i, day, home, away, result, note):
            return new_event(source="vorkpall_dataproject", sport="vorkpall", league="Eesti karikas (mehed)", level=1,
                             start=ev(0, day, "X", "Y").start, home=home, away=away, venue="Saal", city="Tallinn",
                             url=f"https://x/MatchStatistics.aspx?mID={i}", result=result, note=note)
        games = [kev(1, 1, "A", "C", "3-1", "Veerandfinaal"), kev(2, 2, "D", "B", "0-3", "Veerandfinaal"),
                 kev(3, 5, "E", "A", "0-3", "Poolfinaal"), kev(4, 8, "A", "E", "3-0", "Poolfinaal"), kev(5, 20, "A", "B", "", "Finaal")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 7))
        r = u.recs[games[-1].id]
        kk = u._kokku_enne(r)
        self.assertTrue(kk["kokkuvote"].startswith("See on Eesti meeste karika finaal."))
        self.assertIn("A tee finaali: veerandfinaal C 3:1; poolfinaal E 3:0 ja 3:0", kk["faktid"])
        self.assertIn("B tee finaali: veerandfinaal D 3:0", kk["faktid"])
        sheet = fl.faktileht(u, r.id)
        self.assertEqual(sheet["mang"]["staadium"], "Eesti meeste karika finaal")
        self.assertEqual([x["tulemus"] for x in sheet["meeskonnad"]["A"]["tee_siia"]], ["3:1", "3:0", "3:0"])
        # teiste allikate märkus ei ole staadium
        muu = new_event(source="kasitsi", sport="vorkpall", league="Eesti karikas (mehed)", level=1, start=games[-1].start + timedelta(days=1),
                        home="C", away="D", venue="Saal", city="Tallinn", url="https://x/", note="Tasuta sissepääs")
        u2 = ul.Ulevaated(games + [muu], Teams().fit(games + [muu]), date(2026, 11, 7))
        self.assertEqual(u2.recs[muu.id].staadium, "")


if __name__ == "__main__":
    unittest.main()
