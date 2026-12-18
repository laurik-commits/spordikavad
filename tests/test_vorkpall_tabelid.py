import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import vorkpall_tabelid as vt
from analuus.meeskonnad import Teams
from analuus.ulevaade import Ulevaated
from scrapers.model import TALLINN, Event

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 18)


class ParseTest(unittest.TestCase):
    def test_reads_official_table_in_official_order(self):
        read = vt.parse((FIX / "vorkpall_tabel_esiliiga_mehed.html").read_text(encoding="utf-8"))
        self.assertEqual(len(read), 9)
        self.assertEqual(read[0], {"nimi": "Tallinna Ülikool", "punkte": 22, "mange": 8, "v": 7, "k": 1, "sv": 23, "sk": 6})
        self.assertEqual(read[3]["nimi"], "Advokaadibüroo Premium/Rae vald")
        self.assertEqual(read[-1], {"nimi": "E-Lux Tallinn", "punkte": 1, "mange": 8, "v": 0, "k": 8, "sv": 4, "sk": 24})
        self.assertEqual([r["punkte"] for r in read], sorted((r["punkte"] for r in read), reverse=True))

    def test_playoff_only_page_gives_no_table(self):
        self.assertEqual(vt.parse((FIX / "vorkpall_tabel_playoff.html").read_text(encoding="utf-8")), [])

    def test_only_league_main_rounds_of_levels_1_2(self):
        cfg = {"source": [{"name": "vorkpall_dataproject", "competitions": [
            {"host": "evf-web", "id": 96, "league": "Meistriliiga (mehed)"},
            {"host": "evf-web", "id": 97, "pid": 147, "league": "Meistriliiga (naised)"},
            {"host": "evf-web", "id": 100, "pid": 150, "league": "Eesti karikas (mehed)"},
            {"host": "evf-web", "id": 98, "pid": 148, "league": "Esiliiga (mehed)", "level": 2},
            {"host": "evf-web", "id": 102, "pid": 152, "league": "U-18 neiud", "level": 4}]}]}
        self.assertEqual([c["league"] for c in vt.voistlused(cfg)], ["Meistriliiga (naised)", "Esiliiga (mehed)"])
        self.assertEqual(vt.url(vt.voistlused(cfg)[1]), "https://evf-web.dataproject.com/CompetitionStandings.aspx?ID=98&PID=148")

    def test_update_keeps_old_table_when_page_fails(self):
        page = (FIX / "vorkpall_tabel_esiliiga_mehed.html").read_text(encoding="utf-8")
        cfg = {"source": [{"name": "vorkpall_dataproject", "competitions": [
            {"host": "evf-web", "id": 98, "pid": 148, "league": "Esiliiga (mehed)", "level": 2},
            {"host": "evf-web", "id": 97, "pid": 147, "league": "Meistriliiga (naised)"}]}]}

        class F:
            def get(self, url):
                if "ID=97" in url:
                    raise OSError("võrk")
                return page
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t.json"
            path.write_text(json.dumps({"liigad": {"Meistriliiga (naised)": {"kontrollitud": "2026-12-01", "read": [{"nimi": "X"}]}}}))
            with self.assertLogs("vorkpall_tabelid", level="ERROR"):
                self.assertEqual(vt.uuenda(cfg, F(), TODAY, path), 1)
            data = vt.load(path)
        self.assertEqual(data["Meistriliiga (naised)"]["kontrollitud"], "2026-12-01")
        self.assertEqual(data["Esiliiga (mehed)"]["kontrollitud"], "2026-12-18")
        self.assertEqual(len(data["Esiliiga (mehed)"]["read"]), 9)


def ev(i, kodu, kyl, day, liiga="Meistriliiga (naised)", tulemus=""):
    return Event(id=f"v{i}", sport="vorkpall", league=liiga, start=datetime(2026, 12, day, 18, 0, tzinfo=TALLINN), home=kodu, away=kyl,
                 venue="Saal", city="Tallinn", url="https://x", source="t", result=tulemus, level=1)


def tabel(kontrollitud="2026-12-18", liiga="Meistriliiga (naised)"):
    punktid = {"A": 15, "B": 13, "C": 11, "D": 6, "E": 4, "F": 2, "G": 1}
    return {liiga: {"kontrollitud": kontrollitud, "read": [
        {"nimi": n, "punkte": p, "mange": 5, "v": 0, "k": 0, "sv": 0, "sk": 0} for n, p in punktid.items()]}}


class KaalulTest(unittest.TestCase):
    def build(self, events, tabelid):
        return Ulevaated(events, Teams().fit(events), TODAY, tabelid=tabelid)

    def test_next_game_gets_stakes_from_official_table(self):
        g = ev(1, "B", "C", 19)
        u = self.build([g], tabel())
        out = u.for_game(g)
        osa = next(s for s in out["enne"] if s["title"] == "Mis on kaalul")
        txt = " ".join(osa["items"])
        self.assertIn("B on praegu 2. kohal (13 punkti), võiduga tõuseks tabeli tippu", txt)
        self.assertIn("B on praegu 2. kohal (13 punkti), võiduga tõuseks tabeli tippu ja kaotusega langeks 3. kohale", txt)
        self.assertIn("C on praegu 3. kohal (11 punkti), võiduga tõuseks 2. kohale", txt)
        self.assertIn("ametlikus tabelis", " ".join(osa["meetod"]))
        self.assertIn("tabeli tippu", out["kokkuvote"])
        self.assertNotIn("panus", (txt + out["kokkuvote"]).lower())

    def test_leader_losing_and_tie_wording(self):
        g = ev(2, "A", "B", 19)
        txt = " ".join(next(s for s in self.build([g], tabel()).for_game(g)["enne"] if s["title"] == "Mis on kaalul")["items"])
        self.assertIn("A on praegu 1. kohal (15 punkti), kaotusega jääks esikohast ilma", txt)
        self.assertIn("B on praegu 2. kohal (13 punkti), võiduga tõuseks tabeli tippu", txt)
        g = ev(8, "C", "E", 19)
        t = tabel()
        t["Meistriliiga (naised)"]["read"][0]["punkte"] = 14   # A 14: C võiduga 14
        txt = " ".join(next(s for s in self.build([g], t).for_game(g)["enne"] if s["title"] == "Mis on kaalul")["items"])
        self.assertIn("C on praegu 3. kohal (11 punkti), võiduga jõuaks punktidelt liidriga võrdseks", txt)
        g = ev(9, "A", "C", 19)
        txt = " ".join(next(s for s in self.build([g], t).for_game(g)["enne"] if s["title"] == "Mis on kaalul")["items"])
        self.assertIn("A on praegu 1. kohal (14 punkti), kaotusega jagaks esikohta punktidelt", txt)

    def test_only_the_next_game_fresh_table_and_league_games(self):
        g1, g2 = ev(3, "B", "C", 19), ev(4, "C", "B", 20)
        u = self.build([g1, g2], tabel())
        self.assertIsNotNone(u.recs["v3"].kaalul)
        self.assertIsNone(u.recs["v4"].kaalul)                                    # vahepeal on teine mäng: tabel ei kehti
        g = ev(5, "B", "C", 19)
        self.assertIsNone(self.build([g], tabel(kontrollitud="2026-12-10")).recs["v5"].kaalul)   # vana tabel
        k = ev(6, "B", "C", 19, liiga="Eesti karikas (naised)")
        self.assertIsNone(self.build([k], tabel(liiga="Eesti karikas (naised)")).recs["v6"].kaalul)
        self.assertIsNone(self.build([g], {}).recs["v5"].kaalul)

    def test_nothing_shown_when_no_place_changes(self):
        g = ev(7, "D", "G", 19)   # D 6 p: võit 9 p (ikka 4.), kaotus 6 p (ikka 4.); G 1 p: võit 4 p = E-ga võrdne
        u = self.build([g], tabel())
        osa = next((s for s in u.for_game(g)["enne"] if s["title"] == "Mis on kaalul"), None)
        self.assertIsNotNone(osa)
        self.assertEqual(len(osa["items"]), 1)
        self.assertIn("G on praegu 7. kohal (1 punkt), võiduga tõuseks 5. kohale (punktivõrdselt veel ühe meeskonnaga)", osa["items"][0])


if __name__ == "__main__":
    unittest.main()
