"""Jooksud Eesti Kergejõustikuliidu kalendrist: loeb juba kogutud mänguandmed (`kergejoustik_ekjl`, https://www.ekjl.ee/kalender/), eraldi päringut ei tee.

Valitakse jooksud nime järgi (jooks, maraton, ultra). Välja jäävad noorte- ja täiskasvanute meistrivõistlused (tipp-, mitte harrastusüritused).
Distantsid ainult nimest, kui need seal sõnaselgelt on. Ei kata suuremaid rahvajookse, mis ei ole liidu kalendris (vt SOURCES.md).
"""

from __future__ import annotations

import re
from datetime import date

from .model import ParticipationEvent, make_id
from .util import distances_from_text

NAME = "votan_osa_ekjl"
_RUN = re.compile(r"jooks|maraton|ultra", re.I)
_SKIP = re.compile(r"meistrivõistlus|\bmv\b|koolinoorte|noorte", re.I)


def from_events(events, today: date, geo=None) -> list[ParticipationEvent]:
    out = []
    for e in events:
        if e.source != "kergejoustik_ekjl" or e.last_day < today:
            continue
        name = e.home
        if not _RUN.search(name) or _SKIP.search(name) or _SKIP.search(e.league or ""):
            continue
        county = (geo.county_of(e.city) if geo is not None and e.city else None) or ""
        out.append(ParticipationEvent(
            id=make_id("jooks", e.start.date(), name), sport="jooks", name=name, start=e.start.date(), end=e.last_day if e.end else None,
            location=e.venue or e.city, region=county, distances=distances_from_text(name), registration_deadline=None, fee_from=None,
            beginner_friendly=None, license_required=None, kids_events=None, url=e.url, source=NAME, links=[]))
    return out
