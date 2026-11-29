"""iCal (.ics) voogude test: vorming, ajavöönd, täispäevased sündmused, stabiilsed UID-d, ehituse väljund."""
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import ics
from scrapers.model import Event

TALLINN = ZoneInfo("Europe/Tallinn")
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def ev(**kw):
    base = dict(id="abc123", sport="vorkpall", league="Meistriliiga", start=datetime(2026, 12, 5, 18, 0, tzinfo=TALLINN),
                home="Pärnu, VK", away="Tartu; Bigbank", venue="Pärnu Rannahall", city="Pärnu", url="https://allikas.ee/m/1", source="x")
    base.update(kw)
    return Event(**base)


def lines(e, **kw):
    return ics.vevent(e, base_url="https://elakaasa.ee/", sport_name="Võrkpall", dtstamp=NOW, **kw)


class IcsTest(unittest.TestCase):
    def test_escape_and_fold(self):
        self.assertEqual(ics.esc("a,b;c\\d\ne"), "a\\,b\;c\\\\d\\ne")
        for part in ics.fold("X:" + "õ" * 100).split("\r\n"):
            self.assertLessEqual(len(part.encode()), 75)
        self.assertEqual(ics.fold("X:" + "õ" * 100).replace("\r\n ", ""), "X:" + "õ" * 100)

    def test_utc_handles_dst(self):
        self.assertEqual(ics.utc(datetime(2026, 12, 5, 18, 0, tzinfo=TALLINN)), "20261205T160000Z")  # talv UTC+2
        self.assertEqual(ics.utc(datetime(2026, 7, 5, 18, 0, tzinfo=TALLINN)), "20260705T150000Z")  # suvi UTC+3

    def test_timed_event_has_uid_and_source(self):
        text = "\r\n".join(lines(ev()))
        self.assertIn("UID:abc123@elakaasa.ee", text)
        self.assertIn("DTSTART:20261205T160000Z", text)
        self.assertIn("https://allikas.ee/m/1", text.replace("\r\n ", ""))
        self.assertIn("https://elakaasa.ee/m/abc123/", text.replace("\r\n ", ""))
        self.assertNotIn("GEO:", text)  # koordinaat ainult täpsele kohale

    def test_tbc_and_multiday_are_all_day(self):
        tbc = "\r\n".join(lines(ev(time_tbc=True)))
        self.assertIn("DTSTART;VALUE=DATE:20261205", tbc)
        self.assertIn("DTEND;VALUE=DATE:20261206", tbc)
        multi = "\r\n".join(lines(ev(end="2026-12-07", time_tbc=True)))
        self.assertIn("DTEND;VALUE=DATE:20261208", multi)

    def test_geo_only_when_given(self):
        self.assertIn("GEO:58.10000;24.50000", "\r\n".join(lines(ev(), geo=lambda e: (58.1, 24.5))))

    def test_seq_changes_sequence(self):
        self.assertIn("SEQUENCE:3", "\r\n".join(lines(ev(), seq=3)))

    def test_calendar_is_crlf_and_balanced(self):
        text = ics.calendar("Test", [ev()], base_url="https://elakaasa.ee/", sports={"vorkpall": "Võrkpall"}, dtstamp=NOW)
        self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertTrue(text.endswith("END:VCALENDAR\r\n"))
        self.assertEqual(text.count("BEGIN:VEVENT"), text.count("END:VEVENT"))
        self.assertNotIn("\n", text.replace("\r\n", ""))

    def test_webcal(self):
        self.assertEqual(ics.webcal("https://elakaasa.ee/"), "webcal://elakaasa.ee/")


class IcsBuildTest(unittest.TestCase):
    """Kasutab kohalikku ehitust (`python build.py --offline`), kui dist/ on olemas."""

    dist = Path(__file__).resolve().parent.parent / "dist"

    def test_build_output(self):
        if not (self.dist / "kalendrid" / "index.html").exists():
            self.skipTest("dist/ puudub")
        feeds = list((self.dist / "ics").rglob("*.ics"))
        self.assertTrue(feeds)
        for f in feeds[:50]:
            b = f.read_bytes()
            self.assertEqual(b.count(b"\n"), b.count(b"\r\n"), f)
            self.assertTrue(all(len(x) <= 75 for x in b.split(b"\r\n")), f)
        self.assertIn("kalendrid/", (self.dist / "sitemap.xml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
