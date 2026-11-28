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


if __name__ == "__main__":
    unittest.main()
