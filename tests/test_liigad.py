"""Liigade ülevaate leht /liigad/ ja kalendri rea link mängu lehele."""
import re
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import build
from scrapers import config
from scrapers.model import TALLINN, new_event


class LiigadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp())
        evs = []
        for i in range(12):
            d = date(2026, 11, 20) + timedelta(days=i % 4)
            evs.append(new_event(source="t", sport="vorkpall", league="Meistriliiga (naised)", start=datetime(d.year, d.month, d.day, 18, 0, tzinfo=TALLINN),
                                 home=f"K{i % 4}", away=f"V{i % 3}", venue="Kalevi spordihall", city="Tallinn", url="https://example.org/a", level=1))
        evs.append(new_event(source="t", sport="jalgpall", league="Premium liiga", start=datetime(2026, 11, 22, 18, 0, tzinfo=TALLINN), home="Flora",
                             away="Kalju", venue="Kalevi keskstaadioni kunstmuruväljak", city="Tallinn", url="https://example.org/b", level=1))
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1},
               "geo": dict(config.load()["geo"], default="tallinn"), "source": config.load()["source"]}
        build.render(evs, cfg, date(2026, 11, 20), cls.out)

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_page_lists_sports_and_leagues_with_working_links(self):
        page = self.read("liigad/index.html")
        self.assertIn("Meistriliiga (naised)", page)
        self.assertIn("Premium liiga", page)
        for href in re.findall(r'href="([^"#?]+)"', page):
            if href.startswith(("http", "mailto:")):
                continue
            self.assertTrue((self.out / "liigad" / href).exists(), href)

    def test_page_in_sitemap_and_menu(self):
        self.assertIn("<loc>https://example.org/liigad/</loc>", self.read("sitemap.xml"))
        self.assertIn('<a href="liigad/"><span>Liigad</span></a>', self.read("index.html"))

    def test_calendar_row_opens_game_page_not_the_source(self):
        day = self.read("index.html")
        rows = day.split('<ol class="games">')[1].split("</ol>")[0]
        self.assertRegex(rows, r'<a href="m/[0-9a-f]+/">')
        self.assertNotIn('href="https://example.org/a"', rows)
        js = self.read("kalender.js")
        self.assertIn('body.dataset.root + "m/"', js)           # kuu- ja nädalavaate read viivad samuti mängu lehele

    def test_reserved_folder_name(self):
        from scrapers.model import SPORTS
        self.assertNotIn("liigad", SPORTS)


class MeeskonnaLehtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp())
        evs = []
        for i in range(8):
            d = date(2026, 11, 1) + timedelta(days=i * 4)       # pooled möödunud, pooled tulevased (täna 2026-11-20)
            res = "3-1" if i < 4 else ""
            evs.append(new_event(source="t", sport="vorkpall", league="Meistriliiga (naised)", start=datetime(d.year, d.month, d.day, 18, 0, tzinfo=TALLINN),
                                 home="Tiim A" if i % 2 == 0 else "Tiim B", away="Tiim B" if i % 2 == 0 else "Tiim A", venue="Kalevi spordihall", city="Tallinn",
                                 url="https://example.org/a", level=1, result=res))
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1},
               "geo": dict(config.load()["geo"], default="tallinn"), "source": config.load()["source"]}
        build.render(evs, cfg, date(2026, 11, 20), cls.out)

    def read(self, rel):
        return (self.out / rel).read_text(encoding="utf-8")

    def test_team_page_has_record_form_games_and_working_links(self):
        page = self.read("meeskond/vorkpall/tiim-a/index.html")
        self.assertIn("Tiim A", page)
        self.assertIn("Hooaeg 2026/2027", page)
        self.assertIn("Eelseisvad mängud", page)
        self.assertIn("Viimased tulemused", page)
        self.assertIn("class=\"d dV\"", page)                          # vorm täppidena
        self.assertIn("ei ole ametlik reiting ega ennustus", page)       # tugevusnumber on lubatud alal, märkusega
        p = self.out / "meeskond" / "vorkpall" / "tiim-a" / "index.html"
        for href in re.findall(r'(?:href|src)="([^"#?]+)"', page):
            if href.startswith(("http", "mailto:", "webcal:")):
                continue
            self.assertTrue((p.parent / href).exists(), href)

    def test_game_page_links_to_both_teams_and_league(self):
        game = next((self.out / "m").glob("*/index.html"))
        page = game.read_text(encoding="utf-8")
        self.assertIn('href="../../meeskond/vorkpall/tiim-a/"', page)
        self.assertIn('href="../../meeskond/vorkpall/tiim-b/"', page)
        self.assertIn('class="crumbs"', page)
        self.assertIn('href="../../vorkpall/meistriliiga-naised/"', page)   # Ala › Liiga

    def test_only_teams_with_upcoming_games_in_sitemap_and_indexable(self):
        self.assertIn("<loc>https://example.org/meeskond/vorkpall/tiim-a/</loc>", self.read("sitemap.xml"))
        self.assertNotIn("noindex", self.read("meeskond/vorkpall/tiim-a/index.html"))

    def test_league_table_links_team_names(self):
        page = self.read("vorkpall/meistriliiga-naised/index.html")
        self.assertIn('<a href="../../meeskond/vorkpall/tiim-a/">Tiim A</a>', page)

    def test_reserved_folder_name(self):
        from scrapers.model import SPORTS
        self.assertNotIn("meeskond", SPORTS)


if __name__ == "__main__":
    unittest.main()
