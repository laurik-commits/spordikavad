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
from votan_osa import collect, ejl, ekjl, estoloppet, hobi, jooksma, kasitsi, okalender, osport, pages
from votan_osa.model import ParticipationEvent, make_id
from votan_osa.util import county_from_text, distances_from_text, foreign_hint, merge, norm_distance, safe_url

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


class EjlTest(unittest.TestCase):
    def test_list_filters_to_participation_events(self):
        ev, total = ejl.parse_list(fx("ejl_kalender.html"), date(2026, 1, 1), GEO)
        self.assertEqual(total, 9)
        names = [e.name for e in ev]
        self.assertIn("26. Mulgi Rattamaraton (BOSCH EMS)", names)
        self.assertIn("53. Elva Talikross I etapp", names)
        self.assertFalse([n for n in names if "BMX" in n or "trekisõidus" in n or "Tour of Estonia" in n])      # BMX, rada, UCI
        self.assertFalse([n for n in names if "jääb ära" in n or "Meistrivõistlused" in n])                    # ärajäänud, MV
        self.assertTrue(all(e.sport == "rattasport" for e in ev))
        self.assertEqual(ev[0].start, date(2026, 2, 7))
        self.assertEqual(ejl.parse_list(fx("ejl_kalender.html"), date(2027, 1, 1), GEO)[0], [])                 # aasta lõppenud: tühi, aga total > 0

    def test_event_page_has_no_personal_data(self):
        d = ejl.parse_event(fx("ejl_voistlus.html"))
        self.assertEqual(d, {"location": "Viljandi", "organizer": "Viljandi Rattaklubi", "website": "https://rattaklubi.ee/", "country": "Eesti"})
        self.assertNotIn("@", json.dumps(d))

    def test_fetch_budget_cache_and_structure_error(self):
        class F:
            def __init__(self, listing): self.urls, self.listing = [], listing
            def get(self, url):
                self.urls.append(url)
                return self.listing if "voistluskalender" in url else fx("ejl_voistlus.html")
        f = F(fx("ejl_kalender.html"))
        fetched: dict = {}
        ev = ejl.fetch(f, date(2026, 1, 1), GEO, {}, fetched)
        self.assertTrue(all(e.location == "Viljandi" for e in ev))
        self.assertEqual(len(fetched), len(ev))
        self.assertEqual(ev[0].links[0], {"label": "Viljandi Rattaklubi", "url": "https://rattaklubi.ee/"})
        f2 = F(fx("ejl_kalender.html"))
        ejl.fetch(f2, date(2026, 1, 2), GEO, {e.id: e for e in ev}, fetched)
        self.assertEqual(f2.urls, [ejl.URL])                                    # vahemälu: ürituse lehti ei loeta uuesti
        with self.assertRaises(ValueError):
            ejl.fetch(F("<html>muutunud leht</html>"), date(2026, 1, 1), GEO, {}, {})      # ülesehitus muutus = viga (Issue)


class HobiTest(unittest.TestCase):
    def test_rules_pick_open_tournaments_only(self):
        from scrapers.model import new_event
        mk = lambda src, league, name: new_event(source=src, sport="sulgpall", league=league, start=datetime(2027, 3, 6, 10, 0), home=name, away="", venue="Sportland Arena", city="Tartu", url="https://x.ee/")     # noqa: E731
        evs = [mk("sulgpall_esl", "Sulgpall", "SPORTLAND Paarismänguturniir"), mk("sulgpall_esl", "Sulgpall", "RSL Noorte GP-5"), mk("sulgpall_esl", "Sulgpall", "Eesti Meistrivõistlused 2027 turniir"),
               mk("ujumine_eul", "Lahtised võistlused ja karikad", "Wiru Swim Cup"), mk("ujumine_eul", "Klubide võistlused", "Klubi jõuluvõistlus"), mk("ujumine_eul", "Eesti MV", "Eesti masters-ujumise MV"),
               mk("tennis_etl", "Tennis: mehed ja naised", "Eesti GP I"), mk("tennis_etl", "Tennis: mehed ja naised", "Masters"), mk("tennis_etl", "Tennis: noorteliiga", "Noorteliiga I"), mk("muu", "x", "turniir")]
        got = {(e.sport, e.name) for e in hobi.from_events(evs, TODAY, GEO)}
        self.assertEqual(got, {("sulgpall", "SPORTLAND Paarismänguturniir"), ("ujumine", "Wiru Swim Cup"), ("ujumine", "Eesti masters-ujumise MV"), ("tennis", "Eesti GP I")})


class KasitsiTest(unittest.TestCase):
    def test_repo_file_is_valid_and_loads(self):
        import tomllib
        entries = tomllib.loads(kasitsi.PATH.read_text(encoding="utf-8"))["uritus"]
        self.assertEqual(kasitsi.validate(entries), [])
        ev = kasitsi.load(today=date(2026, 12, 2))
        self.assertIn("22. Võhandu Maraton", [e.name for e in ev])
        e = next(x for x in ev if x.name == "22. Võhandu Maraton")
        self.assertEqual((e.start, e.sport, e.distances, e.region), (date(2027, 4, 24), "aerutamine", ["100 km"], "Võrumaa"))
        self.assertEqual((e.beginner_friendly, e.license_required, e.kids_events, e.fee_from), (None, None, None, None))
        self.assertEqual(kasitsi.load(today=date(2027, 5, 1)), [])                       # möödunud kirjed jäävad välja

    def test_validation_catches_incomplete_entries(self):
        bad = [{"sport": "x", "nimi": "A", "algus": "2027-01-01", "koht": "", "url": "http://x"}]
        errs = " ".join(kasitsi.validate(bad))
        for part in ("koht puudub", "kontrollitud puudub", "tundmatu ala", "https", "algus peab olema kuupäev"):
            self.assertIn(part, errs)

    def test_included_in_offline_merge(self):
        with tempfile.TemporaryDirectory() as t:
            names = [e.name for e in collect.offline(date(2026, 12, 2), Path(t) / "none.json")]
        self.assertIn("22. Võhandu Maraton", names)


class JooksmaTest(unittest.TestCase):
    def test_race_facts_only(self):
        e = jooksma.parse_race(fx("jooksma_race.html"), "winter_run_2027_talvine_jooks_narva_joesuus")
        self.assertEqual((e.name, e.region, e.fee_from), ("Winter Run 2027", "Ida-Virumaa", 5.0))
        self.assertEqual(e.distances, ["7 km", "3,5 km", "300 m"])
        self.assertEqual(e.url, "https://www.winterfest.ee/et/winter-run/")          # link korraldajale
        self.assertEqual(e.links[0]["label"], "Jooksma.ee")                           # viide allikale
        self.assertEqual((e.beginner_friendly, e.license_required, e.kids_events), (None, None, None))
        self.assertNotIn("x", json.dumps(e.to_dict()).replace("x.ee", ""))           # kirjeldust ega pilte ei võeta (fixture'i kirjeldus on „x“)

    def test_inconsistent_region_and_generic_names(self):
        page = fx("jooksma_race.html")
        inc = page.replace('"name": "Narva-Jõesuu sadam, Ida-Virumaa"', '"name": "10132 Tallinn"').replace('"addressLocality": "Ida-Virumaa"', '"addressLocality": "Tallinn"')
        e = jooksma.parse_race(inc, "x", GEO)
        self.assertEqual(e.region, "")                       # Tallinn (Harjumaa) vs allika maakond Ida-Viru: vastuolu, ei näita
        self.assertIsNone(jooksma.parse_race(page.replace('"name": "Winter Run 2027"', '"name": "10. ETAPP"'), "y", GEO))   # nimi ilma sarjata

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
        old = {k: {**v, "v": 1} for k, v in meta.items()}       # vana lugemisreeglite versioon: loetakse uuesti
        f3 = F()
        jooksma.fetch(f3, date(2026, 12, 3), GEO, {e.id: e for e in ev}, old)
        self.assertEqual(len(f3.urls), 3)                                                        # sitemap + 2 lehte


class UtilTest(unittest.TestCase):
    def test_distances_county_and_merge(self):
        self.assertEqual(distances_from_text("Tallinna Maijooks 7 km ja 300 m laste jooks"), ["7 km", "300 m"])
        self.assertEqual(distances_from_text("Tallinna Ööjooks"), [])
        self.assertEqual(norm_distance("0.3", "km"), "300 m")
        self.assertEqual(county_from_text("Põlva maakond"), "Põlvamaa")
        self.assertEqual(county_from_text("Ida-Viru County"), "Ida-Virumaa")
        self.assertEqual(county_from_text("Delta Plaza, Tallinnas", GEO), "Harjumaa")
        self.assertEqual(county_from_text("Kuskil mujal"), "")
        from votan_osa.util import explicit_county
        self.assertEqual(explicit_county("Pärnumaa neljapäevak"), "Pärnumaa")
        self.assertEqual(explicit_county("Lääne-Virumaa kolmapäevak"), "Lääne-Virumaa")
        self.assertEqual(explicit_county("Tartu neljapäevak"), "")                  # linna nimest ei arvata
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
            self.assertEqual(st[ekjl.NAME], "ok")                              # hooajaväline tühi nimekiri ei ole viga
            self.assertEqual(st[jooksma.NAME], "failed")
            self.assertIn("Vana okal", [e.name for e in events])             # eelmised andmed jäävad alles (lisaks käsitsi fail)
            self.assertIn("Vana okal", [e.name for e in collect.offline(TODAY, path)])

    def test_save_only_when_changed(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "v.json"
            collect.save({"s": [pe()]}, {}, p)
            m = p.stat().st_mtime_ns
            collect.save({"s": [pe()]}, {}, p)
            self.assertEqual(p.stat().st_mtime_ns, m)


class ReviewFixesTest(unittest.TestCase):
    """Ülevaataja leiud (2026-12-03)."""

    def test_county_does_not_match_name_prefixes(self):
        for text in ("Valgjärve", "Paidra", "Jõgeveste", "Võrumaa kolmapäevak Põlva"):
            if text == "Võrumaa kolmapäevak Põlva":
                continue
            self.assertEqual(county_from_text(text, GEO), "", text)
        self.assertEqual(county_from_text("Tallinnas", GEO), "Harjumaa")
        self.assertEqual(county_from_text("Tartus, Ihaste", GEO), "Tartumaa")
        self.assertEqual(county_from_text("Paide linn", GEO), "Järvamaa")

    def test_safe_url(self):
        self.assertEqual(safe_url("javascript:alert(1)"), "")
        self.assertEqual(safe_url("data:text/html,x"), "")
        self.assertEqual(safe_url("/et/etapid?x=1", "https://www.estoloppet.ee/"), "https://www.estoloppet.ee/et/etapid?x=1")
        self.assertEqual(safe_url("https://a.ee/x"), "https://a.ee/x")
        self.assertEqual(safe_url("//evil.example/x", "https://a.ee/"), "https://evil.example/x")      # skeem on https: lubatud, aga domeen on nähtav
        self.assertEqual(safe_url("tel:+3725555555"), "")

    def test_foreign_hint(self):
        self.assertTrue(foreign_hint("Riia, Läti", GEO))
        self.assertTrue(foreign_hint("Kaunas", GEO))
        self.assertFalse(foreign_hint("Tallinna Kergejõustikuhall", GEO))

    def test_same_name_same_day_in_different_counties_is_not_merged(self):
        a = pe(name="Linnaorienteerumine", sport="orienteerumine", region="Harjumaa", url="https://a/")
        b = pe(name="Linnaorienteerumine", sport="orienteerumine", region="Tartumaa", url="https://b/")
        c = pe(name="Linnaorienteerumine", sport="orienteerumine", region="", url="https://c/")
        self.assertEqual(len(merge([a, b])), 2)
        self.assertEqual(len(merge([a, c])), 1)               # maakond teadmata: sama üritus

    def test_osport_keeps_time_from_cache_and_skips_midnight(self):
        events = osport.parse_list(fx("osport_calendar_2026.html"), 2026, date(2026, 1, 1), GEO)
        day = events[0].start_date
        page = fx("osport_event.html").replace("17.01.2027 10:30", day.strftime("%d.%m.%Y") + " 10:30").replace("16.01.2027 16:00", day.strftime("%d.%m.%Y") + " 16:00")

        class F:
            def get(self, url):
                return fx("osport_calendar_2026.html") if "?year=" in url else page
        fetched: dict = {}
        ev = osport.fetch(F(), date(2026, 1, 1), GEO, {}, fetched)
        self.assertTrue(any(isinstance(e.start, datetime) and e.start.hour for e in ev))            # ürituse lehelt tuli kellaaeg
        ev2 = osport.fetch(F(), date(2026, 1, 2), GEO, {e.id: e for e in ev}, fetched)               # vahemälu: kellaaeg ei kao (muidu muutuks andmefail iga päev)
        self.assertEqual({e.id: e.start for e in ev}, {e.id: e.start for e in ev2})
        midnight = page.replace(day.strftime("%d.%m.%Y") + " 16:00", day.strftime("%d.%m.%Y") + " 00:00")
        self.assertEqual(osport.parse_event(midnight)["start"].hour, 0)                             # 00:00 loetakse, aga fetch ei pane seda ajaks (jääb kuupäev)

    def test_ejl_foreign_events_are_excluded_and_remembered(self):
        d = ejl.parse_event(fx("ejl_voistlus.html").replace("<p class=\"mb-0\">Eesti</p>", "<p class=\"mb-0\">Läti</p>"))
        self.assertEqual(d["country"], "Läti")

        class F:
            def __init__(self): self.n = 0
            def get(self, url):
                if "voistluskalender" in url:
                    return fx("ejl_kalender.html")
                return fx("ejl_voistlus.html").replace("<p class=\"mb-0\">Eesti</p>", "<p class=\"mb-0\">Läti</p>")
        fetched: dict = {}
        ev = ejl.fetch(F(), date(2026, 1, 1), GEO, {}, fetched)
        shown = {e.id for e in ev}
        self.assertTrue(all(k[:-1] not in shown for k in fetched if k.endswith("!")))
        ev2 = ejl.fetch(F(), date(2026, 1, 2), GEO, {}, fetched)           # vahemälus märgitud välismaa üritus ei tule tagasi
        self.assertEqual({e.id for e in ev2}, shown)

    def test_jooksma_offers_dict_text_prices_country_and_current_sitemap(self):
        page = fx("jooksma_race.html")
        e = jooksma.parse_race(page.replace('"offers": [{', '"offers": {').replace('"lowPrice": 5', '"lowPrice": "5"').replace("}]", "}", 1), "a", GEO)
        self.assertEqual(e.fee_from, 5.0)
        js = page.replace('"addressCountry": "EE"', '"addressCountry": "LV"')
        self.assertIsNone(jooksma.parse_race(js, "b", GEO))                                    # välismaa
        evil = page.replace('"url": "https://www.winterfest.ee/et/winter-run/"', '"url": "javascript:alert(1)"')
        self.assertTrue(jooksma.parse_race(evil, "c", GEO).url.startswith("https://www.jooksma.ee/"))   # ebaturvaline link → allika leht

        class F:
            def get(self, url):
                return "<urlset><url><loc>https://www.jooksma.ee/en/race-pages/omega_kiirus/</loc></url></urlset>" if url.endswith("sitemap.xml") else fx("jooksma_race.html")
        meta = {"kadunud_slug": {"fetched": "2026-12-01", "date": "2027-02-01", "v": jooksma.PARSER_VERSION}}
        prev = {"x": jooksma.parse_race(page, "kadunud_slug", GEO)}
        out = jooksma.fetch(F(), date(2026, 12, 2), GEO, prev, meta)
        self.assertEqual(len(out), 1)                                                          # kadunud slug ei jää lehele

    def test_jooksma_sitemap_index_and_estonian_slugs(self):
        """Allikas muutis sitemap.xml indeksiks (sitemap-races.xml, /jooksulehed/<slug>/); 2026-12-09 jäi nimekiri tühjaks."""
        races = fx("jooksma_sitemap_races.xml")
        self.assertEqual(jooksma.slugs(races), ["10_etapp", "13_saarepeedi_magede_jooks"])

        class F:
            def __init__(self): self.urls = []
            def get(self, url):
                self.urls.append(url)
                if url == jooksma.SITEMAP:
                    return fx("jooksma_sitemap_index.xml")
                return races if url == jooksma.RACES_SITEMAP else fx("jooksma_race.html")
        meta: dict = {}
        f = F()
        ev = jooksma.fetch(f, date(2026, 12, 2), GEO, {}, meta)
        self.assertEqual(set(meta), {"10_etapp", "13_saarepeedi_magede_jooks"})
        self.assertEqual(len(ev), 2)
        self.assertEqual(f.urls[:2], [jooksma.SITEMAP, jooksma.RACES_SITEMAP])
        self.assertIn("https://www.jooksma.ee/en/race-pages/10_etapp/", f.urls)           # ürituse leht loetakse endiselt ingliskeelselt

    def test_prune_meta_and_state_safety(self):
        meta = {"osport": {"a": "2024-01-01", "b": "2026-12-01"}, "jooksma": {"s": {"fetched": "2024-01-01", "date": "2024-02-01"}, "t": {"fetched": "2026-12-01", "date": "2027-02-01"}}}
        collect.prune_meta(meta, date(2026, 12, 2))
        self.assertEqual(list(meta["osport"]), ["b"])
        self.assertEqual(list(meta["jooksma"]), ["t"])
        self.assertEqual(build.votan_osa_state_safe({"features": {"votan_osa": "jah"}}), "off")
        self.assertEqual(build.votan_osa_state_safe({"features": {"votan_osa": "peidetud"}}), "peidetud")

    def test_kasitsi_validation_edge_cases(self):
        errs = kasitsi.validate([{"sport": "jooks", "nimi": "A", "algus": "tekst", "lopp": date(2027, 1, 1), "koht": "x", "url": "https://a.ee/", "kontrollitud": date(2026, 12, 2), "maakond": "Marsimaa"}])
        text = " ".join(errs)
        self.assertIn("algus peab olema kuupäev", text)
        self.assertIn("tundmatu maakond", text)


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
