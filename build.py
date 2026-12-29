"""Kogub andmed kõigist allikatest ja genereerib staatilise lehe kausta dist/.

Kasutus:
    python build.py            # kogub andmed ja ehitab lehe
    python build.py --offline  # ainult ehitab lehe data/ kausta viimastest andmetest
"""

from __future__ import annotations

import argparse
from urllib.parse import urlsplit
import importlib
import inspect
import json
import logging
import re
import shutil
import sys
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

import archive
import eelvaade
import fis_jmm
import fis_nk
import ibu
import ujumine
import kergejoustik
import ics
import ilm
import instagram
import kasipall_kaik
import kasipall_tabelid
import saalihoki_kaik
import vorkpall_statistika
import vorkpall_tabelid
import valismangud
import votan_osa
from votan_osa import collect as votan_collect, pages as votan_pages
import ogimage
import ulekanded
from scrapers import config as cfgmod
from scrapers import sports
from analuus.iluuisutamine import Iluuisutamine, load as iluuisutamine_load
from analuus.ujumine import Ujumine
from analuus.jmm import Jmm
from analuus.kurling import Kurling, load as kurling_load
from analuus.kergejoustik import Kergejoustik
from analuus import voistlusinfo
from analuus.kahevoistlus import Kahevoistlus
from analuus.laskesuusatamine import Laskesuusatamine
from analuus import eelkysimus, faktileht, kaart, kodueelis, kokkuvote, kommentaar, lood as lood_mod, nadalaraport, tulemuslikkus, ulevaade
from analuus.paigad import Paigad
from analuus.meeskonnad import Teams
from scrapers.geo import Geo, Region
from scrapers.http import Fetcher
from scrapers.model import DEFAULT_LEVEL, EVENT_SPORTS, LEVELS, SPORTS, TALLINN, Event, levels_for
from scrapers.venues import Venues

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SITE = ROOT / "site"
DIST = ROOT / "dist"
IG_ERROR = ROOT / "instagram_viga.txt"
REPORT = ROOT / "build_report.json"

log = logging.getLogger("build")

WEEKDAYS = ["esmaspäev", "teisipäev", "kolmapäev", "neljapäev", "reede", "laupäev", "pühapäev"]
SHORT_WEEKDAYS = ["E", "T", "K", "N", "R", "L", "P"]
MONTHS_IN = ["jaanuaris", "veebruaris", "märtsis", "aprillis", "mais", "juunis", "juulis",
             "augustis", "septembris", "oktoobris", "novembris", "detsembris"]
# ala omastav ("Tallinnas pole … jalgpalli mänge"), seesütlev ("Ela kaasa koondistele jalgpallis Tallinnas"),
# rühmad päise alavalikus, nimi värvilises kellaplokis, allikate lingid ja käsitsi kaetud märkused:
# kõik tulevad alade registrist sports.toml (scrapers/sports.py). Uue ala lisamiseks piisab ühest plokist seal.
SPORT_GEN = sports.GEN
SPORT_IN = sports.IN
# rühma nimi valib kõik selle alad, nool avab üksikud alad (site/app.js).
# Rühm on menüüs ainult siis, kui sellel tasemel on vähemalt 2 selle rühma ala; muidu on ala eraldi.
SPORT_GROUPS = sports.groups()


def sport_menu(filters: list[dict]) -> list[dict]:
    """Alavaliku read: rühmad (SPORT_GROUPS järjekorras) ja siis rühmata alad (filtrite järjekorras).
    Rühm: {"group": {..., "count", "sports"}, "members": [filter, ...]}; üksik ala: {"item": filter}.
    (Võti pole "items": Jinja loeks m.items sõnastiku meetodina.)"""
    by_key = {f["key"]: f for f in filters}
    menu, used = [], set()
    for g in SPORT_GROUPS:
        members = [by_key[s] for s in g["sports"] if s in by_key]
        if len(members) >= 2:
            menu.append({"group": dict(g, count=sum(m["count"] for m in members),
                                       sports=[m["key"] for m in members]), "members": members})
            used.update(m["key"] for m in members)
    menu += [{"item": f} for f in filters if f["key"] not in used]
    return menu


# ala nimi värvilises kellaplokis: pikkadesse sõnadesse pehme sidekriips (registris `block`)
SPORT_BLOCK = sports.BLOCK
MONTHS = ["jaanuar", "veebruar", "märts", "aprill", "mai", "juuni", "juuli",
          "august", "september", "oktoober", "november", "detsember"]


# --- Kogumine ---------------------------------------------------------------

def _data_file(name: str) -> Path:
    return DATA / f"{name}.json"


def load_saved(name: str) -> list[Event]:
    path = _data_file(name)
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Event.from_dict(d) for d in raw["events"]]


def save(name: str, events: list[Event]) -> None:
    """Salvestab allika andmed. Kui mängud pole muutunud, faili ei puudutata (siis pole ka igapäevast commit'i)."""
    DATA.mkdir(exist_ok=True)
    rows = [e.to_dict() for e in sorted(events, key=lambda e: (e.start, e.id))]
    path = _data_file(name)
    if path.exists():
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("events") == rows:
                return
        except ValueError:
            pass
    payload = {"updated": datetime.now(TALLINN).isoformat(timespec="seconds"), "events": rows}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


UPCOMING_DAYS = 42  # hooaja sees peab igal võistlusel olema mänge selle aja jooksul (talvepaus mahub sisse)


def missing_upcoming(src: dict, fetched: list[Event], today: date) -> list[str]:
    """Võistlused, millel on hooaja sees järgmise UPCOMING_DAYS päeva jooksul 0 mängu.

    Möödunud mänge ei arvestata: kui uuel hooajal liiga ID muutub, näitab vana leht ikka eelmise hooaja
    mänge ja ilma selle kontrollita kaoks liiga vaikselt. Võistlus `check = false` (karikad, playoffid) jäetakse välja.
    """
    if src.get("manual") or not src.get("check", True) or not cfgmod.in_season(src, today):
        return []  # käsitsi lisatud üritusi võib vahepeal mitte olla
    horizon = today + timedelta(days=UPCOMING_DAYS)

    def has_upcoming(league: str | None) -> bool:
        return any(today <= e.start.date() <= horizon and (league is None or e.league == league) for e in fetched)

    comps = src.get("competitions")
    if not comps:
        return [] if has_upcoming(None) else [src.get("league", src["name"])]
    return [c["league"] for c in comps
            if c.get("check", True) and cfgmod.in_season(c, today, src) and not has_upcoming(c["league"])]


def only_estonia(events: list[Event], venues: Venues, geo: Geo, today: date | None = None,
                 entry: dict | None = None, abroad: list[Event] | None = None) -> list[Event]:
    """Jätab alles Eestis toimuvad mängud (välismaa saalid välja) ja normaliseerib saali nime ja linna.

    Lähipäevade mängud, millel saal üldse puudub, loetakse kokku (entry["no_venue"]), et need ei kaoks vaikselt.
    `abroad`: siia lisatakse teadaoleva välismaa kohaga meeskonnamängud (linn täidetud). Neid kalendrisse ei panda,
    ainult mängu lehe „järgmine mäng“ arvestab nendega (nt Balti liiga võõrsilmäng Riias).
    """
    out = []
    window_end = today + timedelta(days=15) if today else None
    for e in events:
        if e.venue.strip() in geo.foreign:
            if abroad is not None and e.away:
                abroad.append(replace(e, city=e.venue.strip()))
            continue  # üritusekalendrites on välismaa võistlusel koha asemel ainult linn ("Kaunas")
        if not e.venue.strip():
            if entry is not None and today and today <= e.start.date() <= window_end:
                entry.setdefault("no_venue", []).append(f"{e.start:%d.%m %H:%M} {matchup(e)} ({e.league})")
            continue
        v = venues.lookup(e.venue)
        if v is not None and geo.is_estonian(v.city):
            out.append(replace(e, venue=v.name, city=v.city))
        elif v is not None and abroad is not None and e.away and v.city in geo.foreign:
            abroad.append(replace(e, venue=v.name, city=v.city))
    return out


ABROAD = DATA / "valismaal"   # allika välismaa meeskonnamängud (only_estonia): ainult „järgmise mängu“ jaoks, mitte kalendris


def save_abroad(name: str, events: list[Event]) -> None:
    """Nagu `save`, aga välismaa mängud eraldi kaustas; muutumatu sisu korral faili ei puudutata. Tühja nimekirja ei salvestata."""
    path = ABROAD / f"{name}.json"
    rows = [e.to_dict() for e in sorted(events, key=lambda e: (e.start, e.id))]
    if not rows and not path.exists():
        return
    if path.exists():
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("events") == rows:
                return
        except ValueError:
            pass
    ABROAD.mkdir(parents=True, exist_ok=True)
    payload = {"updated": datetime.now(TALLINN).isoformat(timespec="seconds"), "events": rows}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load_abroad(root: Path | None = None) -> list[Event]:
    """Kõigi allikate salvestatud välismaa meeskonnamängud (vt `save_abroad`)."""
    out: list[Event] = []
    for path in sorted((root or ABROAD).glob("*.json")):
        try:
            out += [Event.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))["events"]]
        except (ValueError, KeyError):
            log.warning("välismaa mängude fail on vigane: %s", path)
    return out


def collect(cfg: dict, venues: Venues, fetcher: Fetcher | None, today: date,
            geo: Geo | None = None, archive_root: Path | None = None,
            videos: dict[str, dict] | None = None) -> tuple[list[Event], list[dict]]:
    """Tagastab kõik Eesti mängud ja aruande iga allika kohta.

    Ühe allika viga ei peata ehitust: siis kasutatakse selle allika viimaseid salvestatud andmeid.
    `videos`: siia kogutakse ülekande lingid mängudelt, mis andmetesse ei jäänud (nt kasipall.ee peetud
    mängul pole saali, mäng tuleb lehele arhiivist) → data/ulekanded.json, vt ulekanded.apply.
    """
    geo = geo or Geo(cfg)
    all_events: list[Event] = []
    report: list[dict] = []
    for src in cfg.get("source", []):
        name = src["name"]
        if not src.get("enabled", True):
            continue
        entry = {"source": name, "status": "ok", "fetched": 0, "saved": 0, "error": ""}
        events: list[Event] | None = None
        if fetcher is None:
            entry["status"] = "offline"
        else:
            try:
                module = importlib.import_module(f"scrapers.{name}")
            except ModuleNotFoundError:
                entry["status"] = "no_adapter"
                module = None
            if module is not None:
                try:
                    # adapter, mis vajab config.toml-i rida (nt võistluste nimekirja), saab selle kaasa
                    wants_source = "source" in inspect.signature(module.fetch).parameters
                    fetched = module.fetch(fetcher, source=src) if wants_source else module.fetch(fetcher)
                    entry["fetched"] = len(fetched)
                    missing = missing_upcoming(src, fetched, today)
                    checked = [c for c in src.get("competitions", [{}])
                               if c.get("check", True) and cfgmod.in_season(c, today, src)]
                    if missing and len(missing) >= len(checked):
                        # ükski võistlus ei andnud tulevasi mänge → kasuta viimaseid salvestatud andmeid
                        entry["status"] = "empty"
                        entry["error"] = f"Hooaja sees {UPCOMING_DAYS} päeva jooksul 0 mängu"
                    else:
                        if missing:
                            entry["status"] = "partial"
                            entry["error"] = (f"Hooaja sees {UPCOMING_DAYS} päeva jooksul 0 mängu: "
                                              + ", ".join(missing) + ". Kas liiga ID on muutunud?")
                        abroad: list[Event] = []
                        events = only_estonia(fetched, venues, geo, today, entry, abroad)
                        save_abroad(name, abroad)
                        if videos is not None:
                            kept = {e.id for e in events}
                            videos.update({e.id: ulekanded.link_of(e) for e in fetched
                                           if e.video and e.id not in kept})
                        save(name, events)
                        try:
                            archive.update(name, events, today, complete=entry["status"] == "ok",
                                           root=archive_root or archive.ARCHIVE)
                        except Exception:  # noqa: BLE001 - arhiivi viga ei tohi lehe ehitust takistada
                            log.exception("%s: arhiveerimine ebaõnnestus", name)
                except Exception as exc:  # noqa: BLE001 - ükski adapter ei tohi ehitust katki teha
                    entry["status"] = "failed"
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                    log.exception("%s ebaõnnestus", name)
        if events is None:
            events = load_saved(name)
            if entry["status"] in ("failed", "empty", "partial"):
                log.warning("%s: kasutan viimaseid salvestatud andmeid (%d mängu)", name, len(events))
        entry["saved"] = len(events)
        all_events.extend(events)
        report.append(entry)
    return all_events, report


# --- Genereerimine ----------------------------------------------------------

def et_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day}. {MONTHS[d.month - 1]}"


def when_where(e: Event) -> str:
    """Jagamise ja eelvaate tekst: "laupäev, 21. november kell 19:00, Kalevi spordihall, Tallinn".
    Mitmepäevane üritus: "reede, 13. november – laupäev, 14. november, Unibet Arena, Tallinn"."""
    if e.end:
        when = f"{et_date(e.start.date())} – {et_date(e.last_day)}"
    else:
        when = et_date(e.start.date()) + ("" if e.time_tbc else f" kell {e.start:%H:%M}")
    place = ", ".join(dict.fromkeys(x for x in (e.venue, e.city) if x))  # "Pärnu, Pärnu" → "Pärnu"
    return f"{when}, {place}" if place else when


def matchup(e: Event) -> str:
    """ "Kalev – Valmiera"; turniiril või eriüritusel (külalisi pole, käsitsi lisatud) ainult ürituse nimi."""
    return f"{e.home} – {e.away}" if e.away else e.home


def event_day(e: Event, d: date) -> str:
    """Mitmepäevase ürituse kellaplokk alates teisest päevast: "2./3. päev". Muidu tühi (näidatakse kellaaega)."""
    if not e.end or d <= e.start.date():
        return ""
    return f"{(d - e.start.date()).days + 1}./{(e.last_day - e.start.date()).days + 1}. päev"


def date_span(e: Event) -> str:
    """Mitmepäevase ürituse kuupäevad real: "13.–14.11" või "30.11–2.12". Ühepäevasel tühi."""
    if not e.end:
        return ""
    a, b = e.start.date(), e.last_day
    return f"{a.day}.–{b.day}.{b.month:02d}" if a.month == b.month else f"{a.day}.{a.month:02d}–{b.day}.{b.month:02d}"


def share_text(e: Event) -> str:
    """Tekst, mis läheb jagatava lingi juurde: "Kalev – Valmiera: laupäev, 21. november kell 19:00, ..."."""
    return f"{matchup(e)}: {when_where(e)}"


def calendar_data(events: list[Event], first: date, last: date, today: date, geo: Geo,
                  channel_types: dict[str, str], also: dict[str, list[dict]] | None = None,
                  weather: dict[str, dict] | None = None) -> dict:
    """kalender.json: kõik mängud alates `first` (möödunud päevad) kuni kaugeima tulevaseni, lühikeste võtmetega.
    Seda loeb site/kalender.js nädala ja kuu vaate, kuupäeva valiku ja 14 päevast kaugemate päevade jaoks.
    `first`/`last` = staatiliste päevalehtede vahemik (mängulehed /m/<id>/ on ainult selle sees)."""
    rows = []
    for e in sorted(events, key=lambda e: (e.start, e.id)):
        if e.last_day < first:
            continue
        region = geo.region_of(e.city)
        r = {"id": e.id, "s": e.sport, "l": e.league, "t": e.start.isoformat()[:16], "h": e.home, "a": e.away,
             "v": e.venue, "c": e.city, "u": e.url, "lv": e.level, "rg": region.slug if region else "",
             "sh": share_text(e)}
        if e.time_tbc:
            r["tbc"] = 1
        if weather and e.id in weather:
            r["wx"], r["wt"] = weather[e.id]["txt"], weather[e.id]["title"]
        if e.result:
            r["r"] = e.result
        if e.note:
            r["n"] = e.note
        if e.end:
            r["e"], r["sp"] = e.end, date_span(e)
        if e.video:
            r["vid"], r["vb"], r["vk"] = e.video, e.video_by, channel_types.get(e.video_by, "veeb")
            more = (also or {}).get(e.id)
            if more and not e.end and today <= e.start.date() <= last:
                # mitu kanalit: ikoon viib mängu lehele, kus on kõik ülekande nupud
                r["vid"], r["vb"] = f"m/{e.id}/", ", ".join([e.video_by] + [a["video_by"] for a in more])
        rows.append(r)
    return {"today": today.isoformat(), "first": first.isoformat(), "last": last.isoformat(),
            "hidden": [k for k, v in LEVELS.items() if v.get("hidden")], "events": rows}


def covered_teams(rows: list[Event], limit: int = 3, min_games: int = 4) -> list[str]:
    """Kui liiga mängud kattuvad vähemalt ühe meeskonnaga (ahne katmine ≤ limit meeskonda), tagasta need.

    Tulemuseks tühi list, kui liiga on kaetud laiemalt (nt jalgpall) või mänge on vähe."""
    games = [e for e in rows if e.home and e.away]
    if len(games) < min_games:
        return []
    teams = {t for e in games for t in (e.home, e.away)}
    left, chosen = list(games), []
    while left and len(chosen) <= limit:
        best = max(sorted(teams), key=lambda t: sum(t in (e.home, e.away) for e in left))
        chosen.append(best)
        left = [e for e in left if best not in (e.home, e.away)]
    if left or len(chosen) > limit or len(teams) <= len(chosen) + 1:
        return []
    return sorted(chosen)


def _norm_team(name: str) -> str:
    return re.sub(r"[^\w]+", " ", name.lower()).strip()


def dedupe(events: list[Event]) -> tuple[list[Event], int]:
    """Eemaldab sama mängu, mis tuleb mitmest allikast (nt Balti liiga mäng on ka kasipall.ee-s).

    Sama mäng = sama ala ja algusaeg ning kas samad võistkonnad VÕI sama saal (allikad kirjutavad
    võistkondi eri moodi, nt "KPK Mella" / "Käsipalliklubi Mella", aga ühes saalis ei saa samal ajal
    kaht mängu olla). Alles jääb esimene (config.toml allikate järjekord). Kui alles jäänul pole
    ülekande linki, aga eemaldatul on, võetakse link eemaldatult."""
    seen: dict[tuple, int] = {}  # võti → koht `out` loendis
    out: list[Event] = []
    for e in events:
        keys = [("teams", e.sport, e.start, _norm_team(e.home), _norm_team(e.away))]
        if e.venue:
            keys.append(("venue", e.sport, e.start, e.venue))
        hit = next((seen[k] for k in keys if k in seen), None)
        if hit is not None:
            if e.video and not out[hit].video:
                out[hit] = replace(out[hit], video=e.video, video_by=e.video_by)
            continue
        seen.update((k, len(out)) for k in keys)
        out.append(e)
    return out, len(events) - len(out)


def paevakava_asendab(events: list[Event]) -> tuple[list[Event], int]:
    """Mitmepäevane kellaajata võistlus (nt Suusaliidu „FIS kahevõistluse MK etapp“ 15.–17.01) jääb välja, kui käsitsi on
    lisatud sama ala ja koha päevakava: vähemalt kaks kellaajaga kirjet (`kasitsi`) selle kuupäevade vahel. Muidu oleks
    kalendris sama võistlus kaks korda (dedupe ei seo, sest nimi ja algus erinevad)."""
    kava: dict[tuple[str, str], list[date]] = {}
    for e in events:
        if e.source == "kasitsi" and not e.time_tbc and e.venue:
            kava.setdefault((e.sport, e.venue), []).append(e.start.date())
    out = []
    for e in events:
        if e.end and e.time_tbc and e.source != "kasitsi":
            paevad = [d for d in kava.get((e.sport, e.venue), []) if e.start.date() <= d <= date.fromisoformat(e.end)]
            if len(paevad) >= 2:
                continue
        out.append(e)
    return out, len(events) - len(out)


def regions_for(events: list[Event], geo: Geo) -> list[Region]:
    """Valiku järjekord: Kogu Eesti, Tallinn, teised linnad mängude arvu järgi, siis maakonnad.
    Linn või maakond on valikus, kui selle kohta on hooaja andmetes vähemalt üks mäng (Tallinn alati)."""
    counts: dict[str, int] = {}
    for e in events:
        r = geo.region_of(e.city)
        if r:
            counts[r.slug] = counts.get(r.slug, 0) + 1
    pinned = [r for r in geo.city_regions.values() if r.slug == "tallinn"]
    cities = sorted((r for r in geo.city_regions.values() if r not in pinned and counts.get(r.slug)),
                    key=lambda r: (-counts[r.slug], r.name))
    counties = sorted((r for r in geo.county_regions.values() if counts.get(r.slug)), key=lambda r: r.name)
    return [geo.all, *pinned, *cities, *counties]


TITLE_MAX = 72     # mängulehe pealkirja pikkus (otsingutulemus lõikab pikema ära)
LIST_LIMIT = 150   # ala- ja liigalehel nähtavate tulevaste mängude arv (ülejäänud: liigalehed)
SHORT_MONTHS = ["jaan", "veebr", "märts", "apr", "mai", "juuni", "juuli", "aug", "sept", "okt", "nov", "dets"]
_ASCII = str.maketrans({"ä": "a", "ö": "o", "õ": "o", "ü": "u", "š": "s", "ž": "z", "é": "e", "ō": "o", "ā": "a",
                        "ē": "e", "ī": "i", "ū": "u", "ļ": "l", "ņ": "n", "ķ": "k", "ģ": "g", "č": "c"})


def slugify(text: str) -> str:
    """„Eesti-Läti Korvpalliliiga“ → „eesti-lati-korvpalliliiga“ (URL-i osa, ainult a–z, 0–9 ja sidekriips)."""
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().translate(_ASCII)).strip("-")
    return s[:60].strip("-") or "liiga"


_GENERIC_LEAGUE = re.compile(r"võistlus|karik|\bmv\b", re.I)   # „Noorte võistlused“, „Eesti MV ja MK-etapid“: ala nimi, mitte liiga


def event_discipline(e: Event) -> str:
    """Võistluse ala otsija sõnaga: liiga, kui see on ala nimi (Iluuisutamine, Judo, Kahevõistlus), muidu ala (Kergejõustik).
    „Tennis: noorteliiga“ → „Tennis“."""
    label = (e.league or "").split(":")[0].strip()
    return SPORTS[e.sport] if not label or _GENERIC_LEAGUE.search(label) else label


def event_name(e: Event) -> str:
    """Võistluse nimi koos alaga, kui nimes ala pole: „Iluuisutamine: Eesti noorte Meistrivõistlused 2027“
    (otsija kirjutab „iluuisutamise eesti meistrivõistlused“). Nimi, milles ala tüvi juba on, jääb samaks."""
    label = event_discipline(e)
    words = [w.lower() for w in re.findall(r"\w+", label)]
    if any(w[:max(4, len(w) - 4)] in e.home.lower() for w in words):   # „murdmaasuusatamises“ ⊃ „murdmaasuusata“
        return e.home
    return f"{label}: {e.home}"


def date_range(e: Event) -> str:
    """Lühike kuupäev pealkirja: „23. jaan“, „23.–24. jaan“, „30. jaan – 1. veebr“."""
    a, b = e.start.date(), e.last_day
    if a == b:
        return f"{a.day}. {SHORT_MONTHS[a.month - 1]}"
    if a.month == b.month:
        return f"{a.day}.–{b.day}. {SHORT_MONTHS[b.month - 1]}"
    return f"{a.day}. {SHORT_MONTHS[a.month - 1]} – {b.day}. {SHORT_MONTHS[b.month - 1]}"


def event_description(e: Event, past: bool = False) -> str:
    """Võistluse lehe kirjeldus ja sissejuhatav lause: nimi, aeg, koht ja kust leiab kava või tulemused."""
    tail = "Tulemused on korraldaja lehel." if past else "Kohapeal saab vaatama minna, ajakava on korraldaja lehel."
    ww = when_where(e)
    return f"{event_name(e)}. {ww[:1].upper()}{ww[1:]}. {tail}"


_INTL_CHAMP = re.compile(r"maailmameistriv|euroopa\b.*meistriv|\b(mm|em)\b|world championship|european championship", re.I)
_EST_CHAMP = re.compile(r"meistriv|\bmv\b|\bemv\b", re.I)
MV_PAST_DAYS = 60   # koondlehel „hiljuti toimunud“


def championship_kind(e: Event) -> str:
    """„eesti“ = Eesti meistrivõistlused (ka noorte, talvised), „intl“ = Eestis peetav MM/EM, muidu "".
    Ainult võistlused (külaliseta read); maakondade ja linnade meistrivõistlused ei ole Eesti MV."""
    if e.away:
        return ""
    name = e.home
    if _INTL_CHAMP.search(name):
        return "intl"
    if (_EST_CHAMP.search(name) and re.search(r"\beesti\b", name, re.I)) or e.league == "Eesti MV":
        return "eesti"
    return ""


def season_label(d: date) -> str:
    """Hooaeg juulist juunini: 28.12.2026 → „2026/27“."""
    y = d.year if d.month >= 7 else d.year - 1
    return f"{y}/{(y + 1) % 100:02d}"


def game_title(e: Event, score: str = "") -> str:
    """Mängulehe pealkiri: „Kodu – Külaline | Liiga | 28. nov 19:00 | Toimumiskoht“ (kõige olulisem ees).
    Võistlusel (ürituse ala): „Iluuisutamine: Eesti noorte Meistrivõistlused 2027 | 23.–24. jaan | Tondiraba jäähall“."""
    if e.sport in EVENT_SPORTS and not e.away:
        name, when = event_name(e), date_range(e)
        if not e.time_tbc and not e.end:
            when += f" {e.start:%H:%M}"
        for parts in ((name, when, e.venue or e.city), (name, when)):
            title = " | ".join(x for x in parts if x)
            if len(title) <= TITLE_MAX:
                return title
        return title[:TITLE_MAX - 1].rsplit(" ", 1)[0].rstrip(" |,–-:") + "…"
    when = f"{e.start.day}. {SHORT_MONTHS[e.start.month - 1]}"
    if not e.time_tbc and not e.end:
        when += f" {e.start:%H:%M}"
    name = matchup(e) + (f" {score}" if score else "")
    place = e.venue or e.city
    # otsingutulemuses jääb nähtavale ~60–70 märki: kõigepealt jääb ära koht, siis liiga, viimaks lõigatakse nimi
    for parts in ((name, e.league, when, place), (name, e.league, when), (name, when)):
        title = " | ".join(x for x in parts if x)
        if len(title) <= TITLE_MAX:
            return title
    return title[:TITLE_MAX - 1].rsplit(" ", 1)[0].rstrip(" |,–-") + "…"


def event_ld(e: Event, url: str, image: str = "") -> str:
    """schema.org SportsEvent (JSON-LD) mängulehele. Võistkonnad ainult meeskonnamängul; koht ainult siis, kui see on teada;
    kellaajata mängul ainult kuupäev. image = mängu OG-pilt või üldine og.png; organizer = liiga; performer = võistkonnad.
    Teadlikult puudu: endDate (mängu lõppu allikad ei anna, ühepäevasel ei mõelda välja) ja offers (piletiandmeid ei ole)."""
    start = e.start.date().isoformat() if e.time_tbc else e.start.isoformat(timespec="minutes")
    data: dict = {"@context": "https://schema.org", "@type": "SportsEvent", "name": matchup(e), "url": url,
                  "startDate": start, "sport": SPORTS[e.sport],
                  "eventStatus": "https://schema.org/EventScheduled",
                  "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
                  "description": f"{SPORTS[e.sport]}, {e.league}"}
    if e.end:
        data["endDate"] = e.end
    if e.venue or e.city:
        place: dict = {"@type": "Place", "name": e.venue or e.city}
        if e.city:
            place["address"] = {"@type": "PostalAddress", "addressLocality": e.city, "addressCountry": "EE"}
        data["location"] = place
    if image:
        data["image"] = image
    if e.league:
        organizer: dict = {"@type": "Organization", "name": e.league}
        parts = urlsplit(e.url)
        if parts.scheme == "https" and parts.netloc:   # liiga allika sait (liit, klubi, korraldaja): Search Console'i soovitus organizer.url
            organizer["url"] = f"https://{parts.netloc}/"
        data["organizer"] = organizer
    if e.away and e.sport not in EVENT_SPORTS:
        home, away = {"@type": "SportsTeam", "name": e.home}, {"@type": "SportsTeam", "name": e.away}
        data["homeTeam"], data["awayTeam"], data["performer"] = home, away, [home, away]
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


EILE_PAEVI = 7            # /eile/: nii kaugelt otsitakse viimast tulemustega päeva
EILE_TASEMED = (1, 2, 5)  # tipp- ja esiliigad ning koondised (noored ja madalamad liigad on mängude lehtedel)


def eile_leht(overview, events: dict, today: date) -> dict:
    """/eile/ andmed: {"paev", "eile" (kas see on eile), "pealkiri", "alad": [{"key", "name", "mangud": [{"tekst", "liiga", "href"}]}]}.
    Päev = viimane päev enne tänast (kuni EILE_PAEVI), kus on tulemusega mänge; ilma ülevaateta tühi loend."""
    recs = [r for r in (overview.recs.values() if overview else []) if r.t and r.id in events and r.level in EILE_TASEMED
            and today - timedelta(days=EILE_PAEVI) <= r.start.date() < today]
    paev = max((r.start.date() for r in recs), default=None)
    alad = []
    for sport in SPORTS:
        rr = sorted((r for r in recs if r.start.date() == paev and r.sport == sport), key=lambda r: (r.level, r.liiga, r.start, r.id))
        if rr:
            alad.append({"key": sport, "name": SPORTS[sport],
                         "mangud": [{"tekst": kokkuvote.pealkiri(overview, r), "liiga": r.liiga, "href": f"../m/{r.id}/"} for r in rr]})
    on_eile = paev == today - timedelta(days=1)
    kp = et_date(paev) if paev else ""
    pealkiri = f"Eile Eestis: tulemused ({kp})" if on_eile else (f"Viimased tulemused ({kp})" if paev else "Viimased tulemused")
    return {"paev": kp, "eile": on_eile, "pealkiri": pealkiri, "alad": alad, "n": sum(len(a["mangud"]) for a in alad)}


def write_lopueksam(out: Path) -> None:
    """Lõpueksami trenn /lopueksam/: omaniku sõprade laste matemaatika- ja eesti keele trenn (omanik 2026-12-04).

    Eraldiseisev nagu praktikum: noindex, ei ole menüüs ega saidikaardis. Lapse leht /lopueksam/<KOOD>/ tehakse
    mallist _laps.html. Uut koodi ei pea kuhugi lisama (omanik 2026-12-11): kui kausta pole, näitab 404.html sama
    malli (laps-mall.html) selle koodiga. lapsed.txt koodidele tehakse lisaks päris kaustad (ka väiketähtedega).
    Kõigil lastel on kõik kolm kaarti: matemaatika, eesti keel ja riigieksam. Edetabel: lt.js ja LOEMIND.md.
    """
    src = SITE / "lopueksam"
    dst = out / "lopueksam"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("_*", "*.md", "lapsed.txt"))
    tpl = (src / "_laps.html").read_text(encoding="utf-8")
    (dst / "laps-mall.html").write_text(tpl, encoding="utf-8")   # 404.html asendab {{KOOD}}
    for kood in (src / "lapsed.txt").read_text(encoding="utf-8").split():
        if not re.fullmatch(r"[A-Z]{2,3}", kood):
            raise ValueError(f"lopueksam/lapsed.txt: vigane kood {kood!r} (2–3 suurtähte)")
        page = tpl.replace("{{KOOD}}", kood)
        for folder in {kood, kood.lower()}:   # GitHub Pages eristab suurtähti: /JK/ ja /jk/ mõlemad
            (dst / folder).mkdir(exist_ok=True)   # exist_ok: Windowsis on JK ja jk sama kaust
            (dst / folder / "index.html").write_text(page, encoding="utf-8")


def render(events: list[Event], cfg: dict, today: date, out: Path = DIST,
           watch: dict[tuple[str, str], list[dict]] | None = None,
           channel_types: dict[str, str] | None = None, also: dict[str, list[dict]] | None = None,
           all_games: list[Event] | None = None, ics_seqs: dict[str, int] | None = None,
           foreign: list[dict] | None = None, weather: dict[str, dict] | None = None,
           votan: tuple[str, list] | None = None, salvesta_eelkysimused: bool = False) -> int:
    """all_games: lisaks `events`-ile kõik teadaolevad (möödunud) mängud arhiivist: neile tehakse mängulehed.
    watch: (ala, liiga) → ülekandjad (ulekanded.league_channels); mängu lehel „Selle liiga mänge on näidanud“.
    channel_types: kanal → "tv" / "veeb" (ulekanded.channel_types): ülekande ikoon ja tekst."""
    watch = watch or {}
    foreign = foreign or []
    votan_state = votan[0] if votan else "off"   # „Võtan osa“ (votan_osa/): off | peidetud | avalik
    weather = weather or {}   # mängu id → ilmaprognoos (ilm.py); tühi, kui ei saanud (võrguta ehitus, viga)
    channel_types = channel_types if channel_types is not None else ulekanded.channel_types(ulekanded.load())
    site_cfg = cfg.get("site", {})
    default_level = int(site_cfg.get("default_level", DEFAULT_LEVEL))
    levels = levels_for(default_level)
    days_ahead = int(site_cfg.get("days_ahead", 14))
    base_url = site_cfg.get("base_url", "").rstrip("/") + "/"
    days_back = int(site_cfg.get("days_back", 14))  # möödunud päevad jäävad nähtavale (mängud arhiivist)
    days = [today + timedelta(days=i) for i in range(-days_back, days_ahead + 1)]
    today_i = days_back  # tänase päeva koht `days` loendis (avaleht, kanooniline aadress)
    geo = Geo(cfg)
    regions = regions_for(events, geo)

    def in_region(e: Event, r: Region) -> bool:
        if r.kind == "all":
            return True
        er = geo.region_of(e.city)
        return er is not None and er.slug == r.slug

    links = [{"sport": l["sport"], "label": SPORTS[l["sport"]], "url": l["url"],
              "note": l.get("note", ""), "link_text": l.get("link_text", "")} for l in cfg.get("external_link", [])]
    sport_notes = {n["sport"]: n for n in cfg.get("sport_note", [])}
    external = {l["sport"] for l in links}

    # millised alad on igal tasemel olemas (filtrinupud on alati nähtaval, ka siis kui mänge pole)
    cov = coverage(cfg)
    sports_at = {1: [r["key"] for r in cov if r["top"] and r["key"] not in external],
                 2: [r["key"] for r in cov if r["low"] and r["key"] not in external],
                 3: [r["key"] for r in cov if r["minor"] and r["key"] not in external],
                 4: [r["key"] for r in cov if r["youth"] and r["key"] not in external],
                 5: [r["key"] for r in cov if r["national"] and r["key"] not in external]}
    # "Kõik liigad": kõigi nähtavate tasemete alad, igaüks korra, tabeli järjekorras
    sports_at[0] = [k for k in dict.fromkeys(s for lvl, lv in LEVELS.items()
                                              if lvl in sports_at and not lv.get("hidden") for s in sports_at[lvl])]

    def on_level(e: Event, level: int) -> bool:
        if LEVELS[level].get("all"):
            return not LEVELS[e.level].get("hidden")
        return e.level == level

    def offseason_note(sport: str) -> str:
        """Kui ala ükski allikas pole hooajas: "Jalgpalli hooaeg algab märtsis." """
        # terve aasta allikad (koondised) ei ütle midagi liigahooaja kohta
        srcs = [s for s in cfg.get("source", [])
                if s.get("enabled", True) and s.get("sport") == sport and not s.get("year_round")]
        if not srcs or any(cfgmod.in_season(s, today) for s in srcs):
            return ""
        starts = sorted(int(start[-5:-3]) for s in srcs for start, _ in s.get("seasons", []))
        upcoming = [m for m in starts if m > today.month] or starts
        return f"{SPORT_GEN[sport].capitalize()} hooaeg algab {MONTHS_IN[upcoming[0] - 1]}." if upcoming else ""

    env = Environment(loader=FileSystemLoader(SITE), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    env.filters["et_date"] = et_date
    env.filters["share_text"] = share_text
    env.filters["matchup"] = matchup
    env.filters["discipline"] = event_discipline
    env.filters["when_where"] = when_where
    env.filters["event_day"] = event_day
    env.filters["date_span"] = date_span
    env.filters["watch"] = lambda e: watch.get((e.sport, e.league), [])
    env.filters["also"] = lambda e: (also or {}).get(e.id, [])
    env.filters["watch_kind"] = lambda e, past: ulekanded.watch_kind(e.video_by, past, channel_types)
    env.filters["watch_kind_by"] = lambda by: ulekanded.watch_kind(by, False, channel_types or {})
    tpl = env.get_template("day.html")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    # Eraldiseisev praktikumi alamleht ei kuulu navigatsiooni ega saidikaarti.
    shutil.copytree(SITE / "praktikum", out / "praktikum")
    write_lopueksam(out)
    shutil.copytree(SITE / "vendor", out / "vendor")   # Leaflet (kaardileht), oma koopia: ei sõltu kolmanda poole CDN-ist
    for asset in ("app.js", "og.png", "paise.webp", "favicon.svg"):
        shutil.copy(SITE / asset, out / asset)
    for asset in ("style.css", "kalender.js"):  # alade värvid ja nimed tulevad registrist (sports.toml)
        (out / asset).write_text(sports.fill((SITE / asset).read_text(encoding="utf-8")), encoding="utf-8")

    # mängud päeva kaupa (14 päeva aken)
    # mitmepäevane üritus on igal oma päeval
    window = {d: [] for d in days}
    for e in events:
        d = e.start.date()
        while d <= e.last_day:
            if d in window:
                window[d].append(e)
            d += timedelta(days=1)

    def order(e: Event, d: date) -> tuple:
        # kellaajaga read kellaaja järgi; kellaajata ja mitmepäevase ürituse järgmised päevad lõpus
        later = e.start.date() < d
        return (e.time_tbc or later, e.start.time() if not later else datetime.min.time(), e.sport, e.home)

    foreign_by_day = valismangud.by_day(foreign, days)   # Eesti meeskonnad välismaal (telekavast): iga päeva lõpus eraldi osa

    def by_day_for(level: int, r: Region) -> dict[date, list[Event]]:
        return {d: sorted((e for e in window[d] if on_level(e, level) and in_region(e, r)),
                          key=lambda e, d=d: order(e, d)) for d in days}

    now = datetime.now(TALLINN)
    common = dict(
        sports=SPORTS, sport_in=SPORT_IN, event_sports=EVENT_SPORTS, links=links, sport_notes=sport_notes, today=today, default_slug=Geo.default_slug, default_level=default_level,
        level_prefixes=json.dumps({str(k): v["prefix"] for k, v in levels.items()}),
        updated=f"{now.day}.{now.month:02d} kell {now:%H:%M}", built=today.isoformat(),
        analytics_enabled=site_cfg.get("analytics_enabled", False),
        analytics_token=site_cfg.get("analytics_token", ""), base_url=base_url,
        google_verification=site_cfg.get("google_site_verification", ""),
        contact_url=site_cfg.get("contact_url", ""), watch_types=ulekanded.TYPES,
        sport_block={k: SPORT_BLOCK.get(k, v) for k, v in SPORTS.items()}, webcal_base=ics.webcal(base_url),
        ilm=weather, ilm_attribution=ilm.ATTRIBUTION, votan_public=votan_state == "avalik",
    )

    urls: list[str] = []
    for level, lv in levels.items():
        # samad piirkonnad mõlemal tasemel, et linna/taseme vahetus ei viiks olematule lehele
        region_days = {r.slug: by_day_for(level, r) for r in regions}
        # valikute numbrid: tulevased mängud (täna + 14 päeva), möödunud päevi ei loeta
        region_list = [{"slug": r.slug, "name": r.name, "prefix": r.prefix, "kind": r.kind,
                        "count": sum(len(v) for d, v in region_days[r.slug].items() if d >= today)} for r in regions]
        level_list = [{"level": k, "name": v["name"], "prefix": v["prefix"], "current": k == level,
                       "count": sum(1 for d in days if d >= today for e in window[d] if on_level(e, k))}
                      for k, v in levels.items() if not v.get("hidden") or k == level]
        for r in regions:
            by_day = region_days[r.slug]
            present: dict[str, int] = {}  # ala → tulevaste mängude arv (täna + 14 päeva)
            for d, lst in by_day.items():
                if d >= today:
                    for e in lst:
                        present[e.sport] = present.get(e.sport, 0) + 1
            filters = []
            for s in sports_at[level]:
                if s in present:
                    filters.append({"key": s, "label": SPORTS[s], "none": False, "msg": "", "count": present[s]})
                else:
                    # "saalihokimänge" (kõik liigad) või "saalihoki tippvõistlusi"
                    if s in EVENT_SPORTS:  # "motospordivõistlusi" (üritustel pole liigasid)
                        games = f"{SPORT_GEN[s]}võistlusi"
                    else:
                        games = f"{SPORT_GEN[s]}mänge" if lv.get("all") else f"{SPORT_GEN[s]} {lv['many']}"
                    msg = offseason_note(s) or f"Järgmise kahe nädala jooksul ei ole {r.in_form} {games}."
                    filters.append({"key": s, "label": SPORTS[s], "none": True, "msg": msg, "count": 0})
            day_list = [{"date": d, "label": et_date(d), "short": SHORT_WEEKDAYS[d.weekday()],
                         "past": d < today, "count": len(by_day[d]),
                         "sports": sorted({e.sport for e in by_day[d]})} for d in days]
            prefix = lv["prefix"] + r.prefix
            rdir = out / prefix if prefix else out
            rdir.mkdir(parents=True, exist_ok=True)
            depth = prefix.count("/")  # mitu kausta sügavamal kui lehe juur
            for i, d in enumerate(days):
                ctx = dict(
                    common, region=r, regions=region_list, level=level, level_info=lv, levels=level_list,
                    show_city=r.kind != "city",
                    filters=filters, sport_menu=sport_menu(filters), days=day_list,
                    day=d, past=d < today, events=by_day[d], valis=foreign_by_day[d],
                    prev_day=days[i - 1] if i > 0 else None,
                    next_day=days[i + 1] if i + 1 < len(days) else None,
                    next_games=next((x for x in days[i + 1:] if x >= today and by_day[x]), None),
                )
                page_dir = rdir / d.isoformat()
                page_dir.mkdir()
                index_url = f"{base_url}{prefix}"
                url = f"{base_url}{prefix}{d.isoformat()}/"
                # tänase päeva kuupäevaleht on sama sisu mis piirkonna avaleht → kanooniline on avaleht
                (page_dir / "index.html").write_text(
                    tpl.render(ctx, root="../" * (depth + 1), here="../", canonical=index_url if i == today_i else url,
                               is_index=False),
                    encoding="utf-8")
                # sitemap: avalehed alati, kuupäevalehed ainult siis, kui seal on mänge (tühje lehti ei pakuta);
                # möödunud päevi ei paku (neil on noindex)
                # "Kõik liigad" kordab teiste tasemete sisu: otsingumootorile ei paku
                if i > today_i and by_day[d] and not lv.get("all"):
                    urls.append(url)
                if i == today_i:
                    (rdir / "index.html").write_text(
                        tpl.render(ctx, root="../" * depth, here="", canonical=index_url, is_index=True),
                        encoding="utf-8")
                    if not lv.get("all") or (r.slug == Geo.default_slug and level == default_level):   # avaleht on indekseeritav
                        urls.append(index_url)

    # --- mängulehed /m/<id>/ ja ala- ja liigalehed (/<ala>/, /<ala>/<liiga>/) ---
    # Mängulehed on KÕIGIL teadaolevatel mängudel: tulevastel (ka päevaakna taga) ja möödunud mängudel arhiivist
    # (link ei anna 404, leht on „toimunud“, noindex). Ala- ja liigalehed loetlevad eelseisvad mängud ja on
    # mängulehtede sisemiste linkide siht. Peidetud tasemete (level 3) mänge ala- ja liigalehtedel pole.
    all_game_events: dict[str, Event] = {}
    for e in list(all_games or []) + list(events):
        all_game_events[e.id] = e   # praegused andmed (events) on viimane ja kirjutavad arhiivi kirje üle

    def listed(e: Event) -> bool:
        return not LEVELS[e.level].get("hidden")

    reserved = {"m", "info", "meistrivoistlused", "praktikum", "lopueksam", "prince2", "kaart", "analuus", "liigad", "meeskond", "kalendrid", "ics", "vendor", "eile", *(lv["slug"] for lv in LEVELS.values()), *(r.slug for r in regions)}
    clash = reserved & set(SPORTS)
    if clash:
        raise ValueError(f"ala võti läheb vastuollu lehe kaustaga: {sorted(clash)}")
    leagues: dict[tuple[str, str], str] = {}   # (ala, liiga) → liiga kausta nimi alal
    taken: dict[str, set[str]] = {}
    for e in sorted(all_game_events.values(), key=lambda e: (e.sport, e.league)):
        if not listed(e) or (e.sport, e.league) in leagues:
            continue
        slug, n = slugify(e.league), 2
        while slug in taken.setdefault(e.sport, set()):
            slug, n = f"{slugify(e.league)}-{n}", n + 1
        taken[e.sport].add(slug)
        leagues[(e.sport, e.league)] = slug

    game_tpl = env.get_template("game.html")
    try:   # laskesuusatamise MM-i eelvaade ja kokkuvõte (IBU tulemused, data/ibu.json); viga ei tohi ehitust katki teha
        biathlon = Laskesuusatamine(ibu.load())
    except Exception:  # noqa: BLE001
        log.exception("laskesuusatamise andmete lugemine ebaõnnestus")
        biathlon = None
    try:   # kahevõistluse MK Otepää etapi eelvaade ja kokkuvõte (FIS, data/fis_kahevoistlus.json)
        nordic = Kahevoistlus(fis_nk.load())
    except Exception:  # noqa: BLE001
        log.exception("kahevõistluse andmete lugemine ebaõnnestus")
        nordic = None
    try:   # põhja suusaalade juunioride ja U23 MM (FIS, data/fis_jmm.json)
        jmm = Jmm(fis_jmm.load())
    except Exception:  # noqa: BLE001
        log.exception("juunioride MM-i andmete lugemine ebaõnnestus")
        jmm = None
    try:   # kurlingu turniiri ajalugu riikide kaupa (kurling.toml)
        curling = Kurling(kurling_load())
    except Exception:  # noqa: BLE001
        log.exception("kurlingu andmete lugemine ebaõnnestus")
        curling = None
    try:   # iluuisutamise ajakava ja kokkuvõte (iluuisutamine.toml); viga ei tohi ehitust katki teha
        figure = Iluuisutamine(iluuisutamine_load())
    except Exception:  # noqa: BLE001
        log.exception("iluuisutamise andmete lugemine ebaõnnestus")
        figure = None
    try:   # ujumise Eesti MV kokkuvõte (ametlikud tulemused, data/ujumine.json); viga ei tohi ehitust katki teha
        swim = Ujumine(ujumine.load())
    except Exception:  # noqa: BLE001
        log.exception("ujumise tulemuste lugemine ebaõnnestus")
        swim = None
    try:   # kergejõustiku eelvaade ja kokkuvõte (EKJL tulemuste PDF-id, data/kergejoustik.json)
        athletics = Kergejoustik(kergejoustik.load())
    except Exception:  # noqa: BLE001
        log.exception("kergejõustiku tulemuste lugemine ebaõnnestus")
        athletics = None
    try:   # võistluse teave juhendist (voistlusinfo.toml), kui muud ülevaadet pole
        juhend = voistlusinfo.Voistlusinfo(voistlusinfo.load())
    except Exception:  # noqa: BLE001
        log.exception("võistluse info lugemine ebaõnnestus")
        juhend = None

    def _ulevaade(e):
        u = overview.for_game(e) if overview else None
        for nimi, lisa in (("laskesuusatamise", biathlon), ("iluuisutamise", figure), ("ujumise", swim), ("kahevõistluse", nordic), ("juunioride MM-i", jmm), ("kurlingu", curling),
                           ("kergejõustiku", athletics), ("juhendi", juhend)):
            if u or not lisa:
                continue
            try:
                u = lisa.for_game(e, today)
            except Exception:  # noqa: BLE001
                log.exception("%s ülevaade ebaõnnestus: %s", nimi, e.id)
        return u

    def _kommentaar(u, e) -> dict | None:
        """Agendi kommentaar (võrkpall), ainult kui see läbib automaatse kontrolli praeguse faktilehe vastu; viga ei tohi ehitust katki teha."""
        if not u or e.sport != "vorkpall" or not any(kommentaar.fail(e.id, t).exists() for t in ("enne", "parast")):
            return None
        try:
            k = kommentaar.kehtiv(e.id, faktileht.faktileht(u, e.id))
        except Exception:  # noqa: BLE001
            log.exception("kommentaari kontroll ebaõnnestus: %s", e.id)
            return None
        if not k:
            return None
        return {"fann": [p.strip() for p in k["fann"].split("\n\n") if p.strip()],
                "treener": [p.strip() for p in k["treener"].split("\n\n") if p.strip()], "enne": k["tyyp"] == "enne"}

    try:   # automaatne ülevaade (jalgpall): viga ei tohi lehe ehitust katki teha
        _evs = list(all_game_events.values())
        overview = ulevaade.Ulevaated(_evs, Teams.load().fit(_evs), today, statistika=vorkpall_statistika.load(), valis=load_abroad(),
                                      eelkysimused=eelkysimus.load(), tabelid={**vorkpall_tabelid.load(), **kasipall_tabelid.load()}, kaik={**kasipall_kaik.lae(), **saalihoki_kaik.lae()})
    except Exception:  # noqa: BLE001
        log.exception("ülevaate arvutamine ebaõnnestus")
        overview = None
    if overview:   # „Enne mängu küsisime“: küsimus lukustub mängu algusega; salvestab ainult võrguga ehitus (data/ commit'ib töövoog)
        try:
            uued, muutus = eelkysimus.uuenda(overview, overview.eelkysimused, datetime.now(TALLINN))
            overview.eelkysimused = uued
            if muutus and salvesta_eelkysimused:
                eelkysimus.save(uued)
        except Exception:  # noqa: BLE001
            log.exception("eelküsimuste uuendamine ebaõnnestus")
    team_slugs: dict[tuple[str, str], str] = {}   # (ala, võistkond) → kausta nimi /meeskond/<ala>/<nimi>/
    if overview:
        taken_t: dict[str, set[str]] = {}
        for sport_, team_ in overview.meeskonnad():
            sl, n = slugify(team_), 2
            while sl in taken_t.setdefault(sport_, set()):
                sl, n = f"{slugify(team_)}-{n}", n + 1
            taken_t[sport_].add(sl)
            team_slugs[(sport_, team_)] = sl

    def team_href(sport: str, name: str, liiga: str = "", depth: str = "../../") -> str:
        sl = team_slugs.get((sport, overview.canon(sport, name, liiga))) if overview and name else None
        return f"{depth}meeskond/{sport}/{sl}/" if sl else ""

    # iCal vood (.ics): võistkond, hall, liiga, ala, linn ja üksik mäng; lehed viitavad neile
    ics_feeds: dict = {"files": {}, "paths": {}, "counts": {}, "overview": {"linnad": [], "alad": [], "liigad": [], "hallid": []}}
    try:
        paigad_ics = Paigad.load()

        def ics_geo(e: Event):
            p = paigad_ics.paik_of(e.venue) if (paigad_ics.paigad and e.venue) else None
            return (p.lat, p.lon) if p and p.tapsus == "tapne" else None

        def ics_team_keys(e: Event):
            if not overview or not e.away:
                return []
            return [(e.sport, t) for t in dict.fromkeys((overview.canon(e.sport, e.home, e.league), overview.canon(e.sport, e.away, e.league))) if (e.sport, t) in team_slugs]

        ics_feeds = ics.koosta(list(all_game_events.values()), today=today, base_url=base_url, sports=SPORTS, listed=listed, region_of=geo.region_of,
                               team_keys=ics_team_keys, team_slugs=team_slugs, leagues=leagues, slugify=slugify, geo=ics_geo, seqs=ics_seqs)
    except Exception:  # noqa: BLE001 - kalendrivoo viga ei tohi lehe ehitust katki teha
        log.exception("iCal voogude koostamine ebaõnnestus")
    ics_paths = ics_feeds["paths"]
    if foreign:   # eraldi voog: Eesti meeskonnad välismaal (telekavast); mängu lehte ei ole, link viib kanali kavale
        fev = [e for e in valismangud.to_events(foreign) if e.last_day >= today - timedelta(days=1)]
        if fev:
            ics_feeds["files"]["ics/valismaal.ics"] = ics.calendar(
                "Ela kaasa: Eesti meeskonnad välismaal", fev, base_url=base_url, sports=SPORTS, dtstamp=datetime.now(timezone.utc),
                desc="Eesti meeskondade ja koondiste välismängud telekavast. Info telekavast: kontrolli algusaega.")
            ics_paths[("valis",)] = "ics/valismaal.ics"
            ics_feeds["overview"]["valis"] = {"path": "ics/valismaal.ics", "n": len(fev)}


    for e in sorted(all_game_events.values(), key=lambda e: (e.start, e.id)):
        past = e.last_day < today
        in_window = days[0] <= e.start.date() <= days[-1] or (e.start.date() < days[0] <= e.last_day)
        gd = max(e.start.date(), days[0]) if in_window else e.start.date()
        glv = levels[e.level]
        slug = leagues.get((e.sport, e.league))
        gdir = out / "m" / e.id
        gdir.mkdir(parents=True)
        canonical = f"{base_url}m/{e.id}/"
        og_image = ""
        if not past:   # eelseisva mängu oma eelvaate pilt (mäng, aeg, koht); möödunud ja puuduva Pillow korral üldine og.png
            when = (f"{et_date(e.start.date())} – {et_date(e.last_day)}" if e.end
                    else et_date(e.start.date()) + ("" if e.time_tbc else f" kell {e.start:%H:%M}"))
            png = ogimage.render(matchup(e), when, ", ".join(dict.fromkeys(x for x in (e.venue, e.city) if x)),
                                 e.league, SPORTS[e.sport], sports.COLORS[e.sport])
            if png:
                (gdir / "og.png").write_bytes(png)
                og_image = f"{canonical}og.png"
        (gdir / "index.html").write_text(
            game_tpl.render(common, e=e, root="../../", canonical=canonical, past=past, level_info=glv, day=gd,
                            day_href=f"../../{glv['prefix']}{geo.all.prefix}{gd.isoformat()}/" if in_window else "",
                            league_href=f"../../{e.sport}/{slug}/" if slug else (f"../../{e.sport}/" if listed(e) else ""),
                            sport_href=f"../../{e.sport}/" if listed(e) else "",
                            home_href=team_href(e.sport, e.home, e.league), away_href=team_href(e.sport, e.away, e.league),
                            ics_game=ics_paths.get(("game", e.id)), ics_venue=ics_paths.get(("venue", e.venue)),
                            ics_home=ics_paths.get(("team", e.sport, overview.canon(e.sport, e.home, e.league))) if overview else None,
                            ics_away=ics_paths.get(("team", e.sport, overview.canon(e.sport, e.away, e.league))) if overview and e.away else None,
                            title=game_title(e, e.result.replace("-", ":")), ld=event_ld(e, canonical, og_image or f"{base_url}og.png"),
                            event_intro=event_description(e, past) if e.sport in EVENT_SPORTS and not e.away else "",
                            mv_href="../../meistrivoistlused/" if listed(e) and championship_kind(e) else "",
                            og_image=og_image, ulevaade=_ulevaade(e), wx=weather.get(e.id),
                            kommentaar=_kommentaar(overview, e)),
            encoding="utf-8")
        if not past and listed(e):
            urls.append(canonical)

    # spordikaart /kaart/ (paigad.toml + mängude ajad; analuus/kaart.py): ainult kui toimumiskohtade tabel on olemas
    try:
        cities = [{"slug": c["slug"], "name": name} for name, c in geo.cities.items()]
        if kaart.ehita(out, env, common, list(all_game_events.values()), today, base_url, urls, cities=cities):
            log.info("Kaardileht /kaart/ tehtud")
    except Exception:  # noqa: BLE001 - kaardi viga ei tohi lehe ehitust katki teha
        log.exception("kaardi ehitamine ebaõnnestus")

    lood_ctx = mudel_ctx = kodu_ctx = None   # /analuus/: nädala lood ja mudeli tulemuslikkus (viga ei tohi lehe ehitust katki teha)
    try:
        _evs2 = list(all_game_events.values())
        _teams = Teams.load().fit(_evs2)
        lood_ctx = nadalaraport.lehe_lood(nadalaraport.koosta(_evs2, _teams, *nadalaraport.viimane_nadal(today)))
        mudel_ctx = tulemuslikkus.koosta(lood_mod.mangud(_evs2, _teams))
        kodu_ctx = kodueelis.koosta(_evs2, Paigad.load(), _teams, SPORTS)
    except Exception:  # noqa: BLE001
        log.exception("analüüsi lehe arvutamine ebaõnnestus")
    kaart.ehita_analuus(out, env, common, base_url, lood_ctx, mudel_ctx, urls, kodu_ctx)

    list_tpl = env.get_template("list.html")

    def sport_page(path: Path, root: str, canonical: str, heading: str, title: str, description: str,
                   rows: list[Event], subleagues: list[dict], parent: dict | None, sport: str, table: dict | None = None,
                   ics_path: str | None = None) -> None:
        shown = rows[:LIST_LIMIT]
        path.mkdir(parents=True, exist_ok=True)
        (path / "index.html").write_text(
            list_tpl.render(common, root=root, canonical=canonical, heading=heading, title=title,
                            description=description, rows=shown, more=len(rows) - len(shown), subleagues=subleagues,
                            parent=parent, sport=sport, table=table, ics_path=ics_path, noindex=not rows and not table),
            encoding="utf-8")
        if rows or table:
            urls.append(canonical)

    def next_text(rows: list[Event]) -> str:
        if not rows:
            return ""
        n = rows[0]
        return f" Järgmine: {matchup(n)}, {when_where(n)}."

    liigad: list[dict] = []   # /liigad/ ülevaate leht: ala → liigad
    for sport, sport_name in SPORTS.items():
        sev = [e for e in all_game_events.values() if e.sport == sport and listed(e)]
        if not sev:
            continue
        one, many = ("võistlust", "võistlusi") if sport in EVENT_SPORTS else ("mängu", "mänge")
        plural = "võistlused" if sport in EVENT_SPORTS else "mängud"
        up = sorted((e for e in sev if e.last_day >= today), key=lambda e: (e.start, e.id))
        subs = []
        for (sp, league), slug in sorted(leagues.items(), key=lambda kv: kv[0][1]):
            if sp != sport:
                continue
            lup = sorted((e for e in sev if e.league == league and e.last_day >= today), key=lambda e: (e.start, e.id))
            tabel = overview.tabel(sport, league) if overview else None
            for row in (tabel or {}).get("rows", []):
                row["href"] = f"../../meeskond/{sport}/{team_slugs[(sport, row['team'])]}/" if (sport, row["team"]) in team_slugs else ""
            subs.append({"name": league, "href": f"{slug}/", "count": len(lup), "tabel": bool(tabel)})
            desc = (f"{league}: {len(lup)} eelseisvat {one} Eestis." if lup
                    else f"{league}: eelseisvaid {many} praegu pole.") + next_text(lup)
            kaetud = covered_teams(lup)   # ausalt: kui kalendris on vaid mõne meeskonna mängud, ütleme seda
            if kaetud:
                desc += " Kalendris on ainult meeskondade mängud: " + ", ".join(kaetud) + "."
            sport_page(out / sport / slug, "../../", f"{base_url}{sport}/{slug}/", league,
                       f"{league} ajakava: eelseisvad {plural} Eestis ({sport_name.lower()})", desc,
                       lup, [], {"name": sport_name, "href": "../"}, sport,
                       table=tabel, ics_path=ics_paths.get(("league", sport, league)))
        desc = (f"{sport_name}: {len(up)} eelseisvat {one} Eestis, kohapeal vaatamiseks." if up
                else f"{sport_name}: eelseisvaid {many} praegu pole.") + next_text(up)
        sport_page(out / sport, "../", f"{base_url}{sport}/", sport_name,
                   f"{sport_name} Eestis: eelseisvad {plural} ja ajakava", desc, up, subs, None, sport, ics_path=ics_paths.get(("sport", sport)))
        liigad.append({"key": sport, "name": sport_name, "count": len(up), "leagues": sorted(subs, key=lambda x: (-x["count"], x["name"]))})

    (out / "liigad").mkdir(exist_ok=True)
    (out / "liigad" / "index.html").write_text(
        env.get_template("liigad.html").render(common, root="../", canonical=f"{base_url}liigad/", sports=liigad), encoding="utf-8")
    urls.append(f"{base_url}liigad/")

    # /meistrivoistlused/: kõigi alade Eesti meistrivõistlused (ja Eestis peetavad MM/EM) ühes nimekirjas
    champ = [e for e in sorted(all_game_events.values(), key=lambda e: (e.start, e.id)) if listed(e) and championship_kind(e)]
    up_mv = [e for e in champ if e.last_day >= today]
    past_mv = [e for e in champ if today - timedelta(days=MV_PAST_DAYS) <= e.last_day < today][::-1]
    season = season_label(today)
    n_sports = len({e.sport for e in up_mv})
    (out / "meistrivoistlused").mkdir(exist_ok=True)
    (out / "meistrivoistlused" / "index.html").write_text(env.get_template("meistrivoistlused.html").render(
        common, root="../", canonical=f"{base_url}meistrivoistlused/", heading=f"Eesti meistrivõistlused {season}",
        title=f"Eesti meistrivõistlused {season}: kõigi alade ajakava | Ela kaasa",
        description=(f"Eesti meistrivõistlused {season} kõigil aladel ühes nimekirjas: {len(up_mv)} eelseisvat võistlust "
                     f"{n_sports} alal, kuupäevad ja kohad. Vaata, kuhu saab kohapeale vaatama minna."),
        groups=[{"name": "Eesti meistrivõistlused", "rows": [e for e in up_mv if championship_kind(e) == "eesti"]},
                {"name": "Maailma- ja Euroopa meistrivõistlused Eestis", "rows": [e for e in up_mv if championship_kind(e) == "intl"]}],
        past=past_mv), encoding="utf-8")
    urls.append(f"{base_url}meistrivoistlused/")

    # /eile/: viimase tulemustega päeva (kuni EILE_PAEVI tagasi) mängud, igaüks ühe lausega (analuus/kokkuvote.py), lingiga mängu lehele
    try:
        eile = eile_leht(overview, all_game_events, today)
        (out / "eile").mkdir(exist_ok=True)
        (out / "eile" / "index.html").write_text(
            env.get_template("eile.html").render(common, root="../", canonical=f"{base_url}eile/", **eile), encoding="utf-8")
        urls.append(f"{base_url}eile/")
    except Exception:  # noqa: BLE001 - kokkuvõtete viga ei tohi lehe ehitust katki teha
        log.exception("/eile/ lehe tegemine ebaõnnestus")

    # /kalendrid/: kõik kalendrivood ühes kohas (hallidel muidu lehti pole); .ics failid
    (out / "kalendrid").mkdir(exist_ok=True)
    (out / "kalendrid" / "index.html").write_text(
        env.get_template("kalendrid.html").render(common, root="../", canonical=f"{base_url}kalendrid/", kal=ics_feeds["overview"]), encoding="utf-8")
    urls.append(f"{base_url}kalendrid/")

    # „Võtan osa“ (varjatud arendus): ainult kui lüliti on peidetud/avalik; viga ei tohi lehe ehitust katki teha
    if votan_state != "off":
        try:
            n_votan = votan_pages.ehita(out, env, common, votan[1], today, base_url, votan_state, urls)
            log.info("Võtan osa (%s): %d üritust", votan_state, n_votan)
        except Exception:  # noqa: BLE001
            log.exception("„Võtan osa“ lehtede ehitamine ebaõnnestus")
    ics.kirjuta(out, ics_feeds["files"])

    if overview:   # võistkonna lehed /meeskond/<ala>/<nimi>/ (faktid; tugevusnumber ainult lubatud alal ja tasemel)
        team_tpl = env.get_template("meeskond.html")
        sports_with_pages = {sp for sp, _ in leagues}
        for (sport_, team_), sl in team_slugs.items():
            t = overview.meeskonna_leht(sport_, team_)
            if not t:
                continue
            kaust = out / "meeskond" / sport_ / sl
            kaust.mkdir(parents=True, exist_ok=True)
            canon = f"{base_url}meeskond/{sport_}/{sl}/"
            lh = {lg: f"../../../{sport_}/{leagues[(sport_, lg)]}/" for lg in t["liigad"] if (sport_, lg) in leagues}
            (kaust / "index.html").write_text(
                team_tpl.render(common, root="../../../", canonical=canon, t=t, sport_name=SPORTS[sport_], liiga_hrefs=lh,
                                sport_href=f"../../../{sport_}/" if sport_ in sports_with_pages else "", noindex=not t["tulevased"],
                                ics_path=ics_paths.get(("team", sport_, team_))),
                encoding="utf-8")
            if t["tulevased"]:
                urls.append(canon)

    (out / "kalender.json").write_text(
        json.dumps({**calendar_data(events, days[0], days[-1], today, geo, channel_types, also, weather),
                    "valis": valismangud.calendar_rows(foreign, days[0])},
                   ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    upcoming = sorted((e for e in events if e.start.date() >= today), key=lambda e: (e.start, e.id))
    (out / "events.json").write_text(
        json.dumps({"generated": datetime.now(TALLINN).isoformat(timespec="seconds"),
                    "events": [e.to_dict() for e in upcoming]}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    # 404: vana kuupäevaleht (nt eilne) suunatakse sama piirkonna tänasele lehele
    base_path = "/" + base_url.split("://", 1)[1].split("/", 1)[1] if "://" in base_url else "/"
    (out / "404.html").write_text(env.get_template("404.html").render(common, base_path=base_path),
                                  encoding="utf-8")

    # „Meist“ leht
    info_dir = out / "info"
    info_dir.mkdir()
    (info_dir / "index.html").write_text(
        env.get_template("info.html").render(common, root="../", canonical=f"{base_url}info/",
                                             coverage=coverage(cfg), show_minor=not LEVELS[3].get("hidden"),
                                             watch_rows=ulekanded.rows(watch)),
        encoding="utf-8")
    urls.append(f"{base_url}info/")

    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"  <url><loc>{u}</loc></url>" for u in urls]   # lastmod pole: tänane kuupäev kõigil poleks tõene
    sitemap.append("</urlset>")
    (out / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nDisallow: /instagram/\nAllow: /\nSitemap: {base_url}sitemap.xml\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return len(urls)


# Allikate avalehed „Meist“ lehe jaoks: ala → [(nimi, URL), ...] (registris `sources`)
SOURCE_SITES = sports.SOURCE_SITES


# „Meist“ tabelis: alad või nende osad, mille suuremad võistlused lisatakse käsitsi (kasitsi.toml), mitte adapteriga
# (registris `manual`)
MANUAL_COVERAGE = sports.MANUAL_COVERAGE


def coverage(cfg: dict) -> list[dict]:
    """„Meist“ lehe tabel: ala, kõrgliigad (top), esiliigad (low), madalamad liigad (minor), noored (youth), koondised (national), allikas."""
    from scrapers import saalihoki_meistriliiga as floorball

    column = {1: "top", 2: "low", 3: "minor", 4: "youth", 5: "national"}
    rows: dict[str, dict] = {}
    for src in cfg.get("source", []):
        if not src.get("enabled", True) or src.get("manual"):
            continue  # käsitsi lisatud üritustel pole oma ala ega liigat
        sport = src["sport"]
        row = rows.setdefault(sport, {"key": sport, "sport": SPORTS[sport], "top": [], "low": [], "minor": [], "youth": [], "national": [],
                                      "source": SOURCE_SITES.get(sport, [])})
        if src.get("competitions"):
            for c in src["competitions"]:
                row[column[c.get("level", 1)]].append(c["league"])
        elif sport == "saalihoki":
            for league, level in floorball.LEAGUES.values():
                row[column[level]].append(league)
        else:
            row["top"].append(src.get("league", ""))
    for sport, text in MANUAL_COVERAGE.items():  # käsitsi (kasitsi.toml, otsinguagent) kaetud alad ja osad
        rows.setdefault(sport, {"key": sport, "sport": SPORTS[sport], "top": [], "low": [], "minor": [], "youth": [],
                                "national": [], "source": SOURCE_SITES.get(sport, [])})["top"].append(text)
    for row in rows.values():  # sama liiga mitmest allikast (nt Kalev ja Tartu Ülikool) ainult üks kord
        for col in column.values():
            row[col] = list(dict.fromkeys(row[col]))
    return [rows[s] for s in SPORTS if s in rows]


# --- Käivitamine ------------------------------------------------------------

def votan_osa_state_safe(cfg: dict) -> str:
    """„Võtan osa“ lüliti; vigane väärtus seadistuses ei tohi kogu ehitust peatada (kasutatakse „off“)."""
    try:
        return votan_osa.state(cfg)
    except ValueError:
        log.exception("config.toml [features] votan_osa on vigane, kasutan „off“")
        return "off"


KOGUTUD = DATA / "kogutud.txt"   # viimase võrguga kogumise kuupäev (Tallinna aeg)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="ära tee võrgupäringuid")
    parser.add_argument("--eelvaade", action="store_true", help="varjatud eelvaade: noindex kõigil lehtedel, robots keelab, saidikaarti pole, funktsioonid „Võtan osa“ sees")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    cfg = cfgmod.load()
    if args.eelvaade and votan_osa_state_safe(cfg) == "off":   # varjatud eelvaade: „Võtan osa“ vähemalt peidetuna sees (avalikus ehituses järgib config.toml [features])
        cfg.setdefault("features", {})["votan_osa"] = "peidetud"
    venues = Venues.load()
    today = datetime.now(TALLINN).date()
    http = cfg.get("http", {})
    fetcher = None if args.offline else Fetcher(
        cfgmod.user_agent(cfg), delay=http.get("delay", 3.0), host_delays=http.get("host_delays", {}),
        timeout=http.get("timeout", 20.0), retries=http.get("retries", 3))

    videos: dict[str, dict] = {}
    events, report = collect(cfg, venues, fetcher, today, videos=videos)
    if fetcher is not None:   # tänane kogumine tehtud: hiljem samal päeval jooksev ajastatud ehitus ei küsi allikaid uuesti (build.yml)
        KOGUTUD.write_text(today.isoformat() + "\n", encoding="utf-8")
    try:
        # möödunud päevad (nt allikad, mis näitavad ainult tulevasi mänge): arhiivist; praegused andmed on eespool
        have = {e.id for e in events}
        events += [e for e in archive.past_events(today, int(cfg.get("site", {}).get("days_back", 14)))
                   if e.id not in have]
    except Exception:  # noqa: BLE001 - arhiivi viga ei tohi lehe ehitust takistada
        log.exception("möödunud mängude lugemine arhiivist ebaõnnestus")
    events, dupes = dedupe(events)
    events, asendatud = paevakava_asendab(events)
    try:   # kellaajata võistlusele juhendi algusaeg (voistlusinfo.toml)
        events, n_aeg = voistlusinfo.rakenda_kellaaeg(events, voistlusinfo.load())
        if n_aeg:
            log.info("Juhendi järgi lisatud kellaaeg: %d võistlust", n_aeg)
    except Exception:  # noqa: BLE001
        log.exception("võistluse info kellaaja lisamine ebaõnnestus")
    if asendatud:
        log.info("Päevakavaga asendatud mitmepäevaseid võistlusi: %d", asendatud)
    if dupes:
        log.info("Eemaldasin %d topelt mängu (sama mäng mitmest allikast)", dupes)
    watch: dict = {}
    foreign: list[dict] = valismangud.load()   # Eesti meeskonnad välismaal (telekavast); võrguga ehitus uuendab
    ul_cfg: dict = {}
    also: dict = {}
    try:
        ul_cfg = ulekanded.load()
        links = ulekanded.load_links()
        if fetcher is not None:
            # ülekandjate kavad (Delfi TV …) → mängude otseülekande lingid (data/ulekanded.json)
            streams, kava_report = ulekanded.fetch_streams(ul_cfg, fetcher)
            # kava rida, mida ühegi allika mäng ei kata ja mille koduhall on teada → mäng „kava järgi“
            games = ulekanded.unmatched_games(events, streams, ul_cfg)
            # saaliga mängud normaliseeritakse nagu muud; saalita mäng (koduhalli tabelis ainult linn) jääb saalita
            extra = only_estonia([e for e in games if e.venue], venues, Geo(cfg)) + [e for e in games if not e.venue]
            if extra:
                events, _ = dedupe(events + extra)
                log.info("Lisasin %d mängu ülekannete kava järgi", len(extra))
            new = ulekanded.match(events, streams + ulekanded.manual_streams(ul_cfg))
            # tulevaste päevade seos kustub, kui see enam kavas / ulekanded.toml-is pole (kavata kanalid
            # loetakse alati „värskeks“: nende allikas on ulekanded.toml ja mängude enda lingid)
            refreshed = ({r["channel"] for r in kava_report if r["status"] == "ok"}
                         | {k["nimi"] for k in ul_cfg.get("kanal", []) if not k.get("kava")})
            links = ulekanded.update_links(links, {**videos, **new}, today, refreshed)
            ulekanded.save_links(links)
            for r in kava_report:
                r["saved"] = sum(1 for v in new.values()
                                 if r["channel"] in [v["video_by"]] + [x["video_by"] for x in v.get("also", [])])
            report.extend(kava_report)
            foreign = valismangud.update(foreign, valismangud.valjavota(streams, events, ul_cfg), today,
                                         refreshed=refreshed, days_back=int(cfg.get("site", {}).get("days_back", 14)))
            valismangud.save(foreign)
        events = ulekanded.apply(events, links)
        also = ulekanded.also(links)
        # kes mida näitab: käsitsi teadaolev (ulekanded.toml) + mängudest õpitu (arhiiv + praegused andmed)
        watch = ulekanded.league_channels(
            ul_cfg, ulekanded.apply(archive.past_events(today, ulekanded.LEARN_DAYS), links) + events)
    except Exception:  # noqa: BLE001 - ülekannete info viga ei tohi lehe ehitust takistada
        log.exception("ülekannete info koostamine ebaõnnestus")
    try:
        # möödunud mängud arhiivist: neile jäävad mängulehed alles (aadress ei anna 404)
        old_games = archive.past_events(today, 3650)
    except Exception:  # noqa: BLE001 - arhiivi viga ei tohi lehe ehitust takistada
        log.exception("arhiivi mängulehtede lugemine ebaõnnestus")
        old_games = []
    try:
        seqs = archive.change_counts()
    except Exception:  # noqa: BLE001
        log.exception("arhiivi muudatuste arv ebaõnnestus")
        seqs = {}
    weather: dict[str, dict] = {}
    try:   # ilmaprognoos (Open-Meteo): päring ainult võrguga ehitusel, võrguta ehitus võtab sama päeva salvestatud; viga ei tohi ehitust katki teha
        if fetcher is not None:
            weather = ilm.koosta(events, Paigad.load(), fetcher, today)
            if weather:
                ilm.salvesta(weather, today)
        else:
            weather = ilm.lae(today)
    except Exception:  # noqa: BLE001
        log.exception("ilmaprognoosi koostamine ebaõnnestus")
    if fetcher is not None:   # võrkpalli meeskonnastatistika (valitud meeskonnad): ainult võrguga ehitusel; viga ei tohi lehe ehitust katki teha
        try:
            uut = vorkpall_statistika.uuenda(events, Teams.load().fit(events), vorkpall_statistika.tracked(cfg), fetcher, today=today,
                                               liigad=vorkpall_statistika.tracked_leagues(cfg))
            log.info("Võrkpalli statistika: %d uut mängu", uut)
        except Exception:  # noqa: BLE001
            log.exception("võrkpalli statistika toomine ebaõnnestus")
        try:   # käsipalli mängu käik (Balti liiga): üks päring peetud mängu kohta, ainult puuduvatele
            log.info("Käsipalli käik: %d uut mängu", kasipall_kaik.uuenda(events, fetcher, today=today))
        except Exception:  # noqa: BLE001
            log.exception("käsipalli käigu toomine ebaõnnestus")
        try:   # saalihoki protokoll (väravad, karistused): üks päring peetud mängu kohta (tase 1–2), ainult puuduvatele
            log.info("Saalihoki käik: %d uut mängu", saalihoki_kaik.uuenda(events, fetcher, today=today))
        except Exception:  # noqa: BLE001
            log.exception("saalihoki käigu toomine ebaõnnestus")
        try:   # võrkpalli ametlikud tabelid („mis on kaalul“): üks päring liiga kohta
            log.info("Võrkpalli tabelid: %d liigat", vorkpall_tabelid.uuenda(cfg, fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("võrkpalli tabelite toomine ebaõnnestus")
        try:   # kahevõistluse MK tulemused ja üldarvestus (FIS): ainult lõppenud ja salvestamata võistlused
            log.info("Kahevõistlus (FIS): %d uut tulemust", fis_nk.uuenda(fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("kahevõistluse tulemuste toomine ebaõnnestus")
        try:   # põhja suusaalade juunioride ja U23 MM-i tulemused (FIS): mullune üks kord, tänavune alates algusest
            log.info("Juunioride MM (FIS): %d uut tulemust", fis_jmm.uuenda(fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("juunioride MM-i tulemuste toomine ebaõnnestus")
        try:   # laskesuusatamise tulemused (IBU): ainult lõppenud ja veel salvestamata võistlused
            log.info("Laskesuusatamine (IBU): %d uut tulemust", ibu.uuenda(fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("laskesuusatamise tulemuste toomine ebaõnnestus")
        try:   # ujumise Eesti MV tulemused (live.swimrankings.net PDF-id): ainult lõppenud ja salvestamata võistlused
            log.info("Ujumine (Eesti MV): %d uut võistlust", ujumine.uuenda(events + archive.past_events(today, ujumine.PAEVI), fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("ujumise tulemuste toomine ebaõnnestus")
        try:   # kergejõustiku tulemused (ekjl.ee PDF-id, kergejoustik.toml): eelmine kord ja pärast võistlust tänavune
            log.info("Kergejõustik: %d uut tulemuste PDF-i", kergejoustik.uuenda(events + archive.past_events(today, kergejoustik.PAEVI), fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("kergejõustiku tulemuste toomine ebaõnnestus")
        try:   # käsipalli ametlikud tabelid (Balti liiga): üks päring liiga kohta
            log.info("Käsipalli tabelid: %d tabelit", kasipall_tabelid.uuenda(cfg, fetcher, today))
        except Exception:  # noqa: BLE001
            log.exception("käsipalli tabelite toomine ebaõnnestus")
    votan = None   # „Võtan osa“: lüliti config.toml [features] votan_osa (off | peidetud | avalik); off = ei midagi, päringuid ei tehta
    votan_mode = votan_osa_state_safe(cfg)
    if votan_mode != "off":
        try:
            if fetcher is not None:
                votan_events, votan_report = votan_collect.collect(fetcher, events, today, Geo(cfg))
                report.extend(votan_report)
            else:
                votan_events = votan_collect.offline(today)
            votan = (votan_mode, votan_events)
        except Exception:  # noqa: BLE001 - viga ei tohi lehe ehitust katki teha
            log.exception("„Võtan osa“ andmete kogumine ebaõnnestus")
    pages = render(events, cfg, today, watch=watch, channel_types=ulekanded.channel_types(ul_cfg), also=also,
                   all_games=old_games, ics_seqs=seqs, foreign=foreign, weather=weather, votan=votan,
                   salvesta_eelkysimused=not args.offline)
    # Instagrami karussell (nädala Tallinna mängud ja kogu Eesti valik, mitteindekseeritud /instagram/<nädal>/): viga ei tohi lehe ehitust katki teha,
    # töövoog avab vea korral GitHub Issue (fail instagram_viga.txt)
    IG_ERROR.unlink(missing_ok=True)
    try:
        weeks = instagram.avalda(events, today, DIST, sports={s["key"]: s["name"] for s in sports.SPORT_LIST}, colors=sports.COLORS, history=old_games)
        log.info("Instagrami karussell: %s", ", ".join(weeks) or "mänge alla künnise, ei tehtud")
    except Exception as exc:  # noqa: BLE001
        log.exception("Instagrami karusselli genereerimine ebaõnnestus")
        IG_ERROR.write_text(f"{type(exc).__name__}: {exc}\n", encoding="utf-8")
    if args.eelvaade:
        log.info("Eelvaade: %d lehte tehtud otsingumootoritele nähtamatuks", eelvaade.tee_peidetuks(DIST))
    REPORT.write_text(json.dumps({"date": today.isoformat(), "sources": report,
                                  "unknown_venues": sorted(venues.unknown)}, ensure_ascii=False, indent=1),
                      encoding="utf-8")

    log.info("Kokkuvõte (%s):", today.isoformat())
    for r in report:
        extra = f" – {r['error']}" if r["error"] else ""
        log.info("  %-26s %-10s allikas %4d, Eestis %3d%s", r["source"], r["status"], r["fetched"], r["saved"], extra)
    if venues.unknown:
        log.info("  Tundmatud toimumiskohad: %s", ", ".join(sorted(venues.unknown)))
    log.info("  Lehti sitemapis: %d, mänge kokku: %d", pages, len(events))
    return 0


if __name__ == "__main__":
    sys.exit(main())
