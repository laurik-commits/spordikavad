"""„Võtan osa“ lehed ja lüliti: peidetud olek ei muuda ühtegi olemasolevat lehte, saidikaarti ega robots.txt-d; avalik olek lisab menüülingi ja saidikaardi kirje."""
import json
import re
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import build
from scrapers import config
from scrapers.model import new_event
from votan_osa import pages
from votan_osa.model import ParticipationEvent

TODAY = date(2026, 12, 2)


def pe(i, name, sport, start, **kw):
    base = dict(id=f"id{i}", sport=sport, name=name, start=start, end=None, location="", region="", distances=[], registration_deadline=None, fee_from=None,
                beginner_friendly=None, license_required=None, kids_events=None, url="https://korraldaja.ee/", source="s", links=[])
    base.update(kw)
    return ParticipationEvent(**base)


EVENTS = [
    pe(1, "Talvine jooks", "jooks", date(2026, 12, 12), location="Tallinn", region="Harjumaa", distances=["5 km", "10 km"], fee_from=12.0,
       registration_deadline=date(2026, 12, 5), beginner_friendly=True, license_required=False, kids_events=True, links=[{"label": "Jooksma.ee", "url": "https://www.jooksma.ee/x/"}]),
    pe(2, "Teadmata omadustega üritus", "orienteerumine", date(2026, 12, 20), location="Põlva maakond", region="Põlvamaa"),
    pe(3, "Neeruti Maraton", "suusatamine", date(2027, 1, 30), end=date(2027, 1, 31)),
]


def render(votan):
    out = Path(tempfile.mkdtemp())
    g = new_event(source="t", sport="korvpall", league="Liiga", start=datetime(2026, 12, 3, 19, 0, tzinfo=ZoneInfo("Europe/Tallinn")), home="A", away="B",
                  venue="Kalevi spordihall", city="Tallinn", url="https://x.ee/")
    cfg = {"site": {"days_ahead": 3, "base_url": "https://example.org/", "default_level": 1}, "geo": dict(config.load()["geo"], default="tallinn"),
           "source": config.load()["source"]}
    build.render([g], cfg, TODAY, out, votan=votan)
    return out


def norm(b: bytes) -> bytes:
    b = re.sub(rb"(?i)viimati uuendatud \d+\.\d+ kell \d\d:\d\d", b"", b)
    b = re.sub(rb"DTSTAMP:\S+", b"", b)                                       # iCal ajatempel
    return re.sub(rb'"generated": "[^"]*"', b"", b)                          # events.json ajatempel


def tree(out: Path, skip="votan-osa") -> dict[str, bytes]:
    return {str(p.relative_to(out)): norm(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not str(p.relative_to(out)).startswith(skip)}


class HiddenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.off = render(None)
        cls.hidden = render(("peidetud", EVENTS))
        cls.public = render(("avalik", EVENTS))

    def read(self, out, rel):
        return (out / rel).read_text(encoding="utf-8")

    def test_off_builds_nothing_new(self):
        self.assertFalse((self.off / "votan-osa").exists())
        idx = self.read(self.off, "index.html")
        self.assertIn('<li><a href="kalendrid/"><span>Kalendrid</span></a></li>\n          <li><a href="analuus/"><span>Analüüs</span></a></li>', idx)   # menüü rida täpselt nagu enne (ei kao reavahetust)
        self.assertNotIn("votan-osa", self.read(self.off, "sitemap.xml"))

    def test_hidden_changes_no_existing_file_byte_for_byte(self):
        a, b = tree(self.off), tree(self.hidden)
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            self.assertEqual(a[k], b[k], k)             # ükski olemasolev leht, sitemap, robots.txt, menüü ega JSON ei muutu
        self.assertEqual(self.read(self.hidden, "robots.txt"), self.read(self.off, "robots.txt"))

    def test_hidden_pages_exist_are_noindex_and_not_linked(self):
        self.assertTrue((self.hidden / "votan-osa" / "index.html").exists())
        page = self.read(self.hidden, "votan-osa/index.html")
        self.assertIn('<meta name="robots" content="noindex, nofollow">', page)
        self.assertNotIn("votan-osa", self.read(self.hidden, "sitemap.xml"))
        for p in self.hidden.rglob("*"):
            if p.is_file() and p.suffix in (".html", ".json", ".xml", ".txt", ".js") and "votan-osa" not in str(p.relative_to(self.hidden)):
                self.assertNotIn("votan-osa", p.read_text(encoding="utf-8", errors="ignore"), str(p))
        for e in EVENTS:
            ev = self.read(self.hidden, f"votan-osa/{e.id}/index.html")
            self.assertIn("noindex", ev)

    def test_list_content_filters_deadline_and_intro(self):
        page = self.read(self.hidden, "votan-osa/index.html")
        self.assertIn("Valik Eesti harrastusspordiüritustest. Täpne info ja registreerimine korraldaja lehel.", page)
        self.assertIn("Detsember 2026", page)
        self.assertIn("Jaanuar 2027", page)
        self.assertIn("Nädal 50", page)
        self.assertIn("5 km, 10 km", page)
        self.assertIn("12 € alates", page)
        self.assertIn("Registreerimine kuni 5.12.2026", page)
        self.assertIn("vo-deadline soon", page)                # tähtaeg 3 päeva pärast: esile
        known = re.search(r'data-sport="jooks"[^>]*data-beginner="1" data-license="0" data-kids="1"', page)
        unknown = re.search(r'data-sport="orienteerumine"[^>]*data-beginner="" data-license="" data-kids=""', page)
        self.assertTrue(known and unknown)                     # teadmata väärtus on tühi: filtrist välja, mitte „ei“
        for fid in ("vo-sport", "vo-region", "vo-beginner", "vo-license", "vo-kids"):
            self.assertIn(f'id="{fid}"', page)
        self.assertTrue((self.hidden / "votan-osa" / "votan_osa.js").exists())
        self.assertTrue((self.hidden / "votan-osa" / "votan_osa.css").exists())

    def test_event_page_has_facts_links_and_schema(self):
        page = self.read(self.hidden, "votan-osa/id1/index.html")
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))
        self.assertEqual((ld["@type"], ld["name"], ld["startDate"]), ("SportsEvent", "Talvine jooks", "2026-12-12"))
        self.assertEqual(ld["offers"]["lowPrice"], 12.0)
        self.assertIn("5 km, 10 km", page)
        self.assertIn("Sobib algajale:</strong> jah", page)
        self.assertIn("https://korraldaja.ee/", page)
        self.assertIn("Jooksma.ee", page)
        other = self.read(self.hidden, "votan-osa/id2/index.html")
        self.assertNotIn("Sobib algajale", other)               # teadmata omadust ei näidata
        self.assertNotIn("Litsents", other)
        self.assertEqual(json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', self.read(self.hidden, "votan-osa/id3/index.html"), re.S).group(1))["endDate"], "2027-01-31")

    def test_public_state_adds_menu_link_sitemap_entry_and_indexable_list(self):
        self.assertIn('href="votan-osa/"', self.read(self.public, "index.html"))
        self.assertIn("<loc>https://example.org/votan-osa/</loc>", self.read(self.public, "sitemap.xml"))
        self.assertNotIn("noindex", self.read(self.public, "votan-osa/index.html"))
        self.assertIn("noindex", self.read(self.public, "votan-osa/id1/index.html"))      # ürituste lehed praegu noindex
        self.assertNotIn("id1", self.read(self.public, "sitemap.xml"))


class GroupsTest(unittest.TestCase):
    def test_groups_by_month_and_iso_week(self):
        g = pages.groups(EVENTS, TODAY)
        self.assertEqual([m["title"] for m in g], ["Detsember 2026", "Jaanuar 2027"])
        self.assertEqual(g[0]["weeks"][0]["title"], "Nädal 50 · 7.–13. detsember")


if __name__ == "__main__":
    unittest.main()
