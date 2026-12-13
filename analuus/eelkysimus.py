"""„Enne mängu küsisime“ (omaniku otsus 2026-12-13): enne võrkpallimängu üks kontrollitav küsimus arvudega, pärast mängu vastus.

Küsimus tuleb side-out mudelist (`ulevaade.Ulevaated._sideout`, ainult varasemad mängud) ja salvestatakse faili
`data/eelkysimused.json` (mängu id → küsimus). Võrguga ehitus kirjutab küsimuse üle seni, kuni mäng pole alanud; pärast algust
seda enam ei muudeta (lukus). Pärast mängu arvutab kood vastuse iga palli käigust (`vorkpall_statistika` "pallid"), seega saab lugeja
seda ise kontrollida ka siis, kui mäng läks teisiti, kui mudel ootas.

Küsimuse liigid:
- `murre_lavi` (soosik ≥ 60%): mitu % oma servil peab altvedaja võitma, et mäng oleks mudeli järgi võrdne (vastase servil sama ootus
  kui mudelil). Lävi kirjeldab võrdse mängu stsenaariumi, mitte võidutingimust.
- `sideout_duell` (tasavägisem mäng): kumb võidab rohkem palle vastase servilt; mudeli ootus mõlemale.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import sideout as so

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "data" / "eelkysimused.json"
VERSIOON = "sideout-1"
TASEMED = (1, 2)


def _p(x: float) -> str:
    return f"{round(100 * x)}%"


def load(path: Path = PATH) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("kysimused", {})
    except (OSError, ValueError):
        return {}


def save(data: dict[str, dict], path: Path = PATH) -> None:
    Path(path).write_text(json.dumps({"kysimused": dict(sorted(data.items()))}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                          encoding="utf-8")


def koosta(r) -> dict | None:
    """Küsimus mängu kohta praeguse side-out mudeli järgi; None, kui mudelit pole (vähe statistikaga mänge)."""
    if r.sport != "vorkpall" or r.level not in TASEMED or not r.sideout or r.t:
        return None
    pa, pb = r.sideout.get("pall") or (None, None)   # kodu servil kodu võit, külalise servil külalise võit
    if pa is None:
        return None
    (_, mu_k), (_, mu_v) = r.sideout["pr"]
    vord = r.sideout.get("vordne")
    if vord:
        team, vaja, ootus, hooaeg = vord
        kodus = team == r.kodu
        vastane = r.kyl if kodus else r.kodu
        so_ootus = 1 - (pb if kodus else pa)
        return {"liik": "murre_lavi", "meeskond": team, "vastane": vastane, "vaja": round(vaja, 3), "ootus": round(ootus, 3),
                "hooaeg": round(hooaeg, 3), "so_ootus": round(so_ootus, 3), "mudel": VERSIOON,
                "tekst": f"Kas {team} võidab oma servil vähemalt {_p(vaja)} pallidest? Hooajal on see olnud {_p(hooaeg)}, "
                         f"{'aga' if ootus < hooaeg - 0.015 else 'ja'} mudel ootab {vastane} vastu {_p(ootus)}. "
                         f"Umbes {_p(vaja)} juures oleks mäng mudeli järgi võrdne."}
    so_k, so_v = 1 - pb, 1 - pa
    return {"liik": "sideout_duell", "kodu": r.kodu, "kylaline": r.kyl, "so_kodu": round(so_k, 3), "so_kyl": round(so_v, 3), "mudel": VERSIOON,
            "tekst": f"Kumb võidab rohkem palle vastase servilt? Mudel ootab {r.kodu} puhul {_p(so_k)} ja {r.kyl} puhul {_p(so_v)}; "
                     f"kellel see õnnestub, sellel on mäng tavaliselt käes."}


def uuenda(u, olemas: dict[str, dict], now: datetime) -> tuple[dict[str, dict], bool]:
    """Uued ja uuendatud küsimused mängudele, mis pole veel alanud; alanud mängu küsimus jääb lukku. (küsimused, kas muutus)."""
    out = dict(olemas)
    muutus = False
    for r in u.recs.values():
        if r.t or r.start <= now:
            continue
        q = koosta(r)
        if not q:
            continue
        vana = out.get(r.id)
        if vana and {k: v for k, v in vana.items() if k != "loodud"} == q:
            continue
        out[r.id] = {**q, "loodud": now.isoformat(timespec="minutes")}
        muutus = True
    return out, muutus


def _servid(st: dict, pool: str) -> list[tuple[int, int, int, int]]:
    """Seti kaupa (oma servi pallid, neist võidetud, vastase servi pallid, neist võidetud) iga palli käigust (teadmata serveerija välja)."""
    pb = so.pallid(st)
    if not pb:
        return []
    out = []
    for sett_ in pb:
        s = sw = r = rw = 0
        for w, srv, _ in sett_:
            if not srv:
                continue
            if srv == pool:
                s, sw = s + 1, sw + (w == pool)
            else:
                r, rw = r + 1, rw + (w == pool)
        out.append((s, sw, r, rw))
    return out


def vastus(u, r, q: dict) -> dict | None:
    """Vastus peetud mängule iga palli käigust: {"tekst", "arvud"}; None, kui käiku pole (vastus tuleb järgmisel ehitusel)."""
    st = u.stat.get(r.id) if r.t else None
    if not st or not st.get("pallid"):
        return None
    if q["liik"] == "murre_lavi":
        team = q["meeskond"]
        pool = "k" if team == r.kodu else "v"
        sets = _servid(st, pool)
        s, sw = sum(x[0] for x in sets), sum(x[1] for x in sets)
        rc, rw = sum(x[2] for x in sets), sum(x[3] for x in sets)
        if not s or not rc:
            return None
        pct, so_pct = sw / s, rw / rc
        voitis = (r.t.kodu > r.t.kylaline) == (pool == "k")
        ule = pct >= q["vaja"]
        osad = ", ".join(_p(x[1] / x[0]) for x in sets if x[0])
        tekst = (f"{'Jah' if ule else 'Ei'}: {team} võitis oma servil {_p(pct)} pallidest ({sw} palli {s}-st; settide kaupa {osad}). "
                 f"Mudel ootas {_p(q['ootus'])}, võrdseks mänguks oli vaja umbes {_p(q['vaja'])}.")
        if ule and not voitis:
            tekst += (f" Lävi ületati, aga mäng läks kaotsi: vastase servilt võitis {team} {_p(so_pct)} pallidest "
                      f"({rw} palli {rc}-st), mudel ootas {_p(q['so_ootus'])}.")
        elif not ule and voitis:
            tekst += (f" Lävi jäi ületamata, aga {team} võitis siiski: vastase servilt tuli {_p(so_pct)} pallidest "
                      f"({rw} palli {rc}-st), mudel ootas {_p(q['so_ootus'])}.")
        return {"tekst": tekst, "arvud": {"murre_pct": round(100 * pct), "servipalle": s, "voidetud": sw, "side_out_pct": round(100 * so_pct),
                                          "vastase_servipalle": rc, "side_out_voidetud": rw, "lavi_uletatud": ule}}
    if q["liik"] == "sideout_duell":
        k, v = _servid(st, "k"), _servid(st, "v")
        kr, kw = sum(x[2] for x in k), sum(x[3] for x in k)
        vr, vw = sum(x[2] for x in v), sum(x[3] for x in v)
        if not kr or not vr:
            return None
        pk, pv = kw / kr, vw / vr
        parem = r.kodu if pk > pv else r.kyl if pv > pk else None
        alg = f"{parem} võitis vastase servilt rohkem" if parem else "Mõlemad võitsid vastase servilt sama palju"
        tekst = (f"{alg}: {r.kodu} {_p(pk)} ({kw} palli {kr}-st, mudel ootas {_p(q['so_kodu'])}), "
                 f"{r.kyl} {_p(pv)} ({vw} palli {vr}-st, mudel ootas {_p(q['so_kyl'])}).")
        return {"tekst": tekst, "arvud": {"side_out_kodu_pct": round(100 * pk), "side_out_kyl_pct": round(100 * pv),
                                          "kodu_palle": kr, "kodu_voidetud": kw, "kyl_palle": vr, "kyl_voidetud": vw}}
    return None


def plokk(u, r) -> dict | None:
    """Peetud mängu leht: {"kysimus", "vastus" (None = ootab käiku), "loodud"} salvestatud küsimusest; None, kui küsimust polnud."""
    q = (getattr(u, "eelkysimused", None) or {}).get(r.id)
    if not q or not r.t:
        return None
    v = vastus(u, r, q)
    return {"kysimus": q["tekst"], "vastus": v["tekst"] if v else None, "arvud": v["arvud"] if v else None, "loodud": q.get("loodud", ""),
            "liik": q["liik"]}
