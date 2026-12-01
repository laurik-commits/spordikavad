"""Kodueelis ala kaupa ja halli mõju kokkuvõte /analuus/ lehele."""
import unittest
from datetime import date, datetime, timedelta

from analuus import kodueelis as kd
from scrapers.model import TALLINN, new_event

_n = [0]


def ev(result, sport="jalgpall", league="Liiga", level=1, home="A", away="B"):
    _n[0] += 1
    d = date(2026, 4, 1) + timedelta(days=_n[0])
    return new_event(source="t", sport=sport, league=league, start=datetime(d.year, d.month, d.day, 18, 0, tzinfo=TALLINN), home=home, away=away,
                     venue="Hall", city="Tallinn", url="https://x.ee/", result=result, level=level)


NIMED = {"jalgpall": "Jalgpall", "korvpall": "Korvpall"}


class KodueelisTest(unittest.TestCase):
    def test_counts_effect_and_flags_small_samples(self):
        evs = [ev("2-0")] * 0 + [ev("2-0") for _ in range(6)] + [ev("0-1") for _ in range(3)] + [ev("1-1")]
        evs += [ev("80-70", sport="korvpall") for _ in range(2)]
        a = {r["sport"]: r for r in kd.alad(evs, NIMED)}
        j = a["jalgpall"]
        self.assertEqual((j["mange"], j["kodu_pct"], j["voor_pct"], j["viik_pct"], j["efekt_pp"]), (10, 60, 30, 10, 30.0))
        self.assertTrue(j["vahe"])                                  # alla 100 mängu: „andmeid vähe“
        self.assertLess(j["lo"], 30)
        self.assertGreater(j["hi"], 30)
        k = a["korvpall"]
        self.assertEqual((k["mange"], k["kodu_pct"], k["voor_pct"], k["viigiga"]), (2, 100, 0, False))

    def test_excludes_national_teams_cups_and_games_without_result(self):
        evs = [ev("2-0"), ev("2-0", level=5), ev("2-0", league="Eesti karikas"), ev("2-0", league="Karika finaal"), ev("")]
        self.assertEqual(kd.alad(evs, NIMED)[0]["mange"], 1)

    def test_large_sample_is_not_flagged(self):
        evs = [ev("1-0") for _ in range(60)] + [ev("0-1") for _ in range(60)]
        r = kd.alad(evs, NIMED)[0]
        self.assertFalse(r["vahe"])
        self.assertEqual(r["efekt_pp"], 0.0)
        self.assertLess(r["lo"], 0)
        self.assertGreater(r["hi"], 0)

    def test_hall_summary_counts_halls_outside_average(self):
        res = {"hallid": [{"n": 20, "lo": 5.0, "hi": 25.0}, {"n": 30, "lo": 20.0, "hi": 40.0}, {"n": 10, "lo": 50.0, "hi": 60.0}, {"n": 25, "lo": -5.0, "hi": 8.0}],
               "alus": {"kodumange": 75, "keskmine_efekt_pp": 11.4}}
        h = kd.hallid(res)
        self.assertEqual((h["n"], h["mangud"], h["keskmine"]), (3, 75, 11.4))
        self.assertEqual(h["lahkuvad"], 2)                          # 20–40 ja −5…8 ei sisalda keskmist; valim alla 15 on välja
        self.assertEqual(h["oodatud"], 0.2)


if __name__ == "__main__":
    unittest.main()
