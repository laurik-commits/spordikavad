"""Ujumise Eesti MV tulemused (ujumine.py) ja kokkuvõte (analuus/ujumine.py), võistluse lehe ajakava (scrapers/ujumine_eul.py).

Fixture'id on päris live.swimrankings.net PDF-ide tekst (pypdf layout), lühendatud; alla 19-aastaste nimed on asendatud
(„NOOR, Ujuja“), sest laste nimesid repos ei hoita.
"""

import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import ujumine as u
from analuus.ujumine import Ujumine
from scrapers import ujumine_eul
from scrapers.model import new_event

FIX = Path(__file__).parent / "fixtures"
T = lambda f: (FIX / "ujumine" / f).read_text(encoding="utf-8")   # noqa: E731


def mv(start=datetime(2026, 12, 18), end=date(2026, 12, 20), home="Eesti lühiraja meistrivõistlused 2026", level=1):
    return new_event(source="ujumine_eul", sport="ujumine", league="Eesti MV", start=start, home=home, away="",
                     venue="Wiru Spordikeskus", city="Kohtla-Järve", url="https://swimming.ee/kalender/x/", time_tbc=True,
                     level=level, end=end)


class Vanus(unittest.TestCase):
    def test_nimi_ainult_kindlasti_taiskasvanul(self):
        self.assertTrue(u.taiskasvanu("07", 2026))    # 19 aastat: kindlasti 18 täis
        self.assertFalse(u.taiskasvanu("08", 2026))   # võib olla 17
        self.assertTrue(u.taiskasvanu("96", 2026))
        self.assertFalse(u.taiskasvanu("", 2026))     # teadmata → nimeta
        self.assertTrue(u.noor("08", 2026))
        self.assertFalse(u.noor("07", 2026))

    def test_nimi_ja_taepitaehed(self):
        self.assertEqual(u.nimi("PRUUNLEP, Lenna Marii"), "Lenna Marii Pruunlep")
        self.assertEqual(u.nimi("MAESEPP, Erik"), "Erik Mäesepp")
        self.assertEqual(u.klubi("Parnu Spordikool"), "Pärnu Spordikool")
        self.assertEqual(u.klubi("Tuk"), "TUK")

    def test_ala(self):
        self.assertEqual(u.ala("Women", "50m Butterfly"), {"sugu": "naiste", "ala": "50 m liblikat", "teade": False})
        self.assertEqual(u.ala("Mixed", "4 x 50m Medley")["ala"], "4×50 m kombineeritud segateateujumine")


class Parse(unittest.TestCase):
    def test_medalid_ainult_open_ja_ilma_noorte_nimedeta(self):
        m = u.parse_medalid(T("MedalsByClub.txt"), 2026)
        self.assertTrue(m)
        self.assertNotIn("Ermakov", json.dumps(m))   # vanuseklassi medal („2010 and younger“) ei ole MV medal
        ahti = [r for r in m if r.get("nimi") == "Alex Ahtiainen" and r["koht"] == 1]
        self.assertEqual({r["ala"] for r in ahti}, {"50 m vabalt", "100 m liblikat", "100 m kompleksi"})
        self.assertEqual({r["klubi"] for r in ahti}, {"Spordiklubi Garant"})
        noor = next(r for r in m if r["nr"] == 203 and r["koht"] == 1)   # naiste 50 m liblikat, 2009. a sündinud
        self.assertEqual((noor["nimi"], noor["noor"], noor["klubi"], noor["aeg"]), ("", True, "Kalevi Ujumiskool", "26.47"))
        teade = next(r for r in m if r["nr"] == 412 and r["koht"] == 1)
        self.assertTrue(teade["teade"])
        self.assertNotIn("nimi", teade)
        self.assertNotIn("Ujuja", json.dumps(m))

    def test_parimad(self):
        p = u.parse_parimad(T("BestPerformance.txt"), 2026)
        self.assertEqual(p[0], {"sugu": "naiste", "koht": 1, "nimi": "Eneli Jefimova", "klubi": "Kalevi Ujumiskool",
                                "ala": "50 m rinnuli", "aeg": "30.05", "punktid": 841})
        z = next(r for r in p if r["sugu"] == "meeste" and r["koht"] == 1)
        self.assertEqual((z["nimi"], z["punktid"]), ("Kregor Zirk", 849))
        self.assertEqual([r["koht"] for r in p if r["sugu"] == "meeste"][4:6], [5, 5])   # jagatud koht
        self.assertEqual(next(r for r in p if r["koht"] == 3 and r["sugu"] == "naiste")["nimi"], "")

    def test_rekordid(self):
        r = u.parse_rekordid(T("RecordsByEvent.txt"), 2026)
        self.assertEqual([(x["ala"], x["aeg"]) for x in r["eesti"]],
                         [("50 m selili", "27.38"), ("50 m selili", "27.24"), ("4×100 m vabalt teateujumine", "3:44.38")])
        self.assertEqual(r["eesti"][-1]["klubi"], "Kalevi Ujumiskool")
        self.assertEqual(r["vanuseklassi"], 11)

    def test_lyhendid(self):
        lyh = u.parse_lyhendid(T("Medals.txt"))
        self.assertEqual(lyh["KUK"], "Kalevi Ujumiskool")
        self.assertEqual(lyh["PSK"], "Pärnu Spordikool")

    def test_nimekiri_ja_seos(self):
        n = u.parse_nimekiri(T("live_nimekiri.html"))
        self.assertIn({"id": "11952", "algus": "2026-12-18", "nimi": "Eesti Lühiraja Meistrivõistlused"}, n)
        self.assertEqual(u.leia(mv(), n), "11952")
        self.assertIsNone(u.leia(mv(start=datetime(2026, 12, 5), end=None, home="Eesti masters-ujumise lühiraja meistrivõistlused"), n))
        self.assertFalse(u.sobib(mv(home="Eesti masters-ujumise lühiraja meistrivõistlused (Supermasters)")))


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        return T("live_nimekiri.html")

    def get_bytes(self, url):
        self.urls.append(url)
        return url.rsplit("/", 1)[1].encode()


class Uuenda(unittest.TestCase):
    def test_toob_lopetatud_mv_yks_kord(self):
        orig = u.pdf_tekst
        u.pdf_tekst = lambda b: T(b.decode().replace(".pdf", ".txt"))
        try:
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "ujumine.json"
                f = FakeFetcher()
                e = mv()
                self.assertEqual(u.uuenda([e, mv(start=datetime(2027, 4, 29), end=date(2027, 5, 2))], f, date(2026, 12, 28), path), 1)
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["voistlused"][e.id]["meet"], "11952")
                self.assertEqual(len(f.urls), 5)
                self.assertEqual(u.uuenda([e], f, date(2026, 12, 29), path), 0)   # salvestatud: uusi päringuid pole
                self.assertEqual(len(f.urls), 5)
        finally:
            u.pdf_tekst = orig


class Kokkuvote(unittest.TestCase):
    def setUp(self):
        self.e = mv()
        v = {"nimi": self.e.home, "meet": "11952", "url": "https://live.swimrankings.net/11952/", "aasta": 2026,
             "medalid": u.parse_medalid(T("MedalsByClub.txt"), 2026), "parimad": u.parse_parimad(T("BestPerformance.txt"), 2026),
             "rekordid": u.parse_rekordid(T("RecordsByEvent.txt"), 2026), "lyhendid": u.parse_lyhendid(T("Medals.txt"))}
        self.r = Ujumine({"voistlused": {self.e.id: v}}).for_game(self.e, date(2026, 12, 28))

    def test_lugu(self):
        lood = self.r["lugu"]["loigud"]
        self.assertTrue(lood[0].startswith("Enim Eesti meistritiitleid võitis Kalevi Ujumiskool (14 kulda"))
        self.assertIn("Eesti rekord sündis kahel alal: naiste 50 m selili (Kalevi Ujumiskooli ujuja, parandati kaks korda, lõpuks 27,24)", lood[1])
        self.assertIn("Kalevi Ujumiskooli nelik, 3:44,38", lood[1])
        self.assertIn("Lisaks tuli 11 Eesti vanuseklassi rekordit.", lood[1])
        self.assertIn("naistest Eneli Jefimova (50 m rinnuli 30,05, 841 punkti) ja meestest Kregor Zirk (200 m liblikat 1:52,82, 849 punkti)", lood[2])
        self.assertIn("Alex Ahtiainen", lood[3])
        self.assertTrue(any("kuni 18-aastased" in x for x in lood))

    def test_noorte_nimesid_pole(self):
        tekst = json.dumps(self.r, ensure_ascii=False)
        self.assertNotIn("Ujuja Noor", tekst)
        self.assertNotIn("Noor", tekst)
        self.assertIn("Naiste 50 m liblikat: Kalevi Ujumiskooli ujuja, 26,47", self.r["parast"][1]["items"])
        self.assertIn("Meeste 50 m vabalt: Alex Ahtiainen (Spordiklubi Garant), 22,33", self.r["parast"][1]["items"])

    def test_muu_voistlus_ilma_kokkuvotteta(self):
        self.assertIsNone(Ujumine({}).for_game(self.e, date(2026, 12, 28)))


class Ajakava(unittest.TestCase):
    def test_voistluse_lehe_ajakava(self):
        page = (FIX / "ujumine_eul_voistlus.html").read_text(encoding="utf-8")
        kell, tekst = ujumine_eul.ajakava(page)
        self.assertEqual(kell, (9, 30))
        self.assertTrue(tekst.startswith("Hommikused võistlusosad algavad kõigil kolmel päeval kell 9.30."))
        self.assertIn("pühapäeval kell 16.00", tekst)
        e = mv()
        e = ujumine_eul.lisa_ajakava(e, page)
        self.assertEqual((e.start.hour, e.start.minute, e.time_tbc), (9, 30, False))
        self.assertTrue(e.note.startswith("Ajakava: Hommikused"))
        self.assertEqual(ujumine_eul.ajakava("<html>ajakava puudub</html>"), (None, ""))

    def test_fetch_loeb_ainult_lahiaja_tippvoistlusi(self):
        nimekiri = (FIX / "ujumine_eul.html").read_text(encoding="utf-8")
        page = (FIX / "ujumine_eul_voistlus.html").read_text(encoding="utf-8")

        class F:
            urls = []

            def get(self, url):
                self.urls.append(url)
                return nimekiri if "swimming_ajax" in url else page

        f = F()
        events = ujumine_eul.fetch(f, today=date(2026, 11, 26), records={})
        lahi = [e for e in events if e.level <= 2 and date(2026, 11, 26) <= e.start.date() <= date(2027, 1, 25)]
        self.assertEqual(len(f.urls), 1 + len(lahi))
        self.assertTrue(lahi)
        self.assertTrue(all(not e.time_tbc for e in lahi))


class Taasta(unittest.TestCase):
    """Ujumisliidu nimekiri peidab mõne võistluse paar päeva enne algust: leht on alles → võistlus jääb kalendrisse."""

    def setUp(self):
        self.page = (FIX / "ujumine_eul_voistlus.html").read_text(encoding="utf-8")
        self.e = mv()
        self.rec = {self.e.id: {"event": self.e.to_dict(), "first_seen": "2026-11-26", "missing_since": "2026-12-16", "changes": []}}

    def test_lehe_kuupaevad(self):
        self.assertEqual(ujumine_eul.lehe_kuupaevad(self.page), (date(2026, 12, 18), date(2026, 12, 20)))
        self.assertIsNone(ujumine_eul.lehe_kuupaevad("<html></html>"))

    def test_kadunud_mv_taastatakse(self):
        page = self.page

        class F:
            def get(self, url):
                return page

        tagasi = ujumine_eul.taasta(F(), [], date(2026, 12, 17), self.rec)
        self.assertEqual([e.id for e in tagasi], [self.e.id])
        self.assertEqual((tagasi[0].start.hour, tagasi[0].start.minute), (9, 30))   # tulevasel ka ajakava
        tagasi = ujumine_eul.taasta(F(), [], date(2026, 12, 28), self.rec)   # juba möödas, märgitud kadunuks
        self.assertEqual([e.id for e in tagasi], [self.e.id])

    def test_ei_taasta_muu_kuupaevaga_ega_madalat_taset(self):
        teine = self.page.replace("18.12.2026 - 20.12.2026", "19.12.2026 - 20.12.2026")

        class F:
            def get(self, url):
                return teine

        self.assertEqual(ujumine_eul.taasta(F(), [], date(2026, 12, 17), self.rec), [])
        madal = mv(level=3)
        rec = {madal.id: {"event": madal.to_dict(), "missing_since": "2026-12-16"}}
        self.assertEqual(ujumine_eul.taastatavad(set(), date(2026, 12, 17), rec), [])
        self.assertEqual(ujumine_eul.taastatavad({self.e.id}, date(2026, 12, 17), self.rec), [])   # nimekirjas olemas
        vana = dict(self.rec[self.e.id])
        vana.pop("missing_since")
        self.assertEqual(ujumine_eul.taastatavad(set(), date(2026, 12, 28), {self.e.id: vana}), [])   # möödas, aga ei kadunud


if __name__ == "__main__":
    unittest.main()
