"""Osport.ee kalender (https://osport.ee/Calendar?year=YYYY): EOL-i ja klubide registreerimisportaal (orienteerumine, trepijooksud, suusavõistlused).

Nimekiri aasta kaupa (päev, kuu, nimi, koht; link `/Calendar/Event/N`). Ürituse lehel on registreerimise tähtajad, klasside stardimaksud (esimese hinnataseme
väikseim; renditasu ei loeta), „Registreeru“ link, iCal. robots.txt keelab ainult `/images`, `/css`, `/font…`. Kasutustingimusi pole leitud.
Ürituse lehti loetakse piiratud arvul ehituse kohta (`DETAIL_BUDGET`, lähimad ja vanimad vahemälus); varem loetud andmed jäävad `data/votan_osa.json`-i.
"""

from __future__ import annotations

import html
import re
from datetime import date, datetime

from .model import ParticipationEvent, make_id
from .util import MONTHS, county_from_text, distances_from_text, foreign_hint

NAME = "votan_osa_osport"
BASE = "https://osport.ee"
YEARS_AHEAD = 1
DETAIL_BUDGET = 25          # ürituse lehti ühe ehituse kohta
DETAIL_MAX_AGE = 7          # päeva: vahemälus detailid vanemad kui see loetakse uuesti (kui üritus on lähemal kui 90 päeva)

_ITEM = re.compile(
    r'<a class="row" href="(/[Cc]alendar/[Ee]vent/(\d+))">.*?<div class="cal-d">(\d+)</div>\s*<div class="cal-m">([^<]+)</div>.*?'
    r'<div class="cal-name">(.*?)</div>\s*(?:<div class="cal-info">(.*?)</div>)?', re.S)


def _t(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def classify(name: str, start: date) -> str:
    low = name.lower()
    if "orienteer" in low:                 # linnaorienteerumise jõulujooks on orienteerumine, mitte jooks
        return "orienteerumine"
    if "suusa" in low and "suusao" not in low.replace(" ", ""):
        return "suusatamine"
    if re.search(r"maraton", low) and start.month in (12, 1, 2, 3) and not re.search(r"trepi|jooks", low):
        return "suusatamine"
    if re.search(r"trepi|jooks|ultra|ööjooks|yoga run|kross", low):
        return "jooks"
    return "orienteerumine"


def parse_list(page: str, year: int, today: date, geo=None) -> list[ParticipationEvent]:
    out = []
    for m in _ITEM.finditer(page):
        href, eid, day, mon, name, place = m.groups()
        month = MONTHS.get(_t(mon).lower().rstrip("."))
        if not month:
            continue
        start = date(year, month, int(day))
        if start < today:
            continue
        name, place = _t(name), _t(place)
        if foreign_hint(place, geo) or foreign_hint(name, geo):
            continue                       # ainult Eestis toimuv
        sport = classify(name, start)
        out.append(ParticipationEvent(
            id=make_id(sport, start, name), sport=sport, name=name, start=start, end=None, location=place, region=county_from_text(place, geo),
            distances=distances_from_text(name), registration_deadline=None, fee_from=None, beginner_friendly=None, license_required=None, kids_events=None,
            url=BASE + href, source=NAME, links=[]))
    return out


def parse_event(page: str) -> dict:
    """Ürituse leht → {"registration_deadline": date | None, "fee_from": float | None, "start": datetime | None, "register_url": str}."""
    deadlines = [datetime.strptime(m, "%d.%m.%Y").date() for m in re.findall(r"<strong>(\d{2}\.\d{2}\.\d{4}) \d{2}:\d{2}</strong>", page)]
    seg = page[page.find('id="Classes"'):] if 'id="Classes"' in page else page
    rows = re.findall(r"<tr onclick=\"GetEntryList[^>]*>\s*<td>[^<]*</td>\s*<td>\s*([\d.,]+)&#x20AC;", seg)
    fees = [float(x.replace(",", ".")) for x in rows]
    start = None
    m = re.search(r"(\d{2}\.\d{2}\.\d{4}) (\d{2}:\d{2})\s*</div>", page)
    if m:
        start = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%d.%m.%Y %H:%M")
    reg = re.search(r'href="(/Calendar/Entry/\d+)"', page)
    return {"registration_deadline": max(deadlines) if deadlines else None, "fee_from": min(fees) if fees else None, "start": start,
            "register_url": BASE + reg.group(1) if reg else ""}


def fetch(fetcher, today: date, geo=None, prev: dict[str, ParticipationEvent] | None = None, fetched: dict[str, str] | None = None) -> list[ParticipationEvent]:
    """Aasta nimekirjad + piiratud arv ürituse lehti. `prev` = eelmise ehituse andmed (id → üritus), `fetched` (muudetav) = id → viimane lugemise kuupäev."""
    prev, fetched = prev or {}, fetched if fetched is not None else {}
    events: list[ParticipationEvent] = []
    for year in range(today.year, today.year + YEARS_AHEAD + 1):
        events += parse_list(fetcher.get(f"{BASE}/Calendar?year={year}"), year, today, geo)
    # detailid: uued ja vanad lähimad üritused enne, kuni eelarveni
    def due(e: ParticipationEvent) -> tuple:
        last = fetched.get(e.id)
        age = (today - date.fromisoformat(last)).days if last else 10 ** 6
        soon = (e.start_date - today).days
        stale = age >= DETAIL_MAX_AGE and soon <= 90
        return (0 if last is None else 1 if stale else 2, soon)
    budget = DETAIL_BUDGET
    for e in sorted(events, key=due):
        p = prev.get(e.id)
        if p and fetched.get(e.id):
            e.registration_deadline, e.fee_from = p.registration_deadline, p.fee_from
            if p.start_date == e.start_date:
                e.start = p.start                 # kellaaeg ürituse lehelt jääb alles (muidu kaoks ja tuleks tagasi, ja andmefail muutuks iga päev)
            if p.links:
                e.links = list(p.links)
        if due(e)[0] == 2 or budget <= 0:
            continue
        budget -= 1
        try:
            d = parse_event(fetcher.get(e.url))
        except Exception:  # noqa: BLE001 - ühe ürituse leht ei tohi kogu allikat katki teha
            continue
        e.registration_deadline, e.fee_from = d["registration_deadline"], d["fee_from"]
        if d["start"] and d["start"].date() == e.start_date and (d["start"].hour, d["start"].minute) != (0, 0):
            e.start = d["start"]
        if d["register_url"]:
            e.links = [{"label": "Registreeru Osportis", "url": d["register_url"]}]
        fetched[e.id] = today.isoformat()
    return events
