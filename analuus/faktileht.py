"""Võrkpalli mängu faktileht (omaniku otsus 2026-12-12): kõik arvud, millest kommentaari kirjutaja (agent) tohib teksti teha.

Põhimõte: **kood arvutab, kirjutaja ainult sõnastab.** Faktileht on JSON, mille arvud tulevad meie andmetest (tulemused, meeskondade
statistika `vorkpall_statistika.py` ja iga palli käik ilma nimedeta, side-out mudel `sideout.py`). Kommentaar tohib kasutada ainult
faktilehe arve ja nimesid; `analuus/kommentaar.py` kontrollib seda automaatselt. Mängijate, treenerite ja kohtunike andmeid faktilehel pole
(neid ei koguta).

Kaks liiki: `enne` (eelseisev mäng: ainult varasemad mängud) ja `parast` (peetud mäng statistikaga: selle mängu arvud, setid, seeriad,
aeg-mahad ja hooaeg enne mängu võrdluseks). Kõik võrkpalli tase 1 ja 2 täiskasvanute mängud (meistriliiga, Balti liiga, karikas, esiliiga).

Käivitus: `python -m analuus.faktileht <mängu id>` (prindib faktilehe), `python -m analuus.faktileht --vaja` (mängud, millele kommentaar
puudub või on vananenud).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import eelkysimus
from . import rollid as ro
from . import sideout as so
from . import tulemus as tul

ROOT = Path(__file__).resolve().parent.parent
KAUST = ROOT / "kommentaarid"
VERSIOON = 1
TASEMED = (1, 2)
SEERIA = 3            # nii pikk punktiseeria on „seeria“
PAEVI_ETTE = 1        # --vaja: eelseisvad mängud täna ja homme (agent käib iga päev)
PAEVI_TAGASI = 3      # --vaja: peetud mängud nii mitu päeva tagasi
MOISTED = {
    "hooaeg": "meeskonna mängud ja keskmised ENNE seda mängu (kõik võistlused, ka välismaa mängud; statistika ainult Eesti mängudest)",
    "side_out_pct": "vastase serviga alanud pallidest võidetud osa",
    "murre_pct": "oma serviga alanud pallidest võidetud osa",
    "mudeli_profiil": "side-out ja murre kahandatuna liiga keskmise poole (väike valim); koht samast soost meeskondade seas",
    "pos_vastuvott_pct": "positiivse (hea või täpse) vastuvõtu osa",
    "runnaku_tohusus_pct": "rünnakupunktid rünnakute arvust",
    "punkte_oma_tegevusest": "rünnaku-, bloki- ja servipunktid (ilma vastase vigadeta)",
    "palle_voidetud": "kõik võidetud pallid (setiskooride summa)",
    "faasid": "pallid seisu järgi: 0-10 (seti algus), 11-19, 20+ (seti lõpp, setid 1-4), 5. sett",
    "seeriad_3": "punktiseeriad, kus üks meeskond võitis vähemalt 3 palli järjest",
    "aeg_mahad": "meeskonna enda aeg-mahad; jargmine_pall = kas aeg-maha järel järgmine pall võideti",
    "arvutatud_tabel": "meie tulemustest arvutatud järjestus, mitte ametlik tabel",
    "mudel": "meelelahutuslik hinnang, mitte kihlveo nõuanne",
    "rollid": "rünnakupunktid rollide kaupa (a nurgaründajad, d diagonaal, t tsentrid, s sidemängija), % teada rolliga punktidest; roll on "
              "klubi koosseisu positsioon, mitte palli asukoht (rünnaku tsooni allikas pole); rollid_hooaeg = hooaeg enne mängu",
    "eelkysimus": "enne mängu salvestatud küsimus (lukus mängu algusest); murre_lavi: vaja_pct = oma servil võidetud pallide % võrdseks "
                  "mänguks (mitte võidutingimus), ootus_pct = mudeli ootus selle vastase vastu; vastus = iga palli käigust arvutatud tegelik tulemus",
    "staadium": "väljalangemismängu staadium (karikas, play-off); tee_siia = meeskonna varasemad mängud samas turniiris, tulemus meeskonna vaatest",
}
MIN_AEG_MAHA = 15     # aeg-mahade kokkuvõte hooaja kohta alles siis, kui neid on nii palju


def _pct(a: float, b: float) -> int | None:
    return round(100 * a / b) if b else None


def _d1(x: float) -> float:
    return round(x, 1)


def _kp(d: date) -> str:
    return f"{d.day}.{d.month}.{d.year}"


# ---- ühe mängu ühe meeskonna näitajad iga palli käigust ------------------------------------------------------------------

def _faas(a: int, b: int, sett: int) -> str:
    if sett == 5:
        return "5. sett"
    if a >= 20 or b >= 20:
        return "20+"
    return "0-10" if max(a, b) <= 10 else "11-19"


def kaigu_naitajad(st: dict, pool: str) -> dict | None:
    """Ühe meeskonna (pool 'k' kodu, 'v' külaline) loendid iga palli käigust; None, kui käiku pole."""
    pb, raw = so.pallid(st), st.get("pallid")
    if not pb or not raw:
        return None
    vastane = "v" if pool == "k" else "k"
    m: dict = defaultdict(int)
    for si, (sett_, toks) in enumerate(zip(pb, raw), start=1):
        a = b = 0
        jada_w, jada_n = None, 0
        for w, srv, _ in sett_:
            f = _faas(a, b, si)
            m["faas_kokku:" + f] += 1
            m["faas_voidetud:" + f] += w == pool
            if srv:
                if srv == pool:
                    m["servid"] += 1
                    m["murded"] += w == pool
                else:
                    m["vastase_servid"] += 1
                    m["sideoutid"] += w == pool
            if w == jada_w:
                jada_n += 1
            else:
                if jada_n >= SEERIA:
                    m["seeriad_oma" if jada_w == pool else "seeriad_vastase"] += 1
                jada_w, jada_n = w, 1
            m["pikim_oma" if w == pool else "pikim_vastase"] = max(m["pikim_oma" if w == pool else "pikim_vastase"], jada_n)
            a, b = a + (w == "k"), b + (w == "v")
        if jada_n >= SEERIA:
            m["seeriad_oma" if jada_w == pool else "seeriad_vastase"] += 1
        eelnevad: list[str] = []
        tl = toks.split()
        for i, t in enumerate(tl):
            if t[0] != "T":
                eelnevad.append(t[0])
                continue
            if t[1] != pool:
                continue
            m["aeg_maha"] += 1
            jarg = next((x[0] for x in tl[i + 1:] if x[0] != "T"), None)
            if jarg:
                m["aeg_maha_jargmine"] += 1
                m["aeg_maha_jargmine_voidetud"] += jarg == pool
                n = 0
                for p in reversed(eelnevad):
                    if p != vastane:
                        break
                    n += 1
                if n >= 2:
                    m["aeg_maha_seerias"] += 1
                    m["aeg_maha_seerias_katkes"] += jarg == pool
    return dict(m)


def _kokkuvotte_arvud(a: dict) -> dict:
    """Mängu kokkuvõtte arvud ühele meeskonnale (DataProjecti TOTALS)."""
    out = {}
    for k_in, k_out in (("punkte", "punkte_oma_tegevusest"), ("asse", "asse"), ("serviviga", "servivigu"), ("blokipunkte", "blokipunkte"),
                        ("runnakupunkte", "runnakupunkte"), ("runnakuid", "runnakuid"), ("vastuvotuviga", "vastuvotuvigu"),
                        ("vastuvott_pos", "pos_vastuvott_pct"), ("runnaku_pct", "runnaku_tohusus_pct")):
        if a.get(k_in) is not None:
            out[k_out] = a[k_in]
    return out


def _protsendid(m: dict | None) -> dict:
    if not m:
        return {}
    out = {"side_out_pct": _pct(m.get("sideoutid", 0), m.get("vastase_servid", 0)), "murre_pct": _pct(m.get("murded", 0), m.get("servid", 0)),
           "seeriad_3_oma": m.get("seeriad_oma", 0), "seeriad_3_vastase": m.get("seeriad_vastase", 0),
           "pikim_seeria_oma": m.get("pikim_oma", 0), "pikim_seeria_vastase": m.get("pikim_vastase", 0), "aeg_mahte": m.get("aeg_maha", 0)}
    faasid = {}
    for f in ("0-10", "11-19", "20+", "5. sett"):
        n = m.get("faas_kokku:" + f, 0)
        if n:
            faasid[f] = {"palle": n, "voidetud_pct": _pct(m.get("faas_voidetud:" + f, 0), n)}
    out["faasid"] = faasid
    return {k: v for k, v in out.items() if v is not None}


# ---- hooaeg ---------------------------------------------------------------------------------------------------------------

def _hooaja_statistika(u, team: str, r, kaasa: bool = False) -> dict | None:
    """Meeskonna statistikaga mängud enne `r`-i (kõik võistlused): keskmised ja käigu loendid kokku."""
    games = [x for x in u.by_team[(r.sport, team)] if x.t and x.id in u.stat and (x.start <= r.start if kaasa else x.start < r.start)]
    if not games:
        return None
    s = defaultdict(float)
    kaik: dict = defaultdict(int)
    n = n_kaik = 0
    for x in games:
        st = u.stat[x.id]
        pool = "k" if x.kodu == team else "v"
        a = st["kodu"] if pool == "k" else st["kyl"]
        if a.get("asse") is None:
            continue
        n += 1
        for k in ("asse", "serviviga", "blokipunkte", "punkte"):
            s[k] += a.get(k) or 0
        if a.get("vastuvotte") and a.get("vastuvott_pos") is not None:
            s["vpos"] += a["vastuvott_pos"] * a["vastuvotte"] / 100
            s["vtot"] += a["vastuvotte"]
        if a.get("runnakuid") and a.get("runnakupunkte") is not None:
            s["rp"] += a["runnakupunkte"]
            s["rt"] += a["runnakuid"]
        m = kaigu_naitajad(st, pool)
        if m:
            n_kaik += 1
            for k, v in m.items():
                kaik[k] = max(kaik[k], v) if k.startswith("pikim") else kaik[k] + v
    if not n:
        return None
    out = {"statistikaga_mange": n, "asse_mangus": _d1(s["asse"] / n), "servivigu_mangus": _d1(s["serviviga"] / n),
           "blokipunkte_mangus": _d1(s["blokipunkte"] / n), "pos_vastuvott_pct": _pct(s["vpos"], s["vtot"]),
           "runnaku_tohusus_pct": _pct(s["rp"], s["rt"])}
    if n_kaik:
        p = _protsendid(kaik)
        out["palli_kaiguga_mange"] = n_kaik
        out["faasid"] = p.get("faasid", {})
        out["seeriad_3_mangus"] = _d1(kaik.get("seeriad_oma", 0) / n_kaik)
        out["vastase_seeriad_3_mangus"] = _d1(kaik.get("seeriad_vastase", 0) / n_kaik)
        out["pikim_seeria"] = kaik.get("pikim_oma", 0)
        if kaik.get("aeg_maha", 0) >= MIN_AEG_MAHA or kaik.get("aeg_maha_jargmine", 0) >= MIN_AEG_MAHA:
            out["aeg_mahad"] = {"kokku": kaik.get("aeg_maha", 0),
                                "jargmine_pall_voidetud_pct": _pct(kaik.get("aeg_maha_jargmine_voidetud", 0), kaik.get("aeg_maha_jargmine", 0)),
                                "vastase_seerias_2_plus": kaik.get("aeg_maha_seerias", 0),
                                "seeria_katkes_pct": _pct(kaik.get("aeg_maha_seerias_katkes", 0), kaik.get("aeg_maha_seerias", 0))}
    return {k: v for k, v in out.items() if v is not None}


def _liiga_keskmine(u, r, kaasa: bool = False) -> dict | None:
    """Sama soo (mehed/naised) kõigi statistikaga mängude keskmised enne `r`-i."""
    s = so.sugu(r.liiga)
    kaik: dict = defaultdict(int)
    n = 0
    pos = tot = rp = rt = asse = blokk = 0.0
    for x in u.recs.values():
        if x.sport != "vorkpall" or not x.t or x.id not in u.stat or so.sugu(x.liiga) != s:
            continue
        if not (x.start <= r.start if kaasa else x.start < r.start):
            continue
        st = u.stat[x.id]
        for pool, a in (("k", st["kodu"]), ("v", st["kyl"])):
            if a.get("asse") is None:
                continue
            n += 1
            asse += a.get("asse") or 0
            blokk += a.get("blokipunkte") or 0
            if a.get("vastuvotte") and a.get("vastuvott_pos") is not None:
                pos += a["vastuvott_pos"] * a["vastuvotte"] / 100
                tot += a["vastuvotte"]
            if a.get("runnakuid") and a.get("runnakupunkte") is not None:
                rp += a["runnakupunkte"]
                rt += a["runnakuid"]
            m = kaigu_naitajad(st, pool)
            if m:
                for k in ("sideoutid", "vastase_servid", "aeg_maha_jargmine", "aeg_maha_jargmine_voidetud"):
                    kaik[k] += m.get(k, 0)
    if not n:
        return None
    out = {"sugu": s, "meeskonna_mange": n, "asse_mangus": _d1(asse / n), "blokipunkte_mangus": _d1(blokk / n),
           "pos_vastuvott_pct": _pct(pos, tot), "runnaku_tohusus_pct": _pct(rp, rt),
           "side_out_pct": _pct(kaik["sideoutid"], kaik["vastase_servid"]),
           "parast_aeg_maha_jargmine_pall_voidetud_pct": _pct(kaik["aeg_maha_jargmine_voidetud"], kaik["aeg_maha_jargmine"])}
    return {k: v for k, v in out.items() if v is not None}


def _bilanss(u, team: str, r, kaasa: bool = False) -> dict:
    """Hooaja bilanss, vorm ja seeria kõigis võistlustes, ka välismaa mängud (`data/valismaal/`, nt Balti liiga võõrsilmängud)."""
    from .kokkuvote import hooaja_mangud, voitis
    tahed = [voitis(x, team) for x in hooaja_mangud(u, team, r, False) + ([r] if kaasa and r.t else [])]
    v = tahed.count("V")
    out = {"mange": len(tahed), "voite": v, "kaotusi": len(tahed) - v}
    if tahed:
        out["vorm_viimased"] = "".join(tahed[-5:])
    for mark, voti in (("V", "voiduseeria"), ("K", "kaotusseeria")):
        n = len(tahed) - len("".join(tahed).rstrip(mark))
        if n >= 2:
            out[voti] = n
    return out


def _eelk(q: dict) -> dict:
    """Eelküsimus faktilehel: protsendid täisarvudena (kontroll võrdleb tekstis olevaid arve)."""
    out = {"liik": q["liik"], "kysimus": q["tekst"]}
    for k in ("meeskond", "vastane", "kodu", "kylaline"):
        if k in q:
            out[k] = q[k]
    for k in ("vaja", "ootus", "hooaeg", "so_ootus", "so_kodu", "so_kyl"):
        if k in q:
            out[k + "_pct"] = round(100 * q[k])
    return out


def _tee(u, team: str, r) -> list[dict]:
    """Meeskonna varasemad mängud samas väljalangemisturniiris (tulemus meeskonna vaatest)."""
    out = []
    for x in u.tee(team, r):
        kodus = x.kodu == team
        a, b = (x.t.kodu, x.t.kylaline) if kodus else (x.t.kylaline, x.t.kodu)
        rida = {"kuupaev": _kp(x.start.date()), "vastane": x.kyl if kodus else x.kodu, "kodus": kodus, "tulemus": f"{a}:{b}"}
        if x.staadium:
            rida["staadium"] = x.staadium
        out.append(rida)
    return out


def _omavahel(u, r) -> list[dict]:
    out = []
    for x in u.by_team[(r.sport, r.kodu)]:
        if x.t and x.start < r.start and {x.kodu, x.kyl} == {r.kodu, r.kyl}:
            g = {"kuupaev": _kp(x.start.date()), "kodu": x.kodu, "kylaline": x.kyl, "tulemus": f"{x.t.kodu}:{x.t.kylaline}", "liiga": x.liiga,
                 "voitja": x.kodu if x.t.kodu > x.t.kylaline else x.kyl}
            st = u.stat.get(x.id)
            if st:
                g["setid"] = [f"{a}:{b}" for a, b in st.get("setid", [])]
                g["statistika"] = {x.kodu: _kokkuvotte_arvud(st["kodu"]), x.kyl: _kokkuvotte_arvud(st["kyl"])}
            out.append(g)
    return out[-3:]


def _mudel(u, r) -> dict | None:
    if not r.ennustus_ok:
        return None
    ph, _, pg = r.pr
    out = {"meetod": "side-out mudel" if r.mudel == "sideout" else "tugevusnumber (Elo, ala mudelit ei ole testitud)",
           "kodu_voit_pct": round(100 * ph), "kylalise_voit_pct": round(100 * pg)}
    if r.mudel == "sideout":
        sk = sorted(r.sideout["skoorid"].items(), key=lambda kv: -kv[1])[:3]
        out["toenaolisemad_tulemused"] = [{"tulemus": k, "pct": round(100 * v)} for k, v in sk]
        out["test"] = "tagasivaatav test 63 mängu, täpsus 71%"
        v = r.sideout.get("vordne")
        if v:
            team, vaja, praegu, hooaeg_ = v
            out["altvedaja"] = {"meeskond": team, "oma_servil_voidab_pct_selle_vastase_vastu": round(100 * praegu),
                                "hooaja_murre_pct": round(100 * hooaeg_), "vordseks_vaja_pct": round(100 * vaja)}
    return out


def _seti_lood(st: dict, kodu: str, kyl: str) -> list[dict]:
    """Iga seti kohta: skoor, pikim punktiseeria (kes, seisust seisuni) ja aeg-mahad (kes, seis, kas järgmine pall võideti)."""
    out = []
    nimi = {"k": kodu, "v": kyl}
    for si, toks in enumerate(st.get("pallid") or [], start=1):
        a = b = 0
        parim = (0, None, None, None)
        jada_w, jada_n, algus = None, 0, (0, 0)
        tos = []
        tl = toks.split()
        for i, t in enumerate(tl):
            if t[0] == "T":
                jarg = next((x[0] for x in tl[i + 1:] if x[0] != "T"), None)
                tos.append({"meeskond": nimi[t[1]], "seis": f"{a}:{b}",
                            "jargmise_palli_voitis": nimi[jarg] if jarg else None})
                continue
            w = t[0]
            if w == jada_w:
                jada_n += 1
            else:
                jada_w, jada_n, algus = w, 1, (a, b)
            a, b = a + (w == "k"), b + (w == "v")
            if jada_n > parim[0]:
                parim = (jada_n, w, algus, (a, b))
        rida = {"sett": si, "skoor": f"{a}:{b}", "aeg_mahad": tos}
        if parim[0] >= SEERIA:
            rida["pikim_seeria"] = {"meeskond": nimi[parim[1]], "punkte": parim[0], "seisult": f"{parim[2][0]}:{parim[2][1]}",
                                    "seisuni": f"{parim[3][0]}:{parim[3][1]}"}
        out.append(rida)
    return out


# ---- faktileht --------------------------------------------------------------------------------------------------------------

def kas_katab(r) -> bool:
    return r.sport == "vorkpall" and r.level in TASEMED and bool(r.kyl)


def faktileht(u, game_id: str) -> dict | None:
    """Faktileht (enne või pärast mängu) või None, kui mäng pole kaetud (ala, tase, peetud ilma statistikata, möödunud ilma tulemuseta)."""
    r = u.recs.get(game_id)
    if not r or not kas_katab(r):
        return None
    if r.t and r.id not in u.stat:
        return None
    if not r.t and r.start.date() < u.today:
        return None
    tyyp = "parast" if r.t else "enne"
    kaasa = False   # hooaja arvud alati enne seda mängu (pärast mängu võrdluseks)
    mang = {"kuupaev": _kp(r.start.date()), "kell": None if r.tbc else r.start.strftime("%H:%M"), "liiga": r.liiga,
            "sugu": so.sugu(r.liiga), "kodu": r.kodu, "kylaline": r.kyl, "koht": r.venue or None}
    if r.staadium:
        from .ulevaade import staadiumi_nimi
        mang["staadium"] = staadiumi_nimi(r.liiga, r.staadium)
    sheet: dict = {"versioon": VERSIOON, "id": r.id, "tyyp": tyyp, "mang": {k: v for k, v in mang.items() if v is not None}, "moisted": MOISTED}
    kohad = u.so_kohad(r)
    meeskonnad = {}
    for team, roll in ((r.kodu, "kodu"), (r.kyl, "kylaline")):
        t: dict = {"roll": roll, "hooaeg": _bilanss(u, team, r, kaasa)}
        if r.tabel.get("kodu" if roll == "kodu" else "kyl"):
            koht, ppg, n = r.tabel["kodu" if roll == "kodu" else "kyl"]
            t["arvutatud_tabel"] = {"koht": koht, "meeskondi": r.tabel["meeskondi"], "punkte_mangus": _d1(ppg), "mange": n}
        if r.staadium:
            tee = _tee(u, team, r)
            if tee:
                t["tee_siia"] = tee
        rh = ro.hooaeg(u, team, r, kaasa)
        if rh and ro.jaotus(rh[0]):
            t["rollid_hooaeg"] = {"mange": rh[1], **ro.jaotus(rh[0])}
        hs = _hooaja_statistika(u, team, r, kaasa)
        if hs:
            t["statistika_hooaeg"] = hs
        if team in kohad:
            sideout, murre, ks, km, n = kohad[team]
            t["mudeli_profiil"] = {"side_out_pct": round(100 * sideout), "murre_pct": round(100 * murre), "side_out_koht": ks,
                                   "murde_koht": km, "meeskondi": n, "markus": "kahandatud liiga keskmise poole"}
        meeskonnad[team] = t
    sheet["meeskonnad"] = meeskonnad
    lk = _liiga_keskmine(u, r)
    if lk:
        sheet["liiga_keskmine"] = lk
    om = _omavahel(u, r)
    if om:
        sheet["omavahelised"] = om
    if tyyp == "enne":
        md = _mudel(u, r)
        if md:
            sheet["mudel"] = md
        q = eelkysimus.koosta(r)
        if q:
            sheet["eelkysimus"] = _eelk(q)
    else:
        st = u.stat[r.id]
        mm = {"tulemus": f"{r.t.kodu}:{r.t.kylaline}", "voitja": r.kodu if r.t.kodu > r.t.kylaline else r.kyl,
              "setid": [f"{a}:{b}" for a, b in st.get("setid", [])]}
        if st.get("pealtvaatajaid"):
            mm["pealtvaatajaid"] = st["pealtvaatajaid"]
        mm["meeskonnad"] = {}
        for team, pool, a in ((r.kodu, "k", st["kodu"]), (r.kyl, "v", st["kyl"])):
            rida = {"palle_voidetud": sum((x if pool == "k" else y) for x, y in st.get("setid", []))}
            rida.update(_kokkuvotte_arvud(a))
            rida.update(_protsendid(kaigu_naitajad(st, pool)))
            rl = ro.loendid(st, pool)
            if rl and ro.jaotus(rl):
                rida["rollid"] = ro.jaotus(rl)
            mm["meeskonnad"][team] = rida
        if st.get("pallid"):
            mm["setid_detail"] = _seti_lood(st, r.kodu, r.kyl)
        sheet["mang_tulemus"] = mm
        q = u.eelkysimused.get(r.id)
        if q:
            v = eelkysimus.vastus(u, r, q)
            sheet["eelkysimus"] = {**_eelk(q), **({"vastus": v["arvud"]} if v else {})}
        if r.ennusta and r.mudel == "sideout":
            ph, _, pg = r.pr
            sheet["mudel_enne_mangu"] = {"kodu_voit_pct": round(100 * ph), "kylalise_voit_pct": round(100 * pg)}
    return sheet


def tuum(sheet: dict) -> dict:
    """Faktilehe osa, mis peab kommentaari näitamise ajal olema sama mis kirjutamisel: mäng (meeskonnad, aeg, koht), meeskondade
    hooaja bilanss (uus mäng vahepeal = vorm ja seeria muutusid) ja peetud mängul tulemus ning setid. Liiga keskmine ja teiste
    meeskondade mängudest sõltuvad kohad võivad vahepeal muutuda: tekst kirjeldab seisu kirjutamise hetkel."""
    t = {"id": sheet["id"], "tyyp": sheet["tyyp"], "mang": sheet["mang"],
         "bilanss": {n: m.get("hooaeg") for n, m in sheet.get("meeskonnad", {}).items()}}
    mt = sheet.get("mang_tulemus")
    if mt:
        t["tulemus"] = [mt.get("tulemus"), mt.get("setid")]
    return t


def rasi(sheet: dict) -> str:
    """Faktilehe tuuma sõrmejälg: kui see muutub (uus mäng, aeg, tulemus), on varem kirjutatud kommentaar vananenud."""
    return hashlib.sha256(json.dumps(tuum(sheet), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def tee(u) -> dict[str, dict]:
    """Kõik praegu kaetud mängud: {id: faktileht} (enne: täna kuni PAEVI_ETTE; pärast: viimased PAEVI_TAGASI päeva)."""
    out = {}
    for r in u.recs.values():
        if not kas_katab(r):
            continue
        d = r.start.date()
        if (r.t and u.today - timedelta(days=PAEVI_TAGASI) <= d <= u.today) or (not r.t and u.today <= d <= u.today + timedelta(days=PAEVI_ETTE)):
            s = faktileht(u, r.id)
            if s:
                out[r.id] = s
    return out


def lae_ulevaated(today: date | None = None):
    """Ülevaated samadest andmetest kui ehitus (arhiiv + data, statistika)."""
    import kasipall_kaik
    import kasipall_tabelid
    import saalihoki_kaik
    import vorkpall_statistika
    import vorkpall_tabelid

    from .andmed import load_events
    from .meeskonnad import Teams
    from .ulevaade import Ulevaated
    events = [e for e in load_events() if e.sport in tul.RESULT_SPORTS]
    import build
    return Ulevaated(events, Teams.load().fit(events), today or date.today(), statistika=vorkpall_statistika.load(), valis=build.load_abroad(),
                     eelkysimused=eelkysimus.load(), tabelid={**vorkpall_tabelid.load(), **kasipall_tabelid.load()}, kaik={**kasipall_kaik.lae(), **saalihoki_kaik.lae()})


def _main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("id", nargs="?", help="mängu id")
    ap.add_argument("--vaja", action="store_true", help="mängud, millele kommentaar puudub või on vananenud")
    ap.add_argument("--rasi", action="store_true", help="koos id-ga: prindi ainult faktilehe sõrmejälg")
    ap.add_argument("--paev", help="tänane kuupäev (YYYY-MM-DD), vaikimisi täna")
    a = ap.parse_args(argv)
    u = lae_ulevaated(date.fromisoformat(a.paev) if a.paev else None)
    if a.id:
        s = faktileht(u, a.id)
        if not s:
            print("Seda mängu faktileht ei kata (ala, tase, statistika puudub või möödunud ilma tulemuseta).")
            return 1
        print(rasi(s) if a.rasi else json.dumps(s, ensure_ascii=False, indent=1))
        return 0
    from . import kommentaar
    for gid, s in sorted(tee(u).items(), key=lambda kv: (u.recs[kv[0]].start, kv[0])):
        olek = kommentaar.olek(gid, s)
        if a.vaja and olek == "olemas":
            continue
        print(f"{gid}\t{s['tyyp']}\t{olek}\t{s['mang']['kuupaev']}\t{s['mang']['kodu']} – {s['mang']['kylaline']}\t{s['mang']['liiga']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
