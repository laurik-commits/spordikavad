"""Käsipalli mängu käik (kasipall_kaik.py) ja käsipalli kokkuvõte (analuus/kasipall_lugu.py, analuus/kokkuvote.py)."""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import kasipall_kaik as kk
from analuus import kasipall_lugu as kl
from analuus import kokkuvote as kv
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

FIXTURE = Path(__file__).parent / "fixtures" / "kasipall_kaik.html"
LIIGA = "Balti liiga (mehed)"


def ev(day, home, away, result="", url="https://baltichandball.eu/season/206/league/636/game/1"):
    return new_event(source="kasipall_bhl", sport="kasipall", league=LIIGA, level=1, start=datetime(2026, 12, day, 15, 0, tzinfo=TALLINN),
                     home=home, away=away, venue="Saal", city="Tallinn", url=url, result=result)


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.d = kk.parse(FIXTURE.read_text(encoding="utf-8"))

    def test_paise_seis_ja_sundmused(self):
        self.assertEqual(self.d["poolaeg"], [7, 16])
        self.assertEqual(self.d["lopp"], [26, 26])
        self.assertEqual(self.d["kaik"][0], [55, "k", "M", 0, 0])     # aeg „55“ = 0:55
        self.assertEqual(self.d["kaik"][1], [101, "v", "V", 0, 1])
        self.assertIn([217, "k", "2", 2, 1], self.d["kaik"])
        self.assertEqual(self.d["kaik"][-1], [3599, "k", "V", 26, 26])   # viimane plokk enne jalust (jaluse logod ei sega)

    def test_nimesid_ei_salvestata(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "k.json"
            kk.save({"x": {**kk.kontrolli(self.d, "26-26"), "kontrollitud": "2026-12-22"}}, p)
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("Mängija", text)
            self.assertNotIn("Mistra", text)
            self.assertEqual(json.loads(text)["mangud"]["x"]["kaik"][-1], "3599 k V 26:26")
            self.assertEqual(kk.lae(p)["x"]["kaik"][-1], [3599, "k", "V", 26, 26])

    def test_kontroll(self):
        self.assertIsNotNone(kk.kontrolli(self.d, "26-26"))
        self.assertIsNone(kk.kontrolli(self.d, "26-25"))
        self.assertIsNone(kk.kontrolli(None, "26-26"))

    def test_kaigu_url(self):
        self.assertEqual(kk.kaigu_url("https://baltichandball.eu/season/206/league/636/game/15225/overview"),
                         "https://baltichandball.eu/season/206/league/636/game/15225/play-by-play")
        self.assertIsNone(kk.kaigu_url("https://kasipall.ee/x"))

    def test_uuenda(self):
        class F:
            def __init__(self):
                self.urls = []

            def get(self, url):
                self.urls.append(url)
                return FIXTURE.read_text(encoding="utf-8")
        games = [ev(20, "Tallinna Mistra", "VHC Šviesa", "26-26"), ev(27, "Tallinna Mistra", "B")]
        f = F()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "k.json"
            self.assertEqual(kk.uuenda(games, f, path=p, today=date(2026, 12, 22)), 1)
            self.assertEqual(f.urls, ["https://baltichandball.eu/season/206/league/636/game/1/play-by-play"])
            self.assertEqual(kk.uuenda(games, f, path=p), 0)   # juba olemas


def kaik_seisudest(seisud, lisa=()):
    """[(sek, k, v)] väravate seisud → käik (meeskond seisu muutusest)."""
    out, eel = [], (0, 0)
    for sek, a, b in seisud:
        out.append([sek, "k" if a > eel[0] else "v", "V", a, b])
        eel = (a, b)
    return sorted(out + list(lisa), key=lambda x: x[0])


class LuguTest(unittest.TestCase):
    """K oli 1:7 taga (V 7 väravat järjest, alguses K vähemuses), tuli tagasi ja viskas viimasel minutil võiduvärava 9:8."""

    def setUp(self):
        seisud = [(60, 1, 0)] + [(100 + 60 * i, 1, i) for i in range(1, 8)] + [(1500 + 200 * i, 1 + i, 7) for i in range(1, 7)]
        seisud += [(3000, 7, 8), (3300, 8, 8), (3550, 9, 8)]
        self.kaik = kaik_seisudest(seisud, lisa=[[90, "k", "2", 1, 0], [500, "v", "M", 1, 6], [600, "k", "7M", 1, 7]])
        self.games = [ev(1, "K", "V", "20-10"), ev(5, "V", "K", "20-10"), ev(20, "K", "V", "9-8")]
        self.mang = self.games[-1]
        self.u = ul.Ulevaated(self.games, Teams().fit(self.games), date(2026, 12, 22),
                              kaik={self.mang.id: {"poolaeg": [3, 7], "kaik": self.kaik}})
        self.r = self.u.recs[self.mang.id]

    def test_varavad_ja_spurt(self):
        g = kl.varavad(self.kaik)
        self.assertEqual(len(g), 17)
        s = kl.pikim_spurt(g)
        self.assertEqual((s["pool"], s["n"], s["seisult"], s["seisuni"]), ("v", 7, (1, 0), (1, 7)))

    def test_pealkiri(self):
        self.assertEqual(kv.pealkiri(self.u, self.r), "K tuli 6-väravaliselt kaotusseisult tagasi ja alistas V 9:8")

    def test_koosta(self):
        k = kv.koosta(self.u, self.r)
        esimene, kaik, arvud = k["loigud"][:3]
        self.assertIn("Poolaeg 3:7, teine poolaeg 6:1.", esimene)
        self.assertIn("K oli 9. minutil 6 väravaga taga (1:7), aga võitis.", kaik)
        self.assertIn("V viskas 7 väravat järjest, seisult 1:0 seisuni 1:7 (3.–9. minut); spurdi alguses oli K kahe minuti karistuse tõttu vähemuses.",
                      kaik)
        self.assertIn("Võiduvärava viskas K ajal 59:10.", kaik)
        self.assertIn("Visketäpsus: K 90% (9/10), V 89% (8/9).", arvud)
        self.assertIn("7 m karistusvisked: K 0/1, V 0/0.", arvud)
        self.assertIn("Kahe minuti karistusi: K 1, V 0.", arvud)
        self.assertIn("Hooaja bilanss nüüd (kõik võistlused): K 2 võitu ja 1 kaotus, V 1 võit ja 2 kaotust.", k["loigud"][-1])

    def test_viik_ja_kaiguta(self):
        games = [ev(20, "A", "B", "5-5"), ev(21, "A", "C", "5-4")]
        kaik = kaik_seisudest([(100 * i, 0, i) for i in range(1, 6)] + [(600 + 100 * i, i, 5) for i in range(1, 6)])
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 12, 22), kaik={games[0].id: {"poolaeg": [0, 5], "kaik": kaik}})
        self.assertEqual(kv.pealkiri(u, u.recs[games[0].id]), "A tuli 5-väravaliselt kaotusseisult tagasi ja mängis B vastu viiki 5:5")
        k = kv.koosta(u, u.recs[games[0].id])
        self.assertIn("Hooaja bilanss nüüd (kõik võistlused): A 0 võitu, 1 viik ja 0 kaotust", k["loigud"][-1])
        self.assertIsNone(kv.koosta(u, u.recs[games[1].id]))   # käiguta mängul kokkuvõtet pole


if __name__ == "__main__":
    unittest.main()
