"""„Võtan osa“: omavalitsuste The Events Calendari voog (votan_osa/kov.py), fixture on Hiiumaa ja Narva-Jõesuu päris vastusest lühendatud."""
import copy
import json
import unittest
from datetime import date, datetime
from pathlib import Path

from votan_osa import collect, kov

FX = json.loads((Path(__file__).parent / "fixtures" / "votan_osa" / "kov.json").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 12)


class KovTest(unittest.TestCase):
    def test_ainult_spordiyritused(self):
        ev = {e.name: e for e in kov.parse(FX, "Hiiumaa", TODAY)}
        self.assertEqual(set(ev), {"Ujumisvõistluse karikasari AASTA UJUJA 2026/2027", "Hiiumaa Darts nädalamäng", "Kiirmaleturniir"})
        u = ev["Ujumisvõistluse karikasari AASTA UJUJA 2026/2027"]
        self.assertEqual((u.sport, u.start, u.location, u.region), ("ujumine", datetime(2026, 12, 15, 18, 0), "Käina spordikeskus, Käina", "Hiiumaa"))
        self.assertIsNone(u.end)
        self.assertIsNone(u.beginner_friendly)   # omadusi ei arvata
        self.assertEqual(ev["Kiirmaleturniir"].sport, "male")
        self.assertEqual(ev["Hiiumaa Darts nädalamäng"].sport, "noolevise")
        self.assertTrue(u.url.startswith("https://hiiumaa.ee/sundmus/"))

    def test_ala_sonad(self):
        self.assertIsNone(kov.ala("Bowlingu ABC koolitus"))          # koolitus
        self.assertIsNone(kov.ala("Kepikõnni ühistreening Kärdla matkarajal"))
        self.assertIsNone(kov.ala("Lüganuse valla mälumängusarja 3. mäng"))
        self.assertEqual(kov.ala("Valla lauatenniseturniir"), "lauatennis")
        self.assertEqual(kov.ala("Jõulujooks"), "jooks")
        self.assertEqual(kov.ala("Paide suusamaraton"), "suusatamine")
        self.assertIsNone(kov.ala("Jõulukontsert"))
        self.assertIsNone(kov.ala("Jõulud Hagaste kabelis"))                 # kabel, mitte kabe
        self.assertIsNone(kov.ala("Jõulujumalateenistus Paide Metodisti kirikus"))   # „ujum“ sõna sees
        self.assertEqual(kov.ala("Kabeturniir"), "male")
        self.assertIsNone(kov.ala("Filmimaraton"))
        self.assertEqual(kov.ala("Paide poolmaraton"), "jooks")
        self.assertEqual(kov.ala("Taliujumise etapp"), "ujumine")

    def test_moodunud_ja_valismaa(self):
        self.assertEqual(kov.parse(FX, "Hiiumaa", date(2027, 2, 1)), [])
        fx = copy.deepcopy(FX)
        for e in fx["events"]:
            if e["venue"] and "hiiumaa" in e["url"]:
                e["venue"]["country"] = "Läti"
        self.assertEqual({e.name for e in kov.parse(fx, "Hiiumaa", TODAY)}, {"Kiirmaleturniir"})

    def test_sari_yks_kord(self):
        fx = copy.deepcopy(FX)
        d = next(e for e in fx["events"] if "Darts" in e["title"])
        for paev in ("24", "31"):
            x = dict(d, id=d["id"] + int(paev), start_date=f"2026-12-{paev} 18:00:00", end_date=f"2026-12-{paev} 20:00:00")
            fx["events"].append(x)
        ev = kov.sarjad(kov.parse(fx, "Hiiumaa", TODAY))
        darts = [e for e in ev if "Darts" in e.name]
        self.assertEqual([e.start.day for e in darts], [17])

    def test_fetch_ja_lehed(self):
        class F:
            def __init__(self):
                self.urls = []

            def get(self, url):
                self.urls.append(url)
                if "hiiumaa" in url:
                    return json.dumps(dict(FX, total_pages=2))
                raise OSError("ei vasta")
        f = F()
        ev = kov.fetch(f, TODAY)
        self.assertEqual(sum("hiiumaa" in u for u in f.urls), 2)            # teine lehekülg loeti
        self.assertTrue(all("/wp-json/tribe/events/v1/events?" in u for u in f.urls))
        self.assertIn("Kiirmaleturniir", {e.name for e in ev})                # teiste saitide viga ei peata
        self.assertIn(kov.NAME, collect.ORDER)

    def test_koik_katki_on_viga(self):
        class F:
            def get(self, url):
                raise OSError("ei vasta")
        with self.assertRaises(RuntimeError):
            kov.fetch(F(), TODAY)


    def test_uks_katse_luhike_ooteaeg(self):
        from scrapers.http import Fetcher
        f = Fetcher("test", retries=3, timeout=20.0)
        k = kov._kiire(f)
        self.assertEqual((k.retries, k.timeout), (1, kov.TIMEOUT))
        self.assertEqual((f.retries, f.timeout), (3, 20.0))     # algne jääb teistele allikatele samaks
        self.assertIs(k._last, f._last)


if __name__ == "__main__":
    unittest.main()
