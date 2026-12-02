"""Jooksma.ee jooksukalender (https://www.jooksma.ee/en/race-calendar/): ainult FAKTID (nimi, kuupäev, koht, maakond, distantsid, väikseim hind) ja link korraldajale.

Kirjeldustekste, pilte ega muud sisu ei võeta; viide Jooksmale on ürituse viidete hulgas ja lehel. Omaniku otsus 2026-12-02: faktid viitega.
robots.txt: `Allow: /`, keelab `/auth/`. Kasutustingimuste lehte pole, luba ei küsita (liitude ja korraldajatega ei suhelda).
Ürituse leht (`/en/race-pages/<slug>/`) annab schema.org `Event` JSON-LD (nimi, algus, koht + maakond, korraldaja koduleht, hind) ja distantside rea. Slugid tulevad
saidikaardist; lehti loetakse piiratud arvul ehituse kohta (`BUDGET`), loetud slugide kuupäevad jäävad `meta`-sse, nii et möödunud üritusi ei loeta uuesti.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime

from .model import ParticipationEvent, make_id
from .util import _EN_COUNTY, county_from_text, distances_from_text, norm_distance

NAME = "votan_osa_jooksma"
BASE = "https://www.jooksma.ee"
SITEMAP = BASE + "/sitemap.xml"
PARSER_VERSION = 2     # kui lugemisreeglid muutuvad, loetakse vanemad kirjed uuesti (eelarve piires)
BUDGET = 40            # ürituse lehti ühe ehituse kohta
REFRESH_DAYS = 30      # tulevase ürituse andmed loetakse uuesti, kui vanemad kui nii mitu päeva
SOON_DAYS = 120


def slugs(sitemap: str) -> list[str]:
    return sorted(set(re.findall(r"<loc>https://www\.jooksma\.ee/en/race-pages/([a-z0-9_\-]+)/</loc>", sitemap)))


_GENERIC_NAME = re.compile(r"^\d+\.?\s*(etapp|osa|voor)\W*$", re.I)


def parse_race(page: str, slug: str, geo=None) -> ParticipationEvent | None:
    m = re.search(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S)
    data = None
    for mm in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try:
            d = json.loads(mm.group(1))
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("@type") == "Event":
            data = d
            break
    if not data or not data.get("startDate") or not data.get("name"):
        return None
    start_raw = data["startDate"]
    start = datetime.fromisoformat(start_raw) if "T" in start_raw else date.fromisoformat(start_raw)
    if isinstance(start, datetime) and (start.hour, start.minute) == (0, 0):
        start = start.date()
    loc = data.get("location") or {}
    addr = loc.get("address") or {}
    region_raw = addr.get("addressRegion") or ""
    region = _EN_COUNTY.get(re.sub(r"\s+County$", "", region_raw).strip(), "")
    place_county = county_from_text(f"{loc.get('name') or ''} {addr.get('addressLocality') or ''}", geo)
    if region and place_county and region != place_county:
        region = ""            # allika enda andmed on vastuolus (nt linn Tallinn, maakond Tartumaa): maakonda ei näita
    elif not region:
        region = place_county
    dist = []
    dm = re.search(r"Distances:\s*</span>\s*<div[^>]*>([^<]+)</div>", page)
    if dm:
        for part in dm.group(1).split(","):
            mm = re.match(r"\s*(\d+(?:[.,]\d+)?)\s*(km|m)\b", part)
            if mm:
                dist.append(norm_distance(mm.group(1), mm.group(2)))
    organizer_url = ((data.get("organizer") or {}).get("url") or "").strip()
    offers = data.get("offers") or []
    low = [o.get("lowPrice") for o in offers if isinstance(o, dict) and o.get("lowPrice") is not None]
    fee = float(min(low)) if low else None
    if not organizer_url and offers and isinstance(offers[0], dict):
        organizer_url = offers[0].get("url", "")
    page_url = f"{BASE}/en/race-pages/{slug}/"
    name = html.unescape(data["name"]).strip()
    if _GENERIC_NAME.match(name):
        return None            # „10. ETAPP“ ilma sarja nimeta: ürituse nime ei saa usaldusväärselt öelda
    return ParticipationEvent(
        id=make_id("jooks", start, name), sport="jooks", name=name, start=start, end=None, location=html.unescape(loc.get("name") or ""), region=region,
        distances=dist, registration_deadline=None, fee_from=fee, beginner_friendly=None, license_required=None, kids_events=None,
        url=organizer_url or page_url, source=NAME, links=[{"label": "Jooksma.ee", "url": page_url}])


def fetch(fetcher, today: date, geo=None, prev: dict[str, ParticipationEvent] | None = None, meta: dict | None = None) -> list[ParticipationEvent]:
    """Kõik sitemapi slugid; uued ja vanad lähedased loetakse eelarve piires. `meta` (muudetav) = {slug: {"fetched", "date"}}."""
    prev = prev or {}
    meta = meta if meta is not None else {}
    by_slug = {}
    for e in prev.values():
        for link in e.links:
            m = re.search(r"/race-pages/([a-z0-9_\-]+)/", link.get("url", ""))
            if m:
                by_slug[m.group(1)] = e
    todo = []
    for slug in slugs(fetcher.get(SITEMAP)):
        info = meta.get(slug)
        if info is None:
            todo.append((0, 0, slug))
            continue
        day = date.fromisoformat(info["date"]) if info.get("date") else None
        if day is None or day < today:
            continue
        age = (today - date.fromisoformat(info["fetched"])).days
        if (age >= REFRESH_DAYS and (day - today).days <= SOON_DAYS) or info.get("v") != PARSER_VERSION:
            todo.append((1, (day - today).days, slug))
    todo.sort()
    for _, _, slug in todo[:BUDGET]:
        try:
            ev = parse_race(fetcher.get(f"{BASE}/en/race-pages/{slug}/"), slug, geo)
        except Exception:  # noqa: BLE001 - ühe lehe viga ei tohi kogu allikat katki teha
            continue
        meta[slug] = {"fetched": today.isoformat(), "date": ev.start_date.isoformat() if ev else None, "v": PARSER_VERSION}
        if ev:
            by_slug[slug] = ev
        else:
            by_slug.pop(slug, None)        # lugemisreeglid ei luba seda enam näidata (nt nimi ilma sarjata)
    out = []
    for slug, info in meta.items():
        ev = by_slug.get(slug)
        if ev and ev.last_date >= today:
            out.append(ev)
    return out
