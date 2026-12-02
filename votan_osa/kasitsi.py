"""Käsitsi lisatud üritused (`votan_osa_kasitsi.toml`): ainult suured üritused, mille kuupäev on kontrollitud korraldaja ametlikult lehelt ja mis puuduvad koondkalendritest.

Faili loetakse igal ehitusel (võrku ei kasutata). Kirje peab olema täielik: sport (`model.SPORTS`), nimi, algus (kuupäev), koht, https-url ja kontrollimise kuupäev;
puudulik kirje annab vea (ehitus jätkab, aruandes `failed` → Issue). Omadusi, mida korraldaja ei ütle, ei lisata (jäävad None).
"""

from __future__ import annotations

import tomllib
from datetime import date
from pathlib import Path

from .model import SPORTS, ParticipationEvent, make_id
from .util import COUNTIES

NAME = "votan_osa_kasitsi"
PATH = Path(__file__).resolve().parent.parent / "votan_osa_kasitsi.toml"


def validate(entries: list[dict]) -> list[str]:
    errors = []
    for i, e in enumerate(entries, 1):
        label = f"üritus {i} ({e.get('nimi', '?')})"
        for k in ("sport", "nimi", "algus", "koht", "url", "kontrollitud"):
            if not e.get(k):
                errors.append(f"{label}: {k} puudub")
        if e.get("sport") and e["sport"] not in SPORTS:
            errors.append(f"{label}: tundmatu ala {e['sport']!r}")
        if e.get("url") and not str(e["url"]).startswith("https://"):
            errors.append(f"{label}: url peab algama https://")
        if e.get("algus") and not isinstance(e["algus"], date):
            errors.append(f"{label}: algus peab olema kuupäev (2027-04-24)")
        if e.get("kontrollitud") and not isinstance(e["kontrollitud"], date):
            errors.append(f"{label}: kontrollitud peab olema kuupäev")
        if e.get("lopp"):
            if not isinstance(e["lopp"], date):
                errors.append(f"{label}: lopp peab olema kuupäev")
            elif isinstance(e.get("algus"), date) and e["lopp"] < e["algus"]:
                errors.append(f"{label}: lopp peab olema algusest hiljem")
        if e.get("maakond") and e["maakond"] not in COUNTIES:
            errors.append(f"{label}: tundmatu maakond {e['maakond']!r}")
    return errors


def load(path: Path = PATH, today: date | None = None) -> list[ParticipationEvent]:
    if not Path(path).exists():
        return []
    entries = tomllib.loads(Path(path).read_text(encoding="utf-8")).get("uritus", [])
    errors = validate(entries)
    if errors:
        raise ValueError("; ".join(errors))
    out = []
    for e in entries:
        end = e.get("lopp")
        if (end or e["algus"]) < (today or date.min):
            continue
        out.append(ParticipationEvent(
            id=make_id(e["sport"], e["algus"], e["nimi"]), sport=e["sport"], name=e["nimi"], start=e["algus"], end=end, location=e["koht"], region=e.get("maakond", ""),
            distances=list(e.get("distantsid", [])), registration_deadline=None, fee_from=None, beginner_friendly=None, license_required=None, kids_events=None,
            url=e["url"], source=NAME, links=[]))
    return out
