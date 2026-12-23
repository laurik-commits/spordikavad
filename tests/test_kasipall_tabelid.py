"""Käsipalli ametlikud tabelid (kasipall_tabelid.py) ja „mis on kaalul“ käsipallis (analuus/ulevaade.py)."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import kasipall_tabelid as kt
from analuus import ulevaade as ul
from analuus.meeskonnad import Teams
from scrapers.model import TALLINN, new_event

FIXTURE = Path(__file__).parent / "fixtures" / "kasipall_tabelid.html"
LIIGA = "Balti liiga (mehed)"
CFG = {"source": [{"name": "kasipall_bhl", "competitions": [{"season": 206, "id": 636, "league": LIIGA}]}]}


class ParseTest(unittest.TestCase):
    def test_kaks_tabelit(self):
        t = kt.parse(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(list(t), ["Division I", "Division II"])
        self.assertEqual(t["Division I"][0], {"nimi": "HC Dragunas Klaipeda", "mange": 9, "v": 8, "x": 1, "k": 0, "punkte": 17})
        self.assertEqual([r["nimi"] for r in t["Division II"]][:2], ["SK Tapa", "Pasvalio Pieno žvaigždės"])

    def test_vale_rida_annab_tuhja(self):
        page = FIXTURE.read_text(encoding="utf-8").replace(">17<", ">18<", 1)
        self.assertEqual(kt.parse(page), {})

    def test_uuenda(self):
        class F:
            def get(self, url):
                assert url == "https://baltichandball.eu/season/206/league/636/standings"
                return FIXTURE.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "t.json"
            self.assertEqual(kt.uuenda(CFG, F(), date(2026, 12, 23), p), 2)
            d = kt.load(p)
            self.assertEqual(sorted(d), [f"{LIIGA} / Division I", f"{LIIGA} / Division II"])
            self.assertEqual(d[f"{LIIGA} / Division I"]["ala"], "kasipall")


class KaalulTest(unittest.TestCase):
    def test_voiduga_tousuks(self):
        tabelid = {f"{LIIGA} / Division I": {"ala": "kasipall", "liiga": LIIGA, "kontrollitud": "2026-12-23",
                                             "read": kt.parse(FIXTURE.read_text(encoding="utf-8"))["Division I"]}}
        g = new_event(source="kasipall_bhl", sport="kasipall", league=LIIGA, level=1, start=datetime(2027, 1, 30, 18, 0, tzinfo=TALLINN),
                      home="Viljandi HC/LEONHARD WEISS", away="VHC Šviesa", venue="Saal", city="Viljandi", url="https://x/")
        u = ul.Ulevaated([g], Teams().fit([g]), date(2026, 12, 23), tabelid=tabelid)
        laused = [t for _, _, t in u._kaalul_laused(u.recs[g.id])]
        self.assertIn("Viljandi HC/LEONHARD WEISS on praegu 3.–4. kohal (9 punkti), võiduga tõuseks 3. kohale", laused)
        self.assertIn("baltichandball.eu", u._kaalul_osa(u.recs[g.id])["meetod"][0])


if __name__ == "__main__":
    unittest.main()
