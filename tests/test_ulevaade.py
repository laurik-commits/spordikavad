import unittest
from datetime import date, datetime

from analuus.meeskonnad import Teams
from analuus.ulevaade import Ulevaated
from scrapers.model import TALLINN, Event

TODAY = date(2026, 6, 1)


def ev(i, kodu, kyl, tulemus="", day=1, liiga="Premium liiga", sport="jalgpall", venue="Staadion", level=1):
    return Event(id=f"e{i}", sport=sport, league=liiga, start=datetime(2026, 3, day, 18, 0, tzinfo=TALLINN), home=kodu, away=kyl,
                 venue=venue, city="Tallinn", url="https://x", source="t", result=tulemus, level=level)


def liiga(extra=()):
    """8 meeskonda, ringmängud: A tugev, H nõrk; siis tulevane mäng."""
    teams = list("ABCDEFGH")
    games, i, day = [], 0, 1
    for k in range(3):
        for a in teams:
            for b in teams:
                if a < b and ((ord(a) + ord(b) + k) % 2 == 0):
                    i += 1
                    day = 1 + i % 25
                    tul = f"{3 if a == 'A' else 1}-{0 if a == 'A' else 1}" if "A" in (a, b) and a == "A" else ("0-2" if b == "A" else "1-1")
                    games.append(ev(i, a, b, tul, day))
    return games + list(extra)


class UlevaadeTest(unittest.TestCase):
    def build(self, events):
        return Ulevaated(events, Teams().fit(events), TODAY)

    def test_enne_mangu_on_tõenäosused_ja_andmeallikas(self):
        future = ev(900, "A", "H", "", day=28)
        future = Event(**{**future.__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        u = self.build(liiga([future])).for_game(future)
        self.assertTrue(u["enne"])
        txt = " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", []))
        self.assertIn("Mudeli hinnang", txt)
        self.assertIn("Tugevusnumber (meie hinnang, algus 1500)", txt)
        self.assertRegex(txt, r"A \d+0 \(±\d+0\)")
        self.assertIn("ei tea vigastustest", txt)
        self.assertNotIn("kihlvedu", txt.lower())

    def test_ennustus_ei_kasuta_mängu_enda_tulemust(self):
        base = liiga()
        g1 = ev(901, "A", "H", "0-5", day=27)
        g2 = ev(901, "A", "H", "5-0", day=27)
        a = self.build(base + [g1]).recs["e901"].pr
        b = self.build(base + [g2]).recs["e901"].pr
        self.assertEqual(a, b)

    def test_liiga_andmeteta_mangul_ennustust_pole(self):
        e = ev(950, "X", "Y", "", day=28, liiga="Uus turniir")
        e = Event(**{**e.__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        u = self.build([e]).for_game(e)
        txt = " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", []))
        self.assertIn("Ennustust ei tee", txt)
        self.assertNotIn("võidab:", txt)

    def test_parast_mangu_ennustuse_hinnang_ja_reitingu_muutus(self):
        base = liiga()
        done = ev(960, "H", "A", "2-0", day=27)   # nõrk võidab tugevat
        u = self.build(base + [done]).for_game(done)
        titles = [s["title"] for s in u["parast"]]
        self.assertEqual(titles[:2], ["Kas ennustus pidas?", "Tugevusnumbri muutus"])
        txt = " ".join(i for s in u["parast"] for i in s["items"] + s.get("meetod", []))
        self.assertIn("ei pidanud", txt)
        self.assertIn("üllatus", txt)

    def test_edasilukatud_mang_ei_saa_ulevaadet(self):
        postponed = ev(971, "A", "B", "", day=2)   # möödunud, tulemust pole
        self.assertIsNone(self.build(liiga([postponed])).for_game(postponed))

    def test_tasemed_3_4_5_saavad_ainult_fakte_ilma_tõenäosusteta(self):
        for lvl in (3, 4, 5):
            base = [ev(i + 1000, a, b, t, day=1 + i % 25, level=lvl) for i, (a, b, t) in enumerate(
                [(a, b, "2-0") for a in "ABCDEFGH" for b in "ABCDEFGH" if a < b])]
            fut = Event(**{**ev(990, "A", "H", "", level=lvl).__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
            u = self.build(base + [fut]).for_game(fut)
            txt = " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", []))
            self.assertFalse(u["ennustus"])
            self.assertNotIn("%", txt.replace("100%", ""), lvl)                      # ühtegi tõenäosust
            self.assertNotIn("Ennustus", " ".join(s["title"] for s in u["enne"]))
            self.assertTrue(any(s["title"].startswith("Vorm") for s in u["enne"]))
            done = base[0]
            up = self.build(base + [fut]).for_game(done)
            titles = [s["title"] for s in up["parast"]]
            self.assertNotIn("Kas ennustus pidas?", titles)                          # ka pärast mängu mudelit ei näidata
            self.assertNotIn("Tugevusnumbri muutus", titles)
            self.assertNotIn("mudeli", " ".join(i for s in up["parast"] for i in s["items"] + s.get("meetod", [])).lower())

    def test_tase_2_saab_ennustuse(self):
        fut = Event(**{**ev(991, "A", "H", "", level=2).__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        base = [Event(**{**e.__dict__, "level": 2}) for e in liiga()]
        u = self.build(base + [fut]).for_game(fut)
        self.assertTrue(u["ennustus"])
        self.assertIn("Mudeli hinnang", " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", [])))

    def test_vorkpall_on_kahe_tulemusega_ja_selgitab_testimatust(self):
        base = []
        i = 0
        for _ in range(2):
            for a in "ABCD":
                for b in "ABCD":
                    if a != b:
                        i += 1
                        base.append(ev(2000 + i, a, b, "3-0" if a == "A" else "0-3" if b == "A" else "3-1", day=1 + i % 25,
                                       liiga="Meistriliiga", sport="vorkpall", level=1))
        fut = Event(**{**ev(2999, "A", "D", "", liiga="Meistriliiga", sport="vorkpall").__dict__, "start": datetime(2026, 6, 20, 18, tzinfo=TALLINN)})   # sama hooaeg (võrkpall: juuli–juuni)
        u = self.build(base + [fut]).for_game(fut)
        self.assertTrue(u["ennustus"])
        txt = " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", []))
        self.assertIn("ei ole testitud", txt)                                         # täpsustav lause
        self.assertIn("kihlveo nõuanne", txt)
        self.assertNotIn("viik", txt.lower().replace("viigiga", ""))                  # võrkpallis viiki pole
        pr = self.build(base + [fut]).recs["e2999"].pr
        self.assertEqual(pr[1], 0.0)
        self.assertAlmostEqual(pr[0] + pr[2], 1.0)
        self.assertGreater(pr[0], 0.5)                                                 # A on tugevaim
        done = self.build(base + [fut]).for_game(base[-1])                            # mängitud võrkpallimäng: täpsustus ka pärast mängu
        self.assertIn("ei ole testitud", " ".join(i for s in done["parast"] for i in s["items"] + s.get("meetod", [])))

    def test_teised_alad_saavad_faktid(self):
        k = [ev(3000 + i, a, b, "80-70", day=1 + i, sport="korvpall", liiga="KML") for i, (a, b) in enumerate([("A", "B"), ("B", "C"), ("A", "C")])]
        fut = Event(**{**ev(3999, "A", "B", "", sport="korvpall", liiga="KML").__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        u = self.build(k + [fut]).for_game(fut)
        self.assertTrue(u["ennustus"])                                                # mudel on ka korvpallil (2026-12-02), aga ...
        txt = " ".join(i for s in u["enne"] for i in s["items"] + s.get("meetod", []))
        self.assertIn("Ennustust ei tee", txt)                                        # ... mõlemal meeskonnal on alla 3 mängu: ainult faktid
        self.assertIn("punkti", txt)                                                  # korvpallis punktid, mitte väravad
        self.assertTrue(any("Omavahelised" in s["title"] for s in u["enne"]))


class KoikAladTest(unittest.TestCase):
    def test_every_result_sport_has_a_model_and_valid_probabilities(self):
        from analuus import tulemus as tul
        from analuus import ulevaade as uv
        self.assertEqual(set(uv.ENNUSTA), tul.RESULT_SPORTS)
        for sport, p in uv.ENNUSTA.items():
            ph, pd, pa = uv._toenaosused(1500.0, 1500.0, p, sport in tul.DRAWS)
            self.assertAlmostEqual(ph + pd + pa, 1.0)
            self.assertGreater(ph, pa, sport)                       # kodueelis
            if sport not in tul.DRAWS:
                self.assertEqual(pd, 0.0, sport)                    # viigita alal viiki ei ole
            else:
                self.assertTrue(0.0 < pd < 0.4, sport)


class LuhikokkuvoteTest(unittest.TestCase):
    def build(self, events):
        return Ulevaated(events, Teams().fit(events), TODAY)

    def test_pregame_summary_has_headline_bar_form_and_facts(self):
        fut = Event(**{**ev(990, "A", "H", "").__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        u = self.build(liiga([fut])).for_game(fut)
        self.assertTrue(u["kokkuvote"].endswith("."))
        self.assertIn("A on võitnud", u["kokkuvote"])              # A võidab kõik: seeria on pealauses
        self.assertIn("soosik", u["kokkuvote"])
        self.assertEqual(sum(o["pct"] for o in u["tod"]["osad"]), 100)   # riba summa 100
        self.assertEqual({v["team"] for v in u["vorm"]}, {"A", "H"})
        self.assertTrue(all(t in "VXK" for v in u["vorm"] for t in v["tahed"]))
        self.assertLessEqual(len(u["faktid"]), 3)
        self.assertIn("kihlveo nõuanne", u["markus"])

    def test_postgame_headline_names_winner_surprise_and_streak_without_repeating_the_match(self):
        done = ev(991, "H", "A", "2-0", day=27)                    # nõrk võidab tugevat
        u = self.build(liiga([done])).for_game(done)
        self.assertTrue(u["kokkuvote"].startswith("Üllatus: H võitis 2:0"))
        self.assertIn("Mudel andis võidule ainult", u["kokkuvote"])
        self.assertNotIn("–", u["kokkuvote"])                      # mängu nime ei korrata (see on pealkirjas)

    def test_no_prediction_levels_get_summary_without_bar_or_model_sentence(self):
        base = [Event(**{**e.__dict__, "level": 4}) for e in liiga()]
        fut = Event(**{**ev(992, "A", "H", "", level=4).__dict__, "start": datetime(2026, 7, 1, 18, tzinfo=TALLINN)})
        u = self.build(base + [fut]).for_game(fut)
        self.assertIsNone(u["tod"])
        self.assertNotIn("Mudel", u["kokkuvote"])
        self.assertNotIn("kihlveo", u["markus"])


class TabelTest(unittest.TestCase):
    def build(self, events):
        return Ulevaated(events, Teams().fit(events), TODAY)

    def test_football_table_sorted_by_strength_with_computed_points(self):
        t = self.build(liiga()).tabel("jalgpall", "Premium liiga")
        self.assertEqual(len(t["rows"]), 8)
        self.assertEqual(t["rows"][0]["team"], "A")                       # A võidab kõik
        self.assertEqual([r["koht"] for r in t["rows"]], list(range(1, 9)))
        tugevused = [r["tugevus"] for r in t["rows"]]
        self.assertEqual(tugevused, sorted(tugevused, reverse=True))
        a = t["rows"][0]
        self.assertEqual((a["v"], a["k"], a["pts"], a["pts_koht"]), (a["m"], 0, 3 * a["m"], 1))
        self.assertTrue(t["viigiga"] and not t["testimata"])
        self.assertGreater(a["unc"], 0)

    def test_table_only_for_allowed_sport_level_and_league_kind(self):
        base = liiga()
        youth = [Event(**{**e.__dict__, "level": 4}) for e in base]
        self.assertIsNone(self.build(youth).tabel("jalgpall", "Premium liiga"))             # noorte tase: tabelit pole
        cup = [Event(**{**e.__dict__, "league": "Eesti karikas"}) for e in base]
        self.assertIsNone(self.build(cup).tabel("jalgpall", "Eesti karikas"))               # karikas pole liiga
        k = [ev(i, "A", "B", "80-70", sport="korvpall", liiga="KML") for i in range(5)]
        t = self.build(k).tabel("korvpall", "KML")                                         # korvpallil on mudel (testimata): järjestab tugevus
        self.assertTrue(t["hinnang"])
        self.assertTrue(t["testimata"])
        self.assertEqual([(r["team"], r["vp"]) for r in t["rows"]], [("A", 100), ("B", 0)])
        self.assertIsNone(self.build([Event(**{**x.__dict__, "level": 4}) for x in k]).tabel("korvpall", "KML"))   # noored: tabelit pole

    def test_volleyball_table_is_flagged_untested_and_has_no_draw(self):
        evs = []
        i = 0
        for _ in range(2):
            for a in "ABCD":
                for b in "ABCD":
                    if a != b:
                        i += 1
                        evs.append(ev(4000 + i, a, b, "3-0" if a == "A" else "0-3" if b == "A" else "3-2", day=1 + i % 25, liiga="Meistriliiga", sport="vorkpall"))
        t = self.build(evs).tabel("vorkpall", "Meistriliiga")
        self.assertTrue(t["testimata"] and not t["viigiga"])
        self.assertEqual(t["rows"][0]["team"], "A")
        self.assertEqual(t["yhik"], "setti")
        self.assertTrue(all(r["x"] == 0 for r in t["rows"]))


class LiigaleheTabelTest(unittest.TestCase):
    def test_league_page_shows_table_with_disclaimers_and_youth_page_does_not(self):
        import tempfile
        from pathlib import Path
        import build
        from scrapers import config
        evs = []
        i = 0
        for league, level in (("Meistriliiga (naised)", 1), ("U-18 neiud", 4)):
            for _ in range(2):
                for a in "ABCD":
                    for b in "ABCD":
                        if a != b:
                            i += 1
                            evs.append(Event(**{**ev(5000 + i, a + league[:1], b + league[:1], "3-1", day=1 + i % 25, liiga=league, sport="vorkpall", level=level).__dict__,
                                                "start": datetime(2026, 11, 1 + i % 25, 18, tzinfo=TALLINN)}))
        out = Path(tempfile.mkdtemp())
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1},
               "geo": dict(config.load()["geo"], default="tallinn"), "source": config.load()["source"]}
        build.render(evs, cfg, date(2026, 11, 30), out)
        page = (out / "vorkpall" / "meistriliiga-naised" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Meie tabel", page)
        self.assertIn("ei ole ametlik tabel ega ennustus", page)
        self.assertIn("ei ole testitud", page)                                              # võrkpalli täpsustus
        self.assertIn("<table", page)
        youth = (out / "vorkpall" / "u-18-neiud" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Meie tabel", youth)


if __name__ == "__main__":
    unittest.main()
