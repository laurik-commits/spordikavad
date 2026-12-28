"""Kahevõistluse MK tulemused (FIS, fis-ski.com `/DB/`) Otepää MK-etapi eelvaate ja kokkuvõtte jaoks.

robots.txt (fis-ski.com) lubab `/DB/` (keelab `/api/`, `/_next/` jt). Loetakse serveris renderdatud HTML:
  - `nordic-combined/calendar-results.html?seasoncode=<s>&categorycode=WC&sectorcode=NK`  hooaja MK-etapid (1 päring)
  - `general/event-details.html?sectorcode=NK&eventid=<id>&seasoncode=<s>`              etapi võistlused (alanud etapil, kuni kõik tehtud)
  - `general/results.html?sectorcode=NK&raceid=<id>`                                    võistluse tulemus (üks kord, kui on ridu)
  - `nordic-combined/cup-standings.html?…&gendercode=<M|W>`                            MK üldarvestus (2 päringut)
Eestis peetava etapi (Otepää) eelmise hooaja sama koha etapp loetakse üks kord („mullu“).

Salvestatakse ainult individuaalvõistlused: esikolmik ja Eesti read (koht, riik, vahe; ühisstardis on vahe punktides, seda ei
salvestata), võistlejate arv, üldarvestuse esiviisik ja Eesti read. **Nimereegel (CLAUDE.md, omanik 2026-12-28):** FIS annab ainult
sünniaasta, seega nimi salvestatakse ainult siis, kui sportlane on võistluse (üldarvestuses: tänase) päeva seisuga kindlasti
vähemalt 18-aastane (aasta − sünniaasta ≥ 19); muidu nimi jääb tühjaks. Sünniaastat ei salvestata. Viga ei tohi ehitust katki teha.
"""

from __future__ import annotations

import html
import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("fis_nk")

PATH = Path(__file__).resolve().parent / "data" / "fis_kahevoistlus.json"
DB = "https://www.fis-ski.com/DB"
EST = "EST"
KUUD = {k: i for i, k in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
LIIGID = (("Mass Start", "MS"), ("Gundersen", "GU"), ("Compact", "IC"), ("Elimination", "ER"))


def hooaeg(today: date) -> int:
    """FIS-i hooaeg on lõpuaasta: 2026-12-28 → 2027."""
    return today.year + 1 if today.month >= 7 else today.year


def _tekst(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def _read(fragment: str) -> list[str]:
    s = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    s = re.sub(r"<(script|style).*?</\1>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "\n", s)
    return [x.strip() for x in html.unescape(s).split("\n") if x.strip()]


def nimi(fis: str) -> str:
    """"OFTEBRO Einar Luraas" → "Einar Luraas Oftebro" (suurtähtedega osad on perenimi)."""
    osad = fis.split()
    pere = [o for o in osad if o.isupper() and len(o) > 1]
    eesn = [o for o in osad if o not in pere]
    return " ".join(eesn + ["-".join(p.capitalize() for p in o.split("-")) for o in pere])


def taiskasvanu(syndinud: str, aasta: int) -> bool:
    """Ainult sünniaasta on teada: kindlasti 18, kui aasta − sünniaasta ≥ 19."""
    try:
        return aasta - int(syndinud) >= 19
    except (TypeError, ValueError):
        return False


def liik(pealkiri: str) -> str:
    return next((k for s, k in LIIGID if s in pealkiri), "")


def parse_calendar(page: str) -> list[dict]:
    """[{"id", "koht", "riik", "algus": date}] hooaja MK-etappidest."""
    out = []
    for blk in page.split('<div class="table-row reset-padding')[1:]:
        m = re.search(r'id="(\d+)">', blk) or re.search(r"eventid=(\d+)", blk)
        if not m:
            continue
        L = _read(blk)
        d = next((x for x in L if re.match(r"^\d{1,2}(?: [A-Z][a-z]{2})?(?: \d{4})?-\d{1,2} [A-Z][a-z]{2} \d{4}$|^\d{1,2} [A-Z][a-z]{2} \d{4}$", x)), None)
        if not d:
            continue
        lopp = re.search(r"(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})$", d)
        algus = re.match(r"(\d{1,2})(?: ([A-Z][a-z]{2}))?(?: (\d{4}))?", d)
        y, mo = int(lopp.group(3)), KUUD[lopp.group(2)]
        amo = KUUD.get(algus.group(2) or "", mo)
        ay = int(algus.group(3)) if algus.group(3) else (y - 1 if amo > mo else y)
        i = L.index(d)
        riik = next((x for x in L[i + 1:i + 8] if re.fullmatch(r"[A-Z]{3}", x)), "")
        out.append({"id": m.group(1), "koht": L[i + 1], "riik": riik, "algus": date(ay, amo, int(algus.group(1)))})
    return out


def parse_event(page: str, s: int) -> list[dict]:
    """Etapi MK-individuaalvõistlused: [{"id", "paev", "kell", "pealkiri", "sugu", "liik"}]."""
    out = []
    for blk in page.split('<div class="table-row reset-padding ')[1:]:
        m = re.search(r"raceid=(\d+)", blk)
        L = _read(blk)
        d = next((x for x in L if re.fullmatch(r"\d{1,2} [A-Z][a-z]{2}(?: \d{4})?", x)), None)
        if not m or not d:
            continue
        pea = next((x for x in L if " km" in x or "km" in x.split("/")[-1]), "")
        if not pea or "Team" in pea or "WC" not in L:
            continue
        lk = liik(pea)
        if not lk:
            continue
        i = L.index("WC")
        sugu = next((x for x in L[i + 1:i + 3] if x in ("M", "W")), "")
        p, k, *y = d.split()
        mo = KUUD[k]
        paev = date(int(y[0]) if y else (s - 1 if mo >= 7 else s), mo, int(p))
        kell = next((x for x in L[L.index(d) + 1:L.index(d) + 2] if re.fullmatch(r"\d{2}:\d{2}", x)), "")
        out.append({"id": m.group(1), "paev": paev.isoformat(), "kell": kell, "pealkiri": pea, "sugu": sugu, "liik": lk})
    return out


def parse_results(page: str, aasta: int, liik_: str) -> dict | None:
    """{"n", "esikolm": [...], "est": [...]}; iga rida {"koht", "nimi", "riik", "vahe"}; None, kui tulemust pole."""
    rows = []
    for r in re.findall(r'<a class="table-row"[^>]*>(.*?)</a>', page, re.S):
        r = re.sub(r"<!--.*?-->", "", r, flags=re.S)
        c = [x for x in (_tekst(y) for y in re.findall(r"<div[^>]*>(.*?)</div>", r, re.S)) if x]
        if len(c) >= 6 and re.fullmatch(r"[A-Z]{3}", c[5]):
            rows.append(c)
    if not rows:
        return None

    def rida(c):
        koht = int(c[0]) if c[0].isdigit() else None
        vahe = c[-1] if koht and liik_ != "MS" and re.fullmatch(r"\+[\d:.]+", c[-1]) else ""
        return {"koht": koht, "nimi": nimi(c[3]) if taiskasvanu(c[4], aasta) else "", "riik": c[5],
                "vahe": "" if koht == 1 else vahe}
    koos = [rida(c) for c in rows]
    return {"n": len(koos), "esikolm": [r for r in koos if r["koht"] and r["koht"] <= 3],
            "est": [r for r in koos if r["riik"] == EST]}


def parse_standings(page: str, taiskasvanud: set[str]) -> dict | None:
    """Üldarvestuse esiviisik ja Eesti read. Lehel sünniaastat pole: nimi ainult siis, kui sama sportlane on hooaja
    tulemustes täiskasvanuna kirjas (`taiskasvanud`, kuvatav nimi)."""
    L = _read(page)
    parast = next((x for x in L if x.startswith("After ")), "")
    read = []
    k = 0
    while k < len(L) - 6:
        if L[k + 2] == "Overall" and L[k + 3] == "ALL" and L[k + 4].isdigit():
            read.append({"koht": int(L[k + 4]), "fis": L[k], "riik": L[k + 1], "punkte": int(L[k + 5]) if L[k + 5].isdigit() else 0})
            k += 6
        else:
            k += 1
    if not read:
        return None
    m = re.search(r"\((\d+)/(\d+)\)", parast)
    keep = [r for r in read if r["koht"] <= 5 or r["riik"] == EST]
    for r in keep:
        n = nimi(r.pop("fis"))
        r["nimi"] = n if n in taiskasvanud else ""
    return {"voistlusi": int(m.group(1)) if m else None, "kokku": int(m.group(2)) if m else None, "n": len(read), "read": keep}


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _etapp(get, eid: str, s: int, koht: str, riik: str, voist: dict, today: date) -> tuple[int, bool]:
    """Toob etapi puuduvad tulemused; (uusi, kõik_tehtud)."""
    uusi, koik = 0, True
    for r in parse_event(get(f"{DB}/general/event-details.html?sectorcode=NK&eventid={eid}&seasoncode={s}"), s):
        v = voist.setdefault(r["id"], {})
        v.update({**r, "etapp": eid, "koht": koht, "riik": riik, "hooaeg": s})
        if v.get("tulemus"):
            continue
        if r["paev"] >= today.isoformat():
            koik = False
            continue
        try:
            res = parse_results(get(f"{DB}/general/results.html?sectorcode=NK&raceid={r['id']}"), int(r["paev"][:4]), r["liik"])
        except Exception:  # noqa: BLE001 - üks võistlus ei tohi teisi peatada
            log.warning("tulemus puudub: %s", r["id"])
            res = None
        if res:
            v["tulemus"] = res
            uusi += 1
        elif r["paev"] >= date.fromordinal(today.toordinal() - 7).isoformat():
            koik = False   # võib veel tulla
    return uusi, koik


def uuenda(fetcher, today: date, path: Path = PATH) -> int:
    s = hooaeg(today)
    old = load(path)
    d = json.loads(json.dumps(old)) if old.get("hooaeg") == s else {"hooaeg": s}
    etapid = d.setdefault("etapid", {})
    voist = d.setdefault("voistlused", {})
    get = fetcher.get
    uusi = 0
    kal = parse_calendar(get(f"{DB}/nordic-combined/calendar-results.html?seasoncode={s}&categorycode=WC&sectorcode=NK"))
    for ev in kal:
        e = etapid.setdefault(ev["id"], {})
        e.update({"koht": ev["koht"], "riik": ev["riik"], "algus": ev["algus"].isoformat(), "hooaeg": s})
        if e.get("tehtud") or (ev["algus"] > today and ev["riik"] != EST):
            continue
        try:
            n, koik = _etapp(get, ev["id"], s, ev["koht"], ev["riik"], voist, today)
        except Exception:  # noqa: BLE001
            log.warning("etapp ebaõnnestus: %s", ev["id"])
            continue
        uusi += n
        e["tehtud"] = koik and ev["algus"] <= today
    # Eestis peetava etapi eelmise hooaja sama koha etapp (üks kord)
    eesti = any(ev["riik"] == EST for ev in kal)   # kohanimi võib olla eri kujul („Otepaa“ / „Otepää“), seega riigi järgi
    if eesti and not d.get("mullu_loetud"):
        try:
            for ev in parse_calendar(get(f"{DB}/nordic-combined/calendar-results.html?seasoncode={s - 1}&categorycode=WC&sectorcode=NK")):
                if ev["riik"] == EST:
                    _etapp(get, ev["id"], s - 1, ev["koht"], ev["riik"], voist, today)
            d["mullu_loetud"] = True
        except Exception:  # noqa: BLE001
            log.warning("mullune etapp ebaõnnestus")
    taiskasvanud = {r["nimi"] for v in voist.values() for r in (v.get("tulemus") or {}).get("esikolm", []) + (v.get("tulemus") or {}).get("est", [])
                    if r.get("nimi")}
    yld = {}
    for g in ("M", "W"):
        try:
            st = parse_standings(get(f"{DB}/nordic-combined/cup-standings.html?sectorcode=NK&seasoncode={s}&cupcode=WC"
                                     f"&disciplinecode=ALL&gendercode={g}&nationcode="), taiskasvanud)
            if st:
                yld[g] = st
        except Exception:  # noqa: BLE001
            log.warning("üldarvestus %s puudub", g)
    if yld:
        d["yldarvestus"] = {**d.get("yldarvestus", {}), **yld}
    if d != old:
        d.pop("kontrollitud", None)
        d["kontrollitud"] = today.isoformat()
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return uusi
