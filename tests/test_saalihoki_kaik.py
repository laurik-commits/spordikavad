"""Saalihoki protokolli käik (saalihoki_kaik.py) ja kokkuvõte (analuus/saalihoki_lugu.py)."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import saalihoki_kaik as sk
from analuus import kokkuvote as kv
from analuus import saalihoki_lugu as sl
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

FIXTURE = Path(__file__).parent / "fixtures" / "saalihoki_kaik.html"
LIIGA = "Eesti-Läti liiga (naised)"


def ev(day, home, away, result="", level=1, league=LIIGA, url="https://www.saalihoki.ee/Protokoll.aspx?id=x"):
    return new_event(source="saalihoki_meistriliiga", sport="saalihoki", league=league, level=level,
                     start=datetime(2026, 12, day, 14, 0, tzinfo=TALLINN), home=home, away=away, venue="Saal", city="Tallinn",
                     url=url, result=result)


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.d = sk.parse(FIXTURE.read_text(encoding="utf-8"))

    def test_protokoll(self):
        self.assertEqual(self.d["lopp"], [6, 7])
        self.assertEqual(self.d["lisa"], "LA")
        self.assertEqual(self.d["kaik"][0], [33, "v", "V", 0, 1])
        self.assertIn([2487, "v", "2", 3, 5], self.d["kaik"])    # 2+10 min: meeskond 2 min vähemuses
        self.assertIn([2860, "k", "O", 6, 5], self.d["kaik"])    # omavärav: punkti saaja seisust
        self.assertEqual(self.d["kaik"][-1], [3686, "v", "O", 6, 7])

    def test_kontroll_ja_salvestus(self):
        self.assertIsNone(sk.kontrolli(self.d, "6-6"))
        ok = sk.kontrolli(self.d, "6-7")
        self.assertEqual(ok["lisa"], "LA")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.json"
            sk.save({"x": {**ok, "kontrollitud": "2026-12-22"}}, p)
            self.assertNotIn("Mängija", p.read_text(encoding="utf-8"))
            self.assertEqual(sk.lae(p)["x"]["kaik"], self.d["kaik"])

    def test_tehniline_tulemus(self):
        d = {"lopp": [3, 0], "lisa": "", "kaik": [[1, "k", "O", 1, 0], [2, "k", "O", 2, 0], [3, "k", "O", 3, 0]]}
        self.assertIsNone(sk.kontrolli(d, "3-0"))

    def test_uuenda_ainult_tase_1_2(self):
        class F:
            urls = []

            def get(self, url):
                self.urls.append(url)
                return FIXTURE.read_text(encoding="utf-8")
        games = [ev(20, "Sparta", "Lekrings/CPSS", "6-7"), ev(21, "A", "B", "1-0", level=4, league="U16 noorte liiga")]
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sk.uuenda(games, F(), path=Path(tmp) / "s.json", today=date(2026, 12, 22)), 1)
        self.assertEqual(len(F.urls), 1)


class LuguTest(unittest.TestCase):
    def setUp(self):
        self.d = sk.kontrolli(sk.parse(FIXTURE.read_text(encoding="utf-8")), "6-7")
        self.games = [ev(20, "Sparta", "Lekrings/CPSS", "6-7")]
        self.u = ul.Ulevaated(self.games, Teams().fit(self.games), date(2026, 12, 22), kaik={self.games[0].id: self.d})
        self.r = self.u.recs[self.games[0].id]

    def test_ylekaal(self):
        self.assertEqual(sl.ylekaal(self.d["kaik"]), {"k": 1, "v": 0})   # 41:27 karistus, 42:37 Sparta värav

    def test_kokkuvote(self):
        self.assertEqual(kv.pealkiri(self.u, self.r), "Lekrings/CPSS alistas Sparta 7:6 lisaajal")
        k = kv.koosta(self.u, self.r)
        kaik, arvud = k["loigud"][0], k["loigud"][1]
        self.assertIn("Mäng läks lisaajale ja otsustas omavärav ajal 61:26: värava sai Lekrings/CPSS.", kaik)
        self.assertIn("Juhtimine vahetus 4 korda, viigiseis oli 4 korda.", kaik)
        self.assertIn("Kahe minuti karistusi: Sparta 0, Lekrings/CPSS 2. Arvulises ülekaalus löödud väravaid: Sparta 1, Lekrings/CPSS 0.", arvud)

    def test_tagasitulek_ja_spurt(self):
        kaik = [[60 * i, "v", "V", 0, i] for i in range(1, 5)] + [[600 + 60 * i, "k", "V", i, 4] for i in range(1, 6)]
        games = [ev(20, "A", "B", "5-4")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 12, 22), kaik={games[0].id: {"kaik": kaik}})
        r = u.recs[games[0].id]
        self.assertEqual(kv.pealkiri(u, r), "A tuli 4-väravaliselt kaotusseisult tagasi ja alistas B 5:4")
        kaik_lause = kv.koosta(u, r)["loigud"][0]
        self.assertIn("A lõi 5 väravat järjest, seisult 0:4 seisuni 5:4", kaik_lause)


if __name__ == "__main__":
    unittest.main()
