"""Omavalitsuste sündmuste kalendrid (The Events Calendar, WordPress): spordiga seotud osalemisüritused.

Ülevaade kõigist 79 omavalitsusest: `docs/omavalitsused.md`. Need 11 saiti kasutavad sama WordPressi pluginat, millel on avatud
REST-voog `/wp-json/tribe/events/v1/events` (sama kuju nagu `scrapers/kurling_ekl.py`); robots.txt lubab (kontrollitud 2026-12-12).
Toila valla aadress suunab Jõhvi lehele, seega on Jõhvi kalender üks kord.

Kalendris on peamiselt kultuur. Võetakse ainult üritused, mille **pealkirjas** on registri ala sõna (nt „kiirmaleturniir“ → male,
„ujumisvõistlus“ → ujumine); kursused, koolitused, treeningud ja näitused jäävad välja. Korduvast sarjast (sama pealkiri ≥ 3 korda)
võetakse ainult järgmine kord. Koht = toimumiskoha nimi ja asula (kontaktandmeid ei loeta), maakond = omavalitsuse maakond.
Omadusi (algajale, litsents, lastele, hind) ei arvata: jäävad None.
"""

from __future__ import annotations

import copy
import html
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

from .model import SPORTS, ParticipationEvent, make_id
from .util import safe_url

NAME = "votan_osa_kov"
LABEL = "omavalitsuste sündmuste kalendrid"

# (omavalitsus, sait, maakond) — docs/omavalitsused.md, rühm „The Events Calendar“
SITES = [
    ("Loksa linn", "https://loksalinn.ee", "Harjumaa"),
    ("Hiiumaa vald", "https://hiiumaa.ee", "Hiiumaa"),
    ("Kohtla-Järve linn", "https://kohtla-jarve.ee", "Ida-Virumaa"),
    ("Narva-Jõesuu linn", "https://narva-joesuu.ee", "Ida-Virumaa"),
    ("Jõhvi vald", "https://www.johvi.ee", "Ida-Virumaa"),
    ("Lüganuse vald", "https://lyganuse.ee", "Ida-Virumaa"),
    ("Paide linn", "https://paide.ee", "Järvamaa"),
    ("Vinni vald", "https://vinnivald.ee", "Lääne-Virumaa"),
    ("Kihnu vald", "https://kihnu.ee", "Pärnumaa"),
    ("Ruhnu vald", "https://ruhnu.ee", "Saaremaa"),
    ("Valga vald", "https://valga.ee", "Valgamaa"),
]
PER_PAGE = 50
TIMEOUT = 10.0           # sekundit (vt _kiire)
MAX_PAGES = 4            # kuni 200 sündmust aastas saidi kohta (Hiiumaal ~130)
PAEVI = 365

# pealkirja sõna → registri ala (järjekord loeb: lauatennis enne tennist, suusamaraton enne maratoni)
ALAD = [
    (r"lauatennis", "lauatennis"),
    (r"sulgpall", "sulgpall"),
    (r"squash", "squash"),
    (r"tennis", "tennis"),
    (r"piljard", "piljard"),
    (r"bowling", "bowling"),
    (r"(?<![a-zõäöü])(kiir|välk)?male(?!v)|malevõistlus|maleturniir|(?<![a-zõäöü])kabe(?!l)", "male"),   # mitte „kabelis“
    (r"darts|noolevis", "noolevise"),
    (r"suusa|suusk", "suusatamine"),
    (r"orienteeru|rogain", "orienteerumine"),
    (r"ronimi|boulder", "ronimine"),
    (r"(?<![a-zõäöü])ujum|taliujum|jääujum|avaveeujum", "ujumine"),   # mitte „jõulujumalateenistus“
    (r"aeru|süst|kanuu|\bsup\b", "aerutamine"),
    (r"ratta|jalgratta|\bmtb\b|velo", "rattasport"),
    (r"matk", "matk"),
    (r"jooks|(?<![a-zõäöü])maraton|poolmaraton|kõnnimaraton", "jooks"),   # mitte „filmimaraton“
]
_ALAD = [(re.compile(p, re.I), a) for p, a in ALAD if a in SPORTS]
_VALJA = re.compile(r"kursus|koolitus|treening|trenn|näitus|loeng|õpituba|töötuba|mälumäng|kino|film", re.I)


def ala(pealkiri: str) -> str | None:
    if _VALJA.search(pealkiri):
        return None
    return next((a for rx, a in _ALAD if rx.search(pealkiri)), None)


def _aeg(s: str, all_day: bool) -> date | datetime:
    d = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    return d.date() if all_day or (d.hour, d.minute) == (0, 0) else d


def _tekst(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def parse(raw: str | dict, maakond: str, today: date) -> list[ParticipationEvent]:
    """Ühe lehe REST-vastus → spordiga seotud üritused (korduvaid sarju ei filtreerita siin, vt `sarjad`)."""
    data = json.loads(raw) if isinstance(raw, str) else raw
    out = []
    for e in data.get("events") or []:
        nimi = _tekst(e.get("title", ""))
        sport = ala(nimi)
        url = safe_url(e.get("url", ""))
        if not sport or not url or e.get("status", "publish") != "publish" or e.get("is_virtual"):
            continue
        start = _aeg(e["start_date"], e.get("all_day", False))
        end = _aeg(e["end_date"], e.get("all_day", False)) if e.get("end_date") else None
        sd = start.date() if isinstance(start, datetime) else start
        ed = (end.date() if isinstance(end, datetime) else end) if end else None
        end = end if ed and ed > sd else None
        if (ed or sd) < today:
            continue
        v = e.get("venue") or {}
        if isinstance(v, list):
            v = v[0] if v else {}
        if v.get("country") and v["country"] not in ("Eesti", "Estonia", "EE"):
            continue
        koht = ", ".join(dict.fromkeys(x for x in (_tekst(v.get("venue", "")), _tekst(v.get("city", ""))) if x))
        out.append(ParticipationEvent(
            id=make_id(sport, start, nimi), sport=sport, name=nimi, start=start, end=end, location=koht, region=maakond,
            distances=[], registration_deadline=None, fee_from=None, beginner_friendly=None, license_required=None, kids_events=None,
            url=url, source=NAME, links=[]))
    return out


def sarjad(events: list[ParticipationEvent]) -> list[ParticipationEvent]:
    """Sama pealkirjaga sari (≥ 3 korda, nt iganädalane mäng): alles jääb ainult järgmine kord."""
    n = Counter(e.name for e in events)
    nahtud: set[str] = set()
    out = []
    for e in sorted(events, key=lambda e: (e.start_date, e.id)):
        if n[e.name] >= 3:
            if e.name in nahtud:
                continue
            nahtud.add(e.name)
        out.append(e)
    return out


def url(sait: str, today: date, leht: int) -> str:
    end = today + timedelta(days=PAEVI)
    return f"{sait}/wp-json/tribe/events/v1/events?per_page={PER_PAGE}&page={leht}&start_date={today.isoformat()}&end_date={end.isoformat()}"


def _kiire(fetcher):
    """Üks katse ja lühem ooteaeg: mitu saiti ei vasta GitHub Actionsi IP-lt üldse (aegub), 3 katset × 20 s × 11 saiti
    venitas iga ehitust ~13 minutit (2026-12-22). Saidi viga jätab nagunii ainult selle saidi vahele."""
    if not hasattr(fetcher, "retries"):
        return fetcher
    f = copy.copy(fetcher)   # sama viisakusvahe (`_last` on jagatud)
    f.retries, f.timeout = 1, min(getattr(fetcher, "timeout", TIMEOUT), TIMEOUT)
    return f


def fetch(fetcher, today: date, geo=None) -> list[ParticipationEvent]:
    """Kõik saidid; ühe saidi viga jätab ainult selle saidi vahele (kui kõik ebaõnnestuvad, tõstetakse viga)."""
    fetcher = _kiire(fetcher)
    out: list[ParticipationEvent] = []
    vead = []
    for nimi, sait, maakond in SITES:
        try:
            got = []
            for leht in range(1, MAX_PAGES + 1):
                data = json.loads(fetcher.get(url(sait, today, leht)))
                got += parse(data, maakond, today)
                if leht >= int(data.get("total_pages") or 1):
                    break
            out += sarjad(got)
        except Exception as exc:  # noqa: BLE001 - üks sait ei tohi teisi peatada
            vead.append(f"{nimi}: {type(exc).__name__}")
    if vead and len(vead) == len(SITES):
        raise RuntimeError("ükski omavalitsuse kalender ei vastanud: " + "; ".join(vead))
    return out
