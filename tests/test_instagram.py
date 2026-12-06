"""Instagrami karussell: slaidide arv ja mõõtmed, caption, künnis, jagamine, täpitähed, mitteindekseeritud avaldamine."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

import build
import instagram
from scrapers.model import Event

TALLINN = ZoneInfo("Europe/Tallinn")
MONDAY = date(2026, 11, 30)
SPORTS = {"korvpall": "Korvpall", "vorkpall": "Võrkpall", "jalgpall": "Jalgpall"}
COLORS = {"korvpall": "#6b7280", "vorkpall": "#6a1b9a", "jalgpall": "#2e7d32"}


def ev(i, day, hour=19, sport="korvpall", city="Tallinn", level=1, home="Kalev", away="Rapla", **kw):
    return Event(id=f"e{i}", sport=sport, league="Meistriliiga", start=datetime(2026, 12, day, hour, 0, tzinfo=TALLINN), home=home, away=away,
                 venue="Kalevi spordihall", city=city, url="https://x.ee/", source="x", level=level, **kw)


def sample(n_per_day=(2, 3, 0, 1, 0, 2, 0)):
    out, i = [], 0
    for d, n in enumerate(n_per_day):
        for k in range(n):
            i += 1
            out.append(ev(i, 1 + d, 17 + k, sport=["korvpall", "vorkpall", "jalgpall"][k % 3]))
    return out


class InstagramTest(unittest.TestCase):
    def test_carousel_counts_sizes_and_caption(self):
        res = instagram.koosta(sample(), MONDAY, sports=SPORTS, colors=COLORS)
        self.assertEqual(res["count"], 8)
        kinds = [s["kind"] for s in res["slides"]]
        self.assertEqual(kinds, ["cover", "day", "day", "day", "day", "outro"])      # ainult päevad, millel on mänge
        with tempfile.TemporaryDirectory() as t:
            files = instagram.kirjuta(res, Path(t))
            pngs = [f for f in files if f.suffix == ".png"]
            self.assertEqual(len(pngs), 6)
            for p in pngs:
                with Image.open(p) as im:
                    self.assertEqual(im.size, (1080, 1350))
            cap = (Path(t) / "caption.txt").read_text(encoding="utf-8")
        self.assertIn("elakaasa.ee", cap)
        self.assertLessEqual(len(cap.split("\n\n")[0].splitlines()), 4)
        tags = cap.split("\n\n")[1].split()
        self.assertTrue(1 <= len(tags) <= 10 and all(x.startswith("#") for x in tags))

    def test_under_three_games_makes_nothing(self):
        self.assertIsNone(instagram.koosta(sample((1, 1, 0, 0, 0, 0, 0)), MONDAY, sports=SPORTS, colors=COLORS))

    def test_only_tallinn_visible_levels_and_the_week(self):
        evs = sample() + [ev(90, 2, city="Tartu"), ev(91, 2, level=3), ev(92, 2, level=4), ev(93, 8)]   # 8. dets on järgmine nädal
        self.assertEqual(instagram.koosta(evs, MONDAY, sports=SPORTS, colors=COLORS)["count"], 8)

    def test_busy_day_is_split_over_slides(self):
        res = instagram.koosta([ev(i, 2, 8 + i) for i in range(9)], MONDAY, sports=SPORTS, colors=COLORS)
        days = [s for s in res["slides"] if s["kind"] == "day"]
        self.assertEqual([s["part"] for s in days], [(1, 2), (2, 2)])
        self.assertEqual(sum(len(s["rows"]) for s in days), 9)

    def test_overflow_keeps_one_slide_per_day_with_more_note(self):
        evs = [ev(10 * d + i, d, 8 + i) for d in range(1, 8) for i in range(9)]       # 7 päeva × 9 mängu: ei mahu 10 slaidi sisse
        res = instagram.koosta(evs, MONDAY, sports=SPORTS, colors=COLORS)
        self.assertLessEqual(len(res["slides"]), instagram.MAX_SLIDES)
        days = [s for s in res["slides"] if s["kind"] == "day"]
        self.assertTrue(all(len(s["rows"]) == 7 and s["more"] == 2 for s in days))
        instagram.renderda(days[0])   # joonistub ka „+N mängu veel“ real

    def test_long_names_and_diacritics_render(self):
        e = ev(1, 2, home="Õismäe Ülikooli Šampionide Žürii Spordiklubi", away="Käsipalliklubi Ööbik/Jõgeva Lõunakeskus Tallinn")
        res = instagram.koosta([e, ev(2, 2), ev(3, 3)], MONDAY, sports=SPORTS, colors=COLORS)
        for s in res["slides"]:
            self.assertEqual(Image.open(__import__("io").BytesIO(instagram.renderda(s))).size, (1080, 1350))

    def test_font_has_estonian_letters(self):
        """Iga täpitäht peab olema fondis päris glüüf, mitte puuduva märgi kast."""
        from PIL import ImageFont
        for weight in ("Regular", "Medium", "SemiBold", "Bold"):
            font = ImageFont.truetype(str(instagram.FONTS / f"Inter-{weight}.otf"), 64)
            missing = bytes(font.getmask("\ue000"))      # puuduva märgi kuju
            for ch in "õäöüšžÕÄÖÜŠŽ":
                self.assertNotEqual(bytes(font.getmask(ch)), missing, f"{weight}: {ch}")
        self.assertTrue((instagram.FONTS / "LICENSE.txt").exists())

    def test_published_noindex_not_in_sitemap_and_disallowed(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            weeks = instagram.avalda(sample(), date(2026, 11, 29), out, sports=SPORTS, colors=COLORS)
            self.assertEqual(weeks, ["2026-W49", "2026-W49-eesti"])   # Tallinn + kogu Eesti valik
            page = (out / "instagram" / "2026-W49" / "index.html").read_text(encoding="utf-8")
            self.assertIn("noindex", page)
            for rel in ("slaid-01.png", "caption.txt", "karussell-2026-W49.zip"):
                self.assertTrue((out / "instagram" / "2026-W49" / rel).exists(), rel)
            self.assertIn("noindex", (out / "instagram" / "index.html").read_text(encoding="utf-8"))
            eesti = (out / "instagram" / "2026-W49-eesti" / "caption.txt").read_text(encoding="utf-8")
            self.assertIn("Nädala mängud Eestis", eesti)

    def test_robots_disallows_and_site_does_not_link(self):
        src = (Path(build.__file__).read_text(encoding="utf-8"))
        self.assertIn("Disallow: /instagram/", src)
        for tpl in Path(build.__file__).parent.joinpath("site").glob("*.html"):
            self.assertNotIn("instagram", tpl.read_text(encoding="utf-8").lower().replace("instagram.com", ""), tpl.name)

    def test_week_helpers(self):
        self.assertEqual(instagram.week_id(MONDAY), "2026-W49")
        self.assertEqual(instagram.next_monday(date(2026, 11, 30)), MONDAY)
        self.assertEqual(instagram.next_monday(date(2026, 11, 29)), MONDAY)
        self.assertEqual(instagram.date_range(MONDAY), "30. nov – 6. dets")
        self.assertEqual(instagram.date_range(date(2026, 12, 7)), "7.–13. detsember")


if __name__ == "__main__":
    unittest.main()


class EestiValikTest(unittest.TestCase):
    class Overview:
        def __init__(self, recs):
            self.recs = recs

    class R:
        def __init__(self, pr, n=5, ennusta=True, t=None):
            self.pr, self.mange_enne, self.ennusta, self.t = pr, (n, n), ennusta, t

    def test_valik_tipp_koondis_ja_tasavaegsed_esiliigad(self):
        mon = date(2026, 12, 7)
        events = [ev("a", 8, level=1, city="Tartu"), ev("b", 8, level=5, city="Pärnu"),
                  ev("c", 9, level=2), ev("d", 9, level=2), ev("e", 10, level=2),
                  ev("f", 10, level=2), ev("g", 10, level=4), ev("h", 20, level=1)]
        R = self.R
        ov = self.Overview({"ec": R((0.45, 0.1, 0.45)), "ed": R((0.8, 0.05, 0.15)), "ee": R((0.5, 0, 0.5), n=2), "ef": R((0.5, 0, 0.5), ennusta=False)})
        ids = [e.id for e in instagram.eesti_valik(events, ov, mon)]
        self.assertEqual(ids, ["ea", "eb", "ec"])   # d pole tasavägine, e liiga vähe mänge, f ennustus pole lubatud, g noored, h teine nädal

    def test_eesti_karussell_ja_caption(self):
        mon = date(2026, 12, 7)
        games = [ev(i, 8 + i % 3, city="Tartu") for i in range(4)]
        res = instagram.koosta(games, mon, sports={"korvpall": "Korvpall"}, colors={"korvpall": "#c2410c"}, city="Eesti", games=games, title="Nädala tipumängud")
        self.assertEqual(res["slides"][0]["title"], "Nädala tipumängud")
        self.assertIn("Nädala mängud Eestis", res["caption"])
        self.assertIn("kihlveo nõuanne", res["caption"])
        self.assertIn("#eesti", res["caption"])
