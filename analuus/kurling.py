"""Kurlingu turniiri lehe eelvaade ja kokkuvõte turniiri ajaloost (andmed: `kurling.toml`, käsitsi).

Kalendri rida (sport „kurling“) seotakse turniiriga pealkirja alamtekstide (`seos`) ja kuu järgi. Ainult riigid, nimesid ei
näidata. Enne: mitu korda peetud, Eesti finaalid ja parimad kohad, võidud riikide kaupa, rahvusvahelise kalendri mängupäevad.
Pärast (kui sama aasta tulemus on failis): esikolmik ja Eesti koht, võrdlus varasemaga.
"""

from __future__ import annotations

import tomllib
from collections import Counter
from datetime import date
from pathlib import Path

from analuus.laskesuusatamine import riik as _riik

FAIL = Path(__file__).resolve().parent.parent / "kurling.toml"
EST = "EST"
MARKUS = "Arvutatud turniiri varasematest ametlikest tulemustest, mitte tehisintellekti kirjutatud. Kurlingus nimesid ei näidata."


def load(path: Path = FAIL) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


def riik(k: str) -> str:
    return " ja ".join(_riik(x) for x in k.split("/")) + (" (segapaar)" if "/" in k else "")


def loend(x: list) -> str:
    x = [str(a) for a in x]
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " ja " + x[-1]


def kordi(n: int) -> str:
    return "üks kord" if n == 1 else f"{n} korda"


class Kurling:
    def __init__(self, data: dict):
        self.t = (data or {}).get("turniir") or []

    def turniir_for(self, e) -> dict | None:
        if e.sport != "kurling":
            return None
        h = e.home.lower()
        return next((t for t in self.t if all(s in h for s in t["seos"]) and e.start.month == t.get("kuu", e.start.month)), None)

    def enne(self, t: dict, aasta: int) -> dict:
        tul = [r for r in t["tulemused"] if r["aasta"] < aasta]
        loigud = [f"{t['nimi']} on peetud {len(tul)} korda ({tul[0]['aasta']}–{tul[-1]['aasta']})."
                  + (f" Rahvusvahelise kalendri järgi on tänavu mängud {t['mangud']}." if t.get("mangud") else "")]
        finaal = [r["aasta"] for r in tul if EST in r["kohad"][:2]]
        voidud = [r["aasta"] for r in tul if r["kohad"][0] == EST]
        if voidud:
            loigud.append(f"Eesti paar on turniiri võitnud {kordi(len(voidud))} ({loend(voidud)}).")
        if finaal:
            s = f"Eesti paar on olnud finaalis {kordi(len(finaal))} ({loend(finaal)})"
            loigud.append(s + (", aga turniiri pole kordagi võitnud." if not voidud else "."))
        kolmas = [r["aasta"] for r in tul if len(r["kohad"]) > 2 and r["kohad"][2] == EST and r["aasta"] not in finaal]
        if kolmas:
            loigud.append(f"Ülejäänud aastatest oli Eesti paar kolmas {'aastal' if len(kolmas) == 1 else 'aastatel'} {loend(kolmas)}.")
        c = Counter(r["kohad"][0] for r in tul)
        jrk = sorted(c.items(), key=lambda kv: (-kv[1], riik(kv[0])))
        loigud.append("Võidud riikide kaupa: " + ", ".join(f"{riik(k)} {n}" for k, n in jrk) + ".")
        jarj = 0
        for r in reversed(tul):
            if r["kohad"][0] != tul[-1]["kohad"][0]:
                break
            jarj += 1
        if jarj >= 2:
            loigud.append(f"{riik(tul[-1]['kohad'][0])} on võitnud {jarj} viimast turniiri järjest.")
        items = [f"{r['aasta']}: " + ", ".join(f"{i}. {riik(k)}" for i, k in enumerate(r["kohad"], 1)) for r in reversed(tul)]
        return {"enne": [{"title": "Varasemad tulemused", "items": items}],
                "lugu": {"pealkiri": f"Mis on kaalul: {t['nimi']}", "loigud": loigud}, "markus": MARKUS}

    def parast(self, t: dict, r: dict) -> dict:
        k = r["kohad"]
        loigud = ["Esikolmik: " + ", ".join(f"{i}. {riik(x)}" for i, x in enumerate(k[:3], 1)) + "."]
        est = [i for i, x in enumerate(k, 1) if x == EST]
        if est:
            loigud.append(f"Eesti parim paar oli {est[0]}.")
        pea = f"{t['nimi']} {r['aasta']}: " + (f"Eesti {est[0]}." if est else f"võitis {riik(k[0])}")
        return {"parast": [], "lugu": {"pealkiri": pea, "loigud": loigud}, "markus": MARKUS}

    def for_game(self, e, today: date | None = None) -> dict | None:
        t = self.turniir_for(e)
        if not t:
            return None
        r = next((x for x in t["tulemused"] if x["aasta"] == e.start.year), None)
        if r:
            return self.parast(t, r)
        if today and e.end and date.fromisoformat(str(e.end)) < today:
            return None
        return self.enne(t, e.start.year)
