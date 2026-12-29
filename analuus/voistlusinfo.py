"""Võistluse lehe käsitsi lisatud teave ametlikust juhendist (`voistlusinfo.toml`): algusaeg, kavas olevad klassid jms.

Ainult see, mis ametlikus avalikus allikas (liidu juhend, korraldaja leht) kirjas on; arvamusi ega hinnanguid mitte.
Seos kalendriga ala, nime ja alguskuupäeva järgi. `kellaaeg`: kui kalendri allikas kellaaega ei anna, pannakse see
võistluse algusajaks (`rakenda_kellaaeg`). Lehel näidatakse eelvaatena ainult enne võistluse lõppu ja ainult siis,
kui muud ülevaadet pole.
"""

from __future__ import annotations

import logging
import tomllib
from dataclasses import replace
from datetime import date, datetime, time
from pathlib import Path

log = logging.getLogger("voistlusinfo")
FAIL = Path(__file__).resolve().parent.parent / "voistlusinfo.toml"
MARKUS = "Võistluse ametlikest allikatest (juhend, korraldaja leht), mitte tehisintellekti kirjutatud."


def load(path: Path = FAIL) -> list[dict]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")).get("voistlus", [])
    except (OSError, ValueError):
        log.exception("voistlusinfo.toml on vigane")
        return []


def leia(e, kirjed: list[dict]) -> dict | None:
    for k in kirjed:
        if k.get("sport") == e.sport and k.get("nimi") == e.home and str(k.get("algus")) == e.start.date().isoformat():
            return k
    return None


def rakenda_kellaaeg(events: list, kirjed: list[dict]) -> tuple[list, int]:
    """Kellaajata võistlusele juhendi algusaeg (nt judo Eesti MV „algus 11:00“)."""
    out, n = [], 0
    for e in events:
        k = leia(e, kirjed) if e.time_tbc else None
        if k and k.get("kellaaeg"):
            hh, mm = (int(x) for x in str(k["kellaaeg"]).split(":"))
            e = replace(e, start=datetime.combine(e.start.date(), time(hh, mm), tzinfo=e.start.tzinfo), time_tbc=False)
            n += 1
        out.append(e)
    return out, n


class Voistlusinfo:
    def __init__(self, kirjed: list[dict]):
        self.kirjed = kirjed or []

    def for_game(self, e, today: date) -> dict | None:
        k = leia(e, self.kirjed)
        if not k:
            return None
        lopp = date.fromisoformat(e.end) if e.end else e.start.date()
        if lopp < today:
            return None
        osad = [{"title": o["title"], "items": list(o["items"])} for o in k.get("osa", [])]
        if k.get("allikas"):
            osad.append({"title": "Allikas", "items": [k["allikas"]]})
        return {"enne": osad, "lugu": {"pealkiri": "Mida teada", "loigud": list(k.get("loigud", []))}, "markus": MARKUS}
