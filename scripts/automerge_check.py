"""Otsingu agendi pull request'i automaatse merge'i kontroll (töövoog „Automaatne merge“).

Käivitatakse ALATI main haru koodiga. PR-i failid loetakse andmetena (`git show <sha>:<fail>`),
PR-i koodi ei käivitata, seega ei saa PR kontrolli ennast muuta. PR merge'itakse ainult siis,
kui KÕIK kontrollid läbivad, muidu jääb see omanikule üle vaatamiseks.

Kontrollikihid:
1. Muudetud failid: ainult kasitsi.toml, venues.toml, config.toml ja allikad.toml.
2. config.toml: muutuda tohivad ainult uued kohad [geo.place] all (olemasoleva maakonnaga).
3. venues.toml: olemasolevad saalid muutmata, uusi kuni MAX_NEW_VENUES, linn on Eestis.
4. kasitsi.toml: fail on korrektne (scrapers.kasitsi); olemasolevaid kirjeid ei muudeta; eemaldada
   võib ainult üle 30 päeva vanu; uusi 1..MAX_NEW_EVENTS; algus tänasest kuni MAX_DAYS_AHEAD päeva;
   `added` viimase 3 päeva sees; `note` (hinnang) olemas; saal on teada ja Eestis.
5. Iga uue kirje allikas: robots.txt lubab, leht vastab ja lehel on mängu kuupäev ning
   võistkonna või ürituse nimi.
6. allikad.toml (allikate register): fail on korrektne (allikad.check); kirjeid ei kustutata;
   olemasolevatel kirjetel tohib muuta ainult välju kontrollitud, markus, kuju, robots, kandidaat
   (ja kasutuse "keelatud"-ks); uusi kuni MAX_NEW_SOURCES, nende kasutus on agent, vihje või keelatud
   (adapterit saab märkida ainult omanik). Registri muudatus ei muuda lehte, seega allikat ei avata.
7. ulekanded.toml (ülekanded): fail on korrektne (ulekanded.validate: mängu link on kanali saidil);
   [[kanal]] nimekiri muutmata (uue kanali lisab omanik); olemasolevad [[liiga]] ja [[mang]] kirjed
   muutmata, eemaldada võib ainult möödunud [[mang]] kirjeid; uusi [[liiga]] kuni MAX_NEW_LEAGUE_ROWS,
   uusi [[mang]] kuni MAX_NEW_EVENTS, algus tänasest kuni MAX_BROADCAST_DAYS päeva, `lisatud` viimase
   3 päeva sees, `markus` olemas. Iga uue [[mang]] lingi kohta: robots.txt lubab, leht vastab ja lehel
   on mõlema võistkonna nimi (käändes sobib, nt „Viimsit“).

Kommentaaride agendi PR (haru claude/kommentaarid-*, omaniku otsus 2026-12-22: kommentaarid lähevad ise saidile): kui kõik
muudetud failid on kaustas kommentaarid/, kehtib `evaluate_kommentaarid`: ainult failid `kommentaarid/<id>-<enne|parast>.json`
(1..MAX_NEW_KOMMENTAARID, kustutada ei tohi), id ja tüüp klapivad failinimega, `kirjutatud` viimase 3 päeva sees, kommentaar läbib
`analuus.kommentaar.kontrolli` main haru koodi ja andmetega arvutatud faktilehe vastu ning tekst läbib kontrolli ka selle värske
faktilehe vastu (failis olevat faktilehte ei usaldata, kui see erineb).

„Võtan osa“ otsingu agendi PR (haru claude/votanosa-*): kui muudetud on mõni votan_osa_* fail, kehtib eraldi kontroll
(`evaluate_votan_osa`): lubatud failid votan_osa_kasitsi.toml, votan_osa_alad.toml, votan_osa_uurimine.md ja allikad.toml;
uusi üritusi 1..MAX_NEW_VO_EVENTS (kontrollitud viimase 3 päeva sees, algus tänasest kuni MAX_VO_DAYS_AHEAD päeva, markus olemas,
olemasolevaid ei muudeta); alade registris ainult uusi [[ala]] kirjeid olemasolevas rühmas (kuni MAX_NEW_VO_SPORTS, rühmi ei muudeta);
iga uue ürituse lehel: robots lubab, leht vastab, lehel on kuupäev ja ürituse nimi.

Kasutus (GitHub Actions):  python scripts/automerge_check.py --head <sha> --out result.md
Väljumiskood 0 = võib merge'ida, 1 = jääb omanikule. result.md läheb PR-i kommentaariks.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import allikad  # noqa: E402
import ulekanded  # noqa: E402
from scrapers import config as cfgmod  # noqa: E402
from scrapers import kasitsi  # noqa: E402
from scrapers.geo import Geo  # noqa: E402
from scrapers.model import TALLINN, Event  # noqa: E402
from scrapers.venues import Venues  # noqa: E402
from votan_osa import kasitsi as vo_kasitsi  # noqa: E402
from votan_osa import model as vo_model  # noqa: E402

KOMMENTAAR_FAIL = re.compile(r"^kommentaarid/([0-9a-f]{12})-(enne|parast)\.json$")
MAX_NEW_KOMMENTAARID = 40
ALLOWED_FILES = {"kasitsi.toml", "venues.toml", "config.toml", "allikad.toml", "ulekanded.toml"}
MAX_NEW_LEAGUE_ROWS = 5     # ulekanded.toml [[liiga]]
MAX_BROADCAST_DAYS = 21     # ulekanded.toml [[mang]]: ülekanne tänasest kuni nii mitu päeva ette
MAX_NEW_SOURCES = 15
SOURCE_EDITABLE = {"kontrollitud", "markus", "kuju", "robots", "kandidaat"}
MAX_NEW_EVENTS = 10
VO_FILES = {"votan_osa_kasitsi.toml", "votan_osa_alad.toml", "votan_osa_uurimine.md", "allikad.toml"}
MAX_NEW_VO_EVENTS = 15
MAX_NEW_VO_SPORTS = 3
MAX_VO_DAYS_AHEAD = 500
MAX_LOG_BYTES = 200_000
MAX_NEW_VENUES = 5
MAX_DAYS_AHEAD = 60
KEEP_DAYS = 30        # nii vanu kirjeid võib eemaldada
ADDED_SLACK = 3       # `added` võib olla kuni 3 päeva tagasi
MAX_PAGE = 3_000_000  # baiti

MONTHS_ET = ["jaanuar", "veebruar", "marts", "aprill", "mai", "juuni", "juuli",
             "august", "septemb", "oktoob", "novemb", "detsemb"]
MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july",
             "august", "september", "october", "november", "december"]


# --- 1-3: failid, config.toml, venues.toml ------------------------------------

def check_files(changed: list[str]) -> list[str]:
    if not changed:
        return ["PR ei muuda ühtegi faili"]
    other = sorted(set(changed) - ALLOWED_FILES)
    return [f"muudetud on fail, mida automaatselt ei merge'ita: {', '.join(other)}"] if other else []


def check_config(base: str, head: str) -> list[str]:
    if base == head:
        return []
    b, h = tomllib.loads(base), tomllib.loads(head)
    b_places = b.get("geo", {}).get("place", {})
    h_places = h.get("geo", {}).get("place", {})
    problems = []
    for name, county in b_places.items():
        if h_places.get(name) != county:
            problems.append(f"config.toml: olemasolev koht {name!r} muutus või kadus")
    counties = b.get("geo", {}).get("county", {})
    for name in sorted(set(h_places) - set(b_places)):
        if h_places[name] not in counties:
            problems.append(f"config.toml: uue koha {name!r} maakond {h_places[name]!r} pole olemas")

    def without_places(cfg: dict) -> dict:
        cfg = dict(cfg)
        geo = dict(cfg.get("geo", {}))
        geo.pop("place", None)
        cfg["geo"] = geo
        return cfg

    if without_places(b) != without_places(h):
        problems.append("config.toml: muutunud on midagi muud peale [geo.place] uute kohtade")
    return problems


def _venue_items(text: str) -> list[dict]:
    return tomllib.loads(text).get("venue", [])


def check_venues(base: str, head: str, geo: Geo) -> list[str]:
    if base == head:
        return []
    b, h = _venue_items(base), _venue_items(head)
    problems = []
    for item in b:
        if item not in h:
            problems.append(f"venues.toml: olemasolev saal {item.get('name')!r} muutus või kadus")
    new = [item for item in h if item not in b]
    if len(new) > MAX_NEW_VENUES:
        problems.append(f"venues.toml: uusi saale {len(new)} (lubatud kuni {MAX_NEW_VENUES})")
    for item in new:
        if not geo.is_estonian(item.get("city", "")):
            problems.append(f"venues.toml: uue saali {item.get('name')!r} linn {item.get('city')!r} pole Eestis")
    try:
        Venues.from_text(head)
    except (ValueError, KeyError) as exc:
        problems.append(f"venues.toml ei ole korrektne: {exc}")
    return problems


# --- 6: allikad.toml -----------------------------------------------------------

def check_sources(base: str, head: str) -> tuple[list[str], bool]:
    """Tagastab (probleemid, kas registris muutus midagi)."""
    if base == head:
        return [], False
    try:
        b, h = allikad.parse(base) if base else [], allikad.parse(head)
    except ValueError as exc:  # tomllib.TOMLDecodeError on ValueError
        return [f"allikad.toml ei ole korrektne TOML: {exc}"], True
    problems = [f"allikad.toml: {e}" for e in allikad.check(h)]
    key = lambda it: str(it.get("url", "")).rstrip("/").lower()  # noqa: E731
    hb = {key(it): it for it in h}
    for old in b:
        new = hb.get(key(old))
        if new is None:
            problems.append(f"allikad.toml: kirje on eemaldatud või selle url muutus: {old.get('nimi')}")
            continue
        changed = {k for k in set(old) | set(new) if old.get(k) != new.get(k)}
        if new.get("kasutus") == "keelatud" and old.get("kasutus") in ("agent", "vihje"):
            changed.discard("kasutus")
        bad = sorted(changed - SOURCE_EDITABLE)
        if bad:
            problems.append(f"allikad.toml: kirjel {old.get('nimi')!r} on muudetud välju, mida agent "
                            f"muuta ei tohi: {', '.join(bad)}")
    bkeys = {key(it) for it in b}
    added = [it for it in h if key(it) not in bkeys]
    if len(added) > MAX_NEW_SOURCES:
        problems.append(f"allikad.toml: uusi allikaid {len(added)} (lubatud kuni {MAX_NEW_SOURCES})")
    for it in added:
        if it.get("kasutus") not in ("agent", "vihje", "keelatud"):
            problems.append(f"allikad.toml: uue allika {it.get('nimi')!r} kasutus peab olema agent, vihje "
                            "või keelatud (adapterit märgib omanik)")
    return problems, True


# --- 7: ulekanded.toml ---------------------------------------------------------

def check_broadcasts(base: str, head: str, today: date) -> tuple[list[str], list[dict], bool]:
    """Tagastab (probleemid, uued [[mang]] kirjed, kas failis muutus midagi)."""
    if base == head:
        return [], [], False
    try:
        b = ulekanded.parse(base) if base else {}
        h = ulekanded.parse(head)
    except ValueError as exc:
        return [f"ulekanded.toml ei ole korrektne TOML: {exc}"], [], True
    problems = [f"ulekanded.toml: {e}" for e in ulekanded.validate(h)]
    if b.get("kanal", []) != h.get("kanal", []):
        problems.append("ulekanded.toml: [[kanal]] nimekiri muutus (uue kanali lisab või muudab omanik)")
    for row in b.get("liiga", []):
        if row not in h.get("liiga", []):
            problems.append(f"ulekanded.toml: olemasolev [[liiga]] kirje muutus või kadus ({row.get('sport')})")
    new_rows = [row for row in h.get("liiga", []) if row not in b.get("liiga", [])]
    if len(new_rows) > MAX_NEW_LEAGUE_ROWS:
        problems.append(f"ulekanded.toml: uusi [[liiga]] kirjeid {len(new_rows)} (lubatud kuni {MAX_NEW_LEAGUE_ROWS})")
    for m in b.get("mang", []):
        if m not in h.get("mang", []):
            start = m.get("algus")
            if not (isinstance(start, datetime) and start.date() < today):
                problems.append(f"ulekanded.toml: olemasolev tulevane [[mang]] kirje muutus või kadus: {broadcast_title(m)}")
    new = [m for m in h.get("mang", []) if m not in b.get("mang", [])]
    if len(new) > MAX_NEW_EVENTS:
        problems.append(f"ulekanded.toml: uusi [[mang]] kirjeid {len(new)} (lubatud kuni {MAX_NEW_EVENTS})")
    for m in new:
        t = broadcast_title(m)
        start = m.get("algus")
        if isinstance(start, datetime) and not today <= start.date() <= today + timedelta(days=MAX_BROADCAST_DAYS):
            problems.append(f"{t}: algus {start:%d.%m.%Y} pole tänasest {MAX_BROADCAST_DAYS} päeva sees")
        added = m.get("lisatud")
        if not (isinstance(added, date) and today - timedelta(days=ADDED_SLACK) <= added <= today):
            problems.append(f"{t}: lisatud = {added} pole viimase {ADDED_SLACK} päeva sees")
        if not str(m.get("markus", "")).strip():
            problems.append(f"{t}: puudub markus (kust teade pärit)")
    return problems, new, True


def broadcast_title(m: dict) -> str:
    start = m.get("algus")
    when = f"{start:%d.%m}" if isinstance(start, datetime) else "?"
    name = f"{m.get('kodu', '?')} – {m.get('voorad')}" if m.get("voorad") else m.get("kodu", "?")
    return f"ülekanne {when} {name} ({m.get('kanal', '?')})"


def stem_found(text: str, name: str) -> bool:
    """Kas mõni nime sisukas sõna (vähemalt 4 tähte) on lehel sõna algusena (käändes: „Viimsi“ → „Viimsit“)."""
    words = [w for w in re.findall(r"\w+", _norm(name)) if len(w) >= 4]
    return any(re.search(rf"(?<!\w){re.escape(w)}", text) for w in words)


def verify_broadcast(m: dict, get, user_agent: str) -> list[str]:
    url = str(m.get("url", ""))
    parts = urlsplit(url)
    status, robots = get(f"{parts.scheme}://{parts.netloc}/robots.txt")
    if status == 200:
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots.splitlines())
        if not rp.can_fetch(user_agent, url):
            return [f"robots.txt keelab lehe {url}"]
    elif status not in (404, 410):
        return [f"robots.txt-i ei saanud kontrollida ({status or robots})"]
    status, page = get(url)
    if status != 200:
        return [f"ülekande leht ei vasta ({status or page}): {url}"]
    text = _norm(page)
    names = [n for n in (m.get("kodu", ""), m.get("voorad", "")) if n]
    missing = [n for n in names if not stem_found(text, n)]
    return [f"lehel pole nime {n!r}: {url}" for n in missing]


# --- 4: kasitsi.toml -----------------------------------------------------------

def _raw_by_id(text: str, events: list[Event]) -> dict[str, dict]:
    """Sündmuse id → selle toores TOML-kirje (et näha `note` ja `added` välju)."""
    raw = tomllib.loads(text).get("event", [])
    return {e.id: item for e, item in zip(events, raw)}


def check_kasitsi(base: str, head: str, today: date, venues: Venues, geo: Geo
                  ) -> tuple[list[str], list[Event]]:
    """Tagastab (probleemid, uued kirjed)."""
    try:
        head_events = kasitsi.parse(head)
    except ValueError as exc:
        return [str(exc)], []
    try:
        base_events = kasitsi.parse(base) if base else []
    except ValueError:
        base_events = []
    problems: list[str] = []
    b = {e.id: e for e in base_events}
    h = {e.id: e for e in head_events}
    raw = _raw_by_id(head, head_events)

    for eid, e in b.items():
        if eid not in h:
            if e.start.date() >= today - timedelta(days=KEEP_DAYS):
                problems.append(f"eemaldatud kirje pole üle {KEEP_DAYS} päeva vana: {kasitsi_title(e)}")
        elif h[eid] != e:
            problems.append(f"olemasolevat kirjet on muudetud: {kasitsi_title(e)}")

    new = [e for eid, e in h.items() if eid not in b]
    if len(new) > MAX_NEW_EVENTS:
        problems.append(f"uusi kirjeid {len(new)} (lubatud kuni {MAX_NEW_EVENTS})")
    for e in new:
        item = raw.get(e.id, {})
        t = kasitsi_title(e)
        if not today <= e.start.date() <= today + timedelta(days=MAX_DAYS_AHEAD):
            problems.append(f"{t}: kuupäev {e.start:%d.%m.%Y} pole tänasest {MAX_DAYS_AHEAD} päeva sees")
        added = item.get("added")
        if isinstance(added, date) and not today - timedelta(days=ADDED_SLACK) <= added <= today:
            problems.append(f"{t}: added = {added} pole viimase {ADDED_SLACK} päeva sees")
        if not str(item.get("note", "")).strip():
            problems.append(f"{t}: puudub note (agendi hinnang allikale)")
        v = venues.lookup(e.venue)
        if v is None:
            problems.append(f"{t}: saal {e.venue!r} puudub venues.toml-ist")
        elif not geo.is_estonian(v.city):
            problems.append(f"{t}: saal {v.name!r} ({v.city}) pole Eestis")
    return problems, new


def kasitsi_title(e: Event) -> str:
    name = f"{e.home} – {e.away}" if e.away else e.home
    return f"{e.start:%d.%m} {name}"


# --- 5: allika kontroll --------------------------------------------------------

def _norm(text: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text)).lower()
    for a, b in (("ä", "a"), ("ö", "o"), ("õ", "o"), ("ü", "u"), ("š", "s"), ("ž", "z")):
        text = text.replace(a, b)
    text = re.sub(r"(?<![a-z])([a-z])[-\s](?=\d)", r"\1", text)   # vanuseklass "U-16", "U 16" → "u16"
    return " ".join(text.split())


def date_found(text: str, d: date) -> bool:
    """Kas normaliseeritud tekstis on kuupäev mõnel levinud kujul (5.12, 05.12.2026, 5. detsember, ...)."""
    day, mon = d.day, d.month
    patterns = [
        rf"(?<!\d)0?{day}\.\s?0?{mon}(?!\d)",                  # 5.12 / 05.12.2026 / 5. 12
        rf"(?<!\d)0?{day}/0?{mon}/",                           # 05/12/2026
        re.escape(d.isoformat()),                              # 2026-12-05
        rf"(?<!\d){day}\.?\s+{MONTHS_ET[mon - 1]}",            # 5. detsember(il)
        rf"(?<!\d){day}(st|nd|rd|th)?\s+(of\s+)?{MONTHS_EN[mon - 1][:3]}",  # 5 December / 5th Dec
        rf"{MONTHS_EN[mon - 1][:3]}[a-z]*\.?\s+{day}(?!\d)",   # December 5
    ]
    return any(re.search(p, text) for p in patterns)


def name_found(text: str, name: str) -> bool:
    """Nimi on lehel, kui kõik selle sisukad sõnad (vähemalt 3 tähte) on lehel eraldi sõnadena."""
    words = re.findall(r"\w+", _norm(name))
    words = [w for w in words if len(w) >= 3] or words
    return bool(words) and all(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text) for w in words)


def page_problems(page: str, e: Event) -> list[str]:
    text = _norm(page)
    problems = []
    if not date_found(text, e.start.date()):
        problems.append(f"lehel pole kuupäeva {e.start:%d.%m.%Y}")
    names = [e.home, e.away] if e.away else [e.home, e.league]
    if not any(name_found(text, n) for n in names):
        problems.append("lehel pole võistkonna ega ürituse nime (" + " / ".join(names) + ")")
    return problems


def http_get(url: str, user_agent: str, timeout: float = 20.0) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Language": "et,en"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_PAGE)
            return resp.status, raw.decode(resp.headers.get_content_charset() or "utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 0, str(exc)


def verify_source(e: Event, get, user_agent: str) -> list[str]:
    """get(url) → (olekukood, tekst). Kontrollib robots.txt-i ja lehe sisu."""
    parts = urlsplit(e.url)
    status, robots = get(f"{parts.scheme}://{parts.netloc}/robots.txt")
    if status == 200:
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots.splitlines())
        if not rp.can_fetch(user_agent, e.url):
            return [f"robots.txt keelab lehe {e.url}"]
    elif status not in (404, 410):
        return [f"robots.txt-i ei saanud kontrollida ({status or robots})"]
    status, page = get(e.url)
    if status != 200:
        return [f"allika leht ei vasta ({status or page}): {e.url}"]
    return [f"{p}: {e.url}" for p in page_problems(page, e)]


# --- „Võtan osa“ otsingu agent ----------------------------------------------------

def vo_title(e: dict) -> str:
    return f"{e.get('algus')} {e.get('nimi')}"


def check_vo_events(base: str, head: str, today: date) -> tuple[list[str], list[dict], bool]:
    """votan_osa_kasitsi.toml: tagastab (probleemid, uued kirjed, kas muutus)."""
    if base == head:
        return [], [], False
    try:
        h = tomllib.loads(head).get("uritus", []) if head else []
        b = tomllib.loads(base).get("uritus", []) if base else []
    except ValueError as exc:
        return [f"votan_osa_kasitsi.toml ei ole korrektne TOML: {exc}"], [], True
    problems = [f"votan_osa_kasitsi.toml: {e}" for e in vo_kasitsi.validate(h)]
    for old in b:
        if old not in h:
            end = old.get("lopp") or old.get("algus")
            if not (isinstance(end, date) and end < today - timedelta(days=KEEP_DAYS)):
                problems.append(f"votan_osa_kasitsi.toml: olemasolev kirje muutus või kadus (ainult üle {KEEP_DAYS} päeva vanu võib eemaldada): {vo_title(old)}")
    new = [e for e in h if e not in b]
    if len(new) > MAX_NEW_VO_EVENTS:
        problems.append(f"votan_osa_kasitsi.toml: uusi üritusi {len(new)} (lubatud kuni {MAX_NEW_VO_EVENTS})")
    for e in new:
        t = vo_title(e)
        start = e.get("algus")
        if isinstance(start, date) and not today <= start <= today + timedelta(days=MAX_VO_DAYS_AHEAD):
            problems.append(f"{t}: algus pole tänasest {MAX_VO_DAYS_AHEAD} päeva sees")
        checked = e.get("kontrollitud")
        if not (isinstance(checked, date) and today - timedelta(days=ADDED_SLACK) <= checked <= today):
            problems.append(f"{t}: kontrollitud = {checked} pole viimase {ADDED_SLACK} päeva sees")
        if not str(e.get("markus", "")).strip():
            problems.append(f"{t}: puudub markus (mida korraldaja leht ütleb, kui kindel on kuupäev)")
        if len({k for k in ("algajale", "litsents", "lapsed") if k in e}):
            problems.append(f"{t}: omadusi (algajale, litsents, lapsed) ei lisata")
    return problems, new, True


def check_vo_sports(base: str, head: str) -> tuple[list[str], bool]:
    """votan_osa_alad.toml: ainult uued [[ala]] kirjed olemasolevas rühmas."""
    if base == head:
        return [], False
    try:
        h = tomllib.loads(head)
        b = tomllib.loads(base) if base else {}
        vo_model.load_register_text(head)
    except ValueError as exc:
        return [f"votan_osa_alad.toml ei ole korrektne: {exc}"], True
    problems = []
    if b.get("grupp", []) != h.get("grupp", []):
        problems.append("votan_osa_alad.toml: rühmad muutusid (uue rühma lisab omanik)")
    for old in b.get("ala", []):
        if old not in h.get("ala", []):
            problems.append(f"votan_osa_alad.toml: olemasolev ala {old.get('key')!r} muutus või kadus")
    new = [a for a in h.get("ala", []) if a not in b.get("ala", [])]
    if len(new) > MAX_NEW_VO_SPORTS:
        problems.append(f"votan_osa_alad.toml: uusi alasid {len(new)} (lubatud kuni {MAX_NEW_VO_SPORTS})")
    return problems, True


def check_vo_log(base: str, head: str) -> list[str]:
    if len(head.encode("utf-8")) > MAX_LOG_BYTES:
        return [f"votan_osa_uurimine.md on liiga suur (üle {MAX_LOG_BYTES} baiti)"]
    if base and head and not head.startswith(base[: max(0, len(base) - 1)]) and base != head:
        return ["votan_osa_uurimine.md: olemasolevat teksti ei tohi muuta (ainult lisada lõppu)"]
    return []


def evaluate_votan_osa(changed: list[str], read_base, read_head, today: date, get, user_agent: str) -> list[str]:
    other = sorted(set(changed) - VO_FILES)
    if other:
        return [f"„Võtan osa“ PR muudab faile, mida automaatselt ei merge'ita: {', '.join(other)}"]
    problems, new, events_changed = check_vo_events(read_base("votan_osa_kasitsi.toml"), read_head("votan_osa_kasitsi.toml"), today)
    sp, sports_changed = check_vo_sports(read_base("votan_osa_alad.toml"), read_head("votan_osa_alad.toml"))
    problems += sp
    src, sources_changed = check_sources(read_base("allikad.toml"), read_head("allikad.toml"))
    problems += src
    if "votan_osa_uurimine.md" in changed:
        problems += check_vo_log(read_base("votan_osa_uurimine.md"), read_head("votan_osa_uurimine.md"))
    if not (events_changed or sports_changed or sources_changed or "votan_osa_uurimine.md" in changed):
        problems.append("PR-is pole muudatusi: vaata üle käsitsi")
    if problems:
        return problems
    for e in new:
        problems += [f"{vo_title(e)}: {p}" for p in verify_vo_source(e, get, user_agent)]
    return problems


def verify_vo_source(e: dict, get, user_agent: str) -> list[str]:
    url = str(e.get("url", ""))
    parts = urlsplit(url)
    status, robots = get(f"{parts.scheme}://{parts.netloc}/robots.txt")
    if status == 200:
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots.splitlines())
        if not rp.can_fetch(user_agent, url):
            return [f"robots.txt keelab lehe {url}"]
    elif status not in (404, 410):
        return [f"robots.txt-i ei saanud kontrollida ({status or robots})"]
    status, page = get(url)
    if status != 200:
        return [f"ürituse leht ei vasta ({status or page}): {url}"]
    text = _norm(page)
    problems = []
    if not date_found(text, e["algus"]):
        problems.append(f"lehel pole kuupäeva {e['algus']:%d.%m.%Y}: {url}")
    if not name_found(text, str(e.get("nimi", ""))):
        problems.append(f"lehel pole ürituse nime {e.get('nimi')!r}: {url}")
    return problems


# --- Kommentaarid (claude/kommentaarid-*) ------------------------------------------

def _normjson(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def evaluate_kommentaarid(changed: list[str], read_head, today: date, sheet_for) -> list[str]:
    """sheet_for(id, kuupäev) → faktileht main haru koodi ja andmetega sel kuupäeval (None, kui mäng pole kaetud).
    Kontroll käib tänase faktilehe vastu nagu ehitusel (`build._kommentaar`): vananenud kommentaar ei läheks lehele niikuinii."""
    from analuus import kommentaar
    if not changed:
        return ["PR ei muuda ühtegi faili"]
    bad = [p for p in changed if not KOMMENTAAR_FAIL.match(p)]
    if bad:
        return [f"kommentaaride PR muudab faile, mida automaatselt ei merge'ita: {', '.join(bad)}"]
    if len(changed) > MAX_NEW_KOMMENTAARID:
        return [f"liiga palju faile ({len(changed)}, lubatud {MAX_NEW_KOMMENTAARID})"]
    problems = []
    for p in changed:
        gid, tyyp = KOMMENTAAR_FAIL.match(p).groups()
        text = read_head(p)
        if not text:
            problems.append(f"{p}: fail on kustutatud (seda teeb ainult omanik)")
            continue
        try:
            k = json.loads(text)
            kp = date.fromisoformat(str(k.get("kirjutatud")))
        except (json.JSONDecodeError, ValueError, AttributeError):
            problems.append(f"{p}: ei ole korrektne kommentaari JSON (kirjutatud = kuupäev)")
            continue
        if k.get("id") != gid or k.get("tyyp") != tyyp:
            problems.append(f"{p}: id või tüüp ei klapi failinimega")
            continue
        if not today - timedelta(days=ADDED_SLACK) <= kp <= today:
            problems.append(f"{p}: kirjutatud {kp} ei ole viimase {ADDED_SLACK} päeva sees")
            continue
        sheet = sheet_for(gid, today)   # nagu ehitus: tänase päeva faktileht
        if not sheet:
            problems.append(f"{p}: faktilehte pole (mäng pole kaetud)")
            continue
        vead = kommentaar.kontrolli(k, sheet)
        if _normjson(k.get("faktileht")) != _normjson(sheet):
            for vali in ("fann", "treener"):
                if isinstance(k.get(vali), str):
                    vead += [f"{vali} (värske faktileht): {v}" for v in kommentaar.kontrolli_tekst(k[vali], sheet)]
        problems += [f"{p}: {v}" for v in dict.fromkeys(vead)]
    return problems


def _sheet_for():
    from analuus import faktileht
    cache = {}

    def sheet_for(gid: str, kp: date):
        if kp not in cache:
            cache[kp] = faktileht.lae_ulevaated(kp)
        return faktileht.faktileht(cache[kp], gid)
    return sheet_for


# --- Käivitamine ---------------------------------------------------------------

def evaluate(changed: list[str], read_base, read_head, today: date, get, user_agent: str, sheet_for=None) -> list[str]:
    """read_base/read_head(fail) → faili sisu ("" kui faili pole). Tagastab kõik probleemid."""
    if changed and all(p.startswith("kommentaarid/") for p in changed):
        return evaluate_kommentaarid(changed, read_head, today, sheet_for or _sheet_for())
    if any(p.startswith("votan_osa") for p in changed):
        return evaluate_votan_osa(changed, read_base, read_head, today, get, user_agent)
    problems = check_files(changed)
    if problems:
        return problems
    head_cfg = read_head("config.toml")
    problems += check_config(read_base("config.toml"), head_cfg)
    geo = Geo(tomllib.loads(head_cfg))
    problems += check_venues(read_base("venues.toml"), read_head("venues.toml"), geo)
    try:
        venues = Venues.from_text(read_head("venues.toml"))
    except (ValueError, KeyError):
        return problems
    kp, new = check_kasitsi(read_base("kasitsi.toml"), read_head("kasitsi.toml"), today, venues, geo)
    problems += kp
    sp, sources_changed = check_sources(read_base("allikad.toml"), read_head("allikad.toml"))
    problems += sp
    bp, new_broadcasts, broadcasts_changed = check_broadcasts(read_base("ulekanded.toml"),
                                                              read_head("ulekanded.toml"), today)
    problems += bp
    if not new and not kp and not sources_changed and not broadcasts_changed:
        problems.append("PR-is pole uusi kasitsi.toml kirjeid ega registri või ülekannete muudatusi (ainult "
                        "saalid või eemaldused): vaata üle käsitsi")
    if problems:
        return problems  # allikaid ei koormata, kui PR nagunii omanikule jääb
    for e in new:
        problems += [f"{kasitsi_title(e)}: {p}" for p in verify_source(e, get, user_agent)]
    for m in new_broadcasts:
        problems += [f"{broadcast_title(m)}: {p}" for p in verify_broadcast(m, get, user_agent)]
    return problems


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout


def _show(ref: str, path: str) -> str:
    try:
        return _git("show", f"{ref}:{path}")
    except subprocess.CalledProcessError:
        return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", required=True, help="PR-i viimane commit (sha)")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--out", default="result.md")
    args = ap.parse_args(argv)

    merge_base = _git("merge-base", args.base, args.head).strip()
    changed = [p for p in _git("diff", "--name-only", merge_base, args.head).splitlines() if p]
    cfg = cfgmod.load()
    ua = cfgmod.user_agent(cfg)
    today = datetime.now(TALLINN).date()
    problems = evaluate(changed, lambda p: _show(merge_base, p), lambda p: _show(args.head, p),
                        today, lambda url: http_get(url, ua), ua)
    if problems:
        body = ("**Automaatne kontroll: jääb omanikule üle vaatamiseks.**\n\n"
                + "\n".join(f"- {p}" for p in problems)
                + "\n\nKui kõik on korras, merge'i käsitsi. Kontrolli reeglid: `scripts/automerge_check.py`.")
    elif changed and all(p.startswith("kommentaarid/") for p in changed):
        body = ("Automaatne kontroll läbis: muudetud ainult kommentaaride failid ja iga tekst läbis kontrolli main haru "
                "andmetest arvutatud faktilehe vastu (arvud, seisud, nimed, keelatud sõnad, pikkus).")
    else:
        body = ("Automaatne kontroll läbis: muudetud ainult lubatud failid, kirjed on korrektsed ja "
                "iga uue mängu allika lehel on kuupäev ning võistkonna või ürituse nimi.")
    Path(args.out).write_text(body + "\n", encoding="utf-8")
    print(body)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
