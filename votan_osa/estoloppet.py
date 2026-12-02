"""Estoloppet (https://www.estoloppet.ee/): suusamaratonide sari (etapid: jrk, kuupäev, nimi, registreerimise link).

robots.txt: `User-agent: *`, keelab `/cache/noindex/`, **Crawl-delay: 15** (config.toml host_delays). Distantsid ja hindu avalehel pole (iga etapi lehel).
"""

from __future__ import annotations

import html
import re
from datetime import date

from .model import ParticipationEvent, make_id
from .util import infer_year

NAME = "votan_osa_estoloppet"
URL = "https://www.estoloppet.ee/"

_COMP = re.compile(
    r'<div class="competition">\s*<div class="stage">[^<]*</div>\s*<div class="date">([^<]+)</div>\s*<a href="([^"]+)" class="name">(.*?)</a>(.*?)</div>\s*</div>?', re.S)
_DATE = re.compile(r"(\d{1,2})\.(\d{2})")


def parse(page: str, today: date, geo=None) -> list[ParticipationEvent]:
    out = []
    blocks = re.split(r'<div class="competition">', page)[1:]
    for b in blocks:
        m = re.search(r'<div class="date">([^<]+)</div>.*?<a href="([^"]+)" class="name">(.*?)</a>', b, re.S)
        if not m:
            continue
        dates = _DATE.findall(m.group(1))
        name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(3)))).strip()
        if not dates or not name:
            continue
        start = infer_year(int(dates[0][0]), int(dates[0][1]), today)
        end = infer_year(int(dates[-1][0]), int(dates[-1][1]), start) if len(dates) > 1 else None
        if end is not None and end < start:
            end = date(end.year + 1, end.month, end.day)
        if (end or start) < today:
            continue
        reg = re.search(r"window\.open\('([^']+)'\)", b)
        links = [{"label": "Registreeru", "url": reg.group(1)}] if reg else []
        out.append(ParticipationEvent(
            id=make_id("suusatamine", start, name), sport="suusatamine", name=name, start=start, end=end, location="", region="",
            distances=[], registration_deadline=None, fee_from=None, beginner_friendly=None, license_required=None, kids_events=None,
            url=m.group(2), source=NAME, links=links))
    return out


def fetch(fetcher, today: date, geo=None) -> list[ParticipationEvent]:
    return parse(fetcher.get(URL), today, geo)
