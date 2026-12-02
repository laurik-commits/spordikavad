"""Osalemisürituse andmemudel (eraldi mängu `Event`-ist). Kui allikas väärtust ei anna, jääb see `None`/tühjaks: omadusi (nt algajasõbralikkust) ei arvata."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import date, datetime

SPORTS = {"orienteerumine": "Orienteerumine", "jooks": "Jooksud", "suusatamine": "Suusavõistlused", "rattasport": "Rattasport", "ujumine": "Ujumine",
          "sulgpall": "Sulgpall", "tennis": "Tennis", "aerutamine": "Aerutamine"}


@dataclass
class ParticipationEvent:
    id: str
    sport: str                       # SPORTS võti
    name: str
    start: date | datetime
    end: date | datetime | None
    location: str                    # koht (nagu allikas ütleb)
    region: str                      # maakond (nt "Harjumaa") või "" kui ei tea
    distances: list[str]             # nt ["5 km", "10 km", "21,1 km"]
    registration_deadline: date | None
    fee_from: float | None           # väikseim stardimaks eurodes, kui teada
    beginner_friendly: bool | None   # None = teadmata, EI arvata
    license_required: bool | None    # None = teadmata
    kids_events: bool | None
    url: str                         # ürituse või registreerimise leht
    source: str                      # peamine allikas (adapteri nimi)
    links: list[dict] = field(default_factory=list)   # täiendavad viited [{"label", "url"}]: allika leht, korraldaja koduleht

    @property
    def start_date(self) -> date:
        return self.start.date() if isinstance(self.start, datetime) else self.start

    @property
    def last_date(self) -> date:
        e = self.end or self.start
        return e.date() if isinstance(e, datetime) else e

    def to_dict(self) -> dict:
        d = asdict(self)
        for k in ("start", "end", "registration_deadline"):
            v = d[k]
            d[k] = v.isoformat() if v is not None else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ParticipationEvent":
        def dt(v):
            if v is None:
                return None
            return datetime.fromisoformat(v) if "T" in v else date.fromisoformat(v)
        d = dict(d)
        d["start"], d["end"] = dt(d["start"]), dt(d.get("end"))
        rd = d.get("registration_deadline")
        d["registration_deadline"] = date.fromisoformat(rd) if rd else None
        return cls(**d)


def norm(text: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", plain).strip()


def make_id(sport: str, start: date | datetime, name: str) -> str:
    """Stabiilne ID: ala + alguskuupäev + nimi (kuupäeva muutus annab uue ID, nagu mängudel)."""
    d = start.date() if isinstance(start, datetime) else start
    key = "|".join(["votan_osa", sport, d.isoformat(), norm(name)])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
