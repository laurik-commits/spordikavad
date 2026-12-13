"""„Enne mängu küsisime“: küsimus side-out mudelist, lukustus mängu algusega, vastus iga palli käigust."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from analuus import eelkysimus as ek
from scrapers.model import TALLINN

START = datetime(2026, 12, 16, 20, 0, tzinfo=TALLINN)


def rec(i="g1", t=None, vordne=True, start=START):
    so = {"pr": ((0.62, 0.40), (0.66, 0.43)), "pall": (0.43, 0.33)}
    if vordne:
        so["vordne"] = ("B", 0.38, 0.33, 0.40)
    return SimpleNamespace(id=i, sport="vorkpall", level=1, kodu="A", kyl="B", t=t, sideout=so, start=start)


# kodu A, külaline B. B serveerib 10 korda, võidab neist 4 (40%); A serveerib 10 korda, võidab 7.
SETT = " ".join(["vvS#"] + ["vvA#"] * 3 + ["kkA#"] + ["kkA#"] * 6 + ["vvA#"] + ["kkA#"] * 2 + ["vvA#"] + ["kkA#"] + ["vvA#"] + ["kkA#"] * 2)


class KysimusTest(unittest.TestCase):
    def test_murre_lavi(self):
        q = ek.koosta(rec())
        self.assertEqual(q["liik"], "murre_lavi")
        self.assertEqual(q["tekst"], "Kas B võidab oma servil vähemalt 38% pallidest? Hooajal on see olnud 40%, aga mudel ootab A vastu 33%. "
                                     "Umbes 38% juures oleks mäng mudeli järgi võrdne.")
        self.assertNotIn("riskantsem", q["tekst"])
        self.assertAlmostEqual(q["so_ootus"], 0.57)

    def test_duell_ja_peetud_mang(self):
        q = ek.koosta(rec(vordne=False))
        self.assertEqual(q["liik"], "sideout_duell")
        self.assertIn("A puhul 67% ja B puhul 57%", q["tekst"])
        self.assertIsNone(ek.koosta(rec(t=object())))

    def test_lukustub_mangu_algusega(self):
        u = SimpleNamespace(recs={"g1": rec()})
        enne = START - timedelta(hours=10)
        q, muutus = ek.uuenda(u, {}, enne)
        self.assertTrue(muutus)
        self.assertEqual(q["g1"]["loodud"], enne.isoformat(timespec="minutes"))
        self.assertEqual(ek.uuenda(u, q, enne + timedelta(hours=1)), (q, False))   # sama küsimus: ei muutu
        u.recs["g1"].sideout["vordne"] = ("B", 0.45, 0.30, 0.40)
        lukus, muutus = ek.uuenda(u, q, START + timedelta(minutes=1))   # mäng on alanud: ei muudeta
        self.assertFalse(muutus)
        self.assertEqual(lukus["g1"]["vaja"], 0.38)
        with tempfile.TemporaryDirectory() as d:
            ek.save(q, Path(d) / "e.json")
            self.assertEqual(ek.load(Path(d) / "e.json"), q)

    def test_vastus_iga_palli_kaigust(self):
        q = ek.koosta(rec())
        t = SimpleNamespace(kodu=0, kylaline=3)
        u = SimpleNamespace(stat={"g1": {"pallid": [SETT], "setid": [[13, 7]]}}, eelkysimused={"g1": q})
        v = ek.vastus(u, rec(t=t), q)
        self.assertTrue(v["tekst"].startswith("Jah: B võitis oma servil "), v["tekst"])
        self.assertTrue(v["arvud"]["lavi_uletatud"])
        b = ek.plokk(u, rec(t=t))
        self.assertEqual(b["kysimus"], q["tekst"])
        u.stat["g1"] = {"setid": [[25, 20]]}   # käik puudub: vastus tuleb hiljem
        self.assertIsNone(ek.plokk(u, rec(t=t))["vastus"])
        self.assertIsNone(ek.plokk(SimpleNamespace(eelkysimused={}), rec(t=t)))


if __name__ == "__main__":
    unittest.main()
