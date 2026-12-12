"""Võrkpalli meeskonnastatistika: parser (päris lehe lühendus), salvestus, meeskondade filter, mängu ülevaate lõik ja isikuandmete puudumine."""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import vorkpall_statistika as vs
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

FIX = Path(__file__).parent / "fixtures" / "vorkpall_matchstats.html"


def ev(i, day, home, away, result="", month=11):
    return new_event(source="t", sport="vorkpall", league="Liiga", level=1, start=datetime(2026, month, day, 19, 0, tzinfo=TALLINN), home=home, away=away,
                     venue="Saal", city="Tallinn", url=f"https://x.dataproject.com/MatchStatistics.aspx?mID={i}", result=result)


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        return FIX.read_text(encoding="utf-8")


class ParseTest(unittest.TestCase):
    def test_parse(self):
        s = vs.parse(FIX.read_text(encoding="utf-8"))
        self.assertEqual(s["setid"], [[25, 22], [25, 22], [25, 17]])
        self.assertEqual(s["pealtvaatajaid"], 300)
        self.assertEqual((s["kodu"]["punkte"], s["kodu"]["asse"], s["kodu"]["runnaku_pct"], s["kodu"]["blokipunkte"]), (55, 9, 59, 5))
        self.assertEqual((s["kyl"]["punkte"], s["kyl"]["asse"], s["kyl"]["runnaku_pct"], s["kyl"]["blokipunkte"]), (46, 2, 51, 6))

    def test_parse_ilma_statistikata_on_none(self):
        self.assertIsNone(vs.parse("<html><body>Mängu pole peetud</body></html>"))

    def test_isikuandmeid_ei_salvestata(self):
        txt = json.dumps(vs.parse(FIX.read_text(encoding="utf-8")), ensure_ascii=False)
        self.assertNotIn("Coach", txt)
        self.assertNotIn("Kais", txt)
        self.assertNotIn("TOTALS", txt)
        self.assertNotIn("Keel", FIX.read_text(encoding="utf-8"))   # fixture'is pole mängijaid ega treenereid


class UuendaTest(unittest.TestCase):
    def test_uuendab_ainult_valitud_meeskonnad_ja_korra(self):
        games = [ev(1, 1, "Pärnu VK", "B", "3-0"), ev(2, 5, "C", "D", "3-1"), ev(3, 9, "B", "Pärnu VK", "1-3"), ev(4, 20, "Pärnu VK", "C", "")]
        teams = Teams().fit(games)
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "s.json"
            f = FakeFetcher()
            self.assertEqual(vs.uuenda(games, teams, ["Pärnu VK"], f, path, today=date(2026, 11, 19)), 2)
            self.assertEqual(sorted(f.urls), ["https://x.dataproject.com/MatchStatistics.aspx?mID=1", "https://x.dataproject.com/MatchStatistics.aspx?mID=3"])
            self.assertEqual(len(vs.load(path)), 2)
            self.assertEqual(vs.uuenda(games, teams, ["Pärnu VK"], f, path, today=date(2026, 11, 19)), 0)   # teist korda ei küsi
            self.assertEqual(len(f.urls), 2)
            self.assertEqual(vs.uuenda(games, teams, [], f, path), 0)


class OsaTest(unittest.TestCase):
    def test_lõik_viimane_mang_ja_omavaheline(self):
        games = [ev(1, 1, "A", "B", "3-0"), ev(2, 5, "C", "A", "1-3"), ev(3, 20, "A", "B", "")]
        stat = {g.id: vs.parse(FIX.read_text(encoding="utf-8")) for g in games[:2]}
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 19), statistika=stat)
        r = next(r for r in u.recs.values() if not r.t)
        osa = u._statistika_osa(r)
        txt = " ".join(osa["items"])
        self.assertIn("A viimane mäng", txt)
        self.assertIn("Viimane omavaheline mäng", txt)
        self.assertIn("Rünnaku tõhusus", txt)
        self.assertNotIn("B viimane mäng (", txt)     # B-l pole viimase mängu statistikat peale omavahelise
        self.assertIn("(see oli ka B viimane mäng)", txt)

    def test_ilma_statistikata_lõiku_pole(self):
        games = [ev(1, 1, "A", "B", "3-0"), ev(3, 20, "A", "B", "")]
        u = ul.Ulevaated(games, Teams().fit(games), date(2026, 11, 19))
        r = next(r for r in u.recs.values() if not r.t)
        self.assertIsNone(u._statistika_osa(r))
