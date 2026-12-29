import unittest
from datetime import date, datetime

from analuus import voistlusinfo
from scrapers.model import TALLINN, Event


def ev(time_tbc=True):
    return Event(id="j1", sport="voitlusspordid", league="Judo", level=4, start=datetime(2027, 1, 16, tzinfo=TALLINN), time_tbc=time_tbc,
                 home="Eesti Meistrivõistlused U18 ja Täiskasvanud", away="", venue="Rapla Sadolin Spordihoone", city="Rapla",
                 url="https://judo.ee/", source="voitlusspordid_judo")


class Voistlusinfo(unittest.TestCase):
    def test_fail_ja_judo(self):
        kirjed = voistlusinfo.load()
        uus, n = voistlusinfo.rakenda_kellaaeg([ev()], kirjed)
        self.assertEqual(n, 1)
        self.assertEqual((uus[0].start.hour, uus[0].start.minute, uus[0].time_tbc), (11, 0, False))
        self.assertEqual(uus[0].id, "j1")
        u = voistlusinfo.Voistlusinfo(kirjed).for_game(uus[0], date(2027, 1, 10))
        self.assertIn("Kaaluklassid", [o["title"] for o in u["enne"]])
        self.assertIsNone(voistlusinfo.Voistlusinfo(kirjed).for_game(uus[0], date(2027, 1, 17)))   # pärast võistlust mitte

    def test_kellaajaga_ei_muuda(self):
        _, n = voistlusinfo.rakenda_kellaaeg([ev(time_tbc=False)], voistlusinfo.load())
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main()
