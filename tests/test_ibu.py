"""Laskesuusatamise IBU andmed (ibu.py) ja MM-i eelvaade/kokkuvõte (analuus/laskesuusatamine.py)."""

import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import ibu
from analuus.laskesuusatamine import Laskesuusatamine, tiir_teade, vahe

FIX = Path(__file__).parent / "fixtures" / "ibu"
TLN = ZoneInfo("Europe/Tallinn")


def lae(nimi):
    return json.loads((FIX / nimi).read_text(encoding="utf-8"))


class FakeFetcher:
    def __init__(self):
        self.urls = []
        self.comps = lae("competitions.json")

    def get(self, url):
        self.urls.append(url)
        p = url.split("/api/", 1)[1]
        if p.startswith("Events?"):
            return json.dumps(lae("events.json"))
        if p.startswith("Competitions?EventId="):
            return json.dumps(self.comps[p.split("=", 1)[1]])
        if p == "Results?RaceId=BT2627SWRLCP02SWRL":
            return json.dumps(lae("results_relay.json"))
        if p == "Results?RaceId=BT2627SWRLCP01SWSP":
            return json.dumps(lae("results_sprint.json"))
        if p.startswith("CupResults?CupId=BT2627SWRLCP__SWNC"):
            return json.dumps(lae("cup_w.json"))
        if p.startswith("CupResults?"):
            return json.dumps({"Rows": []})
        if p.startswith("CISBios?IBUId="):
            ib = p.split("=", 1)[1]
            if ib == "BTEST20401199501":   # vanus teadmata → nime ei näidata
                return json.dumps({"FullName": "Vanus TEADMATA", "Birthdate": None})
            if ib == "BTEST23101199601":   # alaealine võistluse päeval → nime ei näidata
                return json.dumps({"FullName": "Noor SPORTLANE", "Birthdate": "2010-01-31T00:00:00"})
            return json.dumps({"FullName": "Test KUELM", "Birthdate": "1996-08-13T00:00:00"})
        raise AssertionError(url)


def mm_voistlus(start):
    return SimpleNamespace(sport="suusatamine", league="Laskesuusatamine", time_tbc=False, start=start)


class TestAbi(unittest.TestCase):
    def test_hooaeg_ja_kood(self):
        self.assertEqual(ibu.hooaeg(date(2026, 12, 28)), "2627")
        self.assertEqual(ibu.hooaeg(date(2027, 3, 1)), "2627")
        self.assertEqual(ibu.hooaeg(date(2027, 7, 1)), "2728")
        self.assertEqual(ibu.kood("BT2627SWRLCP01SWSP"), ("W", "SP"))
        self.assertEqual(ibu.kood("BT2627SWRLCH__MXSR"), ("X", "SR"))

    def test_nimi_ja_vanus(self):
        self.assertEqual(ibu.nimi("Hanna-Brita KAASIK"), "Hanna-Brita Kaasik")
        self.assertEqual(ibu.nimi("Mark-Markos KEHVA"), "Mark-Markos Kehva")
        self.assertEqual(ibu.nimi("Susan KUELM"), "Susan Külm")
        self.assertEqual(ibu.taisealine_alates("2008-02-29T00:00:00"), "2026-03-01")
        self.assertIsNone(ibu.taisealine_alates(None))

    def test_vormistus(self):
        self.assertEqual(vahe("+3:22.1"), "3.22,1")
        self.assertEqual(vahe("+30.0"), "30,0 s")
        self.assertEqual(vahe("0.0"), "")
        self.assertEqual(tiir_teade("0+11"), "0 trahviringi ja 11 varupadrunit")
        self.assertEqual(tiir_teade("1+1"), "1 trahviring ja 1 varupadrun")


class TestParse(unittest.TestCase):
    def test_teatesoit(self):
        r = ibu.parse_results(lae("results_relay.json"))
        self.assertTrue(r["lopp"])
        self.assertEqual(r["n"], 20)
        self.assertEqual(r["esikolm"], [[1, "FRA"], [2, "NOR"], [3, "SWE"]])
        pea = [x for x in r["est"] if "koht" in x]
        self.assertEqual(pea[0]["koht"], 10)
        self.assertEqual(pea[0]["tiir"], "0+11")
        self.assertEqual(len([x for x in r["est"] if "vahetus" in x]), 4)
        self.assertNotIn("nimi", json.dumps(r))   # nimesid tulemuses ei salvestata, ainult IBUId

    def test_sprint(self):
        r = ibu.parse_results(lae("results_sprint.json"))
        self.assertEqual(r["n"], 102)
        self.assertEqual(sorted(x["koht"] for x in r["est"]), [10, 54, 71, 73])

    def test_karikas(self):
        k = ibu.parse_cup(lae("cup_w.json"))
        self.assertEqual((k["koht"], k["n"], k["liider"]), (12, 28, "FRA"))


class TestUuenda(unittest.TestCase):
    def test_uuenda_ja_lehe_tekst(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ibu.json"
            f = FakeFetcher()
            n = ibu.uuenda(f, date(2026, 12, 28), now=datetime(2026, 12, 28, 12, tzinfo=timezone.utc), path=path)
            self.assertEqual(n, 2)
            raw = path.read_text(encoding="utf-8")
            d = json.loads(raw)
            for keelatud in ("BTEST", "1996", "2010", "Birthdate", "TEADMATA", "Noor", "taisealine"):
                self.assertNotIn(keelatud, raw)   # IBUId-s on sünnikuupäev; alaealise ja teadmata vanusega nime ei salvestata
            # teine kord: lõppenud etappide võistlusi ega sportlasi uuesti ei küsita
            f2 = FakeFetcher()
            self.assertEqual(ibu.uuenda(f2, date(2026, 12, 29), now=datetime(2026, 12, 29, 12, tzinfo=timezone.utc), path=path), 0)
            self.assertFalse([u for u in f2.urls if "/Results?" in u or "CISBios" in u or "EventId=BT2627SWRLCP" in u])
        nimed = [r.get("nimi") for r in d["voistlused"]["BT2627SWRLCP01SWSP"]["tulemus"]["est"]]
        self.assertEqual(sorted(n for n in nimed if n), ["Test Külm", "Test Külm"])
        L = Laskesuusatamine(d)
        enne = L.for_game(mm_voistlus(datetime(2027, 2, 20, 18, 30, tzinfo=TLN)), date(2026, 12, 28))
        self.assertEqual(enne["lugu"]["pealkiri"], "Mis on kaalul: naiste teatesõit, 4 × 6 km")
        tekst = " ".join(enne["lugu"]["loigud"])
        self.assertIn("Sel hooajal on MK-l samal alal peetud 1 võistlus. Eesti parim koht neist oli 10. (Hochfilzen).", tekst)
        self.assertIn("Hochfilzen: Eesti 10. koht 20 võistkonna seas, võitjast 3.22,1 maas", enne["enne"][0]["items"][0])
        self.assertIn("Rahvaste karikas (naiste, 7 võistluse järel): Eesti 12. koht 28 riigi seas", tekst)
        self.assertIn("parim individuaalne koht sel hooajal: 10. (sprint, Kontiolahti)", tekst)   # nimeta: vanus teadmata
        # kokkuvõte: MM-i sprindil on tulemus
        d["voistlused"]["BT2627SWRLCH__SWSP"]["tulemus"] = d["voistlused"]["BT2627SWRLCP01SWSP"]["tulemus"]
        L = Laskesuusatamine(d)
        par = L.for_game(mm_voistlus(datetime(2027, 2, 13, 18, 0, tzinfo=TLN)))
        self.assertEqual(par["lugu"]["pealkiri"], "Naiste sprint: parim eestlane 10.")
        tekst = " ".join(par["lugu"]["loigud"])
        self.assertIn("Eesti sportlane 10. (0 möödalasku)", tekst)
        self.assertIn("Test Külm 73. (2 möödalasku)", tekst)
        self.assertNotIn("Noor", tekst)
        self.assertIn("Medalid: 1. Rootsi, 2. Prantsusmaa, 3. Poola.", tekst)
        self.assertEqual(par["parast"][0]["items"][0], "Rootsi: kuld 1, hõbe 0, pronks 0")

    def test_eesti_ei_osalenud(self):
        L = Laskesuusatamine({})
        v = {"koht": "Hochfilzen", "algus": "2026-12-06T10:30:00Z", "tulemus": {"n": 20, "est": [], "esikolm": []}}
        self.assertEqual(L._rida("BT2627SWRLCP02SWRL", v), "Hochfilzen: Eesti ei osalenud (20 võistkonda).")
        v["tulemus"]["est"] = [{"koht": None, "irm": "LAP"}]
        self.assertEqual(L._rida("BT2627SWRLCP02SWRL", v), "Hochfilzen: Eesti ei lõpetanud (LAP; 20 võistkonda).")

    def test_jagatud_koht_medalitabelis(self):
        L = Laskesuusatamine({"voistlused": {"a": {"mm": True, "algus": "2027-02-10", "tulemus": {"esikolm": [[1, "NOR"], [2, "FRA"], [2, "SWE"]]}}}})
        self.assertEqual(L._medalid("2027-02-11"), ["Norra: kuld 1, hõbe 0, pronks 0", "Prantsusmaa: kuld 0, hõbe 1, pronks 0",
                                                    "Rootsi: kuld 0, hõbe 1, pronks 0"])

    def test_muu_voistlus_ei_seostu(self):
        L = Laskesuusatamine({"voistlused": {}})
        self.assertIsNone(L.for_game(SimpleNamespace(sport="vorkpall", league="x", time_tbc=False, start=datetime(2027, 1, 1, tzinfo=TLN))))


if __name__ == "__main__":
    unittest.main()


class TestPaevakava(unittest.TestCase):
    def test_paevakava_asendab_mitmepaevase_rea(self):
        import build
        from scrapers.model import new_event

        def ev(source, start, home, **kw):
            return new_event(source=source, sport="suusatamine", league="Kahevõistlus", start=start, home=home, away="",
                             venue="Tehvandi Spordikeskus", city="Otepää", url="https://example.org/" + home, **kw)
        etapp = ev("suusatamine_esl", datetime(2027, 1, 15, tzinfo=TLN), "FIS Kahevõistluse MK etapp", time_tbc=True, end=date(2027, 1, 17))
        p1 = ev("kasitsi", datetime(2027, 1, 15, 13, 45, tzinfo=TLN), "Kahevõistluse MK: naiste ühisstart")
        p2 = ev("kasitsi", datetime(2027, 1, 16, 11, 0, tzinfo=TLN), "Kahevõistluse MK: naiste Gundersen")
        out, n = build.paevakava_asendab([etapp, p1, p2])
        self.assertEqual((n, [e.home for e in out]), (1, [p1.home, p2.home]))
        # ühest kirjest ei piisa: mitmepäevane rida jääb
        self.assertEqual(build.paevakava_asendab([etapp, p1])[1], 0)
