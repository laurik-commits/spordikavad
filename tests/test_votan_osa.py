"""„Võtan osa“: allikate adapterid fixture'idega, liitmine, mudel, lehed ja lüliti."""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import build
import votan_osa
from scrapers import config
from scrapers.geo import Geo
from votan_osa import collect, ekjl, estoloppet, jooksma, okalender, osport, pages
from votan_osa.model import ParticipationEvent, make_id
from votan_osa.util import county_from_text, distances_from_text, merge, norm_distance

FIX = Path(__file__).parent / "fixtures" / "votan_osa"
TODAY = date(2026, 12, 2)
GEO = Geo(config.load())


def fx(name):
    return (FIX / name).read_text(encoding="utf-8")


def pe(**kw):
    base = dict(id="x", sport="jooks", name="Test", start=date(2027, 1, 1), end=None, location="", region="", distances=[], registration_deadline=None,
                fee_from=None, beginner_friendly=None, license_required=None, kids_events=None, url="https://x.ee/", source="s", links=[])
    base.update(kw)
    return ParticipationEvent(**base)


class OKalenderTest(unittest.TestCase):
    def setUp(self):
        self.ev = okalender.parse(fx("okalender_nimekiri.html"), TODAY, GEO)

    def test_parses_estonian_upcoming_events_only(self):
        names = [e.name for e in self.ev]
        self.assertIn("PopUp Meremõisa", names)
        self.assertIn("Eesti MV SO lühirada", names)
        self.assertNotIn("Rajamäe püsirada", names)        # püsirada ei ole sündmus
        self.assertNotIn("Möödunud sprint", names)          # minevik
        self.assertFalse([n for n in names if "FISU" in n])  # välismaa (CHN)
        self.assertTrue(all(e.sport == "orienteerumine" for e in self.ev))

    def test_dates_multiday_county_and_unknown_fields(self):
        by = {e.name: e for e in self.ev}
        s = by["SISEO-20"]
        self.assertEqual((s.start, s.end), (date(2027, 1, 16), date(2027, 1, 17)))
        self.assertEqual(by["Eesti MV SO lühirada"].region, "Põlvamaa")          # „Põlva maakond“
        e = by["PopUp Meremõisa"]
        self.assertTrue(e.url.endswith("view=voistlus&id=12399"))
        self.assertEqual((e.distances, e.registration_deadline, e.fee_from, e.beginner_friendly, e.license_required, e.kids_events), ([], None, None, None, None, None))


class OsportTest(unittest.TestCase):
    def test_list_and_classification(self):
        ev = osport.parse_list(fx("osport_calendar_2026.html"), 2026, date(2026, 1, 1), GEO)
        by = {e.name: e for e in ev}
        self.assertEqual(len(ev), 5)
        self.assertEqual(by["Enefit tandemtrepijooks"].sport, "jooks")
        self.assertEqual(by["Sisesuund 2026 1. etapp"].sport, "orienteerumine")
        self.assertEqual(osport.classify("Linnaorienteerumise Jõulujooks 2026", date(2026, 12, 20)), "orienteerumine")
        self.assertEqual(by["EMV suusaorienteerumise lühirajal"].sport, "orienteerumine")    # suusaorienteerumine ei ole suusatamine
        self.assertEqual(by["Enefit tandemtrepijooks"].start, date(2026, 2, 9))
        self.assertTrue(by["Enefit tandemtrepijooks"].url.startswith("https://osport.ee/Calendar/Event/"))

    def test_event_page_deadline_fee_and_register_link(self):
        d = osport.parse_event(fx("osport_event.html"))
        self.assertEqual(d["registration_deadline"], date(2027, 1, 10))        # viimane tähtaeg
        self.assertEqual(d["fee_from"], 7.0)                                    # väikseim esimese taseme hind, renditasu ei loeta
        self.assertEqual(d["register_url"], "https://osport.ee/Calendar/Entry/19416")

    def test_detail_budget_and_cache(self):
        class F:
            def __init__(self): self.urls = []
            def get(self, url):
                self.urls.append(url)
                return fx("osport_calendar_2026.html") if "?year=" in url else fx("osport_event.html")
        f = F()
        fetched: dict = {}
        events = osport.fetch(f, date(2026, 1, 1), GEO, {}, fetched)
        details = [u for u in f.urls if "/Event/" in u]
        self.assertTrue(0 < len(details) <= osport.DETAIL_BUDGET)
        self.assertEqual(len(fetched), len(details))
        f2 = F()
        osport.fetch(f2, date(2026, 1, 2), GEO, {e.id: e for e in events}, fetched)       # sama päev + 1: vahemälu värske, uusi lehti ei loeta
        self.assertFalse([u for u in f2.urls if "/Event/" in u])


class EstoloppetTest(unittest.TestCase):
    def test_series(self):
        ev = estoloppet.parse(fx("estoloppet.html"), TODAY, GEO)
        self.assertEqual([e.name for e in ev][:2], ["27. Neeruti Maraton", "49. Alutaguse Maraton"])
        self.assertEqual(ev[0].start, date(2027, 1, 30))
        self.assertEqual((ev[1].start, ev[1].end), (date(2027, 2, 6), date(2027, 2, 7)))
        self.assertEqual(ev[0].links[0]["url"], "https://iseteenindus.estoloppet.ee?g=51")
        self.assertTrue(all(e.sport == "suusatamine" and e.region == "" and e.distances == [] for e in ev))   # asukohta ega distantse ei arvata


class EkjlTest(unittest.TestCase):
    def test_running_events_from_collected_games(self):
        from scrapers.model import new_event
        mk = lambda name, league="Kohalikud võistlused", src="kergejoustik_ekjl", day=15: new_event(     # noqa: E731
            source=src, sport="kergejoustik", league=league, start=datetime(2027, 5, day, 12, 0), home=name, away="", venue="", city="Tallinn", url="https://ekjl.ee/x")
        ev = ekjl.from_events([mk("LHV Maijooks: poolmaraton 21,1 km"), mk("Eesti murdmaajooksu meistrivõistlused 2027"), mk("Kõrgushüpe"),
                               mk("Noorte jooks", league="Noorte võistlused"), mk("Teine jooks", src="muu")], TODAY, GEO)
        self.assertEqual([e.name for e in ev], ["LHV Maijooks: poolmaraton 21,1 km"])
        self.assertEqual(ev[0].distances, ["21,1 km"])
        self.assertEqual(ev[0].region, "Harjumaa")


class JooksmaTest(unittest.TestCase):
    def test_race_facts_only(self):
        e = jooksma.parse_race(fx("jooksma_race.html"), "winter_run_2027_talvine_jooks_narva_joesuus")
        self.assertEqual((e.name, e.region, e.fee_from), ("Winter Run 2027", "Ida-Virumaa", 5.0))
        self.assertEqual(e.distances, ["7 km", "3,5 km", "300 m"])
        self.assertEqual(e.url, "https://www.winterfest.ee/et/winter-run/")          # link korraldajale
        self.assertEqual(e.links[0]["label"], "Jooksma.ee")                           # viide allikale
        self.assertEqual((e.beginner_friendly, e.license_required, e.kids_events), (None, None, None))
        self.assertNotIn("x", json.dumps(e.to_dict()).replace("x.ee", ""))           # kirjeldust ega pilte ei võeta (fixture'i kirjeldus on „x“)

    def test_fetch_uses_sitemap_budget_and_remembers_dates(self):
        class F:
            def __init__(self): self.urls = []
            def get(self, url):
                self.urls.append(url)
                return fx("jooksma_sitemap.xml") if url.endswith("sitemap.xml") else fx("jooksma_race.html")
        meta: dict = {}
        f = F()
        ev = jooksma.fetch(f, date(2026, 12, 2), GEO, {}, meta)
        self.assertEqual(len(ev), 2)                        # kaks slugi; samad fixture'i andmed
        self.assertEqual(set(meta), {"omega_kiirus", "winter_run_2027_talvine_jooks_narva_joesuus"})
        f2 = F()
        jooksma.fetch(f2, date(2026, 12, 3), GEO, {e.id: e for e in ev}, meta)
        self.assertEqual(f2.urls, [jooksma.SITEMAP])        # vahemälus: lehti ei loeta uuesti


class UtilTest(unittest.TestCase):
    def test_distances_county_and_merge(self):
        self.assertEqual(distances_from_text("Tallinna Maijooks 7 km ja 300 m laste jooks"), ["7 km", "300 m"])
        self.assertEqual(distances_from_text("Tallinna Ööjooks"), [])
        self.assertEqual(norm_distance("0.3", "km"), "300 m")
        self.assertEqual(county_from_text("Põlva maakond"), "Põlvamaa")
        self.assertEqual(county_from_text("Ida-Viru County"), "Ida-Virumaa")
        self.assertEqual(county_from_text("Delta Plaza, Tallinnas", GEO), "Harjumaa")
        self.assertEqual(county_from_text("Kuskil mujal"), "")
        a = pe(name="Sisesuund 2027 1. etapp", source="okalender", url="https://ok/1")
        b = pe(name="Sisesuund 2027 1. etapp", source="osport", url="https://os/1", registration_deadline=date(2026, 12, 20), fee_from=7.0)
        m = merge([a, b, pe(name="Teine", start=date(2027, 2, 1))])
        self.assertEqual(len(m), 2)
        self.assertEqual((m[0].registration_deadline, m[0].fee_from, m[0].url), (date(2026, 12, 20), 7.0, "https://ok/1"))
        self.assertEqual(m[0].links, [{"label": "osport", "url": "https://os/1"}])

    def test_model_roundtrip_and_stable_id(self):
        e = pe(start=datetime(2027, 1, 16, 12, 0), end=date(2027, 1, 17), registration_deadline=date(2027, 1, 10), beginner_friendly=None)
        self.assertEqual(ParticipationEvent.from_dict(json.loads(json.dumps(e.to_dict()))), e)
        self.assertEqual(make_id("jooks", date(2027, 1, 1), "Winter Run!"), make_id("jooks", date(2027, 1, 1), "winter run"))


class CollectTest(unittest.TestCase):
    def test_source_failure_keeps_old_data_and_reports_failed(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "v.json"
            old = [pe(id="a", name="Vana okal", sport="orienteerumine", source=okalender.NAME, start=date(2027, 3, 1))]
            collect.save({okalender.NAME: old}, {}, path)

            class Boom:
                def get(self, url):
                    raise OSError("võrk maas")
            events, report = collect.collect(Boom(), [], TODAY, GEO, path)
            st = {r["source"]: r["status"] for r in report}
            self.assertEqual(st[okalender.NAME], "failed")
            self.assertEqual(st[ekjl.NAME], "empty")
            self.assertEqual([e.name for e in events], ["Vana okal"])       # eelmised andmed jäävad alles
            self.assertEqual(len(collect.offline(TODAY, path)), 1)

    def test_save_only_when_changed(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "v.json"
            collect.save({"s": [pe()]}, {}, p)
            m = p.stat().st_mtime_ns
            collect.save({"s": [pe()]}, {}, p)
            self.assertEqual(p.stat().st_mtime_ns, m)


class SwitchTest(unittest.TestCase):
    def test_state_values(self):
        self.assertEqual(votan_osa.state({}), "off")
        self.assertEqual(votan_osa.state({"features": {"votan_osa": "off"}}), "off")
        self.assertEqual(votan_osa.state({"features": {"votan_osa": False}}), "off")
        self.assertEqual(votan_osa.state({"features": {"votan_osa": True}}), "peidetud")
        self.assertEqual(votan_osa.state({"features": {"votan_osa": "avalik"}}), "avalik")
        with self.assertRaises(ValueError):
            votan_osa.state({"features": {"votan_osa": "jah"}})

    def test_config_is_never_public_without_owner_permission(self):
        # omaniku otsus 2026-12-02: arendus on peidetud (leht olemas, aga lingita ja noindex); „avalik“ ainult omaniku loal
        self.assertIn(votan_osa.state(config.load()), ("off", "peidetud"))


if __name__ == "__main__":
    unittest.main()
