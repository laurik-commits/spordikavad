"""Harrastajatele avatud turniirid ja võistlused juba kogutud mänguandmetest (`ujumine_eul`, `sulgpall_esl`, `tennis_etl`): eraldi päringut ei tee.

Omaniku otsus 2026-12-02: hobiturniirid kuuluvad „Võtan osa“ alla. Valik on reegel, mitte arvamus (iga allika kohta kirjas ja testitud):
- ujumine: liiga „Lahtised võistlused ja karikad“ (lahtised kõigile) ja nimes „masters“;
- sulgpall: nimes „turniir“ (nt „Paarismänguturniir“) või „Paarissuled“, v.a noorte-, rahvusvahelised ja meistrivõistlused;
- tennis: liiga „Tennis: mehed ja naised“, v.a Masters ja ratastoolitennis (tipp- ja eriturniirid).
Noorte-, klubisisesed ja tippvõistlused jäävad välja. Algajasõbralikkus, litsents ja lapsed jäävad teadmata (None): neid ei arvata.
"""

from __future__ import annotations

import re
from datetime import date

from .model import ParticipationEvent, make_id

NAME = "votan_osa_hobi"
_YOUTH = re.compile(r"noorte|junior|\bu\d{2}\b|international|meistrivõistlus|karikas|\bmv\b|eliit", re.I)


def _pick(e) -> str:
    """Ala võti („ujumine“ / „sulgpall“ / „tennis“) või ""."""
    low = e.home.lower()
    if e.source == "ujumine_eul":
        return "ujumine" if (e.league == "Lahtised võistlused ja karikad" or "masters" in low) and "noorte" not in low else ""
    if e.source == "sulgpall_esl":
        return "sulgpall" if ("turniir" in low or "paarissuled" in low) and not _YOUTH.search(e.home) else ""
    if e.source == "tennis_etl":
        return "tennis" if e.league == "Tennis: mehed ja naised" and "masters" not in low and "ratastool" not in low else ""
    return ""


def from_events(events, today: date, geo=None) -> list[ParticipationEvent]:
    out = []
    for e in events:
        sport = _pick(e)
        if not sport or e.last_day < today:
            continue
        county = (geo.county_of(e.city) if geo is not None and e.city else None) or ""
        out.append(ParticipationEvent(
            id=make_id(sport, e.start.date(), e.home), sport=sport, name=e.home, start=e.start.date(), end=e.last_day if e.end else None,
            location=e.venue or e.city, region=county, distances=[], registration_deadline=None, fee_from=None, beginner_friendly=None,
            license_required=None, kids_events=None, url=e.url, source=NAME, links=[]))
    return out
