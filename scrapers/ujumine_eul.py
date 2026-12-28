"""Ujumine: Eesti Ujumisliidu kalender (swimming.ee/kalender/).

robots.txt lubab kõike. Kalender on WordPressi arhiiv; nimekirjavaade `?view=list` annab vaikimisi 16 rida, saidi enda
JavaScript küsib järgmisi lehti parameetritega `swimming_ajax=1&swimming_ppp=N`, nii saab kogu tuleviku ühe päringuga:
  <div class="events-archive__row">
    <span class="… cell--date">28.11.2026 – 30.11.2026</span>
    <span class="… cell--name"><a class="events-archive__row-link" href="…">Nimi</a></span>
    <span class="… cell--location">Tartu, Aura Veekeskus</span>
Nimekirjas kellaaega pole. Taseme 1–2 lähima 60 päeva võistlustel loetakse ka võistluse leht (üks päring võistluse kohta):
kui sellel on osa „Ajakava“ (`<h2 class="single-event__section-title">Ajakava</h2>`), saab võistlus esimese kellaaja
(„kell 9.30“) alguseks ja ajakava tekst märkuseks (`Event.note`). Ajakavata leht → kellaaeg jääb teadmata.
Nimekiri peidab mõne võistluse paar päeva enne algust (2026-12: Eesti lühiraja MV kadus 16.12, võistlus oli 18.–20.12),
mis arhiivis tähendaks „ära jäänud“. Seepärast: taseme 1–2 varem nähtud võistlus, mis nimekirjast kadus (lähima
`TAASTA_PAEVI` päeva sees, või juba „kadunuks“ märgitud ja kuni `TAASTA_TAGASI` päeva tagasi), kontrollitakse oma lehelt
(üks päring): kui leht on alles sama alguspäevaga, jääb võistlus kalendrisse. Ala (basseini-, avavee-, kujundujumine, masters, veepall) real puudub, kõik on „ujumine“.
Nimekirjas on ka koolitused ja välismaa võistlused (koha asemel linn või riik; need jäävad välja geo.foreign kaudu)
ning sama võistlus mõnikord kahel real (erinev koha kirjapilt); duplikaadid liidetakse.

Tase lehel:
  - Eesti meistrivõistlused (ka masters/Supermasters) → 1
  - lahtised võistlused, karikad ja suuremad sarjad (Open, Cup, karikavõistlus) → 2
  - noorte ja laste sarjad (Räimeralli, Kilpkonna Cup, Päkapikuvõistlus, koolinoored) → 4 „Noored“
  - klubide jõulu-, kontroll- ja talvevõistlused ning maakonna MV → 3 (peidetud)
"""

from __future__ import annotations

import html
import re
import logging
from dataclasses import replace
from datetime import date, datetime, timedelta

from .model import Event, new_event

log = logging.getLogger(__name__)

NAME = "ujumine_eul"
SPORT = "ujumine"
URL = "https://swimming.ee/kalender/"
LIST_URL = URL + "?view=list&swimming_ajax=1&swimming_ppp=300"

TOP, OPEN, YOUTH, LOCAL = "Eesti MV", "Lahtised võistlused ja karikad", "Noorte võistlused", "Klubide võistlused"

_ROW = re.compile(
    r'cell--date"[^>]*>\s*(.*?)\s*</span>.*?events-archive__row-link" href="([^"]+)">\s*(.*?)\s*</a>'
    r'.*?cell--location"[^>]*>(.*?)</span>', re.S)
_DAY = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_TAGS = re.compile(r"<[^>]+>")

SKIP = re.compile(r"koolitus|õpime ujuma|veeohutus|seminar|kursus|kohtunik|koosolek|infopäev", re.I)
YOUTH_WORDS = re.compile(r"\bU-?\d{2}\b|noor|laste|koolinoor|kilpkonna|pardike|päkapiku|ujumistähed|räimeralli", re.I)
NATIONAL = re.compile(r"\beesti\b.*meistrivõistlus|\bEMV\b|supermasters", re.I)
LOCAL_MV = re.compile(r"maakonna|\btartumaa\b|linna|\bMV\b", re.I)
OPEN_WORDS = re.compile(r"\bopen\b|\bcup\b|karikavõistlus|mitmevõistlus", re.I)


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAGS.sub(" ", fragment)).split())


def level_of(title: str) -> int:
    if YOUTH_WORDS.search(title):
        return 4
    if NATIONAL.search(title):
        return 1
    if LOCAL_MV.search(title) and not OPEN_WORDS.search(title):
        return 3
    if OPEN_WORDS.search(title):
        return 2
    return 3


def _key(title: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"\b20\d\d\b", "", title.lower())).strip()


def parse(page: str) -> list[Event]:
    best: dict[tuple, Event] = {}
    for raw_date, link, raw_title, raw_place in _ROW.findall(page):
        title = _text(raw_title)
        days = _DAY.findall(raw_date)
        if not days or SKIP.search(title):
            continue
        d = [date(int(y), int(m), int(dd)) for dd, m, y in days]
        start, end = d[0], (d[-1] if d[-1] > d[0] else None)
        place = _text(raw_place)
        level = level_of(title)
        ev = new_event(
            source=NAME, sport=SPORT, league={1: TOP, 2: OPEN, 4: YOUTH}.get(level, LOCAL),
            start=datetime(start.year, start.month, start.day), home=title, away="", venue=place, city="",
            url=html.unescape(link), time_tbc=True, level=level, end=end,
        )
        key = (start, end, _key(title))
        if key not in best or len(place) > len(best[key].venue):
            best[key] = ev
    return sorted(best.values(), key=lambda e: e.start)


_AJAKAVA = re.compile(r'section-title">\s*Ajakava\s*</h2>\s*<div class="single-event__section-text">(.*?)</div>', re.S)
_KELL = re.compile(r"\bkell\s+(\d{1,2})[.:](\d{2})\b")
AJAKAVA_PAEVI = 60
NOTE_MAX = 240


def ajakava(page: str) -> tuple[tuple[int, int] | None, str]:
    """Võistluse lehe osa „Ajakava“ → ((tund, minut) esimesest „kell HH.MM“-st, tekst); puudub → (None, "")."""
    m = _AJAKAVA.search(page)
    if not m:
        return None, ""
    tekst = _text(m.group(1).replace("<br>", ". ").replace("<br />", ". "))
    tekst = re.sub(r"\.\s*\.", ".", tekst).strip()
    k = _KELL.search(tekst)
    kell = (int(k.group(1)), int(k.group(2))) if k and int(k.group(1)) < 24 and int(k.group(2)) < 60 else None
    if len(tekst) > NOTE_MAX:
        tekst = tekst[: NOTE_MAX - 1].rsplit(" ", 1)[0] + "…"
    return kell, tekst


def lisa_ajakava(ev: Event, page: str) -> Event:
    """Võistlus ajakava järgi: algus esimese kellaajaga, märkuseks ajakava tekst; ajakavata leht → sama võistlus."""
    kell, tekst = ajakava(page)
    if not kell:
        return ev
    return replace(ev, start=ev.start.replace(hour=kell[0], minute=kell[1]), time_tbc=False, note=f"Ajakava: {tekst}")


_META_DATE = re.compile(r'meta-item--date">.*?<span>(.*?)</span>', re.S)
TAASTA_PAEVI = 30
TAASTA_TAGASI = 70


def lehe_kuupaevad(page: str) -> tuple[date, date | None] | None:
    """Võistluse lehe kuupäevad („18.12.2026 - 20.12.2026“) → (algus, lõpp või None)."""
    m = _META_DATE.search(page)
    days = _DAY.findall(m.group(1)) if m else []
    if not days:
        return None
    d = [date(int(y), int(mm), int(dd)) for dd, mm, y in days]
    return d[0], (d[-1] if d[-1] > d[0] else None)


def taastatavad(have: set[str], today: date, records: dict) -> list[Event]:
    """Arhiivi kirjed (id → kirje), mis nimekirjast puuduvad ja mida tasub võistluse lehelt kontrollida."""
    out = []
    for eid, rec in records.items():
        ev = rec.get("event") or {}
        if eid in have or ev.get("source") != NAME or ev.get("level", 9) > 2:
            continue
        d = date.fromisoformat(ev["start"][:10])
        tulevik = today <= d <= today + timedelta(days=TAASTA_PAEVI)
        moodas = "missing_since" in rec and today - timedelta(days=TAASTA_TAGASI) <= d < today
        if tulevik or moodas:
            out.append(Event.from_dict(ev))
    return out


def _arhiiv(today: date) -> dict:
    import archive   # noqa: PLC0415 - adapteri ainus arhiivi kasutus; testid annavad kirjed ise
    out: dict = {}
    for y in {today.year - 1, today.year, today.year + 1}:
        path = archive._path(y, NAME, archive.ARCHIVE)
        if path.exists():
            out.update(archive._load(path))
    return out


def taasta(fetcher, events: list[Event], today: date, records: dict | None = None) -> list[Event]:
    """Nimekirjast kadunud taseme 1–2 võistlused, mille leht on alles sama alguspäevaga."""
    records = _arhiiv(today) if records is None else records
    out = []
    for ev in taastatavad({e.id for e in events}, today, records):
        try:
            page = fetcher.get(ev.url)
            k = lehe_kuupaevad(page)
        except Exception as e:  # noqa: BLE001
            log.warning("ujumise võistluse leht puudub: %s (%s)", ev.url, e)
            continue
        if k and k[0] == ev.start.date():
            out.append(lisa_ajakava(ev, page) if ev.start.date() >= today else ev)
    return out


def fetch(fetcher, today: date | None = None, records: dict | None = None) -> list[Event]:
    today = today or date.today()
    events = parse(fetcher.get(LIST_URL))
    try:
        tagasi = taasta(fetcher, events, today, records)
    except Exception:  # noqa: BLE001 - arhiivi kontroll ei tohi nimekirja peatada
        log.exception("ujumise kadunud võistluste kontroll ebaõnnestus")
        tagasi = []
    out = []
    for ev in events:
        if ev.level <= 2 and today <= ev.start.date() <= today + timedelta(days=AJAKAVA_PAEVI):
            try:
                ev = lisa_ajakava(ev, fetcher.get(ev.url))
            except Exception as e:  # noqa: BLE001 - üks võistluse leht ei tohi nimekirja peatada
                log.warning("ujumise võistluse ajakava puudub: %s (%s)", ev.url, e)
        out.append(ev)
    return out + tagasi
