"""Laskesuusatamise ametlikud tulemused (IBU, www.biathlonworld.com) Eesti vaates: MM-i võistluste eelvaade ja kokkuvõte.

Allikas: IBU ametlik veebileht biathlonworld.com (robots.txt keelab ainult /profile, /live, /news/personalized, /previews).
Leht on serveris valmis tehtud ja selle `__NEXT_DATA__` sisaldab sama JSON-i, mis IBU andmeliideses
(api.biathlonresults.com, mis alates 29.12.2026 nõuab sisselogimist: seda ei kasutata ega minda mööda). Loetakse:
  - `/results`                       hooaja viimased lõppenud võistlused (MK võistluste RaceId-d), üks päring
  - `/results/<RaceId>`              võistluse andmed ja tulemus: MK ainult üks kord pärast lõppu („Final“);
                                     MM-i 12 võistlust (RaceId teada, `MM_KOODID`) üks kord ajakava jaoks, siis pärast algust
  - `/athlete/x/<IBUId>`             ainult Eesti sportlastel, üks kord: sünnikuupäev nimereegli jaoks
Rahvaste karikat lehel serveris pole (laaditakse brauseris andmeliidesest), seega seda ei näidata.

Salvestatakse ainult Eesti read (koht, tiirutöö, vahe võitjaga, teatesõidus vahetus), võistlejate arv ja esikolmiku riigid.
**Nimereegel (omanik 2026-12-28):** täiskasvanute tippvõistlustel (MM, EM, MK) võib nimetada sportlast nime ja ametliku
tulemusega, kui ta on võistluse päeval vähemalt 18-aastane. Vanus kontrollitakse toomise ajal (sportlase leht, ainult mälus) ja
tulemuse reale salvestatakse ainult `nimi`, kui sportlane oli sel päeval täiskasvanu; teadmata vanus või alaealine → nime pole.
Sünnikuupäeva ega IBUId-d (selles on sünnikuupäev) ei salvestata. Teiste riikide sportlaste nimesid ei salvestata.
Viga ei tohi ehitust katki teha (build.py püüab erindid).
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path

log = logging.getLogger("ibu")

PATH = Path(__file__).resolve().parent / "data" / "ibu.json"
SITE = "https://www.biathlonworld.com"
EST = "EST"
MM_KOODID = ("MXRL", "SMSP", "SWSP", "SMPU", "SWPU", "MXSR", "SMIN", "SWIN", "SMRL", "SWRL", "SMMS", "SWMS")   # MM-i 12 võistlust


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


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def next_data(html: str) -> dict:
    """biathlonworld.com lehe `__NEXT_DATA__` → pageProps (leht on serveris valmis tehtud, sama JSON mis IBU andmeliideses)."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("__NEXT_DATA__ puudub")
    return json.loads(m.group(1))["props"]["pageProps"]


def mm_voistlused(s: str) -> list[str]:
    return [f"BT{s}SWRLCH__{k}" for k in MM_KOODID]


def uuenda(fetcher, today: date, now: datetime | None = None, path: Path = PATH) -> int:
    """Toob puuduvad lõppenud võistlused; tagastab uute tulemuste arvu. Kirjutab faili ainult muutuse korral."""
    now = now or datetime.now(timezone.utc)
    praegu = now.strftime("%Y-%m-%dT%H:%M")
    s = hooaeg(today)
    old = load(path)
    d = json.loads(json.dumps(old)) if old.get("hooaeg") == s else {"hooaeg": s}
    voist = d.setdefault("voistlused", {})
    d.pop("sportlased", None)
    d.pop("rahvaste_karikas", None)   # andmeliidese ajast; veebilehel serveris pole
    bios: dict[str, dict] = {}   # ainult mälus
    get = lambda p: next_data(fetcher.get(f"{SITE}{p}"))   # noqa: E731
    uusi = 0
    mk = [c["RaceId"] for c in get("/results").get("initialLatestResults") or []
          if c.get("RaceId", "").startswith(f"BT{s}SWRLCP") and (c.get("StatusText") or "").lower() == "final"]
    for rid in mk + mm_voistlused(s):
        v = voist.get(rid) or {}
        if v.get("tulemus"):
            continue
        mm = rid in mm_voistlused(s)
        if mm and v.get("algus") and v["algus"] > praegu:   # MM-i ajakava on teada, võistlus alles ees
            continue
        try:
            st = get(f"/results/{rid}")["resultsInitialState"]
        except Exception:  # noqa: BLE001 - üks võistlus ei tohi teisi peatada
            log.warning("võistluse leht puudub: %s", rid)
            continue
        c, ev = st.get("Competition") or {}, st.get("SportEvt") or {}
        if not c.get("StartTime"):
            continue
        v = voist.setdefault(rid, {})
        v.update({"etapp": ev.get("EventId") or rid[:-4], "koht": ev.get("ShortDescription"), "riik": ev.get("Nat"), "mm": mm,
                  "algus": c.get("StartTime"), "kirjeldus": c.get("ShortDescription") or c.get("Description"), "km": c.get("km")})
        if c["StartTime"] > praegu or (c.get("StatusText") or "").lower() != "final":
            continue
        try:
            res = parse_results(st)
            if not res["lopp"]:
                continue
            for r in res["est"]:
                ib = r.pop("ibuid", None)
                if not ib:
                    continue
                if ib not in bios:
                    try:
                        bios[ib] = get(f"/athlete/x/{ib}").get("initialBio") or {}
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
    if d != old:
        d.pop("kontrollitud", None)
        d["kontrollitud"] = today.isoformat()
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return uusi
