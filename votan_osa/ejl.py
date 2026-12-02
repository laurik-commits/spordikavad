"""Rattasport: Eesti Jalgratturite Liidu võistluskalender (https://ejl.ee/voistlused/voistluskalender/): rattamaratonid, maastikuratas, maantee, gravel, cyclocross.

Serveris renderdatud nimekiri (kuupäev, kategooria MTB / MNT / GRV / CX / BMX / TRK, nimi, võistluse kategooria); robots.txt lubab (keelab ainult wp-admin). Ürituse leht
(`/voistlus/N`) annab koha, korraldaja nime ja korraldaja kodulehe: **kontaktisikuid, telefone ega e-posti aadresse ei loeta** (isikuandmed).
Välja jäävad BMX ja rada (tipp- ja noortevõistlused), UCI üritused, meistrivõistlused (v.a rattamaraton nimes) ja ärajäänud üritused.
Kalender avaldatakse aastaks korraga: kui järgmise aasta nimekirja pole veel, on tulemus tühi (see ei ole viga; viga on, kui lehel pole ühtegi üritust).
Ürituse lehti loetakse piiratud arvul ehituse kohta (`DETAIL_BUDGET`), loetud andmed jäävad `data/votan_osa.json`-i.
"""

from __future__ import annotations

import html
import re
from datetime import date, datetime

from .model import ParticipationEvent, make_id
from .util import county_from_text, distances_from_text, safe_url

NAME = "votan_osa_ejl"
URL = "https://ejl.ee/voistlused/voistluskalender/"
DETAIL_BUDGET = 20
DETAIL_MAX_AGE = 30
_ITEM = re.compile(r'<li>\s*<a class="c-competition-item[^>]*href="(https://ejl\.ee/voistlus/(\d+))">(.*?)</li>', re.S)
SKIP_DISCIPLINES = ("BMX", "TRK")


def _t(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def parse_list(page: str, today: date, geo=None) -> tuple[list[ParticipationEvent], int]:
    """(üritused alates tänasest, ürituste koguarv lehel). Kogus 0 = lehe ülesehitus muutus."""
    out, total = [], 0
    for m in _ITEM.finditer(page):
        total += 1
        url, eid, body = m.groups()
        dm = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", body)
        disc = (re.search(r'js-listjs-discipline">([^<]*)<', body) or [None, ""])[1].strip()
        name = _t((re.search(r'js-listjs-name">(.*?)</h5>', body, re.S) or [None, ""])[1])
        cat = _t((re.search(r'js-listjs-category">(.*?)</small>', body, re.S) or [None, ""])[1])
        if not dm or not name:
            continue
        start = date(int(dm.group(3)), int(dm.group(2)), int(dm.group(1)))
        low = name.lower()
        if start < today or disc in SKIP_DISCIPLINES or cat.upper() == "UCI" or "jääb ära" in low or "tühistatud" in low:
            continue
        if "meistrivõistlus" in low and "rattamaraton" not in low and "maratonis" not in low:
            continue
        out.append(ParticipationEvent(
            id=make_id("rattasport", start, name), sport="rattasport", name=name, start=start, end=None, location="", region="", distances=distances_from_text(name),
            registration_deadline=None, fee_from=None, beginner_friendly=None, license_required=None, kids_events=None, url=url, source=NAME, links=[]))
    return out, total


def parse_event(page: str) -> dict:
    """Ürituse leht → {"location": str, "organizer": str, "website": str}. Kontaktandmeid ei loeta."""
    loc = re.search(r'<h4 class="mb-1">([^<]+)</h4>', page)
    org = re.search(r'<p class="mb-0"><strong>([^<]+)</strong></p>', page)
    web = re.search(r'<a href="(https?://(?!ejl\.ee)[^"]+)" target="_blank">', page)
    country = re.search(r"</h4>\s*<p class=\"mb-0\">[^<]*</p>\s*<p class=\"mb-0\">([^<]+)</p>", page)     # koht, kuupäev, riik
    return {"location": _t(loc.group(1)) if loc else "", "organizer": _t(org.group(1)) if org else "", "website": safe_url(web.group(1)) if web else "",
            "country": _t(country.group(1)) if country else ""}


def fetch(fetcher, today: date, geo=None, prev: dict[str, ParticipationEvent] | None = None, fetched: dict[str, str] | None = None) -> list[ParticipationEvent]:
    prev, fetched = prev or {}, fetched if fetched is not None else {}
    events, total = parse_list(fetcher.get(URL), today, geo)
    if total == 0:
        raise ValueError("EJL kalendris ei leitud ühtegi üritust (lehe ülesehitus muutus?)")

    def due(e: ParticipationEvent) -> tuple:
        last = fetched.get(e.id)
        age = (today - date.fromisoformat(last)).days if last else 10 ** 6
        soon = (e.start_date - today).days
        return (0 if last is None else 1 if age >= DETAIL_MAX_AGE and soon <= 60 else 2, soon)

    budget = DETAIL_BUDGET
    foreign: set[str] = {k[:-1] for k in fetched if k.endswith("!")}      # välismaa üritused (märgitud „<id>!“), ei näidata
    for e in sorted(events, key=due):
        p = prev.get(e.id)
        if p and fetched.get(e.id):
            e.location, e.region, e.links = p.location, p.region, list(p.links)
        if due(e)[0] == 2 or budget <= 0:
            continue
        budget -= 1
        try:
            d = parse_event(fetcher.get(e.url))
        except Exception:  # noqa: BLE001
            continue
        if d["country"] and d["country"].lower() not in ("eesti", "estonia"):
            foreign.add(e.id)                       # ainult Eestis toimuv
            fetched[e.id + "!"] = "valismaa"
            fetched[e.id] = today.isoformat()
            continue
        e.location = d["location"]
        e.region = county_from_text(d["location"], geo)
        if d["website"]:
            e.links = [{"label": d["organizer"] or "Korraldaja koduleht", "url": d["website"]}]
        fetched[e.id] = today.isoformat()
    return [e for e in events if e.id not in foreign]
