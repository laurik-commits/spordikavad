"""Varjatud eelvaade ("Võtan osa" arendus): noindex kõigil lehtedel, robots keelab, saidikaarti pole; funktsioonilüliti on avalikus ehituses väljas."""
import tempfile
import tomllib
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import build
import eelvaade
from scrapers import config
from scrapers.model import new_event

ROOT = Path(__file__).resolve().parent.parent


class EelvaadeTest(unittest.TestCase):
    def test_feature_flag_is_off_in_public_config(self):
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        self.assertIn(cfg["features"]["votan_osa"], ("off", "peidetud"))   # „avalik“ ainult omaniku loal

    def test_html_gets_noindex_and_old_robots_meta_is_replaced(self):
        html = '<!doctype html><html><head>\n<meta charset="utf-8">\n<meta name="robots" content="index, follow">\n<title>x</title></head><body></body></html>'
        out = eelvaade.peida_html(html)
        self.assertEqual(out.count('name="robots"'), 1)
        self.assertIn('<meta name="robots" content="noindex, nofollow">', out)
        self.assertNotIn("index, follow", out)
        self.assertTrue(eelvaade.peida_html("<p>ilma headita</p>").startswith(eelvaade.META))

    def test_built_site_becomes_invisible_to_search_engines(self):
        out = Path(tempfile.mkdtemp())
        g = new_event(source="t", sport="korvpall", league="Liiga", start=datetime(2026, 12, 2, 19, 0, tzinfo=ZoneInfo("Europe/Tallinn")), home="A", away="B",
                      venue="Kalevi spordihall", city="Tallinn", url="https://x.ee/")
        cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1}, "geo": dict(config.load()["geo"], default="tallinn"),
               "source": config.load()["source"]}
        build.render([g], cfg, date(2026, 12, 1), out)
        self.assertTrue((out / "sitemap.xml").exists())
        n = eelvaade.tee_peidetuks(out)
        self.assertGreater(n, 10)
        pages = list(out.rglob("*.html"))
        self.assertEqual(len(pages), n)
        for p in pages:
            text = p.read_text(encoding="utf-8")
            self.assertEqual(text.count('name="robots"'), 1, p)
            self.assertIn('content="noindex, nofollow"', text, p)
        self.assertFalse((out / "sitemap.xml").exists())
        self.assertEqual((out / "robots.txt").read_text(encoding="utf-8"), "User-agent: *\nDisallow: /\n")
        self.assertIn("X-Robots-Tag: noindex, nofollow", (out / "_headers").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
