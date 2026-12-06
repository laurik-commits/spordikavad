"""„Võtan osa“ alade register (votan_osa_alad.toml): rühmad, värvid, ala → rühm, leht."""

import re
import tempfile
import unittest
from pathlib import Path

from votan_osa import model

ALGSED = {"orienteerumine", "jooks", "suusatamine", "rattasport", "ujumine", "sulgpall", "tennis", "aerutamine"}
OK = '''[[grupp]]
key = "a"
name = "A"
color = "#112233"

[[ala]]
key = "x"
name = "X"
grupp = "a"
'''


def lum(h):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


class RegisterTest(unittest.TestCase):
    def test_existing_sports_kept_and_grouped(self):
        self.assertTrue(ALGSED <= set(model.SPORTS))
        for k in model.SPORTS:
            self.assertIn(model.SPORT_GROUP[k], model.GROUPS, k)
        self.assertEqual(len(model.SPORTS), len(model.SPORT_GROUP))

    def test_group_colors_have_readable_white_text(self):
        for k, g in model.GROUPS.items():
            with self.subTest(group=k):
                self.assertGreaterEqual(1.05 / (lum(g["color"]) + 0.05), 4.5, g["color"])

    def test_group_colors_are_distinct(self):
        colors = [g["color"].lower() for g in model.GROUPS.values()]
        self.assertEqual(len(colors), len(set(colors)))

    def test_validation(self):
        def load(text):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "a.toml"
                p.write_text(text, encoding="utf-8")
                return model.load_register(p)
        self.assertEqual(load(OK)[0], {"x": "X"})
        for bad in (OK.replace('#112233', 'red'), OK.replace('key = "x"', 'key = "X y"'), OK.replace('grupp = "a"', 'grupp = "b"'),
                    OK + '\n[[ala]]\nkey = "x"\nname = "Y"\ngrupp = "a"\n', OK + '\n[[grupp]]\nkey = "a"\nname = "B"\ncolor = "#445566"\n'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                load(bad)

    def test_page_has_group_css_and_grouped_filter(self):
        from votan_osa.collect import offline
        from votan_osa import pages
        from datetime import date
        events = offline(date(2026, 12, 1))
        self.assertTrue(events)
        self.assertTrue(all(model.SPORT_GROUP.get(e.sport) for e in events), "ürituse ala puudub registrist")
        row = pages.row(events[0], date(2026, 12, 1))
        self.assertEqual(row["group"], model.SPORT_GROUP[events[0].sport])


if __name__ == "__main__":
    unittest.main()
