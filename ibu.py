"""Laskesuusatamise ametlikud tulemused (IBU, api.biathlonresults.com) Eesti vaates: MM-i võistluste eelvaade ja kokkuvõte.

Allikas: IBU avalik JSON (`https://api.biathlonresults.com/modules/sportapi/api/…`, sama, mida kasutab biathlonresults.com).
robots.txt puudub (404), seega piiranguid pole. Loetakse:
  - `Events?SeasonId=<hooaeg>&Level=1`  hooaja MK-etapid ja MM (üks päring)
  - `Competitions?EventId=<etapp>`       etapi võistlused (ainult alanud etappidel, kuni kõigil võistlustel on tulemus; MM-il alati)
  - `Results?RaceId=<võistlus>`          ainult üks kord, kui võistlus on lõppenud („Final“)
  - `CupResults?CupId=…NC`               rahvaste karikas (mehed, naised), kaks päringut
  - `CISBios?IBUId=<sportlane>`          ainult Eesti sportlastel, üks kord: sünnikuupäev nimereegli jaoks

Salvestatakse ainult Eesti read (koht, tiirutöö, vahe võitjaga, teatesõidus vahetus), võistlejate arv ja esikolmiku riigid.
**Nimereegel (omanik 2026-12-28):** täiskasvanute tippvõistlustel (MM, EM, MK) võib nimetada sportlast nime ja ametliku
tulemusega, kui ta on võistluse päeval vähemalt 18-aastane. Vanus kontrollitakse toomise ajal (CISBios, ainult mälus) ja
tulemuse reale salvestatakse ainult `nimi`, kui sportlane oli sel päeval täiskasvanu; teadmata vanus või alaealine → nime pole.
Sünnikuupäeva ega IBUId-d (selles on sünnikuupäev) ei salvestata. Teiste riikide sportlaste nimesid ei salvestata.
Viga ei tohi ehitust katki teha (build.py püüab erindid).
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path

log = logging.getLogger("ibu")

PATH = Path(__file__).resolve().parent / "data" / "ibu.json"
API = "https://api.biathlonresults.com/modules/sportapi/api"
EST = "EST"
MM_KLASS = "BTSWRLCH"   # MM; MK on BTSWRLCP


def hooaeg(today: date) -> str:
    """2026-12-28 → "2627" (hooaeg algab juulis)."""
    a = today.year if today.month >= 7 else today.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def kood(race_id: str) -> tuple[str, str]:
    """RaceId lõpp → (sugu, ala): "…SWSP" → ("W", "SP"), "…MXRL" → ("X", "RL"), "…MXSR" → ("X", "SR")."""
    k = race_id[-4:]
    if k.startswith("MX"):
        return "X", k[2:]
    return k[1], k[2:]


def taisealine_alates(syndinud: str | None) -> str | None:
    """Sünnikuupäev "1996-08-13T00:00:00" → 18. sünnipäev "2014-08-13"; puudub → None."""
    if not syndinud:
        return None
    try:
        d = date.fromisoformat(syndinud[:10])
    except ValueError:
        return None
    try:
        return d.replace(year=d.year + 18).isoformat()
    except ValueError:   # 29. veebruar
        return date(d.year + 18, 3, 1).isoformat()


# IBU kirjutab täpitähed ümber (ä → AE, ö → OE, ü → UE). Automaatselt tagasi teisendada ei saa (nt Koemets on päris nimi),
# seega Eesti sportlaste õige kirjapilt käsitsi; uus nimi lisa siia (perenimi IBU kujul suurtähtedega → õige kuju).
OIGE_KIRJAPILT = {"KUELM": "Külm", "TALIHAERM": "Talihärm"}


def nimi(full: str) -> str:
    """IBU "Susan KUELM" → "Susan Külm": perenimi suurtähtedes → tavakuju (ka sidekriipsuga), täpitähed tabelist."""
    osad = []
    for s in full.split():
        if s.isupper():
            s = OIGE_KIRJAPILT.get(s) or "-".join(p.capitalize() for p in s.split("-"))
        osad.append(s)
    return " ".join(osad)


def _int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def parse_results(data: dict) -> dict:
    """Results-vastus → {"lopp": bool, "n", "est": [...], "esikolm": [riigid]}. Ainult Eesti read ja riigid, nimed eraldi (IBUId)."""
    comp = data.get("Competition") or {}
    rows = data.get("Results") or []
    team = any(r.get("IsTeam") for r in rows)
    pea = [r for r in rows if bool(r.get("IsTeam")) == team]
    est = []
    for r in rows:
        if r.get("Nat") != EST:
            continue
        if team and not r.get("IsTeam"):   # teatesõidu vahetus
            est.append({"vahetus": r.get("Leg"), "ibuid": r.get("IBUId"), "tiir": r.get("ShootingTotal"),
                        "vahetuse_koht": _int(r.get("LegRank"))})
            continue
        est.append({"koht": _int(r.get("Rank")), "irm": r.get("IRM") or "", "tiir": r.get("ShootingTotal"),
                    "tiirud": r.get("Shootings"), "vahe": r.get("Behind"), "ibuid": None if team else r.get("IBUId")})
    jrk = sorted((r for r in pea if _int(r.get("Rank")) and _int(r["Rank"]) <= 3), key=lambda r: _int(r["Rank"]))
    return {"lopp": (comp.get("StatusText") or "").lower() == "final" and bool(data.get("IsResult")),
            "n": len(pea), "tiire": comp.get("NrShootings"), "esikolm": [[_int(r["Rank"]), r.get("Nat")] for r in jrk], "est": est}


def parse_cup(data: dict) -> dict | None:
    rows = data.get("Rows") or []
    if not rows:
        return None
    est = next((r for r in rows if r.get("Nat") == EST), None)
    if not est:
        return None
    return {"koht": _int(est.get("Rank")), "n": len(rows), "punkte": _int(est.get("Score")),
            "liider": rows[0].get("Nat"), "liidri_punkte": _int(rows[0].get("Score")),
            "voistlusi": data.get("RaceCount"), "seis": (data.get("AsOf") or "")[:10]}


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def uuenda(fetcher, today: date, now: datetime | None = None, path: Path = PATH) -> int:
    """Toob puuduvad lõppenud võistlused; tagastab uute tulemuste arvu. Kirjutab faili ainult muutuse korral."""
    now = now or datetime.now(timezone.utc)
    s = hooaeg(today)
    old = load(path)
    d = json.loads(json.dumps(old)) if old.get("hooaeg") == s else {"hooaeg": s}
    voist = d.setdefault("voistlused", {})
    d.pop("sportlased", None)
    bios: dict[str, dict] = {}   # ainult mälus
    get = lambda p: json.loads(fetcher.get(f"{API}/{p}"))   # noqa: E731
    uusi = 0
    for ev in get(f"Events?SeasonId={s}&Level=1"):
        klass = ev.get("EventClassificationId") or ""
        if not klass.startswith("BTSWRLC"):
            continue
        mm = klass == MM_KLASS
        algus = ev.get("FirstCompetitionDate") or ev.get("StartDate") or ""
        valmis = [v for v in voist.values() if v.get("etapp") == ev["EventId"]]
        if not mm and (algus > now.strftime("%Y-%m-%dT%H:%M") or (valmis and all(v.get("tulemus") for v in valmis))):
            continue
        try:
            comps = get(f"Competitions?EventId={ev['EventId']}")
        except Exception:  # noqa: BLE001 - üks etapp ei tohi teisi peatada
            log.warning("etapi võistlused puuduvad: %s", ev["EventId"])
            continue
        for c in comps:
            rid = c["RaceId"]
            v = voist.setdefault(rid, {})
            v.update({"etapp": ev["EventId"], "koht": ev.get("ShortDescription"), "riik": ev.get("Nat"), "mm": mm,
                      "algus": c.get("StartTime"), "kirjeldus": c.get("ShortDescription") or c.get("Description"), "km": c.get("km")})
            if v.get("tulemus") or not c.get("StartTime") or c["StartTime"] > now.strftime("%Y-%m-%dT%H:%M"):
                continue
            if (c.get("StatusText") or "").lower() != "final":
                continue
            try:
                res = parse_results(get(f"Results?RaceId={rid}"))
                if not res["lopp"]:
                    continue
                for r in res["est"]:
                    ib = r.pop("ibuid", None)
                    if not ib:
                        continue
                    if ib not in bios:
                        try:
                            bios[ib] = get(f"CISBios?IBUId={ib}")
                        except Exception:  # noqa: BLE001 - vanus teadmata → nime ei näidata
                            bios[ib] = {}
                    b = bios[ib]
                    t18 = taisealine_alates(b.get("Birthdate"))
                    if t18 and t18 <= c["StartTime"][:10] and b.get("FullName"):
                        r["nimi"] = nimi(b["FullName"])
            except Exception:  # noqa: BLE001
                log.warning("tulemus puudub: %s", rid)
                continue
            v["tulemus"] = res
            uusi += 1
    karikas = {}
    for sugu in ("M", "W"):
        try:
            k = parse_cup(get(f"CupResults?CupId=BT{s}SWRLCP__S{sugu}NC"))
            if k:
                karikas[sugu] = k
        except Exception:  # noqa: BLE001
            log.warning("rahvaste karikas %s puudub", sugu)
    if karikas:
        d["rahvaste_karikas"] = karikas
    if d != old:
        d.pop("kontrollitud", None)
        d["kontrollitud"] = today.isoformat()
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return uusi
